"""Structured JSON logging and in-memory API usage metrics."""

from collections import deque
from dataclasses import dataclass, field
from datetime import datetime, timezone
import json
import logging
import sys
from threading import Lock
from typing import Any


class JsonFormatter(logging.Formatter):
    """Formats log records as single-line JSON for observability."""

    def format(self, record: logging.LogRecord) -> str:
        payload: dict[str, Any] = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
        }
        if hasattr(record, "extra_data") and isinstance(record.extra_data, dict):
            payload.update(record.extra_data)
        if record.exc_info:
            payload["exception"] = self.formatException(record.exc_info)
        return json.dumps(payload, default=str)


def setup_logging(level: str = "INFO") -> None:
    """Configure root logger with structured JSON output."""
    root = logging.getLogger()
    root.setLevel(getattr(logging, level.upper(), logging.INFO))
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(JsonFormatter())
    root.handlers = [handler]
    # Prevent httpx from logging full request URLs containing ?key= secrets
    logging.getLogger("httpx").setLevel(logging.WARNING)
    logging.getLogger("httpcore").setLevel(logging.WARNING)


@dataclass
class ApiMetricsCollector:
    """Thread-safe collector for provider and endpoint usage metrics."""

    total_requests: int = 0
    provider_calls: dict[str, int] = field(default_factory=dict)
    cache_hits: int = 0
    cache_misses: int = 0
    stale_fallbacks: int = 0
    provider_errors: int = 0
    rate_limited_count: int = 0
    recent_latencies_ms: deque[float] = field(default_factory=lambda: deque(maxlen=200))
    _lock: Lock = field(default_factory=Lock)

    def record_provider_call(
        self,
        provider: str,
        endpoint: str,
        latency_ms: float,
        cache_status: str = "miss",
        error: bool = False,
        rate_limited: bool = False,
    ) -> None:
        with self._lock:
            self.total_requests += 1
            key = f"{provider}:{endpoint}"
            self.provider_calls[key] = self.provider_calls.get(key, 0) + 1
            if cache_status == "hit":
                self.cache_hits += 1
            elif cache_status == "stale":
                self.stale_fallbacks += 1
            else:
                self.cache_misses += 1
            if error:
                self.provider_errors += 1
            if rate_limited:
                self.rate_limited_count += 1
            self.recent_latencies_ms.append(round(latency_ms, 2))

    def snapshot(self) -> dict[str, Any]:
        with self._lock:
            latencies = list(self.recent_latencies_ms)
            avg_ms = round(sum(latencies) / len(latencies), 2) if latencies else 0.0
            return {
                "total_requests": self.total_requests,
                "provider_calls": dict(self.provider_calls),
                "cache_hits": self.cache_hits,
                "cache_misses": self.cache_misses,
                "stale_fallbacks": self.stale_fallbacks,
                "provider_errors": self.provider_errors,
                "rate_limited_count": self.rate_limited_count,
                "avg_latency_ms": avg_ms,
            }


metrics_collector = ApiMetricsCollector()
