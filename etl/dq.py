"""Data quality report. Owner: B."""

from __future__ import annotations

import json
from collections import Counter
from collections.abc import Mapping
from typing import Any

from .models import LoadStats, RejectRecord, TransformResult

_STUDENT_NULL_FIELDS = ("email", "lop", "khoa")
_PAYMENT_NULL_FIELDS = ("source_updated_at",)
_LOAD_KEYS: dict[str, tuple[str, ...]] = {
    "students": ("students", "dim_sinh_vien"),
    "payments": ("payments", "fact_thanh_toan"),
}
_LOAD_FIELDS = ("inserted", "updated", "skipped")


def _count_by_code(rejects: list[RejectRecord]) -> dict[str, int]:
    counts = Counter(reject.rule_code for reject in rejects)
    return dict(sorted(counts.items()))


def _warning_counts(*results: TransformResult) -> dict[str, int]:
    counts: Counter[str] = Counter()
    for result in results:
        warnings = getattr(result, "warnings", [])
        if not isinstance(warnings, list):
            continue
        for warning in warnings:
            if isinstance(warning, Mapping):
                code = warning.get("rule_code")
            else:
                code = getattr(warning, "rule_code", None)
            if code:
                counts[str(code)] += 1
    return dict(sorted(counts.items()))


def _null_rates(result: TransformResult, fields: tuple[str, ...]) -> dict[str, float]:
    total = len(result.valid)
    if total == 0:
        return {field: 0.0 for field in fields}
    return {
        field: round(
            sum(1 for record in result.valid if getattr(record, field, None) is None)
            / total,
            4,
        )
        for field in fields
    }


def _source_section(
    result: TransformResult,
    null_fields: tuple[str, ...],
) -> dict[str, Any]:
    duplicate_count = sum(
        1 for reject in result.rejects if reject.rule_code == "DUPLICATE"
    )
    return {
        "input": result.input_count,
        "valid": result.valid_count,
        "rejected": result.reject_count,
        "duplicate_count": duplicate_count,
        "null_rates": _null_rates(result, null_fields),
    }


def _as_int(value: Any) -> int:
    try:
        return int(value or 0)
    except (TypeError, ValueError):
        return 0


def _load_counts(raw: Any) -> dict[str, int]:
    if raw is None:
        return {field: 0 for field in _LOAD_FIELDS}
    if isinstance(raw, LoadStats):
        return {field: getattr(raw, field) for field in _LOAD_FIELDS}
    if isinstance(raw, Mapping):
        return {field: _as_int(raw.get(field, 0)) for field in _LOAD_FIELDS}
    return {field: _as_int(getattr(raw, field, 0)) for field in _LOAD_FIELDS}


def _load_section(load_stats: Any) -> dict[str, dict[str, int]]:
    stats = load_stats if isinstance(load_stats, Mapping) else {}
    section: dict[str, dict[str, int]] = {}
    for target, candidates in _LOAD_KEYS.items():
        raw = None
        for key in candidates:
            if key in stats:
                raw = stats[key]
                break
        section[target] = _load_counts(raw)
    return section


def build_dq_report(
    students: TransformResult,
    payments: TransformResult,
    load_stats: dict,
) -> dict:
    """Return a JSON-serializable DQ report.

    Includes:
    - input/valid/rejected counts per source
    - duplicate counts and null rates per source
    - reconciliation flags (input == valid + rejected)
    - reject counts by rule_code
    - warning counts (optional fields such as email)
    - load counts per table
    """
    combined_rejects = list(students.rejects) + list(payments.rejects)

    return {
        "students": _source_section(students, _STUDENT_NULL_FIELDS),
        "payments": _source_section(payments, _PAYMENT_NULL_FIELDS),
        "reconciliation": {
            "students_ok": students.input_count
            == students.valid_count + students.reject_count,
            "payments_ok": payments.input_count
            == payments.valid_count + payments.reject_count,
        },
        "reject_by_code": _count_by_code(combined_rejects),
        "warnings": _warning_counts(students, payments),
        "load": _load_section(load_stats),
    }


def rejects_to_rows(rejects: list[RejectRecord]) -> list[dict]:
    """Flatten RejectRecord objects for CSV export (rejects.csv).

    ``raw`` is serialized as JSON text because csv.DictWriter can only write
    scalars. Key order is fixed so the CSV header is stable across runs.
    """
    return [
        {
            "source": reject.source,
            "row_no": reject.row_no,
            "rule_code": reject.rule_code,
            "reason": reject.reason,
            "disposition": reject.disposition,
            "raw": json.dumps(
                reject.raw,
                ensure_ascii=False,
                sort_keys=True,
                default=str,
            ),
        }
        for reject in rejects
    ]
