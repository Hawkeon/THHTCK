"""Data quality report. Owner: B."""

from __future__ import annotations

from .models import RejectRecord, TransformResult


def build_dq_report(
    students: TransformResult,
    payments: TransformResult,
    load_stats: dict,
) -> dict:
    """Return a JSON-serializable DQ report.

    Must include:
    - input/valid/rejected counts per source
    - reconciliation flags
    - reject counts by rule_code
    - load counts per table
    """
    raise NotImplementedError("B07: implement DQ report")


def rejects_to_rows(rejects: list[RejectRecord]) -> list[dict]:
    """Flatten RejectRecord objects for CSV export (rejects.csv)."""
    raise NotImplementedError("B07: implement reject export")
