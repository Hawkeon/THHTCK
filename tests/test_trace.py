"""Read-only lineage trace (spec 5.1) and trace CLI.

Unit tests exercise the renderers on synthetic dicts (no DB). Integration
tests need MySQL and assert the trace is strictly read-only by comparing the
five table counts before and after.
"""

from __future__ import annotations

import json

import pytest

from etl.__main__ import main
from etl.config import Settings
from etl.db import target_connection
from etl.trace import (
    render_trace_json,
    render_trace_text,
    trace_payment,
    trace_student,
)

TOP_LEVEL_KEYS = {"key", "type", "found", "staging", "rejects", "target"}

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
