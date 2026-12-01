"""Contract tests for ``etl.pipeline`` and the ``etl_batch`` lifecycle (stream C).

Sources: ``docs/contracts.md`` §7 (batch lifecycle, reject durability), §9
(Fatal codes), §10.3 (idempotency/stale); ``GIAO_VIEC_C.md`` test_idempotency,
test_failure and DoD.

These are end-to-end runs against the real MySQL container. They are red until
streams A/B/C land, by design. If the container is unreachable the fixtures skip
with an actionable message instead of hanging.
"""

from __future__ import annotations

from datetime import datetime, timedelta

import pytest

import etl.extract as extract_module
import etl.load as load_module
import etl.pipeline as pipeline
from etl.batch import get_batch
from etl.errors import LoadError

from conftest import (
    ALLOWED_BATCH_STATUSES,
    batch_ids_started_since,
    patch_pipeline_dependency,
    remove_run_artifacts,
    table_count,
)


def _since() -> datetime:
    """Small buffer so same-second batch rows are still attributed to this test."""
    return datetime.now() - timedelta(seconds=2)


def _distinct_batch_statuses(connection) -> set[str]:
    with connection.cursor() as cursor:
        cursor.execute("SELECT DISTINCT status FROM etl_batch")
        return {row["status"] for row in cursor.fetchall()}


# ---------------------------------------------------------------------------
# Idempotency — GIAO_VIEC_C test_idempotency + DoD
# ---------------------------------------------------------------------------


@pytest.mark.integration
def test_run_twice_keeps_dim_and_fact_unchanged(db, settings, pipeline_ready) -> None:
    """GIAO_VIEC_C DoD: run twice; second batch ``inserted=0`` and dim/fact totals
    unchanged (contracts §7 lifecycle, §10.3 stale-on-equal-timestamp).

    No truncate between runs — that is explicitly forbidden by NEN_CHUNG §6.3.
    """
    since = _since()
    observed: set[str] = set()
    try:
        assert pipeline.run(settings) == 0
        first_ids = batch_ids_started_since(db, since)
        observed |= first_ids
        assert first_ids, "contracts §7: every run must create an etl_batch row"

        dim_after_first = table_count(db, "dim_sinh_vien")
        fact_after_first = table_count(db, "fact_thanh_toan")

        assert pipeline.run(settings) == 0
        all_ids = batch_ids_started_since(db, since)
        observed |= all_ids
        second_ids = all_ids - first_ids
        assert len(second_ids) == 1, (
            "expected exactly one new etl_batch row for run 2; "
            f"got {len(second_ids)} (other sessions sharing the container?)"
        )

        assert table_count(db, "dim_sinh_vien") == dim_after_first
        assert table_count(db, "fact_thanh_toan") == fact_after_first

        second_batch = get_batch(next(iter(second_ids)), settings)
        assert second_batch is not None
        assert second_batch["status"] == "SUCCESS"
        assert second_batch["inserted"] == 0
        assert second_batch["updated"] == 0

        for batch_id in first_ids | second_ids:
            batch = get_batch(batch_id, settings)
            assert batch is not None
            assert batch["status"] == "SUCCESS"
    finally:
        remove_run_artifacts(settings.paths.artifacts_dir, observed)


# ---------------------------------------------------------------------------
# Failure handling — GIAO_VIEC_C test_failure + DoD
# ---------------------------------------------------------------------------


@pytest.mark.integration
def test_load_failure_marks_batch_failed_and_rolls_back(
    db, settings, pipeline_ready, monkeypatch
) -> None:
    """GIAO_VIEC_C test_failure: injected load error -> batch FAILED, no dim/fact
    leftovers (contracts §7 rollback + finish_batch(FAILED, error_message)).
    """
    before_dim = table_count(db, "dim_sinh_vien")
    before_fact = table_count(db, "fact_thanh_toan")
    since = _since()

    def boom(*args, **kwargs):
        raise LoadError("QA_INJECTED_LOAD_FAILURE: forced by QA contract test")

    patch_pipeline_dependency(monkeypatch, "load_payments", load_module, boom)

    observed: set[str] = set()
    try:
        assert pipeline.run(settings) == 1
        observed |= batch_ids_started_since(db, since)
        assert len(observed) == 1

        batch = get_batch(next(iter(observed)), settings)
        assert batch is not None
        assert batch["status"] == "FAILED"
        assert batch["finished_at"] is not None
        assert "QA_INJECTED_LOAD_FAILURE" in (batch["error_message"] or "")

        assert table_count(db, "dim_sinh_vien") == before_dim
        assert table_count(db, "fact_thanh_toan") == before_fact
    finally:
        remove_run_artifacts(settings.paths.artifacts_dir, observed)


@pytest.mark.integration
def test_unexpected_error_still_records_failed_batch(
    db, settings, pipeline_ready, monkeypatch
) -> None:
    """contracts §9 UNKNOWN_ERROR (Fatal, log stacktrace) + §7: the batch row must
    exist even when the pipeline fails, and status values stay in the CHECK set.
    """
    since = _since()

    def boom(*args, **kwargs):
        raise RuntimeError("QA_UNKNOWN_BOOM: forced by QA contract test")

    patch_pipeline_dependency(monkeypatch, "extract_students", extract_module, boom)

    observed: set[str] = set()
    try:
        assert pipeline.run(settings) == 1
        observed |= batch_ids_started_since(db, since)
        assert len(observed) == 1

        batch = get_batch(next(iter(observed)), settings)
        assert batch is not None
        assert batch["status"] == "FAILED"
        assert "QA_UNKNOWN_BOOM" in (batch["error_message"] or "")

        assert _distinct_batch_statuses(db) <= ALLOWED_BATCH_STATUSES
    finally:
        remove_run_artifacts(settings.paths.artifacts_dir, observed)
