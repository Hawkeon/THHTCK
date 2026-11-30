"""Batch audit lifecycle. Owner: C."""

from __future__ import annotations

from .config import Settings


def create_batch(
    batch_id: str,
    run_mode: str = "FULL",
    source_file_hash: str | None = None,
    settings: Settings | None = None,
) -> None:
    """Insert etl_batch with status RUNNING and commit immediately."""
    raise NotImplementedError("C03: implement create_batch")


def update_batch_counts(
    batch_id: str,
    *,
    extracted: int | None = None,
    valid: int | None = None,
    rejected: int | None = None,
    inserted: int | None = None,
    updated: int | None = None,
    skipped: int | None = None,
    settings: Settings | None = None,
) -> None:
    """Update only the provided count columns."""
    raise NotImplementedError("C03: implement update_batch_counts")


def finish_batch(
    batch_id: str,
    status: str,
    error_message: str | None = None,
    settings: Settings | None = None,
) -> None:
    """Set status SUCCESS/FAILED, finished_at and optional error_message."""
    raise NotImplementedError("C03: implement finish_batch")


def get_batch(batch_id: str, settings: Settings | None = None) -> dict | None:
    """Return one etl_batch row as a dict (for tests/evidence)."""
    raise NotImplementedError("C03: implement get_batch")
