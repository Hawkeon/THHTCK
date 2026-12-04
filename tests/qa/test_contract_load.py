"""Contract tests for ``etl.load`` (stream C).

Sources: ``docs/contracts.md`` §3.2 (keys/FK), §6 (signatures + transaction
convention), §7 (rejects on a separate connection), §9 STALE_RECORD, §10.3
(stale rules); ``GIAO_VIEC_C.md`` step 2-4 and C06.

Every test uses a ``qa-`` batch id and removes only its own rows.
"""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any

import pymysql
import pytest

from etl.db import target_connection
from etl.errors import LoadError
from etl.load import (
    get_existing_student_ids,
    load_payments,
    load_rejects,
    load_students,
)
from etl.models import LoadStats, RejectRecord

from conftest import make_payment, make_student

BASE_TIME = datetime(2025, 6, 1, 10, 0, 0)


def _fetch_rejects(db: Any, batch_id: str) -> list[dict[str, Any]]:
    with db.cursor() as cursor:
        cursor.execute(
            "SELECT rule_code, disposition, row_no FROM etl_reject WHERE batch_id = %s",
            (batch_id,),
        )
        return list(cursor.fetchall())


def _count(db: Any, sql: str, params: tuple[Any, ...]) -> int:
    with db.cursor() as cursor:
        cursor.execute(sql, params)
        return int(cursor.fetchone()["n"])


# ---------------------------------------------------------------------------
# Upsert / idempotency — contracts §6, §10.3; GIAO_VIEC_C step 3 + C06
# ---------------------------------------------------------------------------


@pytest.mark.integration
def test_load_students_insert_then_identical_is_noop(qa, settings) -> None:
    """GIAO_VIEC_C step 8: run 1 ``inserted=2``; run 2 same data
    ``inserted=0, updated=0, skipped=2`` (contracts §10.3 equal timestamp).
    """
    ids = qa.student_ids(2)
    students = [make_student(ma_sv) for ma_sv in ids]

    first = load_students(students, qa.batch_id, settings)
    assert isinstance(first, LoadStats)
    assert (first.inserted, first.updated, first.skipped) == (2, 0, 0)

    second = load_students(students, qa.batch_id, settings)
    assert (second.inserted, second.updated, second.skipped) == (0, 0, 2)

    assert (
        _count(
            qa.db,
            "SELECT COUNT(*) AS n FROM dim_sinh_vien WHERE ma_sv IN (%s, %s)",
            tuple(ids),
        )
        == 2
    )


@pytest.mark.integration
def test_load_students_newer_source_updated_at_updates(qa, settings) -> None:
    """contracts §10.3 inverse: incoming newer than target -> overwrite, updated=1."""
    student_id = qa.student_ids(1)[0]
    load_students(
        [make_student(student_id, email="old@example.edu.vn", source_updated_at=BASE_TIME)],
        qa.batch_id,
        settings,
    )

    stats = load_students(
        [
            make_student(
                student_id,
                email="new@example.edu.vn",
                source_updated_at=BASE_TIME + timedelta(days=1),
            )
        ],
        qa.batch_id,
        settings,
    )

    assert (stats.inserted, stats.updated, stats.skipped) == (0, 1, 0)
    with qa.db.cursor() as cursor:
        cursor.execute(
            "SELECT email FROM dim_sinh_vien "
            "WHERE ma_sv = %s AND is_current = 1",
            (student_id,),
        )
        assert cursor.fetchone()["email"] == "new@example.edu.vn"


@pytest.mark.integration
@pytest.mark.parametrize(
    "incoming_timestamp",
    [BASE_TIME - timedelta(days=1), BASE_TIME],
    ids=["older", "equal"],
)
def test_stale_incoming_is_skipped_and_logged(
    qa, settings, incoming_timestamp: datetime
) -> None:
    """contracts §10.3: newer-or-equal source_updated_at is NOT written;
    ``skipped += 1`` and an etl_reject row with STALE_RECORD/SKIPPED appears.
    """
    student_id = qa.student_ids(1)[0]
    load_students(
        [make_student(student_id, email="base@example.edu.vn", source_updated_at=BASE_TIME)],
        qa.batch_id,
        settings,
    )

    stats = load_students(
        [
            make_student(
                student_id,
                email="stale@example.edu.vn",
                source_updated_at=incoming_timestamp,
            )
        ],
        qa.batch_id,
        settings,
    )

    assert (stats.inserted, stats.updated, stats.skipped) == (0, 0, 1)
    with qa.db.cursor() as cursor:
        cursor.execute(
            "SELECT email FROM dim_sinh_vien "
            "WHERE ma_sv = %s AND is_current = 1",
            (student_id,),
        )
        assert cursor.fetchone()["email"] == "base@example.edu.vn"

    stale = [
        reject
        for reject in _fetch_rejects(qa.db, qa.batch_id)
        if reject["rule_code"] == "STALE_RECORD"
    ]
    assert stale, "contracts §10.3 requires a STALE_RECORD reject row"
    assert all(reject["disposition"] == "SKIPPED" for reject in stale)


@pytest.mark.integration
def test_null_source_updated_at_does_not_repeat_update(qa, settings) -> None:
    """GIAO_VIEC_C step 3: both ``source_updated_at`` None -> skip, never update."""
    student_id = qa.student_ids(1)[0]
    load_students(
        [make_student(student_id, email="first@example.edu.vn", source_updated_at=None)],
        qa.batch_id,
        settings,
    )

    stats = load_students(
        [make_student(student_id, email="second@example.edu.vn", source_updated_at=None)],
        qa.batch_id,
        settings,
    )

    assert (stats.inserted, stats.updated, stats.skipped) == (0, 0, 1)
    with qa.db.cursor() as cursor:
        cursor.execute(
            "SELECT email FROM dim_sinh_vien "
            "WHERE ma_sv = %s AND is_current = 1",
            (student_id,),
        )
        assert cursor.fetchone()["email"] == "first@example.edu.vn"


# ---------------------------------------------------------------------------
# Payments — contracts §3.2 (FK/Fact), §10.4; GIAO_VIEC_C step 4
# ---------------------------------------------------------------------------


@pytest.mark.integration
def test_load_payments_with_unknown_student_raises_load_error(qa, settings) -> None:
    """GIAO_VIEC_C step 4: ``ma_sv`` missing from ``dim_sinh_vien`` -> LoadError."""
    payment_id = qa.payment_ids(1)[0]
    student_id = qa.student_ids(1)[0]  # never loaded into dim_sinh_vien

    with pytest.raises(LoadError):
        load_payments([make_payment(payment_id, student_id)], qa.batch_id, settings)

    assert (
        _count(
            qa.db,
            "SELECT COUNT(*) AS n FROM fact_thanh_toan WHERE ma_giao_dich = %s",
            (payment_id,),
        )
        == 0
    )


@pytest.mark.integration
def test_load_payments_after_students_links_student_sk(qa, settings) -> None:
    """contracts §3.2: fact.student_sk is the FK to dim; load student first."""
    student_id = qa.student_ids(1)[0]
    payment_id = qa.payment_ids(1)[0]
    load_students([make_student(student_id)], qa.batch_id, settings)

    stats = load_payments([make_payment(payment_id, student_id)], qa.batch_id, settings)
    assert (stats.inserted, stats.updated, stats.skipped) == (1, 0, 0)

    with qa.db.cursor() as cursor:
        cursor.execute(
            "SELECT d.ma_sv FROM fact_thanh_toan AS f "
            "JOIN dim_sinh_vien AS d ON d.student_sk = f.student_sk "
            "WHERE f.ma_giao_dich = %s",
            (payment_id,),
        )
        assert cursor.fetchone()["ma_sv"] == student_id

    again = load_payments([make_payment(payment_id, student_id)], qa.batch_id, settings)
    assert (again.inserted, again.updated, again.skipped) == (0, 0, 1)


@pytest.mark.integration
def test_fact_fk_rejects_payment_without_student(qa) -> None:
    """contracts §3.2: fact_thanh_toan.student_sk FK -> dim_sinh_vien.student_sk.

    Observable directly in the DDL: a fact insert with an absent surrogate key
    fails. This is the database-level guarantee behind "students before payments"
    (GIAO_VIEC_C step 1 + step 4).
    """
    payment_id = qa.payment_ids(1)[0]
    with pytest.raises(pymysql.err.IntegrityError) as excinfo:
        with qa.db.cursor() as cursor:
            cursor.execute(
                "INSERT INTO fact_thanh_toan "
                "(ma_giao_dich, student_sk, so_tien, ngay_thanh_toan, hoc_ky, "
                " trang_thai, source_updated_at, etl_batch_id) "
                "VALUES (%s, %s, %s, %s, %s, %s, %s, %s)",
                (
                    payment_id,
                    987_654_321,
                    1_500_000,
                    "2025-01-15",
                    "2025-HK1",
                    "SUCCESS",
                    None,
                    qa.batch_id,
                ),
            )
    assert "foreign key" in str(excinfo.value).lower()


# ---------------------------------------------------------------------------
# Reject durability — contracts §7 + §8 Skipped
# ---------------------------------------------------------------------------


@pytest.mark.integration
def test_load_rejects_survives_rolled_back_dim_fact_transaction(qa, settings) -> None:
    """contracts §7: rejects are written on a separate (autocommit) connection,
    so a rollback of the dim/fact transaction must not lose them.

    Also enforces the §6 rule that ``load_students(connection=...)`` must not
    commit the caller's transaction.
    """
    reject = RejectRecord(
        source="CSV",
        raw={"ma_sv_raw": "SV01A"},
        rule_code="INVALID_STUDENT_ID",
        reason="SV01A does not match ^SV\\d{3}$",
        disposition="REJECTED",
        row_no=1,
    )
    assert load_rejects([reject], qa.batch_id, settings) == 1

    student_id = qa.student_ids(1)[0]
    with target_connection(settings) as connection:
        connection.begin()
        stats = load_students(
            [make_student(student_id)],
            qa.batch_id,
            settings,
            connection=connection,
        )
        assert stats.inserted == 1  # visible inside the caller's transaction
        connection.rollback()

    assert (
        _count(
            qa.db,
            "SELECT COUNT(*) AS n FROM dim_sinh_vien WHERE ma_sv = %s",
            (student_id,),
        )
        == 0
    ), "load_students must not commit a caller-owned connection (contracts §6)"
    assert (
        _count(
            qa.db,
            "SELECT COUNT(*) AS n FROM etl_reject WHERE batch_id = %s",
            (qa.batch_id,),
        )
        == 1
    )


@pytest.mark.integration
def test_get_existing_student_ids_returns_loaded_students(qa, settings) -> None:
    """contracts §10.4: known ids include students already in dim_sinh_vien."""
    student_id = qa.student_ids(1)[0]
    load_students([make_student(student_id)], qa.batch_id, settings)

    existing = get_existing_student_ids(settings)

    assert student_id in existing
    assert all(
        value.startswith("SV") and len(value) == 5 for value in existing
    ), "existing ids must use the canonical ^SV\\d{3}$ form"
