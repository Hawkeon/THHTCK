"""CSV rows with more cells than the header are rejected, not truncated (bug 3).

``extract._parse_student_csv`` keeps the source line verbatim and pads short
rows; ``dict(zip(...))`` used to drop extra cells silently. Transform now
re-parses ``raw_line`` and emits ``INVALID_CSV_ROW`` before any business
validation, so the reject reaches ``etl_reject``, ``rejects.csv`` and
``dq_report.reject_by_code``.
"""

from __future__ import annotations

import json
import uuid
from dataclasses import replace
from pathlib import Path

import pytest

from etl.batch import get_batch
from etl.config import Settings
from etl.db import target_connection
from etl.pipeline import run
from etl.transform import transform_students

pytestmark = [pytest.mark.integration, pytest.mark.usefixtures("database")]

STUDENT_INSERT = """
INSERT INTO stg_sinh_vien
  (batch_id, row_no, ma_sv_raw, ho_ten_raw, ngay_sinh_raw, email_raw,
   lop_raw, khoa_raw, updated_at_raw, raw_line)
VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
"""

FIXED_BATCH = uuid.UUID("33333333-3333-4333-8333-333333333333")
NEW_STUDENT = "SV097"

HEADER = "ma_sv,ho_ten,ngay_sinh,email,lop,khoa,updated_at\n"
VALID_ROW = (
    "SV097,Nguyễn Văn An,15/03/2004,an@example.edu.vn,"
    "CNTT01,CNTT,2025-01-10 08:00:00"
)
EXTRA_ROW = VALID_ROW.replace("SV097", "SV098") + ",GHI_CHU"


@pytest.fixture()
def batch_id(settings: Settings):
    value = str(uuid.uuid4())
    yield value
    _purge(settings, value)


def _purge(settings: Settings, batch_id: str) -> None:
    with target_connection(settings, autocommit=True) as connection:
        with connection.cursor() as cursor:
            cursor.execute(
                "DELETE FROM stg_sinh_vien WHERE batch_id = %s", (batch_id,)
            )
            cursor.execute(
                "DELETE FROM stg_thanh_toan WHERE batch_id = %s", (batch_id,)
            )
            cursor.execute(
                "DELETE FROM etl_reject WHERE batch_id = %s", (batch_id,)
            )
            cursor.execute("DELETE FROM etl_batch WHERE batch_id = %s", (batch_id,))
            cursor.execute(
                "DELETE FROM dim_sinh_vien WHERE ma_sv = %s", (NEW_STUDENT,)
            )


def _insert_student_row(
    settings: Settings,
    batch_id: str,
    *,
    row_no: int,
    values: tuple[str, ...],
    raw_line: str,
) -> None:
    padded = list(values) + [""] * (7 - len(values))
    with target_connection(settings, autocommit=True) as connection:
        with connection.cursor() as cursor:
            cursor.execute(
                STUDENT_INSERT,
                (batch_id, row_no, *padded, raw_line),
            )


def test_extra_cell_row_is_rejected_not_truncated(settings, batch_id) -> None:
    _insert_student_row(
        settings,
        batch_id,
        row_no=1,
        values=VALID_ROW.replace("SV097", "SV098").split(","),
        raw_line=EXTRA_ROW,
    )

    result = transform_students(batch_id, settings)

    assert result.input_count == 1
    assert result.valid_count == 0
    assert result.reject_count == 1
    reject = result.rejects[0]
    assert reject.rule_code == "INVALID_CSV_ROW"
    assert reject.disposition == "REJECTED"
    assert reject.source == "CSV"
    assert reject.row_no == 1
    assert "8" in reject.reason and "7" in reject.reason
    assert reject.raw["raw_line"] == EXTRA_ROW


def test_short_row_is_padded_not_rejected_by_cell_count(settings, batch_id) -> None:
    # Extract pads the missing cell with "", so the row fails business
    # validation (missing updated_at) — never INVALID_CSV_ROW.
    raw_line = "SV002,Trần Thị Bình,15/03/2004,b@example.edu.vn"
    _insert_student_row(
        settings,
        batch_id,
        row_no=1,
        values=("SV002", "Trần Thị Bình", "15/03/2004", "b@example.edu.vn"),
        raw_line=raw_line,
    )

    result = transform_students(batch_id, settings)

    assert result.reject_count == 1
    assert result.rejects[0].rule_code == "MISSING_REQUIRED_FIELD"
    assert result.rejects[0].rule_code != "INVALID_CSV_ROW"


def test_quoted_comma_row_is_not_rejected_by_cell_count(settings, batch_id) -> None:
    raw_line = (
        '"SV003","Lê, Văn",15/03/2004,c@example.edu.vn,'
        "CNTT,CNTT,2025-01-10 08:00:00"
    )
    _insert_student_row(
        settings,
        batch_id,
        row_no=1,
        values=(
            "SV003",
            "Lê, Văn",
            "15/03/2004",
            "c@example.edu.vn",
            "CNTT",
            "CNTT",
            "2025-01-10 08:00:00",
        ),
        raw_line=raw_line,
    )

    result = transform_students(batch_id, settings)

    assert result.valid_count == 1
    assert result.reject_count == 0


def test_pipeline_exports_invalid_csv_row(
    settings: Settings,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    batch_id = str(FIXED_BATCH)
    _purge(settings, batch_id)
    monkeypatch.setattr("etl.pipeline.uuid.uuid4", lambda: FIXED_BATCH)

    csv_path = tmp_path / "sinh_vien.csv"
    csv_path.write_text(HEADER + VALID_ROW + "\n" + EXTRA_ROW + "\n", encoding="utf-8")
    patched = replace(
        settings,
        paths=replace(
            settings.paths,
            student_csv=csv_path,
            artifacts_dir=tmp_path / "artifacts",
        ),
    )

    try:
        assert run(settings=patched) == 0

        run_dir = patched.paths.artifacts_dir / f"run_{batch_id}"
        report = json.loads((run_dir / "dq_report.json").read_text(encoding="utf-8"))
        assert report["reject_by_code"]["INVALID_CSV_ROW"] == 1

        rejects_csv = (run_dir / "rejects.csv").read_text(encoding="utf-8")
        assert "INVALID_CSV_ROW" in rejects_csv

        with target_connection(settings) as connection:
            with connection.cursor() as cursor:
                cursor.execute(
                    "SELECT COUNT(*) AS n FROM etl_reject "
                    "WHERE batch_id = %s AND rule_code = %s",
                    (batch_id, "INVALID_CSV_ROW"),
                )
                assert int(cursor.fetchone()["n"]) == 1

        batch = get_batch(batch_id, settings)
        assert batch is not None and batch["status"] == "SUCCESS"
    finally:
        _purge(settings, batch_id)
