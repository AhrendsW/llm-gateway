"""Tests for API routes — health, models, auth, and chat completions."""

from __future__ import annotations

from unittest.mock import AsyncMock, patch

import pytest
from httpx import AsyncClient

from src.api.models import (
    ChatCompletionChoice,
    ChatCompletionResponse,
    ChatMessage,
    UsageInfo,
)

# ------------------------------------------------------------------
# Health endpoint
# ------------------------------------------------------------------


@pytest.mark.asyncio
async def test_health(client: AsyncClient) -> None:
    """GET /health returns 200 with status ok."""
    response = await client.get("/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "ok"


# ------------------------------------------------------------------
# Models endpoint
# ------------------------------------------------------------------


@pytest.mark.asyncio
async def test_models_list_open_mode(client: AsyncClient) -> None:
    """GET /v1/models returns a list of models in open mode."""
    response = await client.get("/v1/models")
    assert response.status_code == 200
    data = response.json()
    assert data["object"] == "list"
    assert isinstance(data["data"], list)
    assert len(data["data"]) > 0
    assert all("id" in m for m in data["data"])


@pytest.mark.asyncio
async def test_models_list_contains_model_objects(client: AsyncClient) -> None:
    """Each model entry has the expected shape."""
    response = await client.get("/v1/models")
    data = response.json()
    for m in data["data"]:
        assert m["object"] == "model"
        assert m["owned_by"] == "google"
        assert "id" in m


# ------------------------------------------------------------------
# Auth
# ------------------------------------------------------------------


@pytest.mark.asyncio
async def test_auth_required_for_models(auth_client: AsyncClient) -> None:
    """GET /v1/models returns 401 when API keys are configured but none provided."""
    response = await auth_client.get("/v1/models")
    assert response.status_code == 401


@pytest.mark.asyncio
async def test_auth_with_valid_key(auth_client: AsyncClient) -> None:
    """GET /v1/models returns 200 when a valid API key is provided."""
    response = await auth_client.get(
        "/v1/models",
        headers={"Authorization": "Bearer test-api-key-1"},
    )
    assert response.status_code == 200
    data = response.json()
    assert data["object"] == "list"


@pytest.mark.asyncio
async def test_auth_with_invalid_key(auth_client: AsyncClient) -> None:
    """GET /v1/models returns 401 with an invalid API key."""
    response = await auth_client.get(
        "/v1/models",
        headers={"Authorization": "Bearer wrong-key"},
    )
    assert response.status_code == 401


# ------------------------------------------------------------------
# Chat completions — mocked provider
# ------------------------------------------------------------------

_FAKE_RESPONSE = ChatCompletionResponse(
    id="chatcmpl-test123",
    created=1700000000,
    model="gemini-2.0-flash",
    choices=[
        ChatCompletionChoice(
            index=0,
            message=ChatMessage(role="assistant", content="Mocked reply"),
            finish_reason="stop",
        )
    ],
    usage=UsageInfo(prompt_tokens=2, completion_tokens=2, total_tokens=4),
)


@pytest.mark.asyncio
async def test_chat_completions_with_mocked_provider(client: AsyncClient) -> None:
    """POST /v1/chat/completions returns a valid response via mocked provider."""
    with patch(
        "src.providers.registry.ProviderRegistry.call_with_fallback",
        new_callable=AsyncMock,
        return_value=_FAKE_RESPONSE,
    ):
        response = await client.post(
            "/v1/chat/completions",
            json={
                "model": "gemini-2.0-flash",
                "messages": [{"role": "user", "content": "hi"}],
            },
        )

    assert response.status_code == 200
    data = response.json()
    assert data["model"] == "gemini-2.0-flash"
    assert data["choices"][0]["message"]["content"] == "Mocked reply"
    assert data["choices"][0]["finish_reason"] == "stop"
    assert "usage" in data


@pytest.mark.asyncio
async def test_chat_completions_invalid_auth(auth_client: AsyncClient) -> None:
    """POST /v1/chat/completions returns 401 with bad auth."""
    response = await auth_client.post(
        "/v1/chat/completions",
        json={
            "model": "gemini-2.0-flash",
            "messages": [{"role": "user", "content": "hello"}],
        },
        headers={"Authorization": "Bearer wrong-key"},
    )
    assert response.status_code == 401


@pytest.mark.asyncio
async def test_chat_completions_no_auth_header(auth_client: AsyncClient) -> None:
    """POST /v1/chat/completions returns 401 with no auth header."""
    response = await auth_client.post(
        "/v1/chat/completions",
        json={
            "model": "gemini-2.0-flash",
            "messages": [{"role": "user", "content": "hello"}],
        },
    )
    assert response.status_code == 401


@pytest.mark.asyncio
async def test_chat_completions_provider_failure(client: AsyncClient) -> None:
    """POST /v1/chat/completions returns 502 when all providers fail."""
    with patch(
        "src.providers.registry.ProviderRegistry.call_with_fallback",
        new_callable=AsyncMock,
        side_effect=RuntimeError("All models failed"),
    ):
        response = await client.post(
            "/v1/chat/completions",
            json={
                "model": "gemini-2.0-flash",
                "messages": [{"role": "user", "content": "boom"}],
            },
        )

    assert response.status_code == 502
    assert "All models failed" in response.json()["detail"]
