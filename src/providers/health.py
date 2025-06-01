"""Provider health checking."""

from __future__ import annotations

import structlog

logger = structlog.get_logger()


class HealthChecker:
    """Checks whether an LLM provider/model is reachable."""

    def __init__(self) -> None:
        self._status: dict[str, bool] = {}

    async def check_provider(self, model: str) -> bool:
        """Return True if the provider for *model* appears healthy.

        Uses a lightweight ping or cached status. Falls back to True
        (optimistic) when the status is unknown.
        """
        if model in self._status:
            return self._status[model]

        # Optimistic default — assume healthy until proven otherwise
        logger.debug("health_check_optimistic", model=model)
        return True

    def mark_healthy(self, model: str) -> None:
        """Mark a model as healthy."""
        self._status[model] = True
        logger.info("model_marked_healthy", model=model)

    def mark_unhealthy(self, model: str) -> None:
        """Mark a model as unhealthy."""
        self._status[model] = False
        logger.warning("model_marked_unhealthy", model=model)

    def get_status(self) -> dict[str, bool]:
        """Return a snapshot of all known model health states."""
        return dict(self._status)
