"""Integration tests for the transform layer (B05/B06) and DQ report (B07).

These tests need the shared MySQL from docker-compose (edu_dw schema).
Every test inserts fixtures under a unique batch_id and deletes only those rows
afterwards; other batches are never touched.
"""

from __future__ import annotations

import json
import uuid
from datetime import date, datetime

import pytest

from etl.config import PROJECT_ROOT, Settings, load_settings
from etl.db import target_connection
from etl.dq import build_dq_report, rejects_to_rows
from etl.models import (
    LoadStats,
    PaymentCanonical,
    RejectRecord,
    StudentCanonical,
    TransformResult,
)
from etl.transform import Candidate, deduplicate, transform_payments, transform_students

STUDENT_INSERT = """
INSERT INTO stg_sinh_vien
  (batch_id, row_no, ma_sv_raw, ho_ten_raw, ngay_sinh_raw, email_raw,
   lop_raw, khoa_raw, updated_at_raw, raw_line)
VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
"""

PAYMENT_INSERT = """
INSERT INTO stg_thanh_toan
  (batch_id, row_no, ma_giao_dich_raw, ma_sv_raw, so_tien_raw,
   ngay_thanh_toan_raw, hoc_ky_raw, trang_thai_raw, updated_at_raw, raw_json)
VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
"""

CONTRACT_REJECT_CODES = (
    "MISSING_REQUIRED_FIELD",
    "INVALID_STUDENT_ID",
    "INVALID_PAYMENT_ID",
    "INVALID_DATE",
    "FUTURE_DATE",
    "INVALID_AMOUNT",
    "INVALID_SEMESTER",
    "INVALID_STATUS",
    "INVALID_EMAIL",
    "DUPLICATE",
    "STALE_RECORD",
    "ORPHAN_STUDENT",
    "INVALID_HEADER",
    "INVALID_ENCODING",
    "DB_UNAVAILABLE",
    "UNKNOWN_ERROR",
)


@pytest.fixture(scope="session")
def settings() -> Settings:
    return load_settings(PROJECT_ROOT / "config" / "etl.yaml")


@pytest.fixture()
def batch_id(settings: Settings):
    value = str(uuid.uuid4())
    yield value
    _delete_batch(settings, value)


def _delete_batch(settings: Settings, batch_id: str) -> None:
    with target_connection(settings) as connection:
        with connection.cursor() as cursor:
            cursor.execute("DELETE FROM stg_sinh_vien WHERE batch_id = %s", (batch_id,))
            cursor.execute("DELETE FROM stg_thanh_toan WHERE batch_id = %s", (batch_id,))
        connection.commit()


def _student_row(**overrides) -> dict:
    row = {
        "ma_sv_raw": "SV001",
        "ho_ten_raw": "Nguyễn Văn An",
        "ngay_sinh_raw": "15/03/2004",
        "email_raw": "an@example.edu.vn",
        "lop_raw": "CNTT01",
        "khoa_raw": "Công nghệ thông tin",
        "updated_at_raw": "2025-01-10 08:00:00",
    }
    row.update(overrides)
    return row


def _payment_row(**overrides) -> dict:
    row = {
        "ma_giao_dich_raw": "GD000001",
        "ma_sv_raw": "SV001",
        "so_tien_raw": "1.500.000",
        "ngay_thanh_toan_raw": "15/01/2025",
        "hoc_ky_raw": "HK1-2025",
        "trang_thai_raw": "success",
        "updated_at_raw": "2025-01-15 09:00:00",
    }
    row.update(overrides)
    return row


def _insert_students(settings: Settings, batch_id: str, rows: list[dict]) -> None:
    with target_connection(settings) as connection:
        with connection.cursor() as cursor:
            for index, row in enumerate(rows, start=1):
                cursor.execute(
                    STUDENT_INSERT,
                    (
                        batch_id,
                        row.get("row_no", index),
                        row.get("ma_sv_raw"),
                        row.get("ho_ten_raw"),
                        row.get("ngay_sinh_raw"),
                        row.get("email_raw"),
                        row.get("lop_raw"),
                        row.get("khoa_raw"),
                        row.get("updated_at_raw"),
                        row.get("raw_line", "fixture"),
                    ),
                )
        connection.commit()


def _insert_payments(settings: Settings, batch_id: str, rows: list[dict]) -> None:
    with target_connection(settings) as connection:
        with connection.cursor() as cursor:
            for index, row in enumerate(rows, start=1):
                cursor.execute(
                    PAYMENT_INSERT,
                    (
                        batch_id,
                        row.get("row_no", index),
                        row.get("ma_giao_dich_raw"),
                        row.get("ma_sv_raw"),
                        row.get("so_tien_raw"),
                        row.get("ngay_thanh_toan_raw"),
                        row.get("hoc_ky_raw"),
                        row.get("trang_thai_raw"),
                        row.get("updated_at_raw"),
                        json.dumps(row, ensure_ascii=False, sort_keys=True),
                    ),
                )
        connection.commit()


def _codes(result: TransformResult) -> set[str]:
    return {reject.rule_code for reject in result.rejects}


@pytest.mark.integration
def test_transform_students_normalizes_and_counts(settings, batch_id) -> None:
    _insert_students(
        settings,
        batch_id,
        [
            _student_row(
                ma_sv_raw=" sv-1 ",
                ho_ten_raw="  Nguyễn   Văn  An ",
                ngay_sinh_raw="15-03-2004",
                email_raw=" A@B.COM ",
                lop_raw="  CNTT 01 ",
                khoa_raw=" Công nghệ thông tin ",
            )
        ],
    )

    result = transform_students(batch_id, settings)

    assert result.input_count == 1
    assert result.valid_count == 1
    assert result.reject_count == 0
    student = result.valid[0]
    assert student.ma_sv == "SV001"
    assert student.ho_ten == "Nguyễn Văn An"
    assert student.ngay_sinh == date(2004, 3, 15)
    assert student.email == "a@b.com"
    assert student.lop == "CNTT 01"
    assert student.khoa == "Công nghệ thông tin"
    assert student.source_updated_at == datetime(2025, 1, 10, 8, 0)


@pytest.mark.integration
def test_transform_students_rejects_invalid_rows(settings, batch_id) -> None:
    _insert_students(
        settings,
        batch_id,
        [
            _student_row(ngay_sinh_raw="31/02/2024"),  # INVALID_DATE
            _student_row(ma_sv_raw=""),  # MISSING_REQUIRED_FIELD
            _student_row(ma_sv_raw="SV01A"),  # INVALID_STUDENT_ID
            _student_row(ngay_sinh_raw="01/01/2099"),  # FUTURE_DATE
            _student_row(ma_sv_raw="SV010", email_raw=None),  # valid, optional
        ],
    )

    result = transform_students(batch_id, settings)

    assert result.input_count == 5
    assert result.valid_count == 1
    assert result.reject_count == 4
    assert result.input_count == result.valid_count + result.reject_count
    assert _codes(result) == {
        "INVALID_DATE",
        "MISSING_REQUIRED_FIELD",
        "INVALID_STUDENT_ID",
        "FUTURE_DATE",
    }
    assert result.valid[0].ma_sv == "SV010"
    assert result.valid[0].email is None


@pytest.mark.integration
def test_transform_students_dedup_keeps_newest_and_is_deterministic(
    settings, batch_id
) -> None:
    _insert_students(
        settings,
        batch_id,
        [
            _student_row(
                ma_sv_raw="SV005",
                updated_at_raw="2025-01-01 08:00:00",
                ho_ten_raw="Bản cũ",
            ),
            _student_row(
                ma_sv_raw="SV005",
                updated_at_raw="2025-03-01 08:00:00",
                ho_ten_raw="Bản mới",
            ),
            _student_row(
                ma_sv_raw="SV005",
                updated_at_raw="2025-02-01 08:00:00",
                ho_ten_raw="Bản giữa",
            ),
        ],
    )

    first = transform_students(batch_id, settings)
    second = transform_students(batch_id, settings)

    assert first.input_count == 3
    assert first.valid_count == 1
    assert first.reject_count == 2
    assert first.valid[0].ho_ten == "Bản mới"
    assert all(reject.rule_code == "DUPLICATE" for reject in first.rejects)
    assert all(reject.disposition == "SUPERSEDED" for reject in first.rejects)
    assert {reject.row_no for reject in first.rejects} == {1, 3}
    assert all("kept row_no=2" in reject.reason for reject in first.rejects)

    first_view = [
        (student.ma_sv, student.ho_ten, student.source_updated_at)
        for student in first.valid
    ]
    second_view = [
        (student.ma_sv, student.ho_ten, student.source_updated_at)
        for student in second.valid
    ]
    assert first_view == second_view
    assert [(r.row_no, r.rule_code, r.reason) for r in first.rejects] == [
        (r.row_no, r.rule_code, r.reason) for r in second.rejects
    ]


@pytest.mark.integration
def test_transform_students_dedup_tie_prefers_higher_row_no(settings, batch_id) -> None:
    _insert_students(
        settings,
        batch_id,
        [
            _student_row(ma_sv_raw="SV006", updated_at_raw="2025-01-01 08:00:00"),
            _student_row(ma_sv_raw="SV006", updated_at_raw="2025-01-01 08:00:00"),
        ],
    )

    result = transform_students(batch_id, settings)

    assert result.valid_count == 1
    assert result.reject_count == 1
    assert result.rejects[0].row_no == 1
    assert "kept row_no=2" in result.rejects[0].reason
    assert "row_no DESC" in result.rejects[0].reason


@pytest.mark.integration
def test_transform_students_dedup_variant_ids_collide(settings, batch_id) -> None:
    _insert_students(
        settings,
        batch_id,
        [
            _student_row(ma_sv_raw="SV007", updated_at_raw="2025-01-01 08:00:00"),
            _student_row(ma_sv_raw=" sv-7 ", updated_at_raw="2025-02-01 08:00:00"),
        ],
    )

    result = transform_students(batch_id, settings)

    assert result.valid_count == 1
    assert result.valid[0].ma_sv == "SV007"
    assert result.reject_count == 1
    assert result.rejects[0].rule_code == "DUPLICATE"


def test_deduplicate_null_updated_at_uses_row_no() -> None:
    low = StudentCanonical(
        ma_sv="SV001",
        ho_ten="Low",
        ngay_sinh=date(2004, 1, 1),
        source_updated_at=None,
    )
    high = StudentCanonical(
        ma_sv="SV001",
        ho_ten="High",
        ngay_sinh=date(2004, 1, 1),
        source_updated_at=None,
    )

    kept, rejects = deduplicate(
        [
            Candidate(row_no=1, record=low, raw={"row": 1}),
            Candidate(row_no=3, record=high, raw={"row": 3}),
        ],
        "ma_sv",
        "CSV",
    )

    assert len(kept) == 1
    assert kept[0].ho_ten == "High"
    assert len(rejects) == 1
    assert rejects[0].row_no == 1
    assert "kept row_no=3" in rejects[0].reason
    assert "null source_updated_at" in rejects[0].reason


def test_deduplicate_prefers_timestamp_over_null_row_no() -> None:
    timestamped = StudentCanonical(
        ma_sv="SV001",
        ho_ten="Timestamped",
        ngay_sinh=date(2004, 1, 1),
        source_updated_at=datetime(2025, 1, 1, 8, 0),
    )
    null_timestamp = StudentCanonical(
        ma_sv="SV001",
        ho_ten="Null timestamp",
        ngay_sinh=date(2004, 1, 1),
        source_updated_at=None,
    )

    kept, rejects = deduplicate(
        [
            Candidate(row_no=9, record=null_timestamp, raw={"row": 9}),
            Candidate(row_no=1, record=timestamped, raw={"row": 1}),
        ],
        "ma_sv",
        "CSV",
    )

    assert len(kept) == 1
    assert kept[0].ho_ten == "Timestamped"
    assert rejects[0].row_no == 9


@pytest.mark.integration
def test_transform_students_invalid_email_warns_but_keeps_row(settings, batch_id) -> None:
    _insert_students(settings, batch_id, [_student_row(email_raw="abc@")])

    result = transform_students(batch_id, settings)

    assert result.valid_count == 1
    assert result.reject_count == 0
    assert result.valid[0].email is None
    assert len(result.warnings) == 1
    assert result.warnings[0]["rule_code"] == "INVALID_EMAIL"

    report = build_dq_report(result, TransformResult().finalize(), {})
    assert report["warnings"] == {"INVALID_EMAIL": 1}


@pytest.mark.integration
def test_transform_students_empty_batch_returns_zeroes(settings, batch_id) -> None:
    result = transform_students(batch_id, settings)

    assert result.input_count == 0
    assert result.valid_count == 0
    assert result.reject_count == 0


@pytest.mark.integration
def test_transform_reads_only_the_requested_batch(settings, batch_id) -> None:
    other_batch = str(uuid.uuid4())
    try:
        _insert_students(settings, batch_id, [_student_row(ma_sv_raw="SV001")])
        _insert_students(settings, other_batch, [_student_row(ma_sv_raw="SV002")])

        result = transform_students(batch_id, settings)

        assert result.input_count == 1
        assert [student.ma_sv for student in result.valid] == ["SV001"]
    finally:
        _delete_batch(settings, other_batch)


@pytest.mark.integration
def test_transform_payments_normalizes_and_counts(settings, batch_id) -> None:
    _insert_payments(
        settings,
        batch_id,
        [
            _payment_row(
                ma_giao_dich_raw="gd 1",
                ma_sv_raw=" sv-1 ",
                so_tien_raw="1.500.000",
                ngay_thanh_toan_raw="15-01-2025",
                hoc_ky_raw="HK1-2025",
                trang_thai_raw="success",
            )
        ],
    )

    result = transform_payments(batch_id, {"SV001"}, settings)

    assert result.input_count == 1
    assert result.valid_count == 1
    assert result.reject_count == 0
    payment = result.valid[0]
    assert payment.ma_giao_dich == "GD000001"
    assert payment.ma_sv == "SV001"
    assert payment.so_tien == 1_500_000
    assert payment.ngay_thanh_toan == date(2025, 1, 15)
    assert payment.hoc_ky == "2025-HK1"
    assert payment.trang_thai == "SUCCESS"


@pytest.mark.integration
def test_transform_payments_rejects_invalid_rows(settings, batch_id) -> None:
    _insert_payments(
        settings,
        batch_id,
        [
            _payment_row(so_tien_raw="-500000"),  # INVALID_AMOUNT
            _payment_row(ma_giao_dich_raw="GD12A"),  # INVALID_PAYMENT_ID
            _payment_row(ngay_thanh_toan_raw="31/02/2025"),  # INVALID_DATE
            _payment_row(ngay_thanh_toan_raw="01/01/2099"),  # FUTURE_DATE
            _payment_row(hoc_ky_raw="HK1-25"),  # INVALID_SEMESTER
            _payment_row(trang_thai_raw="DONE"),  # INVALID_STATUS
            _payment_row(ma_sv_raw=""),  # MISSING_REQUIRED_FIELD
        ],
    )

    result = transform_payments(batch_id, {"SV001"}, settings)

    assert result.input_count == 7
    assert result.valid_count == 0
    assert result.reject_count == 7
    assert _codes(result) == {
        "INVALID_AMOUNT",
        "INVALID_PAYMENT_ID",
        "INVALID_DATE",
        "FUTURE_DATE",
        "INVALID_SEMESTER",
        "INVALID_STATUS",
        "MISSING_REQUIRED_FIELD",
    }
    assert result.input_count == result.valid_count + result.reject_count


@pytest.mark.integration
def test_transform_payments_invalid_payment_id(settings, batch_id) -> None:
    _insert_payments(settings, batch_id, [_payment_row(ma_giao_dich_raw="GD12A")])

    result = transform_payments(batch_id, {"SV001"}, settings)

    assert result.reject_count == 1
    assert result.rejects[0].rule_code == "INVALID_PAYMENT_ID"


@pytest.mark.integration
def test_transform_payments_orphan_student_is_rejected(settings, batch_id) -> None:
    _insert_payments(
        settings,
        batch_id,
        [
            _payment_row(ma_sv_raw="SV999"),  # orphan
            _payment_row(ma_giao_dich_raw="GD000002", ma_sv_raw="SV001"),
        ],
    )

    result = transform_payments(batch_id, {"SV001"}, settings)

    assert result.valid_count == 1
    assert result.reject_count == 1
    assert result.rejects[0].rule_code == "ORPHAN_STUDENT"
    assert result.rejects[0].row_no == 1


@pytest.mark.integration
def test_transform_payments_dedup_keeps_newest(settings, batch_id) -> None:
    _insert_payments(
        settings,
        batch_id,
        [
            _payment_row(
                ma_giao_dich_raw="GD000005",
                so_tien_raw="100000",
                updated_at_raw="2025-01-01 08:00:00",
            ),
            _payment_row(
                ma_giao_dich_raw="GD000005",
                so_tien_raw="200000",
                updated_at_raw="2025-02-01 08:00:00",
            ),
        ],
    )

    result = transform_payments(batch_id, {"SV001"}, settings)

    assert result.input_count == 2
    assert result.valid_count == 1
    assert result.reject_count == 1
    assert result.valid[0].so_tien == 200_000
    assert result.rejects[0].rule_code == "DUPLICATE"
    assert result.rejects[0].disposition == "SUPERSEDED"
    assert "kept row_no=2" in result.rejects[0].reason


def test_build_dq_report_shape_and_reconciliation() -> None:
    students = TransformResult(
        valid=[
            StudentCanonical(
                ma_sv="SV001",
                ho_ten="An",
                ngay_sinh=date(2004, 1, 1),
                email=None,
            )
        ],
        rejects=[
            RejectRecord(
                source="CSV",
                raw={"ma_sv_raw": "SV002"},
                rule_code="INVALID_DATE",
                reason="bad date",
                row_no=2,
            )
        ],
        input_count=2,
    ).finalize()
    payments = TransformResult(
        valid=[
            PaymentCanonical(
                ma_giao_dich="GD000001",
                ma_sv="SV001",
                so_tien=1000,
                ngay_thanh_toan=date(2025, 1, 1),
                hoc_ky="2025-HK1",
                trang_thai="SUCCESS",
            )
        ],
        rejects=[],
        input_count=1,
    ).finalize()

    report = build_dq_report(
        students,
        payments,
        {
            "students": LoadStats(inserted=1, updated=0, skipped=0),
            "payments": {"inserted": 1, "updated": 2, "skipped": 3},
        },
    )

    assert report["students"]["input"] == 2
    assert report["students"]["valid"] == 1
    assert report["students"]["rejected"] == 1
    assert report["students"]["duplicate_count"] == 0
    assert report["students"]["null_rates"]["email"] == 1.0
    assert report["payments"]["input"] == 1
    assert report["reconciliation"] == {"students_ok": True, "payments_ok": True}
    assert report["reject_by_code"] == {"INVALID_DATE": 1}
    assert report["load"]["students"] == {"inserted": 1, "updated": 0, "skipped": 0}
    assert report["load"]["payments"] == {"inserted": 1, "updated": 2, "skipped": 3}
    json.dumps(report)


def test_build_dq_report_flags_unbalanced_counts() -> None:
    students = TransformResult(valid=[], rejects=[], input_count=3).finalize()
    payments = TransformResult(valid=[], rejects=[], input_count=0).finalize()

    report = build_dq_report(students, payments, {})

    assert report["reconciliation"] == {"students_ok": False, "payments_ok": True}
    assert report["load"]["students"] == {"inserted": 0, "updated": 0, "skipped": 0}


def test_rejects_to_rows_is_csv_ready() -> None:
    rejects = [
        RejectRecord(
            source="MYSQL",
            raw={"ma_sv_raw": "SV999", "so_tien_raw": "-1"},
            rule_code="ORPHAN_STUDENT",
            reason="ma_sv=SV999 is not present",
            disposition="REJECTED",
            row_no=7,
        ),
        RejectRecord(
            source="CSV",
            raw={"ma_sv_raw": "SV001"},
            rule_code="DUPLICATE",
            reason="duplicate ma_sv=SV001; kept row_no=2",
            disposition="SUPERSEDED",
            row_no=1,
        ),
    ]

    rows = rejects_to_rows(rejects)

    assert len(rows) == 2
    assert list(rows[0]) == [
        "source",
        "row_no",
        "rule_code",
        "reason",
        "disposition",
        "raw",
    ]
    assert rows[0]["source"] == "MYSQL"
    assert json.loads(rows[0]["raw"]) == {
        "ma_sv_raw": "SV999",
        "so_tien_raw": "-1",
    }
    assert rows[1]["disposition"] == "SUPERSEDED"


def test_all_contract_reject_codes_are_counted_by_dq_report() -> None:
    rejects = []
    for index, code in enumerate(CONTRACT_REJECT_CODES, start=1):
        if code == "DUPLICATE":
            disposition = "SUPERSEDED"
        elif code == "STALE_RECORD":
            disposition = "SKIPPED"
        else:
            disposition = "REJECTED"
        rejects.append(
            RejectRecord(
                source="CSV" if index % 2 else "MYSQL",
                raw={"row": index},
                rule_code=code,
                reason=f"fixture {code}",
                disposition=disposition,
                row_no=index,
            )
        )

    result = TransformResult(valid=[], rejects=rejects, input_count=len(rejects)).finalize()
    empty = TransformResult().finalize()
    report = build_dq_report(result, empty, {})

    assert set(report["reject_by_code"]) == set(CONTRACT_REJECT_CODES)
    assert all(report["reject_by_code"][code] == 1 for code in CONTRACT_REJECT_CODES)
    assert len(rejects_to_rows(rejects)) == len(CONTRACT_REJECT_CODES)
