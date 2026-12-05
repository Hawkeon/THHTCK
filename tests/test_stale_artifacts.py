"""Load-time STALE_RECORD durability and artifact reconciliation (bugs 1+2).

- The stale reject rows are written by the load through its own autocommit
  connection, so they survive a rollback of the caller's dim/fact transaction.
- On a replay the pipeline reads them back so ``rejects.csv``,
  ``dq_report.reject_by_code`` and ``etl_batch.rejected`` agree with
  ``etl_reject`` (transform rejects + load-time stale rejects).
"""

from __future__ import annotations

import json
import logging
import uuid
from dataclasses import replace
from datetime import datetime
from pathlib import Path

import pymysql
import pytest

from etl.batch import get_batch
from etl.config import Settings
from etl.db import target_connection, transaction
from etl.load import get_stale_rejects, load_payments, load_students
from etl.models import StudentCanonical
from etl.pipeline import _load_dim_fact, _retry, run

pytestmark = [pytest.mark.integration, pytest.mark.usefixtures("database")]

BASE_TIME = datetime(2025, 1, 1, 8, 0, 0)
STALE_STUDENTS = ("SV971", "SV972")


def _purge(settings: Settings, batch_ids: list[str]) -> None:
    with target_connection(settings, autocommit=True) as connection:
        with connection.cursor() as cursor:
            for batch_id in batch_ids:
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
                    "DELETE FROM etl_batch WHERE batch_id = %s", (batch_id,)
                )
            placeholders = ", ".join(["%s"] * len(STALE_STUDENTS))
            cursor.execute(
                f"DELETE FROM dim_sinh_vien WHERE ma_sv IN ({placeholders})",
                STALE_STUDENTS,
            )
    for handler in list(logging.getLogger("etl").handlers):
        logging.getLogger("etl").removeHandler(handler)
        handler.close()


def _student(ma_sv: str) -> StudentCanonical:
    return StudentCanonical(
        ma_sv=ma_sv,
        ho_ten=f"Student {ma_sv}",
        ngay_sinh=datetime(2004, 3, 15).date(),
        lop="TEST01",
        khoa="Test Khoa",
        source_updated_at=BASE_TIME,
    )


def _count_rejects(settings: Settings, batch_id: str, rule_code: str) -> int:
    with target_connection(settings) as connection:
        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT COUNT(*) AS n FROM etl_reject "
                "WHERE batch_id = %s AND rule_code = %s",
                (batch_id, rule_code),
            )
            return int(cursor.fetchone()["n"])


def _count_all_rejects(settings: Settings, batch_id: str) -> int:
    with target_connection(settings) as connection:
        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT COUNT(*) AS n FROM etl_reject WHERE batch_id = %s",
                (batch_id,),
            )
            return int(cursor.fetchone()["n"])


def test_stale_rejects_survive_a_rolled_back_load_transaction(
    settings: Settings, cleanup, make_batch
) -> None:
    cleanup.track_students(*STALE_STUDENTS)
    cleanup.purge()
    batch_id = make_batch()

    load_students([_student("SV971"), _student("SV972")], batch_id, settings)

    # Second load inside a caller-owned transaction that fails afterwards.
    with pytest.raises(RuntimeError, match="boom"):
        with target_connection(settings) as connection:
            with transaction(connection):
                stats = load_students(
                    [_student("SV971"), _student("SV972")],
                    batch_id,
                    settings,
                    connection=connection,
                )
                assert stats.skipped == 2
                raise RuntimeError("boom")

    # Durable rows survive the rollback and are readable for the artifacts.
    assert _count_rejects(settings, batch_id, "STALE_RECORD") == 2
    stale = get_stale_rejects(batch_id, settings)
    assert len(stale) == 2
    assert {reject.rule_code for reject in stale} == {"STALE_RECORD"}
    assert {reject.disposition for reject in stale} == {"SKIPPED"}
    assert all(isinstance(reject.raw, dict) and reject.raw for reject in stale)


def test_transient_retry_writes_one_stale_reject_per_record(
    settings: Settings,
    cleanup,
    make_batch,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A retried dim/fact unit must not duplicate its durable stale rejects.

    The first attempt writes the stale reject, then the payment load hits a
    transient deadlock. The whole unit retries on a fresh transaction and runs
    ``load_students`` again; the reject insert is idempotent per batch + record.
    """
    cleanup.track_students("SV973")
    cleanup.purge()
    seed_batch = make_batch()
    retry_batch = make_batch()
    load_students([_student("SV973")], seed_batch, settings)

    patched = replace(
        settings, retry_base_delay=0.0, retry_max_delay=0.0
    )
    calls = {"payments": 0}

    def flaky_load_payments(*args, **kwargs):
        calls["payments"] += 1
        if calls["payments"] == 1:
            raise pymysql.OperationalError(1213, "injected deadlock")
        return load_payments(*args, **kwargs)

    monkeypatch.setattr("etl.pipeline.load_payments", flaky_load_payments)

    student_stats, payment_stats, stale = _retry(
        patched,
        "dim/fact load",
        lambda: _load_dim_fact(
            patched,
            retry_batch,
            [_student("SV973")],
            [],
            None,
        ),
    )

    assert calls["payments"] == 2
    assert student_stats.skipped == 1
    assert payment_stats.inserted == payment_stats.updated == 0
    assert len(stale) == 1
    assert _count_rejects(settings, retry_batch, "STALE_RECORD") == 1


def test_replay_artifacts_reconcile_with_etl_reject(
    settings: Settings, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    first_id = "44444444-4444-4444-8444-444444444444"
    second_id = "55555555-5555-4555-8555-555555555555"
    _purge(settings, [first_id, second_id])

    patched = replace(
        settings,
        paths=replace(settings.paths, artifacts_dir=tmp_path / "artifacts"),
    )

    try:
        monkeypatch.setattr(
            "etl.pipeline.uuid.uuid4", lambda: uuid.UUID(first_id)
        )
        assert run(settings=patched) == 0
        second = uuid.UUID(second_id)
        monkeypatch.setattr("etl.pipeline.uuid.uuid4", lambda: second)
        assert run(settings=patched) == 0

        run_dir = patched.paths.artifacts_dir / f"run_{second_id}"
        dq = json.loads((run_dir / "dq_report.json").read_text(encoding="utf-8"))
        counts = json.loads((run_dir / "counts.json").read_text(encoding="utf-8"))
        rejects_lines = (run_dir / "rejects.csv").read_text(
            encoding="utf-8"
        ).splitlines()

        batch = get_batch(second_id, settings)
        assert batch is not None and batch["status"] == "SUCCESS"

        stale_count = _count_rejects(settings, second_id, "STALE_RECORD")
        transform_rejects = (
            counts["students"]["rejected"] + counts["payments"]["rejected"]
        )

        # Every skipped record on the replay is a durable STALE_RECORD row.
        assert stale_count == batch["skipped"] > 0
        assert dq["reject_by_code"].get("STALE_RECORD") == stale_count

        # Batch total = transform rejects + load-time stale rejects.
        assert batch["rejected"] == transform_rejects + stale_count
        assert counts["students"]["rejected"] + counts["payments"]["rejected"] == (
            transform_rejects
        )
        # rejects.csv = header + one row per batch reject.
        assert len(rejects_lines) == batch["rejected"] + 1

        assert _count_all_rejects(settings, second_id) == batch["rejected"]

        details = dq["dimension_details"]["consistency"]
        expected = round(1 - details["numerator"] / details["denominator"], 4)
        assert dq["dimensions"]["consistency"] == expected
        assert dq["flags"]["consistency"] != "fail"
    finally:
        _purge(settings, [first_id, second_id])
