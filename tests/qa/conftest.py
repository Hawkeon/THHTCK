"""Shared helpers and fixtures for the QA contract-first suite.

No test functions live here. Everything is derived from the specification:

- ``docs/contracts.md`` (primary source of truth)
- ``NEN_CHUNG.md`` §5 (contract summary)
- ``GIAO_VIEC_A.md`` / ``GIAO_VIEC_B.md`` / ``GIAO_VIEC_C.md`` (acceptance criteria)
- ``sql/warehouse/01_schema.sql`` (target DDL)
- ``README.md`` §8 (data conventions)

The suite is black-box: it imports public ``etl`` functions only and asserts on
return values plus database state queried afterwards. It never inspects the
implementation modules' internals.
"""

from __future__ import annotations

import csv
import hashlib
import json
import shutil
import uuid
from dataclasses import dataclass, field, replace
from datetime import date, datetime
from functools import lru_cache
from pathlib import Path
from typing import Any, Iterable, Sequence

import pymysql
import pytest
from pymysql.cursors import DictCursor

from etl.config import DbSettings, PathSettings, Settings, load_settings
from etl.models import PaymentCanonical, StudentCanonical

CONNECT_TIMEOUT_SECONDS = 3

# docs/contracts.md §4.1 — CSV header required by extract_students.
STUDENT_HEADER = ("ma_sv", "ho_ten", "ngay_sinh", "email", "lop", "khoa", "updated_at")
# docs/contracts.md §4.1 — staging columns written by stream A.
STUDENT_STAGING_COLUMNS = (
    "ma_sv_raw",
    "ho_ten_raw",
    "ngay_sinh_raw",
    "email_raw",
    "lop_raw",
    "khoa_raw",
    "updated_at_raw",
)
# docs/contracts.md §4.2 — staging columns written by stream A.
PAYMENT_STAGING_COLUMNS = (
    "ma_giao_dich_raw",
    "ma_sv_raw",
    "so_tien_raw",
    "ngay_thanh_toan_raw",
    "hoc_ky_raw",
    "trang_thai_raw",
    "updated_at_raw",
)

ALLOWED_BATCH_STATUSES = {"RUNNING", "SUCCESS", "FAILED"}


def pytest_configure(config: pytest.Config) -> None:
    """Register the integration marker without touching pytest.ini."""
    config.addinivalue_line(
        "markers",
        "integration: requires the MySQL container etl_mysql on 127.0.0.1:3306",
    )


# ---------------------------------------------------------------------------
# MySQL helpers
# ---------------------------------------------------------------------------


@lru_cache(maxsize=1)
def base_settings() -> Settings:
    """Project settings, which carry the container connection values (§12)."""
    return load_settings()


def db_settings() -> DbSettings:
    return base_settings().db


def connect(
    database: str | None = None,
    *,
    autocommit: bool = True,
    timeout: int = CONNECT_TIMEOUT_SECONDS,
) -> pymysql.connections.Connection:
    """Open a DictCursor connection to one of the two schemas.

    Credentials come from ``load_settings()`` (config/etl.yaml defaults plus
    the optional .env), never from values hardcoded in this test suite.
    """
    config = db_settings()
    return pymysql.connect(
        host=config.host,
        port=config.port,
        user=config.user,
        password=config.password,
        database=database or config.target_db,
        charset="utf8mb4",
        cursorclass=DictCursor,
        autocommit=autocommit,
        connect_timeout=timeout,
    )


def database_reachable(database: str, *, timeout: int = 2) -> bool:
    """Best-effort reachability probe used to skip instead of hanging."""
    try:
        connection = connect(database, timeout=timeout)
    except pymysql.MySQLError:
        return False
    connection.close()
    return True


def source_table_exists() -> bool:
    """True when stream A has created payment_db.thanh_toan (GIAO_VIEC_A A03)."""
    source_db = db_settings().source_db
    if not database_reachable(source_db):
        return False
    connection = connect(source_db)
    try:
        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT COUNT(*) AS n FROM information_schema.tables "
                "WHERE table_schema = %s AND table_name = 'thanh_toan'",
                (source_db,),
            )
            return int(cursor.fetchone()["n"]) == 1
    finally:
        connection.close()


def batch_row_count(connection: Any, table: str, batch_id: str) -> int:
    """COUNT(*) of rows a specific batch wrote; immune to other sessions.

    Table names come from test constants only. ``etl_batch_id`` exists on
    ``dim_sinh_vien``/``fact_thanh_toan`` per ``sql/warehouse/01_schema.sql``.
    """
    with connection.cursor() as cursor:
        cursor.execute(
            f"SELECT COUNT(*) AS n FROM {table} WHERE etl_batch_id = %s",
            (batch_id,),
        )
        return int(cursor.fetchone()["n"])


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------


@pytest.fixture(scope="session")
def settings() -> Settings:
    """Project settings (config/etl.yaml + .env defaults)."""
    return base_settings()


@pytest.fixture(scope="session")
def db_available() -> bool:
    """Skip MySQL-dependent tests with a clear message instead of hanging."""
    config = db_settings()
    if not database_reachable(config.target_db):
        pytest.skip(
            f"MySQL container etl_mysql is not reachable at "
            f"{config.host}:{config.port} (database {config.target_db}). "
            "Start it with: docker compose up -d"
        )
    return True


@pytest.fixture()
def db(db_available: bool) -> Iterable[pymysql.connections.Connection]:
    """Autocommit connection to the target warehouse, closed after each test."""
    connection = connect(db_settings().target_db)
    try:
        yield connection
    finally:
        connection.close()


@pytest.fixture()
def pipeline_ready(db_available: bool) -> bool:
    """Pipeline tests need both schemas; skip when the container is absent."""
    config = db_settings()
    if not database_reachable(config.source_db):
        pytest.skip(
            f"MySQL source database {config.source_db} is not reachable at "
            f"{config.host}:{config.port}. Start it with: docker compose up -d"
        )
    return True


# ---------------------------------------------------------------------------
# QA context: unique batch id plus owned-row cleanup
# ---------------------------------------------------------------------------


def unique_batch_id() -> str:
    """Unique batch id carrying the ``qa-`` prefix.

    ``sql/warehouse/01_schema.sql`` declares ``batch_id CHAR(36)``, so the
    literal ``qa-<uuid>`` form (39 chars) does not fit. ``qa-`` plus 32 hex
    characters is 35 chars and keeps the required prefix.
    """
    return f"qa-{uuid.uuid4().hex}"


def _derive_number(batch_id: str, index: int, *, span: int, base: int) -> int:
    digest = hashlib.sha256(f"{batch_id}:{index}".encode("utf-8")).hexdigest()
    return int(digest[:8], 16) % span + base


def derived_student_ids(batch_id: str, count: int, offset: int = 0) -> list[str]:
    """Deterministic SV### business keys that avoid the demo range SV001-SV060."""
    used: set[str] = set()
    ids: list[str] = []
    for index in range(count):
        number = _derive_number(batch_id, offset + index, span=800, base=100)
        candidate = f"SV{number:03d}"
        while candidate in used:
            number = 100 + (number - 100 + 1) % 800
            candidate = f"SV{number:03d}"
        used.add(candidate)
        ids.append(candidate)
    return ids


def derived_payment_ids(batch_id: str, count: int, offset: int = 0) -> list[str]:
    """Deterministic GD###### business keys for load tests."""
    used: set[str] = set()
    ids: list[str] = []
    for index in range(count):
        number = _derive_number(batch_id, offset + index, span=900_000, base=100_000)
        candidate = f"GD{number:06d}"
        while candidate in used:
            number = 100_000 + (number - 100_000 + 1) % 900_000
            candidate = f"GD{number:06d}"
        used.add(candidate)
        ids.append(candidate)
    return ids


@dataclass
class QAContext:
    """Per-test batch id plus the rows the test created (for teardown)."""

    db: Any
    batch_id: str
    student_ids_used: list[str] = field(default_factory=list)
    payment_ids_used: list[str] = field(default_factory=list)

    def student_ids(self, count: int) -> list[str]:
        ids = derived_student_ids(self.batch_id, count, offset=len(self.student_ids_used))
        self.student_ids_used.extend(ids)
        return ids

    def payment_ids(self, count: int) -> list[str]:
        ids = derived_payment_ids(self.batch_id, count, offset=len(self.payment_ids_used))
        self.payment_ids_used.extend(ids)
        return ids


@pytest.fixture()
def qa(db: pymysql.connections.Connection) -> Iterable[QAContext]:
    """Fresh batch id with an etl_batch row; removes only its own rows."""
    context = QAContext(db=db, batch_id=unique_batch_id())
    ensure_batch_row(db, context.batch_id)
    try:
        yield context
    finally:
        cleanup_batch(db, context.batch_id, context.student_ids_used, context.payment_ids_used)


# ---------------------------------------------------------------------------
# CSV helpers
# ---------------------------------------------------------------------------


def write_student_csv(
    path: Path,
    rows: Sequence[Sequence[Any]],
    *,
    header: Sequence[str] = STUDENT_HEADER,
    encoding: str = "utf-8",
    delimiter: str = ",",
) -> Path:
    """Write a student CSV fixture; callers choose encoding/delimiter/header."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding=encoding, newline="") as handle:
        writer = csv.writer(handle, delimiter=delimiter)
        writer.writerow(list(header))
        for row in rows:
            writer.writerow(list(row))
    return path


def settings_with_paths(
    base: Settings,
    student_csv: Path,
    artifacts_dir: Path,
) -> Settings:
    """``dataclasses.replace`` pattern recommended by GIAO_VIEC_A step 7."""
    return replace(
        base,
        paths=PathSettings(
            student_csv=Path(student_csv),
            artifacts_dir=Path(artifacts_dir),
        ),
    )


def settings_with_db_port(base: Settings, port: int) -> Settings:
    """Point both schemas at a different port to simulate DB down."""
    return replace(base, db=replace(base.db, port=port))


# ---------------------------------------------------------------------------
# Staging/batch/cleanup helpers (test setup only)
# ---------------------------------------------------------------------------


def insert_staging_student(
    connection: Any,
    batch_id: str,
    row_no: int,
    values: dict[str, Any],
    *,
    raw_line: str | None = None,
) -> None:
    """Insert one raw stg_sinh_vien row, mirroring docs/contracts.md §4.1."""
    unknown = set(values) - set(STUDENT_STAGING_COLUMNS)
    if unknown:
        raise ValueError(f"Unknown staging columns: {sorted(unknown)}")
    data = {column: values.get(column) for column in STUDENT_STAGING_COLUMNS}
    if raw_line is None:
        raw_line = ",".join(
            "" if data[column] is None else str(data[column])
            for column in STUDENT_STAGING_COLUMNS
        )
    placeholders = ", ".join(["%s"] * (2 + len(STUDENT_STAGING_COLUMNS) + 1))
    columns = ", ".join(("batch_id", "row_no", *STUDENT_STAGING_COLUMNS, "raw_line"))
    with connection.cursor() as cursor:
        cursor.execute(
            f"INSERT INTO stg_sinh_vien ({columns}) VALUES ({placeholders})",
            (batch_id, row_no, *(data[c] for c in STUDENT_STAGING_COLUMNS), raw_line),
        )


def insert_staging_payment(
    connection: Any,
    batch_id: str,
    row_no: int,
    values: dict[str, Any],
    *,
    raw_json: str | None = None,
) -> None:
    """Insert one raw stg_thanh_toan row, mirroring docs/contracts.md §4.2."""
    unknown = set(values) - set(PAYMENT_STAGING_COLUMNS)
    if unknown:
        raise ValueError(f"Unknown staging columns: {sorted(unknown)}")
    data = {column: values.get(column) for column in PAYMENT_STAGING_COLUMNS}
    if raw_json is None:
        raw_json = json.dumps(data, ensure_ascii=False)
    placeholders = ", ".join(["%s"] * (2 + len(PAYMENT_STAGING_COLUMNS) + 1))
    columns = ", ".join(("batch_id", "row_no", *PAYMENT_STAGING_COLUMNS, "raw_json"))
    with connection.cursor() as cursor:
        cursor.execute(
            f"INSERT INTO stg_thanh_toan ({columns}) VALUES ({placeholders})",
            (batch_id, row_no, *(data[c] for c in PAYMENT_STAGING_COLUMNS), raw_json),
        )


def ensure_batch_row(
    connection: Any,
    batch_id: str,
    *,
    run_mode: str = "FULL",
    status: str = "RUNNING",
) -> None:
    """Create the audit row required by etl_reject's FK (docs/contracts.md §3.2)."""
    with connection.cursor() as cursor:
        cursor.execute(
            "INSERT INTO etl_batch (batch_id, run_mode, status) VALUES (%s, %s, %s) "
            "ON DUPLICATE KEY UPDATE run_mode = VALUES(run_mode)",
            (batch_id, run_mode, status),
        )


def _delete_in(cursor: Any, table: str, column: str, values: Sequence[str]) -> None:
    values = list(values)
    if not values:
        return
    placeholders = ", ".join(["%s"] * len(values))
    cursor.execute(
        f"DELETE FROM {table} WHERE {column} IN ({placeholders})",
        values,
    )


def cleanup_batch(
    connection: Any,
    batch_id: str,
    student_ids: Sequence[str] = (),
    payment_ids: Sequence[str] = (),
) -> None:
    """Delete only the rows this test created, in FK-safe order."""
    with connection.cursor() as cursor:
        _delete_in(cursor, "fact_thanh_toan", "ma_giao_dich", payment_ids)
        _delete_in(cursor, "dim_sinh_vien", "ma_sv", student_ids)
        cursor.execute("DELETE FROM stg_sinh_vien WHERE batch_id = %s", (batch_id,))
        cursor.execute("DELETE FROM stg_thanh_toan WHERE batch_id = %s", (batch_id,))
        cursor.execute("DELETE FROM etl_reject WHERE batch_id = %s", (batch_id,))
        cursor.execute("DELETE FROM etl_batch WHERE batch_id = %s", (batch_id,))


def snapshot_business_keys(
    connection: Any,
) -> tuple[set[str], set[str]]:
    """Business keys already present before a pipeline run (cleanup boundary)."""
    with connection.cursor() as cursor:
        cursor.execute("SELECT ma_sv FROM dim_sinh_vien")
        students = {row["ma_sv"] for row in cursor.fetchall()}
        cursor.execute("SELECT ma_giao_dich FROM fact_thanh_toan")
        payments = {row["ma_giao_dich"] for row in cursor.fetchall()}
    return students, payments


def cleanup_pipeline_batches(
    connection: Any,
    batch_ids: Iterable[str],
    preexisting_students: set[str],
    preexisting_payments: set[str],
) -> None:
    """Remove pipeline rows by exact batch id, sparing pre-existing demo rows.

    Only business keys that did not exist before the test are deleted from
    dim/fact, so shared seed data updated by an idempotent run is left intact.
    Staging, reject and batch rows belong to the test's batch and always go.
    """
    batch_ids = list(batch_ids)
    if not batch_ids:
        return
    placeholders = ", ".join(["%s"] * len(batch_ids))
    with connection.cursor() as cursor:
        cursor.execute(
            f"SELECT ma_giao_dich FROM fact_thanh_toan WHERE etl_batch_id IN ({placeholders})",
            batch_ids,
        )
        fact_keys = [
            row["ma_giao_dich"]
            for row in cursor.fetchall()
            if row["ma_giao_dich"] not in preexisting_payments
        ]
        _delete_in(cursor, "fact_thanh_toan", "ma_giao_dich", fact_keys)

        cursor.execute(
            f"SELECT ma_sv FROM dim_sinh_vien WHERE etl_batch_id IN ({placeholders})",
            batch_ids,
        )
        dim_keys = [
            row["ma_sv"]
            for row in cursor.fetchall()
            if row["ma_sv"] not in preexisting_students
        ]
        _delete_in(cursor, "dim_sinh_vien", "ma_sv", dim_keys)

        for table in ("stg_sinh_vien", "stg_thanh_toan", "etl_reject", "etl_batch"):
            cursor.execute(
                f"DELETE FROM {table} WHERE batch_id IN ({placeholders})",
                batch_ids,
            )


def remove_run_artifacts(artifacts_dir: Path, batch_ids: Iterable[str]) -> None:
    """Remove artifacts/run_<batch_id> directories created by this test."""
    root = Path(artifacts_dir)
    for batch_id in batch_ids:
        run_dir = root / f"run_{batch_id}"
        if run_dir.is_dir():
            shutil.rmtree(run_dir, ignore_errors=True)


# ---------------------------------------------------------------------------
# Canonical model factories (docs/contracts.md §5)
# ---------------------------------------------------------------------------


def make_student(
    ma_sv: str,
    *,
    ho_ten: str = "Nguyễn Văn An",
    ngay_sinh: date = date(2004, 3, 15),
    email: str | None = "an@example.edu.vn",
    lop: str | None = "CNTT01",
    khoa: str | None = "CNTT",
    source_updated_at: datetime | None = datetime(2025, 1, 1, 10, 0, 0),
) -> StudentCanonical:
    return StudentCanonical(
        ma_sv=ma_sv,
        ho_ten=ho_ten,
        ngay_sinh=ngay_sinh,
        email=email,
        lop=lop,
        khoa=khoa,
        source_updated_at=source_updated_at,
    )


def make_payment(
    ma_giao_dich: str,
    ma_sv: str,
    *,
    so_tien: int = 1_500_000,
    ngay_thanh_toan: date = date(2025, 1, 15),
    hoc_ky: str = "2025-HK1",
    trang_thai: str = "SUCCESS",
    source_updated_at: datetime | None = datetime(2025, 1, 1, 10, 0, 0),
) -> PaymentCanonical:
    return PaymentCanonical(
        ma_giao_dich=ma_giao_dich,
        ma_sv=ma_sv,
        so_tien=so_tien,
        ngay_thanh_toan=ngay_thanh_toan,
        hoc_ky=hoc_ky,
        trang_thai=trang_thai,  # type: ignore[arg-type]
        source_updated_at=source_updated_at,
    )


# ---------------------------------------------------------------------------
# Pipeline monkeypatch helper
# ---------------------------------------------------------------------------


def patch_pipeline_batch_ids(
    monkeypatch: pytest.MonkeyPatch,
    count: int = 1,
) -> list[str]:
    """Pin the batch ids ``pipeline.run`` will generate, in call order.

    ``etl/pipeline.py`` does ``str(uuid.uuid4())``; patching ``uuid.uuid4``
    through the pipeline module lets each test know its exact batch id instead
    of guessing from a time window that foreign sessions can pollute.
    """
    batch_ids = [str(uuid.uuid4()) for _ in range(count)]
    pending = iter(batch_ids)

    def fake_uuid4() -> str:
        try:
            return next(pending)
        except StopIteration:
            raise AssertionError(
                f"pipeline.run called uuid4 more than the {count} time(s) pinned by the test"
            ) from None

    monkeypatch.setattr("etl.pipeline.uuid.uuid4", fake_uuid4)
    return batch_ids


def patch_pipeline_dependency(
    monkeypatch: pytest.MonkeyPatch,
    name: str,
    source_module: Any,
    fake: Any,
) -> None:
    """Patch a dependency wherever ``etl.pipeline`` may resolve it.

    The contract does not fix the import style (``from .load import
    load_payments`` vs ``from . import load``). Patching both the pipeline
    module attribute and the defining module covers either style, including
    imports done inside ``run``.
    """
    import etl.pipeline as pipeline_module

    monkeypatch.setattr(pipeline_module, name, fake, raising=False)
    monkeypatch.setattr(source_module, name, fake, raising=False)
