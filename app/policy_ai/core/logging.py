"""Structured JSON logging with redaction of secrets and document content."""
from __future__ import annotations

import json
import logging
import re
import sys
from datetime import UTC, datetime
from typing import Any

_SECRET_PATTERNS = [
    (re.compile(r"Bearer\s+[A-Za-z0-9._\-]{8,}", re.I), "Bearer ***"),
    (re.compile(r"(sk-|gsk_)[A-Za-z0-9_\-]{16,}"), "***"),
    (re.compile(r"(api[_-]?key|token|secret|password|passwd)\s*[=:]\s*\S+", re.I), r"\1=***"),
]


# Attributes every LogRecord has; anything else arrived through ``extra=``.
_STANDARD_ATTRS = set(vars(logging.makeLogRecord({}))) | {"message", "asctime", "taskName"}


def _redact(value: str) -> str:
    for pattern, replacement in _SECRET_PATTERNS:
        value = pattern.sub(replacement, value)
    return value


class JsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        payload: dict[str, Any] = {
            "ts": datetime.now(UTC).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "message": _redact(record.getMessage()),
        }
        if record.args and not isinstance(record.args, (dict, list, tuple)):
            payload["message"] = _redact(str(record.args))
        if isinstance(record.args, dict):
            safe_args = {
                k: ("[redacted]" if any(s in k.lower() for s in ("key", "token", "secret", "password")) else v)
                for k, v in record.args.items()
            }
            payload["extra"] = safe_args
        for key, value in vars(record).items():
            if key in _STANDARD_ATTRS or key in payload:
                continue
            sensitive = any(s in key.lower() for s in ("key", "token", "secret", "password"))
            payload[key] = "[redacted]" if sensitive else _redact(value) if isinstance(value, str) else value
        if record.exc_info:
            payload["exception"] = _redact(self.formatException(record.exc_info))
        return json.dumps(payload, ensure_ascii=False, default=str)


def configure_logging(level: str = "INFO") -> None:
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(JsonFormatter())
    root = logging.getLogger()
    root.handlers = [handler]
    root.setLevel(getattr(logging, level.upper(), logging.INFO))
    logging.getLogger("httpx").setLevel(logging.WARNING)
    logging.getLogger("urllib3").setLevel(logging.WARNING)


def get_logger(name: str) -> logging.Logger:
    return logging.getLogger(name)