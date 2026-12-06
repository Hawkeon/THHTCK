"""Validate FULL-run evidence against its actual audit rows; no database writes."""
from __future__ import annotations

from collections import Counter
import hashlib
import json
from pathlib import Path
from uuid import UUID
import csv

from etl.csv_utils import parse_record, split_records
from etl.extract import PAYMENT_SOURCE_COLUMNS, STUDENT_HEADER

DIMENSIONS = ("completeness", "validity", "uniqueness", "consistency", "timeliness")
REJECT_FIELDS = ("source", "row_no", "rule_code", "reason", "disposition", "raw")


def _unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate JSON key")
        result[key] = value
    return result


def _invalid_constant(value):
    raise ValueError("non-finite JSON number")


def _json(text):
    return json.loads(text, object_pairs_hook=_unique_object, parse_constant=_invalid_constant)


def _object(path, errors):
    try:
        value = _json(path.read_text(encoding="utf-8"))
        if not isinstance(value, dict):
            raise ValueError("expected JSON object")
        return value
    except (OSError, UnicodeError, ValueError) as exc:
        errors.append(f"{path.name}: missing or invalid JSON ({type(exc).__name__})")
        return {}


def _integer(mapping, key, errors, label):
    value = mapping.get(key) if isinstance(mapping, dict) else None
    if type(value) is not int or value < 0:
        errors.append(f"{label}.{key}: expected non-negative integer")
        return None
    return value


def _reject_key(row):
    """Canonical identity/content, independent of JSON key order."""
    return json.dumps(row, sort_keys=True, ensure_ascii=False, separators=(",", ":"))


def inspect_run(run_dir: Path | None, batch: dict | None, captured_counts: dict | None,
                reject_rows: list[dict]) -> dict:
    artifact_errors, count_errors, stale_errors = [], [], []
    rec = {"batch_id": run_dir.name.removeprefix("run_") if run_dir else "missing",
           "batch_rejected": (batch or {}).get("rejected"), "transform_rejects": None,
           "reject_total": len(reject_rows), "stale_total": sum(r["rule_code"] == "STALE_RECORD" for r in reject_rows),
           "csv_data_rows": None, "dq_stale": None, "consistency": None, "consistency_flag": None,
           "artifact_errors": artifact_errors, "count_errors": count_errors, "stale_errors": stale_errors}
    if run_dir is None or batch is None:
        artifact_errors.append("FULL run directory or audit batch missing")
        rec.update(counts_ok=False, stale_ok=False, artifacts_ok=False)
        return rec
    bid = rec["batch_id"]
    try:
        UUID(bid)
        if run_dir.name != f"run_{bid}" or batch.get("batch_id") != bid:
            raise ValueError("batch identity mismatch")
    except ValueError:
        artifact_errors.append("run directory / etl_batch batch ID mismatch")
    if batch.get("run_mode") != "FULL" or batch.get("status") != "SUCCESS":
        artifact_errors.append("expected a SUCCESS FULL audit batch")

    counts = _object(run_dir / "counts.json", artifact_errors)
    dq = _object(run_dir / "dq_report.json", artifact_errors)
    stages, loads = {}, {}
    for stage in ("students", "payments"):
        stages[stage] = {k: _integer(counts.get(stage), k, artifact_errors, stage) for k in ("input", "valid", "rejected")}
        load = counts.get("load", {})
        loads[stage] = {k: _integer(load.get(stage) if isinstance(load, dict) else None, k, artifact_errors, f"load.{stage}") for k in ("inserted", "updated", "skipped")}
    if counts and captured_counts != counts:
        count_errors.append("counts.json changed after pipeline capture")
    for name in DIMENSIONS:
        dimensions = dq.get("dimensions")
        details = dq.get("dimension_details")
        if not isinstance(dimensions, dict) or name not in dimensions or (dimensions[name] is not None and (type(dimensions[name]) not in (int, float) or not 0 <= dimensions[name] <= 1)):
            artifact_errors.append(f"dq_report.dimensions.{name}: invalid or missing")
        if not isinstance(details, dict) or not isinstance(details.get(name), dict):
            artifact_errors.append(f"dq_report.dimension_details.{name}: missing")
        else:
            for key in ("numerator", "denominator"):
                _integer(details[name], key, artifact_errors, f"dimension_details.{name}")
    for stage in ("students", "payments"):
        for key in ("input", "valid", "rejected"):
            value = _integer(dq.get(stage), key, artifact_errors, f"dq_report.{stage}")
            if value != stages[stage][key]:
                count_errors.append(f"DQ {stage}.{key} differs from counts.json")
    codes = dq.get("reject_by_code")
    if not isinstance(codes, dict) or any(type(n) is not int or n < 0 for n in codes.values()):
        artifact_errors.append("dq_report.reject_by_code: expected non-negative integer counts")
        codes = {}
    rec["dq_stale"] = codes.get("STALE_RECORD", 0)
    rec["consistency"] = (dq.get("dimensions") or {}).get("consistency") if isinstance(dq.get("dimensions"), dict) else None
    rec["consistency_flag"] = (dq.get("flags") or {}).get("consistency") if isinstance(dq.get("flags"), dict) else None

    csv_keys = []
    try:
        with (run_dir / "rejects.csv").open(encoding="utf-8", newline="") as handle:
            reader = csv.DictReader(handle, strict=True)
            if not reader.fieldnames or not set(REJECT_FIELDS).issubset(reader.fieldnames) or len(set(reader.fieldnames)) != len(reader.fieldnames):
                raise ValueError("rejects header invalid")
            for row in reader:
                if None in row or any(row.get(k) is None for k in REJECT_FIELDS):
                    raise ValueError("rejects row width invalid")
                raw = _json(row["raw"])
                if not isinstance(raw, dict) or row["source"] not in ("CSV", "MYSQL") or row["disposition"] not in ("REJECTED", "SKIPPED", "SUPERSEDED") or not row["rule_code"] or not row["reason"]:
                    raise ValueError("rejects row invalid")
                row_no = int(row["row_no"]) if row["row_no"] else None
                if row_no is not None and row_no < 0:
                    raise ValueError("negative row number")
                csv_keys.append(_reject_key({**{k: row[k] for k in ("source", "rule_code", "reason", "disposition")}, "row_no": row_no, "raw": raw}))
        rec["csv_data_rows"] = len(csv_keys)
    except (OSError, UnicodeError, ValueError, csv.Error) as exc:
        artifact_errors.append(f"rejects.csv: missing or malformed ({type(exc).__name__})")

    db_keys = []
    for row in reject_rows:
        try:
            db_keys.append(_reject_key({**{k: row[k] for k in ("source", "row_no", "rule_code", "reason", "disposition")}, "raw": _json(row["raw_record"])}))
        except ValueError:
            artifact_errors.append("etl_reject contains invalid raw JSON")
    if rec["csv_data_rows"] is not None and Counter(csv_keys) != Counter(db_keys):
        count_errors.append("rejects.csv row content differs from etl_reject for this batch")
    for file in ("etl.log", "landing/students.csv", "landing/payments.jsonl"):
        if not (run_dir / file).is_file():
            artifact_errors.append(f"{file}: missing")
    try:
        log = (run_dir / "etl.log").read_text(encoding="utf-8")
        if f"| {bid} |" not in log and f"batch={bid}" not in log:
            artifact_errors.append("etl.log does not identify the current batch")
        raw = (run_dir / "landing/students.csv").read_bytes()
        if hashlib.sha256(raw).hexdigest() != batch.get("source_file_hash"):
            artifact_errors.append("landing/students.csv hash differs from etl_batch.source_file_hash")
        records = [r for r in split_records(raw.decode("utf-8-sig")) if r.strip()]
        if not records or tuple(cell.strip() for cell in parse_record(records[0]).cells) != STUDENT_HEADER:
            artifact_errors.append("landing/students.csv header invalid")
        if len(records) - 1 != stages["students"]["input"]:
            count_errors.append("landing student record count differs from counts.json")
        payments = [_json(line) for line in (run_dir / "landing/payments.jsonl").read_text(encoding="utf-8").splitlines()]
        if any(not isinstance(row, dict) or not set(PAYMENT_SOURCE_COLUMNS).issubset(row) for row in payments):
            raise ValueError("payment landing row must contain source columns")
        if len(payments) != stages["payments"]["input"]:
            count_errors.append("landing payment count differs from counts.json")
    except (OSError, UnicodeError, ValueError) as exc:
        artifact_errors.append(f"landing/log unreadable or invalid ({type(exc).__name__})")

    if all(value is not None for stage in stages.values() for value in stage.values()) and all(value is not None for stage in loads.values() for value in stage.values()):
        rec["transform_rejects"] = sum(stage["rejected"] for stage in stages.values())
        expected = {"extracted": sum(v["input"] for v in stages.values()), "valid": sum(v["valid"] for v in stages.values()),
                    "rejected": rec["transform_rejects"] + rec["stale_total"],
                    **{k: sum(v[k] for v in loads.values()) for k in ("inserted", "updated", "skipped")}}
        for k, value in expected.items():
            if batch.get(k) != value:
                count_errors.append(f"etl_batch.{k}={batch.get(k)} != counts/stale total {value}")
        for stage, values in stages.items():
            if values["input"] != values["valid"] + values["rejected"] or values["valid"] != sum(loads[stage].values()):
                count_errors.append(f"{stage}: input/valid/rejected/load reconciliation failed")
    if not (batch.get("rejected") == len(reject_rows) == rec["csv_data_rows"]):
        count_errors.append("etl_batch.rejected != etl_reject rows != rejects.csv rows")
    if rec["dq_stale"] != rec["stale_total"]:
        stale_errors.append(f"DQ STALE={rec['dq_stale']} != etl_reject STALE={rec['stale_total']}")
    # Only SUCCESS FULL runs reach this contract. Load-time skips have two
    # kinds: an incoming record older than (or identical to) the current SCD2
    # version emits one STALE_RECORD/SKIPPED, while a student whose attributes
    # are unchanged at a newer timestamp is skipped silently. Payments have no
    # attribute comparison, so every MYSQL skip is a stale reject and must
    # reconcile exactly; CSV stale rejects must be a subset of student skips,
    # with the remainder explained as unchanged-attribute skips.
    # Transform duplicates/superseded rows belong to transform rejects;
    # incremental watermark filtering never enters these FULL load counters.
    stale_by_source = Counter(
        r['source'] for r in reject_rows if r['rule_code'] == 'STALE_RECORD'
    )
    for stage, source in (('students', 'CSV'), ('payments', 'MYSQL')):
        skipped = loads[stage]['skipped']
        stale = stale_by_source[source]
        if skipped is None:
            continue
        if source == 'CSV':
            # stale <= skipped; the rest are unchanged-attribute skips.
            if stale > skipped:
                stale_errors.append(
                    f"batch {bid} CSV stale expected={skipped} actual={stale} "
                    f"delta={stale - skipped} (stale rejects must not exceed "
                    "student skips)"
                )
        elif stale != skipped:
            stale_errors.append(
                f"batch {bid} MYSQL stale expected={skipped} actual={stale} "
                f"delta={stale - skipped}"
            )
    if any(r['disposition'] != 'SKIPPED' for r in reject_rows if r['rule_code'] == 'STALE_RECORD'):
        stale_errors.append(f"batch {bid}: STALE_RECORD disposition must be SKIPPED")
    db_codes = dict(Counter(row["rule_code"] for row in reject_rows))
    if {k:v for k,v in codes.items() if v} != db_codes:
        stale_errors.append("DQ reject_by_code differs from etl_reject")
    rec.update(counts_ok=not count_errors and not artifact_errors, stale_ok=not stale_errors and not artifact_errors, artifacts_ok=not artifact_errors)
    return rec


def reconciliation_results(reconciliations, result_type):
    rows = []
    for code, key, errors, description in (
        ("T13", "counts_ok", "count_errors", "Both FULL runs reconcile counts and reject contents"),
        ("T14", "stale_ok", "stale_errors", "Both FULL runs reconcile load-time stale audit"),
        ("T15", "artifacts_ok", "artifact_errors", "Both FULL runs have valid artifacts bound to their audit batch"),
    ):
        ok = len(reconciliations) == 2 and all(r and r[key] for r in reconciliations)
        detail = "; ".join(f"run {i}: " + (", ".join(r.get(errors, []) + r.get("artifact_errors", []) if errors != "artifact_errors" else r.get(errors, [])) or ("PASS" if r[key] else "FAIL")) for i,r in enumerate(reconciliations,1))
        rows.append(result_type(code, description, "PASS" if ok else "FAIL", detail, "compare FULL-run artifacts with audit rows"))
    return rows
