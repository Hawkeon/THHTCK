"""End-to-end idempotency (C07).

INTEGRATION: needs MySQL plus streams A (extract) and B (transform/DQ).
Marked ``integration`` so the unit suite can run with
``pytest -q -m "not integration"``.
"""

from __future__ import annotations

import uuid
from datetime import datetime, timedelta
from typing import Any

import pytest

from etl.batch import get_batch
from etl.config import Settings
from etl.db import source_connection, target_connection
from etl.pipeline import run

pytestmark = [pytest.mark.integration, pytest.mark.usefixtures("database")]

# A source row whose raw business key needs no normalization, so the test can
# address it without reimplementing B's normalization rules.
EDIT_KEY = "GD000006"
STUDENT_SOURCE_KEY = "SV-006"


def _warehouse_counts(settings: Any) -> tuple[int, int]:
    with target_connection(settings) as connection:
        with connection.cursor() as cursor:
            cursor.execute("SELECT COUNT(*) AS n FROM dim_sinh_vien")
            dim = int(cursor.fetchone()["n"])
            cursor.execute("SELECT COUNT(*) AS n FROM fact_thanh_toan")
            fact = int(cursor.fetchone()["n"])
    return dim, fact


def _run_with_batch_id(monkeypatch, settings, batch_id: str) -> int:
    # pipeline.uuid is the shared uuid module. Restore uuid4 before the caller
    # generates its next batch id (including the clean-database warmup path).
    with monkeypatch.context() as patch:
        patch.setattr("etl.pipeline.uuid.uuid4", lambda: uuid.UUID(batch_id))
        return run(settings=settings)


def _source_row(settings: Settings) -> dict[str, Any]:
    with source_connection(settings) as connection:
        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT id, so_tien, updated_at FROM thanh_toan "
                "WHERE ma_giao_dich = %s",
                (EDIT_KEY,),
            )
            row = cursor.fetchone()
    assert row is not None, f"source row {EDIT_KEY} must exist in the seed"
    return row


def _fact_row(settings: Settings) -> dict[str, Any] | None:
    with target_connection(settings) as connection:
        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT so_tien, source_updated_at FROM fact_thanh_toan "
                "WHERE ma_giao_dich = %s",
                (EDIT_KEY,),
            )
            return cursor.fetchone()


def _set_source_row(
    settings: Settings,
    *,
    id_: int,
    so_tien: str,
    updated_at: datetime,
) -> None:
    # Source tables are read-only for the pipeline; the test mutates one row
    # to simulate a Finance update, then restores it in a finally block.
    with source_connection(settings, autocommit=True) as connection:
        with connection.cursor() as cursor:
            cursor.execute(
                "UPDATE thanh_toan SET so_tien = %s, updated_at = %s WHERE id = %s",
                (so_tien, updated_at, id_),
            )


def _set_fact_row(
    settings: Settings,
    *,
    so_tien: int,
    updated_at: datetime | None,
) -> None:
    with target_connection(settings, autocommit=True) as connection:
        with connection.cursor() as cursor:
            cursor.execute(
                "UPDATE fact_thanh_toan SET so_tien = %s, source_updated_at = %s "
                "WHERE ma_giao_dich = %s",
                (so_tien, updated_at, EDIT_KEY),
            )


def test_second_run_inserts_and_updates_nothing(settings, monkeypatch) -> None:
    first_batch_id = str(uuid.uuid4())
    second_batch_id = str(uuid.uuid4())

    assert _run_with_batch_id(monkeypatch, settings, first_batch_id) == 0
    first_batch = get_batch(first_batch_id, settings)
    assert first_batch is not None
    assert first_batch["status"] == "SUCCESS"

    dim_after_first, fact_after_first = _warehouse_counts(settings)
    assert dim_after_first > 0, "first run must load students"
    assert fact_after_first > 0, "first run must load payments"

    assert _run_with_batch_id(monkeypatch, settings, second_batch_id) == 0
    second_batch = get_batch(second_batch_id, settings)
    assert second_batch is not None
    assert second_batch["status"] == "SUCCESS"
    assert second_batch["inserted"] == 0
    assert second_batch["updated"] == 0

    dim_after_second, fact_after_second = _warehouse_counts(settings)
    assert dim_after_second == dim_after_first
    assert fact_after_second == fact_after_first


def test_editing_one_source_record_updates_exactly_one_row(
    settings, monkeypatch
) -> None:
    """T11: change one Finance row, rerun, expect updated=1 and no duplicate."""
    # Make sure the warehouse contains the row before editing the source.
    if _fact_row(settings) is None:
        warmup_batch_id = str(uuid.uuid4())
        assert _run_with_batch_id(monkeypatch, settings, warmup_batch_id) == 0

    source = _source_row(settings)
    fact_before = _fact_row(settings)
    assert fact_before is not None, "payment must be loaded before the edit"

    original_amount: str = source["so_tien"]
    original_source_updated: datetime = source["updated_at"]
    original_fact_amount = int(fact_before["so_tien"])
    original_fact_updated = fact_before["source_updated_at"]

    # Strictly newer than both sides, so the edit is never mistaken for stale
    # even when the test is rerun against an already-loaded warehouse.
    newer = max(
        original_source_updated,
        original_fact_updated or original_source_updated,
    ) + timedelta(days=1)
    new_amount = "1234567"

    edit_batch_id = str(uuid.uuid4())
    try:
        _set_source_row(
            settings,
            id_=int(source["id"]),
            so_tien=new_amount,
            updated_at=newer,
        )
        assert _run_with_batch_id(monkeypatch, settings, edit_batch_id) == 0

        batch = get_batch(edit_batch_id, settings)
        assert batch is not None
        assert batch["status"] == "SUCCESS"
        assert batch["inserted"] == 0
        assert batch["updated"] == 1, "exactly the edited source row must update"
        assert batch["skipped"] > 0, "all other valid rows must still be skipped"

        fact_after = _fact_row(settings)
        assert fact_after is not None
        assert int(fact_after["so_tien"]) == int(new_amount)
        assert fact_after["source_updated_at"] == newer

        with target_connection(settings) as connection:
            with connection.cursor() as cursor:
                cursor.execute(
                    "SELECT COUNT(*) AS n FROM fact_thanh_toan "
                    "WHERE ma_giao_dich = %s",
                    (EDIT_KEY,),
                )
                assert int(cursor.fetchone()["n"]) == 1, "no duplicate fact row"
    finally:
        _set_source_row(
            settings,
            id_=int(source["id"]),
            so_tien=original_amount,
            updated_at=original_source_updated,
        )
        _set_fact_row(
            settings,
            so_tien=original_fact_amount,
            updated_at=original_fact_updated,
        )
