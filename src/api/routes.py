"""FastAPI router — OpenAI-compatible endpoints."""

from __future__ import annotations

import time

import structlog
from fastapi import APIRouter, Depends, HTTPException

from src.api.dependencies import get_provider, get_rate_limiter, verify_api_key
from src.api.models import ChatCompletionRequest, ChatCompletionResponse
from src.cache.redis_cache import ResponseCache
from src.config import Settings, get_settings
from src.metrics.prometheus import CACHE_HITS, CACHE_MISSES, REQUEST_COUNT, REQUEST_LATENCY
from src.middleware.rate_limit import RateLimiter
from src.providers.registry import ProviderRegistry

logger = structlog.get_logger()
router = APIRouter()

# Module-level cache (created lazily)
_cache: ResponseCache | None = None


def _get_cache(settings: Settings = Depends(get_settings)) -> ResponseCache:
    global _cache
    if _cache is None:
        _cache = ResponseCache(redis_url=settings.REDIS_URL, ttl=settings.CACHE_TTL)
    return _cache


@router.post("/v1/chat/completions", response_model=ChatCompletionResponse)
async def chat_completions(
    request: ChatCompletionRequest,
    api_key: str = Depends(verify_api_key),
    rate_limiter: RateLimiter = Depends(get_rate_limiter),
    provider: ProviderRegistry = Depends(get_provider),
    cache: ResponseCache = Depends(_get_cache),
) -> ChatCompletionResponse:
    """Create a chat completion (OpenAI-compatible)."""
    start = time.perf_counter()

    # Rate limiting
    if not rate_limiter.check_rate_limit(api_key):
        REQUEST_COUNT.labels(method="POST", endpoint="/v1/chat/completions", status="429").inc()
        raise HTTPException(status_code=429, detail="Rate limit exceeded")

    # Cache lookup
    cache_key = ResponseCache.make_key(request)
    cached = cache.get(cache_key)
    if cached is not None:
        CACHE_HITS.inc()
        logger.info("cache_hit", key=cache_key[:16])
        response = ChatCompletionResponse.model_validate_json(cached)
        elapsed = time.perf_counter() - start
        REQUEST_LATENCY.labels(method="POST", endpoint="/v1/chat/completions").observe(elapsed)
        REQUEST_COUNT.labels(method="POST", endpoint="/v1/chat/completions", status="200").inc()
        return response

    CACHE_MISSES.inc()

    # Call provider with fallback
    try:
        response = await provider.call_with_fallback(request)
    except RuntimeError as exc:
        elapsed = time.perf_counter() - start
        REQUEST_LATENCY.labels(method="POST", endpoint="/v1/chat/completions").observe(elapsed)
        REQUEST_COUNT.labels(method="POST", endpoint="/v1/chat/completions", status="502").inc()
        raise HTTPException(status_code=502, detail=str(exc)) from exc

    # Store in cache
    cache.set(cache_key, response.model_dump_json())

    elapsed = time.perf_counter() - start
    REQUEST_LATENCY.labels(method="POST", endpoint="/v1/chat/completions").observe(elapsed)
    REQUEST_COUNT.labels(method="POST", endpoint="/v1/chat/completions", status="200").inc()

    return response


@router.get("/v1/models")
async def list_models(
    api_key: str = Depends(verify_api_key),
    provider: ProviderRegistry = Depends(get_provider),
) -> dict[str, object]:
    """List available models."""
    models = provider.list_models()
    return {
        "object": "list",
        "data": [{"id": m, "object": "model", "owned_by": "google"} for m in models],
    }


@router.get("/health")
async def health() -> dict[str, str]:
    """Health check endpoint — no auth required."""
    return {"status": "ok"}
