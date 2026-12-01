"""Contract tests for ``etl.pipeline`` and the ``etl_batch`` lifecycle (stream C).

Sources: ``docs/contracts.md`` §7 (batch lifecycle, reject durability), §9
(Fatal codes), §10.3 (idempotency/stale); ``GIAO_VIEC_C.md`` test_idempotency,
test_failure and DoD.

These are end-to-end runs against the real MySQL container. Batch ids are
pinned per test by monkeypatching ``uuid.uuid4`` through ``etl.pipeline``, so
attribution never depends on wall-clock windows or on other sessions sharing
the container. If the container is unreachable the fixtures skip with an
actionable message instead of hanging.
"""

from __future__ import annotations

import pytest

import etl.extract as extract_module
import etl.load as load_module
import etl.pipeline as pipeline
from etl.batch import get_batch
from etl.errors import LoadError

from conftest import (
    ALLOWED_BATCH_STATUSES,
    batch_row_count,
    cleanup_pipeline_batches,
    patch_pipeline_batch_ids,
    patch_pipeline_dependency,
    remove_run_artifacts,
    snapshot_business_keys,
)


def _distinct_batch_statuses(connection) -> set[str]:
    with connection.cursor() as cursor:
        cursor.execute("SELECT DISTINCT status FROM etl_batch")
        return {row["status"] for row in cursor.fetchall()}


# ---------------------------------------------------------------------------
# Idempotency — GIAO_VIEC_C test_idempotency + DoD
# ---------------------------------------------------------------------------


@pytest.mark.integration
def test_run_twice_keeps_dim_and_fact_unchanged(
    db, settings, pipeline_ready, monkeypatch
) -> None:
    """GIAO_VIEC_C DoD: run twice; second batch ``inserted=0`` and its runs write
    no dim/fact rows (contracts §7 lifecycle, §10.3 stale-on-equal-timestamp).

    Both batch ids are pinned, so the assertions never depend on other sessions
    creating (or not creating) batches between the two runs. No truncate
    between runs — that is explicitly forbidden by NEN_CHUNG §6.3.
    """
    first_id, second_id = patch_pipeline_batch_ids(monkeypatch, 2)
    pre_students, pre_payments = snapshot_business_keys(db)
    try:
        assert pipeline.run(settings) == 0
        first_batch = get_batch(first_id, settings)
        assert first_batch is not None, "contracts §7: every run must create an etl_batch row"
        assert first_batch["status"] == "SUCCESS"

        first_dim = batch_row_count(db, "dim_sinh_vien", first_id)
        first_fact = batch_row_count(db, "fact_thanh_toan", first_id)

        assert pipeline.run(settings) == 0
        second_batch = get_batch(second_id, settings)
        assert second_batch is not None
        assert second_batch["status"] == "SUCCESS"
        assert second_batch["inserted"] == 0
        assert second_batch["updated"] == 0

        # The rerun wrote nothing: run 1's rows are untouched and run 2 owns none.
        assert batch_row_count(db, "dim_sinh_vien", first_id) == first_dim
        assert batch_row_count(db, "fact_thanh_toan", first_id) == first_fact
        assert batch_row_count(db, "dim_sinh_vien", second_id) == 0
        assert batch_row_count(db, "fact_thanh_toan", second_id) == 0
    finally:
        cleanup_pipeline_batches(db, [first_id, second_id], pre_students, pre_payments)
        remove_run_artifacts(settings.paths.artifacts_dir, [first_id, second_id])


# ---------------------------------------------------------------------------
# Failure handling — GIAO_VIEC_C test_failure + DoD
# ---------------------------------------------------------------------------


@pytest.mark.integration
def test_load_failure_marks_batch_failed_and_rolls_back(
    db, settings, pipeline_ready, monkeypatch
) -> None:
    """GIAO_VIEC_C test_failure: injected load error -> batch FAILED, no dim/fact
    rows (contracts §7 rollback + finish_batch(FAILED, error_message)).
    """
    batch_id = patch_pipeline_batch_ids(monkeypatch, 1)[0]
    pre_students, pre_payments = snapshot_business_keys(db)

    def boom(*args, **kwargs):
        raise LoadError("QA_INJECTED_LOAD_FAILURE: forced by QA contract test")

    patch_pipeline_dependency(monkeypatch, "load_payments", load_module, boom)

    try:
        assert pipeline.run(settings) == 1

        batch = get_batch(batch_id, settings)
        assert batch is not None
        assert batch["status"] == "FAILED"
        assert batch["finished_at"] is not None
        assert "QA_INJECTED_LOAD_FAILURE" in (batch["error_message"] or "")

        # The student load ran before the failing payment load, inside the same
        # transaction, so the rollback must leave nothing attributed to us.
        assert batch_row_count(db, "dim_sinh_vien", batch_id) == 0
        assert batch_row_count(db, "fact_thanh_toan", batch_id) == 0
    finally:
        cleanup_pipeline_batches(db, [batch_id], pre_students, pre_payments)
        remove_run_artifacts(settings.paths.artifacts_dir, [batch_id])


@pytest.mark.integration
def test_unexpected_error_still_records_failed_batch(
    db, settings, pipeline_ready, monkeypatch
) -> None:
    """contracts §9 UNKNOWN_ERROR (Fatal, log stacktrace) + §7: the batch row must
    exist even when the pipeline fails, and status values stay in the CHECK set.
    """
    batch_id = patch_pipeline_batch_ids(monkeypatch, 1)[0]
    pre_students, pre_payments = snapshot_business_keys(db)

    def boom(*args, **kwargs):
        raise RuntimeError("QA_UNKNOWN_BOOM: forced by QA contract test")

    patch_pipeline_dependency(monkeypatch, "extract_students", extract_module, boom)

    try:
        assert pipeline.run(settings) == 1

        batch = get_batch(batch_id, settings)
        assert batch is not None
        assert batch["status"] == "FAILED"
        assert "QA_UNKNOWN_BOOM" in (batch["error_message"] or "")

        assert _distinct_batch_statuses(db) <= ALLOWED_BATCH_STATUSES
    finally:
        cleanup_pipeline_batches(db, [batch_id], pre_students, pre_payments)
        remove_run_artifacts(settings.paths.artifacts_dir, [batch_id])
