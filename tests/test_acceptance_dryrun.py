"""Acceptance harness dry-run contract (spec 5.5).

``--dry-run`` must print the T01-T12 plan and touch nothing: no DB, no
subprocess, no files under docs/evidence/.
"""

from __future__ import annotations

import importlib.util
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest

from etl.config import PROJECT_ROOT

EVIDENCE_DIR = PROJECT_ROOT / "docs" / "evidence"


def _load_acceptance() -> Any:
    """Import scripts/acceptance.py without running the harness."""
    path = PROJECT_ROOT / "scripts" / "acceptance.py"
    spec = importlib.util.spec_from_file_location("acceptance_under_test", path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    # dataclasses resolve field annotations through sys.modules[__module__].
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def _evidence_snapshot() -> set[Path]:
    if not EVIDENCE_DIR.exists():
        return set()
    return {path for path in EVIDENCE_DIR.iterdir()}


def test_dry_run_prints_plan_and_writes_nothing() -> None:
    before = _evidence_snapshot()

    result = subprocess.run(
        [sys.executable, "scripts/acceptance.py", "--dry-run"],
        cwd=PROJECT_ROOT,
        capture_output=True,
        text=True,
        encoding="utf-8",
        timeout=60,
    )

    assert result.returncode == 0, result.stderr
    for code in (f"T{i:02d}" for i in range(1, 13)):
        assert code in result.stdout, f"{code} missing from dry-run plan"
    assert "--reset" in result.stdout
    assert _evidence_snapshot() == before


def test_artifacts_use_persistent_evidence_directory() -> None:
    module = _load_acceptance()

    assert module.RUNS_DIR == EVIDENCE_DIR / "runs"
    assert module.RUNS_DIR.is_absolute()


def test_reconciliation_rows_link_to_run_directories() -> None:
    module = _load_acceptance()
    rec = {
        "batch_id": "abc-123",
        "batch_rejected": 0,
        "transform_rejects": 0,
        "reject_total": 0,
        "stale_total": 0,
        "csv_data_rows": 0,
        "dq_stale": 0,
        "consistency": 1.0,
        "consistency_flag": None,
        "counts_ok": True,
        "stale_ok": True,
    }

    text = "\n".join(module._reconciliation_lines(rec, label="Run 1"))

    assert "runs/run_abc-123/" in text
    assert "[artifact files](runs/run_abc-123/)" in text


def test_trend_must_contain_current_run_batch_ids() -> None:
    module = _load_acceptance()
    text = "| batch | completeness |\n| run-1 | 1.0 |\n| run-2 | 1.0 |"

    assert module._trend_covers_batches(text, ("run-1", "run-2"))
    assert not module._trend_covers_batches(text, ("run-1", "run-3"))
    assert not module._trend_covers_batches(text, (None, None))


def test_report_wording_points_at_persistent_runs(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    module = _load_acceptance()
    monkeypatch.setattr(module, "REPORT_PATH", tmp_path / "acceptance-report.md")
    monkeypatch.setattr(module, "TABLES_PATH", tmp_path / "report-tables.md")
    pre = {
        "dim_sinh_vien": 0,
        "fact_thanh_toan": 0,
        "stg_sinh_vien": 0,
        "stg_thanh_toan": 0,
        "etl_reject": 0,
    }

    module._write_reports(
        results=[],
        pre=pre,
        run1=None,
        run2=None,
        run1_dir=None,
        dq1=None,
        exit_code=0,
        recon1=None,
        recon2=None,
    )

    report = (tmp_path / "acceptance-report.md").read_text(encoding="utf-8")
    assert "persistent" in report.lower()
    assert "temporary" not in report.lower()
    assert "docs/evidence/runs/" in report
