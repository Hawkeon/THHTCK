"""Tests for ``python -m etl doctor`` (etl.doctor).

DB-backed tests run against isolated schemas (``edu_dw_doctor`` and
``payment_db_doctor``) created by the fixture and dropped afterwards. They
never read or write the shared ``edu_dw`` / ``payment_db`` schemas. When the
MySQL instance from docker-compose.yml is unreachable those tests skip with a
clear reason, exactly like the other integration tests.
"""

from __future__ import annotations

import json
import os
import stat
from dataclasses import dataclass, replace
from pathlib import Path

import pymysql
import pytest
import yaml
from pymysql.cursors import DictCursor

import etl.doctor as doctor_module
from etl.config import PROJECT_ROOT, Settings, load_settings
from etl.doctor import (
    CHECK_NAMES,
    check_artifacts,
    check_disk,
    check_grants,
    check_schemas,
    check_settings,
    check_tables,
    render_json,
    render_text,
    run_doctor,
    server_version_supported,
)
from etl.errors import ConfigError

DOCTOR_TARGET = "edu_dw_doctor"
DOCTOR_SOURCE = "payment_db_doctor"
# Test-only credentials matching the docker-compose defaults. The limited
# account is created and dropped by the fixture; neither is a real secret.
ROOT_PASSWORD = os.getenv("MYSQL_ROOT_PASSWORD", "root_password")
LIMITED_PASSWORD = "doctor_limited_pw"


@dataclass
class DoctorEnv:
    settings: Settings
    root: pymysql.connections.Connection
    base: Settings


def _connect(base: Settings, user: str, password: str):
    return pymysql.connect(
        host=base.db.host,
        port=base.db.port,
        user=user,
        password=password,
        charset="utf8mb4",
        cursorclass=DictCursor,
        autocommit=True,
        connect_timeout=5,
    )


def _root_connection(base: Settings):
    candidates = [("root", ROOT_PASSWORD)]
    if base.db.user.lower() == "root":
        candidates.insert(0, (base.db.user, base.db.password))
    for user, password in candidates:
        try:
            return _connect(base, user, password)
        except pymysql.MySQLError:
            continue
    return None


def _apply_sql(connection, script: str) -> None:
    without_comments = "\n".join(
        line
        for line in script.splitlines()
        if not line.strip().startswith("--")
    )
    with connection.cursor() as cursor:
        for statement in without_comments.split(";"):
            if statement.strip():
                cursor.execute(statement)


def _grantee(connection) -> tuple[str, str]:
    with connection.cursor() as cursor:
        cursor.execute("SELECT CURRENT_USER() AS cu")
        current = cursor.fetchone()["cu"]
    user, _, host = current.partition("@")
    return user, host or "%"


def _quote_grantee(user: str, host: str) -> str:
    if "'" in user or "'" in host or "\\" in user or "\\" in host:
        raise ValueError(f"unsafe MySQL account name: {user}@{host}")
    return f"'{user}'@'{host}'"


def _recreate_schemas(root, base: Settings) -> None:
    # Grant to the *configured* pipeline user (not the root login used to
    # create the schemas) so the grants check sees realistic privileges.
    _, host = _grantee(root)
    grantee = _quote_grantee(base.db.user, host)
    warehouse = (PROJECT_ROOT / "sql" / "warehouse" / "01_schema.sql").read_text(
        encoding="utf-8"
    )
    source = (PROJECT_ROOT / "sql" / "source" / "01_schema.sql").read_text(
        encoding="utf-8"
    )
    with root.cursor() as cursor:
        cursor.execute(f"DROP DATABASE IF EXISTS `{DOCTOR_TARGET}`")
        cursor.execute(f"DROP DATABASE IF EXISTS `{DOCTOR_SOURCE}`")
    _apply_sql(root, warehouse.replace("edu_dw", DOCTOR_TARGET))
    _apply_sql(root, source.replace("payment_db", DOCTOR_SOURCE))
    with root.cursor() as cursor:
        cursor.execute(f"GRANT ALL PRIVILEGES ON `{DOCTOR_TARGET}`.* TO {grantee}")
        cursor.execute(f"GRANT ALL PRIVILEGES ON `{DOCTOR_SOURCE}`.* TO {grantee}")


def _drop_schemas(root) -> None:
    with root.cursor() as cursor:
        cursor.execute(f"DROP DATABASE IF EXISTS `{DOCTOR_TARGET}`")
        cursor.execute(f"DROP DATABASE IF EXISTS `{DOCTOR_SOURCE}`")


@pytest.fixture
def doctor_env(tmp_path: Path):
    try:
        base = load_settings(PROJECT_ROOT / "config" / "etl.yaml")
    except ConfigError as exc:
        pytest.skip(f"Cannot load config/etl.yaml: {exc}")

    root = _root_connection(base)
    if root is None:
        pytest.skip(
            "MySQL root access is required to create the isolated doctor "
            "schemas; start docker compose and set MYSQL_ROOT_PASSWORD if needed"
        )

    _recreate_schemas(root, base)
    settings = replace(
        base,
        db=replace(base.db, source_db=DOCTOR_SOURCE, target_db=DOCTOR_TARGET),
        paths=replace(base.paths, artifacts_dir=tmp_path / "artifacts"),
    )
    try:
        yield DoctorEnv(settings=settings, root=root, base=base)
    finally:
        _drop_schemas(root)
        root.close()


@pytest.fixture
def limited_user_env(doctor_env: DoctorEnv):
    name = "doctor_limited"
    grantee = _quote_grantee(name, "%")
    with doctor_env.root.cursor() as cursor:
        cursor.execute(f"DROP USER IF EXISTS {grantee}")
        cursor.execute(f"CREATE USER {grantee} IDENTIFIED BY '{LIMITED_PASSWORD}'")
        cursor.execute(
            f"GRANT SELECT ON `{DOCTOR_SOURCE}`.* TO {grantee}"
        )
        cursor.execute(
            f"GRANT SELECT ON `{DOCTOR_TARGET}`.* TO {grantee}"
        )
    settings = replace(
        doctor_env.settings,
        db=replace(doctor_env.settings.db, user=name, password=LIMITED_PASSWORD),
    )
    try:
        yield settings
    finally:
        with doctor_env.root.cursor() as cursor:
            cursor.execute(f"DROP USER IF EXISTS {grantee}")


def _check(report, name: str):
    return next(check for check in report.checks if check.name == name)


# ---------------------------------------------------------------------------
# Checks that need no database
# ---------------------------------------------------------------------------


def test_settings_passes_on_loaded_config():
    result = check_settings(load_settings(PROJECT_ROOT / "config" / "etl.yaml"))
    assert result.ok, result.cause


def test_settings_fails_for_missing_value_without_leaking_secret():
    base = load_settings(PROJECT_ROOT / "config" / "etl.yaml")
    secret = "sup3rSecretValue"
    broken = replace(
        base, db=replace(base.db, user="", password=secret)
    )

    result = check_settings(broken)
    assert not result.ok
    assert "MYSQL_USER" in result.cause
    assert secret not in result.cause
    assert secret not in result.fix

    report = run_doctor(settings=broken)
    assert report.exit_code == 1
    assert secret not in render_json(report)
    assert secret not in render_text(report)
    assert all(check.name in CHECK_NAMES for check in report.checks)


def test_settings_fails_for_invalid_port():
    base = load_settings(PROJECT_ROOT / "config" / "etl.yaml")
    broken = replace(base, db=replace(base.db, port=70000))
    result = check_settings(broken)
    assert not result.ok
    assert "70000" in result.cause


def test_missing_config_file_reports_settings_failure(tmp_path: Path):
    report = run_doctor(config_path=tmp_path / "missing.yaml")
    assert report.exit_code == 1
    assert [check.name for check in report.checks] == list(CHECK_NAMES)
    settings_check = _check(report, "settings")
    assert not settings_check.ok
    assert "Cannot load settings" in settings_check.cause
    assert all(not check.ok for check in report.checks)


def test_disk_passes_above_threshold(tmp_path: Path):
    base = load_settings(PROJECT_ROOT / "config" / "etl.yaml")
    settings = replace(
        base, paths=replace(base.paths, artifacts_dir=tmp_path / "artifacts")
    )
    assert check_disk(settings, min_free_mb=0).ok


def test_disk_fails_below_threshold(tmp_path: Path):
    base = load_settings(PROJECT_ROOT / "config" / "etl.yaml")
    settings = replace(
        base, paths=replace(base.paths, artifacts_dir=tmp_path / "artifacts")
    )
    result = check_disk(settings, min_free_mb=10**9)
    assert not result.ok
    assert "free" in result.cause
    assert "need 1000000000 MB" in result.cause
    assert "--min-free-mb" in result.fix


def test_disk_uses_configured_threshold(tmp_path: Path):
    base = load_settings(PROJECT_ROOT / "config" / "etl.yaml")
    settings = replace(
        base,
        paths=replace(base.paths, artifacts_dir=tmp_path / "artifacts"),
        doctor_min_free_disk_mb=10**9,
    )
    result = check_disk(settings)
    assert not result.ok
    assert "1000000000 MB" in result.cause


def test_artifacts_passes_and_creates_missing_directory(tmp_path: Path):
    base = load_settings(PROJECT_ROOT / "config" / "etl.yaml")
    artifacts = tmp_path / "nested" / "artifacts"
    settings = replace(base, paths=replace(base.paths, artifacts_dir=artifacts))

    result = check_artifacts(settings)
    assert result.ok, result.cause
    assert artifacts.is_dir()


def test_artifacts_fails_when_path_is_a_file(tmp_path: Path):
    base = load_settings(PROJECT_ROOT / "config" / "etl.yaml")
    blocked = tmp_path / "artifacts"
    blocked.write_text("not a directory", encoding="utf-8")
    settings = replace(base, paths=replace(base.paths, artifacts_dir=blocked))

    result = check_artifacts(settings)
    assert not result.ok
    assert "Cannot create artifacts directory" in result.cause
    assert result.fix


def test_artifacts_fails_when_write_denied(tmp_path: Path, monkeypatch):
    base = load_settings(PROJECT_ROOT / "config" / "etl.yaml")
    settings = replace(
        base, paths=replace(base.paths, artifacts_dir=tmp_path / "artifacts")
    )

    def deny(*args, **kwargs):
        raise PermissionError(13, "Permission denied")

    monkeypatch.setattr(doctor_module.tempfile, "mkstemp", deny)
    result = check_artifacts(settings)
    assert not result.ok
    assert "not writable" in result.cause
    assert "Permission denied" in result.cause


def test_artifacts_fails_for_read_only_directory(tmp_path: Path):
    base = load_settings(PROJECT_ROOT / "config" / "etl.yaml")
    read_only = tmp_path / "readonly"
    read_only.mkdir()
    read_only.chmod(stat.S_IREAD | stat.S_IEXEC)
    settings = replace(
        base, paths=replace(base.paths, artifacts_dir=read_only)
    )
    try:
        result = check_artifacts(settings)
        if result.ok:
            pytest.skip(
                "this platform does not enforce write permissions on directories"
            )
        assert "not writable" in result.cause
    finally:
        read_only.chmod(stat.S_IREAD | stat.S_IWRITE | stat.S_IEXEC)


@pytest.mark.parametrize(
    ("version", "supported"),
    [
        ("8.0.46", True),
        ("8.4.2", True),
        ("5.7.44", False),
        ("10.11.6-MariaDB", False),
        ("unknown", False),
    ],
)
def test_server_version_support(version: str, supported: bool):
    assert server_version_supported(version) is supported


def test_config_parses_doctor_threshold(tmp_path: Path):
    raw = yaml.safe_load(
        (PROJECT_ROOT / "config" / "etl.yaml").read_text(encoding="utf-8")
    )
    raw["doctor"]["min_free_disk_mb"] = 7
    path = tmp_path / "alt.yaml"
    path.write_text(yaml.safe_dump(raw, sort_keys=False), encoding="utf-8")
    assert load_settings(path).doctor_min_free_disk_mb == 7

    raw["doctor"]["min_free_disk_mb"] = -1
    path.write_text(yaml.safe_dump(raw, sort_keys=False), encoding="utf-8")
    with pytest.raises(ConfigError, match="min_free_disk_mb"):
        load_settings(path)


# ---------------------------------------------------------------------------
# DB-backed checks on isolated schemas
# ---------------------------------------------------------------------------


@pytest.mark.integration
def test_all_checks_pass_on_good_setup(doctor_env: DoctorEnv):
    report = run_doctor(settings=doctor_env.settings)
    assert [check.name for check in report.checks] == list(CHECK_NAMES)
    assert report.ok, render_text(report)
    assert report.exit_code == 0
    assert "PASS" in render_text(report)
    payload = json.loads(render_json(report))
    assert payload["ok"] is True
    assert payload["exit_code"] == 0
    assert [item["status"] for item in payload["checks"]] == ["PASS"] * len(
        CHECK_NAMES
    )


@pytest.mark.integration
def test_missing_target_schema_fails(doctor_env: DoctorEnv):
    settings = replace(
        doctor_env.settings,
        db=replace(doctor_env.settings.db, target_db="edu_dw_doctor_missing"),
    )
    report = run_doctor(settings=settings)
    schemas = _check(report, "schemas")
    assert not schemas.ok
    assert "edu_dw_doctor_missing" in schemas.cause
    assert report.exit_code == 1
    assert _check(report, "mysql").ok


@pytest.mark.integration
def test_missing_table_fails(doctor_env: DoctorEnv):
    with doctor_env.root.cursor() as cursor:
        cursor.execute(f"DROP TABLE `{DOCTOR_TARGET}`.etl_reject")

    report = run_doctor(settings=doctor_env.settings)
    tables = _check(report, "tables")
    assert not tables.ok
    assert "etl_reject" in tables.cause
    assert "missing table" in tables.cause
    assert _check(report, "schemas").ok
    assert report.exit_code == 1


@pytest.mark.integration
def test_missing_scd2_column_fails(doctor_env: DoctorEnv):
    """An old SCD1 volume must not pass preflight.

    load.py, trace.py and verify.py require the SCD2 columns, so doctor has to
    report the missing column instead of letting the next run fail with
    ``Unknown column 'is_current'``.
    """
    with doctor_env.root.cursor() as cursor:
        cursor.execute(
            f"ALTER TABLE `{DOCTOR_TARGET}`.dim_sinh_vien DROP COLUMN valid_from"
        )

    report = run_doctor(settings=doctor_env.settings)
    tables = _check(report, "tables")
    assert not tables.ok
    assert "valid_from" in tables.cause
    assert "missing columns" in tables.cause
    assert report.exit_code == 1


@pytest.mark.integration
def test_missing_source_column_fails(doctor_env: DoctorEnv):
    with doctor_env.root.cursor() as cursor:
        cursor.execute(
            f"ALTER TABLE `{DOCTOR_SOURCE}`.thanh_toan DROP COLUMN hoc_ky"
        )

    report = run_doctor(settings=doctor_env.settings)
    tables = _check(report, "tables")
    assert not tables.ok
    assert "hoc_ky" in tables.cause
    assert "missing columns" in tables.cause


@pytest.mark.integration
def test_bad_host_fails_fast(doctor_env: DoctorEnv):
    settings = replace(
        doctor_env.settings,
        db=replace(doctor_env.settings.db, host="127.0.0.1", port=1),
    )
    report = run_doctor(settings=settings)
    mysql_check = _check(report, "mysql")
    assert not mysql_check.ok
    assert "127.0.0.1:1" in mysql_check.cause
    assert "docker compose" in mysql_check.fix
    assert "Not evaluated" in _check(report, "schemas").cause
    assert "Not evaluated" in _check(report, "tables").cause
    assert "Not evaluated" in _check(report, "grants").cause
    assert report.exit_code == 1


@pytest.mark.integration
def test_insufficient_grants_fails(limited_user_env: Settings):
    report = run_doctor(settings=limited_user_env)
    grants = _check(report, "grants")
    assert not grants.ok
    assert "INSERT" in grants.cause
    assert "doctor_limited" in grants.cause
    assert _check(report, "schemas").ok
    assert _check(report, "tables").ok


# ---------------------------------------------------------------------------
# CLI wiring
# ---------------------------------------------------------------------------


@pytest.mark.integration
def test_cli_doctor_json_exits_zero(doctor_env: DoctorEnv, tmp_path: Path, monkeypatch, capsys):
    raw = yaml.safe_load(
        (PROJECT_ROOT / "config" / "etl.yaml").read_text(encoding="utf-8")
    )
    raw["paths"]["artifacts_dir"] = str(tmp_path / "artifacts")
    config_path = tmp_path / "cli.yaml"
    config_path.write_text(yaml.safe_dump(raw, sort_keys=False), encoding="utf-8")

    base = doctor_env.base
    for key, value in {
        "MYSQL_HOST": base.db.host,
        "MYSQL_PORT": str(base.db.port),
        "MYSQL_USER": base.db.user,
        "MYSQL_PASSWORD": base.db.password,
        "SOURCE_DB": DOCTOR_SOURCE,
        "TARGET_DB": DOCTOR_TARGET,
    }.items():
        monkeypatch.setenv(key, value)

    from etl.__main__ import main

    code = main(["doctor", "--json", "--config", str(config_path)])
    assert code == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["command"] == "doctor"
    assert payload["ok"] is True
    assert base.db.password not in json.dumps(payload)


def test_cli_doctor_missing_config_exits_one(tmp_path: Path, capsys):
    from etl.__main__ import main

    code = main(
        ["doctor", "--json", "--config", str(tmp_path / "nope.yaml")]
    )
    assert code == 1
    payload = json.loads(capsys.readouterr().out)
    assert payload["ok"] is False
    assert payload["checks"][0]["name"] == "settings"
    assert payload["checks"][0]["status"] == "FAIL"
