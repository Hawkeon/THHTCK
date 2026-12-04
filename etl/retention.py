"""Storage retention: prune old staging rows and per-run artifact directories.

Every batch writes raw rows into ``stg_sinh_vien`` / ``stg_thanh_toan`` and a
``artifacts/run_<batch_id>`` directory. Nothing removed them, so both grew with
every run. Retention bounds that growth with a conservative, explicit rule:

* keep the ``keep`` most recent **terminal** batches (SUCCESS or FAILED,
  ordered by ``started_at DESC, batch_id DESC``);
* protect every RUNNING batch and every batch id that belongs to one;
* delete only staging rows whose ``batch_id`` is outside the kept/protected
  set;
* delete only ``run_<batch_id>`` directories for those pruned batch ids;
* never write to ``dim_sinh_vien``, ``fact_thanh_toan``, ``etl_batch`` or
  ``etl_reject`` (``etl_batch`` is read-only here, for the kept set).

Deletion is per-table inside its own transaction, so a failure mid-run leaves
each table consistent and a rerun is a no-op once the rows are gone. Directory
removal happens after the database work; because the plan is recomputed from
the current state, a rerun also finishes any directory cleanup that a previous
run left behind.
"""

from __future__ import annotations

import shutil
from dataclasses import dataclass, field, replace
from pathlib import Path
from typing import Any

import pymysql

from .config import Settings, get_settings
from .db import target_connection, transaction
from .errors import RetentionError
from .logging import get_logger

logger = get_logger(__name__)

DEFAULT_KEEP = 10
TERMINAL_STATUSES = ("SUCCESS", "FAILED")
STAGING_TABLES = ("stg_sinh_vien", "stg_thanh_toan")
_RUN_DIR_PREFIX = "run_"

_SELECT_TERMINAL_SQL = """
    SELECT batch_id
    FROM etl_batch
    WHERE status IN ('SUCCESS', 'FAILED')
    ORDER BY started_at DESC, batch_id DESC
    LIMIT %s
"""

_SELECT_RUNNING_SQL = "SELECT batch_id FROM etl_batch WHERE status = 'RUNNING'"

_SELECT_STAGING_BATCH_SQL = "SELECT DISTINCT batch_id FROM {table}"

_DELETE_STAGING_SQL = "DELETE FROM {table} WHERE batch_id IN ({placeholders})"


@dataclass(frozen=True)
class RetentionResult:
    """What retention planned (dry-run) or actually deleted (apply)."""

    applied: bool
    keep: int
    kept_batch_ids: tuple[str, ...] = ()
    running_batch_ids: tuple[str, ...] = ()
    pruned_batch_ids: tuple[str, ...] = ()
    staging_counts: dict[str, int] = field(default_factory=dict)
    artifact_dirs: tuple[str, ...] = ()


def _placeholders(values: tuple[str, ...]) -> str:
    return ", ".join(["%s"] * len(values))


def _resolve_keep(keep: int | None, settings: Settings) -> int:
    value = settings.retention_keep if keep is None else keep
    if value is None:
        value = DEFAULT_KEEP
    if value < 0:
        raise RetentionError(f"retention keep must be >= 0, got {value}")
    return int(value)


def _fetch_terminal_batch_ids(
    cursor: Any, keep: int
) -> tuple[str, ...]:
    if keep == 0:
        return ()
    cursor.execute(_SELECT_TERMINAL_SQL, (keep,))
    return tuple(row["batch_id"] for row in cursor.fetchall())


def _fetch_batch_column(cursor: Any, sql: str) -> set[str]:
    cursor.execute(sql)
    return {row["batch_id"] for row in cursor.fetchall()}


def _fetch_staging_batch_ids(cursor: Any) -> set[str]:
    ids: set[str] = set()
    for table in STAGING_TABLES:
        cursor.execute(_SELECT_STAGING_BATCH_SQL.format(table=table))
        ids.update(row["batch_id"] for row in cursor.fetchall())
    return ids


def _artifact_batch_ids(artifacts_dir: Path) -> set[str]:
    if not artifacts_dir.exists():
        return set()
    ids: set[str] = set()
    for entry in artifacts_dir.iterdir():
        if (
            entry.is_dir()
            and entry.name.startswith(_RUN_DIR_PREFIX)
            and len(entry.name) > len(_RUN_DIR_PREFIX)
        ):
            ids.add(entry.name[len(_RUN_DIR_PREFIX) :])
    return ids


def _count_staging_rows(cursor: Any, table: str, batch_ids: tuple[str, ...]) -> int:
    if not batch_ids:
        return 0
    cursor.execute(
        f"SELECT COUNT(*) AS n FROM {table} "
        f"WHERE batch_id IN ({_placeholders(batch_ids)})",
        batch_ids,
    )
    return int(cursor.fetchone()["n"])


def build_plan(
    keep: int | None = None,
    settings: Settings | None = None,
) -> RetentionResult:
    """Return the dry-run report without changing anything."""
    resolved = settings or get_settings()
    resolved_keep = _resolve_keep(keep, resolved)

    try:
        with target_connection(resolved) as connection:
            with connection.cursor() as cursor:
                kept = _fetch_terminal_batch_ids(cursor, resolved_keep)
                running = _fetch_batch_column(cursor, _SELECT_RUNNING_SQL)
                staging = _fetch_staging_batch_ids(cursor)

                protected = set(kept) | running
                # Only ids that still own data are worth listing: staging rows
                # plus run directories. An old etl_batch row alone deletes
                # nothing, so a rerun reports an empty prune set.
                universe = staging | _artifact_batch_ids(
                    resolved.paths.artifacts_dir
                )
                pruned = tuple(sorted(universe - protected))
                counts = {
                    table: _count_staging_rows(cursor, table, pruned)
                    for table in STAGING_TABLES
                }
    except pymysql.MySQLError as exc:
        raise RetentionError(f"Failed to build retention plan: {exc}") from exc

    dirs = tuple(
        f"{_RUN_DIR_PREFIX}{batch_id}"
        for batch_id in pruned
        if (resolved.paths.artifacts_dir / f"{_RUN_DIR_PREFIX}{batch_id}").is_dir()
    )
    return RetentionResult(
        applied=False,
        keep=resolved_keep,
        kept_batch_ids=tuple(kept),
        running_batch_ids=tuple(sorted(running)),
        pruned_batch_ids=pruned,
        staging_counts=counts,
        artifact_dirs=dirs,
    )


def _delete_staging_rows(
    settings: Settings,
    batch_ids: tuple[str, ...],
) -> dict[str, int]:
    """Delete staging rows for ``batch_ids``, one transaction per table."""
    deleted: dict[str, int] = {}
    for table in STAGING_TABLES:
        try:
            with target_connection(settings) as connection:
                with transaction(connection):
                    with connection.cursor() as cursor:
                        cursor.execute(
                            _DELETE_STAGING_SQL.format(
                                table=table,
                                placeholders=_placeholders(batch_ids),
                            ),
                            batch_ids,
                        )
                        deleted[table] = max(int(cursor.rowcount), 0)
        except pymysql.MySQLError as exc:
            raise RetentionError(
                f"Failed to prune {table} for batch ids {batch_ids}: {exc}"
            ) from exc
    return deleted


def _delete_artifact_dirs(artifacts_dir: Path, names: tuple[str, ...]) -> tuple[str, ...]:
    removed: list[str] = []
    for name in names:
        path = artifacts_dir / name
        try:
            shutil.rmtree(path)
        except FileNotFoundError:
            # Idempotent: another sweep or a manual clean already removed it.
            continue
        except OSError as exc:
            raise RetentionError(f"Failed to remove artifact dir {path}: {exc}") from exc
        removed.append(name)
    return tuple(removed)


def prune(
    keep: int | None = None,
    apply: bool = False,
    settings: Settings | None = None,
) -> RetentionResult:
    """Plan retention and, when ``apply`` is true, execute it.

    Without ``apply`` this is a read-only report of exactly what would be
    deleted. With ``apply`` the returned counts/directories are the actual
    deletions, which makes a second run report zero and change nothing.
    """
    resolved = settings or get_settings()
    plan = build_plan(keep=keep, settings=resolved)

    if not apply:
        logger.info(
            "Retention dry-run: keep=%d, prune=%d batch(es), staging=%s, dirs=%s",
            plan.keep,
            len(plan.pruned_batch_ids),
            plan.staging_counts,
            list(plan.artifact_dirs),
        )
        return plan

    if not plan.pruned_batch_ids:
        logger.info("Retention apply: nothing to prune (keep=%d)", plan.keep)
        return replace(plan, applied=True)

    deleted_counts = _delete_staging_rows(resolved, plan.pruned_batch_ids)
    removed_dirs = _delete_artifact_dirs(
        resolved.paths.artifacts_dir, plan.artifact_dirs
    )
    result = RetentionResult(
        applied=True,
        keep=plan.keep,
        kept_batch_ids=plan.kept_batch_ids,
        running_batch_ids=plan.running_batch_ids,
        pruned_batch_ids=plan.pruned_batch_ids,
        staging_counts=deleted_counts,
        artifact_dirs=removed_dirs,
    )
    logger.info(
        "Retention apply: keep=%d, pruned=%d batch(es), staging=%s, dirs=%s",
        result.keep,
        len(result.pruned_batch_ids),
        result.staging_counts,
        list(result.artifact_dirs),
    )
    return result


def render_report(result: RetentionResult) -> str:
    """Human-readable report used by the CLI (dry-run and apply)."""
    mode = "APPLIED" if result.applied else "DRY-RUN"
    header = (
        f"Retention {mode}: keep={result.keep} "
        f"({len(result.kept_batch_ids)} terminal batch(es) kept)"
    )
    lines = [header]
    if result.running_batch_ids:
        lines.append(
            f"Protected RUNNING batches: {', '.join(result.running_batch_ids)}"
        )
    if not result.pruned_batch_ids:
        lines.append("Pruned batches: none")
    else:
        lines.append(
            f"Pruned batches ({len(result.pruned_batch_ids)}): "
            f"{', '.join(result.pruned_batch_ids)}"
        )
    counts = ", ".join(
        f"{table}={count}" for table, count in result.staging_counts.items()
    )
    verb = "Deleted" if result.applied else "Would delete"
    lines.append(f"{verb} staging rows: {counts or 'none'}")
    dirs = ", ".join(result.artifact_dirs) if result.artifact_dirs else "none"
    lines.append(f"{verb} artifact dirs: {dirs}")
    if not result.applied:
        lines.append("Dry-run only; pass --apply to execute.")
    return "\n".join(lines)
