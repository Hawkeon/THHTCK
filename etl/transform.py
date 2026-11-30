"""Transform layer. Owner: B.

Reads raw rows from staging, applies rules, deduplicates, and returns canonical
records plus reject/superseded records. Does not write dim/fact.
"""

from __future__ import annotations

from .config import Settings
from .models import TransformResult


def transform_students(
    batch_id: str,
    settings: Settings | None = None,
) -> TransformResult:
    """Transform stg_sinh_vien into StudentCanonical records + rejects."""
    raise NotImplementedError("B05: implement student transform")


def transform_payments(
    batch_id: str,
    known_student_ids: set[str],
    settings: Settings | None = None,
) -> TransformResult:
    """Transform stg_thanh_toan into PaymentCanonical records + rejects.

    known_student_ids must contain every ma_sv that exists in dim_sinh_vien
    plus every ma_sv that is valid in the current student transform.
    """
    raise NotImplementedError("B06: implement payment transform")
