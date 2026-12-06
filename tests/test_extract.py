"""Tests for stream A extractors.

The happy-path tests touch the shared MySQL instance. Every test uses a unique
batch_id and the ``batch_id`` fixture deletes only the rows it created.
"""

from __future__ import annotations

import json
import uuid
from dataclasses import replace
from pathlib import Path
from typing import Iterator

import pytest

from etl.config import Settings, load_settings
from etl.db import source_connection, target_connection
from etl.errors import ExtractError
from etl.extract import PAYMENT_SOURCE_COLUMNS, extract_payments, extract_students

HEADER = "ma_sv,ho_ten,ngay_sinh,email,lop,khoa,updated_at\n"

pytestmark = pytest.mark.integration

VALID_ROWS = [
    " sv-1 ,Nguyễn Văn An,15/03/2004,sv001@example.edu.vn,CNTT1,Công nghệ thông tin,2025-01-10 08:00:00",
    "SV-002,Trần Thị Bình,2004-04-16,sv002@example.edu.vn,CNTT2,Kỹ thuật phần mềm,2025-01-11 08:00:00",
    "SV003,Lê Hữu Chi,17-05-2004,sv003@example.edu.vn,HTTT1,Hệ thống thông tin,2025-01-12 08:00:00",
]


def _write_csv(tmp_path: Path, content: str | bytes) -> Path:
    path = tmp_path / "sinh_vien.csv"
    if isinstance(content, bytes):
        path.write_bytes(content)
    else:
        path.write_text(content, encoding="utf-8", newline="")
    return path


def _settings_for_csv(tmp_path: Path, content: str | bytes) -> Settings:
    base = load_settings()
    csv_path = _write_csv(tmp_path, content)
    return replace(
        base,
        paths=replace(
            base.paths,
            student_csv=csv_path,
            artifacts_dir=tmp_path / "artifacts",
        ),
    )


def _cleanup_batch(batch_id: str) -> None:
    settings = load_settings()
    with target_connection(settings) as connection:
        with connection.cursor() as cursor:
            cursor.execute(
                "DELETE FROM stg_sinh_vien WHERE batch_id = %s", (batch_id,)
            )
            cursor.execute(
                "DELETE FROM stg_thanh_toan WHERE batch_id = %s", (batch_id,)
            )
        connection.commit()


@pytest.fixture()
def batch_id() -> Iterator[str]:
    value = str(uuid.uuid4())
    yield value
    _cleanup_batch(value)


def _fetch_students(batch_id: str) -> list[dict]:
    with target_connection(load_settings()) as connection:
        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT row_no, ma_sv_raw, raw_line FROM stg_sinh_vien "
                "WHERE batch_id = %s ORDER BY row_no",
                (batch_id,),
            )
            return list(cursor.fetchall())


def _fetch_payments(batch_id: str) -> list[dict]:
    with target_connection(load_settings()) as connection:
        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT row_no, ma_giao_dich_raw, so_tien_raw, raw_json "
                "FROM stg_thanh_toan WHERE batch_id = %s ORDER BY row_no",
                (batch_id,),
            )
            return list(cursor.fetchall())


def _source_payment_count(settings: Settings) -> int:
    with source_connection(settings) as connection:
        with connection.cursor() as cursor:
            cursor.execute("SELECT COUNT(*) AS total FROM thanh_toan")
            return int(cursor.fetchone()["total"])


def test_extract_students_happy_path(tmp_path: Path, batch_id: str) -> None:
    settings = _settings_for_csv(tmp_path, HEADER + "\n".join(VALID_ROWS) + "\n")

    inserted = extract_students(batch_id, settings)

    assert inserted == 3
    rows = _fetch_students(batch_id)
    assert [row["row_no"] for row in rows] == [1, 2, 3]
    assert rows[0]["ma_sv_raw"] == " sv-1 "
    assert rows[0]["raw_line"].startswith(" sv-1 ,")
    landing = (
        settings.paths.artifacts_dir
        / f"run_{batch_id}"
        / "landing"
        / "students.csv"
    )
    assert landing.read_bytes() == settings.paths.student_csv.read_bytes()


def test_extract_students_missing_header(tmp_path: Path, batch_id: str) -> None:
    settings = _settings_for_csv(tmp_path, "\n".join(VALID_ROWS) + "\n")

    with pytest.raises(ExtractError) as excinfo:
        extract_students(batch_id, settings)

    assert "INVALID_HEADER" in str(excinfo.value)
    assert _fetch_students(batch_id) == []


def test_extract_students_empty_file(tmp_path: Path, batch_id: str) -> None:
    settings = _settings_for_csv(tmp_path, b"")

    with pytest.raises(ExtractError) as excinfo:
        extract_students(batch_id, settings)

    assert "INVALID_HEADER" in str(excinfo.value)
    assert _fetch_students(batch_id) == []


def test_extract_students_utf8_bom(tmp_path: Path, batch_id: str) -> None:
    content = (chr(0xFEFF) + HEADER + "\n".join(VALID_ROWS[:2]) + "\n").encode("utf-8")
    settings = _settings_for_csv(tmp_path, content)

    inserted = extract_students(batch_id, settings)

    assert inserted == 2
    rows = _fetch_students(batch_id)
    assert [row["ma_sv_raw"] for row in rows] == [" sv-1 ", "SV-002"]


def test_extract_students_wrong_delimiter(tmp_path: Path, batch_id: str) -> None:
    content = (
        HEADER.replace(",", ";")
        + VALID_ROWS[0].replace(",", ";")
        + "\n"
    )
    settings = _settings_for_csv(tmp_path, content)

    with pytest.raises(ExtractError) as excinfo:
        extract_students(batch_id, settings)

    assert "INVALID_HEADER" in str(excinfo.value)
    assert _fetch_students(batch_id) == []


def test_extract_students_invalid_encoding(tmp_path: Path, batch_id: str) -> None:
    content = (
        HEADER.encode("utf-8")
        + "SV001,Nguyễn Văn An".encode("utf-8")
        + b",\xff\xfe\n"
    )
    settings = _settings_for_csv(tmp_path, content)

    with pytest.raises(ExtractError) as excinfo:
        extract_students(batch_id, settings)

    assert "INVALID_ENCODING" in str(excinfo.value)


def test_extract_students_db_down(tmp_path: Path, batch_id: str) -> None:
    settings = _settings_for_csv(tmp_path, HEADER + VALID_ROWS[0] + "\n")
    settings = replace(settings, db=replace(settings.db, port=1))

    with pytest.raises(ExtractError) as excinfo:
        extract_students(batch_id, settings)

    assert "DB_UNAVAILABLE" in str(excinfo.value)


def test_extract_payments_happy_path(tmp_path: Path, batch_id: str) -> None:
    base = load_settings()
    settings = replace(
        base,
        paths=replace(base.paths, artifacts_dir=tmp_path / "artifacts"),
    )
    expected = _source_payment_count(settings)

    inserted = extract_payments(batch_id, settings)

    assert inserted == expected == 60
    rows = _fetch_payments(batch_id)
    assert [row["row_no"] for row in rows] == list(range(1, 61))
    landing = (
        settings.paths.artifacts_dir
        / f"run_{batch_id}"
        / "landing"
        / "payments.jsonl"
    )
    lines = landing.read_text(encoding="utf-8").splitlines()
    assert len(lines) == 60
    first = json.loads(lines[0])
    assert tuple(sorted(first)) == tuple(sorted(PAYMENT_SOURCE_COLUMNS))
    expected_keys = set(PAYMENT_SOURCE_COLUMNS)
    assert all(set(json.loads(row["raw_json"])) == expected_keys for row in rows)

    raw_ids = [json.loads(row["raw_json"])["ma_giao_dich"] for row in rows]
    raw_amounts = [json.loads(row["raw_json"])["so_tien"] for row in rows]
    assert "GD12A" in raw_ids
    assert "-500000" in raw_amounts


def test_extract_payments_db_down() -> None:
    base = load_settings()
    settings = replace(base, db=replace(base.db, port=1))

    with pytest.raises(ExtractError) as excinfo:
        extract_payments(str(uuid.uuid4()), settings)

    assert "DB_UNAVAILABLE" in str(excinfo.value)
