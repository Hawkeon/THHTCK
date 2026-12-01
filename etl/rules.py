"""Pure normalization rules. Owner: B.

Keep these functions pure: no DB access, no logging side effects, easy to unit test.
Raise RuleError(code, reason) when a value cannot be normalized safely.

The default patterns mirror config/etl.yaml. Callers that have Settings should pass
the configured regex/format values explicitly so the YAML stays the single source
of truth.
"""

from __future__ import annotations

import re
from collections.abc import Sequence
from datetime import date, datetime

from .errors import RuleError

DEFAULT_STUDENT_ID_PATTERN = r"^SV\d{3}$"
DEFAULT_PAYMENT_ID_PATTERN = r"^GD\d{6}$"
DEFAULT_SEMESTER_PATTERN = r"^\d{4}-HK[12]$"
DEFAULT_EMAIL_PATTERN = r"^[^@\s]+@[^@\s]+\.[^@\s]+$"
DEFAULT_MAX_AMOUNT = 1_000_000_000
DEFAULT_DATE_FORMATS: tuple[str, ...] = ("%d/%m/%Y", "%Y-%m-%d", "%d-%m-%Y")
DEFAULT_DATETIME_FORMATS: tuple[str, ...] = (
    "%Y-%m-%d %H:%M:%S",
    "%Y-%m-%dT%H:%M:%S",
    "%Y-%m-%dT%H:%M:%S.%f",
    "%Y-%m-%d %H:%M",
    "%d/%m/%Y %H:%M:%S",
    "%d-%m-%Y %H:%M:%S",
    "%d/%m/%Y %H:%M",
    "%Y-%m-%dT%H:%M:%S%z",
    "%Y-%m-%d %H:%M:%S%z",
)
MAX_NAME_LENGTH = 100
MAX_EMAIL_LENGTH = 100
MIN_SEMESTER_YEAR = 1900

VALID_STATUSES = frozenset({"SUCCESS", "PENDING", "FAILED"})

_ID_SEPARATORS = re.compile(r"[\s\-_]+")


def _reason(message: str) -> str:
    """Keep reject reasons inside the etl_reject.reason(255) limit."""
    return message if len(message) <= 255 else message[:252] + "..."


def _display(value: object) -> str:
    text = repr(value)
    return text if len(text) <= 60 else text[:57] + "..."


def _clean_identifier(
    value: str | None,
    *,
    prefix: str,
    width: int,
    pattern: str,
    code: str,
) -> str:
    """Shared body for student/payment identifiers.

    Removes whitespace, '-' and '_' as required by docs/contracts.md §10.1,
    then restores the prefix and zero-pads the numeric part.
    """
    raw = "" if value is None else str(value)
    compact = _ID_SEPARATORS.sub("", raw).upper()
    if not compact:
        raise RuleError(code, _reason("empty identifier"))

    digits_only = re.fullmatch(r"\d+", compact)
    if digits_only is not None:
        compact = prefix + digits_only.group(0).zfill(width)
    else:
        prefixed = re.fullmatch(rf"{prefix}(\d+)", compact)
        if prefixed is not None:
            compact = prefix + prefixed.group(1).zfill(width)

    if re.fullmatch(pattern, compact) is None:
        raise RuleError(
            code,
            _reason(f"invalid identifier {_display(value)}; expected {pattern}"),
        )
    return compact


def normalize_student_id(
    value: str | None,
    *,
    pattern: str = DEFAULT_STUDENT_ID_PATTERN,
) -> str:
    """Return canonical SV### or raise RuleError('INVALID_STUDENT_ID', ...)."""
    return _clean_identifier(
        value,
        prefix="SV",
        width=3,
        pattern=pattern,
        code="INVALID_STUDENT_ID",
    )


def normalize_payment_id(
    value: str | None,
    *,
    pattern: str = DEFAULT_PAYMENT_ID_PATTERN,
) -> str:
    """Return canonical GD###### or raise RuleError('INVALID_PAYMENT_ID', ...)."""
    return _clean_identifier(
        value,
        prefix="GD",
        width=6,
        pattern=pattern,
        code="INVALID_PAYMENT_ID",
    )


def parse_date(value: str | None, formats: Sequence[str] | None = None) -> date:
    """Parse one of the accepted date formats or raise RuleError('INVALID_DATE', ...)."""
    text = "" if value is None else str(value).strip()
    if not text:
        raise RuleError("INVALID_DATE", _reason("empty date"))

    accepted = tuple(formats or DEFAULT_DATE_FORMATS)
    for fmt in accepted:
        try:
            return datetime.strptime(text, fmt).date()
        except ValueError:
            continue

    raise RuleError(
        "INVALID_DATE",
        _reason(f"cannot parse date {_display(value)} with formats {accepted}"),
    )


def parse_datetime(
    value: str | None,
    formats: Sequence[str] | None = None,
) -> datetime:
    """Parse updated_at values (date-only values become midnight).

    Accepts the configured date formats plus common datetime variants.
    Timezone suffixes are stripped so dedup comparisons always use naive datetimes.
    """
    text = "" if value is None else str(value).strip()
    if not text:
        raise RuleError("INVALID_DATE", _reason("empty datetime"))

    accepted: list[str] = list(DEFAULT_DATETIME_FORMATS)
    for fmt in formats or DEFAULT_DATE_FORMATS:
        if fmt not in accepted:
            accepted.append(fmt)
    for fmt in DEFAULT_DATE_FORMATS:
        if fmt not in accepted:
            accepted.append(fmt)

    candidates = [text]
    if text.endswith(("Z", "z")):
        candidates.append(text[:-1])

    for candidate in candidates:
        for fmt in accepted:
            try:
                parsed = datetime.strptime(candidate, fmt)
            except ValueError:
                continue
            if parsed.tzinfo is not None:
                parsed = parsed.replace(tzinfo=None)
            return parsed

    raise RuleError(
        "INVALID_DATE",
        _reason(f"cannot parse datetime {_display(value)}"),
    )


def normalize_money(
    value: str | int | None,
    *,
    max_amount: int = DEFAULT_MAX_AMOUNT,
) -> int:
    """Return an integer VND amount or raise RuleError('INVALID_AMOUNT', ...)."""
    if isinstance(value, bool):
        raise RuleError("INVALID_AMOUNT", _reason("boolean is not an amount"))
    if isinstance(value, int):
        amount = value
    else:
        text = "" if value is None else str(value).strip()
        if not text:
            raise RuleError("INVALID_AMOUNT", _reason("empty amount"))
        if "-" in text or "+" in text:
            raise RuleError(
                "INVALID_AMOUNT",
                _reason(f"amount must be positive: {_display(value)}"),
            )
        cleaned = re.sub(r"[.,\s]", "", text)
        if re.fullmatch(r"\d+", cleaned) is None:
            raise RuleError(
                "INVALID_AMOUNT",
                _reason(f"amount is not numeric: {_display(value)}"),
            )
        amount = int(cleaned)

    if amount <= 0 or amount > max_amount:
        raise RuleError(
            "INVALID_AMOUNT",
            _reason(f"amount {amount} outside 0..{max_amount}"),
        )
    return amount


def normalize_email(
    value: str | None,
    *,
    pattern: str = DEFAULT_EMAIL_PATTERN,
    max_length: int = MAX_EMAIL_LENGTH,
) -> str | None:
    """Trim/lowercase an email. Invalid optional email becomes None (warning)."""
    if value is None:
        return None
    text = str(value).strip().lower()
    if not text:
        return None
    if len(text) > max_length:
        return None
    if re.fullmatch(pattern, text) is None:
        return None
    return text


def normalize_name(
    value: str | None,
    *,
    max_length: int = MAX_NAME_LENGTH,
) -> str:
    """Trim and collapse whitespace; reject empty/too-long names."""
    text = "" if value is None else " ".join(str(value).split())
    if not text:
        raise RuleError("MISSING_REQUIRED_FIELD", _reason("ho_ten is required"))
    if len(text) > max_length:
        raise RuleError(
            "INVALID_VALUE",
            _reason(f"ho_ten exceeds {max_length} characters"),
        )
    return text


def normalize_semester(
    value: str | None,
    *,
    pattern: str = DEFAULT_SEMESTER_PATTERN,
) -> str:
    """Return canonical YYYY-HK1/YYYY-HK2 or raise RuleError('INVALID_SEMESTER', ...)."""
    text = "" if value is None else re.sub(r"\s+", "", str(value)).upper()
    if not text:
        raise RuleError("INVALID_SEMESTER", _reason("empty semester"))

    match = re.fullmatch(r"HK([12])-(\d{4})", text)
    if match is not None:
        text = f"{match.group(2)}-HK{match.group(1)}"

    if re.fullmatch(pattern, text) is None:
        raise RuleError(
            "INVALID_SEMESTER",
            _reason(f"invalid semester {_display(value)}; expected {pattern}"),
        )

    year = int(text[:4])
    if year < MIN_SEMESTER_YEAR:
        raise RuleError(
            "INVALID_SEMESTER",
            _reason(f"semester year {year} is before {MIN_SEMESTER_YEAR}"),
        )
    return text


def normalize_status(value: str | None) -> str:
    """Return SUCCESS/PENDING/FAILED or raise RuleError('INVALID_STATUS', ...)."""
    text = "" if value is None else str(value).strip().upper()
    if text not in VALID_STATUSES:
        raise RuleError(
            "INVALID_STATUS",
            _reason(f"invalid status {_display(value)}; expected one of {sorted(VALID_STATUSES)}"),
        )
    return text


def normalize_optional_text(
    value: str | None,
    field: str,
    max_length: int,
) -> str | None:
    """Trim/collapse an optional text field; blank becomes None."""
    if value is None:
        return None
    text = " ".join(str(value).split())
    if not text:
        return None
    if len(text) > max_length:
        raise RuleError(
            "INVALID_VALUE",
            _reason(f"{field} exceeds {max_length} characters"),
        )
    return text


def ensure_not_future(
    value: date,
    field: str,
    *,
    today: date | None = None,
) -> date:
    """Raise RuleError('FUTURE_DATE', ...) when a business date is in the future."""
    current = today or date.today()
    if value > current:
        raise RuleError(
            "FUTURE_DATE",
            _reason(f"{field} {value.isoformat()} is after {current.isoformat()}"),
        )
    return value
