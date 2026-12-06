"""Fixtures for an exclusively owned test MySQL instance.

DB tests require explicit operator ownership, a session advisory lock and full
row restoration of source, warehouse, staging, audit and watermark state.
Never point these fixtures at a shared demo or application database.
"""

from __future__ import annotations

import os
import uuid
from collections.abc import Iterator, Sequence
from dataclasses import dataclass, field
from typing import Any

import pymysql
import pytest

from etl.batch import create_batch
from etl.config import PROJECT_ROOT, Settings, load_settings
from etl.db import target_connection
from etl.errors import ConfigError
from tests.db_isolation import preserve_database


@pytest.hookimpl(tryfirst=True)
def pytest_collection_modifyitems(items):
    """Normalize legacy db markers before pytest's -m selection runs."""
    for item in items:
        if item.get_closest_marker("db") and not item.get_closest_marker("integration"):
            item.add_marker(pytest.mark.integration)


@pytest.fixture(autouse=True)
def pure_database_tripwire(request: pytest.FixtureRequest, monkeypatch):
    """An unmarked test must never open MySQL, including imported aliases."""
    if request.node.get_closest_marker("integration") or request.node.get_closest_marker("db"):
        return

    def forbidden_connect(*args, **kwargs):
        pytest.fail("Unmarked test attempted MySQL connection; mark it integration")

    monkeypatch.setattr(pymysql.connections.Connection, "connect", forbidden_connect)


@pytest.fixture(scope="session")
def exclusive_test_database():
    """Require explicit ownership and exclude concurrent pytest processes."""
    if os.environ.get("ETL_TEST_ISOLATED") != "1":
        pytest.fail(
            "Integration tests restore both configured schemas. Provision a dedicated "
            "test MySQL instance and set ETL_TEST_ISOLATED=1; never use the demo DB."
        )
    configured = load_settings()
    with target_connection(configured, autocommit=True) as connection:
        with connection.cursor() as cursor:
            cursor.execute("SELECT GET_LOCK('thhtck.pytest.isolation', 0) AS acquired")
            if cursor.fetchone()["acquired"] != 1:
                pytest.fail("Another pytest process owns the test database")
        try:
            yield
        finally:
            with connection.cursor() as cursor:
                cursor.execute("SELECT RELEASE_LOCK('thhtck.pytest.isolation')")


@pytest.fixture(autouse=True)
def isolated_database_state(request: pytest.FixtureRequest):
    """Every DB test owns a restorable fixture, including legacy helpers."""
    if not (request.node.get_closest_marker("integration") or request.node.get_closest_marker("db")):
        yield None
        return
    request.getfixturevalue("exclusive_test_database")
    configured = request.getfixturevalue("settings")
    with preserve_database(configured) as before:
        yield before

DB_UNAVAILABLE_REASON = (
    "MySQL is not reachable at the configured host/port. "
    "Start it with `docker compose up -d --wait` and rerun the tests."
)


@pytest.fixture(scope="session")
def settings() -> Settings:
    return load_settings()


@pytest.fixture(scope="session")
def database(settings: Settings) -> None:
    """Skip DB-backed tests with a clear reason when MySQL is down."""
    try:
        with target_connection(settings) as connection:
            with connection.cursor() as cursor:
                cursor.execute("SELECT 1")
                cursor.fetchone()
    except (ConfigError, pymysql.MySQLError) as exc:
        pytest.skip(f"{DB_UNAVAILABLE_REASON} ({exc})")


def _placeholders(values: Sequence[Any]) -> str:
    return ", ".join(["%s"] * len(values))


@dataclass
class Cleanup:
    """Track the rows created by one test and delete only those rows."""

    settings: Settings
    batch_ids: list[str] = field(default_factory=list)
    student_ids: set[str] = field(default_factory=set)
    payment_ids: set[str] = field(default_factory=set)

    def track_batch(self, batch_id: str) -> str:
        self.batch_ids.append(batch_id)
        return batch_id

    def track_students(self, *ma_sv: str) -> None:
        self.student_ids.update(ma_sv)

    def track_payments(self, *ma_giao_dich: str) -> None:
        self.payment_ids.update(ma_giao_dich)

    def purge(self) -> None:
        """Delete the tracked rows, child tables first (FK order)."""
        with target_connection(self.settings) as connection:
            with connection.cursor() as cursor:
                if self.payment_ids:
                    cursor.execute(
                        "DELETE FROM fact_thanh_toan "
                        f"WHERE ma_giao_dich IN ({_placeholders(self.payment_ids)})",
                        tuple(self.payment_ids),
                    )
                if self.student_ids:
                    cursor.execute(
                        "DELETE FROM fact_thanh_toan WHERE student_sk IN "
                        "(SELECT student_sk FROM dim_sinh_vien "
                        f"WHERE ma_sv IN ({_placeholders(self.student_ids)}))",
                        tuple(self.student_ids),
                    )
                    cursor.execute(
                        "DELETE FROM dim_sinh_vien "
                        f"WHERE ma_sv IN ({_placeholders(self.student_ids)})",
                        tuple(self.student_ids),
                    )
                if self.batch_ids:
                    cursor.execute(
                        "DELETE FROM etl_reject "
                        f"WHERE batch_id IN ({_placeholders(self.batch_ids)})",
                        tuple(self.batch_ids),
                    )
                    cursor.execute(
                        "DELETE FROM etl_batch "
                        f"WHERE batch_id IN ({_placeholders(self.batch_ids)})",
                        tuple(self.batch_ids),
                    )
            connection.commit()


@pytest.fixture
def cleanup(settings: Settings, database: None) -> Iterator[Cleanup]:
    state = Cleanup(settings=settings)
    yield state
    state.purge()


@pytest.fixture
def make_batch(settings: Settings, cleanup: Cleanup):
    """Create a real etl_batch row (rejects need the FK) and track it."""

    def _make(run_mode: str = "FULL") -> str:
        batch_id = str(uuid.uuid4())
        create_batch(batch_id, run_mode=run_mode, settings=settings)
        cleanup.track_batch(batch_id)
        return batch_id

    return _make
