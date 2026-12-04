"""Contract tests for ``etl.extract`` (stream A).

Sources: ``docs/contracts.md`` §4 (staging columns), §9 (fatal codes),
§11 (artifacts); ``NEN_CHUNG.md`` §5.1/§5.2; ``GIAO_VIEC_A.md`` step 5, step 6
and the A07 test table.

Black-box: only the two public extract functions are imported. The tests assert
return values and the state of ``edu_dw.stg_sinh_vien`` / ``stg_thanh_toan``.
"""

from __future__ import annotations

import csv
import json
import time

import pytest

from etl.errors import ConfigError, ExtractError
from etl.extract import extract_payments, extract_students

from conftest import (
    STUDENT_HEADER,
    connect,
    db_settings,
    remove_run_artifacts,
    settings_with_db_port,
    settings_with_paths,
    source_table_exists,
    unique_batch_id,
    write_student_csv,
)

# Dirty-but-valid values: extraction must not normalize anything.
DIRTY_STUDENT_ROWS = [
    (" sv-1 ", " Nguyễn  Văn  An ", "15/03/2004", " A@B.COM ", " CNTT01 ", "CNTT", "2025-01-01 10:00:00"),
    ("SV002", "Trần Thị Bình", "2004-03-15", "binh@example.edu.vn", "CNTT01", "CNTT", "2025-01-02 10:00:00"),
    ("SV003", "Lê Văn Cường", "15-03-2004", "", "CNTT02", "CNTT", "2025-01-03 10:00:00"),
]


def _staging_student_count(db, batch_id: str) -> int:
    with db.cursor() as cursor:
        cursor.execute(
            "SELECT COUNT(*) AS n FROM stg_sinh_vien WHERE batch_id = %s",
            (batch_id,),
        )
        return int(cursor.fetchone()["n"])


def _staging_payment_count(db, batch_id: str) -> int:
    with db.cursor() as cursor:
        cursor.execute(
            "SELECT COUNT(*) AS n FROM stg_thanh_toan WHERE batch_id = %s",
            (batch_id,),
        )
        return int(cursor.fetchone()["n"])


@pytest.mark.integration
def test_extract_students_inserts_exactly_n_raw_rows(qa, settings, tmp_path) -> None:
    """contracts §4.1 + §5.1: batch_id, row_no from 1, raw values untouched.

    GIAO_VIEC_A step 5.9: return value is the number of inserted staging rows;
    step 5 note: ``ma_sv_raw`` must stay ``" sv-1 "``.
    """
    csv_path = write_student_csv(tmp_path / "sinh_vien.csv", DIRTY_STUDENT_ROWS)
    config = settings_with_paths(settings, csv_path, tmp_path / "artifacts")

    inserted = extract_students(qa.batch_id, config)

    assert inserted == len(DIRTY_STUDENT_ROWS)
    with qa.db.cursor() as cursor:
        cursor.execute(
            "SELECT row_no, ma_sv_raw, ho_ten_raw, email_raw, raw_line "
            "FROM stg_sinh_vien WHERE batch_id = %s ORDER BY row_no",
            (qa.batch_id,),
        )
        rows = cursor.fetchall()
    assert [row["row_no"] for row in rows] == [1, 2, 3]
    assert rows[0]["ma_sv_raw"] == " sv-1 "
    assert rows[0]["ho_ten_raw"] == " Nguyễn  Văn  An "
    assert rows[0]["email_raw"] == " A@B.COM "
    assert rows[0]["raw_line"]  # raw CSV line must be preserved


@pytest.mark.integration
def test_extract_students_wrong_header_raises_and_inserts_nothing(qa, settings, tmp_path) -> None:
    """contracts §9 INVALID_HEADER (Fatal) + GIAO_VIEC_A step 5.4.

    DoD: bad header -> ExtractError, no row inserted.
    """
    bad_header = ("ma_sv", "ho_ten", "ngay_sinh", "email", "lop", "khoa")
    csv_path = write_student_csv(
        tmp_path / "sinh_vien.csv", DIRTY_STUDENT_ROWS, header=bad_header
    )
    config = settings_with_paths(settings, csv_path, tmp_path / "artifacts")

    with pytest.raises(ExtractError) as excinfo:
        extract_students(qa.batch_id, config)

    assert "INVALID_HEADER" in str(excinfo.value)
    assert _staging_student_count(qa.db, qa.batch_id) == 0


@pytest.mark.integration
def test_extract_students_empty_file_raises(qa, settings, tmp_path) -> None:
    """GIAO_VIEC_A A07 test table: file 0 byte -> ExtractError."""
    csv_path = tmp_path / "sinh_vien.csv"
    csv_path.write_bytes(b"")
    config = settings_with_paths(settings, csv_path, tmp_path / "artifacts")

    with pytest.raises(ExtractError):
        extract_students(qa.batch_id, config)

    assert _staging_student_count(qa.db, qa.batch_id) == 0


@pytest.mark.integration
def test_extract_students_reads_utf8_sig_bom(qa, settings, tmp_path) -> None:
    """contracts §9 INVALID_ENCODING context + GIAO_VIEC_A step 5.2/A07.

    A BOM (UTF-8-SIG) file must read fine with no column-name errors.
    """
    rows = DIRTY_STUDENT_ROWS[:2]
    csv_path = write_student_csv(
        tmp_path / "sinh_vien_bom.csv", rows, encoding="utf-8-sig"
    )
    config = settings_with_paths(settings, csv_path, tmp_path / "artifacts")

    inserted = extract_students(qa.batch_id, config)

    assert inserted == 2
    with qa.db.cursor() as cursor:
        cursor.execute(
            "SELECT ma_sv_raw FROM stg_sinh_vien WHERE batch_id = %s ORDER BY row_no",
            (qa.batch_id,),
        )
        values = [row["ma_sv_raw"] for row in cursor.fetchall()]
    assert values == [" sv-1 ", "SV002"]


@pytest.mark.integration
def test_extract_students_wrong_delimiter_inserts_nothing(qa, settings, tmp_path) -> None:
    """GIAO_VIEC_A A07 test table: delimiter ``;`` -> ExtractError, no rows."""
    csv_path = write_student_csv(
        tmp_path / "sinh_vien_semicolon.csv", DIRTY_STUDENT_ROWS, delimiter=";"
    )
    config = settings_with_paths(settings, csv_path, tmp_path / "artifacts")

    with pytest.raises(ExtractError):
        extract_students(qa.batch_id, config)

    assert _staging_student_count(qa.db, qa.batch_id) == 0


@pytest.mark.integration
def test_extract_students_unreadable_encoding_is_fatal(qa, settings, tmp_path) -> None:
    """contracts §9 INVALID_ENCODING (Fatal): unreadable file stops the batch.

    Assumption A-06 in tests/qa/README.md: the implementation wraps the decode
    failure in ExtractError("INVALID_ENCODING: ...") instead of leaking
    UnicodeDecodeError.
    """
    csv_path = tmp_path / "sinh_vien_broken.csv"
    header = ",".join(STUDENT_HEADER).encode("utf-8")
    csv_path.write_bytes(header + b"\n\xff\xfe\xfa broken row\n")
    config = settings_with_paths(settings, csv_path, tmp_path / "artifacts")

    with pytest.raises(ExtractError) as excinfo:
        extract_students(qa.batch_id, config)

    assert "INVALID_ENCODING" in str(excinfo.value)
    assert _staging_student_count(qa.db, qa.batch_id) == 0


@pytest.mark.integration
def test_extract_students_writes_landing_file(qa, settings, tmp_path) -> None:
    """contracts §11: artifacts/run_<batch_id>/landing/students.csv.

    GIAO_VIEC_A step 5.6 copies the source file before loading; A DoD requires
    landing files to exist and match the row count.
    """
    csv_path = write_student_csv(tmp_path / "sinh_vien.csv", DIRTY_STUDENT_ROWS[:2])
    artifacts_dir = tmp_path / "artifacts"
    config = settings_with_paths(settings, csv_path, artifacts_dir)

    extract_students(qa.batch_id, config)

    landing = artifacts_dir / f"run_{qa.batch_id}" / "landing" / "students.csv"
    assert landing.is_file()
    with landing.open(encoding="utf-8-sig", newline="") as handle:
        parsed = list(csv.reader(handle))
    assert tuple(parsed[0]) == STUDENT_HEADER
    assert len(parsed) - 1 == 2


@pytest.mark.integration
def test_extract_payments_reads_source_into_staging(qa, settings) -> None:
    """contracts §4.2/§11 + GIAO_VIEC_A step 6: raw rows, raw_json, JSONL landing.

    Skips when stream A's source schema/seed is not present in this workspace,
    because the QA worktree intentionally ships without it.
    """
    if not source_table_exists():
        pytest.skip("payment_db.thanh_toan does not exist yet (stream A not merged)")

    source = connect(db_settings().source_db)
    try:
        with source.cursor() as cursor:
            cursor.execute("SELECT COUNT(*) AS n FROM thanh_toan")
            source_count = int(cursor.fetchone()["n"])
    finally:
        source.close()
    if source_count == 0:
        pytest.skip("payment_db.thanh_toan is empty (stream A seed not loaded)")

    try:
        inserted = extract_payments(qa.batch_id, settings)

        assert inserted == source_count
        assert _staging_payment_count(qa.db, qa.batch_id) == source_count
        with qa.db.cursor() as cursor:
            cursor.execute(
                "SELECT row_no, ma_giao_dich_raw, raw_json FROM stg_thanh_toan "
                "WHERE batch_id = %s ORDER BY row_no",
                (qa.batch_id,),
            )
            rows = cursor.fetchall()
        assert [row["row_no"] for row in rows] == list(range(1, source_count + 1))
        assert isinstance(json.loads(rows[0]["raw_json"]), dict)

        landing = (
            settings.paths.artifacts_dir
            / f"run_{qa.batch_id}"
            / "landing"
            / "payments.jsonl"
        )
        assert landing.is_file()
        lines = [line for line in landing.read_text(encoding="utf-8").splitlines() if line]
        assert len(lines) == source_count
        assert all(isinstance(json.loads(line), dict) for line in lines)
    finally:
        remove_run_artifacts(settings.paths.artifacts_dir, [qa.batch_id])


@pytest.mark.integration
def test_extract_payments_source_down_fails_fast(settings) -> None:
    """contracts §9 DB_UNAVAILABLE (Fatal) + GIAO_VIEC_A step 6.5/A07.

    Settings point at a closed port; the call must fail clearly and not hang.
    Accepts ExtractError (translated) or ConfigError (etl.db raise) as the
    work-order test table allows both.
    """
    config = settings_with_db_port(settings, 3307)

    started = time.monotonic()
    with pytest.raises((ExtractError, ConfigError)) as excinfo:
        extract_payments(unique_batch_id(), config)
    elapsed = time.monotonic() - started

    assert elapsed < 15, f"DB-down path hung for {elapsed:.1f}s"
    if isinstance(excinfo.value, ExtractError):
        assert "DB_UNAVAILABLE" in str(excinfo.value)


@pytest.mark.integration
def test_extract_students_missing_csv_is_fatal(qa, settings, tmp_path) -> None:
    """contracts §9 INVALID_ENCODING: a source file that cannot be read is fatal.

    Assumption A-07 in tests/qa/README.md: a missing configured path is reported
    as an ExtractError rather than a raw OSError.
    """
    config = settings_with_paths(
        settings, tmp_path / "does_not_exist.csv", tmp_path / "artifacts"
    )

    with pytest.raises(ExtractError):
        extract_students(qa.batch_id, config)

    assert _staging_student_count(qa.db, qa.batch_id) == 0
