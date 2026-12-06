"""Batch audit lifecycle tests (C03) against the real warehouse."""

from __future__ import annotations

import uuid

import pytest

from etl.batch import finish_batch, get_batch, update_batch_counts

pytestmark = [pytest.mark.usefixtures("database"), pytest.mark.db, pytest.mark.integration]


def test_create_update_finish_and_get_batch(settings, make_batch) -> None:
    batch_id = make_batch()

    row = get_batch(batch_id, settings)
    assert row is not None
    assert row["batch_id"] == batch_id
    assert row["run_mode"] == "FULL"
    assert row["status"] == "RUNNING"
    assert row["finished_at"] is None

    update_batch_counts(
        batch_id,
        extracted=10,
        valid=8,
        rejected=2,
        inserted=7,
        updated=1,
        skipped=0,
        settings=settings,
    )
    row = get_batch(batch_id, settings)
    assert row is not None
    assert row["extracted"] == 10
    assert row["valid"] == 8
    assert row["rejected"] == 2
    assert row["inserted"] == 7
    assert row["updated"] == 1
    assert row["skipped"] == 0

    finish_batch(batch_id, "SUCCESS", settings=settings)
    row = get_batch(batch_id, settings)
    assert row is not None
    assert row["status"] == "SUCCESS"
    assert row["finished_at"] is not None
    assert row["error_message"] is None


def test_update_batch_counts_only_touches_given_columns(settings, make_batch) -> None:
    batch_id = make_batch()

    update_batch_counts(batch_id, inserted=3, settings=settings)
    row = get_batch(batch_id, settings)
    assert row is not None
    assert row["inserted"] == 3
    assert row["extracted"] == 0
    assert row["updated"] == 0


def test_update_batch_counts_rejects_negative_values(settings, make_batch) -> None:
    batch_id = make_batch()
    with pytest.raises(ValueError, match="must be >= 0"):
        update_batch_counts(batch_id, inserted=-1, settings=settings)


def test_finish_batch_rejects_unknown_status(settings, make_batch) -> None:
    batch_id = make_batch()
    with pytest.raises(ValueError, match="status must be one of"):
        finish_batch(batch_id, "RUNNING", settings=settings)


def test_get_batch_unknown_returns_none(settings) -> None:
    assert get_batch(str(uuid.uuid4()), settings) is None
