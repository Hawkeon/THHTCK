"""Acceptance harness dry-run contract (spec 5.5).

``--dry-run`` must print the T01-T12 plan and touch nothing: no DB, no
subprocess, no files under docs/evidence/.
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

from etl.config import PROJECT_ROOT

EVIDENCE_DIR = PROJECT_ROOT / "docs" / "evidence"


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
