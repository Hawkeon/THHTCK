"""Generate the deterministic mock sources used by the ETL demo (stream A).

Outputs:
- ``data/raw/sinh_vien.csv``: 60 student rows, 7 columns, UTF-8 (no BOM).
- ``sql/source/02_seed.sql``: 60 rows for ``payment_db.thanh_toan``.

The data is fully synthetic (no real people) and intentionally dirty so that
stream B can exercise normalization, validation, dedup and orphan detection.
``random.seed(42)`` plus fixed iteration order makes repeated runs byte-for-byte
identical.

Usage:
    python scripts/gen_mock_data.py
"""

from __future__ import annotations

import csv
import random
from datetime import date, datetime, timedelta
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
STUDENT_CSV_PATH = PROJECT_ROOT / "data" / "raw" / "sinh_vien.csv"
PAYMENT_SEED_SQL_PATH = PROJECT_ROOT / "sql" / "source" / "02_seed.sql"

SEED = 42

STUDENT_HEADER = (
    "ma_sv",
    "ho_ten",
    "ngay_sinh",
    "email",
    "lop",
    "khoa",
    "updated_at",
)

PAYMENT_COLUMNS = (
    "ma_giao_dich",
    "ma_sinh_vien",
    "so_tien",
    "ngay_thanh_toan",
    "hoc_ky",
    "trang_thai",
    "updated_at",
)

BASE_STUDENT_COUNT = 50
BASE_PAYMENT_COUNT = 47

# Fictional names only; every email uses example.edu.vn.
HO = ("Nguyễn", "Trần", "Lê", "Phạm", "Hoàng", "Vũ", "Đặng", "Bùi", "Đỗ", "Ngô")
DEM = ("Văn", "Thị", "Hữu", "Minh", "Gia", "Bảo", "Thanh", "Quốc", "Ngọc", "Anh")
TEN = (
    "An",
    "Bình",
    "Chi",
    "Dũng",
    "Giang",
    "Hà",
    "Hải",
    "Hạnh",
    "Hùng",
    "Hương",
    "Khánh",
    "Linh",
    "Long",
    "Mai",
    "Minh",
    "Nam",
    "Nga",
    "Ngân",
    "Nhung",
    "Phong",
    "Phúc",
    "Quân",
    "Quỳnh",
    "Sơn",
    "Tâm",
    "Thảo",
    "Thắng",
    "Trang",
    "Trung",
    "Tú",
    "Tùng",
    "Vy",
    "Yến",
    "Khoa",
    "Nhi",
)
CLASSES = ("CNTT1", "CNTT2", "KTPM1", "HTTT1", "ATTT1", "MMT1")
FACULTIES = (
    "Công nghệ thông tin",
    "Kỹ thuật phần mềm",
    "Hệ thống thông tin",
    "An toàn thông tin",
    "Mạng máy tính",
)
DATE_STYLES = ("%d/%m/%Y", "%Y-%m-%d", "%d-%m-%Y")
STATUS_VALUES = ("SUCCESS", "success", "PENDING", "Pending", "FAILED", "failed")


def _iso_dt(value: datetime) -> str:
    return value.strftime("%Y-%m-%d %H:%M:%S")


def _student_id_variant(index: int) -> str:
    """Raw student id that B must normalize to SV<index:03d>."""
    style = index % 6
    if style == 1:
        return f" sv-{index} "
    if style == 2:
        return f"SV-{index:03d}"
    if style == 3:
        return f"sv_{index}"
    if style == 4:
        return f" {index} "
    return f"SV{index:03d}"


def _student_ref_variant(index: int) -> str:
    """Raw student reference inside a payment row."""
    style = index % 4
    if style == 1:
        return f" sv-{index} "
    if style == 2:
        return f"SV-{index:03d}"
    if style == 3:
        return f"sv_{index}"
    return f"SV{index:03d}"


def _payment_id_variant(index: int) -> str:
    """Raw payment id that B must normalize to GD<index:06d>."""
    style = index % 6
    if style == 1:
        return f" gd-{index} "
    if style == 2:
        return f"GD-{index:06d}"
    if style == 3:
        return f"gd_{index}"
    if style == 4:
        return f" {index} "
    return f"GD{index:06d}"


def _student_email(index: int) -> str:
    style = index % 10
    if style == 0:
        return ""
    if style == 1:
        return f" SV{index:03d}@Example.EDU.VN "
    if style == 2:
        return f"sv{index:03d}@example.edu.vn "
    return f"sv{index:03d}@example.edu.vn"


def _money_variant(amount: int, index: int) -> str:
    style = index % 4
    if style == 1:
        return f"{amount:,}".replace(",", ".")
    if style == 2:
        return f"{amount:,}"
    if style == 3:
        return f" {amount} "
    return str(amount)


def _semester_variant(index: int) -> str:
    year = 2025 + index % 2
    term = "HK1" if index % 2 == 0 else "HK2"
    style = index % 3
    if style == 1:
        return f"{term}-{year}"
    if style == 2:
        return f"{term.lower()}-{year}"
    return f"{year}-{term}"


def _status_variant(index: int) -> str:
    return STATUS_VALUES[index % len(STATUS_VALUES)]


def _valid_student_row(index: int) -> dict[str, str]:
    name = f"{random.choice(HO)} {random.choice(DEM)} {random.choice(TEN)}"
    if index % 5 == 0:
        name = f"  {name} "
    birth = date(2002 + random.randrange(4), random.randrange(1, 13), random.randrange(1, 29))
    return {
        "ma_sv": _student_id_variant(index),
        "ho_ten": name,
        "ngay_sinh": birth.strftime(DATE_STYLES[index % 3]),
        "email": _student_email(index),
        "lop": "" if index % 11 == 0 else random.choice(CLASSES),
        "khoa": "" if index % 13 == 0 else random.choice(FACULTIES),
        "updated_at": _iso_dt(datetime(2025, 1, 10, 8, 0) + timedelta(days=index)),
    }


def build_student_rows() -> list[dict[str, str]]:
    """Build 60 student CSV rows: 50 normalizable + 2 duplicate extras + 8 dirty."""
    rows = [_valid_student_row(index) for index in range(1, BASE_STUDENT_COUNT + 1)]

    # Rows 51-52: duplicate ma_sv with a newer updated_at, so B keeps these and
    # supersedes the base rows (SV010, SV020).
    for index in (10, 20):
        duplicate = dict(rows[index - 1])
        duplicate["ma_sv"] = f"SV{index:03d}"
        duplicate["updated_at"] = _iso_dt(
            datetime(2025, 6, 1, 9, 0) + timedelta(hours=index)
        )
        rows.append(duplicate)

    rows.extend(
        [
            {  # Row 53: 31/02/2024 does not exist.
                "ma_sv": "SV051",
                "ho_ten": "Nguyễn Thị Lỗi Ngày",
                "ngay_sinh": "31/02/2024",
                "email": "sv051@example.edu.vn",
                "lop": "CNTT1",
                "khoa": "Công nghệ thông tin",
                "updated_at": "2025-02-01 08:00:00",
            },
            {  # Row 54: month 13 does not exist.
                "ma_sv": "SV052",
                "ho_ten": "Trần Văn Lỗi Ngày",
                "ngay_sinh": "2024-13-01",
                "email": "sv052@example.edu.vn",
                "lop": "CNTT2",
                "khoa": "Kỹ thuật phần mềm",
                "updated_at": "2025-02-02 08:00:00",
            },
            {  # Row 55: missing required ma_sv.
                "ma_sv": "",
                "ho_ten": "Phạm Văn Không Mã",
                "ngay_sinh": "20/05/2004",
                "email": "sv055a@example.edu.vn",
                "lop": "KTPM1",
                "khoa": "Kỹ thuật phần mềm",
                "updated_at": "2025-02-03 08:00:00",
            },
            {  # Row 56: missing required ma_sv.
                "ma_sv": "",
                "ho_ten": "Trần Thị Không Mã",
                "ngay_sinh": "21/06/2004",
                "email": "sv055b@example.edu.vn",
                "lop": "HTTT1",
                "khoa": "Hệ thống thông tin",
                "updated_at": "2025-02-04 08:00:00",
            },
            {  # Row 57: ma_sv does not match ^SV\d{3}$.
                "ma_sv": "SV12A",
                "ho_ten": "Lê Văn Sai Mã",
                "ngay_sinh": "22/07/2004",
                "email": "sv057@example.edu.vn",
                "lop": "ATTT1",
                "khoa": "An toàn thông tin",
                "updated_at": "2025-02-05 08:00:00",
            },
            {  # Row 58: invalid email -> warning, row is kept with email NULL.
                "ma_sv": "SV053",
                "ho_ten": "Lê Văn Sai Email",
                "ngay_sinh": "10/10/2004",
                "email": "abc@",
                "lop": "MMT1",
                "khoa": "Mạng máy tính",
                "updated_at": "2025-02-06 08:00:00",
            },
            {  # Row 59: birth date in the future.
                "ma_sv": "SV054",
                "ho_ten": "Hoàng Thị Tương Lai",
                "ngay_sinh": "01/01/2099",
                "email": "sv054@example.edu.vn",
                "lop": "CNTT1",
                "khoa": "Công nghệ thông tin",
                "updated_at": "2025-02-07 08:00:00",
            },
            {  # Row 60: missing required ho_ten.
                "ma_sv": "SV055",
                "ho_ten": "",
                "ngay_sinh": "12/12/2004",
                "email": "sv055@example.edu.vn",
                "lop": "CNTT2",
                "khoa": "Kỹ thuật phần mềm",
                "updated_at": "2025-02-08 08:00:00",
            },
        ]
    )
    return rows


def _valid_payment_row(index: int) -> dict[str, str]:
    amount = random.randrange(200_000, 5_000_001, 100_000)
    paid_on = date(2025, (index % 12) + 1, (index % 28) + 1)
    return {
        "ma_giao_dich": _payment_id_variant(index),
        "ma_sinh_vien": _student_ref_variant(index),
        "so_tien": _money_variant(amount, index),
        "ngay_thanh_toan": paid_on.strftime(DATE_STYLES[index % 3]),
        "hoc_ky": _semester_variant(index),
        "trang_thai": _status_variant(index),
        "updated_at": _iso_dt(datetime(2025, 1, 15, 9, 0) + timedelta(days=index)),
    }


def build_payment_rows() -> list[dict[str, str]]:
    """Build 60 payment rows: 47 normalizable + 2 duplicate extras + 11 dirty."""
    rows = [_valid_payment_row(index) for index in range(1, BASE_PAYMENT_COUNT + 1)]

    # Rows 48-49: duplicate ma_giao_dich with a newer updated_at, so B keeps
    # these and supersedes the base rows (GD000010, GD000025).
    for index in (10, 25):
        duplicate = dict(rows[index - 1])
        duplicate["ma_giao_dich"] = f"GD{index:06d}"
        duplicate["updated_at"] = _iso_dt(
            datetime(2025, 6, 1, 10, 0) + timedelta(hours=index)
        )
        rows.append(duplicate)

    rows.extend(
        [
            {  # Row 50: negative amount.
                "ma_giao_dich": "GD000048",
                "ma_sinh_vien": "SV001",
                "so_tien": "-500000",
                "ngay_thanh_toan": "15/03/2025",
                "hoc_ky": "2025-HK1",
                "trang_thai": "SUCCESS",
                "updated_at": "2025-03-15 10:00:00",
            },
            {  # Row 51: negative amount with thousand separators.
                "ma_giao_dich": "GD000049",
                "ma_sinh_vien": "SV002",
                "so_tien": "-1.200.000",
                "ngay_thanh_toan": "16/03/2025",
                "hoc_ky": "2025-HK2",
                "trang_thai": "SUCCESS",
                "updated_at": "2025-03-16 10:00:00",
            },
            {  # Row 52: 31/02/2025 does not exist.
                "ma_giao_dich": "GD000050",
                "ma_sinh_vien": "SV003",
                "so_tien": "1500000",
                "ngay_thanh_toan": "31/02/2025",
                "hoc_ky": "2025-HK1",
                "trang_thai": "SUCCESS",
                "updated_at": "2025-03-17 10:00:00",
            },
            {  # Row 53: month 13 does not exist.
                "ma_giao_dich": "GD000051",
                "ma_sinh_vien": "SV004",
                "so_tien": "1500000",
                "ngay_thanh_toan": "2025-13-01",
                "hoc_ky": "2025-HK1",
                "trang_thai": "SUCCESS",
                "updated_at": "2025-03-18 10:00:00",
            },
            {  # Row 54: orphan student.
                "ma_giao_dich": "GD000052",
                "ma_sinh_vien": "SV999",
                "so_tien": "1500000",
                "ngay_thanh_toan": "10/03/2025",
                "hoc_ky": "2025-HK1",
                "trang_thai": "SUCCESS",
                "updated_at": "2025-03-19 10:00:00",
            },
            {  # Row 55: orphan student.
                "ma_giao_dich": "GD000053",
                "ma_sinh_vien": "SV999",
                "so_tien": "1500000",
                "ngay_thanh_toan": "11/03/2025",
                "hoc_ky": "2025-HK1",
                "trang_thai": "SUCCESS",
                "updated_at": "2025-03-20 10:00:00",
            },
            {  # Row 56: ma_giao_dich does not match ^GD\d{6}$.
                "ma_giao_dich": "GD12A",
                "ma_sinh_vien": "SV001",
                "so_tien": "1500000",
                "ngay_thanh_toan": "12/03/2025",
                "hoc_ky": "2025-HK1",
                "trang_thai": "SUCCESS",
                "updated_at": "2025-03-21 10:00:00",
            },
            {  # Row 57: invalid semester.
                "ma_giao_dich": "GD000054",
                "ma_sinh_vien": "SV002",
                "so_tien": "1500000",
                "ngay_thanh_toan": "13/03/2025",
                "hoc_ky": "HK9-2025",
                "trang_thai": "SUCCESS",
                "updated_at": "2025-03-22 10:00:00",
            },
            {  # Row 58: invalid status.
                "ma_giao_dich": "GD000055",
                "ma_sinh_vien": "SV003",
                "so_tien": "1500000",
                "ngay_thanh_toan": "14/03/2025",
                "hoc_ky": "2025-HK1",
                "trang_thai": "DONE",
                "updated_at": "2025-03-23 10:00:00",
            },
            {  # Row 59: payment date in the future.
                "ma_giao_dich": "GD000056",
                "ma_sinh_vien": "SV004",
                "so_tien": "1500000",
                "ngay_thanh_toan": "01/01/2099",
                "hoc_ky": "2025-HK1",
                "trang_thai": "SUCCESS",
                "updated_at": "2025-03-24 10:00:00",
            },
            {  # Row 60: missing required so_tien.
                "ma_giao_dich": "GD000057",
                "ma_sinh_vien": "SV005",
                "so_tien": "",
                "ngay_thanh_toan": "15/03/2025",
                "hoc_ky": "2025-HK2",
                "trang_thai": "SUCCESS",
                "updated_at": "2025-03-25 10:00:00",
            },
        ]
    )
    return rows


def _write_students_csv(rows: list[dict[str, str]]) -> None:
    STUDENT_CSV_PATH.parent.mkdir(parents=True, exist_ok=True)
    with STUDENT_CSV_PATH.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(
            handle,
            fieldnames=STUDENT_HEADER,
            lineterminator="\n",
        )
        writer.writeheader()
        writer.writerows(rows)


def _sql_literal(value: str) -> str:
    escaped = value.replace("\\", "\\\\").replace("'", "''")
    return f"'{escaped}'"


def build_seed_sql(rows: list[dict[str, str]]) -> str:
    values = [
        "  (" + ", ".join(_sql_literal(row[column]) for column in PAYMENT_COLUMNS) + ")"
        for row in rows
    ]
    lines = [
        "-- Generated by scripts/gen_mock_data.py. Do not edit by hand.",
        "-- Target: payment_db.thanh_toan (schema in sql/source/01_schema.sql).",
        "-- 60 rows: 47 normalizable + 2 duplicate extras + 11 dirty rows.",
        "",
        "SET NAMES utf8mb4;",
        "USE payment_db;",
        "",
        "-- Deterministic reseed of the demo-only source table.",
        "DELETE FROM thanh_toan;",
        "",
        "INSERT INTO thanh_toan",
        "  (ma_giao_dich, ma_sinh_vien, so_tien, ngay_thanh_toan, hoc_ky, trang_thai, updated_at)",
        "VALUES",
        ",\n".join(values) + ";",
        "",
    ]
    return "\n".join(lines)


def main() -> int:
    random.seed(SEED)
    students = build_student_rows()
    payments = build_payment_rows()
    _write_students_csv(students)
    PAYMENT_SEED_SQL_PATH.parent.mkdir(parents=True, exist_ok=True)
    PAYMENT_SEED_SQL_PATH.write_text(
        build_seed_sql(payments), encoding="utf-8", newline="\n"
    )
    print(f"Wrote {len(students)} student rows -> {STUDENT_CSV_PATH}")
    print(f"Wrote {len(payments)} payment rows -> {PAYMENT_SEED_SQL_PATH}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
