"""Read-only lineage trace (spec 5.1) and trace CLI.

Unit tests exercise the renderers on synthetic dicts (no DB). Integration
tests need MySQL and assert the trace is strictly read-only by comparing the
five table counts before and after.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
from datetime import datetime, timedelta

import pytest

from etl.__main__ import main
from etl.config import PROJECT_ROOT, Settings
from etl.db import target_connection
from etl.pipeline import run
from etl.trace import (
    render_trace_json,
    render_trace_text,
    trace_payment,
    trace_student,
)

TOP_LEVEL_KEYS = {"key", "type", "found", "staging", "rejects", "target"}


@pytest.fixture(autouse=True)
def trace_data(request, isolated_database_state):
    """Trace owns its successful seed batch, independent of other tests."""
    if request.node.get_closest_marker("integration"):
        settings = request.getfixturevalue("settings")
        request.getfixturevalue("database")
        assert run(settings) == 0

_STUDENT_INSERT = """
INSERT INTO stg_sinh_vien
  (batch_id, row_no, ma_sv_raw, ho_ten_raw, ngay_sinh_raw, email_raw,
   lop_raw, khoa_raw, updated_at_raw, raw_line)
VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
"""

SAMPLE = {
    "key": "SV005",
    "type": "student",
    "found": True,
    "staging": [{"batch_id": "batch-1", "row_no": 5, "raw": {"ma_sv_raw": "SV005"}}],
    "rejects": [
        {
            "batch_id": "batch-1",
            "rule_code": "DUPLICATE",
            "disposition": "SUPERSEDED",
            "row_no": 5,
            "reason": "duplicate row",
        }
    ],
    "target": {
        "table": "dim_sinh_vien",
        "row": {"ma_sv": "SV005"},
        "batch": {
            "status": "SUCCESS",
            "run_mode": "FULL",
            "started_at": "2026-12-01 10:00:00",
            "finished_at": "2026-12-01 10:00:05",
        },
    },
}


def _count_tables(settings: Settings) -> dict[str, int]:
    tables = (
        "etl_batch",
        "etl_reject",
        "stg_sinh_vien",
        "dim_sinh_vien",
        "fact_thanh_toan",
    )
    counts: dict[str, int] = {}
    with target_connection(settings) as connection:
        with connection.cursor() as cursor:
            for table in tables:
                # Table names come from the tuple above, never user input.
                cursor.execute(f"SELECT COUNT(*) AS n FROM {table}")
                counts[table] = int(cursor.fetchone()["n"])
    return counts


def test_render_json_roundtrips_and_keeps_schema() -> None:
    payload = json.loads(render_trace_json(SAMPLE))
    assert payload == SAMPLE
    assert set(payload) == TOP_LEVEL_KEYS


def test_render_text_has_one_line_per_hit() -> None:
    text = render_trace_text(SAMPLE)
    assert "SV005" in text
    assert "batch-1" in text
    assert "DUPLICATE" in text
    assert "SUPERSEDED" in text
    assert "dim_sinh_vien" in text
    assert "SUCCESS" in text


def test_render_text_not_found_message() -> None:
    missing = {
        "key": "SV997",
        "type": "student",
        "found": False,
        "staging": [],
        "rejects": [],
        "target": {"table": "dim_sinh_vien", "row": None, "batch": None},
    }
    assert "không tìm thấy SV997" in render_trace_text(missing)


@pytest.mark.integration
@pytest.mark.usefixtures("database")
def test_trace_student_known_key(settings: Settings) -> None:
    result = trace_student("SV005", settings)
    assert result["key"] == "SV005"
    assert result["type"] == "student"
    assert result["found"] is True
    assert result["staging"], "SV005 must appear in staging"
    assert all("ma_sv_raw" in hit["raw"] for hit in result["staging"])
    assert result["target"]["table"] == "dim_sinh_vien"
    assert result["target"]["row"]["ma_sv"] == "SV005"
    assert result["target"]["batch"]["status"] == "SUCCESS"


@pytest.mark.integration
@pytest.mark.usefixtures("database")
def test_trace_payment_known_key(settings: Settings) -> None:
    result = trace_payment("GD000005", settings)
    assert result["key"] == "GD000005"
    assert result["type"] == "payment"
    assert result["found"] is True
    assert result["staging"]
    assert all(
        "ma_giao_dich_raw" in hit["raw"] for hit in result["staging"]
    )
    assert result["target"]["table"] == "fact_thanh_toan"
    assert result["target"]["row"]["ma_giao_dich"] == "GD000005"


@pytest.mark.integration
@pytest.mark.usefixtures("database")
def test_trace_normalizes_input_key(settings: Settings) -> None:
    result = trace_student("sv-5", settings)
    assert result["key"] == "SV005"
    assert result["found"] is True


@pytest.mark.integration
@pytest.mark.usefixtures("database")
def test_trace_missing_key_is_not_found(settings: Settings) -> None:
    result = trace_student("SV997", settings)
    assert result["found"] is False
    assert result["target"]["row"] is None
    assert "không tìm thấy SV997" in render_trace_text(result)


@pytest.mark.integration
@pytest.mark.usefixtures("database")
def test_trace_is_read_only(settings: Settings) -> None:
    before = _count_tables(settings)
    trace_student("SV005", settings)
    trace_payment("GD000005", settings)
    trace_student("SV997", settings)
    assert _count_tables(settings) == before


@pytest.mark.integration
@pytest.mark.usefixtures("database")
def test_cli_trace_json(settings: Settings, capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["trace", "--ma-sv", "SV005", "--json"]) == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["key"] == "SV005"
    assert set(payload) == TOP_LEVEL_KEYS


@pytest.mark.integration
@pytest.mark.usefixtures("database")
def test_cli_trace_not_found_exits_one(
    settings: Settings, capsys: pytest.CaptureFixture[str]
) -> None:
    assert main(["trace", "--ma-giao-dich", "GD999999"]) == 1
    assert "không tìm thấy GD999999" in capsys.readouterr().out


def test_cli_trace_invalid_key_exits_one(
    capsys: pytest.CaptureFixture[str],
) -> None:
    assert main(["trace", "--ma-sv", "not-a-key"]) == 1
    assert capsys.readouterr().out == ""


# --- bounded history (BUG 8) ----------------------------------------------


@pytest.fixture()
def dated_student_hits(settings: Settings, cleanup, make_batch):
    """Create real batches with controlled ``started_at`` and one staging hit."""
    created: list[str] = []

    def _add(
        started_at: datetime, ma_sv: str, batch_id: str | None = None
    ) -> str:
        created_id = make_batch()
        raw_line = (
            f"{ma_sv},Test Student,15/03/2004,t@example.edu.vn,"
            "CNTT,CNTT,2025-01-10 08:00:00"
        )
        with target_connection(settings, autocommit=True) as connection:
            with connection.cursor() as cursor:
                if batch_id is not None:
                    # Deterministic id so the test can force the UUID tie-break
                    # a same-second timestamp would otherwise fall back to.
                    cursor.execute(
                        "UPDATE etl_batch SET batch_id = %s WHERE batch_id = %s",
                        (batch_id, created_id),
                    )
                else:
                    batch_id = created_id
                cursor.execute(
                    "UPDATE etl_batch SET started_at = %s WHERE batch_id = %s",
                    (started_at, batch_id),
                )
                cursor.execute(
                    _STUDENT_INSERT,
                    (
                        batch_id,
                        1,
                        ma_sv,
                        "Test Student",
                        "15/03/2004",
                        "t@example.edu.vn",
                        "CNTT",
                        "CNTT",
                        "2025-01-10 08:00:00",
                        raw_line,
                    ),
                )
            connection.commit()
        created.append(batch_id)
        return batch_id

    yield _add

    with target_connection(settings) as connection:
        with connection.cursor() as cursor:
            for batch_id in created:
                cursor.execute(
                    "DELETE FROM stg_sinh_vien WHERE batch_id = %s", (batch_id,)
                )
        connection.commit()


@pytest.mark.integration
@pytest.mark.usefixtures("database")
def test_trace_default_last_is_three_matching_batches(
    settings: Settings, dated_student_hits
) -> None:
    start = datetime(2026, 1, 1, 12, 0, 0)
    # A key that exists only in old history must still be found: selection is
    # over *matching* batches, not the globally newest batches.
    older_key_batch = dated_student_hits(start, "SV777")
    key_batches = [
        dated_student_hits(start + timedelta(minutes=index), "SV778")
        for index in range(1, 5)
    ]

    older = trace_student("SV777", settings)
    assert older["found"] is True
    assert [hit["batch_id"] for hit in older["staging"]] == [older_key_batch]

    default = trace_student("SV778", settings)
    assert [hit["batch_id"] for hit in default["staging"]] == key_batches[1:]

    text = render_trace_text(default)
    assert len(text.splitlines()) == 4  # header + three staging hits
    assert key_batches[0] not in text


@pytest.mark.integration
@pytest.mark.usefixtures("database")
def test_trace_last_one_and_zero(
    settings: Settings, dated_student_hits
) -> None:
    start = datetime(2026, 1, 1, 13, 0, 0)
    batches = [
        dated_student_hits(start + timedelta(minutes=index), "SV779")
        for index in range(4)
    ]

    newest = trace_student("SV779", settings, last=1)
    assert [hit["batch_id"] for hit in newest["staging"]] == [batches[-1]]

    full = trace_student("SV779", settings, last=0)
    assert [hit["batch_id"] for hit in full["staging"]] == batches

    payload = json.loads(render_trace_json(full))
    assert set(payload) == TOP_LEVEL_KEYS


@pytest.mark.integration
@pytest.mark.usefixtures("database")
def test_trace_last_uses_microsecond_started_at(
    settings: Settings, dated_student_hits
) -> None:
    """Same-second batches order by DATETIME(6), not by the random UUID."""
    later = "00000000-0000-4000-8000-000000000001"
    earlier = "00000000-0000-4000-8000-000000000002"
    dated_student_hits(datetime(2099, 1, 1, 8, 0, 0, 400000), "SV780", later)
    dated_student_hits(datetime(2099, 1, 1, 8, 0, 0, 100000), "SV780", earlier)

    newest = trace_student("SV780", settings, last=1)

    assert [hit["batch_id"] for hit in newest["staging"]] == [later]


@pytest.mark.integration
def test_trace_last_rejects_negative() -> None:
    with pytest.raises(ValueError):
        trace_student("SV005", last=-1)


def test_cli_trace_last_negative_exits_two() -> None:
    with pytest.raises(SystemExit) as excinfo:
        main(["trace", "--ma-sv", "SV005", "--last", "-1"])
    assert excinfo.value.code == 2


# --- UTF-8 stdout on a cp1252 console (BUG 7) -----------------------------


@pytest.mark.integration
@pytest.mark.usefixtures("database")
def test_cli_trace_writes_utf8_bytes_with_cp1252_environment() -> None:
    env = {
        **os.environ,
        "PYTHONUTF8": "0",
        "PYTHONIOENCODING": "cp1252",
    }

    missing = subprocess.run(
        [sys.executable, "-m", "etl", "trace", "--ma-sv", "SV777"],
        cwd=PROJECT_ROOT,
        capture_output=True,
        env=env,
        timeout=120,
    )
    assert missing.returncode == 1
    assert "không tìm thấy SV777" in missing.stdout.decode("utf-8")

    payload_result = subprocess.run(
        [
            sys.executable,
            "-m",
            "etl",
            "trace",
            "--ma-sv",
            "SV005",
            "--json",
            "--last",
            "1",
        ],
        cwd=PROJECT_ROOT,
        capture_output=True,
        env=env,
        timeout=120,
    )
    assert payload_result.returncode == 0
    payload = json.loads(payload_result.stdout.decode("utf-8"))
    assert payload["key"] == "SV005"
    assert set(payload) == TOP_LEVEL_KEYS
