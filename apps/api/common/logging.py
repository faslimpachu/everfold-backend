"""Logging helpers: JSON output, request ids and redaction of sensitive values."""
from __future__ import annotations

import json
import logging
import re
import threading

_local = threading.local()

_PATTERNS = [
    (re.compile(r"(?i)(otp|code|password|secret|token|signature|authorization|api[_-]?key)(\"?\s*[:=]\s*\"?)([^\s\",&]+)"), r"\1\2[REDACTED]"),
    (re.compile(r"(\+?91)?[6-9]\d{9}"), "[PHONE]"),
    (re.compile(r"X-Amz-Signature=[0-9a-f]+"), "X-Amz-Signature=[REDACTED]"),
    (re.compile(r"/api/v1/media/[A-Za-z0-9_\-:.~]+"), "/api/v1/media/[SIGNED]"),
]


def redact(text: str) -> str:
    for pattern, repl in _PATTERNS:
        text = pattern.sub(repl, text)
    return text


def set_request_id(value: str | None) -> None:
    _local.request_id = value


def get_request_id() -> str:
    return getattr(_local, "request_id", None) or "-"


class RedactingFilter(logging.Filter):
    def filter(self, record: logging.LogRecord) -> bool:
        try:
            message = record.getMessage()
        except Exception:  # noqa: BLE001  # pragma: no cover - malformed log call
            return True
        record.msg = redact(message)
        record.args = ()
        return True


class RequestIdFilter(logging.Filter):
    def filter(self, record: logging.LogRecord) -> bool:
        record.request_id = get_request_id()
        return True


class JsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        payload = {
            "ts": self.formatTime(record),
            "level": record.levelname,
            "logger": record.name,
            "msg": record.getMessage(),
            "request_id": getattr(record, "request_id", "-"),
        }
        if record.exc_info:
            payload["exc"] = redact(self.formatException(record.exc_info))
        return json.dumps(payload)
