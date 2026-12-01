"""Spec §5.4: drift on source thanh_toan -> ExtractError INVALID_SCHEMA, no staging write."""

from __future__ import annotations

import dataclasses
from contextlib import contextmanager
from pathlib import Path

import pytest
import yaml

import etl.extract as extract_module
from etl.config import PROJECT_ROOT, Settings, get_settings, load_settings
from etl.errors import ExtractError

EXPECTED = [
    "id",
    "ma_giao_dich",
    "ma_sinh_vien",
    "so_tien",
    "ngay_thanh_toan",
    "hoc_ky",
    "trang_thai",
    "updated_at",
]


class _FakeCursor:
    def __init__(self, columns):
        self._columns = columns

    def execute(self, sql, params=None):
        self.sql = sql
        self.params = params

    def fetchall(self):
        return [{"column_name": name} for name in self._columns]

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False


class _FakeConnection:
    def __init__(self, columns):
        self._columns = columns

    def cursor(self):
        return _FakeCursor(self._columns)


@contextmanager
def _fake_source(columns):
    yield _FakeConnection(columns)


def _patch(monkeypatch, columns):
    monkeypatch.setattr(
        extract_module, "source_connection", lambda settings: _fake_source(columns)
    )


def _alt_settings(tmp_path: Path, *, expected, dq=None) -> Settings:
    """Write an alternate yaml and load it through the real loader."""
    raw = yaml.safe_load(
        (PROJECT_ROOT / "config" / "etl.yaml").read_text(encoding="utf-8")
    )
    if expected is None:
        raw.pop("source", None)
    else:
        raw["source"] = {"expected_columns": list(expected)}
    if dq is not None:
        raw["dq"] = dq
    path = tmp_path / "alt.yaml"
    path.write_text(yaml.safe_dump(raw, sort_keys=False), encoding="utf-8")
    return load_settings(path)


def test_matching_schema_passes(monkeypatch):
    _patch(monkeypatch, EXPECTED)
    assert extract_module.verify_source_schema(get_settings()) == EXPECTED


def test_missing_column_raises_invalid_schema(monkeypatch):
    _patch(monkeypatch, [c for c in EXPECTED if c != "hoc_ky"])
    with pytest.raises(ExtractError, match="INVALID_SCHEMA"):
        extract_module.verify_source_schema(get_settings())


def test_extra_column_raises_invalid_schema(monkeypatch):
    _patch(monkeypatch, EXPECTED + ["ghi_chu"])
    with pytest.raises(ExtractError, match="INVALID_SCHEMA.*ghi_chu"):
        extract_module.verify_source_schema(get_settings())


def test_drift_check_runs_before_landing_and_staging(monkeypatch, tmp_path):
    settings = get_settings()
    patched = dataclasses.replace(
        settings,
        paths=dataclasses.replace(
            settings.paths, artifacts_dir=tmp_path / "artifacts"
        ),
    )
    _patch(monkeypatch, [c for c in EXPECTED if c != "id"])
    with pytest.raises(ExtractError, match="INVALID_SCHEMA"):
        extract_module.extract_payments("drift-test-batch", patched)
    # drift must raise before the landing file is written for this batch
    assert not (tmp_path / "artifacts" / "run_drift-test-batch").exists()


def test_alt_config_expected_columns_are_honoured(monkeypatch, tmp_path):
    alt_columns = EXPECTED + ["ghi_chu"]
    settings = _alt_settings(tmp_path, expected=alt_columns)

    # The --config Settings is the source of truth, not the default yaml.
    assert settings.expected_source_columns == tuple(alt_columns)
    _patch(monkeypatch, alt_columns)
    assert extract_module.verify_source_schema(settings) == alt_columns


def test_missing_expected_section_falls_back_to_eight_known_columns(
    monkeypatch, tmp_path
):
    settings = _alt_settings(tmp_path, expected=None)
    assert settings.expected_source_columns is None

    # Fallback is ["id"] + PAYMENT_SOURCE_COLUMNS, so the real 8-column table
    # must pass instead of a false INVALID_SCHEMA.
    _patch(monkeypatch, EXPECTED)
    assert extract_module.verify_source_schema(settings) == EXPECTED


@pytest.mark.integration
def test_verify_source_schema_against_live_container(database):
    columns = extract_module.verify_source_schema(load_settings())
    assert columns == EXPECTED
    assert len(columns) == 8
