"""Regression: batched load must match the old per-row pipeline exactly.

This is an end-to-end equivalence test for the performance work on
``etl/load.py``. It runs the real pipeline twice on the same larger fixture in
two throw-away ``*_bench`` schemas:

1. with the new chunked ``load_students`` / ``load_payments``;
2. with a reference per-row implementation (the pre-optimization algorithm).

Both runs start from an identical pre-loaded warehouse state (a mix of older
rows to update, newer rows to skip and absent keys to insert), then the test
compares ``counts.json``, ``dq_report.json``, every ``dim_sinh_vien`` /
``fact_thanh_toan`` row, and every ``etl_reject`` row.

The schemas are isolated and dropped afterwards; the shared ``payment_db`` and
``edu_dw`` schemas are never touched by this test.
"""

from __future__ import annotations

import argparse
import json
import uuid
from datetime import date, datetime
from pathlib import Path
from typing import Any

import pymysql
import pytest

from etl import load as load_mod
from etl.config import Settings, load_settings
from etl.db import target_connection
from etl.errors import LoadError
from etl.models import LoadStats
from etl.pipeline import run
from scripts.benchmark import (
    build_payments,
    build_students,
    create_schemas,
    drop_schemas,
    load_source_payments,
    write_payments_csv,
    write_students_csv,
    _write_bench_config,
)

pytestmark = [pytest.mark.integration, pytest.mark.usefixtures("database")]

SEED = 42
STUDENT_COUNT = 150
PAYMENT_COUNT = 3_000

_OLD_TIMESTAMP = datetime(2020, 1, 1, 8, 0, 0)
_NEW_TIMESTAMP = datetime(2030, 1, 1, 8, 0, 0)


# ---------------------------------------------------------------------------
# Reference implementation: the pre-optimization per-row load
# ---------------------------------------------------------------------------


def _reference_load_students(
    students: list[Any],
    batch_id: str,
    settings: Settings | None = None,
    connection: Any | None = None,
) -> LoadStats:
    stale: list[Any] = []

    def operation(conn: Any) -> LoadStats:
        stats = LoadStats()
        versions = load_mod._fetch_student_versions(conn)
        for student in students:
            if student.ma_sv not in versions:
                with conn.cursor() as cursor:
                    cursor.execute(
                        load_mod._STUDENT_INSERT_SQL,
                        load_mod._student_insert_row(student, batch_id),
                    )
                versions[student.ma_sv] = student.source_updated_at
                stats.inserted += 1
                continue

            existing = versions[student.ma_sv]
            if load_mod._is_stale(student.source_updated_at, existing):
                stats.skipped += 1
                stale.append(
                    load_mod._stale_reject(
                        source="CSV",
                        raw=student.model_dump(mode="json"),
                        incoming=student.source_updated_at,
                        existing=existing,
                    )
                )
                continue

            with conn.cursor() as cursor:
                cursor.execute(
                    load_mod._STUDENT_UPDATE_SQL,
                    load_mod._student_update_row(student, batch_id),
                )
            versions[student.ma_sv] = student.source_updated_at
            stats.updated += 1
        return stats

    stats = load_mod._in_own_transaction(
        operation, settings, connection, "load students", batch_id
    )
    load_mod._write_stale_rejects(stale, batch_id, settings)
    return stats


def _reference_load_payments(
    payments: list[Any],
    batch_id: str,
    settings: Settings | None = None,
    connection: Any | None = None,
) -> LoadStats:
    stale: list[Any] = []

    def operation(conn: Any) -> LoadStats:
        stats = LoadStats()
        versions = load_mod._fetch_payment_versions(conn)
        student_keys = load_mod._fetch_student_keys(conn)
        for payment in payments:
            student_sk = student_keys.get(payment.ma_sv)
            if student_sk is None:
                raise LoadError(
                    f"Missing student_sk for {payment.ma_sv} "
                    f"(payment {payment.ma_giao_dich})"
                )

            if payment.ma_giao_dich not in versions:
                with conn.cursor() as cursor:
                    cursor.execute(
                        load_mod._PAYMENT_INSERT_SQL,
                        load_mod._payment_insert_row(payment, student_sk, batch_id),
                    )
                versions[payment.ma_giao_dich] = payment.source_updated_at
                stats.inserted += 1
                continue

            existing = versions[payment.ma_giao_dich]
            if load_mod._is_stale(payment.source_updated_at, existing):
                stats.skipped += 1
                stale.append(
                    load_mod._stale_reject(
                        source="MYSQL",
                        raw=payment.model_dump(mode="json"),
                        incoming=payment.source_updated_at,
                        existing=existing,
                    )
                )
                continue

            with conn.cursor() as cursor:
                cursor.execute(
                    load_mod._PAYMENT_UPDATE_SQL,
                    load_mod._payment_update_row(payment, student_sk, batch_id),
                )
            versions[payment.ma_giao_dich] = payment.source_updated_at
            stats.updated += 1
        return stats

    stats = load_mod._in_own_transaction(
        operation, settings, connection, "load payments", batch_id
    )
    load_mod._write_stale_rejects(stale, batch_id, settings)
    return stats


# ---------------------------------------------------------------------------
# Fixture, warehouse pre-load and snapshots
# ---------------------------------------------------------------------------


def _preload_warehouse(settings: Settings) -> None:
    """Seed a deterministic mix of update/skip/insert cases for both tables."""
    with target_connection(settings) as connection:
        with connection.cursor() as cursor:
            student_rows = [
                (
                    f"SV{index:03d}",
                    "Preload Student",
                    date(2000, 1, 1),
                    None,
                    None,
                    None,
                    _OLD_TIMESTAMP if index % 4 == 1 else _NEW_TIMESTAMP,
                    "preload",
                )
                for index in range(1, STUDENT_COUNT + 1)
                if index % 4 in (1, 3)
            ]
            cursor.executemany(
                "INSERT INTO dim_sinh_vien "
                "(ma_sv, ho_ten, ngay_sinh, email, lop, khoa, "
                " source_updated_at, etl_batch_id) "
                "VALUES (%s, %s, %s, %s, %s, %s, %s, %s)",
                student_rows,
            )
            cursor.execute(
                "SELECT student_sk FROM dim_sinh_vien WHERE ma_sv = 'SV001'"
            )
            student_sk = int(cursor.fetchone()["student_sk"])

            payment_rows = [
                (
                    f"GD{index:06d}",
                    student_sk,
                    1_000_000,
                    date(2024, 1, 1),
                    "2024-HK1",
                    "SUCCESS",
                    _OLD_TIMESTAMP if index % 4 == 1 else _NEW_TIMESTAMP,
                    "preload",
                )
                for index in range(1, PAYMENT_COUNT + 1)
                if index % 4 in (1, 3)
            ]
            cursor.executemany(
                "INSERT INTO fact_thanh_toan "
                "(ma_giao_dich, student_sk, so_tien, ngay_thanh_toan, hoc_ky, "
                " trang_thai, source_updated_at, etl_batch_id) "
                "VALUES (%s, %s, %s, %s, %s, %s, %s, %s)",
                payment_rows,
            )


def _snapshot(settings: Settings) -> dict[str, Any]:
    with target_connection(settings) as connection:
        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT student_sk, ma_sv, ho_ten, ngay_sinh, email, lop, khoa, "
                "source_updated_at FROM dim_sinh_vien ORDER BY student_sk"
            )
            dim = cursor.fetchall()
            cursor.execute(
                "SELECT payment_sk, ma_giao_dich, student_sk, so_tien, "
                "ngay_thanh_toan, hoc_ky, trang_thai, source_updated_at "
                "FROM fact_thanh_toan ORDER BY payment_sk"
            )
            fact = cursor.fetchall()
            cursor.execute(
                "SELECT source, row_no, raw_record, rule_code, reason, disposition "
                "FROM etl_reject ORDER BY reject_id"
            )
            rejects = cursor.fetchall()
            cursor.execute(
                "SELECT status, run_mode, source_file_hash, extracted, valid, "
                "rejected, inserted, updated, skipped, error_message "
                "FROM etl_batch ORDER BY started_at"
            )
            batches = cursor.fetchall()
    return {
        "dim": dim,
        "fact": fact,
        "rejects": rejects,
        "batches": batches,
    }


def _run_once(settings: Settings, monkeypatch: pytest.MonkeyPatch | None) -> dict[str, Any]:
    if monkeypatch is not None:
        monkeypatch.setattr("etl.pipeline.load_students", _reference_load_students)
        monkeypatch.setattr("etl.pipeline.load_payments", _reference_load_payments)
    assert run(settings=settings) == 0

    run_dirs = sorted(
        settings.paths.artifacts_dir.glob("run_*"),
        key=lambda path: path.stat().st_mtime,
    )
    assert run_dirs, "pipeline did not write an artifact directory"
    run_dir = run_dirs[-1]
    return {
        "counts": json.loads((run_dir / "counts.json").read_text(encoding="utf-8")),
        "dq_report": json.loads(
            (run_dir / "dq_report.json").read_text(encoding="utf-8")
        ),
        "warehouse": _snapshot(settings),
    }


def test_batched_load_matches_per_row_pipeline_on_larger_fixture(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    token = uuid.uuid4().hex[:8]
    source_db = f"payment_db_{token}_bench"
    target_db = f"edu_dw_{token}_bench"
    admin_args = argparse.Namespace(admin_user="root", admin_password=None)

    student_rows = build_students(STUDENT_COUNT, SEED)
    payment_rows = build_payments(PAYMENT_COUNT, STUDENT_COUNT, SEED)
    student_csv = tmp_path / "data" / "students.csv"
    write_students_csv(student_rows, student_csv)
    write_payments_csv(payment_rows, tmp_path / "data" / "payments.csv")

    base_settings = load_settings()
    try:
        create_schemas(base_settings, admin_args, source_db, target_db)
    except SystemExit as exc:  # no admin credentials for the throw-away schemas
        pytest.skip(f"cannot bootstrap isolated bench schemas: {exc}")

    monkeypatch.setenv("SOURCE_DB", source_db)
    monkeypatch.setenv("TARGET_DB", target_db)
    config_path = _write_bench_config(
        tmp_path / "bench", student_csv, tmp_path / "artifacts"
    )
    settings = load_settings(config_path)

    try:
        # Run 1: the optimized, chunked load.
        _preload_warehouse(settings)
        load_source_payments(settings, source_db, payment_rows)
        optimized = _run_once(settings, monkeypatch=None)

        # Run 2: the reference per-row load on a byte-identical fixture.
        create_schemas(base_settings, admin_args, source_db, target_db)
        _preload_warehouse(settings)
        load_source_payments(settings, source_db, payment_rows)
        reference = _run_once(settings, monkeypatch=monkeypatch)

        assert optimized["counts"] == reference["counts"]
        assert optimized["dq_report"] == reference["dq_report"]
        assert optimized["warehouse"] == reference["warehouse"]
    finally:
        monkeypatch.delenv("SOURCE_DB", raising=False)
        monkeypatch.delenv("TARGET_DB", raising=False)
        drop_schemas(base_settings, admin_args, source_db, target_db)
