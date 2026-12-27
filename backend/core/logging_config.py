"""Structured JSON logging, request correlation, secret redaction, and in-process API metrics."""

from contextvars import ContextVar
from datetime import datetime, timezone
import json
import logging
import re
import threading
from typing import Any, Dict

request_id_var: ContextVar[str] = ContextVar("request_id", default="-")
tenant_id_var: ContextVar[str] = ContextVar("tenant_id", default="-")

_SENSITIVE_PATTERN = re.compile(
    r"(password|passwd|secret|token|authorization|bearer|api_key|apikey)\s*[:=]\s*[^\s,;\"']+",
    re.IGNORECASE,
)


def redact_sensitive(text: str) -> str:
    """Mask potential credentials or tokens before writing to logs."""
    if not text:
        return text
    return _SENSITIVE_PATTERN.sub(lambda m: f"{m.group(1)}=[REDACTED]", text)


class StructuredJsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        payload: Dict[str, Any] = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "request_id": request_id_var.get(),
            "business_id": tenant_id_var.get(),
            "message": redact_sensitive(record.getMessage()),
        }
        if hasattr(record, "extra_fields") and isinstance(record.extra_fields, dict):
            for k, v in record.extra_fields.items():
                if any(s in k.lower() for s in ("password", "secret", "token", "key")):
                    payload[k] = "[REDACTED]"
                else:
                    payload[k] = v
        if record.exc_info:
            payload["exception"] = redact_sensitive(self.formatException(record.exc_info))
        return json.dumps(payload, default=str)


def configure_logging(level: str = "INFO") -> logging.Logger:
    logger = logging.getLogger("zippto")
    if not logger.handlers:
        handler = logging.StreamHandler()
        handler.setFormatter(StructuredJsonFormatter())
        logger.addHandler(handler)
    logger.setLevel(getattr(logging, level.upper(), logging.INFO))
    logger.propagate = False
    return logger


class RuntimeMetricsCollector:
    """Thread-safe in-process operational metrics for /health/metrics."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self.total_requests: int = 0
        self.error_5xx_count: int = 0
        self.error_4xx_count: int = 0
        self.total_latency_ms: float = 0.0
        self.max_latency_ms: float = 0.0

    def record(self, status_code: int, latency_ms: float) -> None:
        with self._lock:
            self.total_requests += 1
            self.total_latency_ms += latency_ms
            if latency_ms > self.max_latency_ms:
                self.max_latency_ms = latency_ms
            if status_code >= 500:
                self.error_5xx_count += 1
            elif status_code >= 400:
                self.error_4xx_count += 1

    def snapshot(self) -> Dict[str, Any]:
        with self._lock:
            avg = (self.total_latency_ms / self.total_requests) if self.total_requests else 0.0
            return {
                "total_requests": self.total_requests,
                "error_4xx_count": self.error_4xx_count,
                "error_5xx_count": self.error_5xx_count,
                "avg_latency_ms": round(avg, 2),
                "max_latency_ms": round(self.max_latency_ms, 2),
            }


runtime_metrics = RuntimeMetricsCollector()
