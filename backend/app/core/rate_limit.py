"""Rate limiter and in-flight request deduplicator for external provider calls."""

import asyncio
from collections import deque
import time
from typing import Awaitable, Callable, TypeVar

T = TypeVar("T")


class RateLimitExceededError(Exception):
    """Raised when outgoing provider rate limit is exhausted."""


class SlidingWindowRateLimiter:
    """Async sliding-window rate limiter (requests per minute)."""

    def __init__(self, max_requests_per_min: int) -> None:
        self._max_requests = max(1, max_requests_per_min)
        self._timestamps: deque[float] = deque()
        self._lock = asyncio.Lock()

    async def acquire(self) -> None:
        now = time.monotonic()
        cutoff = now - 60.0
        async with self._lock:
            while self._timestamps and self._timestamps[0] < cutoff:
                self._timestamps.popleft()
            if len(self._timestamps) >= self._max_requests:
                raise RateLimitExceededError(
                    f"Provider rate limit reached ({self._max_requests} requests/minute)"
                )
            self._timestamps.append(now)

    @property
    def current_usage(self) -> int:
        now = time.monotonic()
        cutoff = now - 60.0
        while self._timestamps and self._timestamps[0] < cutoff:
            self._timestamps.popleft()
        return len(self._timestamps)


class RequestDeduplicator:
    """Coalesces identical concurrent async requests using per-key singleflight locks."""

    def __init__(self) -> None:
        self._inflight: dict[str, asyncio.Task[Any]] = {}
        self._lock = asyncio.Lock()

    async def run(self, key: str, coro_factory: Callable[[], Awaitable[T]]) -> T:
        created = False
        async with self._lock:
            task = self._inflight.get(key)
            if task is None:
                task = asyncio.create_task(coro_factory())  # type: ignore[arg-type]
                self._inflight[key] = task
                created = True
        try:
            return await task
        finally:
            if created:
                async with self._lock:
                    if self._inflight.get(key) is task:
                        self._inflight.pop(key, None)
