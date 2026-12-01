"""Unit tests for the pure normalization rules (B02/B03).

No database is needed here. Every rule and every row-level reject code owned
by stream B has at least one case.
"""

from __future__ import annotations

from datetime import date, datetime

import pytest

from etl.errors import RuleError
from etl.rules import (
    DEFAULT_DATE_FORMATS,
    ensure_not_future,
    normalize_email,
    normalize_money,
    normalize_name,
    normalize_optional_text,
    normalize_payment_id,
    normalize_semester,
    normalize_status,
    normalize_student_id,
    parse_date,
    parse_datetime,
)


def assert_rule_error(code: str, func, *args, **kwargs) -> RuleError:
    with pytest.raises(RuleError) as info:
        func(*args, **kwargs)
    assert info.value.code == code
    assert info.value.reason
    return info.value


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        (" sv-1 ", "SV001"),
        ("SV_001", "SV001"),
        ("1", "SV001"),
        ("001", "SV001"),
        ("sv001", "SV001"),
        ("S V 0 0 1", "SV001"),
        ("SV001", "SV001"),
        ("  sv_1  ", "SV001"),
        ("9", "SV009"),
        ("sv-42", "SV042"),
        ("SV-01-1", "SV011"),
    ],
)
def test_normalize_student_id_valid_cases(raw: str, expected: str) -> None:
    assert normalize_student_id(raw) == expected


@pytest.mark.parametrize(
    "raw",
    ["SV01A", "SV0001", "SV1A", "", "   ", None, "ABC", "SV", "1.0"],
)
def test_normalize_student_id_rejects_bad_values(raw: str | None) -> None:
    assert_rule_error("INVALID_STUDENT_ID", normalize_student_id, raw)


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("gd 1", "GD000001"),
        ("GD_000001", "GD000001"),
        ("000001", "GD000001"),
        ("1", "GD000001"),
        ("gd-123", "GD000123"),
        ("GD123456", "GD123456"),
        (" gd 42 ", "GD000042"),
        ("GD-12-3", "GD000123"),
    ],
)
def test_normalize_payment_id_valid_cases(raw: str, expected: str) -> None:
    assert normalize_payment_id(raw) == expected


@pytest.mark.parametrize(
    "raw",
    ["GD1234567", "GD12A", "", "   ", None, "ABC", "GD"],
)
def test_normalize_payment_id_rejects_bad_values(raw: str | None) -> None:
    assert_rule_error("INVALID_PAYMENT_ID", normalize_payment_id, raw)


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("15/03/2004", date(2004, 3, 15)),
        ("2004-03-15", date(2004, 3, 15)),
        ("15-03-2004", date(2004, 3, 15)),
        ("29/02/2024", date(2024, 2, 29)),
        (" 15/03/2004 ", date(2004, 3, 15)),
    ],
)
def test_parse_date_accepts_configured_formats(raw: str, expected: date) -> None:
    assert parse_date(raw, DEFAULT_DATE_FORMATS) == expected


@pytest.mark.parametrize(
    "raw",
    ["31/02/2024", "29/02/2023", "abc", "", "   ", None, "2004/03/15", "15.03.2004"],
)
def test_parse_date_rejects_invalid_values(raw: str | None) -> None:
    assert_rule_error("INVALID_DATE", parse_date, raw, DEFAULT_DATE_FORMATS)


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("2025-01-15 09:30:00", datetime(2025, 1, 15, 9, 30)),
        ("2025-01-15T09:30:00", datetime(2025, 1, 15, 9, 30)),
        ("15/01/2025 09:30:00", datetime(2025, 1, 15, 9, 30)),
        ("15-01-2025 09:30:00", datetime(2025, 1, 15, 9, 30)),
        ("2025-01-15", datetime(2025, 1, 15)),
        ("2025-01-15T09:30:00Z", datetime(2025, 1, 15, 9, 30)),
        ("2025-01-15T09:30:00.123456", datetime(2025, 1, 15, 9, 30, 0, 123456)),
    ],
)
def test_parse_datetime_accepts_common_variants(raw: str, expected: datetime) -> None:
    assert parse_datetime(raw, DEFAULT_DATE_FORMATS) == expected


@pytest.mark.parametrize("raw", ["abc", "", None, "31/02/2024 08:00:00"])
def test_parse_datetime_rejects_invalid_values(raw: str | None) -> None:
    assert_rule_error("INVALID_DATE", parse_datetime, raw, DEFAULT_DATE_FORMATS)


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("1.500.000", 1_500_000),
        ("1,500,000", 1_500_000),
        ("1500000", 1_500_000),
        (" 1 500 000 ", 1_500_000),
        ("1000", 1000),
        (1500, 1500),
        ("1.000.000.000", 1_000_000_000),
    ],
)
def test_normalize_money_valid_cases(raw: str | int, expected: int) -> None:
    assert normalize_money(raw) == expected


@pytest.mark.parametrize(
    "raw",
    [
        "-1",
        "-500000",
        "0",
        "0.000",
        "abc",
        "2.000.000.000",
        "1.000.000.001",
        "",
        "   ",
        None,
        "1-500",
        "+500000",
    ],
)
def test_normalize_money_rejects_bad_values(raw: str | int | None) -> None:
    assert_rule_error("INVALID_AMOUNT", normalize_money, raw)


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        (" A@B.COM ", "a@b.com"),
        ("an@example.edu.vn", "an@example.edu.vn"),
        ("AN@EXAMPLE.EDU.VN", "an@example.edu.vn"),
    ],
)
def test_normalize_email_valid_cases(raw: str, expected: str) -> None:
    assert normalize_email(raw) == expected


@pytest.mark.parametrize(
    "raw",
    [None, "", "   ", "abc@", "abc", "a b@c.com", "@b.com", "a@b", "a@b.", "a" * 101],
)
def test_normalize_email_invalid_becomes_none(raw: str | None) -> None:
    assert normalize_email(raw) is None


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        (" Nguyễn  Văn  An ", "Nguyễn Văn An"),
        ("Trần\tThị\nLan", "Trần Thị Lan"),
        ("  A  ", "A"),
        ("A" * 100, "A" * 100),
    ],
)
def test_normalize_name_collapses_whitespace(raw: str, expected: str) -> None:
    assert normalize_name(raw) == expected


@pytest.mark.parametrize("raw", ["", "   ", None, "\t\n"])
def test_normalize_name_rejects_empty(raw: str | None) -> None:
    assert_rule_error("MISSING_REQUIRED_FIELD", normalize_name, raw)


def test_normalize_name_rejects_too_long() -> None:
    assert_rule_error("INVALID_VALUE", normalize_name, "A" * 101)


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("HK1-2025", "2025-HK1"),
        ("2025-HK1", "2025-HK1"),
        ("hk2-2025", "2025-HK2"),
        (" 2025-hk2 ", "2025-HK2"),
        ("HK1-1999", "1999-HK1"),
    ],
)
def test_normalize_semester_valid_cases(raw: str, expected: str) -> None:
    assert normalize_semester(raw) == expected


@pytest.mark.parametrize(
    "raw",
    ["HK1-25", "2025-HK3", "HK3-2025", "2025-1", "", "   ", None, "2025_HK1", "HK1_2025"],
)
def test_normalize_semester_rejects_bad_values(raw: str | None) -> None:
    assert_rule_error("INVALID_SEMESTER", normalize_semester, raw)


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("success", "SUCCESS"),
        ("PENDING", "PENDING"),
        (" Failed ", "FAILED"),
        ("Success", "SUCCESS"),
    ],
)
def test_normalize_status_valid_cases(raw: str, expected: str) -> None:
    assert normalize_status(raw) == expected


@pytest.mark.parametrize("raw", ["DONE", "", "   ", None, "SUCCEEDED"])
def test_normalize_status_rejects_bad_values(raw: str | None) -> None:
    assert_rule_error("INVALID_STATUS", normalize_status, raw)


@pytest.mark.parametrize(
    ("raw", "expected"),
    [("  CNTT  01 ", "CNTT 01"), ("", None), ("   ", None), (None, None)],
)
def test_normalize_optional_text_valid_cases(raw: str | None, expected: str | None) -> None:
    assert normalize_optional_text(raw, "lop", 20) == expected


def test_normalize_optional_text_rejects_too_long() -> None:
    assert_rule_error("INVALID_VALUE", normalize_optional_text, "X" * 21, "lop", 20)


def test_ensure_not_future_accepts_past_and_today() -> None:
    today = date(2026, 12, 1)
    assert ensure_not_future(date(2000, 1, 1), "ngay_sinh", today=today) == date(2000, 1, 1)
    assert ensure_not_future(today, "ngay_sinh", today=today) == today


def test_ensure_not_future_rejects_tomorrow() -> None:
    today = date(2026, 12, 1)
    assert_rule_error(
        "FUTURE_DATE",
        ensure_not_future,
        date(2026, 12, 2),
        "ngay_sinh",
        today=today,
    )
