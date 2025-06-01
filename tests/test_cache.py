"""Tests for in-memory cache operations."""

from __future__ import annotations

import time

import pytest

from src.api.models import ChatCompletionRequest, ChatMessage
from src.cache.redis_cache import ResponseCache


@pytest.fixture
def cache() -> ResponseCache:
    """Return a cache instance using in-memory fallback (no Redis)."""
    c = ResponseCache(redis_url="redis://localhost:1", ttl=60)
    # Force in-memory mode
    c._redis_client = None
    return c


def test_set_and_get(cache: ResponseCache) -> None:
    """Values can be stored and retrieved."""
    cache.set("key1", "value1")
    assert cache.get("key1") == "value1"


def test_get_missing_key(cache: ResponseCache) -> None:
    """Missing keys return None."""
    assert cache.get("nonexistent") is None


def test_ttl_expiry(cache: ResponseCache) -> None:
    """Values expire after their TTL."""
    cache.set("expire-me", "soon", ttl=1)
    assert cache.get("expire-me") == "soon"

    # Manually expire
    cache._memory["expire-me"] = ("soon", time.time() - 1)
    assert cache.get("expire-me") is None


def test_make_key_deterministic() -> None:
    """make_key produces identical keys for identical requests."""
    request = ChatCompletionRequest(
        model="gemini-2.0-flash",
        messages=[ChatMessage(role="user", content="hi")],
    )
    key1 = ResponseCache.make_key(request)
    key2 = ResponseCache.make_key(request)
    assert key1 == key2
    assert key1.startswith("llm-gw:")


def test_make_key_different_for_different_requests() -> None:
    """make_key produces distinct keys for distinct requests."""
    req_a = ChatCompletionRequest(
        model="gemini-2.0-flash",
        messages=[ChatMessage(role="user", content="hello")],
    )
    req_b = ChatCompletionRequest(
        model="gemini-2.0-flash",
        messages=[ChatMessage(role="user", content="goodbye")],
    )
    assert ResponseCache.make_key(req_a) != ResponseCache.make_key(req_b)


def test_clear(cache: ResponseCache) -> None:
    """clear() empties the in-memory store."""
    cache.set("a", "1")
    cache.set("b", "2")
    cache.clear()
    assert cache.get("a") is None
    assert cache.get("b") is None
