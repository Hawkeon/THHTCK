"""End-to-end idempotency (C07).

INTEGRATION: needs MySQL plus streams A (extract) and B (transform/DQ)
implemented. Until those branches are merged the pipeline stops at
``extract_students`` with NotImplementedError, so this test is expected to
fail, not to skip. It is marked ``integration`` so the unit suite can be run
with ``pytest -q -m "not integration"``.

The "edit one source email -> updated=1" scenario from the work order is
covered at the load layer in ``tests/test_load.py`` (canonical fixtures) and
in the C11 demo evidence, because rewriting A's source files/MySQL seed from
this test would mutate data owned by stream A.
"""

from __future__ import annotations

import uuid
from typing import Any

import pytest

from etl.batch import get_batch
from etl.db import target_connection
from etl.pipeline import run

pytestmark = [pytest.mark.integration, pytest.mark.usefixtures("database")]


def _warehouse_counts(settings: Any) -> tuple[int, int]:
    with target_connection(settings) as connection:
        with connection.cursor() as cursor:
            cursor.execute("SELECT COUNT(*) AS n FROM dim_sinh_vien")
            dim = int(cursor.fetchone()["n"])
            cursor.execute("SELECT COUNT(*) AS n FROM fact_thanh_toan")
            fact = int(cursor.fetchone()["n"])
    return dim, fact


def _run_with_batch_id(monkeypatch, settings, batch_id: str) -> int:
    monkeypatch.setattr("etl.pipeline.uuid.uuid4", lambda: uuid.UUID(batch_id))
    return run(settings=settings)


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
