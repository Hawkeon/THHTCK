"""Opt-in stage timings used by ``scripts/benchmark.py``.

The pipeline is instrumented with :meth:`StageTimings.mark` calls. When the
``ETL_STAGE_TIMINGS`` environment variable is unset every mark is a no-op, so a
normal ``python -m etl run`` behaves exactly as before. When it points at a
file, :class:`StageTimings` writes a small JSON document with the wall time of
each stage.
"""

from __future__ import annotations

import json
import os
import time
from dataclasses import dataclass, field
from pathlib import Path

from .logging import get_logger

ENV_VAR = "ETL_STAGE_TIMINGS"

logger = get_logger(__name__)


@dataclass
class StageTimings:
    """Collect one ``{"stage", "seconds", "rows"}`` entry per pipeline step."""

    path: Path | None = None
    _started_at: float = field(default_factory=time.perf_counter)
    _last_mark: float = field(default_factory=time.perf_counter)
    stages: list[dict[str, object]] = field(default_factory=list)

    @classmethod
    def from_env(cls) -> "StageTimings":
        value = os.getenv(ENV_VAR)
        return cls(path=Path(value) if value else None)

    @property
    def enabled(self) -> bool:
        return self.path is not None

    def mark(self, stage: str, rows: int | None = None) -> None:
        """Close the current stage. No-op when timings are disabled."""
        if not self.enabled:
            return
        now = time.perf_counter()
        self.stages.append(
            {
                "stage": stage,
                "seconds": round(now - self._last_mark, 6),
                "rows": rows,
            }
        )
        self._last_mark = now

    def write(self) -> None:
        """Persist the collected timings. Failures never break the pipeline."""
        if self.path is None:
            return
        payload = {
            "total_seconds": round(time.perf_counter() - self._started_at, 6),
            "stages": self.stages,
        }
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            temporary = self.path.with_name(self.path.name + ".tmp")
            temporary.write_text(
                json.dumps(payload, ensure_ascii=False, indent=2) + "\n",
                encoding="utf-8",
            )
            temporary.replace(self.path)
        except OSError:
            logger.exception("Could not write stage timings to %s", self.path)
