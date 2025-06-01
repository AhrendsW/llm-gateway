"""Tests for the sliding-window rate limiter."""

from __future__ import annotations

import time
from unittest.mock import patch

import pytest

from src.middleware.rate_limit import RateLimiter


@pytest.fixture
def limiter() -> RateLimiter:
    """Rate limiter allowing 5 requests per minute."""
    return RateLimiter(rpm=5)


def test_allows_under_limit(limiter: RateLimiter) -> None:
    """Requests under the limit are allowed."""
    for _ in range(5):
        assert limiter.check_rate_limit("user-1") is True


def test_blocks_over_limit(limiter: RateLimiter) -> None:
    """The 6th request is blocked."""
    for _ in range(5):
        limiter.check_rate_limit("user-1")
    assert limiter.check_rate_limit("user-1") is False


def test_independent_keys(limiter: RateLimiter) -> None:
    """Different API keys have independent limits."""
    for _ in range(5):
        limiter.check_rate_limit("user-1")
    # user-2 should still be allowed
    assert limiter.check_rate_limit("user-2") is True


def test_window_expires(limiter: RateLimiter) -> None:
    """After the window elapses, requests are allowed again."""
    for _ in range(5):
        limiter.check_rate_limit("user-1")
    assert limiter.check_rate_limit("user-1") is False

    # Simulate time passing beyond the window
    future = time.time() + 61
    with patch("src.middleware.rate_limit.time") as mock_time:
        mock_time.time.return_value = future
        # Need to also ensure perf_counter works
        assert limiter.check_rate_limit("user-1") is True


def test_reset(limiter: RateLimiter) -> None:
    """reset() clears the window for a specific key."""
    for _ in range(5):
        limiter.check_rate_limit("user-1")
    assert limiter.check_rate_limit("user-1") is False

    limiter.reset("user-1")
    assert limiter.check_rate_limit("user-1") is True


def test_reset_all(limiter: RateLimiter) -> None:
    """reset_all() clears all tracked state."""
    for _ in range(5):
        limiter.check_rate_limit("user-1")
    for _ in range(5):
        limiter.check_rate_limit("user-2")

    limiter.reset_all()
    assert limiter.check_rate_limit("user-1") is True
    assert limiter.check_rate_limit("user-2") is True


# ------------------------------------------------------------------
# Edge cases: multiple keys and window expiry
# ------------------------------------------------------------------


def test_multiple_different_keys_tracked_independently(limiter: RateLimiter) -> None:
    """Each key has its own independent sliding window."""
    # Fill user-1 to the limit
    for _ in range(5):
        limiter.check_rate_limit("user-1")
    # Fill user-2 partially
    for _ in range(3):
        limiter.check_rate_limit("user-2")
    # Fill user-3 not at all
    assert limiter.check_rate_limit("user-3") is True

    # user-1 should be blocked, user-2 and user-3 should not
    assert limiter.check_rate_limit("user-1") is False
    assert limiter.check_rate_limit("user-2") is True  # 4th request, still under 5
    assert limiter.check_rate_limit("user-3") is True


def test_partial_window_expiry() -> None:
    """Only timestamps older than the window are pruned."""
    lim = RateLimiter(rpm=3)

    # Simulate 3 requests at t=0
    base = time.time()
    with patch("src.middleware.rate_limit.time") as mock_time:
        mock_time.time.return_value = base
        for _ in range(3):
            lim.check_rate_limit("user-x")
        # Should be blocked now
        assert lim.check_rate_limit("user-x") is False

    # Advance by 30s — still within the window, all 3 requests are recent
    with patch("src.middleware.rate_limit.time") as mock_time:
        mock_time.time.return_value = base + 30
        assert lim.check_rate_limit("user-x") is False

    # Advance by 61s — all 3 old timestamps expire, should be allowed
    with patch("src.middleware.rate_limit.time") as mock_time:
        mock_time.time.return_value = base + 61
        assert lim.check_rate_limit("user-x") is True


def test_window_expiry_mixed_timestamps() -> None:
    """Requests made at different times expire individually."""
    lim = RateLimiter(rpm=3)
    base = time.time()

    # Request 1 at t=0
    with patch("src.middleware.rate_limit.time") as mock_time:
        mock_time.time.return_value = base
        assert lim.check_rate_limit("k") is True

    # Request 2 at t=20
    with patch("src.middleware.rate_limit.time") as mock_time:
        mock_time.time.return_value = base + 20
        assert lim.check_rate_limit("k") is True

    # Request 3 at t=40
    with patch("src.middleware.rate_limit.time") as mock_time:
        mock_time.time.return_value = base + 40
        assert lim.check_rate_limit("k") is True

    # Blocked at t=40 — 3 requests in window
    with patch("src.middleware.rate_limit.time") as mock_time:
        mock_time.time.return_value = base + 40
        assert lim.check_rate_limit("k") is False

    # At t=61, the first request (t=0) expires, only 2 remain → allowed
    with patch("src.middleware.rate_limit.time") as mock_time:
        mock_time.time.return_value = base + 61
        assert lim.check_rate_limit("k") is True


def test_reset_nonexistent_key_is_safe(limiter: RateLimiter) -> None:
    """reset() on a key that was never used does not raise."""
    limiter.reset("never-seen")  # should not raise


def test_one_rpm_limiter() -> None:
    """A limiter with rpm=1 blocks after a single request."""
    lim = RateLimiter(rpm=1)
    assert lim.check_rate_limit("u") is True
    assert lim.check_rate_limit("u") is False
