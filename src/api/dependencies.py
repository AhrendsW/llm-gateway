"""FastAPI dependency injection helpers."""

from __future__ import annotations

from fastapi import Depends, HTTPException, Security
from fastapi.security import APIKeyHeader

from src.config import Settings, get_settings
from src.middleware.auth import verify_api_key as _verify
from src.middleware.rate_limit import RateLimiter
from src.providers.registry import ProviderRegistry

# Singletons (created once, reused across requests)
_rate_limiter: RateLimiter | None = None
_provider_registry: ProviderRegistry | None = None

_api_key_header = APIKeyHeader(name="Authorization", auto_error=False)


def _get_rate_limiter(settings: Settings = Depends(get_settings)) -> RateLimiter:
    global _rate_limiter
    if _rate_limiter is None:
        _rate_limiter = RateLimiter(rpm=settings.RATE_LIMIT_RPM)
    return _rate_limiter


def _get_provider(settings: Settings = Depends(get_settings)) -> ProviderRegistry:
    global _provider_registry
    if _provider_registry is None:
        _provider_registry = ProviderRegistry(settings)
    return _provider_registry


async def verify_api_key(
    settings: Settings = Depends(get_settings),
    api_key: str | None = Security(_api_key_header),
) -> str:
    """Validate the API key from the Authorization header.

    Returns the validated key on success, raises 401 otherwise.
    When no keys are configured the gateway runs in open mode.
    """
    if not settings.API_KEYS:
        return "open-mode"

    raw_key = api_key or ""
    # Strip "Bearer " prefix if present
    if raw_key.lower().startswith("bearer "):
        raw_key = raw_key[7:]

    if not _verify(raw_key, settings):
        raise HTTPException(status_code=401, detail="Invalid or missing API key")
    return raw_key


def get_rate_limiter(
    rate_limiter: RateLimiter = Depends(_get_rate_limiter),
) -> RateLimiter:
    """Provide a RateLimiter instance."""
    return rate_limiter


def get_provider(
    provider: ProviderRegistry = Depends(_get_provider),
) -> ProviderRegistry:
    """Provide a ProviderRegistry instance."""
    return provider
