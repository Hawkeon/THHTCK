"""Save and restore data in a database explicitly owned by the test process.

The caller must opt in to exclusive use of BOTH configured schemas. This is
test infrastructure, never a cleanup mechanism for the shared demo database.
Rows (including surrogate keys, timestamps and audit rows) are restored without
TRUNCATE, schema changes, or disabling foreign keys.
"""
from __future__ import annotations

from contextlib import contextmanager
import re
from typing import Any

from etl.config import Settings
from etl.db import target_connection, transaction

# Parents before children for restore; the reverse order is safe for DELETE.
TARGET_TABLES = (
    "etl_batch", "dim_sinh_vien", "fact_thanh_toan",
    "stg_sinh_vien", "stg_thanh_toan", "etl_reject", "etl_watermark",
)
KEYS = {
    "etl_batch": "batch_id", "dim_sinh_vien": "student_sk",
    "fact_thanh_toan": "payment_sk", "stg_sinh_vien": "stg_id",
    "stg_thanh_toan": "stg_id", "etl_reject": "reject_id",
    "etl_watermark": "source_name",
}


def source_table(settings: Settings) -> str:
    name = settings.db.source_db
    if not re.fullmatch(r"[A-Za-z0-9_]+", name):
        raise ValueError("Test source schema must be a simple SQL identifier")
    return f"`{name}`.`thanh_toan`"


def snapshot(connection: Any, settings: Settings) -> dict[str, list[dict]]:
    with connection.cursor() as cursor:
        result = {}
        for table in TARGET_TABLES:
            cursor.execute(f"SELECT * FROM {table} ORDER BY {KEYS[table]}")
            result[table] = list(cursor.fetchall())
        cursor.execute(f"SELECT * FROM {source_table(settings)} ORDER BY id")
        result["source"] = list(cursor.fetchall())
    return result


def _insert_rows(cursor: Any, table: str, rows: list[dict]) -> None:
    if not rows:
        return
    columns = tuple(rows[0])
    names = ",".join(f"`{column}`" for column in columns)
    placeholders = ",".join(["%s"] * len(columns))
    cursor.executemany(
        f"INSERT INTO {table} ({names}) VALUES ({placeholders})",
        [tuple(row[column] for column in columns) for row in rows],
    )


def restore(connection: Any, settings: Settings, before: dict) -> None:
    with transaction(connection):
        with connection.cursor() as cursor:
            for table in reversed(TARGET_TABLES):
                cursor.execute(f"DELETE FROM {table}")
            for table in TARGET_TABLES:
                _insert_rows(cursor, table, before[table])
            # Source edits must not leak into the next test either.
            cursor.execute(f"SELECT * FROM {source_table(settings)} ORDER BY id")
            if list(cursor.fetchall()) != before["source"]:
                cursor.execute(f"DELETE FROM {source_table(settings)}")
                _insert_rows(cursor, source_table(settings), before["source"])


@contextmanager
def preserve_database(settings: Settings):
    """Restore the owned fixture environment even when a test raises."""
    with target_connection(settings, autocommit=True) as connection:
        before = snapshot(connection, settings)
        try:
            yield before
        finally:
            restore(connection, settings, before)
            assert snapshot(connection, settings) == before, "Database fixture leaked data"
