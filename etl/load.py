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

import hashlib
import json
from collections import Counter
from collections.abc import Callable, Iterable, Sequence
from datetime import date, datetime, time, timedelta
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
        (batch_id, source, row_no, raw_record, rule_code, reason, disposition,
         dedup_key)
    VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
    ON DUPLICATE KEY UPDATE dedup_key = dedup_key
"""

_STUDENT_INSERT_SQL = """
    INSERT INTO dim_sinh_vien
        (ma_sv, ho_ten, ngay_sinh, email, lop, khoa, source_updated_at,
         valid_from, valid_to, is_current, version, etl_batch_id)
    VALUES (%s, %s, %s, %s, %s, %s, %s, %s, NULL, 1, %s, %s)
"""

_STUDENT_CLOSE_SQL = """
    UPDATE dim_sinh_vien
    SET valid_to = %s,
        is_current = 0
    WHERE student_sk = %s
      AND is_current = 1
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

_SELECT_STUDENT_VERSIONS_SQL = """
    SELECT student_sk, ma_sv, ho_ten, ngay_sinh, email, lop, khoa,
           source_updated_at, valid_from, valid_to, is_current, version
    FROM dim_sinh_vien
    ORDER BY ma_sv, valid_from, student_sk
"""

_STUDENT_ATTRIBUTES = ("ho_ten", "ngay_sinh", "email", "lop", "khoa")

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


def _reject_dedup_key(reject: RejectRecord) -> str | None:
    """Stable per-batch identity for a load-time stale reject.

    The pipeline may retry the whole dim/fact unit after a transient error.
    The load runs again and regenerates the same stale rejects, so each one
    needs an identity that survives the retry. Transform rejects keep ``NULL``
    (MySQL unique indexes allow repeated NULLs).
    """
    if reject.rule_code != "STALE_RECORD":
        return None
    canonical = json.dumps(
        {"source": reject.source, "raw": reject.raw},
        sort_keys=True,
        ensure_ascii=False,
        separators=(",", ":"),
        default=str,
    )
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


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
            _reject_dedup_key(reject),
        )
        for reject in rejects
    ]
    with connection.cursor() as cursor:
        cursor.executemany(_REJECT_INSERT_SQL, rows)
    return len(rows)


def _fetch_student_history(connection: Any) -> dict[str, list[dict[str, Any]]]:
    """Return every dim version grouped by business key, oldest first."""
    history: dict[str, list[dict[str, Any]]] = {}
    with connection.cursor() as cursor:
        cursor.execute(_SELECT_STUDENT_VERSIONS_SQL)
        for row in cursor.fetchall():
            history.setdefault(row["ma_sv"], []).append(row)
    return history


def _open_version(versions: list[dict[str, Any]]) -> dict[str, Any] | None:
    for version in versions:
        if version["is_current"] and version["valid_to"] is None:
            return version
    return None


def _attributes_changed(
    student: StudentCanonical,
    version: dict[str, Any],
) -> bool:
    """True when any SCD2 attribute differs from the open version."""
    return any(
        getattr(student, attribute) != version[attribute]
        for attribute in _STUDENT_ATTRIBUTES
    )


def _load_timestamp() -> datetime:
    """Timestamp used as valid_from when the source has no updated_at."""
    return datetime.now()


def _transition_timestamp(
    incoming: datetime,
    current_valid_from: datetime,
) -> datetime:
    """Start of the new version, and end of the version being closed.

    The documented rule is half-open: the old version is valid up to (not
    including) the incoming ``source_updated_at``. If that timestamp is not
    after the stored ``valid_from`` (possible when the first load had a NULL
    source timestamp), the transition is clamped to one microsecond after the
    stored ``valid_from`` so no version gets an inverted interval.
    """
    if incoming <= current_valid_from:
        return current_valid_from + timedelta(microseconds=1)
    return incoming


def _resolve_student_sk(
    versions: list[dict[str, Any]],
    payment_date: date,
) -> int:
    """Pick the dim version valid at ``payment_date`` (deterministic).

    Primary rule: ``valid_from <= payment_date < valid_to`` with an open
    version (``valid_to IS NULL``) covering later dates. A DATE has no time
    component, so it is compared at 00:00:00.

    Fallback when no version covers the date:
    - date before the first version -> earliest version;
    - date after the last closed version but no open row -> latest version.
    Ties break on ``version`` then ``student_sk``; the result is reproducible.
    """
    at = datetime.combine(payment_date, time.min)
    covering = [
        version
        for version in versions
        if version["valid_from"] is not None
        and version["valid_from"] <= at
        and (version["valid_to"] is None or at < version["valid_to"])
    ]
    if covering:
        chosen = max(
            covering,
            key=lambda version: (
                version["valid_from"],
                version["version"],
                version["student_sk"],
            ),
        )
        return int(chosen["student_sk"])

    started = [
        version
        for version in versions
        if version["valid_from"] is not None and version["valid_from"] <= at
    ]
    if started:
        chosen = max(
            started,
            key=lambda version: (
                version["valid_from"],
                version["version"],
                version["student_sk"],
            ),
        )
        return int(chosen["student_sk"])

    earliest = min(
        versions,
        key=lambda version: (
            version["valid_from"] or datetime.min,
            version["version"],
            version["student_sk"],
        ),
    )
    return int(earliest["student_sk"])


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
    *,
    valid_from: datetime,
    version: int,
) -> tuple[Any, ...]:
    return (
        student.ma_sv,
        student.ho_ten,
        student.ngay_sinh,
        student.email,
        student.lop,
        student.khoa,
        student.source_updated_at,
        valid_from,
        version,
        batch_id,
    )


def _student_version_row(
    student: StudentCanonical,
    *,
    student_sk: int,
    valid_from: datetime,
    version: int,
) -> dict[str, Any]:
    """In-memory image of the row just written, for repeated keys in a batch."""
    row: dict[str, Any] = {
        "student_sk": student_sk,
        "ma_sv": student.ma_sv,
        "source_updated_at": student.source_updated_at,
        "valid_from": valid_from,
        "valid_to": None,
        "is_current": 1,
        "version": version,
    }
    row.update(
        {attribute: getattr(student, attribute) for attribute in _STUDENT_ATTRIBUTES}
    )
    return row


def _close_student_version(
    connection: Any,
    student_sk: int,
    *,
    valid_to: datetime,
) -> None:
    with connection.cursor() as cursor:
        cursor.execute(_STUDENT_CLOSE_SQL, (valid_to, student_sk))
        if cursor.rowcount != 1:
            raise LoadError(
                f"Expected exactly one open dim_sinh_vien row for student_sk "
                f"{student_sk}, closed {cursor.rowcount}"
            )


def _insert_student_version(
    connection: Any,
    student: StudentCanonical,
    batch_id: str,
    *,
    valid_from: datetime,
    version: int,
) -> int:
    with connection.cursor() as cursor:
        cursor.execute(
            _STUDENT_INSERT_SQL,
            _student_insert_row(
                student,
                batch_id,
                valid_from=valid_from,
                version=version,
            ),
        )
        return int(cursor.lastrowid or 0)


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


def _apply_students_sequential(
    connection: Any,
    students: list[StudentCanonical],
    batch_id: str,
    history: dict[str, list[dict[str, Any]]] | None = None,
) -> tuple[LoadStats, list[RejectRecord]]:
    """Per-row SCD2 load, used for repeated keys and as the bench reference."""
    stats = LoadStats()
    if history is None:
        history = _fetch_student_history(connection)
    stale_rejects: list[RejectRecord] = []

    for student in students:
        versions = history.get(student.ma_sv)
        if not versions:
            valid_from = student.source_updated_at or _load_timestamp()
            student_sk = _insert_student_version(
                connection,
                student,
                batch_id,
                valid_from=valid_from,
                version=1,
            )
            history[student.ma_sv] = [
                _student_version_row(
                    student,
                    student_sk=student_sk,
                    valid_from=valid_from,
                    version=1,
                )
            ]
            stats.inserted += 1
            continue

        current = _open_version(versions)
        if current is None:
            raise LoadError(f"dim_sinh_vien has no open version for {student.ma_sv}")

        existing = current["source_updated_at"]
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

        if not _attributes_changed(student, current):
            stats.skipped += 1
            continue

        incoming = student.source_updated_at
        if incoming is None:
            # Defensive: ``_is_stale`` already skips NULL unless the stored
            # timestamp is NULL too, which is also a skip above.
            stats.skipped += 1
            continue

        transition = _transition_timestamp(incoming, current["valid_from"])
        _close_student_version(
            connection,
            int(current["student_sk"]),
            valid_to=transition,
        )
        next_version = max(version["version"] for version in versions) + 1
        student_sk = _insert_student_version(
            connection,
            student,
            batch_id,
            valid_from=transition,
            version=next_version,
        )
        history[student.ma_sv].append(
            _student_version_row(
                student,
                student_sk=student_sk,
                valid_from=transition,
                version=next_version,
            )
        )
        stats.updated += 1

    return stats, stale_rejects


def _apply_students(
    connection: Any,
    students: list[StudentCanonical],
    batch_id: str,
) -> tuple[LoadStats, list[RejectRecord]]:
    """Apply canonical students to the SCD2 dimension.

    ``LoadStats`` counts versions, not physical rows:

    - ``inserted``: a new business key got its first (version 1) row;
    - ``updated``: an attribute change closed the open version and inserted
      the next one;
    - ``skipped``: nothing was versioned (stale/equal timestamp, or a newer
      timestamp with identical attributes).

    Unique business keys use chunked ``executemany``. If a direct caller passes
    the same key twice, the per-row path preserves the order of its versions.
    """
    occurrences = Counter(student.ma_sv for student in students)
    if any(count > 1 for count in occurrences.values()):
        return _apply_students_sequential(connection, students, batch_id)

    stats = LoadStats()
    history = _fetch_student_history(connection)
    stale_rejects: list[RejectRecord] = []
    close_rows: list[tuple[Any, ...]] = []
    insert_rows: list[tuple[Any, ...]] = []

    for student in students:
        versions = history.get(student.ma_sv)
        if not versions:
            valid_from = student.source_updated_at or _load_timestamp()
            insert_rows.append(
                _student_insert_row(
                    student,
                    batch_id,
                    valid_from=valid_from,
                    version=1,
                )
            )
            stats.inserted += 1
            continue

        current = _open_version(versions)
        if current is None:
            raise LoadError(f"dim_sinh_vien has no open version for {student.ma_sv}")

        existing = current["source_updated_at"]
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

        if not _attributes_changed(student, current):
            stats.skipped += 1
            continue

        incoming = student.source_updated_at
        if incoming is None:
            stats.skipped += 1
            continue

        transition = _transition_timestamp(incoming, current["valid_from"])
        close_rows.append((transition, int(current["student_sk"])))
        insert_rows.append(
            _student_insert_row(
                student,
                batch_id,
                valid_from=transition,
                version=max(version["version"] for version in versions) + 1,
            )
        )
        stats.updated += 1

    _executemany_chunks(connection, _STUDENT_CLOSE_SQL, close_rows)
    _executemany_chunks(connection, _STUDENT_INSERT_SQL, insert_rows)
    return stats, stale_rejects


def _apply_payments(
    connection: Any,
    payments: list[PaymentCanonical],
    batch_id: str,
) -> tuple[LoadStats, list[RejectRecord]]:
    stats = LoadStats()
    versions = _fetch_payment_versions(connection)
    student_history = _fetch_student_history(connection)
    stale_rejects: list[RejectRecord] = []
    occurrences = Counter(payment.ma_giao_dich for payment in payments)

    insert_rows: list[tuple[Any, ...]] = []
    update_rows: list[tuple[Any, ...]] = []
    repeated_update_rows: list[tuple[Any, ...]] = []

    for payment in payments:
        student_versions = student_history.get(payment.ma_sv)
        if not student_versions:
            raise LoadError(
                f"Missing student_sk for {payment.ma_sv} "
                f"(payment {payment.ma_giao_dich})"
            )
        student_sk = _resolve_student_sk(
            student_versions,
            payment.ngay_thanh_toan,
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
    """Load dim_sinh_vien as SCD Type 2 history.

    A new ``ma_sv`` gets version 1 open (``valid_from`` = source timestamp, or
    the load clock when it is NULL). A strictly newer source timestamp with
    changed attributes closes the open row with ``valid_to`` equal to that
    incoming timestamp (intervals are half-open: ``valid_from <= t <
    valid_to``) and inserts the next open version. A newer timestamp with
    identical attributes, or a timestamp that is equal/older, is skipped
    without versioning.

    ``LoadStats`` therefore counts versions: ``inserted`` = first version of a
    business key, ``updated`` = one new version replacing the open one,
    ``skipped`` = no version written. Load-time STALE_RECORD rejects are
    written durably after the upserts, on a connection this module owns, so
    they survive a rollback of the caller's dim/fact transaction.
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
    """Upsert fact_thanh_toan by ma_giao_dich, resolving the as-of student_sk.

    The dimension version is chosen with ``valid_from <= ngay_thanh_toan <
    valid_to`` (open version for later dates); see ``_resolve_student_sk`` for
    the deterministic fallback when no version covers the date.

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
