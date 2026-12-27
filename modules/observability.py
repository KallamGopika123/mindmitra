"""Structured, redacted logging and non-blocking alert hooks for MindMitra."""

from datetime import datetime, timezone
import json
import logging
import os
import re
import time

import httpx

APP_START_TIME = time.time()

_REDACTION_PATTERNS = (
    (re.compile(r"\bsk-proj-[A-Za-z0-9_-]{12,}"), "[REDACTED_KEY]"),
    (re.compile(r"\bsk-[A-Za-z0-9_-]{16,}"), "[REDACTED_KEY]"),
    (re.compile(r"\bAIza[0-9A-Za-z_-]{20,}"), "[REDACTED_KEY]"),
    (re.compile(r"\bek_[A-Za-z0-9_-]{12,}"), "[REDACTED_EPHEMERAL]"),
    (re.compile(r"(?i)Bearer\s+[A-Za-z0-9._-]+"), "Bearer [REDACTED]"),
    (
        re.compile(r"(?i)(api[_-]?key|password|secret|token|nonce)\s*[:=]\s*['\"]?[^\s,'\"]+"),
        r"\1=[REDACTED]",
    ),
    (re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}"), "[REDACTED_EMAIL]"),
)


def redact_text(value):
    """Scrub API keys, tokens, secrets, nonces, and email addresses from log strings."""
    if not isinstance(value, str):
        value = str(value)
    text = value
    for pattern, replacement in _REDACTION_PATTERNS:
        text = pattern.sub(replacement, text)
    return text[:1000]


class JsonRedactingFormatter(logging.Formatter):
    """Emits single-line JSON logs with automatic secret/PII redaction."""

    def format(self, record):
        payload = {
            "ts": datetime.now(timezone.utc).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "message": redact_text(record.getMessage()),
        }
        if record.exc_info:
            payload["exception"] = redact_text(record.exc_info[0].__name__ if record.exc_info[0] else "Error")
        return json.dumps(payload, ensure_ascii=True)


def configure_structured_logging(logger=None):
    """Install the JSON redacting formatter on the specified logger (idempotent)."""
    target = logger or logging.getLogger("mindmitra")
    if getattr(target, "_mindmitra_configured", False):
        return target
    handler = logging.StreamHandler()
    handler.setFormatter(JsonRedactingFormatter())
    target.handlers.clear()
    target.addHandler(handler)
    target.setLevel(os.environ.get("MINDMITRA_LOG_LEVEL", "INFO").upper())
    target.propagate = False
    target._mindmitra_configured = True
    return target


def emit_alert(event_type, severity="warning", metadata=None, post_fn=None):
    """Send a redacted operational alert to MINDMITRA_ALERT_WEBHOOK_URL if configured.

    Never blocks/crashes requests and never transmits raw screening data or secrets.
    """
    webhook = os.environ.get("MINDMITRA_ALERT_WEBHOOK_URL", "").strip()
    if not webhook:
        return False
    safe_meta = {}
    if isinstance(metadata, dict):
        for k, v in metadata.items():
            if k.lower() in ("note", "text", "transcript", "email", "password", "token", "api_key"):
                continue
            safe_meta[redact_text(str(k))[:40]] = redact_text(str(v))[:120]
    payload = {
        "ts": datetime.now(timezone.utc).isoformat(),
        "service": "mindmitra",
        "event": redact_text(event_type)[:64],
        "severity": severity if severity in ("info", "warning", "error", "critical") else "warning",
        "metadata": safe_meta,
    }
    try:
        if post_fn is not None:
            post_fn(webhook, payload)
        else:
            httpx.post(webhook, json=payload, timeout=3.0)
        return True
    except Exception:
        return False


def uptime_seconds():
    return round(max(0.0, time.time() - APP_START_TIME), 2)
