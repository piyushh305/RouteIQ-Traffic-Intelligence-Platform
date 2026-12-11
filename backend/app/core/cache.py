"""Unified TTL cache with stale-fallback support (in-memory + optional Redis)."""

import asyncio
from dataclasses import dataclass
from datetime import datetime, timezone
import json
import logging
import time
from typing import Any, Optional

logger = logging.getLogger(__name__)


@dataclass
class CacheEntry:
    value: Any
    created_at: float
    expires_at: float
    stale_until: float
    fetched_iso: str


class HybridTTLCache:
    """Async TTL cache with optional Redis backing and stale-data preservation."""

    def __init__(self, redis_url: str = "", max_stale_multiplier: float = 10.0) -> None:
        self._store: dict[str, CacheEntry] = {}
        self._lock = asyncio.Lock()
        self._redis_url = redis_url.strip()
        self._redis: Any = None
        self._max_stale_multiplier = max_stale_multiplier

    async def connect(self) -> None:
        if not self._redis_url:
            return
        try:
            import redis.asyncio as aioredis

            client = aioredis.from_url(self._redis_url, decode_responses=True)
            await client.ping()
            self._redis = client
            logger.info("Connected to Redis cache backend")
        except Exception as exc:
            logger.warning("Redis unavailable (%s); falling back to in-memory TTL cache", exc)
            self._redis = None

    async def close(self) -> None:
        if self._redis is not None:
            await self._redis.aclose()
            self._redis = None

    async def get(self, key: str, allow_stale: bool = False) -> tuple[Optional[Any], bool, Optional[str]]:
        """Return (value, is_stale, fetched_iso) or (None, False, None)."""
        now = time.monotonic()

        if self._redis is not None:
            try:
                raw = await self._redis.get(f"routeiq:{key}")
                if raw:
                    parsed = json.loads(raw)
                    is_stale = time.time() > parsed["fresh_until"]
                    if not is_stale or allow_stale:
                        return parsed["value"], is_stale, parsed["fetched_iso"]
            except Exception as exc:
                logger.warning("Redis read failed, checking memory cache: %s", exc)

        async with self._lock:
            entry = self._store.get(key)
            if entry is None:
                return None, False, None
            if now <= entry.expires_at:
                return entry.value, False, entry.fetched_iso
            if allow_stale and now <= entry.stale_until:
                return entry.value, True, entry.fetched_iso
            if now > entry.stale_until:
                self._store.pop(key, None)
            return None, False, None

    async def set(self, key: str, value: Any, ttl_seconds: int) -> str:
        """Store value with fresh TTL and longer stale-retention window."""
        now = time.monotonic()
        fetched_iso = datetime.now(timezone.utc).isoformat()
        stale_seconds = max(ttl_seconds * self._max_stale_multiplier, 600.0)

        async with self._lock:
            self._store[key] = CacheEntry(
                value=value,
                created_at=now,
                expires_at=now + ttl_seconds,
                stale_until=now + stale_seconds,
                fetched_iso=fetched_iso,
            )

        if self._redis is not None:
            try:
                payload = json.dumps(
                    {
                        "value": value,
                        "fresh_until": time.time() + ttl_seconds,
                        "fetched_iso": fetched_iso,
                    },
                    default=str,
                )
                await self._redis.setex(f"routeiq:{key}", int(stale_seconds), payload)
            except Exception as exc:
                logger.warning("Redis write failed: %s", exc)

        return fetched_iso

    async def clear(self) -> None:
        async with self._lock:
            self._store.clear()
        if self._redis is not None:
            try:
                keys = await self._redis.keys("routeiq:*")
                if keys:
                    await self._redis.delete(*keys)
            except Exception:
                pass
