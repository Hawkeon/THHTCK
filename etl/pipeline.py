"""Pipeline orchestration. Owner: C."""

from __future__ import annotations

from .config import Settings


def run(settings: Settings | None = None, dry_run: bool = False) -> int:
    """Run the full ETL pipeline.

    Steps:
      1. create batch (RUNNING)
      2. extract students + payments
      3. transform students
      4. build known student ids and transform payments
      5. load rejects
      6. load dim + fact in one transaction
      7. build DQ report and artifacts
      8. finish batch (SUCCESS/FAILED)

    Returns 0 on success, 1 on failure.
    """
    raise NotImplementedError("C04: implement pipeline orchestration")
