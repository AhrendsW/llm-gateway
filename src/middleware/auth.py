"""API key authentication."""

from __future__ import annotations

import hmac

import structlog

from src.config import Settings

logger = structlog.get_logger()


def verify_api_key(api_key: str, settings: Settings) -> bool:
    """Return True when *api_key* is in the configured allow-list.

    If no API keys are configured, all requests are allowed (open mode).
    Uses constant-time comparison to prevent timing attacks.
    """
    if not settings.API_KEYS:
        # Open mode — no keys configured, allow everything
        return True

    for valid_key in settings.API_KEYS:
        if hmac.compare_digest(api_key, valid_key):
            return True

    logger.warning("invalid_api_key", key_prefix=api_key[:8] if api_key else "empty")
    return False
