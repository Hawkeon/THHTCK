"""Strict evidence regression: synthetic files, no MySQL or historic evidence."""
from __future__ import annotations

import csv
import hashlib
import json
from copy import deepcopy
from uuid import UUID

import pytest

from scripts.acceptance_evidence import DIMENSIONS, REJECT_FIELDS, inspect_run, reconciliation_results
from scripts.acceptance import Result
from etl.extract import PAYMENT_SOURCE_COLUMNS


@pytest.fixture
def evidence(tmp_path):
    bid = str(UUID(int=1))
    directory = tmp_path / f"run_{bid}"
    (directory / "landing").mkdir(parents=True)
    # Header whitespace is accepted by extract; strict evidence must preserve it.
    students = b" ma_sv ,ho_ten,ngay_sinh,email,lop,khoa,updated_at \nSV005,Student,2000-01-01,,C,K,2025-01-01\n"
    (directory / "landing/students.csv").write_bytes(students)
    (directory / "landing/payments.jsonl").write_text(json.dumps({key: "value" for key in PAYMENT_SOURCE_COLUMNS})+"\n", encoding="utf-8")
    (directory / "etl.log").write_text(f"INFO | {bid} | batch={bid}\n", encoding="utf-8")
    with (directory / "rejects.csv").open("w", encoding="utf-8", newline="") as handle:
        csv.writer(handle).writerow(REJECT_FIELDS)
    stages = {s: {"input": 1, "valid": 1, "rejected": 0} for s in ("students", "payments")}
    counts = {**deepcopy(stages), "load": {s: {"inserted": 1, "updated": 0, "skipped": 0} for s in stages}}
    dq = {**deepcopy(stages), "reject_by_code": {}, "dimensions": {k: 1.0 for k in DIMENSIONS},
          "dimension_details": {k: {"numerator": 0, "denominator": 1} for k in DIMENSIONS}}
    for name, data in (("counts.json", counts), ("dq_report.json", dq)):
        (directory/name).write_text(json.dumps(data), encoding="utf-8")
    batch = {"batch_id": bid, "run_mode": "FULL", "status": "SUCCESS", "source_file_hash": hashlib.sha256(students).hexdigest(),
             "extracted": 2, "valid": 2, "rejected": 0, "inserted": 2, "updated": 0, "skipped": 0}
    return directory, batch, counts, dq


def test_valid_full_evidence_and_zero_stale(evidence):
    directory, batch, counts, _ = evidence
    rec = inspect_run(directory, batch, counts, [])
    assert rec["counts_ok"] and rec["stale_ok"] and rec["artifacts_ok"]
    assert rec["dq_stale"] == 0
    assert all(r.status == "PASS" and r.mandatory for r in reconciliation_results((rec,rec), Result))


def _stale_row(source, key, row_no=None):
    raw = {"ma_sv": key} if source == "CSV" else {"ma_giao_dich": key}
    return {
        "source": source,
        "row_no": row_no,
        "rule_code": "STALE_RECORD",
        "reason": "Incoming source_updated_at is not newer than existing",
        "disposition": "SKIPPED",
        "raw": raw,
        "raw_record": json.dumps(raw),
    }


def _publish(
    evidence,
    *,
    student_rows,
    payment_rows,
    student_load,
    payment_load,
    stale_rows,
):
    """Rewrite the fixture with controlled load counters and stale rejects."""
    directory, batch, counts, dq = evidence
    student_header = (
        b" ma_sv ,ho_ten,ngay_sinh,email,lop,khoa,updated_at \n"
    )
    students = student_header + b"".join(
        f"{ma_sv},Student,2000-01-01,,C,K,2025-01-01\n".encode("utf-8")
        for ma_sv in student_rows
    )
    (directory / "landing/students.csv").write_bytes(students)
    (directory / "landing/payments.jsonl").write_text(
        "\n".join(
            json.dumps({key: "value" for key in PAYMENT_SOURCE_COLUMNS})
            for _ in payment_rows
        )
        + "\n",
        encoding="utf-8",
    )

    counts["students"] = {
        "input": len(student_rows),
        "valid": len(student_rows),
        "rejected": 0,
    }
    counts["payments"] = {
        "input": len(payment_rows),
        "valid": len(payment_rows),
        "rejected": 0,
    }
    counts["load"] = {"students": student_load, "payments": payment_load}
    dq.update(
        students=deepcopy(counts["students"]),
        payments=deepcopy(counts["payments"]),
        reject_by_code=(
            {"STALE_RECORD": len(stale_rows)} if stale_rows else {}
        ),
    )
    for name, data in (("counts.json", counts), ("dq_report.json", dq)):
        (directory / name).write_text(json.dumps(data), encoding="utf-8")

    batch.update(
        source_file_hash=hashlib.sha256(students).hexdigest(),
        extracted=len(student_rows) + len(payment_rows),
        valid=len(student_rows) + len(payment_rows),
        rejected=len(stale_rows),
        inserted=student_load["inserted"] + payment_load["inserted"],
        updated=student_load["updated"] + payment_load["updated"],
        skipped=student_load["skipped"] + payment_load["skipped"],
    )
    with (directory / "rejects.csv").open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=REJECT_FIELDS)
        writer.writeheader()
        for row in stale_rows:
            writer.writerow(
                {
                    **{k: row[k] for k in REJECT_FIELDS if k != "raw"},
                    "raw": row["raw_record"],
                }
            )
    return stale_rows


def test_stale_and_unchanged_attribute_skips_reconcile(evidence):
    """A student skipped for unchanged attributes has no STALE_RECORD.

    With three accepted student rows, one skipped row is an older-source
    record (one reject) and one is a newer-timestamp no-op (no reject). The
    payment side has no attribute comparison, so its skipped rows must all be
    stale rejects.
    """
    stale_rows = _publish(
        evidence,
        student_rows=("SV005", "SV006", "SV007"),
        payment_rows=("GD000001",),
        student_load={"inserted": 1, "updated": 0, "skipped": 2},
        payment_load={"inserted": 1, "updated": 0, "skipped": 0},
        stale_rows=[_stale_row("CSV", "SV007", row_no=4)],
    )
    directory, batch, counts, _ = evidence

    rec = inspect_run(directory, batch, counts, stale_rows)

    assert rec["stale_errors"] == []
    assert rec["stale_ok"] and rec["counts_ok"] and rec["artifacts_ok"]


def test_unchanged_attribute_skip_without_reject_is_invalid_for_payments(
    evidence,
):
    """Payments only skip for an older source, so a silent skip is a mismatch."""
    stale_rows = _publish(
        evidence,
        student_rows=("SV005",),
        payment_rows=("GD000001", "GD000002"),
        student_load={"inserted": 1, "updated": 0, "skipped": 0},
        payment_load={"inserted": 1, "updated": 0, "skipped": 1},
        stale_rows=[],
    )
    directory, batch, counts, _ = evidence

    rec = inspect_run(directory, batch, counts, stale_rows)

    assert rec["counts_ok"] is True
    assert rec["stale_ok"] is False
    assert any("MYSQL" in error for error in rec["stale_errors"])


@pytest.mark.parametrize("case,gate", [
    ("batch_counter", "T13"), ("csv_changed", "T13"), ("dq_stale", "T14"),
    ("missing", "T15"), ("malformed", "T15"), ("batch_id", "T15"),
    ("csv_malformed", "T15"), ("wrong_json_type", "T15"), ("duplicate_key", "T15"),
    ("bool_counter", "T15"), ("negative_counter", "T15"), ("landing_hash", "T15"),
    ("log_identity", "T15"), ("payment_format", "T15"), ("dimension_format", "T15"),
])
def test_invalid_evidence_blocks_a_mandatory_gate(evidence, case, gate):
    directory, batch, counts, dq = evidence
    control = inspect_run(directory, batch, counts, [])
    if case == "batch_counter": batch["inserted"] += 1
    elif case == "csv_changed":
        with (directory/"rejects.csv").open("a",encoding="utf-8",newline="") as handle:
            csv.writer(handle).writerow(["CSV", "1", "INVALID_VALUE", "synthetic", "REJECTED", "{}"])
    elif case == "dq_stale":
        dq["reject_by_code"]["STALE_RECORD"] = 1
        (directory/"dq_report.json").write_text(json.dumps(dq),encoding="utf-8")
    elif case == "missing": (directory/"counts.json").unlink()
    elif case == "malformed": (directory/"counts.json").write_text("{",encoding="utf-8")
    elif case == "batch_id": batch["batch_id"] = str(UUID(int=2))
    elif case == "csv_malformed": (directory/"rejects.csv").write_text(',"unterminated',encoding="utf-8")
    elif case == "wrong_json_type": (directory/"counts.json").write_text("[]",encoding="utf-8")
    elif case == "duplicate_key": (directory/"counts.json").write_text('{"students":{},"students":{}}',encoding="utf-8")
    elif case in ("bool_counter", "negative_counter"):
        changed = deepcopy(counts);changed["students"]["input"] = True if case == "bool_counter" else -1
        (directory/"counts.json").write_text(json.dumps(changed),encoding="utf-8")
    elif case == "landing_hash": (directory/"landing/students.csv").write_bytes(b"changed")
    elif case == "log_identity": (directory/"etl.log").write_text("other batch",encoding="utf-8")
    elif case == "payment_format": (directory/"landing/payments.jsonl").write_text('[]\n',encoding="utf-8")
    elif case == "dimension_format":
        dq["dimension_details"]["consistency"] = {}
        (directory/"dq_report.json").write_text(json.dumps(dq),encoding="utf-8")
    rec = inspect_run(directory,batch,counts,[])
    rows = reconciliation_results((control,rec),Result)
    failed = next(r for r in rows if r.code == gate)
    assert failed.mandatory and failed.status == "FAIL"
    assert failed.evidence and "run 2" in failed.evidence


@pytest.mark.parametrize("missing_directory,missing_batch", [(True,False),(False,True)])
def test_missing_full_run_cannot_pass(evidence,missing_directory,missing_batch):
    directory,batch,counts,_ = evidence
    rec=inspect_run(None if missing_directory else directory,None if missing_batch else batch,counts,[])
    assert all(r.status=="FAIL" for r in reconciliation_results((rec,rec),Result))
