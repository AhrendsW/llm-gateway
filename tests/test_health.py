"""Tests for HealthChecker — provider health tracking."""

from __future__ import annotations

import pytest

from src.providers.health import HealthChecker


@pytest.fixture
def checker() -> HealthChecker:
    """Return a fresh HealthChecker instance."""
    return HealthChecker()


class TestHealthCheckerInit:
    """Initialization tests."""

    def test_starts_empty(self, checker: HealthChecker) -> None:
        """New checker has no known provider statuses."""
        assert checker.get_status() == {}


class TestMarkHealthy:
    """Tests for mark_healthy."""

    def test_mark_healthy_sets_true(self, checker: HealthChecker) -> None:
        checker.mark_healthy("gemini-2.0-flash")
        assert checker.get_status()["gemini-2.0-flash"] is True

    def test_mark_healthy_overrides_unhealthy(self, checker: HealthChecker) -> None:
        checker.mark_unhealthy("gemini-2.0-flash")
        checker.mark_healthy("gemini-2.0-flash")
        assert checker.get_status()["gemini-2.0-flash"] is True


class TestMarkUnhealthy:
    """Tests for mark_unhealthy."""

    def test_mark_unhealthy_sets_false(self, checker: HealthChecker) -> None:
        checker.mark_unhealthy("gemini-2.0-flash")
        assert checker.get_status()["gemini-2.0-flash"] is False

    def test_mark_unhealthy_overrides_healthy(self, checker: HealthChecker) -> None:
        checker.mark_healthy("gemini-2.0-flash")
        checker.mark_unhealthy("gemini-2.0-flash")
        assert checker.get_status()["gemini-2.0-flash"] is False


class TestCheckProvider:
    """Tests for check_provider."""

    @pytest.mark.asyncio
    async def test_unknown_model_returns_true_optimistic(self, checker: HealthChecker) -> None:
        """Unknown models are assumed healthy (optimistic default)."""
        assert await checker.check_provider("gemini-unknown") is True

    @pytest.mark.asyncio
    async def test_healthy_model_returns_true(self, checker: HealthChecker) -> None:
        checker.mark_healthy("gemini-2.0-flash")
        assert await checker.check_provider("gemini-2.0-flash") is True

    @pytest.mark.asyncio
    async def test_unhealthy_model_returns_false(self, checker: HealthChecker) -> None:
        checker.mark_unhealthy("gemini-2.0-flash")
        assert await checker.check_provider("gemini-2.0-flash") is False


class TestMultipleProviders:
    """Providers are tracked independently."""

    def test_independent_health_tracking(self, checker: HealthChecker) -> None:
        checker.mark_healthy("gemini-2.0-flash")
        checker.mark_unhealthy("gemini-1.5-pro")
        checker.mark_healthy("gemini-1.5-flash")

        status = checker.get_status()
        assert status["gemini-2.0-flash"] is True
        assert status["gemini-1.5-pro"] is False
        assert status["gemini-1.5-flash"] is True

    def test_get_status_returns_copy(self, checker: HealthChecker) -> None:
        """get_status returns a copy, not the internal dict."""
        checker.mark_healthy("gemini-2.0-flash")
        status = checker.get_status()
        status["gemini-2.0-flash"] = False  # mutate the copy
        assert checker.get_status()["gemini-2.0-flash"] is True

    @pytest.mark.asyncio
    async def test_marking_one_does_not_affect_another(self, checker: HealthChecker) -> None:
        checker.mark_unhealthy("model-a")
        assert await checker.check_provider("model-b") is True  # optimistic
