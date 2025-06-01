"""FastAPI application factory."""

from __future__ import annotations

from fastapi import FastAPI

from src.api.routes import router
from src.middleware.logging import RequestLoggingMiddleware


def create_app() -> FastAPI:
    """Build and return the configured FastAPI application."""
    app = FastAPI(
        title="LLM Gateway",
        description=(
            "OpenAI-compatible API gateway with fallback, caching, rate limiting, and metrics"
        ),
        version="0.1.0",
    )

    # Middleware
    app.add_middleware(RequestLoggingMiddleware)

    # Routes
    app.include_router(router)

    return app
