"""Shared test fixtures."""

from __future__ import annotations

from collections.abc import AsyncIterator

import pytest
from httpx import ASGITransport, AsyncClient

from src.app import create_app
from src.config import Settings


@pytest.fixture
def settings() -> Settings:
    """Return a Settings instance suitable for testing."""
    return Settings(
        GOOGLE_API_KEY="test-key",
        API_KEYS=["test-api-key-1", "test-api-key-2"],
        FALLBACK_MODELS=["gemini-1.5-flash"],
        REDIS_URL="redis://localhost:6379",
        RATE_LIMIT_RPM=60,
        CACHE_TTL=3600,
    )


@pytest.fixture
def open_settings() -> Settings:
    """Settings with no API keys (open mode)."""
    return Settings(
        GOOGLE_API_KEY="test-key",
        API_KEYS=[],
        FALLBACK_MODELS=[],
    )


@pytest.fixture
async def client(open_settings: Settings) -> AsyncIterator[AsyncClient]:
    """Provide an async HTTP test client in open mode (no auth)."""
    app = create_app()
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac


@pytest.fixture
async def auth_client(settings: Settings) -> AsyncIterator[AsyncClient]:
    """Provide an async HTTP test client with auth enabled."""
    from src.config import get_settings as _orig

    # Override settings dependency
    app = create_app()

    app.dependency_overrides[_orig] = lambda: settings

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac

    app.dependency_overrides.clear()
