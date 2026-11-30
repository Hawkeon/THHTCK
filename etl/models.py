"""Canonical data contracts shared by A, B and C.

Do not change these models without updating docs/contracts.md and notifying the team.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field


class StudentCanonical(BaseModel):
    """A cleaned student row ready for dim_sinh_vien."""

    model_config = ConfigDict(extra="forbid")

    ma_sv: str = Field(pattern=r"^SV\d{3}$")
    ho_ten: str = Field(min_length=1, max_length=100)
    ngay_sinh: date
    email: str | None = Field(default=None, max_length=100)
    lop: str | None = Field(default=None, max_length=20)
    khoa: str | None = Field(default=None, max_length=100)
    source_updated_at: datetime | None = None


class PaymentCanonical(BaseModel):
    """A cleaned payment row ready for fact_thanh_toan."""

    model_config = ConfigDict(extra="forbid")

    ma_giao_dich: str = Field(pattern=r"^GD\d{6}$")
    ma_sv: str = Field(pattern=r"^SV\d{3}$")
    so_tien: int = Field(gt=0, le=1_000_000_000)
    ngay_thanh_toan: date
    hoc_ky: str = Field(pattern=r"^\d{4}-HK[12]$")
    trang_thai: Literal["SUCCESS", "PENDING", "FAILED"]
    source_updated_at: datetime | None = None


class RejectRecord(BaseModel):
    """A row that was rejected, superseded or skipped.

    Stored in etl_reject with the raw record so it can be investigated/reprocessed.
    """

    model_config = ConfigDict(extra="forbid")

    source: Literal["CSV", "MYSQL"]
    raw: dict[str, Any]
    rule_code: str = Field(min_length=1, max_length=50)
    reason: str = Field(min_length=1, max_length=255)
    disposition: Literal["REJECTED", "SUPERSEDED", "SKIPPED"] = "REJECTED"
    row_no: int | None = None


@dataclass
class TransformResult:
    """Output of one transform step."""

    valid: list[StudentCanonical | PaymentCanonical] = field(default_factory=list)
    rejects: list[RejectRecord] = field(default_factory=list)
    input_count: int = 0
    valid_count: int = 0
    reject_count: int = 0

    def finalize(self) -> "TransformResult":
        """Recompute counts from the lists. Call before returning."""
        self.valid_count = len(self.valid)
        self.reject_count = len(self.rejects)
        return self


@dataclass
class LoadStats:
    """Counts returned by a load function."""

    inserted: int = 0
    updated: int = 0
    skipped: int = 0

    @property
    def total(self) -> int:
        return self.inserted + self.updated + self.skipped
