"""Shared CSV record parsing for extract and transform (BUG 6).

Extract used to split the decoded text on physical lines before handing each
line to ``csv.reader``, so a quoted field containing CRLF/LF became several
records. This module is the single source of truth both layers use:

- :func:`split_records` walks the decoded text quote-aware and returns one raw
  string per *logical* CSV record, including embedded newlines.
- :func:`parse_record` parses one raw record with ``csv.reader(strict=True)``.
- :func:`pad_cells` pads short records; callers compare ``len(cells)`` with the
  header width to detect extra cells.

An unterminated quote is data damage, not a reason to drop the batch: the
scanner keeps the remaining physical lines as one malformed logical record and
``parse_record`` reports the error. Extract stores it as a staging row and
transform turns that raw text into ``INVALID_CSV_ROW``.
"""

from __future__ import annotations

import csv
import io
from dataclasses import dataclass


@dataclass(frozen=True)
class CsvRecord:
    """One logical CSV record and its parsed cells.

    ``error`` is set when strict parsing failed; ``cells`` is then empty and
    the raw text must be preserved for the reject record.
    """

    raw: str
    cells: tuple[str, ...]
    error: str | None = None

    @property
    def is_malformed(self) -> bool:
        return self.error is not None

    @property
    def cell_count(self) -> int | None:
        return None if self.is_malformed else len(self.cells)


def split_records(text: str) -> list[str]:
    """Split decoded CSV text into logical records, quote-aware.

    Newlines inside a quoted field stay in the record. The record's own
    trailing line terminator is removed, so ``raw`` matches the historical
    ``raw_line`` shape (no trailing newline) while embedded ones are kept.

    Quoting follows the :mod:`csv` defaults: a quote opens a field only at the
    start of that field, and ``""`` inside a quoted field is an escaped quote.
    """
    records: list[str] = []
    start = 0
    index = 0
    length = len(text)
    in_quotes = False
    field_start = True

    while index < length:
        char = text[index]
        if in_quotes:
            if char == '"':
                if index + 1 < length and text[index + 1] == '"':
                    index += 2
                    continue
                in_quotes = False
            index += 1
            continue

        if char == '"' and field_start:
            in_quotes = True
            field_start = False
            index += 1
            continue
        if char == ",":
            field_start = True
            index += 1
            continue
        if char == "\r" or char == "\n":
            records.append(text[start:index])
            if char == "\r" and index + 1 < length and text[index + 1] == "\n":
                index += 2
            else:
                index += 1
            start = index
            field_start = True
            continue

        field_start = False
        index += 1

    if start < length:
        # Covers a final record without a terminator and an unterminated
        # quote (the scanner is still in_quotes, so the rest is one record).
        records.append(text[start:])
    return records


def parse_record(raw: str) -> CsvRecord:
    """Parse one raw logical record with strict CSV semantics."""
    try:
        cells = next(csv.reader(io.StringIO(raw, newline=""), strict=True), [])
    except csv.Error as exc:
        return CsvRecord(raw=raw, cells=(), error=str(exc))
    return CsvRecord(raw=raw, cells=tuple(cells))


def pad_cells(cells: tuple[str, ...], width: int) -> tuple[str, ...]:
    """Right-pad a short record with empty cells; leave extra cells intact."""
    if len(cells) >= width:
        return cells
    return cells + ("",) * (width - len(cells))
