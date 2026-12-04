"""Batch audit lifecycle. Owner: C.

Every pipeline run is recorded in ``etl_batch``:

    create_batch(RUNNING) -> update_batch_counts(...) -> finish_batch(SUCCESS|FAILED)

The batch row is committed before any data load, so a failure later in the
pipeline still leaves an auditable row behind.
"""

from __future__ import annotations

from collections.abc import Mapping
from datetime import datetime

import pymysql

from .config import Settings, get_settings
from .db import target_connection, transaction
from .errors import LoadError
from .logging import get_logger
from .watermark import upsert_watermarks

logger = get_logger(__name__)

_FINISH_STATUSES = frozenset({"SUCCESS", "FAILED"})

# Column whitelist: SQL fragments below are built only from these constants.
_COUNT_COLUMNS = {
    "extracted": "extracted",
    "valid": "valid",
    "rejected": "rejected",
    "inserted": "inserted",
    "updated": "updated",
    "skipped": "skipped",
}

_BATCH_COLUMNS = (
    "batch_id",
    "run_mode",
    "status",
    "source_file_hash",
    "started_at",
    "finished_at",
    "extracted",
    "valid",
    "rejected",
    "inserted",
    "updated",
    "skipped",
    "error_message",
)

_CREATE_BATCH_SQL = """
    INSERT INTO etl_batch (batch_id, run_mode, status, source_file_hash)
    VALUES (%s, %s, 'RUNNING', %s)
"""

_FINISH_BATCH_SQL = """
    UPDATE etl_batch
    SET status = %s,
        finished_at = NOW(),
        error_message = %s
    WHERE batch_id = %s
"""

_SELECT_BATCH_SQL = (
    "SELECT " + ", ".join(_BATCH_COLUMNS) + " FROM etl_batch WHERE batch_id = %s"
)


def create_batch(
    batch_id: str,
    run_mode: str = "FULL",
    source_file_hash: str | None = None,
    settings: Settings | None = None,
) -> None:
    """Insert etl_batch with status RUNNING and commit immediately."""
    resolved = settings or get_settings()
    try:
        with target_connection(resolved, autocommit=True) as connection:
            with connection.cursor() as cursor:
                cursor.execute(
                    _CREATE_BATCH_SQL,
                    (batch_id, run_mode, source_file_hash),
                )
    except pymysql.MySQLError as exc:
        raise LoadError(f"Failed to create batch {batch_id}: {exc}") from exc

    logger.info("Created batch %s (mode=%s)", batch_id, run_mode)


def update_batch_counts(
    batch_id: str,
    *,
    extracted: int | None = None,
    valid: int | None = None,
    rejected: int | None = None,
    inserted: int | None = None,
    updated: int | None = None,
    skipped: int | None = None,
    settings: Settings | None = None,
) -> None:
    """Update only the provided count columns."""
    provided = {
        "extracted": extracted,
        "valid": valid,
        "rejected": rejected,
        "inserted": inserted,
        "updated": updated,
        "skipped": skipped,
    }
    assignments: list[str] = []
    parameters: list[object] = []
    for key, value in provided.items():
        if value is None:
            continue
        if value < 0:
            raise ValueError(f"Batch counter '{key}' must be >= 0, got {value}")
        assignments.append(f"{_COUNT_COLUMNS[key]} = %s")
        parameters.append(int(value))

    if not assignments:
        return

    parameters.append(batch_id)
    sql = f"UPDATE etl_batch SET {', '.join(assignments)} WHERE batch_id = %s"

    resolved = settings or get_settings()
    try:
        with target_connection(resolved, autocommit=True) as connection:
            with connection.cursor() as cursor:
                cursor.execute(sql, tuple(parameters))
    except pymysql.MySQLError as exc:
        raise LoadError(
            f"Failed to update counts for batch {batch_id}: {exc}"
        ) from exc

    logger.info("Updated batch %s counts: %s", batch_id, provided)


def finish_batch(
    batch_id: str,
    status: str,
    error_message: str | None = None,
    settings: Settings | None = None,
    *,
    watermarks: Mapping[str, datetime] | None = None,
) -> None:
    """Set status SUCCESS/FAILED, finished_at and optional error_message.

    ``watermarks`` is only meaningful for a SUCCESS finish. The batch row and
    the durable per-source watermarks are written in one transaction, so the
    watermark advances exactly when the public batch status becomes SUCCESS and
    is rolled back together with it. Callers must never pass watermarks for
    FAILED, and this function rejects that combination.
    """
    if status not in _FINISH_STATUSES:
        raise ValueError(
            f"finish_batch status must be one of {sorted(_FINISH_STATUSES)}, got {status!r}"
        )
    if watermarks and status != "SUCCESS":
        raise ValueError("watermarks may only be advanced when finishing SUCCESS")

    resolved = settings or get_settings()
    try:
        with target_connection(resolved) as connection:
            with transaction(connection):
                with connection.cursor() as cursor:
                    cursor.execute(
                        _FINISH_BATCH_SQL, (status, error_message, batch_id)
                    )
                    if cursor.rowcount == 0:
                        logger.warning(
                            "finish_batch found no row for batch %s", batch_id
                        )
                    upsert_watermarks(cursor, watermarks, batch_id)
    except pymysql.MySQLError as exc:
        raise LoadError(
            f"Failed to finish batch {batch_id} with status {status}: {exc}"
        ) from exc

    logger.info("Finished batch %s (status=%s)", batch_id, status)


def get_batch(batch_id: str, settings: Settings | None = None) -> dict | None:
    """Return one etl_batch row as a dict (for tests/evidence)."""
    resolved = settings or get_settings()
    try:
        with target_connection(resolved) as connection:
            with connection.cursor() as cursor:
                cursor.execute(_SELECT_BATCH_SQL, (batch_id,))
                row = cursor.fetchone()
    except pymysql.MySQLError as exc:
        raise LoadError(f"Failed to read batch {batch_id}: {exc}") from exc

    return dict(row) if row is not None else None
