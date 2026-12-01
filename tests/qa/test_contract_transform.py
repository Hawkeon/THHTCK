"""Contract tests for ``etl.transform`` and ``etl.dq`` (stream B).

Sources: ``docs/contracts.md`` §6 (signatures/return convention), §8 (error
classification), §9 (reject codes), §10.2 (dedup), §10.4 (orphan), §10.5
(required fields); ``GIAO_VIEC_B.md`` step 3-6 and DoD.

``build_dq_report`` / ``rejects_to_rows`` are pure, so their tests construct
models directly and need no database.
"""

from __future__ import annotations

import json
from datetime import datetime
from typing import Any

import pytest

from etl.dq import build_dq_report, rejects_to_rows
from etl.models import RejectRecord, TransformResult
from etl.transform import transform_payments, transform_students

from conftest import (
    insert_staging_payment,
    insert_staging_student,
    make_payment,
    make_student,
)

STUDENT_ROW_DEFAULTS: dict[str, Any] = {
    "ho_ten_raw": "Nguyễn Văn An",
    "ngay_sinh_raw": "15/03/2004",
    "email_raw": "an@example.edu.vn",
    "lop_raw": "CNTT01",
    "khoa_raw": "CNTT",
    "updated_at_raw": "2025-01-01 10:00:00",
}

PAYMENT_ROW_DEFAULTS: dict[str, Any] = {
    "ma_giao_dich_raw": "GD000001",
    "ma_sv_raw": "SV101",
    "so_tien_raw": "1500000",
    "ngay_thanh_toan_raw": "15/01/2025",
    "hoc_ky_raw": "HK1-2025",
    "trang_thai_raw": "success",
    "updated_at_raw": "2025-01-01 10:00:00",
}


def _insert_student_row(qa, row_no: int, *, ma_sv_raw: str = "SV101", **overrides: Any) -> None:
    """Write one raw stg_sinh_vien row exactly as stream A would (contracts §4.1)."""
    values = {**STUDENT_ROW_DEFAULTS, "ma_sv_raw": ma_sv_raw, **overrides}
    insert_staging_student(qa.db, qa.batch_id, row_no, values)


def _insert_payment_row(qa, row_no: int, **overrides: Any) -> None:
    """Write one raw stg_thanh_toan row exactly as stream A would (contracts §4.2)."""
    values = {**PAYMENT_ROW_DEFAULTS, **overrides}
    insert_staging_payment(qa.db, qa.batch_id, row_no, values)


def _snapshot(result: TransformResult) -> tuple[list[tuple[Any, ...]], list[tuple[Any, ...]]]:
    valid = sorted(
        (
            student.ma_sv,
            student.ho_ten,
            student.ngay_sinh.isoformat(),
            student.email,
            student.lop,
            student.khoa,
            str(student.source_updated_at),
        )
        for student in result.valid
    )
    rejects = sorted(
        (
            reject.source,
            reject.rule_code,
            reject.disposition,
            reject.row_no,
            reject.reason,
        )
        for reject in result.rejects
    )
    return valid, rejects


# ---------------------------------------------------------------------------
# TransformResult invariant (models.py docstring, contracts §6 return convention)
# ---------------------------------------------------------------------------


def test_transform_result_finalize_recomputes_counts() -> None:
    """contracts §6: ``transform_*`` returns a ``TransformResult`` already finalized.

    ``etl/models.py`` documents ``finalize()`` as recomputing counts from the
    lists, so stale counts must be corrected and the input invariant must hold.
    """
    result = TransformResult(
        valid=[make_student("SV101")],
        rejects=[
            RejectRecord(
                source="CSV",
                raw={"ma_sv_raw": "SV102"},
                rule_code="INVALID_DATE",
                reason="31/02/2024 does not exist",
                disposition="REJECTED",
                row_no=2,
            )
        ],
        input_count=2,
        valid_count=99,
        reject_count=99,
    )

    returned = result.finalize()

    assert returned is result
    assert result.valid_count == 1
    assert result.reject_count == 1
    assert result.input_count == result.valid_count + result.reject_count


# ---------------------------------------------------------------------------
# Dedup — contracts §10.2: sort source_updated_at DESC, row_no DESC
# ---------------------------------------------------------------------------


@pytest.mark.integration
def test_dedup_keeps_newest_source_updated_at(qa) -> None:
    """contracts §10.2 + GIAO_VIEC_B step 3: keep newest, log the old one.

    Reject must be ``DUPLICATE``/``SUPERSEDED`` and its reason must name the
    kept ``row_no`` (B04: "reason ghi rõ bản được giữ (kept row_no=...)").
    """
    _insert_student_row(qa, 1, updated_at_raw="2025-01-01 10:00:00")
    _insert_student_row(qa, 2, updated_at_raw="2025-02-01 10:00:00")

    result = transform_students(qa.batch_id)

    assert result.input_count == 2
    assert result.valid_count == 1
    assert result.reject_count == 1
    assert result.valid[0].source_updated_at == datetime(2025, 2, 1, 10, 0, 0)
    reject = result.rejects[0]
    assert reject.rule_code == "DUPLICATE"
    assert reject.disposition == "SUPERSEDED"
    assert reject.row_no == 1  # the superseded row
    assert "row_no=2" in reject.reason  # the kept row is named
    assert result.input_count == result.valid_count + result.reject_count


@pytest.mark.integration
def test_dedup_tie_keeps_higher_row_no(qa) -> None:
    """contracts §10.2: tie-break order is ``source_updated_at DESC, row_no DESC``."""
    _insert_student_row(qa, 1, updated_at_raw="2025-03-01 09:00:00")
    _insert_student_row(qa, 2, updated_at_raw="2025-03-01 09:00:00")

    result = transform_students(qa.batch_id)

    assert result.valid_count == 1
    assert result.reject_count == 1
    reject = result.rejects[0]
    assert reject.rule_code == "DUPLICATE"
    assert reject.disposition == "SUPERSEDED"
    assert reject.row_no == 1
    assert "row_no=2" in reject.reason  # higher row_no wins


@pytest.mark.integration
def test_null_updated_at_is_missing_required_field(qa) -> None:
    """contracts §10.5: ``updated_at`` is required for CSV, so a null value is
    rejected with MISSING_REQUIRED_FIELD before dedup runs.

    Assumption A-02 in tests/qa/README.md is resolved in favour of §10.5: the
    §10.2 null-tie-break clause is defensive documentation for a state that
    cannot be reached from staging, not an accepted input.
    """
    _insert_student_row(qa, 1, updated_at_raw=None)
    _insert_student_row(qa, 2, updated_at_raw=None)

    result = transform_students(qa.batch_id)

    assert result.input_count == 2
    assert result.valid_count == 0
    assert result.reject_count == 2
    assert all(reject.rule_code == "MISSING_REQUIRED_FIELD" for reject in result.rejects)
    assert all(reject.disposition == "REJECTED" for reject in result.rejects)
    assert sorted(reject.row_no for reject in result.rejects) == [1, 2]


# ---------------------------------------------------------------------------
# Validation — contracts §9 + §10.5
# ---------------------------------------------------------------------------


@pytest.mark.integration
def test_missing_required_ma_sv_is_rejected(qa) -> None:
    """contracts §10.5: ``ma_sv`` is required for CSV; §9 MISSING_REQUIRED_FIELD.

    GIAO_VIEC_A mock-data table: missing ``ma_sv`` -> MISSING_REQUIRED_FIELD
    (the required-field check runs before normalization, GIAO_VIEC_B step 4).
    """
    _insert_student_row(qa, 1, ma_sv_raw="")

    result = transform_students(qa.batch_id)

    assert result.valid_count == 0
    assert result.reject_count == 1
    reject = result.rejects[0]
    assert reject.rule_code == "MISSING_REQUIRED_FIELD"
    assert reject.disposition == "REJECTED"
    assert reject.row_no == 1


@pytest.mark.integration
def test_payment_for_unknown_student_is_orphan(qa) -> None:
    """contracts §10.4 + §9 ORPHAN_STUDENT; GIAO_VIEC_B step 5.

    ``SV999`` is not in ``known_student_ids``, so the payment row is rejected.
    """
    _insert_payment_row(qa, 1, ma_sv_raw="SV999", ma_giao_dich_raw="GD000123")

    result = transform_payments(qa.batch_id, known_student_ids={"SV101"})

    assert result.valid_count == 0
    assert result.reject_count == 1
    reject = result.rejects[0]
    assert reject.rule_code == "ORPHAN_STUDENT"
    assert reject.disposition == "REJECTED"
    assert reject.row_no == 1


@pytest.mark.integration
def test_future_payment_date_is_rejected(qa) -> None:
    """contracts §9 FUTURE_DATE (Ngày > hôm nay) -> reject.

    Assumption A-03 in tests/qa/README.md: the future check applies to the
    payment date (the row's business date); a future birth date is not tested
    because the contract does not say which date fields it covers.
    """
    _insert_payment_row(
        qa,
        1,
        ma_sv_raw="SV101",
        ngay_thanh_toan_raw="2999-01-01",
    )

    result = transform_payments(qa.batch_id, known_student_ids={"SV101"})

    assert result.valid_count == 0
    assert result.reject_count == 1
    assert result.rejects[0].rule_code == "FUTURE_DATE"


# ---------------------------------------------------------------------------
# Counts + determinism — GIAO_VIEC_B DoD
# ---------------------------------------------------------------------------


@pytest.mark.integration
def test_transform_counts_are_balanced(qa) -> None:
    """GIAO_VIEC_B DoD: ``input_count = valid_count + reject_count``.

    Mix: one valid row, one impossible date, one duplicated business key.
    """
    _insert_student_row(qa, 1, ma_sv_raw="SV201")
    _insert_student_row(qa, 2, ma_sv_raw="SV202", ngay_sinh_raw="31/02/2024")
    _insert_student_row(qa, 3, ma_sv_raw="SV203", updated_at_raw="2025-01-01 10:00:00")
    _insert_student_row(qa, 4, ma_sv_raw="SV203", updated_at_raw="2025-02-01 10:00:00")

    result = transform_students(qa.batch_id)

    assert result.input_count == 4
    assert result.valid_count == 2
    assert result.reject_count == 2
    assert result.input_count == result.valid_count + result.reject_count
    codes = sorted(reject.rule_code for reject in result.rejects)
    assert codes == ["DUPLICATE", "INVALID_DATE"]


@pytest.mark.integration
def test_transform_is_deterministic(qa) -> None:
    """GIAO_VIEC_B DoD: dedup deterministic — two runs, same valid + reject sets."""
    _insert_student_row(qa, 1, ma_sv_raw="SV301")
    _insert_student_row(qa, 2, ma_sv_raw="SV302", email_raw="abc@")
    _insert_student_row(qa, 3, ma_sv_raw="SV301", updated_at_raw="2025-05-01 08:00:00")

    first = transform_students(qa.batch_id)
    second = transform_students(qa.batch_id)

    assert _snapshot(first) == _snapshot(second)
    assert first.input_count == first.valid_count + first.reject_count
    assert second.input_count == second.valid_count + second.reject_count


# ---------------------------------------------------------------------------
# DQ report — GIAO_VIEC_B step 6 example
# ---------------------------------------------------------------------------


def _sample_results() -> tuple[TransformResult, TransformResult, dict[str, Any]]:
    students = TransformResult(
        valid=[make_student("SV101")],
        rejects=[
            RejectRecord(
                source="CSV",
                raw={"ma_sv_raw": ""},
                rule_code="MISSING_REQUIRED_FIELD",
                reason="ma_sv is required",
                disposition="REJECTED",
                row_no=1,
            )
        ],
        input_count=2,
    ).finalize()
    payments = TransformResult(
        valid=[make_payment("GD000001", "SV101")],
        rejects=[
            RejectRecord(
                source="MYSQL",
                raw={"ma_sv_raw": "SV999"},
                rule_code="ORPHAN_STUDENT",
                reason="ma_sv SV999 is not a known student",
                disposition="REJECTED",
                row_no=1,
            )
        ],
        input_count=2,
    ).finalize()
    load_stats = {
        "students": {"inserted": 1, "updated": 0, "skipped": 0},
        "payments": {"inserted": 1, "updated": 0, "skipped": 0},
    }
    return students, payments, load_stats


def test_build_dq_report_shape_and_json_serializable() -> None:
    """GIAO_VIEC_B step 6: JSON-serializable dict with students, payments,
    reconciliation, reject_by_code and load (contracts §11 artifacts).
    """
    students, payments, load_stats = _sample_results()

    report = build_dq_report(students, payments, load_stats)

    json.dumps(report, ensure_ascii=False)  # must be JSON-serializable
    assert isinstance(report, dict)
    assert set(report) >= {"students", "payments", "reconciliation", "reject_by_code", "load"}

    assert report["students"]["input"] == students.input_count
    assert report["students"]["valid"] == students.valid_count
    assert report["students"]["rejected"] == students.reject_count
    assert report["payments"]["input"] == payments.input_count
    assert report["payments"]["valid"] == payments.valid_count
    assert report["payments"]["rejected"] == payments.reject_count

    reconciliation = report["reconciliation"]
    assert isinstance(reconciliation, dict)
    assert set(reconciliation) >= {"students_ok", "payments_ok"}
    assert reconciliation["students_ok"] is True
    assert reconciliation["payments_ok"] is True

    reject_by_code = report["reject_by_code"]
    assert isinstance(reject_by_code, dict)
    assert sum(reject_by_code.values()) == students.reject_count + payments.reject_count
    assert set(reject_by_code) == {"MISSING_REQUIRED_FIELD", "ORPHAN_STUDENT"}

    assert report["load"]["students"]["inserted"] == 1
    assert report["load"]["payments"]["inserted"] == 1


def test_rejects_to_rows_returns_serializable_dicts() -> None:
    """GIAO_VIEC_B step 6: ``rejects_to_rows`` returns a list of dicts for rejects.csv.

    Assumption A-05 in tests/qa/README.md: each dict carries the RejectRecord
    fields ``rule_code`` and ``disposition``.
    """
    rejects = [
        RejectRecord(
            source="CSV",
            raw={"ma_sv_raw": "SV01A"},
            rule_code="INVALID_STUDENT_ID",
            reason="SV01A does not match ^SV\\d{3}$",
            disposition="REJECTED",
            row_no=1,
        ),
        RejectRecord(
            source="CSV",
            raw={"ma_sv_raw": "SV101"},
            rule_code="DUPLICATE",
            reason="kept row_no=4",
            disposition="SUPERSEDED",
            row_no=2,
        ),
    ]

    rows = rejects_to_rows(rejects)

    assert isinstance(rows, list)
    assert len(rows) == len(rejects)
    assert all(isinstance(row, dict) for row in rows)
    json.dumps(rows, ensure_ascii=False)
    assert [row.get("rule_code") for row in rows] == ["INVALID_STUDENT_ID", "DUPLICATE"]
    assert [row.get("disposition") for row in rows] == ["REJECTED", "SUPERSEDED"]
