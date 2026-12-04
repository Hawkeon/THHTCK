"""Durable per-source watermarks for incremental extraction.

One row per source in ``etl_watermark`` records the maximum source
``updated_at`` that belongs to the last **successful** batch. The pipeline
advances it in the same target-database transaction that marks ``etl_batch``
SUCCESS, so a failed or rolled-back batch can never move the watermark.

Sources:

- ``students`` — ``data/raw/sinh_vien.csv`` (``updated_at`` column)
- ``payments`` — ``payment_db.thanh_toan`` (``updated_at`` column)

The comparison is strict (``updated_at > watermark``). See
``docs/contracts.md`` §7.1 for the late-arrival policy and the optional
``incremental.overlap_seconds`` window.
"""

from __future__ import annotations

from collections.abc import Mapping
from datetime import datetime, timedelta
from typing import Any

import pymysql

from .config import Settings, get_settings
from .db import target_connection, transaction
from .errors import LoadError
from .extract import parse_updated_at
from .logging import get_logger

logger = get_logger(__name__)

STUDENTS_SOURCE = "students"
PAYMENTS_SOURCE = "payments"
WATERMARK_SOURCES = (STUDENTS_SOURCE, PAYMENTS_SOURCE)

_CREATE_WATERMARK_TABLE_SQL = """
CREATE TABLE IF NOT EXISTS etl_watermark (
  source_name VARCHAR(50) NOT NULL,
  watermark_at DATETIME(6) NULL,
  last_batch_id CHAR(36) NULL,
  updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP
    ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (source_name),
  CONSTRAINT chk_watermark_source
    CHECK (source_name IN ('students', 'payments'))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
"""

_SELECT_WATERMARKS_SQL = """
SELECT source_name, watermark_at
FROM etl_watermark
"""

# GREATEST keeps a durable watermark monotonic even when an overlap window
# re-processes older rows. A NULL stored value is replaced by the new value.
_UPSERT_WATERMARK_SQL = """
INSERT INTO etl_watermark (source_name, watermark_at, last_batch_id)
VALUES (%s, %s, %s)
ON DUPLICATE KEY UPDATE
  watermark_at = GREATEST(
      COALESCE(watermark_at, VALUES(watermark_at)),
      VALUES(watermark_at)
  ),
  last_batch_id = VALUES(last_batch_id)
"""

_SELECT_STUDENT_MAX_SQL = """
SELECT updated_at_raw
FROM stg_sinh_vien
WHERE batch_id = %s
"""

_SELECT_PAYMENT_MAX_SQL = """
SELECT updated_at_raw
FROM stg_thanh_toan
WHERE batch_id = %s
"""


def ensure_watermark_table(settings: Settings | None = None) -> None:
    """Create ``etl_watermark`` if it is missing (idempotent DDL)."""
    resolved = settings or get_settings()
    try:
        with target_connection(resolved, autocommit=True) as connection:
            with connection.cursor() as cursor:
                cursor.execute(_CREATE_WATERMARK_TABLE_SQL)
    except pymysql.MySQLError as exc:
        raise LoadError(f"Failed to ensure etl_watermark exists: {exc}") from exc


def read_watermarks(
    settings: Settings | None = None,
) -> dict[str, datetime | None]:
    """Return ``{source: watermark_at}``; unknown sources map to ``None``.

    ``None`` means "no successful batch yet", so incremental mode falls back to
    the full snapshot for that source.
    """
    resolved = settings or get_settings()
    ensure_watermark_table(resolved)
    try:
        with target_connection(resolved) as connection:
            with connection.cursor() as cursor:
                cursor.execute(_SELECT_WATERMARKS_SQL)
                rows = cursor.fetchall()
    except pymysql.MySQLError as exc:
        raise LoadError(f"Failed to read etl_watermark: {exc}") from exc

    stored = {
        row["source_name"]: row["watermark_at"]
        for row in rows
        if row["source_name"] in WATERMARK_SOURCES
    }
    return {source: stored.get(source) for source in WATERMARK_SOURCES}


def effective_since(
    watermarks: Mapping[str, datetime | None],
    source: str,
    overlap_seconds: int = 0,
) -> datetime | None:
    """Return the strict lower bound for one source, or ``None`` for full.

    The optional overlap window only lowers the boundary; the SQL/CSV
    comparison stays strict (``>``). Rows inside the window are re-extracted
    and de-duplicated by the idempotent load.
    """
    watermark = watermarks.get(source)
    if watermark is None:
        return None
    return watermark - timedelta(seconds=overlap_seconds)


def _max_updated_at(
    raw_values: list[Any],
    settings: Settings,
) -> datetime | None:
    parsed = [
        value
        for value in (
            parse_updated_at(raw, settings) for raw in raw_values
        )
        if value is not None
    ]
    return max(parsed) if parsed else None


def batch_source_maxima(
    batch_id: str,
    settings: Settings | None = None,
) -> dict[str, datetime]:
    """Return the max parseable ``updated_at`` staged by this batch per source.

    The maximum is computed from the extracted slice (staging rows for
    ``batch_id``), not by re-reading the sources, so a concurrent source change
    cannot move the watermark past rows this batch never saw.
    """
    resolved = settings or get_settings()
    try:
        with target_connection(resolved) as connection:
            with connection.cursor() as cursor:
                cursor.execute(_SELECT_STUDENT_MAX_SQL, (batch_id,))
                student_values = [
                    row["updated_at_raw"] for row in cursor.fetchall()
                ]
                cursor.execute(_SELECT_PAYMENT_MAX_SQL, (batch_id,))
                payment_values = [
                    row["updated_at_raw"] for row in cursor.fetchall()
                ]
    except pymysql.MySQLError as exc:
        raise LoadError(
            f"Failed to read staging watermark values for batch {batch_id}: {exc}"
        ) from exc

    maxima: dict[str, datetime] = {}
    student_max = _max_updated_at(student_values, resolved)
    if student_max is not None:
        maxima[STUDENTS_SOURCE] = student_max
    payment_max = _max_updated_at(payment_values, resolved)
    if payment_max is not None:
        maxima[PAYMENTS_SOURCE] = payment_max
    return maxima


def upsert_watermarks(
    cursor: Any,
    watermarks: Mapping[str, datetime] | None,
    batch_id: str,
) -> None:
    """Upsert the given watermarks on the caller's cursor/transaction."""
    if not watermarks:
        return
    rows = [
        (source, value, batch_id)
        for source, value in watermarks.items()
        if source in WATERMARK_SOURCES and value is not None
    ]
    if rows:
        cursor.executemany(_UPSERT_WATERMARK_SQL, rows)


def advance_watermarks(
    watermarks: Mapping[str, datetime] | None,
    batch_id: str,
    settings: Settings | None = None,
) -> None:
    """Standalone watermark advance in its own transaction.

    The pipeline normally advances atomically with ``finish_batch(SUCCESS)``;
    this helper exists for tests and operational tooling.
    """
    resolved = settings or get_settings()
    ensure_watermark_table(resolved)
    try:
        with target_connection(resolved) as connection:
            with transaction(connection):
                with connection.cursor() as cursor:
                    upsert_watermarks(cursor, watermarks, batch_id)
    except pymysql.MySQLError as exc:
        raise LoadError(f"Failed to advance etl_watermark: {exc}") from exc
    logger.info("Advanced watermarks for batch %s: %s", batch_id, watermarks)
