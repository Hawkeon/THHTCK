"""Smoke tests for the foundation: config, models, CLI parser.

These tests do not need MySQL. A/B/C integration tests will need Docker.
"""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from etl.__main__ import build_parser
from etl.config import PROJECT_ROOT, load_settings
from etl.errors import RuleError
from etl.models import PaymentCanonical, StudentCanonical


def test_load_settings_from_project_config() -> None:
    settings = load_settings(PROJECT_ROOT / "config" / "etl.yaml")
    assert settings.paths.student_csv.name == "sinh_vien.csv"
    assert "%d/%m/%Y" in settings.rules.date_formats
    assert settings.db.port > 0
    assert settings.db.source_db
    assert settings.db.target_db


def test_student_model_accepts_canonical_values() -> None:
    student = StudentCanonical(
        ma_sv="SV001",
        ho_ten="Nguyen Van A",
        ngay_sinh="2004-03-15",
    )
    assert student.ma_sv == "SV001"


def test_student_model_rejects_bad_student_id() -> None:
    with pytest.raises(ValidationError):
        StudentCanonical(ma_sv="SV1", ho_ten="A", ngay_sinh="2004-03-15")


def test_payment_model_validates_amount_and_status() -> None:
    payment = PaymentCanonical(
        ma_giao_dich="GD000001",
        ma_sv="SV001",
        so_tien=1_500_000,
        ngay_thanh_toan="2025-01-15",
        hoc_ky="2025-HK1",
        trang_thai="SUCCESS",
    )
    assert payment.so_tien == 1_500_000

    with pytest.raises(ValidationError):
        PaymentCanonical(
            ma_giao_dich="GD000001",
            ma_sv="SV001",
            so_tien=0,
            ngay_thanh_toan="2025-01-15",
            hoc_ky="2025-HK1",
            trang_thai="SUCCESS",
        )


def test_rule_error_carries_rule_code() -> None:
    error = RuleError("INVALID_DATE", "31/02/2024 does not exist")
    assert error.code == "INVALID_DATE"
    assert "31/02/2024" in str(error)


def test_cli_parser_accepts_run_dry_run() -> None:
    args = build_parser().parse_args(["run", "--dry-run"])
    assert args.command == "run"
    assert args.dry_run is True
