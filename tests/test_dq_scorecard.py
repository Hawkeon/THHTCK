"""Spec 5.2: five DQ dimensions + details + threshold flags, additive to the report."""

from __future__ import annotations

import json
import os
from dataclasses import replace
from datetime import datetime

from etl.config import load_settings
from etl.dq import build_dq_report, render_dq_trend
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
    # consistency: only 1 orphan of 4 input; load skips are not inconsistency
    assert dims["consistency"] == 0.75
    # timeliness: no FUTURE_DATE of 4 input
    assert dims["timeliness"] == 1.0
    assert report["dimension_details"]["uniqueness"] == {"numerator": 1, "denominator": 4}
    assert report["dimension_details"]["consistency"] == {
        "numerator": 1,
        "denominator": 4,
    }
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


def test_consistency_ignores_load_skips_and_stale_on_replay():
    # 120 input, 2 orphans, 98 loaded-and-skipped rows: an idempotent replay.
    students = _result([_student(f"SV{i:03d}") for i in range(1, 61)])
    payments = _result(
        [_payment(f"GD{i:06d}") for i in range(1, 59)],
        [_reject("ORPHAN_STUDENT") for _ in range(2)],
        input_count=60,
    )
    report = build_dq_report(
        students,
        payments,
        {
            "students": LoadStats(skipped=40),
            "payments": LoadStats(skipped=58),
        },
        extra_rejects=[_reject("STALE_RECORD", "SKIPPED") for _ in range(98)],
    )

    assert report["dimensions"]["consistency"] == 0.9833
    assert report["dimension_details"]["consistency"] == {
        "numerator": 2,
        "denominator": 120,
    }
    assert report["flags"]["consistency"] is None
    assert report["flags"]["consistency"] != "fail"


def test_consistency_is_unchanged_when_no_orphans():
    students = _result([_student()])
    report = build_dq_report(
        students,
        _result([], [], input_count=0),
        {"students": LoadStats(skipped=98)},
    )

    assert report["dimensions"]["consistency"] == 1.0
    assert report["flags"]["consistency"] is None


def test_thresholds_come_from_given_settings():
    students = _result([_student("SV001")], [_reject("DUPLICATE", "SUPERSEDED")])
    payments = _result([], [], input_count=0)
    base = load_settings()
    assert base.dq_warn_below is not None
    assert base.dq_fail_below is not None

    strict = replace(base, dq_warn_below=0.99, dq_fail_below=0.98)
    strict_report = build_dq_report(students, payments, {}, strict)
    assert strict_report["thresholds"] == {"warn_below": 0.99, "fail_below": 0.98}
    assert strict_report["flags"]["uniqueness"] == "fail"

    # uniqueness is 0.5: above the default fail threshold, below only strict.
    loose = replace(base, dq_warn_below=0.1, dq_fail_below=0.05)
    loose_report = build_dq_report(students, payments, {}, loose)
    assert loose_report["thresholds"] == {"warn_below": 0.1, "fail_below": 0.05}
    assert loose_report["flags"]["uniqueness"] is None


def test_extra_rejects_join_reject_by_code_but_not_dimensions():
    students = _result([_student()], [])
    payments = _result([], [], input_count=0)
    stale = [_reject("STALE_RECORD", "SKIPPED") for _ in range(3)]

    plain = build_dq_report(students, payments, {})
    with_stale = build_dq_report(students, payments, {}, extra_rejects=stale)

    assert with_stale["reject_by_code"]["STALE_RECORD"] == 3
    assert with_stale["students"]["rejected"] == 0
    assert with_stale["dimensions"] == plain["dimensions"]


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


# --- Task B2: dq-trend renderer -------------------------------------------------


def _write_report(root, name, dimensions, mtime=None):
    report_dir = root / name
    report_dir.mkdir()
    (report_dir / "dq_report.json").write_text(
        json.dumps({"dimensions": dimensions}), encoding="utf-8"
    )
    if mtime is not None:
        os.utime(report_dir, (mtime, mtime))
    return report_dir


def test_render_dq_trend_lists_runs_in_mtime_order(tmp_path):
    _write_report(
        tmp_path,
        "run_a",
        {
            "completeness": 0.9,
            "validity": 0.8,
            "uniqueness": 1.0,
            "consistency": 1.0,
            "timeliness": 1.0,
        },
        mtime=1_000,
    )
    _write_report(
        tmp_path,
        "run_b",
        {
            "completeness": 0.7,
            "validity": 0.6,
            "uniqueness": 0.5,
            "consistency": 0.4,
            "timeliness": 0.3,
        },
        mtime=2_000,
    )

    text = render_dq_trend(tmp_path)

    assert text.splitlines()[0] == (
        "| batch | completeness | validity | uniqueness | consistency | timeliness |"
    )
    assert "| a | 0.9 | 0.8 | 1.0 | 1.0 | 1.0 |" in text
    assert "| b | 0.7 | 0.6 | 0.5 | 0.4 | 0.3 |" in text
    assert text.index("| a |") < text.index("| b |")


def test_render_dq_trend_last_keeps_newest(tmp_path):
    _write_report(tmp_path, "run_a", {"completeness": 0.9}, mtime=1_000)
    _write_report(tmp_path, "run_b", {"completeness": 0.7}, mtime=2_000)

    text = render_dq_trend(tmp_path, last=1)

    assert "| b |" in text
    assert "| a |" not in text


def test_render_dq_trend_none_values_use_dash(tmp_path):
    _write_report(
        tmp_path,
        "run_a",
        {
            "completeness": None,
            "validity": None,
            "uniqueness": None,
            "consistency": None,
            "timeliness": None,
        },
        mtime=1_000,
    )

    text = render_dq_trend(tmp_path)

    assert "| a | — | — | — | — | — |" in text


def test_render_dq_trend_skips_corrupt_and_missing_dimensions(tmp_path):
    _write_report(tmp_path, "run_a", {"completeness": 0.9}, mtime=1_000)
    corrupt_dir = tmp_path / "run_b"
    corrupt_dir.mkdir()
    (corrupt_dir / "dq_report.json").write_text("{not json", encoding="utf-8")
    os.utime(corrupt_dir, (2_000, 2_000))
    no_dimensions_dir = tmp_path / "run_c"
    no_dimensions_dir.mkdir()
    (no_dimensions_dir / "dq_report.json").write_text(
        json.dumps({"students": {}}), encoding="utf-8"
    )
    os.utime(no_dimensions_dir, (3_000, 3_000))

    text = render_dq_trend(tmp_path)

    assert "| a |" in text
    assert "| b |" not in text
    assert "| c |" not in text


def test_render_dq_trend_missing_dir(tmp_path):
    missing = tmp_path / "missing"

    assert render_dq_trend(missing) == f"No dq_report.json found under {missing}"


def test_render_dq_trend_empty_dir(tmp_path):
    assert render_dq_trend(tmp_path) == f"No dq_report.json found under {tmp_path}"
