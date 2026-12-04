"""Multi-line quoted CSV records (BUG 6).

Extract parses the whole decoded file as logical CSV records, so a quoted
field containing LF/CRLF stays inside one record. Transform re-parses the
stored ``raw_line`` with the same helper, so the layers cannot disagree.
Malformed data (for example an unterminated quote) is preserved as a staging
row and rejected as ``INVALID_CSV_ROW``; it never aborts the batch.
"""

from __future__ import annotations

import uuid
from dataclasses import replace
from pathlib import Path
from typing import Iterator

import pytest

from etl.config import Settings, load_settings
from etl.csv_utils import pad_cells, parse_record, split_records
from etl.db import target_connection
from etl.extract import extract_students
from etl.transform import transform_students

HEADER = "ma_sv,ho_ten,ngay_sinh,email,lop,khoa,updated_at\n"


def _write_csv(tmp_path: Path, content: str) -> Path:
    path = tmp_path / "sinh_vien.csv"
    path.write_text(content, encoding="utf-8", newline="")
    return path


def _settings_for_csv(tmp_path: Path, content: str) -> Settings:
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
        connection.commit()


@pytest.fixture()
def batch_id() -> Iterator[str]:
    value = str(uuid.uuid4())
    yield value
    _cleanup_batch(value)


def _fetch_rows(batch_id: str) -> list[dict]:
    with target_connection(load_settings()) as connection:
        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT row_no, ma_sv_raw, ho_ten_raw, raw_line "
                "FROM stg_sinh_vien WHERE batch_id = %s ORDER BY row_no",
                (batch_id,),
            )
            return list(cursor.fetchall())


# --- shared helper (no DB) -------------------------------------------------


def test_split_records_keeps_embedded_newlines() -> None:
    text = (
        "a,b\r\n"
        '"1","Nguyễn\nVăn An"\r\n'
        '  \n'
        '"2","Lê, Văn"\r\n'
    )

    records = split_records(text)

    assert records == [
        "a,b",
        '"1","Nguyễn\nVăn An"',
        "  ",
        '"2","Lê, Văn"',
    ]


def test_parse_record_handles_quoted_comma_and_extra_cell() -> None:
    record = parse_record('SV001,"Lê, Văn",x,y')

    assert not record.is_malformed
    assert record.cells == ("SV001", "Lê, Văn", "x", "y")
    assert record.cell_count == 4


def test_parse_record_reports_strict_error_for_unterminated_quote() -> None:
    record = parse_record('SV001,"Lê Văn')

    assert record.is_malformed
    assert record.cell_count is None
    assert record.raw == 'SV001,"Lê Văn'


def test_pad_cells_only_pads_short_records() -> None:
    assert pad_cells(("a", "b"), 4) == ("a", "b", "", "")
    assert pad_cells(("a", "b", "c", "d", "e"), 4) == (
        "a",
        "b",
        "c",
        "d",
        "e",
    )


# --- extract + transform on the shared DB ---------------------------------


@pytest.mark.integration
def test_multiline_quoted_name_is_one_record(
    tmp_path: Path, batch_id: str
) -> None:
    content = (
        HEADER
        + 'SV900,"Nguyễn\nVăn An",15/03/2004,an@example.edu.vn,'
        "CNTT01,CNTT,2025-01-10 08:00:00\n"
        + "SV901,Trần Thị Bình,16/03/2004,binh@example.edu.vn,"
        "CNTT02,CNTT,2025-01-10 08:00:00\n"
    )
    settings = _settings_for_csv(tmp_path, content)

    inserted = extract_students(batch_id, settings)

    assert inserted == 2
    rows = _fetch_rows(batch_id)
    assert [row["row_no"] for row in rows] == [1, 2]
    assert [row["ma_sv_raw"] for row in rows] == ["SV900", "SV901"]
    assert rows[0]["ho_ten_raw"] == "Nguyễn\nVăn An"
    assert rows[0]["raw_line"] == (
        'SV900,"Nguyễn\nVăn An",15/03/2004,an@example.edu.vn,'
        "CNTT01,CNTT,2025-01-10 08:00:00"
    )
    assert rows[1]["raw_line"].startswith("SV901,")

    result = transform_students(batch_id, settings)
    assert result.input_count == 2
    assert result.valid_count == 2
    assert result.reject_count == 0


@pytest.mark.integration
def test_multiline_record_with_quoted_comma_is_accepted(
    tmp_path: Path, batch_id: str
) -> None:
    content = (
        HEADER
        + 'SV902,"Lê, Văn\nAn",15/03/2004,le@example.edu.vn,'
        "CNTT03,CNTT,2025-01-10 08:00:00\n"
    )
    settings = _settings_for_csv(tmp_path, content)

    assert extract_students(batch_id, settings) == 1
    result = transform_students(batch_id, settings)

    assert result.valid_count == 1
    assert result.reject_count == 0
    assert result.valid[0].ho_ten == "Lê, Văn An"


@pytest.mark.integration
def test_multiline_record_with_extra_cell_is_rejected(
    tmp_path: Path, batch_id: str
) -> None:
    raw = (
        'SV903,"Nguyễn\nVăn An",15/03/2004,an@example.edu.vn,'
        "CNTT04,CNTT,2025-01-10 08:00:00,GHI_CHU"
    )
    settings = _settings_for_csv(tmp_path, HEADER + raw + "\n")

    assert extract_students(batch_id, settings) == 1
    result = transform_students(batch_id, settings)

    assert result.valid_count == 0
    assert result.reject_count == 1
    reject = result.rejects[0]
    assert reject.rule_code == "INVALID_CSV_ROW"
    assert reject.raw["raw_line"] == raw
    assert "8" in reject.reason and "7" in reject.reason


@pytest.mark.integration
def test_unterminated_quote_is_preserved_and_rejected_not_fatal(
    tmp_path: Path, batch_id: str
) -> None:
    # The unterminated record consumes the remaining physical lines as one
    # malformed logical record; the valid row before it still lands.
    content = (
        HEADER
        + "SV904,Trần Văn Bình,15/03/2004,binh@example.edu.vn,"
        "CNTT05,CNTT,2025-01-10 08:00:00\n"
        + 'SV905,"Nguyễn Văn An,16/03/2004,an@example.edu.vn,'
        "CNTT06,CNTT,2025-01-10 08:00:00\n"
        + "SV906,Lê Hữu Chi,17/03/2004,chi@example.edu.vn,"
        "CNTT07,CNTT,2025-01-10 08:00:00\n"
    )
    settings = _settings_for_csv(tmp_path, content)

    assert extract_students(batch_id, settings) == 2
    rows = _fetch_rows(batch_id)
    assert [row["row_no"] for row in rows] == [1, 2]
    assert rows[1]["ma_sv_raw"] == ""
    assert "SV905" in rows[1]["raw_line"]
    assert "SV906" in rows[1]["raw_line"]
    assert "\n" in rows[1]["raw_line"]

    result = transform_students(batch_id, settings)

    assert result.input_count == 2
    assert result.valid_count == 1
    assert result.reject_count == 1
    reject = result.rejects[0]
    assert reject.rule_code == "INVALID_CSV_ROW"
    assert reject.raw["raw_line"] == rows[1]["raw_line"]
