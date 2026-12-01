"""Spec 5.2: five DQ dimensions + details + threshold flags, additive to the report."""

from __future__ import annotations

import json
from datetime import datetime

from etl.dq import build_dq_report
from etl.models import (
    LoadStats,
    PaymentCanonical,
    RejectRecord,
    StudentCanonical,
    TransformResult,
)


def _student(ma_sv="SV001", email="a@example.com"):
    return StudentCanonical(
        ma_sv=ma_sv,
        ho_ten="A",
        ngay_sinh=datetime(2004, 3, 15).date(),
        email=email,
        lop="KTPM1",
        khoa="CNTT",
        source_updated_at=datetime(2025, 1, 1),
    )


def _payment(ma_giao_dich="GD000001"):
    return PaymentCanonical(
        ma_giao_dich=ma_giao_dich,
        ma_sv="SV001",
        so_tien=1000,
        ngay_thanh_toan=datetime(2025, 1, 1).date(),
        hoc_ky="2025-HK1",
        trang_thai="SUCCESS",
    )


def _reject(code, disposition="REJECTED"):
    return RejectRecord(
        source="CSV",
        raw={},
        rule_code=code,
        reason="test",
        disposition=disposition,
        row_no=1,
    )


def _result(valid, rejects=(), input_count=None):
    r = TransformResult()
    r.valid = list(valid)
    r.rejects = list(rejects)
    r.input_count = input_count if input_count is not None else len(r.valid) + len(r.rejects)
    r.finalize()
    return r


def test_dimensions_present_and_formulas():
    students = _result(
        [_student("SV001"), _student("SV002", email=None)],
        [_reject("DUPLICATE", "SUPERSEDED")],
    )
    payments = _result([], [_reject("ORPHAN_STUDENT")])
    report = build_dq_report(students, payments, {"students": LoadStats(skipped=3)})
    dims = report["dimensions"]
    assert set(dims) == {
        "completeness",
        "validity",
        "uniqueness",
        "consistency",
        "timeliness",
    }
    # completeness: 1 null email of 6 optional cells -> 5/6
    assert dims["completeness"] == round(5 / 6, 4)
    # validity: 2 valid of 4 input
    assert dims["validity"] == 0.5
    # uniqueness: 1 duplicate of 4 input
    assert dims["uniqueness"] == 0.75
    # consistency: (1 orphan + 3 skipped) / 4
    assert dims["consistency"] == 0.0
    # timeliness: no FUTURE_DATE of 4 input
    assert dims["timeliness"] == 1.0
    assert report["dimension_details"]["uniqueness"] == {"numerator": 1, "denominator": 4}
    json.dumps(report)  # JSON-serializable


def test_dimension_details_cover_all_five_dimensions():
    students = _result([_student("SV001", email=None)], [])
    report = build_dq_report(students, _result([], [], input_count=0), {})
    details = report["dimension_details"]
    assert set(details) == set(report["dimensions"])
    assert details["completeness"] == {"numerator": 1, "denominator": 3}
    assert details["validity"] == {"numerator": 1, "denominator": 1}
    assert details["timeliness"] == {"numerator": 0, "denominator": 1}


def test_empty_input_gives_null_dimensions():
    empty = _result([], [], input_count=0)
    report = build_dq_report(empty, empty, {})
    assert report["dimensions"]["validity"] is None
    assert report["dimensions"]["completeness"] is None
    assert report["dimensions"]["uniqueness"] is None
    assert report["dimensions"]["consistency"] is None
    assert report["dimensions"]["timeliness"] is None
    assert report["dimension_details"]["validity"] == {
        "numerator": 0,
        "denominator": 0,
    }
    json.dumps(report)


def test_threshold_flags():
    students = _result([_student("SV001")], [_reject("DUPLICATE", "SUPERSEDED")])
    report = build_dq_report(students, _result([], [], input_count=0), {})
    assert report["thresholds"]["warn_below"] is not None
    assert report["flags"]["uniqueness"] == "fail"  # 0.5 < fail_below 0.75
    assert report["flags"]["timeliness"] is None  # 1.0 above warn


def test_flags_warn_between_thresholds():
    # 8 valid of 10 input -> validity 0.8: below warn 0.90, above fail 0.75.
    students = _result(
        [_student(f"SV{i:03d}") for i in range(1, 9)],
        [_reject("INVALID_DATE") for _ in range(2)],
    )
    report = build_dq_report(students, _result([], [], input_count=0), {})
    assert report["dimensions"]["validity"] == 0.8
    assert report["flags"]["validity"] == "warn"


def test_existing_keys_unchanged():
    students = _result([_student()])
    report = build_dq_report(students, _result([], [], input_count=0), {})
    for key in (
        "students",
        "payments",
        "reconciliation",
        "reject_by_code",
        "warnings",
        "load",
    ):
        assert key in report
