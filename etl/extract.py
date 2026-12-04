"""Extract layer. Owner: A. Do not transform or validate business rules here.

The extractors are deliberately "dumb": they copy the source bytes to the
landing area, then insert the raw values into staging. Normalization and
validation belong to stream B.
"""

from __future__ import annotations

import hashlib
import json
import shutil
from datetime import datetime
from pathlib import Path
from typing import Any

import pymysql

from .config import Settings, get_settings
from .csv_utils import pad_cells, parse_record, split_records
from .db import source_connection, target_connection, transaction
from .errors import ConfigError, ExtractError, RuleError
from .logging import get_logger
from .rules import parse_datetime

STUDENT_HEADER = (
    "ma_sv",
    "ho_ten",
    "ngay_sinh",
    "email",
    "lop",
    "khoa",
    "updated_at",
)

PAYMENT_SOURCE_COLUMNS = (
    "ma_giao_dich",
    "ma_sinh_vien",
    "so_tien",
    "ngay_thanh_toan",
    "hoc_ky",
    "trang_thai",
    "updated_at",
)

_STUDENT_INSERT_SQL = """
INSERT INTO stg_sinh_vien (
    batch_id, row_no, ma_sv_raw, ho_ten_raw, ngay_sinh_raw,
    email_raw, lop_raw, khoa_raw, updated_at_raw, raw_line
) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
"""

_PAYMENT_INSERT_SQL = """
INSERT INTO stg_thanh_toan (
    batch_id, row_no, ma_giao_dich_raw, ma_sv_raw, so_tien_raw,
    ngay_thanh_toan_raw, hoc_ky_raw, trang_thai_raw, updated_at_raw, raw_json
) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
"""


def _resolve_settings(settings: Settings | None) -> Settings:
    return settings if settings is not None else get_settings()


def parse_updated_at(value: Any, settings: Settings) -> datetime | None:
    """Parse a raw ``updated_at`` value, returning ``None`` when unusable.

    Incremental extraction must never silently drop a row just because its
    timestamp is malformed. Callers treat ``None`` as "include in the slice"
    (so transform can reject or load it) and exclude it from the watermark.
    """
    try:
        return parse_datetime(value, settings.rules.date_formats)
    except RuleError:
        return None


def _student_record_in_slice(
    record: dict[str, Any],
    since: datetime | None,
    settings: Settings,
) -> bool:
    """Strict watermark filter for the CSV source.

    ``since is None`` means full snapshot. A row whose ``updated_at`` cannot be
    parsed is always kept: losing it would be worse than re-processing it.
    """
    if since is None:
        return True
    updated_at = parse_updated_at(record.get("updated_at"), settings)
    return updated_at is None or updated_at > since


def _write_student_slice(path: Path, records: list[dict[str, Any]]) -> None:
    """Write only the extracted CSV slice to landing, preserving raw lines."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as handle:
        handle.write(",".join(STUDENT_HEADER) + "\n")
        for record in records:
            handle.write(str(record["raw_line"]) + "\n")


def _landing_path(settings: Settings, batch_id: str, filename: str) -> Path:
    return settings.paths.artifacts_dir / f"run_{batch_id}" / "landing" / filename


def _parse_student_csv(
    path: Path,
) -> tuple[bytes, str, list[dict[str, Any]]]:
    """Read and validate the CSV header, returning bytes, hash and raw records.

    BOM is handled by decoding as ``utf-8-sig``. The whole decoded text is
    parsed as CSV: one record per logical CSV row, so a quoted field with an
    embedded CRLF/LF stays inside its record. Blank records are skipped and
    short rows are padded. No field value is normalized or validated here.

    A malformed data record (strict ``csv`` error) does not abort the batch:
    the consumed raw text is stored as a staging row with empty cells, and
    transform classifies it as ``INVALID_CSV_ROW`` from the raw line.
    """
    try:
        raw_bytes = path.read_bytes()
    except OSError as exc:
        raise ExtractError(
            f"INVALID_ENCODING: cannot read CSV file {path}: {exc}"
        ) from exc

    try:
        text = raw_bytes.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise ExtractError(
            f"INVALID_ENCODING: {path} is not valid UTF-8: {exc}"
        ) from exc

    digest = hashlib.sha256(raw_bytes).hexdigest()

    # One entry per logical CSV record; embedded newlines stay inside it.
    raw_records = [record for record in split_records(text) if record.strip()]

    if not raw_records:
        raise ExtractError(
            f"INVALID_HEADER: {path} is empty, expected header "
            f"{list(STUDENT_HEADER)}"
        )

    header_record = parse_record(raw_records[0])
    if header_record.is_malformed:
        raise ExtractError(
            f"INVALID_HEADER: cannot parse header: {header_record.error}"
        )

    header = [cell.strip() for cell in header_record.cells]
    if tuple(header) != STUDENT_HEADER:
        raise ExtractError(
            f"INVALID_HEADER: expected {list(STUDENT_HEADER)}, got {header}"
        )

    records: list[dict[str, Any]] = []
    for row_no, raw_line in enumerate(raw_records[1:], start=1):
        parsed = parse_record(raw_line)
        values = (
            ("",) * len(STUDENT_HEADER)
            if parsed.is_malformed
            else pad_cells(parsed.cells, len(STUDENT_HEADER))
        )
        row = dict(zip(STUDENT_HEADER, values))
        row["row_no"] = row_no
        row["raw_line"] = raw_line
        records.append(row)

    return raw_bytes, digest, records


def extract_students(
    batch_id: str,
    settings: Settings | None = None,
    *,
    since: datetime | None = None,
) -> int:
    """Read data/raw/sinh_vien.csv, copy to landing, insert raw rows into stg_sinh_vien.

    ``since`` enables incremental extraction: only records whose ``updated_at``
    is strictly newer than the watermark are staged (a malformed timestamp is
    kept so it can still be audited). ``None`` keeps the full snapshot.

    Returns the number of rows inserted into staging.
    Raises ExtractError on fatal source problems (bad header, unreadable file)
    and on database failures (DB_UNAVAILABLE).
    """
    settings = _resolve_settings(settings)
    logger = get_logger(__name__)
    source_path = settings.paths.student_csv

    raw_bytes, digest, all_records = _parse_student_csv(source_path)
    records = [
        record
        for record in all_records
        if _student_record_in_slice(record, since, settings)
    ]

    landing = _landing_path(settings, batch_id, "students.csv")
    landing.parent.mkdir(parents=True, exist_ok=True)
    if since is None:
        shutil.copyfile(source_path, landing)
    else:
        _write_student_slice(landing, records)

    params = [
        (
            batch_id,
            record["row_no"],
            record["ma_sv"],
            record["ho_ten"],
            record["ngay_sinh"],
            record["email"],
            record["lop"],
            record["khoa"],
            record["updated_at"],
            record["raw_line"],
        )
        for record in records
    ]

    try:
        with target_connection(settings) as connection:
            with transaction(connection):
                with connection.cursor() as cursor:
                    if params:
                        cursor.executemany(_STUDENT_INSERT_SQL, params)
    except ConfigError as exc:
        raise ExtractError(f"DB_UNAVAILABLE: {exc}") from exc
    except pymysql.MySQLError as exc:
        raise ExtractError(
            f"DB_UNAVAILABLE: cannot insert into stg_sinh_vien: {exc}"
        ) from exc

    logger.info(
        "Extracted students: rows=%d sha256=%s source=%s landing=%s",
        len(records),
        digest,
        source_path,
        landing,
    )
    return len(records)


def _expected_source_columns(settings: Settings) -> list[str]:
    """Return ``source.expected_columns`` from the given Settings.

    The Settings object is the only source of truth: there is no path/env
    re-read here, so ``python -m etl run --config alt.yaml`` is honoured.
    When the section is missing, fall back to the eight columns the extractor
    actually sees on ``thanh_toan`` (``id`` plus the selected columns), never
    the seven-column subset that would flag the auto-increment column as drift.
    """
    if settings.expected_source_columns:
        return list(settings.expected_source_columns)
    return ["id", *PAYMENT_SOURCE_COLUMNS]


def verify_source_schema(settings: Settings | None = None) -> list[str]:
    """Check ``payment_db.thanh_toan`` against ``source.expected_columns``.

    Assumptions (spec §5.4):
    - the comparison is set-based in both directions (missing and unexpected);
    - ``id`` is part of the expected list, so the auto-increment column does not
      false-positive;
    - the query is a read-only ``information_schema`` lookup and this function
      writes nothing (no landing file, no staging row);
    - drift is fatal: it raises ``ExtractError`` starting with ``INVALID_SCHEMA:``
      before ``extract_payments`` fetches, writes or inserts anything.
    """
    settings = _resolve_settings(settings)
    expected = _expected_source_columns(settings)
    try:
        with source_connection(settings) as connection:
            with connection.cursor() as cursor:
                cursor.execute(
                    """
                    SELECT column_name AS column_name
                    FROM information_schema.columns
                    WHERE table_schema = %s AND table_name = %s
                    ORDER BY ordinal_position
                    """,
                    (settings.db.source_db, "thanh_toan"),
                )
                actual = [
                    row["column_name"] if isinstance(row, dict) else row[0]
                    for row in cursor.fetchall()
                ]
    except ConfigError as exc:
        raise ExtractError(f"DB_UNAVAILABLE: {exc}") from exc
    except pymysql.MySQLError as exc:
        raise ExtractError(
            f"DB_UNAVAILABLE: cannot read information_schema: {exc}"
        ) from exc

    missing = [column for column in expected if column not in actual]
    unexpected = [column for column in actual if column not in expected]
    if missing or unexpected:
        raise ExtractError(
            "INVALID_SCHEMA: expected {expected}, missing {missing}, "
            "unexpected {unexpected}".format(
                expected=expected, missing=missing, unexpected=unexpected
            )
        )
    return actual


def _serialize_value(value: Any) -> Any:
    if isinstance(value, datetime):
        return value.strftime("%Y-%m-%d %H:%M:%S")
    return value


def _fetch_payment_records(
    settings: Settings,
    since: datetime | None = None,
) -> list[dict[str, Any]]:
    """Read payment_db.thanh_toan in insertion order.

    ``since`` applies the strict watermark filter ``updated_at > since`` for
    incremental extraction; ``None`` reads the full snapshot.
    """
    columns = ", ".join(PAYMENT_SOURCE_COLUMNS)
    sql = f"SELECT {columns} FROM thanh_toan"
    parameters: tuple[Any, ...] = ()
    if since is not None:
        sql += " WHERE updated_at > %s"
        parameters = (since,)
    sql += " ORDER BY id"
    try:
        with source_connection(settings) as connection:
            with connection.cursor() as cursor:
                cursor.execute(sql, parameters)
                raw_rows = cursor.fetchall()
    except ConfigError as exc:
        raise ExtractError(f"DB_UNAVAILABLE: {exc}") from exc
    except pymysql.MySQLError as exc:
        raise ExtractError(
            f"DB_UNAVAILABLE: cannot read source table thanh_toan: {exc}"
        ) from exc

    return [
        {column: _serialize_value(row[column]) for column in PAYMENT_SOURCE_COLUMNS}
        for row in raw_rows
    ]


def _write_payments_jsonl(records: list[dict[str, Any]], landing: Path) -> None:
    landing.parent.mkdir(parents=True, exist_ok=True)
    with landing.open("w", encoding="utf-8", newline="\n") as handle:
        for record in records:
            handle.write(
                json.dumps(record, ensure_ascii=False, sort_keys=True) + "\n"
            )


def extract_payments(
    batch_id: str,
    settings: Settings | None = None,
    *,
    since: datetime | None = None,
) -> int:
    """Read MySQL payment_db.thanh_toan, copy to landing, insert raw rows into stg_thanh_toan.

    ``since`` enables incremental extraction with the strict predicate
    ``updated_at > since``; ``None`` keeps the full snapshot.

    Returns the number of rows inserted into staging.
    Raises ExtractError when the source database is unavailable or unreadable.
    """
    settings = _resolve_settings(settings)
    logger = get_logger(__name__)

    # Fatal drift check: before any fetch, landing write or staging insert.
    verify_source_schema(settings)

    records = _fetch_payment_records(settings, since)

    landing = _landing_path(settings, batch_id, "payments.jsonl")
    _write_payments_jsonl(records, landing)

    params = [
        (
            batch_id,
            row_no,
            record["ma_giao_dich"],
            record["ma_sinh_vien"],
            record["so_tien"],
            record["ngay_thanh_toan"],
            record["hoc_ky"],
            record["trang_thai"],
            record["updated_at"],
            json.dumps(record, ensure_ascii=False, sort_keys=True),
        )
        for row_no, record in enumerate(records, start=1)
    ]

    try:
        with target_connection(settings) as connection:
            with transaction(connection):
                with connection.cursor() as cursor:
                    if params:
                        cursor.executemany(_PAYMENT_INSERT_SQL, params)
    except ConfigError as exc:
        raise ExtractError(f"DB_UNAVAILABLE: {exc}") from exc
    except pymysql.MySQLError as exc:
        raise ExtractError(
            f"DB_UNAVAILABLE: cannot insert into stg_thanh_toan: {exc}"
        ) from exc

    logger.info(
        "Extracted payments: rows=%d source=%s.%s landing=%s",
        len(records),
        settings.db.source_db,
        "thanh_toan",
        landing,
    )
    return len(records)
