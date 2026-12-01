"""Read-only lineage trace across staging, rejects and the warehouse.

Spec 5.1. One ``target_connection`` to ``edu_dw`` runs only SELECTs; nothing
here writes, so a trace can be used during an audit without changing counts.

Result dict shape (frozen for ``--json`` and tests)::

    {
      "key": "SV005",
      "type": "student" | "payment",
      "found": bool,
      "staging": [{"batch_id": str, "row_no": int, "raw": dict}, ...],
      "rejects": [{"batch_id": str, "rule_code": str, "disposition": str,
                   "row_no": int | None, "reason": str}, ...],
      "target": {"table": "dim_sinh_vien" | "fact_thanh_toan",
                 "row": dict | None,
                 "batch": {"status": ..., "run_mode": ...,
                           "started_at": ..., "finished_at": ...} | None},
    }

Assumptions:
- Keys are normalized with ``etl.rules`` (stream B), never re-implemented.
- Staging is scanned for every batch; raw values are normalized in Python
  because staging stores the unnormalized source text.
- ``etl_reject.raw_record`` is JSON text; known key columns are tried first,
  then any string value in the record (the raw row), so a payment rejected
  because of a bad student id is still attributed to that student.
- ``found`` is true when staging, a reject, or a target row matched.
"""

from __future__ import annotations

import json
from typing import Any, Callable

from .config import Settings, get_settings
from .db import target_connection
from .errors import RuleError
from .rules import normalize_payment_id, normalize_student_id

_STUDENT_RAW_COLUMNS = (
    "ma_sv_raw",
    "ho_ten_raw",
    "ngay_sinh_raw",
    "email_raw",
    "lop_raw",
    "khoa_raw",
    "updated_at_raw",
    "raw_line",
)

_PAYMENT_RAW_COLUMNS = (
    "ma_giao_dich_raw",
    "ma_sv_raw",
    "so_tien_raw",
    "ngay_thanh_toan_raw",
    "hoc_ky_raw",
    "trang_thai_raw",
    "updated_at_raw",
    "raw_json",
)

_STUDENT_STAGING_SQL = (
    "SELECT batch_id, row_no, "
    + ", ".join(_STUDENT_RAW_COLUMNS)
    + " FROM stg_sinh_vien ORDER BY batch_id, row_no"
)

_PAYMENT_STAGING_SQL = (
    "SELECT batch_id, row_no, "
    + ", ".join(_PAYMENT_RAW_COLUMNS)
    + " FROM stg_thanh_toan ORDER BY batch_id, row_no"
)

_REJECTS_SQL = """
    SELECT batch_id, row_no, rule_code, disposition, reason, raw_record
    FROM etl_reject
    ORDER BY reject_id
"""

_STUDENT_TARGET_SQL = """
    SELECT d.ma_sv, d.ho_ten, d.ngay_sinh, d.email, d.lop, d.khoa,
           d.source_updated_at, d.etl_batch_id,
           b.status, b.run_mode, b.started_at, b.finished_at
    FROM dim_sinh_vien d
    LEFT JOIN etl_batch b ON b.batch_id = d.etl_batch_id
    WHERE d.ma_sv = %s
"""

_PAYMENT_TARGET_SQL = """
    SELECT f.ma_giao_dich, f.student_sk, f.so_tien, f.ngay_thanh_toan,
           f.hoc_ky, f.trang_thai, f.source_updated_at, f.etl_batch_id,
           b.status, b.run_mode, b.started_at, b.finished_at
    FROM fact_thanh_toan f
    LEFT JOIN etl_batch b ON b.batch_id = f.etl_batch_id
    WHERE f.ma_giao_dich = %s
"""

_BATCH_FIELDS = ("status", "run_mode", "started_at", "finished_at")

_STUDENT_REJECT_KEYS = ("ma_sv_raw", "ma_sv", "ma_sinh_vien")
_PAYMENT_REJECT_KEYS = ("ma_giao_dich_raw", "ma_giao_dich")


def _normalizer(settings: Settings, kind: str) -> Callable[[str | None], str]:
    if kind == "student":
        return lambda value: normalize_student_id(
            value, pattern=settings.rules.student_id_regex
        )
    return lambda value: normalize_payment_id(
        value, pattern=settings.rules.payment_id_regex
    )


def _matches(value: Any, key: str, normalize: Callable[[str | None], str]) -> bool:
    try:
        return normalize(value) == key
    except RuleError:
        return False


def _reject_matches(
    raw_record: str,
    key: str,
    normalize: Callable[[str | None], str],
    preferred_keys: tuple[str, ...],
) -> bool:
    try:
        raw = json.loads(raw_record)
    except (TypeError, ValueError):
        return False
    if not isinstance(raw, dict):
        return False

    for name in preferred_keys:
        if name in raw and _matches(raw[name], key, normalize):
            return True
    return any(
        isinstance(value, str) and _matches(value, key, normalize)
        for value in raw.values()
    )


def _scan_staging(
    connection: Any,
    sql: str,
    raw_columns: tuple[str, ...],
    key_column: str,
    key: str,
    normalize: Callable[[str | None], str],
) -> list[dict[str, Any]]:
    hits: list[dict[str, Any]] = []
    with connection.cursor() as cursor:
        cursor.execute(sql)
        for row in cursor.fetchall():
            if _matches(row.get(key_column), key, normalize):
                hits.append(
                    {
                        "batch_id": row["batch_id"],
                        "row_no": row["row_no"],
                        "raw": {column: row.get(column) for column in raw_columns},
                    }
                )
    return hits


def _scan_rejects(
    connection: Any,
    key: str,
    normalize: Callable[[str | None], str],
    preferred_keys: tuple[str, ...],
) -> list[dict[str, Any]]:
    hits: list[dict[str, Any]] = []
    with connection.cursor() as cursor:
        cursor.execute(_REJECTS_SQL)
        for row in cursor.fetchall():
            if _reject_matches(
                row["raw_record"], key, normalize, preferred_keys
            ):
                hits.append(
                    {
                        "batch_id": row["batch_id"],
                        "rule_code": row["rule_code"],
                        "disposition": row["disposition"],
                        "row_no": row["row_no"],
                        "reason": row["reason"],
                    }
                )
    return hits


def _lookup_target(
    connection: Any,
    sql: str,
    table: str,
    key: str,
) -> dict[str, Any]:
    with connection.cursor() as cursor:
        cursor.execute(sql, (key,))
        row = cursor.fetchone()

    if row is None:
        return {"table": table, "row": None, "batch": None}

    target_row = {
        column: value
        for column, value in row.items()
        if column not in _BATCH_FIELDS
    }
    batch = {field: row.get(field) for field in _BATCH_FIELDS}
    return {"table": table, "row": target_row, "batch": batch}


def _trace(
    kind: str,
    key_input: str | None,
    settings: Settings | None,
) -> dict[str, Any]:
    resolved = settings or get_settings()
    normalize = _normalizer(resolved, kind)
    key = normalize(key_input)

    if kind == "student":
        staging_sql = _STUDENT_STAGING_SQL
        raw_columns = _STUDENT_RAW_COLUMNS
        key_column = "ma_sv_raw"
        preferred_keys = _STUDENT_REJECT_KEYS
        target_sql = _STUDENT_TARGET_SQL
        table = "dim_sinh_vien"
    else:
        staging_sql = _PAYMENT_STAGING_SQL
        raw_columns = _PAYMENT_RAW_COLUMNS
        key_column = "ma_giao_dich_raw"
        preferred_keys = _PAYMENT_REJECT_KEYS
        target_sql = _PAYMENT_TARGET_SQL
        table = "fact_thanh_toan"

    with target_connection(resolved) as connection:
        staging = _scan_staging(
            connection,
            staging_sql,
            raw_columns,
            key_column,
            key,
            normalize,
        )
        rejects = _scan_rejects(connection, key, normalize, preferred_keys)
        target = _lookup_target(connection, target_sql, table, key)

    found = bool(staging or rejects or target["row"] is not None)
    return {
        "key": key,
        "type": kind,
        "found": found,
        "staging": staging,
        "rejects": rejects,
        "target": target,
    }


def trace_student(
    ma_sv: str, settings: Settings | None = None
) -> dict[str, Any]:
    """Trace one student key across staging, rejects and dim_sinh_vien."""
    return _trace("student", ma_sv, settings)


def trace_payment(
    ma_giao_dich: str, settings: Settings | None = None
) -> dict[str, Any]:
    """Trace one payment key across staging, rejects and fact_thanh_toan."""
    return _trace("payment", ma_giao_dich, settings)


def render_trace_json(result: dict[str, Any]) -> str:
    """Stable JSON rendering used by ``trace --json``."""
    return json.dumps(result, ensure_ascii=False, indent=2, default=str)


def render_trace_text(result: dict[str, Any]) -> str:
    """Human-readable timeline: one line per staging/reject/target hit."""
    if not result["found"]:
        return f"không tìm thấy {result['key']}"

    lines = [f"Trace {result['type']} {result['key']}"]
    for hit in result["staging"]:
        lines.append(
            f"staging batch={hit['batch_id']} row_no={hit['row_no']}"
        )
    for reject in result["rejects"]:
        lines.append(
            "reject {code} ({disposition}) batch={batch} row_no={row}".format(
                code=reject["rule_code"],
                disposition=reject["disposition"],
                batch=reject["batch_id"],
                row=reject["row_no"],
            )
        )

    target = result["target"]
    if target["row"] is not None:
        batch = target["batch"] or {}
        lines.append(
            "target {table} batch={batch_id} status={status} "
            "run_mode={run_mode} started_at={started} finished_at={finished}".format(
                table=target["table"],
                batch_id=target["row"].get("etl_batch_id"),
                status=batch.get("status"),
                run_mode=batch.get("run_mode"),
                started=batch.get("started_at"),
                finished=batch.get("finished_at"),
            )
        )
    return "\n".join(lines)
