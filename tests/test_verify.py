"""Post-load verification tests (read-only integrity checks).

These tests need a MySQL warehouse whose database names end in ``_verify``
(``edu_dw_verify`` / ``payment_db_verify``). That guard is deliberate: the
suite truncates the warehouse tables it inspects, so it must never run against
the shared ``edu_dw`` / ``payment_db`` schemas.

The pipeline tests also need the source ``thanh_toan`` table to hold at least
one row; they skip with a clear message when the verify source schema is empty.
"""

from __future__ import annotations

import dataclasses
import json
import uuid
from typing import Any

import pytest

from etl.__main__ import main
from etl.batch import get_batch
from etl.config import Settings
from etl.db import source_connection, target_connection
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


def _require_isolated(settings: Settings) -> None:
    if not (
        settings.db.target_db.endswith("_verify")
        and settings.db.source_db.endswith("_verify")
    ):
        pytest.skip(
            "verification tests require isolated *_verify schemas; set "
            "SOURCE_DB=payment_db_verify and TARGET_DB=edu_dw_verify"
        )


def _clear_warehouse(settings: Settings) -> None:
    """Empty only the isolated verify warehouse (source is left alone)."""
    assert settings.db.target_db.endswith("_verify"), settings.db.target_db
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
    """Clean isolated warehouse per test and require a seeded source."""
    _require_isolated(settings)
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
                "SELECT payment_sk, ma_giao_dich, student_sk, so_tien "
                "FROM fact_thanh_toan WHERE etl_batch_id = %s "
                "ORDER BY ma_giao_dich LIMIT 1",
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
