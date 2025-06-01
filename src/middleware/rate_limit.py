"""Sliding-window rate limiter (in-memory, Redis-ready interface)."""

from __future__ import annotations

import time

import structlog

logger = structlog.get_logger()


class RateLimiter:
    """Sliding-window rate limiter.

    Uses an in-memory store by default.  The interface is designed so that
    a Redis backend can be swapped in without changing callers.
    """

    def __init__(self, rpm: int = 60) -> None:
        self.rpm = rpm
        self.window_seconds = 60
        self._requests: dict[str, list[float]] = {}

    def check_rate_limit(self, api_key: str) -> bool:
        """Return True if the request is allowed, False if rate-limited."""
        now = time.time()
        cutoff = now - self.window_seconds

        # Lazily initialise
        if api_key not in self._requests:
            self._requests[api_key] = []

        # Prune expired timestamps
        self._requests[api_key] = [t for t in self._requests[api_key] if t > cutoff]

        if len(self._requests[api_key]) >= self.rpm:
            logger.warning("rate_limit_exceeded", api_key=api_key[:8])
            return False

        self._requests[api_key].append(now)
        return True

    def reset(self, api_key: str) -> None:
        """Clear the window for a given key (useful for testing)."""
        self._requests.pop(api_key, None)

    def reset_all(self) -> None:
        """Clear all tracked state."""
        self._requests.clear()
