"""Response cache with Redis backend and in-memory fallback."""

from __future__ import annotations

import hashlib
import json
import time
from typing import Any

import structlog

from src.api.models import ChatCompletionRequest

logger = structlog.get_logger()


class ResponseCache:
    """Cache LLM responses.

    Tries Redis first; falls back to an in-memory dict when Redis is
    unavailable so the gateway can still benefit from caching during
    local development.
    """

    def __init__(self, redis_url: str = "redis://localhost:6379", ttl: int = 3600) -> None:
        self.ttl = ttl
        self._redis_client: Any = None
        self._memory: dict[str, tuple[str, float]] = {}  # key -> (value, expires_at)

        try:
            import redis

            self._redis_client = redis.Redis.from_url(redis_url, decode_responses=True)
            # Quick connectivity check
            self._redis_client.ping()
            logger.info("cache_redis_connected", url=redis_url)
        except Exception:
            self._redis_client = None
            logger.info("cache_using_memory_fallback")

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def get(self, key: str) -> str | None:
        """Retrieve a cached value by key. Returns None on miss."""
        if self._redis_client is not None:
            try:
                result: str | None = self._redis_client.get(key)
                return result
            except Exception:
                logger.debug("cache_redis_get_failed", key=key)

        # In-memory fallback
        entry = self._memory.get(key)
        if entry is None:
            return None
        value, expires_at = entry
        if time.time() > expires_at:
            del self._memory[key]
            return None
        return value

    def set(self, key: str, value: str, ttl: int | None = None) -> None:
        """Store a value with a TTL (seconds)."""
        effective_ttl = ttl if ttl is not None else self.ttl

        if self._redis_client is not None:
            try:
                self._redis_client.setex(key, effective_ttl, value)
                return
            except Exception:
                logger.debug("cache_redis_set_failed", key=key)

        # In-memory fallback
        self._memory[key] = (value, time.time() + effective_ttl)

    @staticmethod
    def make_key(request: ChatCompletionRequest) -> str:
        """Deterministic cache key from request content."""
        payload = {
            "model": request.model,
            "messages": [{"role": m.role, "content": m.content} for m in request.messages],
            "temperature": request.temperature,
            "max_tokens": request.max_tokens,
        }
        raw = json.dumps(payload, sort_keys=True)
        return f"llm-gw:{hashlib.sha256(raw.encode()).hexdigest()}"

    def clear(self) -> None:
        """Clear the in-memory cache (for testing)."""
        self._memory.clear()
