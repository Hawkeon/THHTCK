"""Failure handling (C08): rollback and unreachable target.

INTEGRATION: needs MySQL plus streams A (extract) and B (transform/DQ)
implemented. Until those branches are merged, ``run`` stops at
``extract_students`` before the monkeypatched load is reached, so the
assertions below fail rather than skip. Run the unit suite with
``pytest -q -m "not integration"``.
"""

from __future__ import annotations

import uuid
from dataclasses import replace
from typing import Any

import pytest

from etl.batch import get_batch
from etl.db import target_connection
from etl.errors import LoadError
from etl.pipeline import run

pytestmark = [pytest.mark.integration, pytest.mark.usefixtures("database")]


def _count(settings: Any, table: str) -> int:
    # Table names are constants defined in this module, never user input.
    with target_connection(settings) as connection:
        with connection.cursor() as cursor:
            cursor.execute(f"SELECT COUNT(*) AS n FROM {table}")
            return int(cursor.fetchone()["n"])


def _count_for_batch(settings: Any, table: str, batch_id: str) -> int:
    with target_connection(settings) as connection:
        with connection.cursor() as cursor:
            cursor.execute(
                f"SELECT COUNT(*) AS n FROM {table} WHERE etl_batch_id = %s",
                (batch_id,),
            )
            return int(cursor.fetchone()["n"])


def test_failed_payment_load_marks_batch_failed_and_rolls_back(
    settings, monkeypatch
) -> None:
    batch_id = str(uuid.uuid4())
    monkeypatch.setattr("etl.pipeline.uuid.uuid4", lambda: uuid.UUID(batch_id))

    def _boom(*args: Any, **kwargs: Any) -> None:
        raise LoadError("boom: simulated payment load failure")

    monkeypatch.setattr("etl.pipeline.load_payments", _boom)

    dim_before = _count(settings, "dim_sinh_vien")
    fact_before = _count(settings, "fact_thanh_toan")

    assert run(settings=settings) == 1

    batch = get_batch(batch_id, settings)
    assert batch is not None, "batch row must exist even when the pipeline fails"
    assert batch["status"] == "FAILED"
    assert batch["finished_at"] is not None
    assert "boom" in (batch["error_message"] or "")

    # Student load happened before the payment failure and must be rolled back.
    assert _count(settings, "dim_sinh_vien") == dim_before
    assert _count(settings, "fact_thanh_toan") == fact_before
    assert _count_for_batch(settings, "dim_sinh_vien", batch_id) == 0
    assert _count_for_batch(settings, "fact_thanh_toan", batch_id) == 0


def test_unreachable_target_fails_cleanly_without_partial_rows(settings) -> None:
    # Port 1 is never a MySQL server: the connection is refused immediately.
    broken_settings = replace(settings, db=replace(settings.db, port=1))

    dim_before = _count(settings, "dim_sinh_vien")
    fact_before = _count(settings, "fact_thanh_toan")

    assert run(settings=broken_settings) == 1

    # No batch row can be written while the target is down; the important
    # guarantee is that nothing partial was written and the CLI got a clean
    # failure instead of an exception.
    assert _count(settings, "dim_sinh_vien") == dim_before
    assert _count(settings, "fact_thanh_toan") == fact_before
