"""SCD Type 2 tests for ``dim_sinh_vien`` and as-of payment resolution.

Every test creates its own ``edu_dw_scd2_*`` and ``payment_db_scd2_*`` schemas
from the repository DDL and drops them afterwards, so the shared ``edu_dw`` /
``payment_db`` databases are never read or written.

Set ``MYSQL_ADMIN_USER`` / ``MYSQL_ROOT_PASSWORD`` when the local MySQL does
not use the docker-compose defaults; the fixtures need DDL privileges.
"""

from __future__ import annotations

import os
import uuid
from collections.abc import Iterator
from dataclasses import dataclass, replace
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any

import pymysql
import pytest
from pymysql.cursors import DictCursor

from etl.batch import create_batch
from etl.config import PROJECT_ROOT, Settings, load_settings
from etl.db import target_connection
from etl.load import load_payments, load_students
from etl.models import LoadStats, PaymentCanonical, StudentCanonical

pytestmark = [pytest.mark.db]

BASE_TIME = datetime(2025, 1, 1, 8, 0, 0)
CHANGE_TIME = datetime(2025, 2, 1, 0, 0, 0)

# The pre-SCD2 table, kept verbatim so the migration test starts from a real
# SCD1 warehouse rather than a synthetic approximation.
SCD1_DIM_DDL = """
CREATE TABLE dim_sinh_vien (
  student_sk BIGINT NOT NULL AUTO_INCREMENT,
  ma_sv VARCHAR(10) NOT NULL,
  ho_ten VARCHAR(100) NOT NULL,
  ngay_sinh DATE NOT NULL,
  email VARCHAR(100) NULL,
  lop VARCHAR(20) NULL,
  khoa VARCHAR(100) NULL,
  source_updated_at DATETIME NULL,
  etl_batch_id CHAR(36) NOT NULL,
  updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (student_sk),
  UNIQUE KEY uq_dim_sv_ma_sv (ma_sv),
  KEY idx_dim_sv_source_updated (source_updated_at)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
"""


def _admin_credentials() -> tuple[str, str]:
    return (
        os.getenv("MYSQL_ADMIN_USER", "root"),
        os.getenv("MYSQL_ROOT_PASSWORD", "root_password"),
    )


def _admin_connection(settings: Settings) -> pymysql.connections.Connection:
    user, password = _admin_credentials()
    return pymysql.connect(
        host=settings.db.host,
        port=settings.db.port,
        user=user,
        password=password,
        charset="utf8mb4",
        cursorclass=DictCursor,
        autocommit=True,
        connect_timeout=5,
    )


def _split_statements(text: str) -> list[str]:
    body = "\n".join(
        line for line in text.splitlines() if not line.strip().startswith("--")
    )
    return [statement.strip() for statement in body.split(";") if statement.strip()]


def _apply_sql(
    connection: pymysql.connections.Connection,
    path: Path,
    replacements: dict[str, str],
) -> None:
    text = path.read_text(encoding="utf-8")
    for old, new in replacements.items():
        text = text.replace(old, new)
    with connection.cursor() as cursor:
        for statement in _split_statements(text):
            cursor.execute(statement)


def _apply_text(connection: pymysql.connections.Connection, text: str) -> None:
    with connection.cursor() as cursor:
        for statement in _split_statements(text):
            cursor.execute(statement)


@dataclass
class Scd2Env:
    settings: Settings
    admin: pymysql.connections.Connection
    target_db: str
    source_db: str


@pytest.fixture()
def scd2_env(tmp_path: Path) -> Iterator[Scd2Env]:
    base = load_settings(PROJECT_ROOT / "config" / "etl.yaml")
    suffix = uuid.uuid4().hex[:10]
    target_db = f"edu_dw_scd2_{suffix}"
    source_db = f"payment_db_scd2_{suffix}"
    admin_user, admin_password = _admin_credentials()

    try:
        admin = _admin_connection(base)
    except pymysql.MySQLError as exc:
        pytest.skip(f"MySQL admin connection unavailable: {exc}")

    try:
        with admin.cursor() as cursor:
            cursor.execute(f"DROP DATABASE IF EXISTS `{target_db}`")
            cursor.execute(f"DROP DATABASE IF EXISTS `{source_db}`")

        _apply_sql(
            admin,
            PROJECT_ROOT / "sql" / "warehouse" / "01_schema.sql",
            {"edu_dw": target_db},
        )
        _apply_sql(
            admin,
            PROJECT_ROOT / "sql" / "source" / "01_schema.sql",
            {"payment_db": source_db},
        )

        settings = replace(
            base,
            db=replace(
                base.db,
                user=admin_user,
                password=admin_password,
                source_db=source_db,
                target_db=target_db,
            ),
            paths=replace(
                base.paths,
                artifacts_dir=tmp_path / "artifacts",
            ),
        )
        yield Scd2Env(
            settings=settings,
            admin=admin,
            target_db=target_db,
            source_db=source_db,
        )
    finally:
        try:
            with admin.cursor() as cursor:
                cursor.execute(f"DROP DATABASE IF EXISTS `{target_db}`")
                cursor.execute(f"DROP DATABASE IF EXISTS `{source_db}`")
        finally:
            admin.close()


def _student(
    ma_sv: str,
    *,
    updated: datetime | None = BASE_TIME,
    email: str | None = "old@example.edu.vn",
    ho_ten: str = "Nguyễn Văn An",
) -> StudentCanonical:
    return StudentCanonical(
        ma_sv=ma_sv,
        ho_ten=ho_ten,
        ngay_sinh=date(2004, 3, 15),
        email=email,
        lop="CNTT01",
        khoa="CNTT",
        source_updated_at=updated,
    )


def _payment(
    ma_giao_dich: str,
    ma_sv: str,
    paid_on: date,
    *,
    updated: datetime = BASE_TIME,
) -> PaymentCanonical:
    return PaymentCanonical(
        ma_giao_dich=ma_giao_dich,
        ma_sv=ma_sv,
        so_tien=1_500_000,
        ngay_thanh_toan=paid_on,
        hoc_ky="2025-HK1",
        trang_thai="SUCCESS",
        source_updated_at=updated,
    )


def _batch(settings: Settings) -> str:
    batch_id = str(uuid.uuid4())
    create_batch(batch_id, settings=settings)
    return batch_id


def _versions(settings: Settings, ma_sv: str) -> list[dict[str, Any]]:
    with target_connection(settings) as connection:
        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT student_sk, ma_sv, ho_ten, email, source_updated_at, "
                "valid_from, valid_to, is_current, version "
                "FROM dim_sinh_vien WHERE ma_sv = %s "
                "ORDER BY version, student_sk",
                (ma_sv,),
            )
            return list(cursor.fetchall())


def _stale_count(settings: Settings, batch_id: str) -> int:
    with target_connection(settings) as connection:
        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT COUNT(*) AS n FROM etl_reject "
                "WHERE batch_id = %s AND rule_code = 'STALE_RECORD'",
                (batch_id,),
            )
            return int(cursor.fetchone()["n"])


def _fact_student_sk(settings: Settings, ma_giao_dich: str) -> int:
    with target_connection(settings) as connection:
        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT student_sk FROM fact_thanh_toan "
                "WHERE ma_giao_dich = %s",
                (ma_giao_dich,),
            )
            row = cursor.fetchone()
    assert row is not None
    return int(row["student_sk"])


def test_initial_insert_creates_open_version_one(scd2_env: Scd2Env) -> None:
    settings = scd2_env.settings
    batch_id = _batch(settings)

    stats = load_students([_student("SV901")], batch_id, settings)

    assert stats == LoadStats(inserted=1, updated=0, skipped=0)
    versions = _versions(settings, "SV901")
    assert len(versions) == 1
    row = versions[0]
    assert row["version"] == 1
    assert row["is_current"] == 1
    assert row["valid_from"] == BASE_TIME
    assert row["valid_to"] is None
    assert row["source_updated_at"] == BASE_TIME


def test_attribute_change_closes_first_and_opens_second(
    scd2_env: Scd2Env,
) -> None:
    settings = scd2_env.settings
    first_batch = _batch(settings)
    load_students([_student("SV902")], first_batch, settings)

    second_batch = _batch(settings)
    stats = load_students(
        [_student("SV902", updated=CHANGE_TIME, email="new@example.edu.vn")],
        second_batch,
        settings,
    )

    assert stats == LoadStats(inserted=0, updated=1, skipped=0)
    versions = _versions(settings, "SV902")
    assert len(versions) == 2

    old, new = versions
    assert old["version"] == 1
    assert old["is_current"] == 0
    assert old["valid_from"] == BASE_TIME
    assert old["valid_to"] == CHANGE_TIME

    assert new["version"] == 2
    assert new["is_current"] == 1
    assert new["valid_from"] == CHANGE_TIME
    assert new["valid_to"] is None
    assert new["email"] == "new@example.edu.vn"
    assert old["student_sk"] != new["student_sk"]


def test_newer_timestamp_with_identical_attributes_does_not_version(
    scd2_env: Scd2Env,
) -> None:
    settings = scd2_env.settings
    load_students([_student("SV903")], _batch(settings), settings)

    batch_id = _batch(settings)
    stats = load_students(
        [_student("SV903", updated=BASE_TIME + timedelta(days=1))],
        batch_id,
        settings,
    )

    assert stats == LoadStats(inserted=0, updated=0, skipped=1)
    versions = _versions(settings, "SV903")
    assert len(versions) == 1
    assert versions[0]["version"] == 1
    assert versions[0]["valid_to"] is None
    # Not stale data: no STALE_RECORD for a no-op attribute comparison.
    assert _stale_count(settings, batch_id) == 0


@pytest.mark.parametrize(
    "incoming",
    [BASE_TIME, BASE_TIME - timedelta(days=1)],
    ids=["equal", "older"],
)
def test_stale_timestamp_is_skipped_and_counted(
    scd2_env: Scd2Env, incoming: datetime
) -> None:
    settings = scd2_env.settings
    load_students([_student("SV904")], _batch(settings), settings)

    batch_id = _batch(settings)
    stats = load_students(
        [_student("SV904", updated=incoming, email="stale@example.edu.vn")],
        batch_id,
        settings,
    )

    assert stats == LoadStats(inserted=0, updated=0, skipped=1)
    versions = _versions(settings, "SV904")
    assert len(versions) == 1
    assert versions[0]["email"] == "old@example.edu.vn"
    assert versions[0]["is_current"] == 1
    assert _stale_count(settings, batch_id) == 1


def test_replay_same_snapshot_creates_zero_versions(scd2_env: Scd2Env) -> None:
    settings = scd2_env.settings
    students = [_student("SV905"), _student("SV906")]

    first = load_students(students, _batch(settings), settings)
    assert first == LoadStats(inserted=2, updated=0, skipped=0)

    replay = load_students(students, _batch(settings), settings)
    assert replay == LoadStats(inserted=0, updated=0, skipped=2)

    for ma_sv in ("SV905", "SV906"):
        versions = _versions(settings, ma_sv)
        assert len(versions) == 1
        assert versions[0]["version"] == 1
        assert versions[0]["is_current"] == 1


def test_fact_resolves_version_valid_at_payment_date(scd2_env: Scd2Env) -> None:
    settings = scd2_env.settings
    load_students([_student("SV907")], _batch(settings), settings)
    v1_sk = _versions(settings, "SV907")[0]["student_sk"]

    # A payment before the change resolves version 1.
    load_payments(
        [_payment("GD907001", "SV907", date(2025, 1, 15))],
        _batch(settings),
        settings,
    )
    assert _fact_student_sk(settings, "GD907001") == v1_sk

    load_students(
        [_student("SV907", updated=CHANGE_TIME, email="new@example.edu.vn")],
        _batch(settings),
        settings,
    )
    versions = _versions(settings, "SV907")
    v2_sk = versions[1]["student_sk"]

    # Loaded after the change, but the payment date predates it -> version 1.
    load_payments(
        [_payment("GD907002", "SV907", date(2025, 1, 20))],
        _batch(settings),
        settings,
    )
    assert _fact_student_sk(settings, "GD907002") == v1_sk

    # On/after valid_from of version 2 -> version 2.
    load_payments(
        [_payment("GD907003", "SV907", date(2025, 2, 1))],
        _batch(settings),
        settings,
    )
    assert _fact_student_sk(settings, "GD907003") == v2_sk

    # Before the first version: deterministic fallback to the earliest one.
    load_payments(
        [_payment("GD907004", "SV907", date(2024, 12, 1))],
        _batch(settings),
        settings,
    )
    assert _fact_student_sk(settings, "GD907004") == v1_sk

    # Later than every closed version: the open row covers it.
    load_payments(
        [_payment("GD907005", "SV907", date(2026, 1, 1))],
        _batch(settings),
        settings,
    )
    assert _fact_student_sk(settings, "GD907005") == v2_sk


def test_exactly_one_open_version_per_business_key(scd2_env: Scd2Env) -> None:
    settings = scd2_env.settings
    load_students([_student("SV908")], _batch(settings), settings)
    for day in range(1, 4):
        load_students(
            [
                _student(
                    "SV908",
                    updated=BASE_TIME + timedelta(days=day),
                    email=f"v{day}@example.edu.vn",
                )
            ],
            _batch(settings),
            settings,
        )

    with target_connection(settings) as connection:
        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT ma_sv, COUNT(*) AS n FROM dim_sinh_vien "
                "WHERE is_current = 1 GROUP BY ma_sv"
            )
            open_rows = list(cursor.fetchall())

    assert len(open_rows) == 1
    assert open_rows[0]["ma_sv"] == "SV908"
    assert int(open_rows[0]["n"]) == 1

    versions = _versions(settings, "SV908")
    assert [row["version"] for row in versions] == [1, 2, 3, 4]
    assert [row["is_current"] for row in versions] == [0, 0, 0, 1]
    assert versions[-1]["valid_to"] is None


def test_migration_upgrades_scd1_table_without_losing_rows(
    scd2_env: Scd2Env,
) -> None:
    settings = scd2_env.settings
    migration_db = f"{scd2_env.target_db}_mig"

    try:
        with scd2_env.admin.cursor() as cursor:
            cursor.execute(f"DROP DATABASE IF EXISTS `{migration_db}`")
            cursor.execute(
                f"CREATE DATABASE `{migration_db}` "
                "CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci"
            )
            cursor.execute(f"USE `{migration_db}`")
        _apply_text(scd2_env.admin, SCD1_DIM_DDL)

        # The rest of the warehouse (fact FK, batch, rejects, staging).
        _apply_sql(
            scd2_env.admin,
            PROJECT_ROOT / "sql" / "warehouse" / "01_schema.sql",
            {"edu_dw": migration_db},
        )

        with scd2_env.admin.cursor() as cursor:
            cursor.execute(f"USE `{migration_db}`")
            cursor.execute(
                "INSERT INTO dim_sinh_vien "
                "(ma_sv, ho_ten, ngay_sinh, email, lop, khoa, "
                " source_updated_at, etl_batch_id) "
                "VALUES (%s, %s, %s, %s, %s, %s, %s, %s), "
                "       (%s, %s, %s, %s, %s, %s, %s, %s)",
                (
                    "SV911",
                    "Old One",
                    "2004-01-15",
                    "one@example.edu.vn",
                    "CNTT01",
                    "CNTT",
                    BASE_TIME,
                    "00000000-0000-4000-8000-000000000001",
                    "SV912",
                    "Old Two",
                    "2004-02-16",
                    None,
                    "CNTT02",
                    "CNTT",
                    None,
                    "00000000-0000-4000-8000-000000000001",
                ),
            )

        migration_path = PROJECT_ROOT / "sql" / "warehouse" / "02_scd2.sql"
        replacements = {"USE edu_dw;": f"USE `{migration_db}`;"}
        _apply_sql(scd2_env.admin, migration_path, replacements)
        # Idempotent: a second application must be a no-op.
        _apply_sql(scd2_env.admin, migration_path, replacements)

        with scd2_env.admin.cursor() as cursor:
            cursor.execute(f"USE `{migration_db}`")
            cursor.execute("SELECT COUNT(*) AS n FROM dim_sinh_vien")
            assert int(cursor.fetchone()["n"]) == 2

            cursor.execute(
                "SELECT COLUMN_NAME FROM information_schema.COLUMNS "
                "WHERE TABLE_SCHEMA = %s AND TABLE_NAME = 'dim_sinh_vien'",
                (migration_db,),
            )
            columns = {row["COLUMN_NAME"] for row in cursor.fetchall()}
            assert {"valid_from", "valid_to", "is_current", "version"} <= columns

            cursor.execute(
                "SELECT ma_sv, source_updated_at, valid_from, valid_to, "
                "is_current, version FROM dim_sinh_vien ORDER BY ma_sv"
            )
            rows = list(cursor.fetchall())

            cursor.execute(
                "SELECT INDEX_NAME FROM information_schema.STATISTICS "
                "WHERE TABLE_SCHEMA = %s AND TABLE_NAME = 'dim_sinh_vien'",
                (migration_db,),
            )
            indexes = {row["INDEX_NAME"] for row in cursor.fetchall()}

        assert len(rows) == 2
        assert rows[0]["ma_sv"] == "SV911"
        assert rows[0]["valid_from"] == BASE_TIME
        assert rows[0]["valid_to"] is None
        assert int(rows[0]["is_current"]) == 1
        assert int(rows[0]["version"]) == 1

        assert rows[1]["ma_sv"] == "SV912"
        assert rows[1]["valid_from"] is not None
        assert rows[1]["source_updated_at"] is None
        assert int(rows[1]["version"]) == 1

        assert "uq_dim_sv_ma_sv" not in indexes
        assert "uq_dim_sv_ma_sv_version" in indexes
        assert "idx_dim_sv_ma_sv_current" in indexes

        # The migrated schema accepts the SCD2 load path: changing SV911
        # creates version 2 and closes version 1 without losing the old row.
        migrated_settings = replace(
            settings,
            db=replace(settings.db, target_db=migration_db),
        )
        load_students(
            [_student("SV911", updated=CHANGE_TIME, email="new@example.edu.vn")],
            _batch(migrated_settings),
            migrated_settings,
        )
        versions = _versions(migrated_settings, "SV911")
        assert [row["version"] for row in versions] == [1, 2]
        assert versions[0]["valid_to"] == CHANGE_TIME
        assert versions[1]["is_current"] == 1
    finally:
        with scd2_env.admin.cursor() as cursor:
            cursor.execute(f"DROP DATABASE IF EXISTS `{migration_db}`")
