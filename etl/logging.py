"""Logging setup shared by the CLI and pipeline.

The batch id is stored in a ContextVar so every log line in a run carries it.
"""

from __future__ import annotations

import logging
from contextvars import ContextVar
from pathlib import Path

_LOGGER_NAME = "etl"
_batch_id: ContextVar[str] = ContextVar("batch_id", default="-")


class _BatchFilter(logging.Filter):
    def filter(self, record: logging.LogRecord) -> bool:
        record.batch_id = _batch_id.get()
        return True


def set_batch_id(batch_id: str) -> None:
    _batch_id.set(batch_id)


def reset_batch_id() -> None:
    _batch_id.set("-")


def configure_logging(
    level: str = "INFO",
    log_file: Path | None = None,
) -> logging.Logger:
    """Configure the 'etl' logger once per process.

    Passing a log_file adds a UTF-8 file handler (used per batch by the pipeline).
    """
    logger = logging.getLogger(_LOGGER_NAME)
    logger.setLevel(getattr(logging, level.upper(), logging.INFO))
    logger.propagate = False

    for handler in list(logger.handlers):
        logger.removeHandler(handler)
        handler.close()

    formatter = logging.Formatter(
        "%(asctime)s | %(levelname)s | %(batch_id)s | %(name)s | %(message)s"
    )

    stream_handler = logging.StreamHandler()
    stream_handler.setFormatter(formatter)
    stream_handler.addFilter(_BatchFilter())
    logger.addHandler(stream_handler)

    if log_file is not None:
        log_file.parent.mkdir(parents=True, exist_ok=True)
        file_handler = logging.FileHandler(log_file, encoding="utf-8")
        file_handler.setFormatter(formatter)
        file_handler.addFilter(_BatchFilter())
        logger.addHandler(file_handler)

    return logger


def get_logger(name: str) -> logging.Logger:
    """Return a child of the 'etl' logger without duplicating the prefix."""
    if name == _LOGGER_NAME or name.startswith(f"{_LOGGER_NAME}."):
        return logging.getLogger(name)
    return logging.getLogger(f"{_LOGGER_NAME}.{name}")
