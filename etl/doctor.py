"""Read-only preflight checks for the ETL pipeline: ``python -m etl doctor``.

Every check answers one question and reports ``PASS`` or ``FAIL`` with a
single actionable cause line and a suggested fix. The command never writes
pipeline data and never modifies a schema: the only write is a temporary probe
file inside ``paths.artifacts_dir`` that is removed again immediately.

Secrets are never printed. A failing settings check names the missing
variables (e.g. ``MYSQL_PASSWORD``) but not their values, and the JSON output
contains only check results.
"""

from __future__ import annotations

import json
import os
import re
import shutil
import tempfile
from collections.abc import Iterable
from dataclasses import dataclass
from pathlib import Path

import pymysql

from .config import Settings, load_settings
from .db import server_connection
from .errors import ConfigError
from .extract import _expected_source_columns

DEFAULT_MIN_FREE_DISK_MB = 64
SUPPORTED_MYSQL_MAJOR = 8
SOURCE_TABLE = "thanh_toan"

CHECK_NAMES = (
    "settings",
    "mysql",
    "schemas",
    "tables",
    "grants",
    "disk",
    "artifacts",
)

# Columns the pipeline writes or reads, grouped by table. This mirrors
# sql/warehouse/01_schema.sql and the column lists in etl.extract, etl.load
# and etl.batch; the source table expectation is not duplicated here but
# reuses etl.extract's drift list (see ``check_tables``).
REQUIRED_TARGET_TABLES: dict[str, tuple[str, ...]] = {
    "stg_sinh_vien": (
        "batch_id",
        "row_no",
        "ma_sv_raw",
        "ho_ten_raw",
        "ngay_sinh_raw",
        "email_raw",
        "lop_raw",
        "khoa_raw",
        "updated_at_raw",
        "raw_line",
    ),
    "stg_thanh_toan": (
        "batch_id",
        "row_no",
        "ma_giao_dich_raw",
        "ma_sv_raw",
        "so_tien_raw",
        "ngay_thanh_toan_raw",
        "hoc_ky_raw",
        "trang_thai_raw",
        "updated_at_raw",
        "raw_json",
    ),
    "dim_sinh_vien": (
        "student_sk",
        "ma_sv",
        "ho_ten",
        "ngay_sinh",
        "email",
        "lop",
        "khoa",
        "source_updated_at",
        "valid_from",
        "valid_to",
        "is_current",
        "version",
        "etl_batch_id",
    ),
    "fact_thanh_toan": (
        "ma_giao_dich",
        "student_sk",
        "so_tien",
        "ngay_thanh_toan",
        "hoc_ky",
        "trang_thai",
        "source_updated_at",
        "etl_batch_id",
    ),
    "etl_watermark": (
        "source_name",
        "watermark_at",
        "last_batch_id",
        "updated_at",
    ),
    "etl_batch": (
        "batch_id",
        "run_mode",
        "status",
        "source_file_hash",
        "started_at",
        "finished_at",
        "extracted",
        "valid",
        "rejected",
        "inserted",
        "updated",
        "skipped",
        "error_message",
    ),
    "etl_reject": (
        "batch_id",
        "source",
        "row_no",
        "raw_record",
        "rule_code",
        "reason",
        "disposition",
        "dedup_key",
    ),
}

REQUIRED_SOURCE_PRIVILEGES = ("SELECT",)
REQUIRED_TARGET_PRIVILEGES = ("SELECT", "INSERT", "UPDATE", "DELETE")

CAUSE_LIMIT = 500
_IGNORED_PRIVILEGES = frozenset({"USAGE"})


@dataclass(frozen=True)
class CheckResult:
    """Outcome of one preflight check."""

    name: str
    ok: bool
    cause: str = ""
    fix: str = ""

    @property
    def status(self) -> str:
        return "PASS" if self.ok else "FAIL"


@dataclass(frozen=True)
class DoctorReport:
    """Ordered check results plus the process exit code they imply."""

    checks: tuple[CheckResult, ...]

    @property
    def ok(self) -> bool:
        return all(check.ok for check in self.checks)

    @property
    def exit_code(self) -> int:
        return 0 if self.ok else 1

    def to_dict(self) -> dict[str, object]:
        return {
            "command": "doctor",
            "ok": self.ok,
            "exit_code": self.exit_code,
            "checks": [
                {
                    "name": check.name,
                    "status": check.status,
                    "cause": check.cause,
                    "fix": check.fix,
                }
                for check in self.checks
            ],
        }


def render_text(report: DoctorReport) -> str:
    lines: list[str] = []
    for check in report.checks:
        lines.append(f"[{check.status}] {check.name}: {check.cause}")
        if not check.ok and check.fix:
            lines.append(f"       fix: {check.fix}")
    passed = sum(1 for check in report.checks if check.ok)
    lines.append(f"Summary: {passed}/{len(report.checks)} checks passed")
    return "\n".join(lines)


def render_json(report: DoctorReport) -> str:
    return json.dumps(report.to_dict(), ensure_ascii=False, indent=2)


def _one_line(text: object) -> str:
    return re.sub(r"\s+", " ", str(text)).strip()


def _summarize(issues: Iterable[str]) -> str:
    text = _one_line("; ".join(issues))
    if len(text) > CAUSE_LIMIT:
        return text[: CAUSE_LIMIT - 3].rstrip() + "..."
    return text


def _blocked(name: str, reason: str) -> CheckResult:
    return CheckResult(
        name=name,
        ok=False,
        cause=f"Not evaluated: {reason}",
        fix="Fix the failing check above, then rerun `python -m etl doctor`.",
    )


def _connect_error(exc: Exception) -> str:
    """One-line, secret-free description of a connection failure."""
    if isinstance(exc, ConfigError):
        return _one_line(exc)
    return _one_line(f"{type(exc).__name__}: {exc}")


def check_settings(settings: Settings) -> CheckResult:
    """Every value the pipeline needs is present and plausible."""
    missing: list[str] = []
    for env_name, value in (
        ("MYSQL_HOST", settings.db.host),
        ("MYSQL_USER", settings.db.user),
        ("MYSQL_PASSWORD", settings.db.password),
        ("SOURCE_DB", settings.db.source_db),
        ("TARGET_DB", settings.db.target_db),
    ):
        if value is None or not str(value).strip():
            missing.append(env_name)

    if not 1 <= settings.db.port <= 65535:
        return CheckResult(
            name="settings",
            ok=False,
            cause=(
                f"MYSQL_PORT={settings.db.port} is invalid "
                "(expected 1-65535)"
            ),
            fix="Set MYSQL_PORT to the port MySQL listens on (default 3306).",
        )

    if missing:
        return CheckResult(
            name="settings",
            ok=False,
            cause="Missing required setting(s): " + ", ".join(missing),
            fix=(
                "Set them in the workspace .env (see .env.example) or the "
                "process environment; values are never printed by doctor."
            ),
        )

    if str(settings.paths.artifacts_dir).strip() == "":
        return CheckResult(
            name="settings",
            ok=False,
            cause="paths.artifacts_dir is empty",
            fix="Set paths.artifacts_dir in config/etl.yaml.",
        )

    return CheckResult(
        name="settings",
        ok=True,
        cause=(
            f"config loaded; host={settings.db.host}:{settings.db.port} "
            f"user={settings.db.user} source={settings.db.source_db} "
            f"target={settings.db.target_db}"
        ),
    )


def _version_tuple(version: str) -> tuple[int, ...] | None:
    match = re.match(r"(\d+)\.(\d+)(?:\.(\d+))?", version.strip())
    if not match:
        return None
    return tuple(int(part) for part in match.groups() if part is not None)


def server_version_supported(version: str) -> bool:
    """True for MySQL 8.x or newer; MariaDB and MySQL < 8 are rejected."""
    if "mariadb" in version.lower():
        return False
    numbers = _version_tuple(version)
    if numbers is None:
        return False
    return numbers[0] >= SUPPORTED_MYSQL_MAJOR


def check_mysql(settings: Settings) -> CheckResult:
    """MySQL is reachable with the configured credentials and is version 8+."""
    try:
        with server_connection(settings) as connection:
            with connection.cursor() as cursor:
                cursor.execute("SELECT VERSION() AS version")
                row = cursor.fetchone()
                version = _one_line(row["version"] if row else "")
    except (ConfigError, pymysql.MySQLError, OSError) as exc:
        return CheckResult(
            name="mysql",
            ok=False,
            cause=(
                f"Cannot reach MySQL at {settings.db.host}:{settings.db.port}: "
                f"{_connect_error(exc)}"
            ),
            fix=(
                "Start MySQL with `docker compose up -d --wait`, then check "
                "MYSQL_HOST, MYSQL_PORT, MYSQL_USER and MYSQL_PASSWORD."
            ),
        )

    if not server_version_supported(version):
        return CheckResult(
            name="mysql",
            ok=False,
            cause=(
                f"Server version {version or 'unknown'} is not supported "
                f"(need MySQL {SUPPORTED_MYSQL_MAJOR}.0 or newer)"
            ),
            fix=(
                "Use the mysql:8.0 service from docker-compose.yml; MariaDB "
                "and MySQL 5.7 are not supported by this pipeline."
            ),
        )

    return CheckResult(
        name="mysql",
        ok=True,
        cause=(
            f"MySQL {version} reachable at "
            f"{settings.db.host}:{settings.db.port}"
        ),
    )


def check_schemas(settings: Settings) -> CheckResult:
    """Both configured schemas exist on the server."""
    wanted = [(settings.db.source_db, "source"), (settings.db.target_db, "target")]
    names = list(dict.fromkeys(name for name, _ in wanted))
    try:
        with server_connection(settings) as connection:
            with connection.cursor() as cursor:
                placeholders = ", ".join(["%s"] * len(names))
                cursor.execute(
                    "SELECT schema_name AS schema_name "
                    "FROM information_schema.schemata "
                    f"WHERE schema_name IN ({placeholders})",
                    tuple(names),
                )
                existing = {
                    row["schema_name"] for row in cursor.fetchall()
                }
    except (ConfigError, pymysql.MySQLError, OSError) as exc:
        return CheckResult(
            name="schemas",
            ok=False,
            cause=f"Cannot read schema metadata: {_connect_error(exc)}",
            fix="Fix the MySQL connection first; see the mysql check.",
        )

    missing = [f"{name} ({kind})" for name, kind in wanted if name not in existing]
    if missing:
        return CheckResult(
            name="schemas",
            ok=False,
            cause="Missing schema(s): " + ", ".join(missing),
            fix=(
                "Create them with sql/source/01_schema.sql and "
                "sql/warehouse/01_schema.sql (docker/mysql/init shows the "
                "expected grants), or point SOURCE_DB / TARGET_DB at the "
                "correct schemas."
            ),
        )

    return CheckResult(
        name="schemas",
        ok=True,
        cause=(
            f"source {settings.db.source_db} and "
            f"target {settings.db.target_db} exist"
        ),
    )


def _fetch_columns(
    connection: pymysql.connections.Connection,
    schema: str,
    tables: Iterable[str],
) -> dict[str, set[str]]:
    table_names = sorted(tables)
    placeholders = ", ".join(["%s"] * len(table_names))
    with connection.cursor() as cursor:
        cursor.execute(
            "SELECT table_name AS table_name, column_name AS column_name "
            "FROM information_schema.columns "
            f"WHERE table_schema = %s AND table_name IN ({placeholders})",
            (schema, *table_names),
        )
        columns: dict[str, set[str]] = {}
        for row in cursor.fetchall():
            columns.setdefault(row["table_name"], set()).add(
                row["column_name"]
            )
    return columns


def check_tables(settings: Settings) -> CheckResult:
    """Required tables exist with the columns the pipeline reads and writes.

    The source expectation comes from :func:`etl.extract._expected_source_columns`
    (the same list ``verify_source_schema`` uses for the fatal drift check), so
    this preflight cannot drift from the runtime contract.
    """
    source_expected = _expected_source_columns(settings)
    try:
        with server_connection(settings) as connection:
            source_actual = _fetch_columns(
                connection, settings.db.source_db, [SOURCE_TABLE]
            )
            target_actual = _fetch_columns(
                connection,
                settings.db.target_db,
                REQUIRED_TARGET_TABLES,
            )
    except (ConfigError, pymysql.MySQLError, OSError) as exc:
        return CheckResult(
            name="tables",
            ok=False,
            cause=f"Cannot read table metadata: {_connect_error(exc)}",
            fix="Fix the MySQL connection first; see the mysql check.",
        )

    issues: list[str] = []

    source_columns = source_actual.get(SOURCE_TABLE)
    source_name = f"{settings.db.source_db}.{SOURCE_TABLE}"
    if source_columns is None:
        issues.append(f"missing table {source_name}")
    else:
        missing = [c for c in source_expected if c not in source_columns]
        unexpected = [c for c in source_columns if c not in source_expected]
        if missing:
            issues.append(f"{source_name} missing columns {missing}")
        if unexpected:
            issues.append(f"{source_name} has unexpected columns {unexpected}")

    for table, expected in REQUIRED_TARGET_TABLES.items():
        actual = target_actual.get(table)
        qualified = f"{settings.db.target_db}.{table}"
        if actual is None:
            issues.append(f"missing table {qualified}")
            continue
        missing = [column for column in expected if column not in actual]
        if missing:
            issues.append(f"{qualified} missing columns {missing}")

    if issues:
        return CheckResult(
            name="tables",
            ok=False,
            cause=_summarize(issues),
            fix=(
                "Apply sql/source/01_schema.sql and sql/warehouse/01_schema.sql "
                "to the configured schemas; do not rename or drop pipeline "
                "columns."
            ),
        )

    return CheckResult(
        name="tables",
        ok=True,
        cause=(
            f"{source_name} columns match the drift expectations; "
            f"{len(REQUIRED_TARGET_TABLES)} warehouse tables have all "
            "required columns"
        ),
    )


def _privilege_map(
    connection: pymysql.connections.Connection,
    schemas: tuple[str, ...],
    current_user: str,
) -> tuple[set[str], dict[str, set[str]]]:
    """Return global privileges and per-schema privileges for the user."""
    placeholders = ", ".join(["%s"] * len(schemas))
    with connection.cursor() as cursor:
        cursor.execute(
            "SELECT privilege_type AS privilege_type "
            "FROM information_schema.user_privileges "
            "WHERE REPLACE(grantee, '''', '') = %s",
            (current_user,),
        )
        global_privileges = {
            row["privilege_type"].upper() for row in cursor.fetchall()
        } - _IGNORED_PRIVILEGES

        permissions: dict[str, set[str]] = {name: set() for name in schemas}
        cursor.execute(
            "SELECT table_schema AS table_schema, "
            "privilege_type AS privilege_type "
            "FROM information_schema.schema_privileges "
            f"WHERE table_schema IN ({placeholders}) "
            "AND REPLACE(grantee, '''', '') = %s",
            (*schemas, current_user),
        )
        for row in cursor.fetchall():
            permissions[row["table_schema"]].add(
                row["privilege_type"].upper()
            )

        cursor.execute(
            "SELECT table_schema AS table_schema, "
            "privilege_type AS privilege_type "
            "FROM information_schema.table_privileges "
            f"WHERE table_schema IN ({placeholders}) "
            "AND REPLACE(grantee, '''', '') = %s",
            (*schemas, current_user),
        )
        for row in cursor.fetchall():
            permissions[row["table_schema"]].add(
                row["privilege_type"].upper()
            )
    return global_privileges, permissions


def check_grants(settings: Settings) -> CheckResult:
    """The configured user can read the source and write the warehouse."""
    schemas = tuple(
        dict.fromkeys((settings.db.source_db, settings.db.target_db))
    )
    try:
        with server_connection(settings) as connection:
            with connection.cursor() as cursor:
                cursor.execute("SELECT CURRENT_USER() AS cu")
                row = cursor.fetchone()
                current_user = _one_line(row["cu"] if row else "")
            global_privileges, permissions = _privilege_map(
                connection, schemas, current_user
            )
    except (ConfigError, pymysql.MySQLError, OSError) as exc:
        return CheckResult(
            name="grants",
            ok=False,
            cause=f"Cannot read privilege metadata: {_connect_error(exc)}",
            fix="Fix the MySQL connection first; see the mysql check.",
        )

    issues: list[str] = []
    for schema, required in (
        (settings.db.source_db, REQUIRED_SOURCE_PRIVILEGES),
        (settings.db.target_db, REQUIRED_TARGET_PRIVILEGES),
    ):
        granted = global_privileges | permissions.get(schema, set())
        missing = [privilege for privilege in required if privilege not in granted]
        if missing:
            issues.append(
                f"user {current_user} lacks {', '.join(missing)} on {schema}"
            )

    if issues:
        return CheckResult(
            name="grants",
            ok=False,
            cause=_summarize(issues),
            fix=(
                "Grant the missing privileges to the configured user, e.g. "
                f"GRANT SELECT ON `{settings.db.source_db}`.* and "
                "GRANT SELECT, INSERT, UPDATE, DELETE ON "
                f"`{settings.db.target_db}`.* (see "
                "docker/mysql/init/00-create-databases.sql)."
            ),
        )

    return CheckResult(
        name="grants",
        ok=True,
        cause=(
            f"user {current_user} can read {settings.db.source_db} and write "
            f"{settings.db.target_db}"
        ),
    )


def _resolve_min_free_mb(
    settings: Settings, override: int | None
) -> int:
    if override is not None:
        return override
    if settings.doctor_min_free_disk_mb is not None:
        return settings.doctor_min_free_disk_mb
    return DEFAULT_MIN_FREE_DISK_MB


def _existing_ancestor(path: Path) -> Path | None:
    current = path
    while not current.exists():
        if current == current.parent:
            return None
        current = current.parent
    return current


def check_disk(settings: Settings, min_free_mb: int | None = None) -> CheckResult:
    """Free space under the artifacts path is above the configured minimum."""
    threshold = _resolve_min_free_mb(settings, min_free_mb)
    if threshold < 0:
        return CheckResult(
            name="disk",
            ok=False,
            cause=f"Free-disk threshold {threshold} MB is negative",
            fix="Use a threshold >= 0 (--min-free-mb or doctor.min_free_disk_mb).",
        )

    artifacts_dir = Path(settings.paths.artifacts_dir)
    probe = _existing_ancestor(artifacts_dir)
    if probe is None:
        return CheckResult(
            name="disk",
            ok=False,
            cause=f"Cannot resolve any existing directory for {artifacts_dir}",
            fix="Check paths.artifacts_dir leaves a reachable drive or mount.",
        )

    try:
        usage = shutil.disk_usage(probe)
    except OSError as exc:
        return CheckResult(
            name="disk",
            ok=False,
            cause=f"Cannot read disk usage for {probe}: {_one_line(exc)}",
            fix="Check that the artifacts drive is mounted and readable.",
        )

    free_mb = usage.free // (1024 * 1024)
    if free_mb < threshold:
        return CheckResult(
            name="disk",
            ok=False,
            cause=(
                f"Only {free_mb} MB free on {probe} "
                f"(need {threshold} MB for artifacts)"
            ),
            fix=(
                "Free disk space, point paths.artifacts_dir at a larger "
                "volume, or lower the threshold (--min-free-mb)."
            ),
        )

    return CheckResult(
        name="disk",
        ok=True,
        cause=f"{free_mb} MB free on {probe} (threshold {threshold} MB)",
    )


def check_artifacts(settings: Settings) -> CheckResult:
    """The artifacts directory can be created and written to."""
    artifacts_dir = Path(settings.paths.artifacts_dir)
    try:
        artifacts_dir.mkdir(parents=True, exist_ok=True)
    except OSError as exc:
        return CheckResult(
            name="artifacts",
            ok=False,
            cause=(
                f"Cannot create artifacts directory {artifacts_dir}: "
                f"{_one_line(exc)}"
            ),
            fix=(
                "Create it yourself with write permission, or point "
                "paths.artifacts_dir at a writable location."
            ),
        )

    try:
        descriptor, probe_path = tempfile.mkstemp(
            prefix=".doctor-probe-", dir=artifacts_dir
        )
        os.close(descriptor)
        os.unlink(probe_path)
    except OSError as exc:
        return CheckResult(
            name="artifacts",
            ok=False,
            cause=(
                f"Artifacts directory {artifacts_dir} is not writable: "
                f"{_one_line(exc)}"
            ),
            fix=(
                "Grant write permission on the directory (it is read-only "
                "now), or point paths.artifacts_dir at a writable location."
            ),
        )

    return CheckResult(
        name="artifacts",
        ok=True,
        cause=f"{artifacts_dir} is writable",
    )


def run_doctor(
    config_path: str | Path | None = None,
    *,
    settings: Settings | None = None,
    min_free_mb: int | None = None,
) -> DoctorReport:
    """Run every check in order and return the report.

    ``settings`` is an override for tests; the CLI always loads from
    ``config_path`` / ``.env`` / config/etl.yaml. Checks that cannot run
    because an earlier one failed are reported as ``FAIL`` with a
    ``Not evaluated`` cause, never silently skipped.
    """
    checks: list[CheckResult] = []

    if settings is None:
        try:
            settings = load_settings(config_path)
        except (ConfigError, OSError, ValueError) as exc:
            checks.append(
                CheckResult(
                    name="settings",
                    ok=False,
                    cause=f"Cannot load settings: {_one_line(exc)}",
                    fix=(
                        "Fix config/etl.yaml or pass --config with a valid "
                        "file; .env.example lists the required variables."
                    ),
                )
            )
            checks.extend(
                _blocked(name, "settings could not be loaded")
                for name in CHECK_NAMES[1:]
            )
            return DoctorReport(tuple(checks))

    checks.append(check_settings(settings))

    if not checks[-1].ok:
        checks.extend(
            _blocked(name, "required settings are missing")
            for name in CHECK_NAMES[1:]
        )
        return DoctorReport(tuple(checks))

    mysql_result = check_mysql(settings)
    checks.append(mysql_result)
    if mysql_result.ok:
        checks.append(check_schemas(settings))
        checks.append(check_tables(settings))
        checks.append(check_grants(settings))
    else:
        checks.extend(
            _blocked(name, "MySQL is not reachable")
            for name in ("schemas", "tables", "grants")
        )

    checks.append(check_disk(settings, min_free_mb))
    checks.append(check_artifacts(settings))
    return DoctorReport(tuple(checks))
