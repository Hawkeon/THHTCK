"""Extract layer. Owner: A. Do not transform or validate business rules here.

The extractors are deliberately "dumb": they copy the source bytes to the
landing area, then insert the raw values into staging. Normalization and
validation belong to stream B.
"""

from __future__ import annotations

import csv
import hashlib
import json
import os
import shutil
from datetime import datetime
from pathlib import Path
from typing import Any

import pymysql
import yaml

from .config import PROJECT_ROOT, Settings, get_settings
from .db import source_connection, target_connection, transaction
from .errors import ConfigError, ExtractError
from .logging import get_logger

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


def _landing_path(settings: Settings, batch_id: str, filename: str) -> Path:
    return settings.paths.artifacts_dir / f"run_{batch_id}" / "landing" / filename


def _parse_student_csv(
    path: Path,
) -> tuple[bytes, str, list[dict[str, Any]]]:
    """Read and validate the CSV header, returning bytes, hash and raw records.

    BOM is handled by decoding as ``utf-8-sig``. No field value is normalized
    or validated here; every data line is kept as-is (blank lines are skipped).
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

    header_line: str | None = None
    data_lines: list[str] = []
    for line in text.splitlines():
        if not line.strip():
            continue
        if header_line is None:
            header_line = line
        else:
            data_lines.append(line)

    if header_line is None:
        raise ExtractError(
            f"INVALID_HEADER: {path} is empty, expected header "
            f"{list(STUDENT_HEADER)}"
        )

    try:
        header = next(csv.reader([header_line]), [])
    except csv.Error as exc:
        raise ExtractError(f"INVALID_HEADER: cannot parse header: {exc}") from exc

    header = [cell.strip() for cell in header]
    if tuple(header) != STUDENT_HEADER:
        raise ExtractError(
            f"INVALID_HEADER: expected {list(STUDENT_HEADER)}, got {header}"
        )

    records: list[dict[str, Any]] = []
    for row_no, line in enumerate(data_lines, start=1):
        try:
            values = next(csv.reader([line]), [])
        except csv.Error as exc:
            raise ExtractError(
                f"INVALID_HEADER: cannot parse CSV data row {row_no}: {exc}"
            ) from exc
        if len(values) < len(STUDENT_HEADER):
            values = values + [""] * (len(STUDENT_HEADER) - len(values))
        row = dict(zip(STUDENT_HEADER, values))
        row["row_no"] = row_no
        row["raw_line"] = line
        records.append(row)

    return raw_bytes, digest, records


def extract_students(batch_id: str, settings: Settings | None = None) -> int:
    """Read data/raw/sinh_vien.csv, copy to landing, insert raw rows into stg_sinh_vien.

    Returns the number of rows inserted into staging.
    Raises ExtractError on fatal source problems (bad header, unreadable file)
    and on database failures (DB_UNAVAILABLE).
    """
    settings = _resolve_settings(settings)
    logger = get_logger(__name__)
    source_path = settings.paths.student_csv

    raw_bytes, digest, records = _parse_student_csv(source_path)

    landing = _landing_path(settings, batch_id, "students.csv")
    landing.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(source_path, landing)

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


def _config_path() -> Path:
    return Path(os.getenv("ETL_CONFIG", str(PROJECT_ROOT / "config" / "etl.yaml")))


def _expected_source_columns(settings: Settings) -> list[str]:
    """Read ``source.expected_columns`` from the yaml; fall back to the hardcoded list.

    Assumption (spec §5.4): the yaml is the source of truth for the expected
    source schema; when the section is missing or unreadable the columns the
    extractor already reads (``PAYMENT_SOURCE_COLUMNS``) are used.
    """
    try:
        raw = yaml.safe_load(_config_path().read_text(encoding="utf-8")) or {}
        columns = (raw.get("source") or {}).get("expected_columns")
    except (OSError, yaml.YAMLError):
        columns = None
    if not columns:
        return list(PAYMENT_SOURCE_COLUMNS)
    return [str(column) for column in columns]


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


def _fetch_payment_records(settings: Settings) -> list[dict[str, Any]]:
    """Read every row from payment_db.thanh_toan in insertion order."""
    columns = ", ".join(PAYMENT_SOURCE_COLUMNS)
    try:
        with source_connection(settings) as connection:
            with connection.cursor() as cursor:
                cursor.execute(
                    f"SELECT {columns} FROM thanh_toan ORDER BY id"
                )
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


def extract_payments(batch_id: str, settings: Settings | None = None) -> int:
    """Read MySQL payment_db.thanh_toan, copy to landing, insert raw rows into stg_thanh_toan.

    Returns the number of rows inserted into staging.
    Raises ExtractError when the source database is unavailable or unreadable.
    """
    settings = _resolve_settings(settings)
    logger = get_logger(__name__)

    # Fatal drift check: before any fetch, landing write or staging insert.
    verify_source_schema(settings)

    records = _fetch_payment_records(settings)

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
