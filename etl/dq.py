"""Data quality report. Owner: B."""

from __future__ import annotations

import json
import os
from collections import Counter
from collections.abc import Mapping
from pathlib import Path
from typing import Any

import yaml

from .config import PROJECT_ROOT
from .models import LoadStats, RejectRecord, TransformResult

_STUDENT_NULL_FIELDS = ("email", "lop", "khoa")
_PAYMENT_NULL_FIELDS = ("source_updated_at",)
_LOAD_KEYS: dict[str, tuple[str, ...]] = {
    "students": ("students", "dim_sinh_vien"),
    "payments": ("payments", "fact_thanh_toan"),
}
_LOAD_FIELDS = ("inserted", "updated", "skipped")

_DIMENSION_NAMES = (
    "completeness",
    "validity",
    "uniqueness",
    "consistency",
    "timeliness",
)


def _config_path() -> Path:
    return Path(os.getenv("ETL_CONFIG", str(PROJECT_ROOT / "config" / "etl.yaml")))


def _as_float(value: Any) -> float | None:
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _dq_thresholds() -> dict[str, float | None]:
    """Read ``dq.warn_below`` / ``dq.fail_below`` from the yaml config.

    Missing section or unreadable file yields ``None`` thresholds, which means
    every dimension is unflagged.
    """
    section: Mapping[str, Any] = {}
    try:
        raw = yaml.safe_load(_config_path().read_text(encoding="utf-8")) or {}
        candidate = raw.get("dq") if isinstance(raw, Mapping) else None
        if isinstance(candidate, Mapping):
            section = candidate
    except (OSError, yaml.YAMLError):
        section = {}
    return {
        "warn_below": _as_float(section.get("warn_below")),
        "fail_below": _as_float(section.get("fail_below")),
    }


def _dimension_details(
    students: TransformResult,
    payments: TransformResult,
    load_stats: Any,
) -> dict[str, dict[str, int]]:
    """Raw numerator/denominator counts behind each dimension.

    Every dimension except validity is ``1 - numerator / denominator``;
    validity is ``numerator / denominator`` (numerator = valid records).
    """
    total_input = students.input_count + payments.input_count
    valid_students = len(students.valid)
    null_cells = sum(
        1
        for record in students.valid
        for field in _STUDENT_NULL_FIELDS
        if getattr(record, field, None) is None
    )
    combined_rejects = [*students.rejects, *payments.rejects]
    duplicate_rejects = sum(1 for r in combined_rejects if r.rule_code == "DUPLICATE")
    orphan_rejects = sum(1 for r in combined_rejects if r.rule_code == "ORPHAN_STUDENT")
    future_rejects = sum(1 for r in combined_rejects if r.rule_code == "FUTURE_DATE")
    load_section = _load_section(load_stats)
    skipped_total = sum(load_section[target]["skipped"] for target in _LOAD_KEYS)

    return {
        "completeness": {
            "numerator": null_cells,
            "denominator": len(_STUDENT_NULL_FIELDS) * valid_students,
        },
        "validity": {
            "numerator": students.valid_count + payments.valid_count,
            "denominator": total_input,
        },
        "uniqueness": {
            "numerator": duplicate_rejects,
            "denominator": total_input,
        },
        "consistency": {
            "numerator": orphan_rejects + skipped_total,
            "denominator": total_input,
        },
        "timeliness": {
            "numerator": future_rejects,
            "denominator": total_input,
        },
    }


def _dimensions(details: Mapping[str, Mapping[str, int]]) -> dict[str, float | None]:
    dimensions: dict[str, float | None] = {}
    for name in _DIMENSION_NAMES:
        numerator = details[name]["numerator"]
        denominator = details[name]["denominator"]
        if denominator == 0:
            dimensions[name] = None
        elif name == "validity":
            dimensions[name] = round(numerator / denominator, 4)
        else:
            dimensions[name] = round(1 - numerator / denominator, 4)
    return dimensions


def _flag(value: float | None, thresholds: Mapping[str, float | None]) -> str | None:
    if value is None:
        return None
    fail_below = thresholds["fail_below"]
    warn_below = thresholds["warn_below"]
    if fail_below is not None and value < fail_below:
        return "fail"
    if warn_below is not None and value < warn_below:
        return "warn"
    return None


def _flags(
    dimensions: Mapping[str, float | None],
    thresholds: Mapping[str, float | None],
) -> dict[str, str | None]:
    return {name: _flag(value, thresholds) for name, value in dimensions.items()}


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
    - five scorecard dimensions plus their numerator/denominator details
    - configured warning thresholds and per-dimension flags

    Scorecard formulas (spec 5.2):
    - completeness = 1 - null optional cells / (3 x valid students); the
      optional cells are ``email``, ``lop``, ``khoa``. No valid students ->
      ``None``.
    - validity = (valid students + valid payments) / total input.
    - uniqueness = 1 - DUPLICATE rejects / total input.
    - consistency = 1 - (ORPHAN_STUDENT rejects + load skipped) / total input.
    - timeliness = 1 - FUTURE_DATE rejects / total input.

    Assumption: the "stale vs configured age threshold" half of timeliness is
    already represented by load ``skipped`` inside consistency, so no extra
    age-threshold config is invented here. Any zero denominator yields
    ``None``. Flags are informational only and never block the load.
    """
    combined_rejects = list(students.rejects) + list(payments.rejects)
    thresholds = _dq_thresholds()
    details = _dimension_details(students, payments, load_stats)
    dimensions = _dimensions(details)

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
        "dimensions": dimensions,
        "dimension_details": details,
        "thresholds": thresholds,
        "flags": _flags(dimensions, thresholds),
    }
