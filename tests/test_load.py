"""Load-layer tests against the real warehouse schema (C06).

Covers initial version / skip / new version (SCD2), NULL timestamp semantics,
FK resolution, orphan payments, and the rule that reject rows must survive a
load rollback.

The tests use their own canonical fixtures (``SV98x`` / ``GD98xxxx``) and clean
up only those rows.
"""

from __future__ import annotations

from datetime import date, datetime, timedelta
from typing import Any

import pytest

from etl.db import target_connection, transaction
from etl.errors import LoadError
from etl.load import (
    get_existing_student_ids,
    load_payments,
    load_rejects,
    load_students,
)
from etl.models import LoadStats, PaymentCanonical, RejectRecord, StudentCanonical

pytestmark = [pytest.mark.usefixtures("database"), pytest.mark.db, pytest.mark.integration]

BASE_TIME = datetime(2025, 1, 1, 8, 0, 0)

STUDENT_IDS = ("SV981", "SV982", "SV983", "SV984", "SV985")
PAYMENT_IDS = ("GD980001", "GD980002", "GD980003", "GD980004")


def _student(
    ma_sv: str,
    *,
    updated: datetime | None = BASE_TIME,
    email: str | None = None,
    ho_ten: str | None = None,
) -> StudentCanonical:
    return StudentCanonical(
        ma_sv=ma_sv,
        ho_ten=ho_ten or f"Test Student {ma_sv}",
        ngay_sinh=date(2004, 3, 15),
        email=email,
        lop="TEST01",
        khoa="Test Khoa",
        source_updated_at=updated,
    )


def _payment(
    ma_giao_dich: str,
    ma_sv: str,
    *,
    so_tien: int = 1_500_000,
    updated: datetime | None = BASE_TIME,
    trang_thai: str = "SUCCESS",
) -> PaymentCanonical:
    return PaymentCanonical(
        ma_giao_dich=ma_giao_dich,
        ma_sv=ma_sv,
        so_tien=so_tien,
        ngay_thanh_toan=date(2025, 1, 15),
        hoc_ky="2025-HK1",
        trang_thai=trang_thai,
        source_updated_at=updated,
    )


def _fetch_one(settings: Any, sql: str, params: tuple[Any, ...]) -> dict[str, Any] | None:
    with target_connection(settings) as connection:
        with connection.cursor() as cursor:
            cursor.execute(sql, params)
            return cursor.fetchone()


def _count_students(settings: Any, ma_sv_values: tuple[str, ...]) -> int:
    placeholders = ", ".join(["%s"] * len(ma_sv_values))
    row = _fetch_one(
        settings,
        f"SELECT COUNT(*) AS n FROM dim_sinh_vien WHERE ma_sv IN ({placeholders})",
        ma_sv_values,
    )
    return int(row["n"]) if row else 0


def _count_facts(settings: Any, ma_giao_dich_values: tuple[str, ...]) -> int:
    placeholders = ", ".join(["%s"] * len(ma_giao_dich_values))
    row = _fetch_one(
        settings,
        "SELECT COUNT(*) AS n FROM fact_thanh_toan "
        f"WHERE ma_giao_dich IN ({placeholders})",
        ma_giao_dich_values,
    )
    return int(row["n"]) if row else 0


def _count_rejects(
    settings: Any,
    batch_id: str,
    rule_code: str | None = None,
    disposition: str | None = None,
) -> int:
    clauses = ["batch_id = %s"]
    params: list[Any] = [batch_id]
    if rule_code is not None:
        clauses.append("rule_code = %s")
        params.append(rule_code)
    if disposition is not None:
        clauses.append("disposition = %s")
        params.append(disposition)
    row = _fetch_one(
        settings,
        "SELECT COUNT(*) AS n FROM etl_reject WHERE " + " AND ".join(clauses),
        tuple(params),
    )
    return int(row["n"]) if row else 0


def test_load_students_insert_skip_and_update(settings, cleanup, make_batch) -> None:
    cleanup.track_students("SV981", "SV982")
    cleanup.purge()
    batch_id = make_batch()

    first = load_students([_student("SV981"), _student("SV982")], batch_id, settings)
    assert first == LoadStats(inserted=2, updated=0, skipped=0)
    assert _count_students(settings, ("SV981", "SV982")) == 2

    second = load_students([_student("SV981"), _student("SV982")], batch_id, settings)
    assert second == LoadStats(inserted=0, updated=0, skipped=2)
    assert _count_students(settings, ("SV981", "SV982")) == 2
    assert _count_rejects(settings, batch_id, "STALE_RECORD", "SKIPPED") == 2

    newer = _student(
        "SV981",
        email="new@example.com",
        updated=BASE_TIME + timedelta(days=1),
    )
    third = load_students([newer], batch_id, settings)
    assert third == LoadStats(inserted=0, updated=1, skipped=0)

    row = _fetch_one(
        settings,
        "SELECT email FROM dim_sinh_vien WHERE ma_sv = %s AND is_current = 1",
        ("SV981",),
    )
    assert row is not None and row["email"] == "new@example.com"
    # SV981 now has two history rows; SV982 still has one.
    assert _count_students(settings, ("SV981", "SV982")) == 3


def test_load_students_null_source_updated_at_rules(settings, cleanup, make_batch) -> None:
    cleanup.track_students("SV983", "SV984", "SV985")
    cleanup.purge()
    batch_id = make_batch()

    # Both stored with NULL: a rerun must skip, not update in a loop.
    first = load_students(
        [_student("SV983", updated=None), _student("SV984")],
        batch_id,
        settings,
    )
    assert first == LoadStats(inserted=2, updated=0, skipped=0)

    both_null = load_students([_student("SV983", updated=None)], batch_id, settings)
    assert both_null == LoadStats(inserted=0, updated=0, skipped=1)

    # Incoming NULL, stored has a value -> skip.
    incoming_null = load_students([_student("SV984", updated=None)], batch_id, settings)
    assert incoming_null == LoadStats(inserted=0, updated=0, skipped=1)

    # Stored NULL, incoming has a value -> the timestamp rule lets it through;
    # SCD2 only opens a new version when an attribute actually changed.
    load_students([_student("SV985", updated=None)], batch_id, settings)
    incoming_value = load_students(
        [_student("SV985", updated=BASE_TIME, email="filled@example.com")],
        batch_id,
        settings,
    )
    assert incoming_value == LoadStats(inserted=0, updated=1, skipped=0)
    row = _fetch_one(
        settings,
        "SELECT email FROM dim_sinh_vien WHERE ma_sv = %s AND is_current = 1",
        ("SV985",),
    )
    assert row is not None and row["email"] == "filled@example.com"
    assert _count_rejects(settings, batch_id, "STALE_RECORD", "SKIPPED") == 2


def test_load_payments_resolves_student_sk_and_is_idempotent(
    settings, cleanup, make_batch
) -> None:
    cleanup.track_students("SV981")
    cleanup.track_payments("GD980001", "GD980002")
    cleanup.purge()
    batch_id = make_batch()
    load_students([_student("SV981")], batch_id, settings)

    payments = [_payment("GD980001", "SV981"), _payment("GD980002", "SV981")]
    first = load_payments(payments, batch_id, settings)
    assert first == LoadStats(inserted=2, updated=0, skipped=0)

    second = load_payments(payments, batch_id, settings)
    assert second == LoadStats(inserted=0, updated=0, skipped=2)
    assert _count_rejects(settings, batch_id, "STALE_RECORD", "SKIPPED") == 2

    newer = _payment(
        "GD980001",
        "SV981",
        so_tien=2_000_000,
        updated=BASE_TIME + timedelta(days=1),
    )
    third = load_payments([newer], batch_id, settings)
    assert third == LoadStats(inserted=0, updated=1, skipped=0)

    row = _fetch_one(
        settings,
        "SELECT f.so_tien, d.ma_sv "
        "FROM fact_thanh_toan AS f "
        "JOIN dim_sinh_vien AS d ON d.student_sk = f.student_sk "
        "WHERE f.ma_giao_dich = %s",
        ("GD980001",),
    )
    assert row is not None
    assert row["so_tien"] == 2_000_000
    assert row["ma_sv"] == "SV981"
    assert _count_facts(settings, ("GD980001", "GD980002")) == 2


def test_load_payments_orphan_raises_and_rolls_back(settings, cleanup, make_batch) -> None:
    cleanup.track_students("SV982")
    cleanup.track_payments("GD980003", "GD980004")
    cleanup.purge()
    batch_id = make_batch()
    load_students([_student("SV982")], batch_id, settings)

    valid = _payment("GD980003", "SV982")
    orphan = _payment("GD980004", "SV989")
    with pytest.raises(LoadError, match="Missing student_sk for SV989"):
        load_payments([valid, orphan], batch_id, settings)

    # The valid payment inserted before the failure must be rolled back.
    assert _count_facts(settings, ("GD980003", "GD980004")) == 0


def test_load_rejects_survive_a_failed_load_transaction(
    settings, cleanup, make_batch
) -> None:
    cleanup.track_students("SV982")
    cleanup.purge()
    batch_id = make_batch()

    reject = RejectRecord(
        source="CSV",
        raw={"ma_sv_raw": "bad-id"},
        rule_code="INVALID_STUDENT_ID",
        reason="bad-id does not match ^SV\\d{3}$",
        disposition="REJECTED",
        row_no=2,
    )
    assert load_rejects([reject], batch_id, settings) == 1

    with pytest.raises(RuntimeError, match="boom"):
        with target_connection(settings) as connection:
            with transaction(connection):
                load_students([_student("SV982")], batch_id, settings, connection=connection)
                raise RuntimeError("boom")

    # Reject was written on its own autocommit connection: it survives.
    assert _count_rejects(settings, batch_id) == 1
    # Student load was rolled back because the caller-owned transaction failed.
    assert _count_students(settings, ("SV982",)) == 0


def test_get_existing_student_ids_includes_loaded_students(
    settings, cleanup, make_batch
) -> None:
    cleanup.track_students("SV983")
    cleanup.purge()
    batch_id = make_batch()
    load_students([_student("SV983")], batch_id, settings)

    ids = get_existing_student_ids(settings)
    assert "SV983" in ids
    assert isinstance(ids, set)
