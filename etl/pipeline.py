"""Pipeline orchestration. Owner: C."""

from __future__ import annotations

import csv
import hashlib
import json
import uuid
from dataclasses import replace
from pathlib import Path
from typing import Any

from .batch import create_batch, finish_batch, update_batch_counts
from .config import PROJECT_ROOT, Settings, get_settings
from .db import target_connection, transaction
from .dq import build_dq_report, evaluate_dq_gate, rejects_to_rows
from .errors import (
    DQ_THRESHOLD_EXCEEDED,
    DqThresholdError,
    ETLError,
    LoadError,
    VerificationError,
)
from .extract import extract_payments, extract_students
from .load import (
    get_existing_student_ids,
    get_stale_rejects,
    load_payments,
    load_rejects,
    load_students,
)
from .logging import configure_logging, set_batch_id
from .models import (
    LoadStats,
    PaymentCanonical,
    RejectRecord,
    StudentCanonical,
    TransformResult,
)
from .timing import StageTimings
from .transform import transform_payments, transform_students
from .verify import verify_batch, write_checksum_baseline
from .watermark import (
    PAYMENTS_SOURCE,
    STUDENTS_SOURCE,
    batch_source_maxima,
    effective_since,
    ensure_watermark_table,
    read_watermarks,
)

# Default column order for rejects.csv; extra keys returned by B are appended.
_REJECT_CSV_FIELDS = ("source", "row_no", "rule_code", "reason", "disposition", "raw")

# Spec 5.3. Only reached when --chaos is passed; the normal path never checks
# these names beyond the initial ``if chaos`` guards.
CHAOS_MODES = ("target_down", "source_down", "bad_header", "mid_load")

_CHAOS_SOURCE_DB = "payment_db_chaos_missing"
_BAD_HEADER_CSV = PROJECT_ROOT / "data" / "chaos" / "bad_header.csv"


def _source_file_hash(settings: Settings) -> str | None:
    """SHA-256 of the student CSV, when it exists. A missing file is not fatal here."""
    path = settings.paths.student_csv
    if not path.exists():
        return None

    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(65536), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _stats_dict(stats: LoadStats) -> dict[str, int]:
    return {
        "inserted": stats.inserted,
        "updated": stats.updated,
        "skipped": stats.skipped,
    }


def _counts_payload(
    students: TransformResult,
    payments: TransformResult,
    student_stats: LoadStats,
    payment_stats: LoadStats,
) -> dict[str, Any]:
    return {
        "students": {
            "input": students.input_count,
            "valid": students.valid_count,
            "rejected": students.reject_count,
        },
        "payments": {
            "input": payments.input_count,
            "valid": payments.valid_count,
            "rejected": payments.reject_count,
        },
        "load": {
            "students": _stats_dict(student_stats),
            "payments": _stats_dict(payment_stats),
        },
    }


def _write_json(path: Path, payload: Any) -> None:
    text = json.dumps(payload, ensure_ascii=False, indent=2, default=str)
    path.write_text(text + "\n", encoding="utf-8")


def _write_rejects_csv(path: Path, rows: list[dict[str, Any]]) -> None:
    fieldnames = list(_REJECT_CSV_FIELDS)
    for row in rows:
        for key in row:
            if key not in fieldnames:
                fieldnames.append(key)

    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames, extrasaction="ignore")
        writer.writeheader()
        for row in rows:
            flat = {
                key: (
                    json.dumps(value, ensure_ascii=False, default=str)
                    if isinstance(value, (dict, list))
                    else value
                )
                for key, value in row.items()
            }
            writer.writerow(flat)


def _students_of(result: TransformResult) -> list[StudentCanonical]:
    records: list[StudentCanonical] = []
    for record in result.valid:
        if not isinstance(record, StudentCanonical):
            raise LoadError(
                "transform_students returned an unexpected record type: "
                f"{type(record).__name__}"
            )
        records.append(record)
    return records


def _payments_of(result: TransformResult) -> list[PaymentCanonical]:
    records: list[PaymentCanonical] = []
    for record in result.valid:
        if not isinstance(record, PaymentCanonical):
            raise LoadError(
                "transform_payments returned an unexpected record type: "
                f"{type(record).__name__}"
            )
        records.append(record)
    return records


def run(
    settings: Settings | None = None,
    dry_run: bool = False,
    chaos: str | None = None,
    incremental: bool | None = None,
) -> int:
    """Run the ETL pipeline.

    ``incremental``: ``None`` follows ``batch.mode`` from config, ``True``
    forces incremental extraction, ``False`` forces the full snapshot. In
    incremental mode a source with no durable watermark (first run) still does
    a full snapshot. The watermark is advanced atomically with the SUCCESS
    batch transition only; a FAILED or rolled-back batch never moves it.

    Thin wrapper around :func:`_run` that always flushes the opt-in stage
    timings (``ETL_STAGE_TIMINGS``), including on failure. When the variable is
    unset this is a no-op and behavior is unchanged.
    """
    timings = StageTimings.from_env()
    try:
        return _run(
            settings=settings,
            dry_run=dry_run,
            chaos=chaos,
            incremental=incremental,
            timings=timings,
        )
    finally:
        timings.write()


def _run(
    settings: Settings | None = None,
    dry_run: bool = False,
    chaos: str | None = None,
    incremental: bool | None = None,
    timings: StageTimings | None = None,
) -> int:
    """Run the full ETL pipeline.

    Steps:
      1. create batch (RUNNING) and the per-run artifact directory
      2. extract students + payments (A)
      3. transform students (B)
      4. build known student ids and transform payments (B)
      5. load rejects on a separate autocommit connection
      6. evaluate the DQ gate; policy=fail aborts before dim/fact
      7. load dim + fact in one transaction (skipped on --dry-run); the load
         writes load-time STALE_RECORD rejects on its own durable connection
      8. read stale rejects back, build DQ report and artifacts
      9. finish batch (SUCCESS/FAILED)

    ``chaos`` reuses the same steps and injects one deterministic failure per
    spec 5.3. Every chaos branch is guarded by ``if chaos`` so a normal run
    behaves exactly as before.

    Returns 0 on success, 1 on failure. Every failure is logged; expected ETL
    errors are logged without a stacktrace, unexpected ones with one.
    """
    if chaos is not None and chaos not in CHAOS_MODES:
        raise ValueError(
            f"Unknown chaos mode {chaos!r}; expected one of {CHAOS_MODES}"
        )

    resolved = settings or get_settings()
    timings = timings or StageTimings()
    if incremental is None:
        incremental = resolved.batch_mode == "incremental"
    batch_id = str(uuid.uuid4())
    set_batch_id(batch_id)

    artifacts_dir = resolved.paths.artifacts_dir / f"run_{batch_id}"
    artifacts_dir.mkdir(parents=True, exist_ok=True)
    logger = configure_logging(log_file=artifacts_dir / "etl.log")
    run_mode = "DRY_RUN" if dry_run else ("INCREMENTAL" if incremental else "FULL")
    logger.info("Pipeline start: batch=%s mode=%s", batch_id, run_mode)
    if chaos:
        logger.info("Chaos scenario: %s", chaos)

    try:
        create_batch(
            batch_id,
            run_mode=run_mode,
            source_file_hash=_source_file_hash(resolved),
            settings=resolved,
        )
        timings.mark("setup_and_create_batch")
        ensure_watermark_table(resolved)

        student_since = None
        payment_since = None
        if incremental:
            watermarks = read_watermarks(resolved)
            overlap = resolved.incremental_overlap_seconds
            student_since = effective_since(
                watermarks, STUDENTS_SOURCE, overlap
            )
            payment_since = effective_since(watermarks, PAYMENTS_SOURCE, overlap)
            logger.info(
                "Incremental watermarks: students=%s payments=%s "
                "overlap_seconds=%d -> since students=%s payments=%s",
                watermarks[STUDENTS_SOURCE],
                watermarks[PAYMENTS_SOURCE],
                overlap,
                student_since,
                payment_since,
            )

        student_settings = resolved
        if chaos == "bad_header":
            # Fixture CSV with a wrong header; INVALID_HEADER aborts extraction
            # before anything reaches staging.
            student_settings = replace(
                resolved,
                paths=replace(resolved.paths, student_csv=_BAD_HEADER_CSV),
            )
        extracted_students = extract_students(
            batch_id, student_settings, since=student_since
        )
        timings.mark("extract_students", rows=extracted_students)

        if chaos == "source_down":
            # Assumption: the spec says "wrong port", but DbSettings shares one
            # host/port for source and target, so a bad port would also kill the
            # batch row write. An unknown source schema is the faithful
            # equivalent: extract fails, the target stays reachable.
            chaos_settings = replace(
                resolved,
                db=replace(resolved.db, source_db=_CHAOS_SOURCE_DB),
            )
            extracted_payments = extract_payments(
                batch_id, chaos_settings, since=payment_since
            )
        else:
            extracted_payments = extract_payments(
                batch_id, resolved, since=payment_since
            )
        timings.mark("extract_payments", rows=extracted_payments)

        student_result = transform_students(batch_id, resolved)
        timings.mark("transform_students", rows=student_result.input_count)
        valid_students = _students_of(student_result)
        known_student_ids = {student.ma_sv for student in valid_students} | (
            get_existing_student_ids(resolved)
        )
        timings.mark("known_student_ids")
        payment_result = transform_payments(batch_id, known_student_ids, resolved)
        timings.mark("transform_payments", rows=payment_result.input_count)
        valid_payments = _payments_of(payment_result)

        all_rejects = [*student_result.rejects, *payment_result.rejects]
        written_rejects = load_rejects(all_rejects, batch_id, resolved)
        timings.mark("load_rejects", rows=written_rejects)

        if chaos == "target_down":
            # Assumption: simulated at the load boundary (shared host/port, see
            # source_down). Transform rejects are already durable; dim/fact are
            # untouched.
            raise LoadError(
                "DB_UNAVAILABLE: chaos target_down "
                "(simulated outage at load boundary)"
            )

        # DQ gate: transform is done and rejects are already durable, so this
        # is the last safe point before dim/fact. A failing gate aborts the
        # batch here, leaving no partial warehouse data behind.
        pre_load_report = build_dq_report(
            student_result, payment_result, {}, resolved
        )
        gate = evaluate_dq_gate(pre_load_report["dimensions"], resolved)
        if gate.breaches:
            detail = ", ".join(
                f"{breach.dimension}={breach.value} < {breach.minimum}"
                for breach in gate.breaches
            )
            if gate.failed:
                # Persist the evidence that explains the abort before raising;
                # etl_reject already holds the transform rejects.
                _write_json(artifacts_dir / "dq_report.json", pre_load_report)
                _write_rejects_csv(
                    artifacts_dir / "rejects.csv",
                    rejects_to_rows(all_rejects),
                )
                _write_json(
                    artifacts_dir / "counts.json",
                    {
                        "status": "FAILED",
                        "error_code": DQ_THRESHOLD_EXCEEDED,
                        "students": {
                            "input": student_result.input_count,
                            "valid": student_result.valid_count,
                            "rejected": student_result.reject_count,
                        },
                        "payments": {
                            "input": payment_result.input_count,
                            "valid": payment_result.valid_count,
                            "rejected": payment_result.reject_count,
                        },
                    },
                )
                raise DqThresholdError(
                    (breach.dimension, breach.value, breach.minimum)
                    for breach in gate.breaches
                )
            logger.warning(
                "DQ gate policy=warn, below minimum (load continues): %s", detail
            )

        stale_rejects: list[RejectRecord] = []
        if dry_run:
            student_stats = LoadStats()
            payment_stats = LoadStats()
            logger.info("Dry run: skipping dim/fact load")
        else:
            # One transaction: a payment failure rolls back the student load too.
            with target_connection(resolved) as connection:
                with transaction(connection):
                    student_stats = load_students(
                        valid_students,
                        batch_id,
                        resolved,
                        connection=connection,
                    )
                    if chaos == "mid_load":
                        raise LoadError(
                            "chaos mid_load: injected failure after students, "
                            "before payments"
                        )
                    payment_stats = load_payments(
                        valid_payments,
                        batch_id,
                        resolved,
                        connection=connection,
                    )
            # The load wrote load-time STALE_RECORD rows on their own durable
            # connection; read them back after commit so every artifact and the
            # batch counter include them.
            timings.mark(
                "load",
                rows=len(valid_students) + len(valid_payments),
            )
            stale_rejects = get_stale_rejects(batch_id, resolved)
            timings.mark("stale_rejects_read", rows=len(stale_rejects))

        all_reject_rows = [*all_rejects, *stale_rejects]
        load_stats = {
            "students": _stats_dict(student_stats),
            "payments": _stats_dict(payment_stats),
        }
        counts = _counts_payload(
            student_result, payment_result, student_stats, payment_stats
        )
        if chaos:
            counts["chaos"] = chaos
        dq_report = build_dq_report(
            student_result,
            payment_result,
            load_stats,
            resolved,
            extra_rejects=stale_rejects,
        )
        reject_rows = rejects_to_rows(all_reject_rows)

        _write_json(artifacts_dir / "dq_report.json", dq_report)
        _write_rejects_csv(artifacts_dir / "rejects.csv", reject_rows)
        _write_json(artifacts_dir / "counts.json", counts)
        timings.mark("dq_report_and_artifacts", rows=len(reject_rows))

        # Counts are written after the data transaction commits. ``rejected``
        # is the full audit total: transform rejects plus load-time stale
        # rejects, matching etl_reject and rejects.csv (counts.json keeps the
        # stage-scoped numbers, contracts §11).
        update_batch_counts(
            batch_id,
            extracted=extracted_students + extracted_payments,
            valid=student_result.valid_count + payment_result.valid_count,
            rejected=len(all_reject_rows),
            inserted=student_stats.inserted + payment_stats.inserted,
            updated=student_stats.updated + payment_stats.updated,
            skipped=student_stats.skipped + payment_stats.skipped,
            settings=resolved,
        )
        timings.mark("update_batch_counts")
        # Record the checksum baseline verify must reproduce (read-only check
        # 4). This is always written; verification itself stays opt-in.
        write_checksum_baseline(batch_id, resolved.paths.artifacts_dir, resolved)
        if resolved.verify_enabled:
            report = verify_batch(batch_id, resolved)
            if not report.passed:
                failed = [check.name for check in report.failures]
                logger.error(
                    "Post-load verification failed for batch %s: %s",
                    batch_id,
                    ", ".join(failed),
                )
                raise VerificationError(batch_id, failed)

        # Watermarks are computed from this batch's staging slice and written
        # in the same transaction as status=SUCCESS. A dry run never advances
        # them because it did not load the warehouse.
        new_watermarks = None if dry_run else batch_source_maxima(
            batch_id, resolved
        )
        finish_batch(
            batch_id,
            "SUCCESS",
            settings=resolved,
            watermarks=new_watermarks,
        )
        timings.mark("finish_batch")
        logger.info(
            "Pipeline finished: batch=%s status=SUCCESS mode=%s rejects=%d "
            "(transform=%d stale=%d) students=%s payments=%s watermarks=%s",
            batch_id,
            run_mode,
            len(all_reject_rows),
            written_rejects,
            len(stale_rejects),
            load_stats["students"],
            load_stats["payments"],
            new_watermarks,
        )
        return 0

    except Exception as exc:  # noqa: BLE001 - every failure must mark the batch FAILED
        if isinstance(exc, ETLError):
            logger.error("Pipeline failed: %s", exc)
        else:
            logger.exception("Unexpected pipeline failure")

        try:
            finish_batch(batch_id, "FAILED", error_message=str(exc), settings=resolved)
        except Exception:  # noqa: BLE001 - never hide the original failure
            logger.exception("Could not mark batch %s as FAILED", batch_id)

        if chaos:
            # Minimal artifact so the acceptance harness can attribute the
            # failure to the chaos scenario without parsing logs.
            try:
                _write_json(
                    artifacts_dir / "counts.json",
                    {"chaos": chaos, "status": "FAILED"},
                )
            except Exception:  # noqa: BLE001 - never hide the original failure
                logger.exception(
                    "Could not write chaos counts.json for batch %s", batch_id
                )

        return 1
