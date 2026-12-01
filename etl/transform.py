"""Transform layer. Owner: B.

Reads raw rows from staging, applies rules, deduplicates, and returns canonical
records plus reject/superseded records. Does not write dim/fact.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime
from typing import Any

from pydantic import ValidationError

from .config import Settings, get_settings
from .csv_utils import CsvRecord, parse_record
from .db import target_connection
from .errors import RuleError, TransformError
from .extract import STUDENT_HEADER
from .logging import get_logger
from .models import (
    PaymentCanonical,
    RejectRecord,
    StudentCanonical,
    TransformResult,
)
from .rules import (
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

logger = get_logger("transform")

CSV_SOURCE = "CSV"
MYSQL_SOURCE = "MYSQL"
DUPLICATE_CODE = "DUPLICATE"
INVALID_EMAIL_CODE = "INVALID_EMAIL"
INVALID_CSV_ROW_CODE = "INVALID_CSV_ROW"

_STUDENT_SELECT = """
SELECT row_no, ma_sv_raw, ho_ten_raw, ngay_sinh_raw, email_raw,
       lop_raw, khoa_raw, updated_at_raw, raw_line
FROM stg_sinh_vien
WHERE batch_id = %s
ORDER BY row_no, stg_id
"""

_PAYMENT_SELECT = """
SELECT row_no, ma_giao_dich_raw, ma_sv_raw, so_tien_raw,
       ngay_thanh_toan_raw, hoc_ky_raw, trang_thai_raw, updated_at_raw, raw_json
FROM stg_thanh_toan
WHERE batch_id = %s
ORDER BY row_no, stg_id
"""

_STUDENT_REQUIRED = (
    ("ma_sv", "ma_sv_raw"),
    ("ho_ten", "ho_ten_raw"),
    ("ngay_sinh", "ngay_sinh_raw"),
    ("updated_at", "updated_at_raw"),
)

_PAYMENT_REQUIRED = (
    ("ma_giao_dich", "ma_giao_dich_raw"),
    ("ma_sv", "ma_sv_raw"),
    ("so_tien", "so_tien_raw"),
    ("ngay_thanh_toan", "ngay_thanh_toan_raw"),
    ("hoc_ky", "hoc_ky_raw"),
    ("trang_thai", "trang_thai_raw"),
    ("updated_at", "updated_at_raw"),
)

_MIN_DATETIME = datetime.min


@dataclass(frozen=True)
class Candidate:
    """A valid canonical record plus the staging context needed for rejects."""

    row_no: int
    record: StudentCanonical | PaymentCanonical
    raw: dict[str, Any]


def _is_blank(value: Any) -> bool:
    return value is None or (isinstance(value, str) and not value.strip())


def _find_missing(row: dict[str, Any], required: Sequence[tuple[str, str]]) -> list[str]:
    return [field for field, column in required if _is_blank(row.get(column))]


def _csv_record(raw_line: Any) -> CsvRecord | None:
    """Parse a staging ``raw_line`` as one logical CSV record.

    Shared with extract (``etl.csv_utils``) so both layers agree on quoted
    commas, embedded newlines, padding and strict parse failures. ``None`` means
    there is no raw line to inspect.
    """
    if not isinstance(raw_line, str) or not raw_line.strip():
        return None
    return parse_record(raw_line)


def _csv_cell_count(raw_line: Any) -> int | None:
    """Count the cells in a staging ``raw_line``; ``None`` when unparseable.

    Extract pads short rows and stores the complete logical record verbatim,
    so re-parsing the raw line is the only way to detect a row with *more*
    cells than the header (``dict(zip(...))`` silently dropped those extras
    upstream). A malformed record has no reliable count and returns ``None``;
    callers check ``_csv_record(...).is_malformed`` first.
    """
    record = _csv_record(raw_line)
    return None if record is None else record.cell_count


def _csv_row_reject(
    raw: dict[str, Any],
    row_no: int,
    got: int,
    expected: int,
) -> RejectRecord:
    return RejectRecord(
        source=CSV_SOURCE,
        raw=raw,
        rule_code=INVALID_CSV_ROW_CODE,
        reason=(
            f"CSV row has {got} cells but header defines {expected} "
            f"column(s); extra cells would be silently truncated"
        )[:255],
        disposition="REJECTED",
        row_no=row_no,
    )


def _csv_parse_reject(
    raw: dict[str, Any],
    row_no: int,
    error: str,
) -> RejectRecord:
    return RejectRecord(
        source=CSV_SOURCE,
        raw=raw,
        rule_code=INVALID_CSV_ROW_CODE,
        reason=(
            "CSV row is not parseable as one strict record: "
            f"{error}; raw text preserved for audit"
        )[:255],
        disposition="REJECTED",
        row_no=row_no,
    )


def _rule_reject(
    source: str,
    raw: dict[str, Any],
    row_no: int,
    error: RuleError,
) -> RejectRecord:
    return RejectRecord(
        source=source,
        raw=raw,
        rule_code=error.code,
        reason=error.reason,
        disposition="REJECTED",
        row_no=row_no,
    )


def _record_updated_at(record: StudentCanonical | PaymentCanonical) -> datetime | None:
    value = record.source_updated_at
    if value is not None and value.tzinfo is not None:
        return value.replace(tzinfo=None)
    return value


def _candidate_sort_key(candidate: Candidate) -> tuple[bool, datetime, int]:
    """Sort key implementing source_updated_at DESC, row_no DESC.

    A missing source_updated_at sorts below every real timestamp (False < True);
    among null timestamps row_no alone decides. The basis is spelled out in the
    superseded reason so the fallback is auditable.
    """
    updated_at = _record_updated_at(candidate.record)
    return (updated_at is not None, updated_at or _MIN_DATETIME, candidate.row_no)


def _duplicate_reason(
    key_attr: str,
    key_value: str,
    keeper: Candidate,
    duplicate: Candidate,
) -> str:
    keeper_updated = _record_updated_at(keeper.record)
    duplicate_updated = _record_updated_at(duplicate.record)

    keeper_part = f"row_no={keeper.row_no}"
    if keeper_updated is None:
        keeper_part += ", source_updated_at=null"
    else:
        keeper_part += f", source_updated_at={keeper_updated.isoformat(sep=' ')}"

    if keeper_updated is None or duplicate_updated is None:
        basis = "null source_updated_at; row_no DESC fallback"
    else:
        basis = "source_updated_at DESC, row_no DESC"

    reason = (
        f"duplicate {key_attr}={key_value}; kept {keeper_part}; "
        f"superseded row_no={duplicate.row_no} ({basis})"
    )
    return reason[:255]


def deduplicate(
    candidates: Sequence[Candidate],
    key_attr: str,
    source: str,
) -> tuple[list[StudentCanonical | PaymentCanonical], list[RejectRecord]]:
    """Keep the newest record per business key, supersede the rest.

    Deterministic: source_updated_at DESC, row_no DESC; the first record of each
    group is kept. Records without source_updated_at use row_no as the only
    tie-breaker. Kept records are returned in row_no order.
    """
    groups: dict[str, list[Candidate]] = {}
    for candidate in candidates:
        key = str(getattr(candidate.record, key_attr))
        groups.setdefault(key, []).append(candidate)

    kept: list[Candidate] = []
    rejects: list[RejectRecord] = []

    for key, group in groups.items():
        ordered = sorted(group, key=_candidate_sort_key, reverse=True)
        keeper = ordered[0]
        kept.append(keeper)
        for duplicate in ordered[1:]:
            rejects.append(
                RejectRecord(
                    source=source,
                    raw=duplicate.raw,
                    rule_code=DUPLICATE_CODE,
                    reason=_duplicate_reason(key_attr, key, keeper, duplicate),
                    disposition="SUPERSEDED",
                    row_no=duplicate.row_no,
                )
            )

    kept.sort(key=lambda candidate: candidate.row_no)
    rejects.sort(key=_reject_sort_key)
    return [candidate.record for candidate in kept], rejects


def _reject_sort_key(reject: RejectRecord) -> tuple[bool, int, str]:
    return (reject.row_no is None, reject.row_no or 0, reject.rule_code)


def _finalize(result: TransformResult) -> TransformResult:
    result.finalize()
    if result.input_count != result.valid_count + result.reject_count:
        raise TransformError(
            "count invariant broken: "
            f"input={result.input_count} valid={result.valid_count} "
            f"rejected={result.reject_count}"
        )
    return result


def _fetch_rows(batch_id: str, settings: Settings, sql: str) -> list[dict[str, Any]]:
    with target_connection(settings) as connection:
        with connection.cursor() as cursor:
            cursor.execute(sql, (batch_id,))
            return list(cursor.fetchall())


def _build_student(
    row: dict[str, Any],
    settings: Settings,
) -> tuple[StudentCanonical, dict[str, Any] | None]:
    missing = _find_missing(row, _STUDENT_REQUIRED)
    if missing:
        raise RuleError(
            "MISSING_REQUIRED_FIELD",
            f"missing required field(s): {', '.join(missing)}",
        )

    rules = settings.rules
    raw_email = row.get("email_raw")
    email = normalize_email(
        raw_email,
        pattern=rules.email_regex,
    )

    student = StudentCanonical(
        ma_sv=normalize_student_id(row.get("ma_sv_raw"), pattern=rules.student_id_regex),
        ho_ten=normalize_name(row.get("ho_ten_raw")),
        ngay_sinh=ensure_not_future(
            parse_date(row.get("ngay_sinh_raw"), rules.date_formats),
            "ngay_sinh",
        ),
        email=email,
        lop=normalize_optional_text(row.get("lop_raw"), "lop", 20),
        khoa=normalize_optional_text(row.get("khoa_raw"), "khoa", 100),
        source_updated_at=parse_datetime(row.get("updated_at_raw"), rules.date_formats),
    )

    warning: dict[str, Any] | None = None
    if email is None and not _is_blank(raw_email):
        warning = {
            "rule_code": INVALID_EMAIL_CODE,
            "field": "email",
            "row_no": row.get("row_no"),
            "value": str(raw_email),
        }
    return student, warning


def _build_payment(
    row: dict[str, Any],
    settings: Settings,
    known_student_ids: set[str],
) -> PaymentCanonical:
    missing = _find_missing(row, _PAYMENT_REQUIRED)
    if missing:
        raise RuleError(
            "MISSING_REQUIRED_FIELD",
            f"missing required field(s): {', '.join(missing)}",
        )

    rules = settings.rules
    ma_sv = normalize_student_id(row.get("ma_sv_raw"), pattern=rules.student_id_regex)

    payment = PaymentCanonical(
        ma_giao_dich=normalize_payment_id(
            row.get("ma_giao_dich_raw"),
            pattern=rules.payment_id_regex,
        ),
        ma_sv=ma_sv,
        so_tien=normalize_money(row.get("so_tien_raw"), max_amount=rules.max_amount),
        ngay_thanh_toan=ensure_not_future(
            parse_date(row.get("ngay_thanh_toan_raw"), rules.date_formats),
            "ngay_thanh_toan",
        ),
        hoc_ky=normalize_semester(
            row.get("hoc_ky_raw"),
            pattern=rules.semester_regex,
        ),
        trang_thai=normalize_status(row.get("trang_thai_raw")),
        source_updated_at=parse_datetime(row.get("updated_at_raw"), rules.date_formats),
    )

    if ma_sv not in known_student_ids:
        raise RuleError(
            "ORPHAN_STUDENT",
            f"ma_sv={ma_sv} is not present in known_student_ids",
        )
    return payment


def transform_students(
    batch_id: str,
    settings: Settings | None = None,
) -> TransformResult:
    """Transform stg_sinh_vien into StudentCanonical records + rejects."""
    settings = settings or get_settings()
    rows = _fetch_rows(batch_id, settings, _STUDENT_SELECT)

    candidates: list[Candidate] = []
    rejects: list[RejectRecord] = []
    warnings: list[dict[str, Any]] = []

    for row in rows:
        raw = dict(row)
        row_no = int(row.get("row_no") or 0)

        # Before any business validation: a malformed logical record or a
        # cell-count mismatch must be rejected, never truncated into a
        # confusing MISSING_REQUIRED_FIELD. Extract stores the whole logical
        # record (embedded newlines included), so this re-parse sees the same
        # cells extract did.
        csv_record = _csv_record(row.get("raw_line"))
        if csv_record is not None and csv_record.is_malformed:
            rejects.append(
                _csv_parse_reject(raw, row_no, csv_record.error or "unknown error")
            )
            continue
        cell_count = _csv_cell_count(row.get("raw_line"))
        if cell_count is not None and cell_count > len(STUDENT_HEADER):
            rejects.append(
                _csv_row_reject(raw, row_no, cell_count, len(STUDENT_HEADER))
            )
            continue

        try:
            student, warning = _build_student(row, settings)
        except RuleError as error:
            rejects.append(_rule_reject(CSV_SOURCE, raw, row_no, error))
            continue
        except ValidationError as error:
            raise TransformError(
                f"unexpected validation failure for CSV row {row_no}: {error}"
            ) from error

        if warning is not None:
            warnings.append(warning)
            logger.warning(
                "invalid optional email; storing NULL (row_no=%s): %s",
                row_no,
                warning["value"],
            )
        candidates.append(Candidate(row_no=row_no, record=student, raw=raw))

    kept, duplicate_rejects = deduplicate(candidates, "ma_sv", CSV_SOURCE)
    rejects.extend(duplicate_rejects)
    rejects.sort(key=_reject_sort_key)

    result = TransformResult(valid=kept, rejects=rejects, input_count=len(rows))
    # Attributes beyond the shared dataclass fields are how B surfaces warnings
    # to build_dq_report without changing etl/models.py (owner: foundation).
    result.warnings = warnings
    _finalize(result)

    logger.info(
        "transform_students input=%d valid=%d rejected=%d warnings=%d",
        result.input_count,
        result.valid_count,
        result.reject_count,
        len(warnings),
    )
    return result


def transform_payments(
    batch_id: str,
    known_student_ids: set[str],
    settings: Settings | None = None,
) -> TransformResult:
    """Transform stg_thanh_toan into PaymentCanonical records + rejects.

    known_student_ids must contain every ma_sv that exists in dim_sinh_vien
    plus every ma_sv that is valid in the current student transform.
    """
    settings = settings or get_settings()
    rows = _fetch_rows(batch_id, settings, _PAYMENT_SELECT)

    candidates: list[Candidate] = []
    rejects: list[RejectRecord] = []

    for row in rows:
        raw = dict(row)
        row_no = int(row.get("row_no") or 0)
        try:
            payment = _build_payment(row, settings, known_student_ids)
        except RuleError as error:
            rejects.append(_rule_reject(MYSQL_SOURCE, raw, row_no, error))
            continue
        except ValidationError as error:
            raise TransformError(
                f"unexpected validation failure for MYSQL row {row_no}: {error}"
            ) from error

        candidates.append(Candidate(row_no=row_no, record=payment, raw=raw))

    kept, duplicate_rejects = deduplicate(candidates, "ma_giao_dich", MYSQL_SOURCE)
    rejects.extend(duplicate_rejects)
    rejects.sort(key=_reject_sort_key)

    result = TransformResult(valid=kept, rejects=rejects, input_count=len(rows))
    result.warnings = []
    _finalize(result)

    logger.info(
        "transform_payments input=%d valid=%d rejected=%d",
        result.input_count,
        result.valid_count,
        result.reject_count,
    )
    return result
