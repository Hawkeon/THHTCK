"""Configuration loader: .env for secrets, config/etl.yaml for paths and rules."""

from __future__ import annotations

import os
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Any

import yaml
from dotenv import load_dotenv

from .errors import ConfigError

PROJECT_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_CONFIG_PATH = PROJECT_ROOT / "config" / "etl.yaml"

# Scorecard dimensions that can carry a per-dimension minimum threshold.
DQ_DIMENSIONS = (
    "completeness",
    "validity",
    "uniqueness",
    "consistency",
    "timeliness",
)
DQ_POLICIES = ("warn", "fail")

# MySQL advisory lock names are limited to 64 characters.
DEFAULT_RUN_LOCK_NAME = "etl_pipeline_run"
MAX_LOCK_NAME_LENGTH = 64


@dataclass(frozen=True)
class DbSettings:
    host: str
    port: int
    user: str
    password: str
    source_db: str
    target_db: str


@dataclass(frozen=True)
class PathSettings:
    student_csv: Path
    artifacts_dir: Path


@dataclass(frozen=True)
class RuleSettings:
    student_id_regex: str
    payment_id_regex: str
    semester_regex: str
    max_amount: int
    date_formats: tuple[str, ...]
    email_regex: str


VALID_BATCH_MODES = ("full", "incremental")


@dataclass(frozen=True)
class Settings:
    db: DbSettings
    paths: PathSettings
    rules: RuleSettings
    batch_mode: str = "full"
    # ``None`` means "section missing/empty"; consumers apply their own fallback.
    expected_source_columns: tuple[str, ...] | None = None
    dq_warn_below: float | None = None
    dq_fail_below: float | None = None
    retention_keep: int | None = None
    # DQ gate: per-dimension minimums plus the warn|fail policy. Both default
    # to None/absent, which preserves the pre-gate behaviour (report only).
    dq_policy: str | None = None
    dq_min_thresholds: tuple[tuple[str, float], ...] | None = None
    # ``python -m etl doctor`` free-disk threshold; None means "use the
    # command's built-in default" (DEFAULT_MIN_FREE_DISK_MB in etl.doctor).
    doctor_min_free_disk_mb: int | None = None
    # Late-arrival / overlap window applied to the watermark boundary.
    # ``0`` keeps the strict ``updated_at > watermark`` rule from the contract.
    incremental_overlap_seconds: int = 0
    # Concurrency: one advisory lock name for every run plus the number of
    # seconds GET_LOCK waits before refusing a concurrent run.
    run_lock_name: str = DEFAULT_RUN_LOCK_NAME
    run_lock_timeout: int = 10
    # Transient-DB retry policy (1205/1213/2006/2013 only).
    retry_attempts: int = 3
    retry_base_delay: float = 0.2
    retry_max_delay: float = 5.0
    # Post-load integrity gate. Default false: ``verify`` stays an explicit,
    # read-only command and the pipeline only enforces it when asked.
    verify_enabled: bool = False


def _require(mapping: dict[str, Any], key: str, section: str) -> Any:
    if key not in mapping:
        raise ConfigError(f"Missing key '{key}' in section '{section}' of config")
    return mapping[key]


def _resolve_path(value: str) -> Path:
    path = Path(value)
    return path if path.is_absolute() else (PROJECT_ROOT / path)


def load_settings(config_path: str | Path | None = None) -> Settings:
    """Load settings from .env + YAML. An explicit config_path wins."""
    load_dotenv(PROJECT_ROOT / ".env", override=False)

    path = Path(config_path or os.getenv("ETL_CONFIG", str(DEFAULT_CONFIG_PATH)))
    if not path.is_absolute():
        path = PROJECT_ROOT / path
    if not path.exists():
        raise ConfigError(f"Config file not found: {path}")

    try:
        raw = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    except yaml.YAMLError as exc:
        raise ConfigError(f"Invalid YAML in {path}: {exc}") from exc

    if not isinstance(raw, dict):
        raise ConfigError(f"Config root must be a mapping: {path}")

    doctor_min_free: int | None = None
    try:
        db = DbSettings(
            host=os.getenv("MYSQL_HOST", "127.0.0.1"),
            port=int(os.getenv("MYSQL_PORT", "3306")),
            user=os.getenv("MYSQL_USER", "etl"),
            password=os.getenv("MYSQL_PASSWORD", "etl_password"),
            source_db=os.getenv("SOURCE_DB", "payment_db"),
            target_db=os.getenv("TARGET_DB", "edu_dw"),
        )

        paths_raw = _require(raw, "paths", "root")
        rules_raw = _require(raw, "rules", "root")

        paths = PathSettings(
            student_csv=_resolve_path(_require(paths_raw, "student_csv", "paths")),
            artifacts_dir=_resolve_path(_require(paths_raw, "artifacts_dir", "paths")),
        )
        rules = RuleSettings(
            student_id_regex=str(_require(rules_raw, "student_id_regex", "rules")),
            payment_id_regex=str(_require(rules_raw, "payment_id_regex", "rules")),
            semester_regex=str(_require(rules_raw, "semester_regex", "rules")),
            max_amount=int(_require(rules_raw, "max_amount", "rules")),
            date_formats=tuple(_require(rules_raw, "date_formats", "rules")),
            email_regex=str(_require(rules_raw, "email_regex", "rules")),
        )

        source_raw = raw.get("source") or {}
        expected_raw = (
            source_raw.get("expected_columns")
            if isinstance(source_raw, dict)
            else None
        )
        if expected_raw is None:
            expected_columns: tuple[str, ...] | None = None
        elif isinstance(expected_raw, (list, tuple)):
            expected_columns = tuple(str(column) for column in expected_raw)
        else:
            raise ConfigError(
                f"source.expected_columns must be a list in {path}"
            )

        dq_raw = raw.get("dq") or {}
        if not isinstance(dq_raw, dict):
            raise ConfigError(f"dq section must be a mapping in {path}")
        warn_below = (
            float(dq_raw["warn_below"])
            if dq_raw.get("warn_below") is not None
            else None
        )
        fail_below = (
            float(dq_raw["fail_below"])
            if dq_raw.get("fail_below") is not None
            else None
        )

        policy_raw = dq_raw.get("policy")
        if policy_raw is None:
            dq_policy = None
        else:
            dq_policy = str(policy_raw).strip().lower()
            if dq_policy not in DQ_POLICIES:
                raise ConfigError(
                    f"dq.policy must be one of {list(DQ_POLICIES)} in {path}"
                )

        min_raw = dq_raw.get("min_thresholds")
        if min_raw is None:
            min_thresholds: tuple[tuple[str, float], ...] | None = None
        elif not isinstance(min_raw, dict):
            raise ConfigError(f"dq.min_thresholds must be a mapping in {path}")
        else:
            unknown = sorted(set(min_raw) - set(DQ_DIMENSIONS))
            if unknown:
                raise ConfigError(
                    f"Unknown dq.min_thresholds dimension(s) {unknown} in {path}; "
                    f"expected {list(DQ_DIMENSIONS)}"
                )
            parsed: list[tuple[str, float]] = []
            for name in DQ_DIMENSIONS:
                if name not in min_raw:
                    continue
                value = float(min_raw[name])
                if not 0.0 <= value <= 1.0:
                    raise ConfigError(
                        f"dq.min_thresholds.{name} must be between 0 and 1 "
                        f"in {path}, got {value}"
                    )
                parsed.append((name, value))
            min_thresholds = tuple(parsed)

        retention_raw = raw.get("retention") or {}
        if not isinstance(retention_raw, dict):
            raise ConfigError(f"retention section must be a mapping in {path}")
        retention_keep = retention_raw.get("keep")
        if retention_keep is not None:
            retention_keep = int(retention_keep)
            if retention_keep < 0:
                raise ConfigError(
                    f"retention.keep must be >= 0 in {path}, got {retention_keep}"
                )

        retry_raw = raw.get("retry") or {}
        if not isinstance(retry_raw, dict):
            raise ConfigError(f"retry section must be a mapping in {path}")
        retry_attempts = int(retry_raw.get("attempts", 3))
        retry_base_delay = float(retry_raw.get("base_delay_seconds", 0.2))
        retry_max_delay = float(retry_raw.get("max_delay_seconds", 5.0))
        if retry_attempts < 1:
            raise ConfigError(
                f"retry.attempts must be >= 1 in {path}, got {retry_attempts}"
            )
        if retry_base_delay < 0 or retry_max_delay < 0:
            raise ConfigError(
                f"retry delays must be >= 0 in {path}, got "
                f"base={retry_base_delay}, max={retry_max_delay}"
            )

        lock_raw = raw.get("lock") or {}
        if not isinstance(lock_raw, dict):
            raise ConfigError(f"lock section must be a mapping in {path}")
        run_lock_name = str(lock_raw.get("name", DEFAULT_RUN_LOCK_NAME)).strip()
        run_lock_timeout = int(lock_raw.get("timeout_seconds", 10))
        if not run_lock_name or len(run_lock_name) > MAX_LOCK_NAME_LENGTH:
            raise ConfigError(
                f"lock.name must be 1-{MAX_LOCK_NAME_LENGTH} characters in "
                f"{path}, got {run_lock_name!r}"
            )
        if run_lock_timeout < 0:
            raise ConfigError(
                f"lock.timeout_seconds must be >= 0 in {path}, "
                f"got {run_lock_timeout}"
            )

        doctor_raw = raw.get("doctor") or {}
        if not isinstance(doctor_raw, dict):
            raise ConfigError(f"doctor section must be a mapping in {path}")
        min_free_raw = doctor_raw.get("min_free_disk_mb")
        doctor_min_free = (
            int(min_free_raw) if min_free_raw is not None else None
        )
        if doctor_min_free is not None and doctor_min_free < 0:
            raise ConfigError(
                f"doctor.min_free_disk_mb must be >= 0 in {path}, "
                f"got {doctor_min_free}"
            )
    except (TypeError, ValueError) as exc:
        raise ConfigError(f"Invalid config value in {path}: {exc}") from exc

    verify_raw = raw.get("verify") or {}
    if not isinstance(verify_raw, dict):
        raise ConfigError(f"verify section must be a mapping in {path}")
    verify_enabled_raw = verify_raw.get("enabled", False)
    if not isinstance(verify_enabled_raw, bool):
        raise ConfigError(f"verify.enabled must be a boolean in {path}")

    batch_raw = raw.get("batch", {}) or {}
    if not isinstance(batch_raw, dict):
        raise ConfigError(f"batch section must be a mapping in {path}")
    batch_mode = str(batch_raw.get("mode", "full")).strip().lower()
    if batch_mode not in VALID_BATCH_MODES:
        raise ConfigError(
            f"batch.mode must be one of {list(VALID_BATCH_MODES)} in {path}, "
            f"got {batch_mode!r}"
        )

    incremental_raw = raw.get("incremental", {}) or {}
    if not isinstance(incremental_raw, dict):
        raise ConfigError(f"incremental section must be a mapping in {path}")
    try:
        overlap_seconds = int(incremental_raw.get("overlap_seconds", 0))
    except (TypeError, ValueError) as exc:
        raise ConfigError(
            f"incremental.overlap_seconds must be an integer in {path}: {exc}"
        ) from exc
    if overlap_seconds < 0:
        raise ConfigError(
            f"incremental.overlap_seconds must be >= 0 in {path}, "
            f"got {overlap_seconds}"
        )

    return Settings(
        db=db,
        paths=paths,
        rules=rules,
        batch_mode=batch_mode,
        expected_source_columns=expected_columns,
        dq_warn_below=warn_below,
        dq_fail_below=fail_below,
        dq_policy=dq_policy,
        dq_min_thresholds=min_thresholds,
        retention_keep=retention_keep,
        doctor_min_free_disk_mb=doctor_min_free,
        incremental_overlap_seconds=overlap_seconds,
        run_lock_name=run_lock_name,
        run_lock_timeout=run_lock_timeout,
        retry_attempts=retry_attempts,
        retry_base_delay=retry_base_delay,
        retry_max_delay=retry_max_delay,
        verify_enabled=verify_enabled_raw,
    )


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Cached settings for normal CLI usage. Use load_settings() in tests."""
    return load_settings()
