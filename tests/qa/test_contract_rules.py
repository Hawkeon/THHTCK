"""Contract tests for ``etl.rules`` (stream B, pure functions, no DB).

Sources: ``docs/contracts.md`` §6 (signatures), §9 (reject codes), §10.1
(normalization table, including every before/after example); ``NEN_CHUNG.md``
§5.3; ``GIAO_VIEC_B.md`` step 2 examples and step 7 test table.

Every case below appears literally in the work order or the contract.
"""

from __future__ import annotations

from datetime import date
from typing import Any, Callable

import pytest

from etl.errors import RuleError
from etl.rules import (
    normalize_email,
    normalize_money,
    normalize_name,
    normalize_payment_id,
    normalize_semester,
    normalize_status,
    normalize_student_id,
    parse_date,
)

# docs/contracts.md §12 / config/etl.yaml ``rules.date_formats``.
DATE_FORMATS = ("%d/%m/%Y", "%Y-%m-%d", "%d-%m-%Y")


def _expect_rule_error(call: Callable[[], Any], code: str) -> None:
    with pytest.raises(RuleError) as excinfo:
        call()
    assert excinfo.value.code == code
    assert excinfo.value.reason


# ---------------------------------------------------------------------------
# ma_sv — contracts §10.1 "Trim, upper, bỏ khoảng trắng/-/_; nếu chỉ có số..."
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        (" sv-1 ", "SV001"),
        ("SV_001", "SV001"),
        ("1", "SV001"),
    ],
    ids=["spaces-and-dash", "underscore", "digits-only"],
)
def test_normalize_student_id_accepts_documented_variants(raw: str, expected: str) -> None:
    """contracts §10.1 example ``" sv-1 "`` -> ``SV001``; GIAO_VIEC_B step 7."""
    assert normalize_student_id(raw) == expected


@pytest.mark.parametrize(
    "raw",
    ["SV01A", "", None],
    ids=["letters", "empty", "none"],
)
def test_normalize_student_id_rejects_invalid_values(raw: Any) -> None:
    """contracts §9 INVALID_STUDENT_ID (sai ``^SV\\d{3}$``); GIAO_VIEC_B step 7."""
    _expect_rule_error(lambda: normalize_student_id(raw), "INVALID_STUDENT_ID")


# ---------------------------------------------------------------------------
# ma_giao_dich — contracts §10.1 example ``"gd 1"`` -> ``GD000001``
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        (" gd-1 ", "GD000001"),
        ("gd 1", "GD000001"),
    ],
    ids=["spaces-and-dash", "space"],
)
def test_normalize_payment_id_accepts_documented_variants(raw: str, expected: str) -> None:
    """contracts §10.1 example ``"gd 1"`` -> ``GD000001``; §10.1 ma_giao_dich row."""
    assert normalize_payment_id(raw) == expected


@pytest.mark.parametrize(
    "raw",
    ["GD-12A", "", None],
    ids=["letters", "empty", "none"],
)
def test_normalize_payment_id_rejects_invalid_values(raw: Any) -> None:
    """contracts §9 INVALID_PAYMENT_ID (sai ``^GD\\d{6}$``)."""
    _expect_rule_error(lambda: normalize_payment_id(raw), "INVALID_PAYMENT_ID")


# ---------------------------------------------------------------------------
# Dates — contracts §10.1: try %d/%m/%Y, %Y-%m-%d, %d-%m-%Y
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("15/03/2004", date(2004, 3, 15)),
        ("2004-03-15", date(2004, 3, 15)),
        ("15-03-2004", date(2004, 3, 15)),
    ],
    ids=["dmy-slash", "iso", "dmy-dash"],
)
def test_parse_date_accepts_three_configured_formats(raw: str, expected: date) -> None:
    """contracts §10.1 row ``ngay_sinh, ngay_thanh_toan`` + config date_formats."""
    assert parse_date(raw, DATE_FORMATS) == expected


@pytest.mark.parametrize(
    "raw",
    ["31/02/2024", "abc"],
    ids=["impossible-date", "not-a-date"],
)
def test_parse_date_rejects_invalid_values(raw: str) -> None:
    """contracts §9 INVALID_DATE (không parse được/không tồn tại)."""
    _expect_rule_error(lambda: parse_date(raw, DATE_FORMATS), "INVALID_DATE")


# ---------------------------------------------------------------------------
# Money — contracts §10.1: strip separators, keep digits, 0 < x <= 1e9
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("1.500.000", 1_500_000),
        ("1,500,000", 1_500_000),
        ("1500000", 1_500_000),
    ],
    ids=["dot-separated", "comma-separated", "plain"],
)
def test_normalize_money_accepts_documented_variants(raw: str, expected: int) -> None:
    """contracts §10.1 example ``1.500.000`` -> ``1500000``."""
    assert normalize_money(raw) == expected


@pytest.mark.parametrize(
    "raw",
    ["-1", "0", "abc", "2.000.000.000"],
    ids=["negative", "zero", "not-a-number", "above-max"],
)
def test_normalize_money_rejects_invalid_values(raw: str) -> None:
    """contracts §9 INVALID_AMOUNT (không phải số, ≤ 0, > 1e9); §10.1.

    ``-1`` is listed explicitly in GIAO_VIEC_B step 7, so the sign must be
    checked before the "keep digits" cleanup.
    """
    _expect_rule_error(lambda: normalize_money(raw), "INVALID_AMOUNT")


# ---------------------------------------------------------------------------
# Email — contracts §9 INVALID_EMAIL is a WARNING: keep row, email NULL
# ---------------------------------------------------------------------------


def test_normalize_email_lowercases_and_trims() -> None:
    """contracts §10.1 example ``" A@B.COM "`` -> ``"a@b.com"``."""
    assert normalize_email(" A@B.COM ") == "a@b.com"


@pytest.mark.parametrize(
    "raw",
    ["abc@"],
    ids=["missing-domain"],
)
def test_normalize_email_invalid_returns_none_warning(raw: str) -> None:
    """contracts §9 INVALID_EMAIL (Warning): giữ dòng, email NULL.

    The rule function signals the warning by returning None; the transform layer
    keeps the row and records the DQ warning (contracts §8 Warning semantics).
    """
    assert normalize_email(raw) is None


# ---------------------------------------------------------------------------
# ho_ten — contracts §10.1: trim + collapse spaces, keep Vietnamese diacritics
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        (" Nguyễn  Văn  An ", "Nguyễn Văn An"),
        ("Trần   Thị  Bình", "Trần Thị Bình"),
    ],
    ids=["double-spaces", "triple-spaces"],
)
def test_normalize_name_collapses_spaces_and_keeps_diacritics(
    raw: str, expected: str
) -> None:
    """contracts §10.1 example ``" Nguyễn  Văn  An "`` -> ``"Nguyễn Văn An"``."""
    assert normalize_name(raw) == expected


# ---------------------------------------------------------------------------
# hoc_ky — contracts §10.1: accept HK1-2025 and 2025-HK1, store 2025-HK1
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("HK1-2025", "2025-HK1"),
        ("2025-HK1", "2025-HK1"),
        ("HK2-2025", "2025-HK2"),
    ],
    ids=["hk-first", "already-canonical", "hk2"],
)
def test_normalize_semester_accepts_documented_forms(raw: str, expected: str) -> None:
    """contracts §10.1 example ``HK2-2025`` -> ``2025-HK2``."""
    assert normalize_semester(raw) == expected


@pytest.mark.parametrize(
    "raw",
    ["HK1-25", "2025-HK3"],
    ids=["short-year", "bad-term"],
)
def test_normalize_semester_rejects_invalid_values(raw: str) -> None:
    """contracts §9 INVALID_SEMESTER (sai ``YYYY-HK1/HK2``); GIAO_VIEC_B step 7."""
    _expect_rule_error(lambda: normalize_semester(raw), "INVALID_SEMESTER")


# ---------------------------------------------------------------------------
# trang_thai — contracts §10.1: upper, only SUCCESS/PENDING/FAILED
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("success", "SUCCESS"),
        ("PENDING", "PENDING"),
    ],
    ids=["lowercase", "already-upper"],
)
def test_normalize_status_accepts_documented_values(raw: str, expected: str) -> None:
    """contracts §10.1 example ``success`` -> ``SUCCESS``."""
    assert normalize_status(raw) == expected


@pytest.mark.parametrize("raw", ["DONE"], ids=["unknown-status"])
def test_normalize_status_rejects_unknown_value(raw: str) -> None:
    """contracts §9 INVALID_STATUS (không thuộc 3 giá trị); GIAO_VIEC_B step 7."""
    _expect_rule_error(lambda: normalize_status(raw), "INVALID_STATUS")
