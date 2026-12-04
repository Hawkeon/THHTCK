"""DQ gate: per-dimension minimums, warn|fail policy, and pipeline enforcement."""

from __future__ import annotations

import json
import uuid
from dataclasses import replace
from datetime import date, datetime
from types import SimpleNamespace

import pytest
import yaml

from etl import pipeline
from etl.batch import get_batch
from etl.config import Settings, load_settings
from etl.db import target_connection
from etl.dq import evaluate_dq_gate
from etl.errors import (
    DQ_THRESHOLD_EXCEEDED,
    ConfigError,
    DqThresholdError,
)
from etl.models import (
    PaymentCanonical,
    RejectRecord,
    StudentCanonical,
    TransformResult,
)

# --- config ------------------------------------------------------------------


def _write_config(tmp_path, dq):
    config = {
        "paths": {
            "student_csv": "data/raw/sinh_vien.csv",
            "artifacts_dir": "artifacts",
        },
        "rules": {
            "student_id_regex": r"^SV\d{3}$",
            "payment_id_regex": r"^GD\d{6}$",
            "semester_regex": r"^\d{4}-HK[12]$",
            "max_amount": 1_000_000_000,
            "date_formats": ["%d/%m/%Y", "%Y-%m-%d", "%d-%m-%Y"],
            "email_regex": r"^[^@\s]+@[^@\s]+\.[^@\s]+$",
        },
        "batch": {"mode": "full"},
    }
    if dq is not None:
        config["dq"] = dq
    path = tmp_path / "etl.yaml"
    path.write_text(yaml.safe_dump(config), encoding="utf-8")
    return path


def _gate_settings(**overrides) -> Settings:
    return replace(load_settings(), **overrides)


def test_config_without_gate_keys_keeps_old_behaviour(tmp_path):
    settings = load_settings(_write_config(tmp_path, None))

    assert settings.dq_policy is None
    assert settings.dq_min_thresholds is None


def test_config_parses_policy_and_per_dimension_minimums(tmp_path):
    settings = load_settings(
        _write_config(
            tmp_path,
            {
                "policy": "FAIL",
                "min_thresholds": {"validity": 0.95, "completeness": 0.9},
            },
        )
    )

    assert settings.dq_policy == "fail"
    assert settings.dq_min_thresholds == (
        ("completeness", 0.9),
        ("validity", 0.95),
    )


@pytest.mark.parametrize(
    "dq",
    [
        {"policy": "block"},
        {"min_thresholds": {"not_a_dimension": 0.9}},
        {"min_thresholds": {"validity": 1.5}},
        {"min_thresholds": ["validity"]},
    ],
)
def test_invalid_gate_config_raises_config_error(tmp_path, dq):
    with pytest.raises(ConfigError):
        load_settings(_write_config(tmp_path, dq))


# --- gate evaluation ---------------------------------------------------------


def _dims(**overrides):
    dimensions = {
        "completeness": 1.0,
        "validity": 1.0,
        "uniqueness": 1.0,
        "consistency": 1.0,
        "timeliness": 1.0,
    }
    dimensions.update(overrides)
    return dimensions


def test_above_threshold_passes():
    settings = _gate_settings(
        dq_policy="fail",
        dq_min_thresholds=(("validity", 0.90),),
    )

    gate = evaluate_dq_gate(_dims(validity=0.95), settings)

    assert gate.breaches == ()
    assert gate.failed is False


def test_below_threshold_fails_only_under_fail_policy():
    minimums = (("validity", 0.90),)

    fail = evaluate_dq_gate(
        _dims(validity=0.80),
        _gate_settings(dq_policy="fail", dq_min_thresholds=minimums),
    )
    warn = evaluate_dq_gate(
        _dims(validity=0.80),
        _gate_settings(dq_policy="warn", dq_min_thresholds=minimums),
    )

    assert fail.failed is True
    assert fail.breached_dimensions == ("validity",)
    assert fail.breaches[0].value == 0.80
    assert fail.breaches[0].minimum == 0.90
    assert warn.breaches == fail.breaches
    assert warn.failed is False


def test_no_thresholds_means_no_gate_even_when_fail_policy():
    settings = _gate_settings(dq_policy="fail", dq_min_thresholds=None)

    gate = evaluate_dq_gate(_dims(validity=0.1), settings)

    assert gate.breaches == ()
    assert gate.failed is False


def test_none_dimension_is_never_breached():
    settings = _gate_settings(
        dq_policy="fail",
        dq_min_thresholds=(("completeness", 0.90),),
    )

    gate = evaluate_dq_gate(_dims(completeness=None), settings)

    assert gate.breaches == ()
    assert gate.failed is False


def test_threshold_error_carries_stable_code():
    error = DqThresholdError([("validity", 0.2, 0.9)])

    assert str(error).startswith(DQ_THRESHOLD_EXCEEDED)
    assert "validity=0.2 < 0.9" in str(error)
    assert error.code == DQ_THRESHOLD_EXCEEDED


# --- pipeline enforcement (real MySQL) --------------------------------------


def _student(ma_sv: str) -> StudentCanonical:
    return StudentCanonical(
        ma_sv=ma_sv,
        ho_ten="DQ Gate Test",
        ngay_sinh=date(2004, 1, 1),
        email="gate@example.com",
        lop="KTPM1",
        khoa="CNTT",
        source_updated_at=datetime(2025, 1, 1),
    )


def _payment(ma_giao_dich: str, ma_sv: str) -> PaymentCanonical:
    return PaymentCanonical(
        ma_giao_dich=ma_giao_dich,
        ma_sv=ma_sv,
        so_tien=1_000_000,
        ngay_thanh_toan=date(2025, 1, 1),
        hoc_ky="2025-HK1",
        trang_thai="SUCCESS",
        source_updated_at=datetime(2025, 1, 1),
    )


def _reject(code: str) -> RejectRecord:
    return RejectRecord(
        source="CSV",
        raw={},
        rule_code=code,
        reason="dq gate test",
        disposition="REJECTED",
        row_no=1,
    )


def _result(valid, rejects=(), input_count=None) -> TransformResult:
    result = TransformResult()
    result.valid = list(valid)
    result.rejects = list(rejects)
    result.input_count = (
        input_count if input_count is not None else len(result.valid) + len(result.rejects)
    )
    result.finalize()
    return result


def _run_pipeline(monkeypatch, settings, tmp_path, students, payments, **overrides):
    """Run pipeline.run with deterministic extract/transform output."""
    batch_id = str(uuid.uuid4())
    monkeypatch.setattr(
        pipeline, "uuid", SimpleNamespace(uuid4=lambda: uuid.UUID(batch_id))
    )
    monkeypatch.setattr(
        pipeline,
        "extract_students",
        lambda batch_id, settings=None, *, since=None: students.input_count,
    )
    monkeypatch.setattr(
        pipeline,
        "extract_payments",
        lambda batch_id, settings=None, *, since=None: payments.input_count,
    )
    monkeypatch.setattr(
        pipeline,
        "transform_students",
        lambda batch_id, settings=None: students,
    )
    monkeypatch.setattr(
        pipeline,
        "transform_payments",
        lambda batch_id, known, settings=None: payments,
    )
    monkeypatch.setattr(
        pipeline, "get_existing_student_ids", lambda settings=None: set()
    )

    run_settings = replace(
        settings,
        paths=replace(settings.paths, artifacts_dir=tmp_path),
        **overrides,
    )
    code = pipeline.run(run_settings)
    return batch_id, run_settings, code


def _scalar(settings, sql, params=()):
    with target_connection(settings) as connection:
        with connection.cursor() as cursor:
            cursor.execute(sql, params)
            return cursor.fetchone()["n"]


@pytest.mark.db
@pytest.mark.usefixtures("database")
def test_pipeline_fails_batch_and_rolls_back_when_below_threshold(
    monkeypatch, settings, tmp_path, cleanup
):
    students = _result([_student("SV971")], [_reject("INVALID_DATE")] * 4)
    payments = _result([], [], input_count=0)

    batch_id, run_settings, code = _run_pipeline(
        monkeypatch,
        settings,
        tmp_path,
        students,
        payments,
        dq_policy="fail",
        dq_min_thresholds=(("validity", 0.90),),
    )
    cleanup.track_batch(batch_id)
    cleanup.track_students("SV971")

    assert code == 1
    batch = get_batch(batch_id, run_settings)
    assert batch["status"] == "FAILED"
    assert DQ_THRESHOLD_EXCEEDED in (batch["error_message"] or "")

    # No partial dim/fact rows; the batch row and durable transform rejects remain.
    assert _scalar(
        run_settings,
        "SELECT COUNT(*) AS n FROM dim_sinh_vien WHERE ma_sv = %s",
        ("SV971",),
    ) == 0
    assert _scalar(
        run_settings,
        "SELECT COUNT(*) AS n FROM fact_thanh_toan WHERE etl_batch_id = %s",
        (batch_id,),
    ) == 0
    assert _scalar(
        run_settings,
        "SELECT COUNT(*) AS n FROM etl_reject WHERE batch_id = %s",
        (batch_id,),
    ) == 4

    artifacts = run_settings.paths.artifacts_dir / f"run_{batch_id}"
    report = json.loads((artifacts / "dq_report.json").read_text(encoding="utf-8"))
    assert report["gate"]["policy"] == "fail"
    assert report["gate"]["breached"] == ["validity"]
    counts = json.loads((artifacts / "counts.json").read_text(encoding="utf-8"))
    assert counts["error_code"] == DQ_THRESHOLD_EXCEEDED


@pytest.mark.db
@pytest.mark.usefixtures("database")
def test_pipeline_loads_when_above_threshold(
    monkeypatch, settings, tmp_path, cleanup
):
    students = _result([_student("SV972")])
    payments = _result([_payment("GD970001", "SV972")])

    batch_id, run_settings, code = _run_pipeline(
        monkeypatch,
        settings,
        tmp_path,
        students,
        payments,
        dq_policy="fail",
        dq_min_thresholds=(("validity", 0.50),),
    )
    cleanup.track_batch(batch_id)
    cleanup.track_students("SV972")
    cleanup.track_payments("GD970001")

    assert code == 0
    assert get_batch(batch_id, run_settings)["status"] == "SUCCESS"
    assert _scalar(
        run_settings,
        "SELECT COUNT(*) AS n FROM dim_sinh_vien WHERE ma_sv = %s",
        ("SV972",),
    ) == 1
    assert _scalar(
        run_settings,
        "SELECT COUNT(*) AS n FROM fact_thanh_toan "
        "WHERE ma_giao_dich = %s AND etl_batch_id = %s",
        ("GD970001", batch_id),
    ) == 1


@pytest.mark.db
@pytest.mark.usefixtures("database")
def test_warn_policy_still_loads(monkeypatch, settings, tmp_path, cleanup):
    students = _result([_student("SV973")], [_reject("INVALID_DATE")] * 4)
    payments = _result([], [], input_count=0)

    batch_id, run_settings, code = _run_pipeline(
        monkeypatch,
        settings,
        tmp_path,
        students,
        payments,
        dq_policy="warn",
        dq_min_thresholds=(("validity", 0.90),),
    )
    cleanup.track_batch(batch_id)
    cleanup.track_students("SV973")

    assert code == 0
    assert get_batch(batch_id, run_settings)["status"] == "SUCCESS"
    assert _scalar(
        run_settings,
        "SELECT COUNT(*) AS n FROM dim_sinh_vien WHERE ma_sv = %s",
        ("SV973",),
    ) == 1


@pytest.mark.db
@pytest.mark.usefixtures("database")
def test_no_gate_config_matches_old_pipeline(
    monkeypatch, settings, tmp_path, cleanup
):
    students = _result([_student("SV974")], [_reject("INVALID_DATE")] * 4)
    payments = _result([], [], input_count=0)

    batch_id, run_settings, code = _run_pipeline(
        monkeypatch,
        settings,
        tmp_path,
        students,
        payments,
        dq_policy=None,
        dq_min_thresholds=None,
    )
    cleanup.track_batch(batch_id)
    cleanup.track_students("SV974")

    assert code == 0
    assert get_batch(batch_id, run_settings)["status"] == "SUCCESS"
    assert _scalar(
        run_settings,
        "SELECT COUNT(*) AS n FROM dim_sinh_vien WHERE ma_sv = %s",
        ("SV974",),
    ) == 1
