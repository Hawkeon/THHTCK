"""Load layer. Owner: C.

Writes to edu_dw. All writes must be idempotent: upsert by business key,
never truncate tables to "fix" a rerun.
"""

from __future__ import annotations

from typing import Any

from .config import Settings
from .models import LoadStats, PaymentCanonical, RejectRecord, StudentCanonical


def load_rejects(
    rejects: list[RejectRecord],
    batch_id: str,
    settings: Settings | None = None,
) -> int:
    """Insert reject records using a separate autocommit connection.

    Returns the number of rows written.
    """
    raise NotImplementedError("C02: implement load_rejects")


def load_students(
    students: list[StudentCanonical],
    batch_id: str,
    settings: Settings | None = None,
    connection: Any | None = None,
) -> LoadStats:
    """Upsert dim_sinh_vien (SCD1), skipping records older than the stored version.

    If connection is provided, the caller owns the transaction; this function
    must not commit, rollback or close it.
    """
    raise NotImplementedError("C02: implement load_students")


def load_payments(
    payments: list[PaymentCanonical],
    batch_id: str,
    settings: Settings | None = None,
    connection: Any | None = None,
) -> LoadStats:
    """Upsert fact_thanh_toan by ma_giao_dich, resolving student_sk.

    If connection is provided, the caller owns the transaction; this function
    must not commit, rollback or close it.
    """
    raise NotImplementedError("C03: implement load_payments")


def get_existing_student_ids(settings: Settings | None = None) -> set[str]:
    """Return every ma_sv currently in dim_sinh_vien (used for orphan checks)."""
    raise NotImplementedError("C02: implement get_existing_student_ids")
