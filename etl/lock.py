"""Run-exclusivity via a MySQL advisory lock.

``GET_LOCK`` is *session scoped*: MySQL ties the lock to the exact connection
that acquired it. This module therefore keeps one dedicated connection open for
the whole pipeline and releases the lock on that same connection in ``finally``.
No other code may use this connection for work, and it is never returned to a
pool (there is no pool here).

If the process dies, MySQL releases the lock when the socket closes, so a
crashed run cannot wedge the pipeline forever.
"""

from __future__ import annotations

from types import TracebackType

import pymysql

from .config import Settings
from .db import open_connection
from .errors import RunLockError
from .logging import get_logger

logger = get_logger(__name__)

_ACQUIRE_SQL = "SELECT GET_LOCK(%s, %s) AS acquired"
_RELEASE_SQL = "SELECT RELEASE_LOCK(%s) AS released"
_IS_FREE_SQL = "SELECT IS_FREE_LOCK(%s) AS is_free"


class RunLock:
    """A held advisory lock plus the dedicated connection that owns it."""

    def __init__(self, settings: Settings) -> None:
        self._settings = settings
        self._connection: pymysql.connections.Connection | None = None
        self._released = False

    @property
    def name(self) -> str:
        return self._settings.run_lock_name

    def acquire(self) -> "RunLock":
        if self._released:
            raise RuntimeError("this RunLock has already been released")
        if self._connection is not None:
            raise RuntimeError("this RunLock is already acquired")

        self._connection = open_connection(
            self._settings,
            self._settings.db.target_db,
            autocommit=True,
        )
        timeout = self._settings.run_lock_timeout
        try:
            with self._connection.cursor() as cursor:
                cursor.execute(_ACQUIRE_SQL, (self.name, timeout))
                row = cursor.fetchone()
        except pymysql.MySQLError:
            self._close_connection()
            raise

        acquired = row["acquired"] if isinstance(row, dict) else row[0]
        if acquired != 1:
            self._close_connection()
            # 0 = timeout, NULL = server-side error while waiting. Both mean
            # another run owns the lock (or MySQL could not grant it).
            raise RunLockError(self.name, timeout)

        logger.info("Acquired run lock %r", self.name)
        return self

    def _close_connection(self) -> None:
        connection = self._connection
        self._connection = None
        if connection is not None:
            connection.close()

    def release(self) -> None:
        """Release the lock and close its connection. Safe to call twice."""
        if self._released:
            return
        self._released = True

        connection = self._connection
        self._connection = None
        if connection is None:
            return

        try:
            with connection.cursor() as cursor:
                cursor.execute(_RELEASE_SQL, (self.name,))
                row = cursor.fetchone()
            released = row["released"] if isinstance(row, dict) else row[0]
            if released != 1:
                logger.warning(
                    "Run lock %r was not owned at release time (result=%r); "
                    "closing the connection releases it anyway",
                    self.name,
                    released,
                )
        except Exception as exc:  # noqa: BLE001 - release must never mask the run
            # A dead connection has already lost the lock server-side.
            logger.warning("Could not release run lock %r: %s", self.name, exc)
        finally:
            connection.close()

    def __enter__(self) -> "RunLock":
        return self.acquire()

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        self.release()


def lock_is_free(settings: Settings) -> bool:
    """Best-effort diagnostic used by tests/operators (never acquires)."""
    connection = open_connection(settings, settings.db.target_db, autocommit=True)
    try:
        with connection.cursor() as cursor:
            cursor.execute(_IS_FREE_SQL, (settings.run_lock_name,))
            row = cursor.fetchone()
        value = row["is_free"] if isinstance(row, dict) else row[0]
        return value == 1
    finally:
        connection.close()
