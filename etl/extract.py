"""Extract layer. Owner: A. Do not transform or validate business rules here."""

from __future__ import annotations

from .config import Settings


def extract_students(batch_id: str, settings: Settings | None = None) -> int:
    """Read data/raw/sinh_vien.csv, copy to landing, insert raw rows into stg_sinh_vien.

    Returns the number of rows inserted into staging.
    Raises ExtractError on fatal source problems (bad header, unreadable file).
    """
    raise NotImplementedError("A05: implement CSV extractor")


def extract_payments(batch_id: str, settings: Settings | None = None) -> int:
    """Read MySQL payment_db.thanh_toan, copy to landing, insert raw rows into stg_thanh_toan.

    Returns the number of rows inserted into staging.
    Raises ExtractError when the source database is unavailable.
    """
    raise NotImplementedError("A06: implement MySQL extractor")
