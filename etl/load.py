"""Load layer. Owner: C.

Writes to edu_dw. All writes must be idempotent: upsert by business key,
never truncate tables to "fix" a rerun.

Transaction ownership:

- ``load_rejects`` opens its own autocommit connection so reject rows survive
  a later rollback of the dim/fact transaction.
- ``load_students`` / ``load_payments`` accept an optional ``connection``.
  When it is provided the caller owns the transaction: this module never
  commits, rolls back or closes that connection.
- Load-time ``STALE_RECORD`` rejects are written at the end of each load call
  through a separate autocommit connection (same pattern as ``load_rejects``),
  never on the caller's dim/fact transaction. They therefore survive any later
  failure of that transaction (supersedes decision-log D16). The pipeline reads
  them back with ``get_stale_rejects`` after the transaction commits so
  ``dq_report`` / ``rejects.csv`` / ``etl_batch.rejected`` agree with
  ``etl_reject``.
"""

from __future__ import annotations

import json
from collections import Counter
from collections.abc import Callable, Iterable, Sequence
from datetime import datetime
from typing import Any

import pymysql

from .config import Settings, get_settings
from .db import target_connection, transaction
from .errors import LoadError
from .logging import get_logger
from .models import LoadStats, PaymentCanonical, RejectRecord, StudentCanonical

logger = get_logger(__name__)

# Rows per executemany round trip. Small enough to stay well under
# max_allowed_packet for the widest row (payments), large enough that a
# 100k-row load is a couple of dozen round trips instead of 100k.
_BATCH_SIZE = 1000

_REJECT_INSERT_SQL = """
    INSERT INTO etl_reject
        (batch_id, source, row_no, raw_record, rule_code, reason, disposition)
    VALUES (%s, %s, %s, %s, %s, %s, %s)
"""

_STUDENT_INSERT_SQL = """
    INSERT INTO dim_sinh_vien
        (ma_sv, ho_ten, ngay_sinh, email, lop, khoa, source_updated_at, etl_batch_id)
    VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
"""

_STUDENT_UPDATE_SQL = """
    UPDATE dim_sinh_vien
    SET ho_ten = %s,
        ngay_sinh = %s,
        email = %s,
        lop = %s,
        khoa = %s,
        source_updated_at = %s,
        etl_batch_id = %s
    WHERE ma_sv = %s
"""

_PAYMENT_INSERT_SQL = """
    INSERT INTO fact_thanh_toan
        (ma_giao_dich, student_sk, so_tien, ngay_thanh_toan, hoc_ky,
         trang_thai, source_updated_at, etl_batch_id)
    VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
"""

_PAYMENT_UPDATE_SQL = """
    UPDATE fact_thanh_toan
    SET student_sk = %s,
        so_tien = %s,
        ngay_thanh_toan = %s,
        hoc_ky = %s,
        trang_thai = %s,
        source_updated_at = %s,
        etl_batch_id = %s
    WHERE ma_giao_dich = %s
"""

_SELECT_STUDENT_VERSIONS_SQL = "SELECT ma_sv, source_updated_at FROM dim_sinh_vien"

_SELECT_STUDENT_KEYS_SQL = "SELECT ma_sv, student_sk FROM dim_sinh_vien"

_SELECT_PAYMENT_VERSIONS_SQL = (
    "SELECT ma_giao_dich, source_updated_at FROM fact_thanh_toan"
)

_SELECT_EXISTING_STUDENT_IDS_SQL = "SELECT ma_sv FROM dim_sinh_vien"

_SELECT_STALE_REJECTS_SQL = """
    SELECT source, row_no, raw_record, rule_code, reason, disposition
    FROM etl_reject
    WHERE batch_id = %s AND rule_code = 'STALE_RECORD'
    ORDER BY reject_id
"""


def _dumps(value: Any) -> str:
    """Serialize reject raw data, tolerating dates/decimals from upstream."""
    return json.dumps(value, ensure_ascii=False, default=str)


def _is_stale(incoming: datetime | None, existing: datetime | None) -> bool:
    """Return True when the incoming record must not overwrite the stored one.

    Rules from docs/contracts.md §10.3:
    - both NULL -> skip (avoid a repeated no-op update);
    - incoming NULL, stored value -> skip;
    - stored NULL, incoming value -> update;
    - incoming <= stored -> skip (older or equal version).
    """
    if incoming is None:
        return True
    if existing is None:
        return False
    return incoming <= existing


def _stale_reason(incoming: datetime | None, existing: datetime | None) -> str:
    if incoming is None and existing is None:
        return "Incoming and existing source_updated_at are both NULL; keeping existing row"
    if incoming is None:
        return (
            "Incoming source_updated_at is NULL; "
            f"existing {existing} is kept"
        )
    return (
        f"Incoming source_updated_at {incoming} is not newer than existing {existing}"
    )


def _stale_reject(
    *,
    source: str,
    raw: dict[str, Any],
    incoming: datetime | None,
    existing: datetime | None,
) -> RejectRecord:
    return RejectRecord(
        source=source,
        raw=raw,
        rule_code="STALE_RECORD",
        reason=_stale_reason(incoming, existing)[:255],
        disposition="SKIPPED",
        row_no=None,  # canonical records carry no source row number
    )


def _load_rejects_impl(
    connection: Any,
    rejects: list[RejectRecord],
    batch_id: str,
) -> int:
    rows = [
        (
            batch_id,
            reject.source,
            reject.row_no,
            _dumps(reject.raw),
            reject.rule_code,
            reject.reason[:255],
            reject.disposition,
        )
        for reject in rejects
    ]
    with connection.cursor() as cursor:
        cursor.executemany(_REJECT_INSERT_SQL, rows)
    return len(rows)


def _fetch_student_versions(connection: Any) -> dict[str, datetime | None]:
    with connection.cursor() as cursor:
        cursor.execute(_SELECT_STUDENT_VERSIONS_SQL)
        return {row["ma_sv"]: row["source_updated_at"] for row in cursor.fetchall()}


def _fetch_student_keys(connection: Any) -> dict[str, int]:
    with connection.cursor() as cursor:
        cursor.execute(_SELECT_STUDENT_KEYS_SQL)
        return {row["ma_sv"]: row["student_sk"] for row in cursor.fetchall()}


def _fetch_payment_versions(connection: Any) -> dict[str, datetime | None]:
    with connection.cursor() as cursor:
        cursor.execute(_SELECT_PAYMENT_VERSIONS_SQL)
        return {
            row["ma_giao_dich"]: row["source_updated_at"]
            for row in cursor.fetchall()
        }


def _student_insert_row(
    student: StudentCanonical,
    batch_id: str,
) -> tuple[Any, ...]:
    return (
        student.ma_sv,
        student.ho_ten,
        student.ngay_sinh,
        student.email,
        student.lop,
        student.khoa,
        student.source_updated_at,
        batch_id,
    )


def _student_update_row(
    student: StudentCanonical,
    batch_id: str,
) -> tuple[Any, ...]:
    return (
        student.ho_ten,
        student.ngay_sinh,
        student.email,
        student.lop,
        student.khoa,
        student.source_updated_at,
        batch_id,
        student.ma_sv,
    )


def _payment_insert_row(
    payment: PaymentCanonical,
    student_sk: int,
    batch_id: str,
) -> tuple[Any, ...]:
    return (
        payment.ma_giao_dich,
        student_sk,
        payment.so_tien,
        payment.ngay_thanh_toan,
        payment.hoc_ky,
        payment.trang_thai,
        payment.source_updated_at,
        batch_id,
    )


def _payment_update_row(
    payment: PaymentCanonical,
    student_sk: int,
    batch_id: str,
) -> tuple[Any, ...]:
    return (
        student_sk,
        payment.so_tien,
        payment.ngay_thanh_toan,
        payment.hoc_ky,
        payment.trang_thai,
        payment.source_updated_at,
        batch_id,
        payment.ma_giao_dich,
    )


def _executemany_chunks(
    connection: Any,
    sql: str,
    rows: Sequence[tuple[Any, ...]],
) -> None:
    """Run ``rows`` through executemany in bounded chunks."""
    for start in range(0, len(rows), _BATCH_SIZE):
        chunk = rows[start : start + _BATCH_SIZE]
        with connection.cursor() as cursor:
            cursor.executemany(sql, chunk)


def _execute_repeated_updates(
    connection: Any,
    sql: str,
    rows: Iterable[tuple[Any, ...]],
) -> None:
    """Preserve per-key operation order for keys repeated in one input list.

    The transform layer deduplicates business keys, so this path is only for
    direct callers that pass the same key twice: those updates must run in
    input order after the bulk insert of the first occurrence.
    """
    rows = list(rows)
    if not rows:
        return
    with connection.cursor() as cursor:
        for row in rows:
            cursor.execute(sql, row)


def _apply_students(
    connection: Any,
    students: list[StudentCanonical],
    batch_id: str,
) -> tuple[LoadStats, list[RejectRecord]]:
    stats = LoadStats()
    versions = _fetch_student_versions(connection)
    stale_rejects: list[RejectRecord] = []
    occurrences = Counter(student.ma_sv for student in students)

    insert_rows: list[tuple[Any, ...]] = []
    update_rows: list[tuple[Any, ...]] = []
    repeated_update_rows: list[tuple[Any, ...]] = []

    for student in students:
        if student.ma_sv not in versions:
            insert_rows.append(_student_insert_row(student, batch_id))
            versions[student.ma_sv] = student.source_updated_at
            stats.inserted += 1
            continue

        existing = versions[student.ma_sv]
        if _is_stale(student.source_updated_at, existing):
            stats.skipped += 1
            stale_rejects.append(
                _stale_reject(
                    source="CSV",
                    raw=student.model_dump(mode="json"),
                    incoming=student.source_updated_at,
                    existing=existing,
                )
            )
            continue

        update_row = _student_update_row(student, batch_id)
        if occurrences[student.ma_sv] > 1:
            repeated_update_rows.append(update_row)
        else:
            update_rows.append(update_row)
        versions[student.ma_sv] = student.source_updated_at
        stats.updated += 1

    _executemany_chunks(connection, _STUDENT_INSERT_SQL, insert_rows)
    _executemany_chunks(connection, _STUDENT_UPDATE_SQL, update_rows)
    _execute_repeated_updates(connection, _STUDENT_UPDATE_SQL, repeated_update_rows)
    return stats, stale_rejects


def _apply_payments(
    connection: Any,
    payments: list[PaymentCanonical],
    batch_id: str,
) -> tuple[LoadStats, list[RejectRecord]]:
    stats = LoadStats()
    versions = _fetch_payment_versions(connection)
    student_keys = _fetch_student_keys(connection)
    stale_rejects: list[RejectRecord] = []
    occurrences = Counter(payment.ma_giao_dich for payment in payments)

    insert_rows: list[tuple[Any, ...]] = []
    update_rows: list[tuple[Any, ...]] = []
    repeated_update_rows: list[tuple[Any, ...]] = []

    for payment in payments:
        student_sk = student_keys.get(payment.ma_sv)
        if student_sk is None:
            raise LoadError(
                f"Missing student_sk for {payment.ma_sv} "
                f"(payment {payment.ma_giao_dich})"
            )

        if payment.ma_giao_dich not in versions:
            insert_rows.append(_payment_insert_row(payment, student_sk, batch_id))
            versions[payment.ma_giao_dich] = payment.source_updated_at
            stats.inserted += 1
            continue

        existing = versions[payment.ma_giao_dich]
        if _is_stale(payment.source_updated_at, existing):
            stats.skipped += 1
            stale_rejects.append(
                _stale_reject(
                    source="MYSQL",
                    raw=payment.model_dump(mode="json"),
                    incoming=payment.source_updated_at,
                    existing=existing,
                )
            )
            continue

        update_row = _payment_update_row(payment, student_sk, batch_id)
        if occurrences[payment.ma_giao_dich] > 1:
            repeated_update_rows.append(update_row)
        else:
            update_rows.append(update_row)
        versions[payment.ma_giao_dich] = payment.source_updated_at
        stats.updated += 1

    _executemany_chunks(connection, _PAYMENT_INSERT_SQL, insert_rows)
    _executemany_chunks(connection, _PAYMENT_UPDATE_SQL, update_rows)
    _execute_repeated_updates(connection, _PAYMENT_UPDATE_SQL, repeated_update_rows)
    return stats, stale_rejects


def _in_own_transaction(
    operation: Callable[[Any], LoadStats],
    settings: Settings | None,
    connection: Any | None,
    operation_name: str,
    batch_id: str,
) -> LoadStats:
    if connection is not None:
        # Caller owns the transaction: do not commit, rollback or close.
        try:
            return operation(connection)
        except pymysql.MySQLError as exc:
            raise LoadError(
                f"Failed to {operation_name} for batch {batch_id}: {exc}"
            ) from exc

    resolved = settings or get_settings()
    with target_connection(resolved) as own_connection:
        with transaction(own_connection):
            try:
                return operation(own_connection)
            except pymysql.MySQLError as exc:
                raise LoadError(
                    f"Failed to {operation_name} for batch {batch_id}: {exc}"
                ) from exc


def load_rejects(
    rejects: list[RejectRecord],
    batch_id: str,
    settings: Settings | None = None,
) -> int:
    """Insert reject records using a separate autocommit connection.

    Returns the number of rows written. This connection is independent from
    the dim/fact transaction so rejects survive a later rollback.
    """
    if not rejects:
        return 0

    resolved = settings or get_settings()
    try:
        # Its own short transaction (independent of dim/fact), so a transient
        # retry cannot leave half the reject batch behind.
        with target_connection(resolved) as connection:
            with transaction(connection):
                written = _load_rejects_impl(connection, rejects, batch_id)
    except pymysql.MySQLError as exc:
        raise LoadError(
            f"Failed to write {len(rejects)} reject rows for batch {batch_id}: {exc}"
        ) from exc

    logger.info("Wrote %d reject rows for batch %s", written, batch_id)
    return written


def _write_stale_rejects(
    rejects: list[RejectRecord],
    batch_id: str,
    settings: Settings | None,
) -> int:
    """Persist load-time stale rejects on their own autocommit connection."""
    if not rejects:
        return 0
    return load_rejects(rejects, batch_id, settings)


def load_students(
    students: list[StudentCanonical],
    batch_id: str,
    settings: Settings | None = None,
    connection: Any | None = None,
) -> LoadStats:
    """Upsert dim_sinh_vien (SCD1), skipping records older than the stored version.

    Load-time STALE_RECORD rejects are written durably after the upserts, on a
    connection this module owns, so they survive a rollback of the caller's
    dim/fact transaction.
    """
    stale_rejects: list[RejectRecord] = []

    def operation(conn: Any) -> LoadStats:
        stats, rejects = _apply_students(conn, students, batch_id)
        stale_rejects.extend(rejects)
        return stats

    stats = _in_own_transaction(
        operation,
        settings,
        connection,
        "load students",
        batch_id,
    )
    _write_stale_rejects(stale_rejects, batch_id, settings)
    logger.info(
        "Students load: inserted=%d updated=%d skipped=%d",
        stats.inserted,
        stats.updated,
        stats.skipped,
    )
    return stats


def load_payments(
    payments: list[PaymentCanonical],
    batch_id: str,
    settings: Settings | None = None,
    connection: Any | None = None,
) -> LoadStats:
    """Upsert fact_thanh_toan by ma_giao_dich, resolving student_sk.

    Load-time STALE_RECORD rejects are written durably after the upserts, on a
    connection this module owns, so they survive a rollback of the caller's
    dim/fact transaction.
    """
    stale_rejects: list[RejectRecord] = []

    def operation(conn: Any) -> LoadStats:
        stats, rejects = _apply_payments(conn, payments, batch_id)
        stale_rejects.extend(rejects)
        return stats

    stats = _in_own_transaction(
        operation,
        settings,
        connection,
        "load payments",
        batch_id,
    )
    _write_stale_rejects(stale_rejects, batch_id, settings)
    logger.info(
        "Payments load: inserted=%d updated=%d skipped=%d",
        stats.inserted,
        stats.updated,
        stats.skipped,
    )
    return stats


def _parse_raw_record(value: Any) -> dict[str, Any]:
    """Turn the stored ``raw_record`` JSON text back into a mapping."""
    if isinstance(value, dict):
        return value
    try:
        parsed = json.loads(value or "{}")
    except (TypeError, ValueError):
        return {"raw_record": value}
    return parsed if isinstance(parsed, dict) else {"raw_record": parsed}


def get_stale_rejects(
    batch_id: str,
    settings: Settings | None = None,
) -> list[RejectRecord]:
    """Read back the batch's load-time STALE_RECORD rows from ``etl_reject``.

    The pipeline calls this after the dim/fact transaction commits so
    ``rejects.csv``, ``dq_report.reject_by_code`` and ``etl_batch.rejected``
    include the same stale rows that were written durably by the load.
    """
    resolved = settings or get_settings()
    try:
        with target_connection(resolved) as connection:
            with connection.cursor() as cursor:
                cursor.execute(_SELECT_STALE_REJECTS_SQL, (batch_id,))
                rows = cursor.fetchall()
    except pymysql.MySQLError as exc:
        raise LoadError(
            f"Failed to read stale rejects for batch {batch_id}: {exc}"
        ) from exc

    return [
        RejectRecord(
            source=row["source"],
            raw=_parse_raw_record(row["raw_record"]),
            rule_code=row["rule_code"],
            reason=row["reason"],
            disposition=row["disposition"],
            row_no=row["row_no"],
        )
        for row in rows
    ]


def get_existing_student_ids(settings: Settings | None = None) -> set[str]:
    """Return every ma_sv currently in dim_sinh_vien (used for orphan checks)."""
    resolved = settings or get_settings()
    try:
        with target_connection(resolved) as connection:
            with connection.cursor() as cursor:
                cursor.execute(_SELECT_EXISTING_STUDENT_IDS_SQL)
                return {row["ma_sv"] for row in cursor.fetchall()}
    except pymysql.MySQLError as exc:
        raise LoadError(f"Failed to read existing student ids: {exc}") from exc
