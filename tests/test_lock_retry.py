"""Concurrency exclusivity and transient-DB retry (isolated schemas).

Everything here uses ``edu_dw_lockretry`` / ``payment_db_lockretry`` only. The
schemas are created out-of-band (the ``etl`` user cannot CREATE DATABASE); if
they are missing the DB-backed tests skip with the setup command instead of
silently falling back to the shared ``edu_dw`` / ``payment_db``.
"""

from __future__ import annotations

import threading
from dataclasses import replace
from pathlib import Path
from typing import Any

import pymysql
import pytest
from pymysql.cursors import DictCursor

from etl import pipeline
from etl.config import PROJECT_ROOT, Settings, load_settings
from etl.db import open_connection
from etl.errors import (
    RUN_LOCK_UNAVAILABLE,
    TRANSIENT_DB_RETRY_EXHAUSTED,
    LoadError,
    RetryExhaustedError,
)
from etl.lock import RunLock, lock_is_free
from etl.retry import (
    TRANSIENT_DB_ERRNOS,
    is_transient_db_error,
    retry_transient,
)

TARGET_DB = "edu_dw_lockretry"
SOURCE_DB = "payment_db_lockretry"
LOCK_TIMEOUT_SECONDS = 0
RETRY_ATTEMPTS = 3

_SETUP_HINT = (
    f"Isolated schemas {TARGET_DB}/{SOURCE_DB} are missing. Create them as a "
    "MySQL admin, e.g.: CREATE DATABASE edu_dw_lockretry; CREATE DATABASE "
    "payment_db_lockretry; GRANT ALL ON edu_dw_lockretry.* TO 'etl'@'%'; "
    "GRANT ALL ON payment_db_lockretry.* TO 'etl'@'%';"
)

_TABLES = (
    "etl_reject",
    "fact_thanh_toan",
    "dim_sinh_vien",
    "stg_thanh_toan",
    "stg_sinh_vien",
    "etl_batch",
    "etl_watermark",
)


# ---------------------------------------------------------------------------
# Isolated schema helpers
# ---------------------------------------------------------------------------


def _connect(settings: Settings, database: str | None = None) -> Any:
    return pymysql.connect(
        host=settings.db.host,
        port=settings.db.port,
        user=settings.db.user,
        password=settings.db.password,
        database=database,
        charset="utf8mb4",
        cursorclass=DictCursor,
        autocommit=True,
        connect_timeout=5,
        read_timeout=30,
        write_timeout=30,
    )


def _schema_exists(settings: Settings, name: str) -> bool:
    connection = _connect(settings)
    try:
        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT SCHEMA_NAME FROM information_schema.SCHEMATA "
                "WHERE SCHEMA_NAME = %s",
                (name,),
            )
            return cursor.fetchone() is not None
    finally:
        connection.close()


def _apply_script(connection: Any, path: Path) -> None:
    """Apply a schema/seed file to the already-selected isolated schema.

    ``CREATE DATABASE`` and ``USE`` statements are dropped: the connection is
    opened directly on the isolated schema, so the shared names in the repo
    files can never redirect writes at ``edu_dw``/``payment_db``.
    """
    lines = [
        line
        for line in path.read_text(encoding="utf-8").splitlines()
        if not line.lstrip().startswith("--")
    ]
    for chunk in "\n".join(lines).split(";"):
        statement = chunk.strip()
        if not statement:
            continue
        upper = statement.upper()
        if upper.startswith("CREATE DATABASE") or upper.startswith("USE "):
            continue
        with connection.cursor() as cursor:
            cursor.execute(statement)


def _reset_warehouse(settings: Settings) -> None:
    connection = _connect(settings, TARGET_DB)
    try:
        with connection.cursor() as cursor:
            cursor.execute("SET FOREIGN_KEY_CHECKS = 0")
            for table in _TABLES:
                cursor.execute(f"TRUNCATE TABLE {table}")
            cursor.execute("SET FOREIGN_KEY_CHECKS = 1")
    finally:
        connection.close()


@pytest.fixture(scope="module")
def isolated_settings(
    settings: Settings, tmp_path_factory: pytest.TempPathFactory
) -> Settings:
    missing = [
        name for name in (TARGET_DB, SOURCE_DB) if not _schema_exists(settings, name)
    ]
    if missing:
        pytest.skip(_SETUP_HINT)

    warehouse = _connect(settings, TARGET_DB)
    try:
        _apply_script(warehouse, PROJECT_ROOT / "sql" / "warehouse" / "01_schema.sql")
        _apply_script(
            warehouse,
            PROJECT_ROOT
            / "sql"
            / "warehouse"
            / "03_batch_precision_and_reject_dedup.sql",
        )
    finally:
        warehouse.close()

    source = _connect(settings, SOURCE_DB)
    try:
        _apply_script(source, PROJECT_ROOT / "sql" / "source" / "01_schema.sql")
        _apply_script(source, PROJECT_ROOT / "sql" / "source" / "02_seed.sql")
    finally:
        source.close()

    return replace(
        settings,
        db=replace(settings.db, source_db=SOURCE_DB, target_db=TARGET_DB),
        paths=replace(
            settings.paths,
            artifacts_dir=tmp_path_factory.mktemp("lockretry-artifacts"),
        ),
        run_lock_timeout=LOCK_TIMEOUT_SECONDS,
        # Advisory locks are server-wide; a distinct name keeps this suite from
        # colliding with another worktree's pipeline on the same MySQL server.
        run_lock_name="etl_pipeline_run_lockretry",
        retry_attempts=RETRY_ATTEMPTS,
        retry_base_delay=0.0,
        retry_max_delay=0.0,
    )


@pytest.fixture
def clean_warehouse(isolated_settings: Settings):
    # Reset before each test; leave the last run's staging/dim/fact rows so
    # read-only trace tests later in the session still have history to find.
    _reset_warehouse(isolated_settings)
    yield isolated_settings


def _batch_rows(settings: Settings) -> list[dict[str, Any]]:
    with open_connection(settings, TARGET_DB) as connection:
        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT batch_id, status, error_message FROM etl_batch "
                "ORDER BY started_at, batch_id"
            )
            return [dict(row) for row in cursor.fetchall()]


def _count(settings: Settings, table: str, batch_id: str | None = None) -> int:
    sql = f"SELECT COUNT(*) AS n FROM {table}"
    params: tuple[Any, ...] = ()
    if batch_id is not None:
        sql += " WHERE etl_batch_id = %s"
        params = (batch_id,)
    with open_connection(settings, TARGET_DB) as connection:
        with connection.cursor() as cursor:
            cursor.execute(sql, params)
            return int(cursor.fetchone()["n"])


# ---------------------------------------------------------------------------
# Retry unit tests (no DB)
# ---------------------------------------------------------------------------


def test_only_the_four_transient_errnos_are_classified() -> None:
    assert TRANSIENT_DB_ERRNOS == {1205, 1213, 2006, 2013}
    for errno in TRANSIENT_DB_ERRNOS:
        assert is_transient_db_error(pymysql.OperationalError(errno, "transient"))

    assert not is_transient_db_error(pymysql.IntegrityError(1062, "duplicate"))
    assert not is_transient_db_error(ValueError("not a db error"))
    # ETL layers wrap the driver error; classification must look through it.
    wrapped = LoadError("wrapper")
    wrapped.__cause__ = pymysql.OperationalError(2013, "lost connection")
    assert is_transient_db_error(wrapped)


def test_retry_backoff_is_exponential_and_jittered() -> None:
    sleeps: list[float] = []

    def always_transient() -> None:
        raise pymysql.OperationalError(1213, "deadlock")

    with pytest.raises(RetryExhaustedError) as caught:
        retry_transient(
            always_transient,
            label="unit",
            attempts=3,
            base_delay=1.0,
            max_delay=10.0,
            jitter=lambda: 0.0,
            sleep=sleeps.append,
        )

    assert caught.value.code == TRANSIENT_DB_RETRY_EXHAUSTED
    assert caught.value.attempts == 3
    # Equal jitter with jitter=0 -> cap/2: 0.5 then 1.0 (exponential).
    assert sleeps == [0.5, 1.0]


def test_config_exposes_lock_and_retry_settings() -> None:
    settings = load_settings(PROJECT_ROOT / "config" / "etl.yaml")
    assert settings.run_lock_name == "etl_pipeline_run"
    assert settings.run_lock_timeout == 10
    assert settings.retry_attempts == 3
    assert settings.retry_base_delay == 0.2
    assert settings.retry_max_delay == 5.0


def test_non_transient_error_is_not_retried() -> None:
    calls: list[int] = []
    sleeps: list[float] = []

    def duplicate() -> None:
        calls.append(1)
        raise pymysql.IntegrityError(1062, "duplicate")

    with pytest.raises(pymysql.IntegrityError):
        retry_transient(
            duplicate,
            label="unit",
            attempts=5,
            base_delay=0.0,
            max_delay=0.0,
            sleep=sleeps.append,
        )

    assert len(calls) == 1
    assert sleeps == []


# ---------------------------------------------------------------------------
# DB-backed behaviour: exclusivity
# ---------------------------------------------------------------------------


@pytest.mark.integration
def test_second_concurrent_run_is_refused_without_touching_data(
    clean_warehouse: Settings, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Two real concurrent runs: one succeeds, the refused one only audits."""
    settings = clean_warehouse
    original_extract = pipeline.extract_students
    entered = threading.Event()
    release = threading.Event()
    calls: list[int] = []

    def blocking_extract(*args: Any, **kwargs: Any) -> Any:
        calls.append(1)
        if len(calls) == 1:
            entered.set()
            assert release.wait(10), "test did not release the first run"
        return original_extract(*args, **kwargs)

    monkeypatch.setattr(pipeline, "extract_students", blocking_extract)

    outcome: dict[str, int] = {}

    def first_run() -> None:
        outcome["first"] = pipeline.run(settings=settings)

    thread = threading.Thread(target=first_run, name="etl-run-one")
    thread.start()
    try:
        assert entered.wait(10), "first run never reached extraction"
        # The first run holds the advisory lock on its dedicated connection.
        assert lock_is_free(settings) is False

        outcome["second"] = pipeline.run(settings=settings)
    finally:
        release.set()
        thread.join(timeout=30)

    assert not thread.is_alive(), "first run did not finish"
    assert outcome == {"first": 0, "second": 1}

    rows = _batch_rows(settings)
    assert len(rows) == 2, rows
    statuses = sorted(row["status"] for row in rows)
    assert statuses == ["FAILED", "SUCCESS"], rows

    refused = next(row for row in rows if row["status"] == "FAILED")
    assert (refused["error_message"] or "").startswith(RUN_LOCK_UNAVAILABLE)

    successful = next(row for row in rows if row["status"] == "SUCCESS")
    assert _count(settings, "dim_sinh_vien", successful["batch_id"]) > 0
    assert _count(settings, "fact_thanh_toan", successful["batch_id"]) > 0
    # The refused run wrote no dim/fact rows at all.
    assert _count(settings, "dim_sinh_vien", refused["batch_id"]) == 0
    assert _count(settings, "fact_thanh_toan", refused["batch_id"]) == 0
    assert lock_is_free(settings) is True


@pytest.mark.integration
def test_lock_is_released_after_an_unexpected_crash(
    clean_warehouse: Settings, monkeypatch: pytest.MonkeyPatch
) -> None:
    settings = clean_warehouse

    def boom(*args: Any, **kwargs: Any) -> None:
        raise RuntimeError("simulated crash inside the pipeline")

    with monkeypatch.context() as patch:
        patch.setattr(pipeline, "load_payments", boom)
        assert pipeline.run(settings=settings) == 1

    rows = _batch_rows(settings)
    assert len(rows) == 1
    assert rows[0]["status"] == "FAILED"
    assert "simulated crash" in (rows[0]["error_message"] or "")
    assert lock_is_free(settings) is True

    # The lock is reusable: a later run acquires it normally and succeeds.
    assert pipeline.run(settings=settings) == 0
    assert lock_is_free(settings) is True


@pytest.mark.integration
def test_run_lock_can_be_acquired_after_release(clean_warehouse: Settings) -> None:
    first = RunLock(clean_warehouse).acquire()
    try:
        assert lock_is_free(clean_warehouse) is False
    finally:
        first.release()

    assert lock_is_free(clean_warehouse) is True
    second = RunLock(clean_warehouse).acquire()
    second.release()


# ---------------------------------------------------------------------------
# DB-backed behaviour: transient retry
# ---------------------------------------------------------------------------


@pytest.mark.integration
def test_non_transient_db_error_is_not_retried(
    clean_warehouse: Settings, monkeypatch: pytest.MonkeyPatch
) -> None:
    settings = clean_warehouse
    calls: list[int] = []

    def duplicate_key(*args: Any, **kwargs: Any) -> None:
        calls.append(1)
        raise pymysql.IntegrityError(1062, "Duplicate entry")

    monkeypatch.setattr(pipeline, "load_payments", duplicate_key)

    assert pipeline.run(settings=settings) == 1
    assert len(calls) == 1

    rows = _batch_rows(settings)
    assert len(rows) == 1
    assert rows[0]["status"] == "FAILED"
    message = rows[0]["error_message"] or ""
    assert not message.startswith(TRANSIENT_DB_RETRY_EXHAUSTED)
    assert "Duplicate entry" in message
    assert _count(settings, "dim_sinh_vien") == 0
    assert _count(settings, "fact_thanh_toan") == 0


@pytest.mark.integration
def test_exhausted_retries_leave_batch_failed_without_partial_rows(
    clean_warehouse: Settings, monkeypatch: pytest.MonkeyPatch
) -> None:
    settings = clean_warehouse
    calls: list[int] = []

    def always_locked(*args: Any, **kwargs: Any) -> None:
        calls.append(1)
        raise pymysql.OperationalError(1205, "Lock wait timeout exceeded")

    monkeypatch.setattr(pipeline, "load_payments", always_locked)

    dim_before = _count(settings, "dim_sinh_vien")
    fact_before = _count(settings, "fact_thanh_toan")
    assert pipeline.run(settings=settings) == 1
    assert len(calls) == RETRY_ATTEMPTS

    rows = _batch_rows(settings)
    assert len(rows) == 1
    assert rows[0]["status"] == "FAILED"
    assert (rows[0]["error_message"] or "").startswith(TRANSIENT_DB_RETRY_EXHAUSTED)

    # The dim/fact transaction rolled back on every attempt.
    assert _count(settings, "dim_sinh_vien") == dim_before
    assert _count(settings, "fact_thanh_toan") == fact_before
    assert _count(settings, "dim_sinh_vien", rows[0]["batch_id"]) == 0
    assert _count(settings, "fact_thanh_toan", rows[0]["batch_id"]) == 0


@pytest.mark.integration
def test_transient_deadlock_is_retried_and_run_succeeds(
    clean_warehouse: Settings, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Kept last: it leaves a successful run behind for the read-only trace tests."""
    settings = clean_warehouse
    original_payments = pipeline.load_payments
    calls: list[int] = []

    def flaky_payments(*args: Any, **kwargs: Any) -> Any:
        calls.append(1)
        if len(calls) == 1:
            raise pymysql.OperationalError(
                1213, "Deadlock found when trying to get lock"
            )
        return original_payments(*args, **kwargs)

    monkeypatch.setattr(pipeline, "load_payments", flaky_payments)

    assert pipeline.run(settings=settings) == 0
    assert len(calls) == 2

    rows = _batch_rows(settings)
    assert len(rows) == 1
    assert rows[0]["status"] == "SUCCESS"
    assert _count(settings, "dim_sinh_vien") > 0
    assert _count(settings, "fact_thanh_toan") > 0
