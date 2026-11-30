"""Exception types shared by the ETL layers.

Rules:
- ETLError and its subclasses are expected failures. The CLI logs them and exits 1.
- RuleError is a row-level validation failure used internally by the transform layer.
  It is translated into a RejectRecord; it is not a fatal pipeline error.
"""

from __future__ import annotations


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


class RuleError(Exception):
    """A single record violates a normalization/validation rule."""

    def __init__(self, code: str, reason: str) -> None:
        self.code = code
        self.reason = reason
        super().__init__(f"{code}: {reason}")
