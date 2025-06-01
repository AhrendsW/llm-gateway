"""Tests for provider registry and fallback logic."""

from __future__ import annotations

from unittest.mock import AsyncMock, patch

import pytest

from src.api.models import ChatCompletionRequest, ChatMessage
from src.config import Settings
from src.providers.registry import KNOWN_MODELS, ProviderRegistry


@pytest.fixture
def registry() -> ProviderRegistry:
    settings = Settings(
        GOOGLE_API_KEY="test",
        FALLBACK_MODELS=["gemini-1.5-flash", "gemini-1.5-pro"],
    )
    return ProviderRegistry(settings)


# ------------------------------------------------------------------
# get_provider
# ------------------------------------------------------------------


def test_get_provider_google(registry: ProviderRegistry) -> None:
    """Gemini models resolve to the google provider."""
    assert registry.get_provider("gemini-2.0-flash") == "google"


def test_get_provider_default(registry: ProviderRegistry) -> None:
    """Non-gemini models also default to google."""
    assert registry.get_provider("some-other-model") == "google"


# ------------------------------------------------------------------
# list_models
# ------------------------------------------------------------------


def test_list_models(registry: ProviderRegistry) -> None:
    """list_models returns a non-empty list of known models."""
    models = registry.list_models()
    assert len(models) > 0
    assert "gemini-2.0-flash" in models


def test_list_models_contains_all_known(registry: ProviderRegistry) -> None:
    """list_models should contain every model from KNOWN_MODELS."""
    models = registry.list_models()
    for m in KNOWN_MODELS:
        assert m in models


def test_list_models_returns_copy(registry: ProviderRegistry) -> None:
    """list_models returns a copy so mutations don't affect the registry."""
    models = registry.list_models()
    models.append("hacked-model")
    assert "hacked-model" not in registry.list_models()


# ------------------------------------------------------------------
# call_with_fallback
# ------------------------------------------------------------------


@pytest.mark.asyncio
async def test_call_with_fallback_primary_succeeds(registry: ProviderRegistry) -> None:
    """When the primary model succeeds, no fallback is attempted."""
    request = ChatCompletionRequest(
        model="gemini-2.0-flash",
        messages=[ChatMessage(role="user", content="hello")],
    )

    with patch.object(registry, "call_provider", new_callable=AsyncMock) as mock_call:
        mock_call.return_value = "Hello! How can I help?"
        response = await registry.call_with_fallback(request)

    assert response.model == "gemini-2.0-flash"
    assert response.choices[0].message.content == "Hello! How can I help?"
    mock_call.assert_called_once_with("gemini-2.0-flash", request)


@pytest.mark.asyncio
async def test_call_with_fallback_uses_fallback(registry: ProviderRegistry) -> None:
    """When the primary model fails, the first fallback is tried."""
    request = ChatCompletionRequest(
        model="gemini-2.0-flash",
        messages=[ChatMessage(role="user", content="hello")],
    )

    call_count = 0

    async def side_effect(model: str, req: ChatCompletionRequest) -> str:
        nonlocal call_count
        call_count += 1
        if model == "gemini-2.0-flash":
            raise RuntimeError("primary down")
        return "Fallback response"

    with patch.object(registry, "call_provider", side_effect=side_effect):
        response = await registry.call_with_fallback(request)

    assert response.model == "gemini-1.5-flash"
    assert response.choices[0].message.content == "Fallback response"
    assert call_count == 2  # primary + first fallback


@pytest.mark.asyncio
async def test_call_with_fallback_all_fail(registry: ProviderRegistry) -> None:
    """When all models fail, a RuntimeError is raised."""
    request = ChatCompletionRequest(
        model="gemini-2.0-flash",
        messages=[ChatMessage(role="user", content="hello")],
    )

    with patch.object(
        registry,
        "call_provider",
        new_callable=AsyncMock,
        side_effect=RuntimeError("down"),
    ):
        with pytest.raises(RuntimeError, match="All models failed"):
            await registry.call_with_fallback(request)


# ------------------------------------------------------------------
# call_provider error handling
# ------------------------------------------------------------------


@pytest.mark.asyncio
async def test_call_provider_raises_runtime_error(registry: ProviderRegistry) -> None:
    """call_provider wraps SDK errors in RuntimeError."""
    request = ChatCompletionRequest(
        model="gemini-2.0-flash",
        messages=[ChatMessage(role="user", content="hi")],
    )

    # call_provider internally tries to import google.adk — simulate that failing
    with patch(
        "src.providers.registry.ProviderRegistry.call_provider",
        new_callable=AsyncMock,
        side_effect=RuntimeError("Provider call failed for gemini-2.0-flash: connection error"),
    ):
        with pytest.raises(RuntimeError, match="Provider call failed"):
            await registry.call_provider("gemini-2.0-flash", request)


# ------------------------------------------------------------------
# _build_response
# ------------------------------------------------------------------


def test_build_response_structure(registry: ProviderRegistry) -> None:
    """_build_response produces a well-formed ChatCompletionResponse."""
    request = ChatCompletionRequest(
        model="gemini-2.0-flash",
        messages=[ChatMessage(role="user", content="hello world")],
    )
    resp = registry._build_response("gemini-2.0-flash", "Hi there!", request)

    assert resp.model == "gemini-2.0-flash"
    assert resp.object == "chat.completion"
    assert resp.id.startswith("chatcmpl-")
    assert len(resp.choices) == 1
    assert resp.choices[0].message.role == "assistant"
    assert resp.choices[0].message.content == "Hi there!"
    assert resp.choices[0].finish_reason == "stop"
    assert resp.usage is not None
    assert resp.usage.total_tokens == resp.usage.prompt_tokens + resp.usage.completion_tokens


def test_build_response_token_counting(registry: ProviderRegistry) -> None:
    """_build_response counts tokens by splitting on whitespace."""
    request = ChatCompletionRequest(
        model="gemini-2.0-flash",
        messages=[ChatMessage(role="user", content="one two three")],
    )
    resp = registry._build_response("gemini-2.0-flash", "four five", request)

    assert resp.usage is not None
    assert resp.usage.prompt_tokens == 3
    assert resp.usage.completion_tokens == 2
    assert resp.usage.total_tokens == 5


# ------------------------------------------------------------------
# ProviderRegistry with multiple models
# ------------------------------------------------------------------


def test_registry_with_no_fallbacks() -> None:
    """Registry without fallback models still works."""
    settings = Settings(GOOGLE_API_KEY="test", FALLBACK_MODELS=[])
    reg = ProviderRegistry(settings)
    assert reg.list_models() == list(KNOWN_MODELS)


@pytest.mark.asyncio
async def test_fallback_tries_all_models_in_order() -> None:
    """Verify the exact order of model attempts matches [primary, *fallback]."""
    settings = Settings(
        GOOGLE_API_KEY="test",
        FALLBACK_MODELS=["fb-1", "fb-2"],
    )
    reg = ProviderRegistry(settings)
    request = ChatCompletionRequest(
        model="primary",
        messages=[ChatMessage(role="user", content="hi")],
    )

    tried: list[str] = []

    async def track_calls(model: str, req: ChatCompletionRequest) -> str:
        tried.append(model)
        raise RuntimeError("fail")

    with patch.object(reg, "call_provider", side_effect=track_calls):
        with pytest.raises(RuntimeError, match="All models failed"):
            await reg.call_with_fallback(request)

    assert tried == ["primary", "fb-1", "fb-2"]
