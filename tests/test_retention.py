"""Retention pruning tests (feat/retention) against the isolated warehouse.

Each test creates throwaway batches and staging rows, and removes them again.
Run directories live under ``tmp_path`` so the real ``artifacts/`` tree is
never touched. The suite-wide ``preserve_database`` fixture snapshots and
restores all seven warehouse tables around every test, so no schema-name
suffix is required beyond the operator's ``ETL_TEST_ISOLATED=1`` opt-in.
"""

from __future__ import annotations

import uuid
from dataclasses import replace
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

import pytest

from etl.__main__ import main
from etl.config import Settings
from etl.db import target_connection
from etl.errors import RetentionError
from etl.retention import build_plan, prune

pytestmark = [pytest.mark.usefixtures("database"), pytest.mark.db]

_BASE_TIME = datetime(2025, 1, 1, 8, 0, 0)
_PROTECTED_TABLES = ("dim_sinh_vien", "fact_thanh_toan", "etl_batch", "etl_reject")
_ALL_TABLES = _PROTECTED_TABLES + ("stg_sinh_vien", "stg_thanh_toan")


class RetentionEnv:
    """Create/track rows for one retention test and purge them afterwards."""

    def __init__(self, settings: Settings, artifacts: Path) -> None:
        # Point retention at this test's temporary artifacts tree; the DB
        # settings stay the isolated warehouse schema.
        self.settings = replace(
            settings, paths=replace(settings.paths, artifacts_dir=artifacts)
        )
        self.artifacts_dir = artifacts
        self.batch_ids: list[str] = []
        self.touched_batch_ids: set[str] = set()
        self.student_ids: set[str] = set()
        self.payment_ids: set[str] = set()
        # Terminal batches left by other tests in the same isolated schema.
        # Keeping them in the window makes these tests independent of order:
        # retention only prunes the batches this fixture created.
        with target_connection(self.settings) as connection:
            with connection.cursor() as cursor:
                cursor.execute(
                    "SELECT COUNT(*) AS n FROM etl_batch "
                    "WHERE status IN ('SUCCESS', 'FAILED')"
                )
                self.base_keep = int(cursor.fetchone()["n"])

    def add_batch(
        self,
        status: str = "SUCCESS",
        started_at: datetime | None = None,
        batch_id: str | None = None,
    ) -> str:
        identifier = batch_id or str(uuid.uuid4())
        self.batch_ids.append(identifier)
        self.touched_batch_ids.add(identifier)
        finished = None if status == "RUNNING" else started_at
        with target_connection(self.settings, autocommit=True) as connection:
            with connection.cursor() as cursor:
                cursor.execute(
                    "INSERT INTO etl_batch "
                    "(batch_id, run_mode, status, started_at, finished_at) "
                    "VALUES (%s, 'FULL', %s, %s, %s)",
                    (identifier, status, started_at or _BASE_TIME, finished),
                )
        return identifier

    def add_staging(self, batch_id: str, table: str, count: int = 1) -> None:
        self.touched_batch_ids.add(batch_id)
        if table == "stg_sinh_vien":
            sql = (
                "INSERT INTO stg_sinh_vien "
                "(batch_id, row_no, ma_sv_raw, raw_line) VALUES (%s, %s, %s, %s)"
            )
            rows = [
                (batch_id, index + 1, f"SV98{index}", "raw")
                for index in range(count)
            ]
        elif table == "stg_thanh_toan":
            sql = (
                "INSERT INTO stg_thanh_toan "
                "(batch_id, row_no, ma_giao_dich_raw, raw_json) "
                "VALUES (%s, %s, %s, %s)"
            )
            rows = [
                (batch_id, index + 1, f"GD99{index:04d}", "{}")
                for index in range(count)
            ]
        else:
            raise ValueError(f"unknown staging table {table!r}")
        with target_connection(self.settings, autocommit=True) as connection:
            with connection.cursor() as cursor:
                cursor.executemany(sql, rows)

    def add_run_dir(self, batch_id: str) -> Path:
        path = self.artifacts_dir / f"run_{batch_id}"
        (path / "landing").mkdir(parents=True, exist_ok=True)
        (path / "landing" / "input.csv").write_text("ma_sv\n", encoding="utf-8")
        return path

    def seed_warehouse_rows(self, batch_id: str) -> None:
        """One dim/fact/reject row tied to ``batch_id``: retention keeps them."""
        ma_sv = "SV950"
        ma_giao_dich = "GD990001"
        self.student_ids.add(ma_sv)
        self.payment_ids.add(ma_giao_dich)
        with target_connection(self.settings, autocommit=True) as connection:
            with connection.cursor() as cursor:
                cursor.execute(
                    "INSERT INTO dim_sinh_vien "
                    "(ma_sv, ho_ten, ngay_sinh, valid_from, etl_batch_id) "
                    "VALUES (%s, 'Retention Test', '2004-01-01', %s, %s)",
                    (ma_sv, _BASE_TIME, batch_id),
                )
                cursor.execute(
                    "SELECT student_sk FROM dim_sinh_vien WHERE ma_sv = %s",
                    (ma_sv,),
                )
                student_sk = cursor.fetchone()["student_sk"]
                cursor.execute(
                    "INSERT INTO fact_thanh_toan "
                    "(ma_giao_dich, student_sk, so_tien, ngay_thanh_toan, "
                    " hoc_ky, trang_thai, etl_batch_id) "
                    "VALUES (%s, %s, 1000, '2025-01-01', '2025-HK1', "
                    "        'SUCCESS', %s)",
                    (ma_giao_dich, student_sk, batch_id),
                )
                cursor.execute(
                    "INSERT INTO etl_reject "
                    "(batch_id, source, row_no, raw_record, rule_code, reason, "
                    " disposition) "
                    "VALUES (%s, 'CSV', 1, '{}', 'TEST', 'retention test', "
                    "        'REJECTED')",
                    (batch_id,),
                )

    def purge(self) -> None:
        batch_ids = tuple(self.touched_batch_ids)
        with target_connection(self.settings) as connection:
            with connection.cursor() as cursor:
                if batch_ids:
                    placeholders = ", ".join(["%s"] * len(batch_ids))
                    cursor.execute(
                        f"DELETE FROM stg_sinh_vien "
                        f"WHERE batch_id IN ({placeholders})",
                        batch_ids,
                    )
                    cursor.execute(
                        f"DELETE FROM stg_thanh_toan "
                        f"WHERE batch_id IN ({placeholders})",
                        batch_ids,
                    )
                if self.payment_ids:
                    placeholders = ", ".join(["%s"] * len(self.payment_ids))
                    cursor.execute(
                        f"DELETE FROM fact_thanh_toan "
                        f"WHERE ma_giao_dich IN ({placeholders})",
                        tuple(self.payment_ids),
                    )
                if self.student_ids:
                    placeholders = ", ".join(["%s"] * len(self.student_ids))
                    cursor.execute(
                        "DELETE FROM fact_thanh_toan WHERE student_sk IN "
                        "(SELECT student_sk FROM dim_sinh_vien "
                        f"WHERE ma_sv IN ({placeholders}))",
                        tuple(self.student_ids),
                    )
                    cursor.execute(
                        f"DELETE FROM dim_sinh_vien "
                        f"WHERE ma_sv IN ({placeholders})",
                        tuple(self.student_ids),
                    )
                if batch_ids:
                    placeholders = ", ".join(["%s"] * len(batch_ids))
                    cursor.execute(
                        f"DELETE FROM etl_reject "
                        f"WHERE batch_id IN ({placeholders})",
                        batch_ids,
                    )
                    cursor.execute(
                        f"DELETE FROM etl_batch "
                        f"WHERE batch_id IN ({placeholders})",
                        batch_ids,
                    )
            connection.commit()


@pytest.fixture
def retention_env(settings: Settings, database: None, tmp_path: Path):
    """Isolation comes from ``ETL_TEST_ISOLATED=1`` + per-test restoration."""
    env = RetentionEnv(settings, tmp_path)
    yield env
    env.purge()


def _table_counts(settings: Settings, tables: tuple[str, ...] = _ALL_TABLES) -> dict[str, int]:
    counts: dict[str, int] = {}
    with target_connection(settings) as connection:
        with connection.cursor() as cursor:
            for table in tables:
                cursor.execute(f"SELECT COUNT(*) AS n FROM {table}")
                counts[table] = int(cursor.fetchone()["n"])
    return counts


def _staging_count(settings: Settings, table: str, batch_id: str) -> int:
    with target_connection(settings) as connection:
        with connection.cursor() as cursor:
            cursor.execute(
                f"SELECT COUNT(*) AS n FROM {table} WHERE batch_id = %s",
                (batch_id,),
            )
            return int(cursor.fetchone()["n"])


def _seed_fixture(env: RetentionEnv) -> dict[str, Any]:
    """Four terminal batches, one RUNNING batch and one orphan staging id."""
    old = env.add_batch("SUCCESS", _BASE_TIME)
    mid = env.add_batch("FAILED", _BASE_TIME + timedelta(days=1))
    new = env.add_batch("SUCCESS", _BASE_TIME + timedelta(days=2))
    running = env.add_batch("RUNNING", _BASE_TIME - timedelta(days=1))
    # A staging batch_id with no etl_batch row (crashed/cleaned-up run).
    orphan = str(uuid.uuid4())

    env.add_staging(old, "stg_sinh_vien", 2)
    env.add_staging(old, "stg_thanh_toan", 1)
    env.add_staging(mid, "stg_sinh_vien", 1)
    env.add_staging(new, "stg_thanh_toan", 1)
    env.add_staging(running, "stg_sinh_vien", 1)
    env.add_staging(running, "stg_thanh_toan", 1)
    env.add_staging(orphan, "stg_sinh_vien", 1)

    for batch_id in (old, mid, new, running, orphan):
        env.add_run_dir(batch_id)

    return {
        "old": old,
        "mid": mid,
        "new": new,
        "running": running,
        "orphan": orphan,
    }


def test_dry_run_reports_exactly_without_changing_anything(
    retention_env: RetentionEnv,
) -> None:
    ids = _seed_fixture(retention_env)
    before = _table_counts(retention_env.settings)
    keep = retention_env.base_keep + 2

    report = build_plan(keep=keep, settings=retention_env.settings)

    assert report.applied is False
    assert report.keep == keep
    assert {ids["mid"], ids["new"]}.issubset(report.kept_batch_ids)
    assert set(report.running_batch_ids) == {ids["running"]}
    # Old terminal batch + orphan staging id; RUNNING and kept batches stay.
    assert set(report.pruned_batch_ids) == {ids["old"], ids["orphan"]}
    assert report.staging_counts == {"stg_sinh_vien": 3, "stg_thanh_toan": 1}
    assert set(report.artifact_dirs) == {
        f"run_{ids['old']}",
        f"run_{ids['orphan']}",
    }

    # Nothing was deleted in the database...
    assert _table_counts(retention_env.settings) == before
    assert _staging_count(retention_env.settings, "stg_sinh_vien", ids["old"]) == 2
    # ...and no directory was removed.
    for batch_id in (ids["old"], ids["running"], ids["new"], ids["orphan"]):
        assert (retention_env.artifacts_dir / f"run_{batch_id}").is_dir()


def test_apply_prunes_exactly_the_planned_rows_and_dirs(
    retention_env: RetentionEnv,
) -> None:
    ids = _seed_fixture(retention_env)
    retention_env.seed_warehouse_rows(ids["old"])
    before = _table_counts(retention_env.settings)
    keep = retention_env.base_keep + 2
    plan = build_plan(keep=keep, settings=retention_env.settings)

    report = prune(keep=keep, apply=True, settings=retention_env.settings)

    assert report.applied is True
    assert report.pruned_batch_ids == plan.pruned_batch_ids
    assert report.staging_counts == plan.staging_counts
    assert report.artifact_dirs == plan.artifact_dirs
    assert report.staging_counts == {"stg_sinh_vien": 3, "stg_thanh_toan": 1}

    # Pruned batches lost their staging rows and run directories.
    for batch_id in (ids["old"], ids["orphan"]):
        assert _staging_count(retention_env.settings, "stg_sinh_vien", batch_id) == 0
        assert _staging_count(retention_env.settings, "stg_thanh_toan", batch_id) == 0
        assert not (retention_env.artifacts_dir / f"run_{batch_id}").exists()

    # Kept terminal batches and the RUNNING batch are untouched.
    assert _staging_count(retention_env.settings, "stg_sinh_vien", ids["mid"]) == 1
    assert _staging_count(retention_env.settings, "stg_thanh_toan", ids["new"]) == 1
    assert _staging_count(retention_env.settings, "stg_sinh_vien", ids["running"]) == 1
    for batch_id in (ids["mid"], ids["new"], ids["running"]):
        assert (retention_env.artifacts_dir / f"run_{batch_id}").is_dir()

    # Warehouse history and audit tables are never written by retention.
    after = _table_counts(retention_env.settings)
    for table in _PROTECTED_TABLES:
        assert after[table] == before[table], table
    # The pruned batch still has its etl_batch audit row.
    with target_connection(retention_env.settings) as connection:
        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT COUNT(*) AS n FROM etl_batch WHERE batch_id = %s",
                (ids["old"],),
            )
            assert int(cursor.fetchone()["n"]) == 1


def test_running_batch_is_protected_even_when_older_than_keep_window(
    retention_env: RetentionEnv,
) -> None:
    old = retention_env.add_batch("SUCCESS", _BASE_TIME)
    running = retention_env.add_batch("RUNNING", _BASE_TIME - timedelta(days=5))
    retention_env.add_staging(old, "stg_sinh_vien", 1)
    retention_env.add_staging(running, "stg_sinh_vien", 1)
    retention_env.add_staging(running, "stg_thanh_toan", 1)
    retention_env.add_run_dir(old)
    retention_env.add_run_dir(running)

    report = prune(
        keep=retention_env.base_keep, apply=True, settings=retention_env.settings
    )

    assert report.pruned_batch_ids == (old,)
    assert _staging_count(retention_env.settings, "stg_sinh_vien", old) == 0
    assert _staging_count(retention_env.settings, "stg_sinh_vien", running) == 1
    assert _staging_count(retention_env.settings, "stg_thanh_toan", running) == 1
    assert not (retention_env.artifacts_dir / f"run_{old}").exists()
    assert (retention_env.artifacts_dir / f"run_{running}").is_dir()


def test_rerunning_apply_is_a_noop(retention_env: RetentionEnv) -> None:
    old = retention_env.add_batch("SUCCESS", _BASE_TIME)
    new = retention_env.add_batch("SUCCESS", _BASE_TIME + timedelta(days=1))
    retention_env.add_staging(old, "stg_sinh_vien", 2)
    retention_env.add_staging(new, "stg_sinh_vien", 1)
    retention_env.add_run_dir(old)

    keep = retention_env.base_keep + 1
    first = prune(keep=keep, apply=True, settings=retention_env.settings)
    assert first.staging_counts == {"stg_sinh_vien": 2, "stg_thanh_toan": 0}
    assert first.artifact_dirs == (f"run_{old}",)

    before = _table_counts(retention_env.settings)
    second = prune(keep=keep, apply=True, settings=retention_env.settings)

    assert second.applied is True
    assert second.pruned_batch_ids == ()
    assert second.staging_counts == {"stg_sinh_vien": 0, "stg_thanh_toan": 0}
    assert second.artifact_dirs == ()
    assert _table_counts(retention_env.settings) == before
    assert _staging_count(retention_env.settings, "stg_sinh_vien", new) == 1


def test_config_key_supplies_the_default_keep(
    retention_env: RetentionEnv,
) -> None:
    retention_env.add_batch("SUCCESS", _BASE_TIME)
    retention_env.add_batch("SUCCESS", _BASE_TIME + timedelta(days=1))
    retention_env.add_batch("SUCCESS", _BASE_TIME + timedelta(days=2))

    configured = replace(retention_env.settings, retention_keep=2)
    report = build_plan(settings=configured)

    assert report.keep == 2
    assert len(report.kept_batch_ids) == 2


def test_microsecond_started_at_outranks_random_uuid_tie(
    retention_env: RetentionEnv,
) -> None:
    """Two batches in the same wall-clock second must order by real time.

    ``etl_batch.started_at`` is DATETIME(6); before that precision the rows
    truncated to the same second and ``batch_id DESC`` (a random UUID) decided
    which batch was "newest". The ids below make the UUID tie-breaker pick the
    older batch, so this fails without microsecond precision.
    """
    later = "00000000-0000-4000-8000-000000000001"
    earlier = "00000000-0000-4000-8000-000000000002"
    retention_env.add_batch(
        "SUCCESS",
        datetime(2099, 1, 1, 8, 0, 0, 400000),
        batch_id=later,
    )
    retention_env.add_batch(
        "SUCCESS",
        datetime(2099, 1, 1, 8, 0, 0, 100000),
        batch_id=earlier,
    )
    retention_env.add_staging(earlier, "stg_sinh_vien", 1)

    report = build_plan(keep=1, settings=retention_env.settings)

    assert report.kept_batch_ids == (later,)
    assert report.pruned_batch_ids == (earlier,)


def test_negative_keep_is_rejected(retention_env: RetentionEnv) -> None:
    with pytest.raises(RetentionError, match="must be >= 0"):
        build_plan(keep=-1, settings=retention_env.settings)


def test_cli_defaults_to_dry_run(
    retention_env: RetentionEnv, monkeypatch: pytest.MonkeyPatch, capsys
) -> None:
    old = retention_env.add_batch("SUCCESS", _BASE_TIME)
    new = retention_env.add_batch("SUCCESS", _BASE_TIME + timedelta(days=1))
    retention_env.add_staging(old, "stg_sinh_vien", 1)
    retention_env.add_staging(new, "stg_sinh_vien", 1)
    retention_env.add_run_dir(old)

    monkeypatch.setattr(
        "etl.__main__.load_settings",
        lambda *_args, **_kwargs: retention_env.settings,
    )

    code = main(["retention", "--keep", str(retention_env.base_keep + 1)])
    output = capsys.readouterr().out

    assert code == 0
    assert "DRY-RUN" in output
    assert "--apply" in output
    assert _staging_count(retention_env.settings, "stg_sinh_vien", old) == 1
    assert (retention_env.artifacts_dir / f"run_{old}").is_dir()
