"""Exception types shared by the ETL layers.

Rules:
- ETLError and its subclasses are expected failures. The CLI logs them and exits 1.
- RuleError is a row-level validation failure used internally by the transform layer.
  It is translated into a RejectRecord; it is not a fatal pipeline error.
"""

from __future__ import annotations

from collections.abc import Iterable

# Stable error code surfaced in etl_batch.error_message when the DQ gate fails.
DQ_THRESHOLD_EXCEEDED = "DQ_THRESHOLD_EXCEEDED"
# Stable error code surfaced in etl_batch.error_message when post-load
# verification fails under ``verify.enabled: true``.
VERIFICATION_FAILED = "VERIFY_FAILED"

# Stable codes for concurrency and transient-DB handling. These end up in
# etl_batch.error_message so operators can key alerts off them.
RUN_LOCK_UNAVAILABLE = "RUN_LOCK_UNAVAILABLE"
TRANSIENT_DB_RETRY_EXHAUSTED = "TRANSIENT_DB_RETRY_EXHAUSTED"


class ETLError(Exception):
    """Base class for expected ETL failures."""


class ConfigError(ETLError):
    """Invalid or missing configuration."""


class ExtractError(ETLError):
    """Fatal problem while reading a source (bad header, DB unavailable, ...)."""


class TransformError(ETLError):
    """Fatal problem while transforming data."""


class LoadError(ETLError):
    """Fatal problem while loading the target warehouse."""


class RetentionError(ETLError):
    """Fatal problem while planning or applying storage retention."""


class DqThresholdError(ETLError):
    """A DQ dimension fell below its configured minimum under policy=fail.

    ``str(exc)`` always starts with ``DQ_THRESHOLD_EXCEEDED`` so the batch
    ``error_message`` carries a stable code even when the detail changes.
    """

    code = DQ_THRESHOLD_EXCEEDED

    def __init__(self, breaches: Iterable[tuple[str, float, float]]) -> None:
        self.breaches = tuple(breaches)
        detail = ", ".join(
            f"{name}={value} < {minimum}"
            for name, value, minimum in self.breaches
        )
        super().__init__(f"{DQ_THRESHOLD_EXCEEDED}: {detail}")


class RunLockError(ETLError):
    """Another pipeline run already holds the MySQL advisory lock.

    ``str(exc)`` starts with ``RUN_LOCK_UNAVAILABLE`` so the batch
    ``error_message`` carries a stable code.
    """

    code = RUN_LOCK_UNAVAILABLE

    def __init__(self, lock_name: str, timeout: int) -> None:
        self.lock_name = lock_name
        self.timeout = timeout
        super().__init__(
            f"{RUN_LOCK_UNAVAILABLE}: could not acquire MySQL advisory lock "
            f"{lock_name!r} within {timeout}s; another ETL run is in progress"
        )


class RetryExhaustedError(ETLError):
    """A transient DB failure survived every configured retry attempt.

    ``str(exc)`` starts with ``TRANSIENT_DB_RETRY_EXHAUSTED`` so the batch
    ``error_message`` carries a stable code. Non-transient errors are never
    wrapped in this exception.
    """

    code = TRANSIENT_DB_RETRY_EXHAUSTED

    def __init__(self, label: str, attempts: int, last_error: BaseException) -> None:
        self.label = label
        self.attempts = attempts
        self.last_error = last_error
        super().__init__(
            f"{TRANSIENT_DB_RETRY_EXHAUSTED}: {label} failed after "
            f"{attempts} attempt(s): {last_error}"
        )


class VerificationError(ETLError):
    """Post-load integrity verification failed.

    ``str(exc)`` starts with ``VERIFY_FAILED`` so the batch error_message
    carries a stable code even when the failing check list changes.
    """

    code = VERIFICATION_FAILED

    def __init__(self, batch_id: str, failed_checks: Iterable[str]) -> None:
        self.batch_id = batch_id
        self.failed_checks = tuple(failed_checks)
        detail = ", ".join(self.failed_checks) or "unknown check"
        super().__init__(
            f"{VERIFICATION_FAILED}: batch {batch_id} failed checks: {detail}"
        )


class RuleError(Exception):
    """A single record violates a normalization/validation rule."""

    def __init__(self, code: str, reason: str) -> None:
        self.code = code
        self.reason = reason
        super().__init__(f"{code}: {reason}")
