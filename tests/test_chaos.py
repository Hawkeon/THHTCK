"""Deterministic chaos flags (spec 5.3).

INTEGRATION: needs MySQL plus streams A (extract) and B (transform/DQ).
Each test pins ``uuid.uuid4`` so the batch id is known, then removes only the
rows and artifact directory it created.

Assumptions (see ``etl/pipeline.py``):
- ``source_down`` uses an unknown source schema instead of a wrong port,
  because DbSettings shares one host/port for source and target.
- ``target_down`` is simulated at the load boundary, after transform rejects
  are durable and before the dim/fact transaction starts.
"""

from __future__ import annotations

import json
import logging
import shutil
import uuid
from pathlib import Path
from typing import Any

import pytest

from etl.batch import get_batch
from etl.config import Settings
from etl.db import target_connection
from etl.pipeline import CHAOS_MODES, run

pytestmark = [pytest.mark.integration, pytest.mark.usefixtures("database")]


def _fixed_uuid(index: int) -> uuid.UUID:
    return uuid.UUID(f"1111111{index}-1111-4111-8111-11111111111{index}")


def _warehouse_counts(settings: Settings) -> tuple[int, int]:
    with target_connection(settings) as connection:
        with connection.cursor() as cursor:
            cursor.execute("SELECT COUNT(*) AS n FROM dim_sinh_vien")
            dim = int(cursor.fetchone()["n"])
            cursor.execute("SELECT COUNT(*) AS n FROM fact_thanh_toan")
            fact = int(cursor.fetchone()["n"])
    return dim, fact


def _reject_count(settings: Settings, batch_id: str) -> int:
    with target_connection(settings) as connection:
        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT COUNT(*) AS n FROM etl_reject WHERE batch_id = %s",
                (batch_id,),
            )
            return int(cursor.fetchone()["n"])


def _purge(settings: Settings, batch_id: str) -> None:
    """Delete only this test's rows and artifacts."""
    artifacts_dir = settings.paths.artifacts_dir / f"run_{batch_id}"
    with target_connection(settings, autocommit=True) as connection:
        with connection.cursor() as cursor:
            cursor.execute(
                "DELETE FROM fact_thanh_toan WHERE etl_batch_id = %s", (batch_id,)
            )
            cursor.execute(
                "DELETE FROM dim_sinh_vien WHERE etl_batch_id = %s "
                "AND NOT EXISTS (SELECT 1 FROM fact_thanh_toan "
                "WHERE fact_thanh_toan.student_sk = dim_sinh_vien.student_sk)",
                (batch_id,),
            )
            cursor.execute(
                "DELETE FROM stg_sinh_vien WHERE batch_id = %s", (batch_id,)
            )
            cursor.execute(
                "DELETE FROM stg_thanh_toan WHERE batch_id = %s", (batch_id,)
            )
            cursor.execute(
                "DELETE FROM etl_reject WHERE batch_id = %s", (batch_id,)
            )
            cursor.execute(
                "DELETE FROM etl_batch WHERE batch_id = %s "
                "AND NOT EXISTS (SELECT 1 FROM dim_sinh_vien WHERE etl_batch_id = %s) "
                "AND NOT EXISTS (SELECT 1 FROM fact_thanh_toan WHERE etl_batch_id = %s) "
                "AND NOT EXISTS (SELECT 1 FROM etl_watermark WHERE last_batch_id = %s)",
                (batch_id, batch_id, batch_id, batch_id),
            )
    # Windows keeps etl.log locked while the handler is open; close handlers
    # before removing the per-run artifact directory.
    etl_logger = logging.getLogger("etl")
    for handler in list(etl_logger.handlers):
        etl_logger.removeHandler(handler)
        handler.close()
    shutil.rmtree(artifacts_dir, ignore_errors=True)


def _counts_json(settings: Settings, batch_id: str) -> dict[str, Any]:
    path = settings.paths.artifacts_dir / f"run_{batch_id}" / "counts.json"
    assert path.exists(), f"counts.json missing at {path}"
    return json.loads(path.read_text(encoding="utf-8"))


@pytest.mark.parametrize("index,mode", list(enumerate(CHAOS_MODES)))
def test_chaos_mode_marks_failed_and_preserves_counts(
    settings: Settings,
    index: int,
    mode: str,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    fixed = _fixed_uuid(index)
    batch_id = str(fixed)
    _purge(settings, batch_id)
    monkeypatch.setattr("etl.pipeline.uuid.uuid4", lambda: fixed)

    before = _warehouse_counts(settings)
    try:
        assert run(settings, chaos=mode) == 1

        batch = get_batch(batch_id, settings)
        assert batch is not None, "chaos run must leave an audit row"
        assert batch["status"] == "FAILED"
        assert batch["finished_at"] is not None
        assert _warehouse_counts(settings) == before

        counts = _counts_json(settings, batch_id)
        assert counts["chaos"] == mode
        assert counts["status"] == "FAILED"

        error_message = batch["error_message"] or ""
        if mode == "bad_header":
            assert "INVALID_HEADER" in error_message
        elif mode == "source_down":
            assert "DB_UNAVAILABLE" in error_message
        elif mode == "target_down":
            # Rejects are written on their own connection before the injected
            # load-boundary failure and must survive the rollback.
            assert _reject_count(settings, batch_id) > 0
        elif mode == "mid_load":
            assert "mid_load" in error_message
    finally:
        _purge(settings, batch_id)


def test_normal_run_writes_no_chaos_key(
    settings: Settings, monkeypatch: pytest.MonkeyPatch
) -> None:
    fixed = _fixed_uuid(8)
    batch_id = str(fixed)
    _purge(settings, batch_id)
    monkeypatch.setattr("etl.pipeline.uuid.uuid4", lambda: fixed)

    try:
        assert run(settings=settings) == 0
        counts = _counts_json(settings, batch_id)
        assert "chaos" not in counts
        batch = get_batch(batch_id, settings)
        assert batch is not None and batch["status"] == "SUCCESS"
    finally:
        _purge(settings, batch_id)


def test_unknown_chaos_mode_is_rejected(settings: Settings) -> None:
    with pytest.raises(ValueError):
        run(settings, chaos="nope")
