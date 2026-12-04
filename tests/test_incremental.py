"""Watermark-based incremental extraction (isolated MySQL schemas).

Every test creates its own ``edu_dw_incr_*`` and ``payment_db_incr_*`` schemas
from the repository DDL and drops them afterwards. The shared ``edu_dw`` /
``payment_db`` databases are never read or written here.

Set ``MYSQL_ADMIN_USER`` / ``MYSQL_ROOT_PASSWORD`` when the local MySQL does
not use the docker-compose defaults; the fixtures need DDL privileges.
"""

from __future__ import annotations

import json
import os
import shutil
import uuid
from collections.abc import Iterator
from dataclasses import dataclass, replace
from datetime import datetime
from pathlib import Path
from typing import Any

import pymysql
import pytest

from etl.__main__ import build_parser
from etl.batch import get_batch
from etl.config import (
    PROJECT_ROOT,
    Settings,
    load_settings,
)
from etl.db import source_connection, target_connection
from etl.errors import ConfigError
from etl.pipeline import run
from etl.watermark import PAYMENTS_SOURCE, STUDENTS_SOURCE, read_watermarks

pytestmark = [pytest.mark.db]

# Capture before monkeypatching ``etl.pipeline.uuid.uuid4``: that patch is
# applied to the shared ``uuid`` module, so a test helper must not rely on
# ``uuid.uuid4`` afterwards.
_REAL_UUID4 = uuid.uuid4

STUDENT_HEADER = "ma_sv,ho_ten,ngay_sinh,email,lop,khoa,updated_at"
BASE_STUDENTS = [
    "SV001,Nguyễn Văn An,2004-01-15,sv001@example.edu.vn,CNTT1,Công nghệ thông tin,2025-01-10 08:00:00",
    "SV002,Trần Thị Bình,2004-02-16,sv002@example.edu.vn,CNTT2,Kỹ thuật phần mềm,2025-01-10 09:00:00",
]
BASE_PAYMENTS = [
    ("GD000001", "SV001", "100000", "2025-01-05", "2024-HK1", "SUCCESS", "2025-01-10 08:00:00"),
    ("GD000002", "SV002", "200000", "2025-01-06", "2024-HK1", "SUCCESS", "2025-01-10 09:00:00"),
]
BASE_WATERMARK = datetime(2025, 1, 10, 9, 0, 0)


def _admin_credentials() -> tuple[str, str]:
    return (
        os.getenv("MYSQL_ADMIN_USER", "root"),
        os.getenv("MYSQL_ROOT_PASSWORD", "root_password"),
    )


def _split_statements(text: str) -> list[str]:
    # Full-line ``--`` comments may contain semicolons (the DDL files do).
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


def _insert_payment(
    settings: Settings,
    *,
    key: str,
    student: str,
    amount: str,
    paid_on: str,
    semester: str,
    status: str,
    updated_at: str,
) -> None:
    with source_connection(settings, autocommit=True) as connection:
        with connection.cursor() as cursor:
            cursor.execute(
                """
                INSERT INTO thanh_toan
                    (ma_giao_dich, ma_sinh_vien, so_tien, ngay_thanh_toan,
                     hoc_ky, trang_thai, updated_at)
                VALUES (%s, %s, %s, %s, %s, %s, %s)
                """,
                (key, student, amount, paid_on, semester, status, updated_at),
            )


def _write_students(path: Path, rows: list[str]) -> None:
    path.write_text(
        STUDENT_HEADER + "\n" + "\n".join(rows) + "\n",
        encoding="utf-8",
        newline="",
    )


@dataclass
class IncrementalEnv:
    settings: Settings
    students_csv: Path
    admin: pymysql.connections.Connection
    target_db: str
    source_db: str

    def add_payment(self, **kwargs: Any) -> None:
        _insert_payment(self.settings, **kwargs)

    def set_students(self, rows: list[str]) -> None:
        _write_students(self.students_csv, rows)


@pytest.fixture()
def incr_env() -> Iterator[IncrementalEnv]:
    base = load_settings(PROJECT_ROOT / "config" / "etl.yaml")
    suffix = uuid.uuid4().hex[:10]
    target_db = f"edu_dw_incr_{suffix}"
    source_db = f"payment_db_incr_{suffix}"
    admin_user, admin_password = _admin_credentials()

    try:
        admin = pymysql.connect(
            host=base.db.host,
            port=base.db.port,
            user=admin_user,
            password=admin_password,
            charset="utf8mb4",
            autocommit=True,
            connect_timeout=5,
        )
    except pymysql.MySQLError as exc:
        pytest.skip(f"MySQL admin connection unavailable: {exc}")

    tmp_dir = PROJECT_ROOT / "artifacts" / f"incr_test_{suffix}"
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

        students_csv = tmp_dir / "sinh_vien.csv"
        tmp_dir.mkdir(parents=True, exist_ok=True)
        _write_students(students_csv, BASE_STUDENTS)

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
                student_csv=students_csv,
                artifacts_dir=tmp_dir / "artifacts",
            ),
            batch_mode="full",
            incremental_overlap_seconds=0,
        )

        for row in BASE_PAYMENTS:
            _insert_payment(
                settings,
                key=row[0],
                student=row[1],
                amount=row[2],
                paid_on=row[3],
                semester=row[4],
                status=row[5],
                updated_at=row[6],
            )

        yield IncrementalEnv(
            settings=settings,
            students_csv=students_csv,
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
            shutil.rmtree(tmp_dir, ignore_errors=True)


def _run_batch(
    monkeypatch: pytest.MonkeyPatch,
    settings: Settings,
    *,
    incremental: bool | None,
    batch_id: str | None = None,
    **kwargs: Any,
) -> tuple[int, str]:
    batch_id = batch_id or str(_REAL_UUID4())
    monkeypatch.setattr(
        "etl.pipeline.uuid.uuid4", lambda: uuid.UUID(batch_id)
    )
    return run(settings=settings, incremental=incremental, **kwargs), batch_id


def _counts(settings: Settings) -> tuple[int, int]:
    with target_connection(settings) as connection:
        with connection.cursor() as cursor:
            cursor.execute("SELECT COUNT(*) AS n FROM dim_sinh_vien")
            dim = int(cursor.fetchone()["n"])
            cursor.execute("SELECT COUNT(*) AS n FROM fact_thanh_toan")
            fact = int(cursor.fetchone()["n"])
    return dim, fact


def _staging_counts(settings: Settings, batch_id: str) -> tuple[int, int]:
    with target_connection(settings) as connection:
        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT COUNT(*) AS n FROM stg_sinh_vien WHERE batch_id = %s",
                (batch_id,),
            )
            students = int(cursor.fetchone()["n"])
            cursor.execute(
                "SELECT COUNT(*) AS n FROM stg_thanh_toan WHERE batch_id = %s",
                (batch_id,),
            )
            payments = int(cursor.fetchone()["n"])
    return students, payments


def _read_counts_artifact(settings: Settings, batch_id: str) -> dict[str, Any]:
    path = (
        settings.paths.artifacts_dir / f"run_{batch_id}" / "counts.json"
    )
    return json.loads(path.read_text(encoding="utf-8"))


def test_full_mode_unchanged_and_records_watermark(
    incr_env: IncrementalEnv, monkeypatch: pytest.MonkeyPatch
) -> None:
    settings = incr_env.settings

    code, first_batch = _run_batch(
        monkeypatch, settings, incremental=False
    )
    assert code == 0
    batch = get_batch(first_batch, settings)
    assert batch is not None
    assert batch["status"] == "SUCCESS"
    assert batch["run_mode"] == "FULL"
    assert batch["extracted"] == 4
    assert batch["inserted"] == 4

    watermarks = read_watermarks(settings)
    assert watermarks[STUDENTS_SOURCE] == BASE_WATERMARK
    assert watermarks[PAYMENTS_SOURCE] == BASE_WATERMARK
    assert _counts(settings) == (2, 2)

    # A second full snapshot still extracts every source row; the watermark
    # does not narrow a full run.
    code, second_batch = _run_batch(
        monkeypatch, settings, incremental=False
    )
    assert code == 0
    second = get_batch(second_batch, settings)
    assert second is not None
    assert second["run_mode"] == "FULL"
    assert second["extracted"] == 4
    assert second["inserted"] == 0
    assert second["updated"] == 0
    assert _counts(settings) == (2, 2)


def test_first_incremental_run_without_watermark_behaves_as_full(
    incr_env: IncrementalEnv, monkeypatch: pytest.MonkeyPatch
) -> None:
    # batch.mode from config is honoured when the CLI flag is absent
    # (incremental=None).
    settings = replace(incr_env.settings, batch_mode="incremental")

    code, batch_id = _run_batch(monkeypatch, settings, incremental=None)
    assert code == 0
    batch = get_batch(batch_id, settings)
    assert batch is not None
    assert batch["status"] == "SUCCESS"
    assert batch["run_mode"] == "INCREMENTAL"
    assert batch["extracted"] == 4, "no watermark yet -> full snapshot"
    assert batch["inserted"] == 4
    assert read_watermarks(settings)[STUDENTS_SOURCE] == BASE_WATERMARK


def test_incremental_selects_only_newer_rows(
    incr_env: IncrementalEnv, monkeypatch: pytest.MonkeyPatch
) -> None:
    settings = incr_env.settings
    code, _ = _run_batch(monkeypatch, settings, incremental=False)
    assert code == 0

    incr_env.set_students(
        [
            *BASE_STUDENTS,
            "SV003,Lê Hữu Chi,2004-03-17,sv003@example.edu.vn,HTTT1,Hệ thống thông tin,2025-01-20 08:00:00",
        ]
    )
    incr_env.add_payment(
        key="GD000003",
        student="SV003",
        amount="300000",
        paid_on="2025-01-18",
        semester="2024-HK1",
        status="SUCCESS",
        updated_at="2025-01-20 08:00:00",
    )

    code, batch_id = _run_batch(
        monkeypatch, settings, incremental=True
    )
    assert code == 0
    batch = get_batch(batch_id, settings)
    assert batch is not None
    assert batch["status"] == "SUCCESS"
    assert batch["run_mode"] == "INCREMENTAL"
    assert batch["extracted"] == 2
    assert batch["inserted"] == 2
    assert batch["updated"] == 0
    assert _staging_counts(settings, batch_id) == (1, 1)

    counts = _read_counts_artifact(settings, batch_id)
    assert counts["students"] == {"input": 1, "valid": 1, "rejected": 0}
    assert counts["payments"] == {"input": 1, "valid": 1, "rejected": 0}
    assert _counts(settings) == (3, 3)

    watermarks = read_watermarks(settings)
    expected = datetime(2025, 1, 20, 8, 0, 0)
    assert watermarks[STUDENTS_SOURCE] == expected
    assert watermarks[PAYMENTS_SOURCE] == expected


def test_watermark_not_advanced_when_batch_fails(
    incr_env: IncrementalEnv, monkeypatch: pytest.MonkeyPatch
) -> None:
    settings = incr_env.settings
    code, _ = _run_batch(monkeypatch, settings, incremental=False)
    assert code == 0
    assert _counts(settings) == (2, 2)

    incr_env.set_students(
        [
            *BASE_STUDENTS,
            "SV004,Đặng Minh Trung,2004-04-18,sv004@example.edu.vn,CNTT2,An toàn thông tin,2025-01-21 08:00:00",
        ]
    )
    incr_env.add_payment(
        key="GD000004",
        student="SV004",
        amount="400000",
        paid_on="2025-01-19",
        semester="2024-HK1",
        status="SUCCESS",
        updated_at="2025-01-21 08:00:00",
    )

    code, batch_id = _run_batch(
        monkeypatch,
        settings,
        incremental=True,
        chaos="target_down",
    )
    assert code == 1
    batch = get_batch(batch_id, settings)
    assert batch is not None
    assert batch["status"] == "FAILED"
    assert _counts(settings) == (2, 2), "failed load must not change dim/fact"

    watermarks = read_watermarks(settings)
    assert watermarks[STUDENTS_SOURCE] == BASE_WATERMARK
    assert watermarks[PAYMENTS_SOURCE] == BASE_WATERMARK


def test_late_arriving_older_row_is_excluded_then_reconciled_by_full(
    incr_env: IncrementalEnv, monkeypatch: pytest.MonkeyPatch
) -> None:
    settings = incr_env.settings
    code, _ = _run_batch(monkeypatch, settings, incremental=False)
    assert code == 0

    # A row that arrives late but carries an updated_at older than the last
    # successful watermark. Strict incremental mode leaves it out by contract.
    incr_env.set_students(
        [
            *BASE_STUDENTS,
            "SV005,Hoàng Thị Muộn,2004-05-19,sv005@example.edu.vn,CNTT1,Công nghệ thông tin,2025-01-05 08:00:00",
        ]
    )
    incr_env.add_payment(
        key="GD000005",
        student="SV005",
        amount="500000",
        paid_on="2025-01-02",
        semester="2024-HK1",
        status="SUCCESS",
        updated_at="2025-01-05 08:00:00",
    )

    code, incr_batch = _run_batch(
        monkeypatch, settings, incremental=True
    )
    assert code == 0
    batch = get_batch(incr_batch, settings)
    assert batch is not None
    assert batch["extracted"] == 0
    assert batch["inserted"] == 0
    assert _counts(settings) == (2, 2)
    assert read_watermarks(settings)[STUDENTS_SOURCE] == BASE_WATERMARK

    # Documented recovery: a full snapshot reconciles the late arrival.
    code, full_batch = _run_batch(
        monkeypatch, settings, incremental=False
    )
    assert code == 0
    full = get_batch(full_batch, settings)
    assert full is not None
    assert full["extracted"] == 6
    assert full["inserted"] == 2
    assert _counts(settings) == (3, 3)
    # The full snapshot cannot move the watermark past its true max.
    assert read_watermarks(settings)[STUDENTS_SOURCE] == BASE_WATERMARK


def test_overlap_window_re_extracts_late_arrivals(
    incr_env: IncrementalEnv, monkeypatch: pytest.MonkeyPatch
) -> None:
    settings = replace(
        incr_env.settings,
        incremental_overlap_seconds=7 * 24 * 3600,
    )
    code, _ = _run_batch(monkeypatch, settings, incremental=False)
    assert code == 0

    incr_env.set_students(
        [
            *BASE_STUDENTS,
            "SV006,Lê Văn Trễ,2004-06-20,sv006@example.edu.vn,CNTT2,Kỹ thuật phần mềm,2025-01-05 08:00:00",
        ]
    )
    incr_env.add_payment(
        key="GD000006",
        student="SV006",
        amount="600000",
        paid_on="2025-01-03",
        semester="2024-HK1",
        status="SUCCESS",
        updated_at="2025-01-05 08:00:00",
    )

    code, batch_id = _run_batch(
        monkeypatch, settings, incremental=True
    )
    assert code == 0
    batch = get_batch(batch_id, settings)
    assert batch is not None
    # The window re-includes the two base rows (08:00/09:00 are after the
    # 2025-01-03 09:00 boundary) plus the late row. The load de-duplicates the
    # repeats: inserted=2, skipped=4 with STALE_RECORD accounting.
    assert batch["extracted"] == 6
    assert batch["inserted"] == 2
    assert batch["skipped"] == 4
    assert batch["rejected"] == 4
    assert _counts(settings) == (3, 3)
    # Monotonic: re-processing older rows must not move the watermark back.
    assert read_watermarks(settings)[STUDENTS_SOURCE] == BASE_WATERMARK


def test_repeat_incremental_run_inserts_nothing_new(
    incr_env: IncrementalEnv, monkeypatch: pytest.MonkeyPatch
) -> None:
    settings = incr_env.settings
    code, _ = _run_batch(monkeypatch, settings, incremental=False)
    assert code == 0

    incr_env.add_payment(
        key="GD000007",
        student="SV001",
        amount="700000",
        paid_on="2025-01-20",
        semester="2024-HK1",
        status="SUCCESS",
        updated_at="2025-01-20 08:00:00",
    )
    code, first_incr = _run_batch(
        monkeypatch, settings, incremental=True
    )
    assert code == 0
    first = get_batch(first_incr, settings)
    assert first is not None
    assert first["inserted"] == 1
    watermark = read_watermarks(settings)[PAYMENTS_SOURCE]

    code, second_incr = _run_batch(
        monkeypatch, settings, incremental=True
    )
    assert code == 0
    second = get_batch(second_incr, settings)
    assert second is not None
    assert second["extracted"] == 0
    assert second["inserted"] == 0
    assert second["updated"] == 0
    assert second["skipped"] == 0
    assert _staging_counts(settings, second_incr) == (0, 0)
    assert read_watermarks(settings)[PAYMENTS_SOURCE] == watermark
    assert _counts(settings) == (2, 3)


def test_config_mode_overlap_and_cli_flag(tmp_path: Path) -> None:
    config_text = (
        PROJECT_ROOT / "config" / "etl.yaml"
    ).read_text(encoding="utf-8")
    config_text = config_text.replace("mode: full", "mode: incremental")
    config_text = config_text.replace("overlap_seconds: 0", "overlap_seconds: 60")
    config_path = tmp_path / "etl_incremental.yaml"
    config_path.write_text(config_text, encoding="utf-8")

    settings = load_settings(config_path)
    assert settings.batch_mode == "incremental"
    assert settings.incremental_overlap_seconds == 60

    args = build_parser().parse_args(["run", "--incremental"])
    assert args.command == "run"
    assert args.incremental is True


def test_invalid_batch_mode_is_rejected(tmp_path: Path) -> None:
    config_text = (
        PROJECT_ROOT / "config" / "etl.yaml"
    ).read_text(encoding="utf-8")
    config_path = tmp_path / "etl_bad_mode.yaml"
    config_path.write_text(
        config_text.replace("mode: full", "mode: sometimes"),
        encoding="utf-8",
    )

    with pytest.raises(ConfigError, match="batch.mode must be one of"):
        load_settings(config_path)
