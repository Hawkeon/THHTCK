"""MySQL connection helpers. Owner: Lead. Used by A, B and C."""

from __future__ import annotations

from contextlib import contextmanager
from typing import Iterator

import pymysql
from pymysql.cursors import DictCursor

from .config import Settings
from .errors import ConfigError


@contextmanager
def _connection(
    settings: Settings,
    database: str | None,
    autocommit: bool = False,
) -> Iterator[pymysql.connections.Connection]:
    try:
        connection = pymysql.connect(
            host=settings.db.host,
            port=settings.db.port,
            user=settings.db.user,
            password=settings.db.password,
            database=database,
            charset="utf8mb4",
            cursorclass=DictCursor,
            autocommit=autocommit,
            connect_timeout=5,
            read_timeout=30,
            write_timeout=30,
        )
    except pymysql.MySQLError as exc:
        target = f"database {database!r}" if database else "server"
        raise ConfigError(f"Cannot connect to MySQL {target}: {exc}") from exc

    try:
        yield connection
    finally:
        connection.close()


@contextmanager
def server_connection(
    settings: Settings,
    autocommit: bool = True,
) -> Iterator[pymysql.connections.Connection]:
    """Server-level connection with no default schema selected.

    Used by read-only metadata checks (``python -m etl doctor``) so a missing
    schema can be reported instead of failing the connection itself.
    """
    with _connection(settings, None, autocommit) as connection:
        yield connection


@contextmanager
def source_connection(
    settings: Settings,
    autocommit: bool = False,
) -> Iterator[pymysql.connections.Connection]:
    """Connection to payment_db (read-only usage by convention)."""
    with _connection(settings, settings.db.source_db, autocommit) as connection:
        yield connection


@contextmanager
def target_connection(
    settings: Settings,
    autocommit: bool = False,
) -> Iterator[pymysql.connections.Connection]:
    """Connection to edu_dw."""
    with _connection(settings, settings.db.target_db, autocommit) as connection:
        yield connection


@contextmanager
def transaction(
    connection: pymysql.connections.Connection,
) -> Iterator[pymysql.connections.Connection]:
    """Run a block in a transaction; rollback on any exception."""
    try:
        connection.begin()
        yield connection
        connection.commit()
    except Exception:
        connection.rollback()
        raise


def ping(connection: pymysql.connections.Connection) -> None:
    """Raise if the connection is no longer usable (no reconnect)."""
    connection.ping(reconnect=False)
