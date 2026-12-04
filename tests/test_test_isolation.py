"""Regression coverage for fixture ownership and real database restoration."""
from __future__ import annotations

import pytest

from etl.db import target_connection
from etl.pipeline import run
from tests.db_isolation import preserve_database, snapshot, source_table
from tests.test_chaos import test_normal_run_writes_no_chaos_key as normal_run

pytestmark = pytest.mark.integration


def test_chaos_cleanup_preserves_batch_lineage(settings, monkeypatch):
    with target_connection(settings, autocommit=True) as connection:
        before = snapshot(connection, settings)
    with preserve_database(settings):
        normal_run(settings, monkeypatch)
        with target_connection(settings) as connection:
            with connection.cursor() as cursor:
                cursor.execute('SELECT COUNT(*) AS n FROM etl_watermark w LEFT JOIN etl_batch b ON w.last_batch_id=b.batch_id WHERE w.last_batch_id IS NOT NULL AND b.batch_id IS NULL')
                assert cursor.fetchone()['n'] == 0
    with target_connection(settings, autocommit=True) as connection:
        after = snapshot(connection, settings)
        for table in ("dim_sinh_vien", "fact_thanh_toan"):
            with connection.cursor() as cursor:
                cursor.execute(
                    f"SELECT COUNT(*) AS n FROM {table} t LEFT JOIN etl_batch b "
                    "ON t.etl_batch_id = b.batch_id WHERE b.batch_id IS NULL"
                )
                assert cursor.fetchone()["n"] == 0
    assert after == before


def test_restoration_preserves_existing_content_after_failure(settings):
    assert run(settings) == 0
    with target_connection(settings, autocommit=True) as connection:
        before = snapshot(connection, settings)
    with pytest.raises(RuntimeError, match="fixture fault"):
        with preserve_database(settings):
            with target_connection(settings, autocommit=True) as connection:
                with connection.cursor() as cursor:
                    cursor.execute("UPDATE dim_sinh_vien SET ho_ten='Changed by test' WHERE ma_sv='SV005'")
                    cursor.execute("UPDATE fact_thanh_toan SET so_tien=so_tien+1 WHERE ma_giao_dich='GD000005'")
                    cursor.execute(f"UPDATE {source_table(settings)} SET so_tien='7' WHERE id=1")
                    cursor.execute("DELETE FROM etl_reject")
                assert snapshot(connection, settings) != before
            raise RuntimeError("fixture fault")
    with target_connection(settings, autocommit=True) as connection:
        assert snapshot(connection, settings) == before


@pytest.mark.parametrize('mutation', ['create', 'update', 'failure'])
def test_watermark_state_is_restored_with_its_batch(settings, mutation):
    assert run(settings) == 0
    with target_connection(settings, autocommit=True) as connection:
        if mutation == 'create':
            with connection.cursor() as cursor:
                cursor.execute('DELETE FROM etl_watermark')
        before = snapshot(connection, settings)
    def change():
        with preserve_database(settings):
            with target_connection(settings, autocommit=True) as connection:
                with connection.cursor() as cursor:
                    cursor.execute("INSERT INTO etl_watermark (source_name,watermark_at,last_batch_id) SELECT 'students','2030-01-01',batch_id FROM etl_batch LIMIT 1 ON DUPLICATE KEY UPDATE watermark_at='2030-01-01'")
                assert snapshot(connection, settings) != before
            if mutation == 'failure':
                raise RuntimeError('watermark fixture fault')
    if mutation == 'failure':
        with pytest.raises(RuntimeError, match='watermark fixture fault'):
            change()
    else:
        change()
    with target_connection(settings, autocommit=True) as connection:
        assert snapshot(connection, settings) == before
