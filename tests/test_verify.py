"""Post-load verification tests (read-only integrity checks).

Isolation comes from the operator's ``ETL_TEST_ISOLATED=1`` opt-in and the
suite-wide ``preserve_database`` fixture, which snapshots and restores all
seven warehouse tables around every test. The fixture still empties the
warehouse inside that snapshot so each test starts clean.

The pipeline tests also need the source ``thanh_toan`` table to hold at least
one row; they skip with a clear message when the source schema is empty.
"""

from __future__ import annotations

import dataclasses
import json
import uuid
from datetime import date, datetime
from typing import Any

import pytest

import etl.pipeline as pipeline_module
from etl.__main__ import main
from etl.batch import create_batch, finish_batch, get_batch
from etl.config import Settings
from etl.db import source_connection, target_connection
from etl.load import load_payments
from etl.models import PaymentCanonical
from etl.pipeline import run
from etl.verify import (
    CHECK_CHECKSUM,
    CHECK_DIM_COVERAGE,
    CHECK_DUPLICATE_KEYS,
    CHECK_FACT_COUNT,
    CHECK_ORPHAN_FACTS,
    CheckResult,
    VerificationReport,
    baseline_path,
    verify_batch,
)

pytestmark = [pytest.mark.db, pytest.mark.usefixtures("database")]

# Delete order honours the FKs (fact before dim, reject before batch).
WAREHOUSE_TABLES = (
    "fact_thanh_toan",
    "dim_sinh_vien",
    "etl_reject",
    "etl_batch",
    "stg_thanh_toan",
    "stg_sinh_vien",
)


def _clear_warehouse(settings: Settings) -> None:
    """Empty the warehouse inside the per-test restored snapshot."""
    with target_connection(settings, autocommit=True) as connection:
        with connection.cursor() as cursor:
            for table in WAREHOUSE_TABLES:
                cursor.execute(f"DELETE FROM {table}")


def _source_row_count(settings: Settings) -> int:
    with source_connection(settings) as connection:
        with connection.cursor() as cursor:
            cursor.execute("SELECT COUNT(*) AS n FROM thanh_toan")
            return int(cursor.fetchone()["n"])


@pytest.fixture
def verify_env(settings: Settings):
    """Clean warehouse per test (restored afterwards) with a seeded source."""
    _clear_warehouse(settings)
    if _source_row_count(settings) == 0:
        pytest.skip(
            f"source schema {settings.db.source_db}.thanh_toan is empty; seed it "
            "before running the verification pipeline tests"
        )
    yield settings
    _clear_warehouse(settings)


def _snapshot_counts(settings: Settings) -> dict[str, int]:
    counts: dict[str, int] = {}
    with target_connection(settings) as connection:
        with connection.cursor() as cursor:
            for table in WAREHOUSE_TABLES:
                cursor.execute(f"SELECT COUNT(*) AS n FROM {table}")
                counts[table] = int(cursor.fetchone()["n"])
    return counts


def _run_pipeline(
    monkeypatch: pytest.MonkeyPatch, settings: Settings, batch_id: str
) -> int:
    monkeypatch.setattr(
        "etl.pipeline.uuid.uuid4", lambda: uuid.UUID(batch_id)
    )
    return run(settings=settings)


def _failed_checks(report: VerificationReport) -> set[str]:
    return {check.name for check in report.failures}


def _first_fact(settings: Settings, batch_id: str) -> dict[str, Any]:
    with target_connection(settings) as connection:
        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT f.payment_sk, f.ma_giao_dich, f.student_sk, f.so_tien, "
                "       f.ngay_thanh_toan, f.hoc_ky, f.trang_thai, d.ma_sv "
                "FROM fact_thanh_toan f "
                "JOIN dim_sinh_vien d ON d.student_sk = f.student_sk "
                "WHERE f.etl_batch_id = %s "
                "ORDER BY f.ma_giao_dich LIMIT 1",
                (batch_id,),
            )
            row = cursor.fetchone()
    assert row is not None, "the loaded batch must have at least one fact row"
    return row


def _execute(settings: Settings, sql: str, params: tuple[Any, ...] = ()) -> int:
    with target_connection(settings, autocommit=True) as connection:
        with connection.cursor() as cursor:
            cursor.execute(sql, params)
            return int(cursor.lastrowid or 0)


def test_clean_batch_passes_all_checks(verify_env, monkeypatch) -> None:
    batch_id = str(uuid.uuid4())
    assert _run_pipeline(monkeypatch, verify_env, batch_id) == 0

    report = verify_batch(batch_id, verify_env)

    assert report.passed, [check.to_dict() for check in report.failures]
    assert {check.name for check in report.checks} == {
        CHECK_ORPHAN_FACTS,
        CHECK_FACT_COUNT,
        CHECK_DUPLICATE_KEYS,
        CHECK_CHECKSUM,
        CHECK_DIM_COVERAGE,
    }
    assert report.checksum is not None
    assert len(report.checksum) == 64
    assert baseline_path(batch_id, verify_env.paths.artifacts_dir).exists()


def test_latest_batch_ignores_failed_runs(verify_env, monkeypatch) -> None:
    """Chaos leaves FAILED batches behind; a bare verify must ignore them."""
    batch_id = str(uuid.uuid4())
    # Take the failed id before _run_pipeline pins uuid.uuid4 to batch_id.
    failed_id = str(uuid.uuid4())
    assert _run_pipeline(monkeypatch, verify_env, batch_id) == 0

    _execute(
        verify_env,
        "INSERT INTO etl_batch (batch_id, run_mode, status, started_at) "
        "VALUES (%s, 'FULL', 'FAILED', NOW(6) + INTERVAL 1 SECOND)",
        (failed_id,),
    )

    report = verify_batch(settings=verify_env)

    assert report.batch_id == batch_id
    assert report.passed, [check.to_dict() for check in report.failures]


def test_latest_batch_uses_microsecond_started_at(verify_env, monkeypatch) -> None:
    """Same-second runs order by real time, not by the random UUID."""
    later = "00000000-0000-4000-8000-000000000001"
    earlier = "00000000-0000-4000-8000-000000000002"
    assert _run_pipeline(monkeypatch, verify_env, later) == 0
    assert _run_pipeline(monkeypatch, verify_env, earlier) == 0
    _execute(
        verify_env,
        "UPDATE etl_batch SET started_at = %s WHERE batch_id = %s",
        ("2099-01-01 08:00:00.400000", later),
    )
    _execute(
        verify_env,
        "UPDATE etl_batch SET started_at = %s WHERE batch_id = %s",
        ("2099-01-01 08:00:00.100000", earlier),
    )

    report = verify_batch(settings=verify_env)

    assert report.batch_id == later
    assert report.passed, [check.to_dict() for check in report.failures]


def test_verifying_older_batch_after_a_newer_update(verify_env, monkeypatch) -> None:
    """A later batch may take ownership of a fact the older batch wrote.

    Batch-scoped verification therefore checks only what is still attributable
    to the older batch; the row re-owned by the newer batch is outside its
    verifiable scope, while the rest of its load must still match.
    """
    first_id = str(uuid.uuid4())
    # Take the second id before _run_pipeline pins uuid.uuid4 to first_id.
    second_id = str(uuid.uuid4())
    assert _run_pipeline(monkeypatch, verify_env, first_id) == 0
    fact = _first_fact(verify_env, first_id)
    create_batch(second_id, run_mode="FULL", settings=verify_env)
    updated = PaymentCanonical(
        ma_giao_dich=fact["ma_giao_dich"],
        ma_sv=fact["ma_sv"],
        so_tien=int(fact["so_tien"]) + 7,
        ngay_thanh_toan=fact["ngay_thanh_toan"]
        if isinstance(fact["ngay_thanh_toan"], date)
        else date.fromisoformat(str(fact["ngay_thanh_toan"])),
        hoc_ky=fact["hoc_ky"],
        trang_thai=fact["trang_thai"],
        source_updated_at=datetime(2099, 1, 1, 0, 0, 0, 500000),
    )
    load_payments([updated], second_id, verify_env)
    finish_batch(second_id, "SUCCESS", settings=verify_env)

    report = verify_batch(first_id, verify_env)

    assert report.passed, [check.to_dict() for check in report.failures]


def test_pipeline_gate_uses_the_preload_checksum_baseline(
    verify_env, monkeypatch
) -> None:
    """A tamper between load and verify must still fail the checksum.

    The baseline is the canonical valid payment set computed before the load,
    not a second read of ``fact_thanh_toan`` (which would compare the table
    against itself and always pass).
    """
    batch_id = str(uuid.uuid4())
    real_load = pipeline_module._load_dim_fact

    def load_then_tamper(*args: Any, **kwargs: Any):
        result = real_load(*args, **kwargs)
        _execute(
            verify_env,
            "UPDATE fact_thanh_toan SET so_tien = so_tien + 1 "
            "WHERE etl_batch_id = %s LIMIT 1",
            (batch_id,),
        )
        return result

    monkeypatch.setattr("etl.pipeline._load_dim_fact", load_then_tamper)
    enabled = dataclasses.replace(verify_env, verify_enabled=True)

    assert _run_pipeline(monkeypatch, enabled, batch_id) == 1
    batch = get_batch(batch_id, enabled)
    assert batch is not None and batch["status"] == "FAILED"
    assert str(batch["error_message"]).startswith("VERIFY_FAILED")


def test_verify_is_read_only(verify_env, monkeypatch) -> None:
    batch_id = str(uuid.uuid4())
    assert _run_pipeline(monkeypatch, verify_env, batch_id) == 0

    before = _snapshot_counts(verify_env)
    first = verify_batch(batch_id, verify_env)
    second = verify_batch(batch_id, verify_env)
    after = _snapshot_counts(verify_env)

    assert first.passed and second.passed
    assert first.checksum == second.checksum
    assert after == before


def test_tampered_amount_fails_checksum(verify_env, monkeypatch) -> None:
    batch_id = str(uuid.uuid4())
    assert _run_pipeline(monkeypatch, verify_env, batch_id) == 0

    fact = _first_fact(verify_env, batch_id)
    _execute(
        verify_env,
        "UPDATE fact_thanh_toan SET so_tien = so_tien + 1 WHERE payment_sk = %s",
        (fact["payment_sk"],),
    )

    report = verify_batch(batch_id, verify_env)

    assert not report.passed
    assert CHECK_CHECKSUM in _failed_checks(report)
    assert CHECK_FACT_COUNT not in _failed_checks(report)


def test_deleted_dim_row_fails_orphan_check(verify_env, monkeypatch) -> None:
    batch_id = str(uuid.uuid4())
    assert _run_pipeline(monkeypatch, verify_env, batch_id) == 0

    fact = _first_fact(verify_env, batch_id)
    with target_connection(verify_env, autocommit=True) as connection:
        with connection.cursor() as cursor:
            cursor.execute("SET FOREIGN_KEY_CHECKS = 0")
            cursor.execute(
                "DELETE FROM dim_sinh_vien WHERE student_sk = %s",
                (fact["student_sk"],),
            )
            cursor.execute("SET FOREIGN_KEY_CHECKS = 1")

    report = verify_batch(batch_id, verify_env)

    assert not report.passed
    assert CHECK_ORPHAN_FACTS in _failed_checks(report)
    assert CHECK_DIM_COVERAGE in _failed_checks(report)


def test_duplicate_business_key_fails_duplicate_check(
    verify_env, monkeypatch
) -> None:
    batch_id = str(uuid.uuid4())
    assert _run_pipeline(monkeypatch, verify_env, batch_id) == 0
    fact = _first_fact(verify_env, batch_id)

    _execute(
        verify_env,
        "ALTER TABLE fact_thanh_toan DROP INDEX uq_fact_tt_ma_giao_dich",
    )
    duplicate_sk: int | None = None
    try:
        with target_connection(verify_env, autocommit=True) as connection:
            with connection.cursor() as cursor:
                cursor.execute(
                    "INSERT INTO fact_thanh_toan "
                    "(ma_giao_dich, student_sk, so_tien, ngay_thanh_toan, hoc_ky, "
                    "trang_thai, source_updated_at, etl_batch_id) "
                    "SELECT ma_giao_dich, student_sk, so_tien, ngay_thanh_toan, "
                    "hoc_ky, trang_thai, source_updated_at, etl_batch_id "
                    "FROM fact_thanh_toan WHERE payment_sk = %s",
                    (fact["payment_sk"],),
                )
                duplicate_sk = int(cursor.lastrowid)

        report = verify_batch(batch_id, verify_env)
    finally:
        if duplicate_sk is not None:
            _execute(
                verify_env,
                "DELETE FROM fact_thanh_toan WHERE payment_sk = %s",
                (duplicate_sk,),
            )
        _execute(
            verify_env,
            "ALTER TABLE fact_thanh_toan "
            "ADD UNIQUE KEY uq_fact_tt_ma_giao_dich (ma_giao_dich)",
        )

    assert not report.passed
    assert CHECK_DUPLICATE_KEYS in _failed_checks(report)


def test_checksum_is_stable_across_replays(verify_env, monkeypatch) -> None:
    first_batch = str(uuid.uuid4())
    assert _run_pipeline(monkeypatch, verify_env, first_batch) == 0
    first = verify_batch(first_batch, verify_env)
    assert first.passed

    # Replay the same source into a clean target: new batch id and fresh
    # surrogate keys, but the same business keys and amounts.
    _clear_warehouse(verify_env)
    second_batch = str(uuid.uuid4())
    assert _run_pipeline(monkeypatch, verify_env, second_batch) == 0
    second = verify_batch(second_batch, verify_env)

    assert second.passed
    assert second.checksum == first.checksum


def test_cli_reports_pass_then_fail(verify_env, monkeypatch, capsys) -> None:
    batch_id = str(uuid.uuid4())
    assert _run_pipeline(monkeypatch, verify_env, batch_id) == 0

    assert main(["verify", "--batch", batch_id, "--json"]) == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["passed"] is True
    assert payload["batch_id"] == batch_id
    assert all(check["passed"] for check in payload["checks"])

    fact = _first_fact(verify_env, batch_id)
    _execute(
        verify_env,
        "UPDATE fact_thanh_toan SET so_tien = so_tien + 5 WHERE payment_sk = %s",
        (fact["payment_sk"],),
    )

    assert main(["verify", "--batch", batch_id]) == 1
    text = capsys.readouterr().out
    assert "FAIL batch_checksum" in text
    assert "RESULT: FAIL" in text


def test_pipeline_gate_marks_batch_failed(verify_env, monkeypatch) -> None:
    batch_id = str(uuid.uuid4())

    def _failed_report(batch: str, settings: Settings) -> VerificationReport:
        return VerificationReport(
            batch_id=batch,
            checks=(
                CheckResult(
                    name=CHECK_CHECKSUM,
                    passed=False,
                    expected="baseline",
                    actual="tampered",
                    detail="injected verification failure",
                ),
            ),
        )

    monkeypatch.setattr("etl.pipeline.verify_batch", _failed_report)
    enabled = dataclasses.replace(verify_env, verify_enabled=True)

    assert _run_pipeline(monkeypatch, enabled, batch_id) == 1
    batch = get_batch(batch_id, enabled)
    assert batch is not None
    assert batch["status"] == "FAILED"
    assert str(batch["error_message"]).startswith("VERIFY_FAILED")
