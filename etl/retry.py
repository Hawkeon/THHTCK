"""Bounded retry for transient MySQL failures.

Only the four errnos below are retried. Everything else (syntax errors,
constraint violations, bad credentials, ...) is re-raised immediately so a
broken run fails fast instead of hiding a permanent bug behind backoff.

Retry uses exponential backoff with equal jitter::

    cap   = min(max_delay, base_delay * 2 ** (attempt - 1))
    delay = cap * (0.5 + 0.5 * random())

The delay is therefore in ``[cap/2, cap]``. ``base_delay=0`` disables waiting,
which tests use to keep the suite fast.
"""

from __future__ import annotations

import random
import time
from collections.abc import Callable
from typing import TypeVar

import pymysql

from .errors import RetryExhaustedError

T = TypeVar("T")

# MySQL server errnos that are safe to retry after the failed operation has
# been rolled back / reconnected.
TRANSIENT_DB_ERRNOS = frozenset(
    {
        1205,  # ER_LOCK_WAIT_TIMEOUT
        1213,  # ER_LOCK_DEADLOCK
        2006,  # CR_SERVER_GONE_ERROR
        2013,  # CR_SERVER_LOST
    }
)

_MAX_CAUSE_DEPTH = 10


def _errno_of(exc: BaseException) -> int | None:
    if isinstance(exc, pymysql.MySQLError) and exc.args:
        first = exc.args[0]
        if isinstance(first, int):
            return first
    return None


def is_transient_db_error(exc: BaseException) -> bool:
    """Return True when ``exc`` or any wrapped cause is a transient DB error.

    ETL layers wrap ``pymysql.MySQLError`` in ``LoadError``/``ExtractError``;
    walking ``__cause__`` lets the retry see the original errno without every
    caller having to preserve the raw exception type.
    """
    current: BaseException | None = exc
    seen: set[int] = set()
    for _ in range(_MAX_CAUSE_DEPTH):
        if current is None or id(current) in seen:
            break
        seen.add(id(current))
        if _errno_of(current) in TRANSIENT_DB_ERRNOS:
            return True
        # ``raise ... from exc`` sets __cause__; raising inside an except block
        # without ``from`` sets __context__ instead.
        current = current.__cause__ or current.__context__
    return False


def _backoff_delay(
    attempt: int,
    base_delay: float,
    max_delay: float,
    jitter: Callable[[], float],
) -> float:
    cap = min(max_delay, base_delay * (2 ** (attempt - 1)))
    if cap <= 0:
        return 0.0
    return cap * (0.5 + 0.5 * jitter())


def retry_transient(
    operation: Callable[[], T],
    *,
    label: str,
    attempts: int,
    base_delay: float,
    max_delay: float,
    jitter: Callable[[], float] = random.random,
    sleep: Callable[[float], None] = time.sleep,
) -> T:
    """Call ``operation`` and retry transient DB failures.

    ``attempts`` counts the first call. A non-transient error is re-raised
    unchanged after the first failure. When the last attempt still fails with
    a transient error, ``RetryExhaustedError`` (stable code
    ``TRANSIENT_DB_RETRY_EXHAUSTED``) is raised from the original exception.
    """
    if attempts < 1:
        raise ValueError(f"attempts must be >= 1, got {attempts}")

    for attempt in range(1, attempts + 1):
        try:
            return operation()
        except Exception as exc:  # noqa: BLE001 - classification decides
            if not is_transient_db_error(exc):
                raise
            if attempt == attempts:
                raise RetryExhaustedError(label, attempts, exc) from exc
            sleep(_backoff_delay(attempt, base_delay, max_delay, jitter))

    # Unreachable: the loop either returns or raises.
    raise AssertionError("retry loop exited without result")
