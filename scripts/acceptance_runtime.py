"""Explicit runtime configuration for acceptance and all child processes."""
from contextlib import contextmanager
from contextvars import ContextVar
import os
import re

import yaml
from etl.db import source_connection, target_connection
from etl.errors import ConfigError

SUBPROCESS_ENV = ContextVar("acceptance_subprocess_env", default=None)


def safe_message(value):
    text = str(value)
    for name in ("MYSQL_PASSWORD", "MYSQL_ROOT_PASSWORD"):
        secret = os.getenv(name)
        if secret:
            text = text.replace(secret, "[REDACTED]")
    return re.sub(r"password=(['\"]).*?\1", "password=[REDACTED]", text)


def validate_config(path):
    """Connection fields belong to the existing environment contract, not YAML."""
    try:
        raw = yaml.safe_load(path.read_text(encoding="utf-8"))
    except yaml.YAMLError:
        raise ConfigError("Acceptance config YAML is malformed") from None
    if not isinstance(raw, dict):
        raise ConfigError("Acceptance config must be a YAML mapping")
    if any(str(k).lower() in ("db", "database", "mysql", "connection", "source_db", "target_db") or str(k).lower().startswith("mysql_") for k in raw):
        raise ConfigError("DB config in YAML is unsupported; use MYSQL_* / SOURCE_DB / TARGET_DB environment variables")


@contextmanager
def runtime_environment(settings, config):
    """Freeze resolved settings; do not mutate the parent process environment."""
    env = dict(os.environ)
    env.update(ETL_CONFIG=str(config), MYSQL_HOST=settings.db.host,
               MYSQL_PORT=str(settings.db.port), MYSQL_USER=settings.db.user,
               MYSQL_PASSWORD=settings.db.password, SOURCE_DB=settings.db.source_db,
               TARGET_DB=settings.db.target_db)
    token = SUBPROCESS_ENV.set(env)
    try:
        yield env
    finally:
        SUBPROCESS_ENV.reset(token)


def verify_runtime(settings):
    if os.getenv("ETL_TEST_ISOLATED") != "1":
        raise ConfigError("Acceptance pytest requires an exclusively owned test instance and ETL_TEST_ISOLATED=1")
    if "@" in settings.db.host or "://" in settings.db.host:
        raise ConfigError("MYSQL_HOST must be a host name or IP, not a credential-bearing DSN")
    observations = []
    for factory, schema in ((source_connection, settings.db.source_db), (target_connection, settings.db.target_db)):
        try:
            with factory(settings) as connection:
                peer = connection._sock.getpeername()
                if peer[1] != settings.db.port:
                    raise ConfigError("Actual socket port differs from configured MYSQL_PORT")
                with connection.cursor() as cursor:
                    cursor.execute("SELECT DATABASE() AS schema_name, @@server_uuid AS server_uuid")
                    row = cursor.fetchone()
                if row["schema_name"] != schema:
                    raise ConfigError("Actual database differs from configured schema")
                observations.append({"schema": row["schema_name"], "server_uuid": row["server_uuid"], "peer_host": peer[0], "peer_port": peer[1]})
        except ConfigError as exc:
            raise ConfigError(safe_message(exc) + "; no fallback attempted") from None
        except Exception as exc:
            raise ConfigError(f"Configured MySQL endpoint verification failed ({type(exc).__name__}); no fallback attempted") from None
    if observations[0]["server_uuid"] != observations[1]["server_uuid"]:
        raise ConfigError("Source and target schemas reached different MySQL instances")
    return {"endpoint": f"{settings.db.host}:{observations[1]['peer_port']}", "connections": observations}
