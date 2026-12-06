"""Data quality report. Owner: B."""

from __future__ import annotations

import json
from collections import Counter
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from .config import DQ_DIMENSIONS, Settings, get_settings
from .models import LoadStats, RejectRecord, TransformResult

_STUDENT_NULL_FIELDS = ("email", "lop", "khoa")
_PAYMENT_NULL_FIELDS = ("source_updated_at",)
_LOAD_KEYS: dict[str, tuple[str, ...]] = {
    "students": ("students", "dim_sinh_vien"),
    "payments": ("payments", "fact_thanh_toan"),
}
_LOAD_FIELDS = ("inserted", "updated", "skipped")

_DIMENSION_NAMES = DQ_DIMENSIONS
_EMPTY_DIMENSION = "—"

# "warn" is the default so an existing config without dq.policy never blocks.
_DEFAULT_POLICY = "warn"


@dataclass(frozen=True)
class DqBreach:
    """One dimension below its configured minimum."""

    dimension: str
    value: float
    minimum: float


@dataclass(frozen=True)
class DqGateResult:
    """Outcome of evaluating the per-dimension DQ gate."""

    policy: str
    minimums: dict[str, float] = field(default_factory=dict)
    breaches: tuple[DqBreach, ...] = ()

    @property
    def breached_dimensions(self) -> tuple[str, ...]:
        return tuple(breach.dimension for breach in self.breaches)

    @property
    def failed(self) -> bool:
        """True only when policy=fail and at least one dimension is below."""
        return self.policy == "fail" and bool(self.breaches)


def evaluate_dq_gate(
    dimensions: Mapping[str, float | None],
    settings: Settings | None = None,
) -> DqGateResult:
    """Compare each dimension with its ``dq.min_thresholds`` minimum.

    ``None`` dimensions (zero denominator, no data) are never breached. No
    Settings and no configured minimums means an empty result, which is the
    fully backward-compatible path: the report is still produced but nothing
    can block a load.
    """
    resolved = settings or get_settings()
    policy = resolved.dq_policy or _DEFAULT_POLICY
    minimums = dict(resolved.dq_min_thresholds or ())

    breaches: list[DqBreach] = []
    for name in _DIMENSION_NAMES:
        minimum = minimums.get(name)
        value = dimensions.get(name)
        if minimum is None or value is None:
            continue
        if value < minimum:
            breaches.append(
                DqBreach(dimension=name, value=float(value), minimum=float(minimum))
            )

    return DqGateResult(policy=policy, minimums=minimums, breaches=tuple(breaches))


def gate_section(gate: DqGateResult) -> dict[str, Any]:
    """JSON-serializable summary embedded in ``dq_report.json``."""
    return {
        "policy": gate.policy,
        "minimums": dict(gate.minimums),
        "breached": list(gate.breached_dimensions),
        "failed": gate.failed,
    }


def _dq_thresholds(settings: Settings | None) -> dict[str, float | None]:
    """Return ``dq.warn_below`` / ``dq.fail_below`` from the given Settings.

    The Settings object is the only source of truth: there is no path/env
    re-read here, so alternate configs are honoured. No Settings passed means
    the process default (``get_settings()``), which keeps 3-argument
    ``build_dq_report`` calls working. Missing thresholds leave every
    dimension unflagged.
    """
    resolved = settings or get_settings()
    return {
        "warn_below": resolved.dq_warn_below,
        "fail_below": resolved.dq_fail_below,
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
            # Only orphan payments are inconsistent. Load skips (idempotent
            # rerun / STALE_RECORD policy) are correct behaviour, not DQ errors.
            "numerator": orphan_rejects,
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
    settings: Settings | None = None,
    *,
    extra_rejects: Sequence[RejectRecord] = (),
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

    ``settings`` supplies the DQ thresholds; omitting it keeps the 3-argument
    contract working by using the process default Settings. ``extra_rejects``
    are load-time rejects known only after the load (STALE_RECORD): they join
    ``reject_by_code`` so the artifact matches ``etl_reject``, but they never
    affect the scorecard (an idempotent skip is not a DQ failure).

    Scorecard formulas (spec 5.2):
    - completeness = 1 - null optional cells / (3 x valid students); the
      optional cells are ``email``, ``lop``, ``khoa``. No valid students ->
      ``None``.
    - validity = (valid students + valid payments) / total input.
    - uniqueness = 1 - DUPLICATE rejects / total input.
    - consistency = 1 - ORPHAN_STUDENT rejects / total input. Load skips and
      STALE_RECORD rejects are correct idempotency, not inconsistency.
    - timeliness = 1 - FUTURE_DATE rejects / total input.

    Any zero denominator yields ``None``. The ``flags`` and ``gate`` sections
    are informational here; ``pipeline.run`` decides whether ``gate`` blocks
    the load based on ``dq.policy``.
    """
    combined_rejects = list(students.rejects) + list(payments.rejects)
    thresholds = _dq_thresholds(settings)
    details = _dimension_details(students, payments, load_stats)
    dimensions = _dimensions(details)
    reject_by_code = _count_by_code([*combined_rejects, *extra_rejects])

    return {
        "students": _source_section(students, _STUDENT_NULL_FIELDS),
        "payments": _source_section(payments, _PAYMENT_NULL_FIELDS),
        "reconciliation": {
            "students_ok": students.input_count
            == students.valid_count + students.reject_count,
            "payments_ok": payments.input_count
            == payments.valid_count + payments.reject_count,
        },
        "reject_by_code": reject_by_code,
        "warnings": _warning_counts(students, payments),
        "load": _load_section(load_stats),
        "dimensions": dimensions,
        "dimension_details": details,
        "thresholds": thresholds,
        "flags": _flags(dimensions, thresholds),
        "gate": gate_section(evaluate_dq_gate(dimensions, settings)),
    }


def _format_dimension(value: float | None) -> str:
    return _EMPTY_DIMENSION if value is None else str(value)


def render_dq_trend(reports_dir: Path, last: int | None = None) -> str:
    """Render a markdown DQ table across ``run_*/dq_report.json`` artifacts.

    Directories are ordered by their mtime ascending (oldest first); ``last``
    keeps only the newest N runs. The batch column is the directory name with
    the ``run_`` prefix stripped. ``None`` dimensions render as ``—``.
    Corrupt reports or reports without a ``dimensions`` mapping are skipped.
    """
    reports_dir = Path(reports_dir)
    candidates: list[tuple[float, Path]] = []
    for path in reports_dir.glob("run_*/dq_report.json"):
        try:
            mtime = path.parent.stat().st_mtime
        except OSError:
            continue
        candidates.append((mtime, path))
    candidates.sort(key=lambda item: (item[0], str(item[1])))

    if last is not None:
        candidates = candidates[-last:] if last > 0 else []

    rows: list[list[str]] = []
    for _, path in candidates:
        try:
            report = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            continue
        if not isinstance(report, Mapping):
            continue
        dimensions = report.get("dimensions")
        if not isinstance(dimensions, Mapping):
            continue
        batch = path.parent.name.removeprefix("run_")
        rows.append(
            [batch, *(_format_dimension(dimensions.get(name)) for name in _DIMENSION_NAMES)]
        )

    if not rows:
        return f"No dq_report.json found under {reports_dir}"

    header = ["batch", *_DIMENSION_NAMES]
    lines = [
        "| " + " | ".join(header) + " |",
        "|" + "|".join(["---"] * len(header)) + "|",
    ]
    lines.extend("| " + " | ".join(row) + " |" for row in rows)
    return "\n".join(lines)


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
