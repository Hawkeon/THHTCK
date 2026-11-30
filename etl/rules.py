"""Pure normalization rules. Owner: B.

Keep these functions pure: no DB access, no logging side effects, easy to unit test.
Raise RuleError(code, reason) when a value cannot be normalized safely.
"""

from __future__ import annotations

from collections.abc import Sequence
from datetime import date


def normalize_student_id(value: str) -> str:
    """Return canonical SV### or raise RuleError('INVALID_STUDENT_ID', ...)."""
    raise NotImplementedError("B02: normalize_student_id")


def normalize_payment_id(value: str) -> str:
    """Return canonical GD###### or raise RuleError('INVALID_PAYMENT_ID', ...)."""
    raise NotImplementedError("B02: normalize_payment_id")


def parse_date(value: str, formats: Sequence[str]) -> date:
    """Parse one of the accepted date formats or raise RuleError('INVALID_DATE', ...)."""
    raise NotImplementedError("B02: parse_date")


def normalize_money(value: str) -> int:
    """Return an integer VND amount or raise RuleError('INVALID_AMOUNT', ...)."""
    raise NotImplementedError("B02: normalize_money")


def normalize_email(value: str | None) -> str | None:
    """Trim/lowercase an email. Invalid optional email becomes None (warning)."""
    raise NotImplementedError("B02: normalize_email")


def normalize_name(value: str) -> str:
    """Trim and collapse whitespace; reject empty/too-long names."""
    raise NotImplementedError("B02: normalize_name")


def normalize_semester(value: str) -> str:
    """Return canonical YYYY-HK1/YYYY-HK2 or raise RuleError('INVALID_SEMESTER', ...)."""
    raise NotImplementedError("B02: normalize_semester")


def normalize_status(value: str) -> str:
    """Return SUCCESS/PENDING/FAILED or raise RuleError('INVALID_STATUS', ...)."""
    raise NotImplementedError("B02: normalize_status")
