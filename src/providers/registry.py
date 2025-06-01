"""Provider registry with fallback support."""

from __future__ import annotations

import time
import uuid

import structlog

from src.api.models import (
    ChatCompletionChoice,
    ChatCompletionRequest,
    ChatCompletionResponse,
    ChatMessage,
    UsageInfo,
)
from src.config import Settings

logger = structlog.get_logger()

# Models known to be available via Google ADK / Gemini
KNOWN_MODELS = [
    "gemini-2.0-flash",
    "gemini-2.0-pro",
    "gemini-1.5-flash",
    "gemini-1.5-pro",
]


class ProviderRegistry:
    """Registry that resolves models and calls providers with fallback."""

    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.available_models: list[str] = list(KNOWN_MODELS)

    def get_provider(self, model: str) -> str:
        """Return the provider name for a given model identifier."""
        if model.startswith("gemini"):
            return "google"
        return "google"  # default provider

    def list_models(self) -> list[str]:
        """Return all known model identifiers."""
        return list(self.available_models)

    async def call_provider(self, model: str, request: ChatCompletionRequest) -> str:
        """Call the underlying LLM provider and return the response text.

        In production this would use google-adk or another SDK.
        Raises RuntimeError on failure so fallback logic can catch it.
        """
        try:
            from google.adk.agents import Agent
            from google.adk.runners import Runner
            from google.genai import types

            agent = Agent(
                name="gateway_agent",
                model=model,
                instruction="You are a helpful assistant.",
            )
            runner = Runner(
                agent=agent,
                app_name="llm_gateway",
                session_service=None,  # type: ignore[arg-type]
            )

            user_message = request.messages[-1].content if request.messages else ""
            content = types.Content(role="user", parts=[types.Part(text=user_message)])

            response_text = ""
            async for event in runner.run_async(
                user_id="gateway",
                session_id="gateway-session",
                new_message=content,
            ):
                if event.is_final_response():
                    response_text = event.response.text or ""  # type: ignore[attr-defined]
                    break

            return response_text
        except Exception as exc:
            logger.warning("provider_call_failed", model=model, error=str(exc))
            raise RuntimeError(f"Provider call failed for {model}: {exc}") from exc

    async def call_with_fallback(self, request: ChatCompletionRequest) -> ChatCompletionResponse:
        """Try primary model, then each fallback model in order."""
        models_to_try = [request.model, *self.settings.FALLBACK_MODELS]

        last_error: Exception | None = None
        for model in models_to_try:
            try:
                response_text = await self.call_provider(model, request)
                return self._build_response(model, response_text, request)
            except Exception as exc:
                logger.warning("model_failed_trying_next", model=model, error=str(exc))
                last_error = exc
                continue

        # All models failed — return an error response
        error_msg = f"All models failed. Last error: {last_error}"
        logger.error("all_models_failed", error=error_msg)
        raise RuntimeError(error_msg)

    def _build_response(
        self, model: str, text: str, request: ChatCompletionRequest
    ) -> ChatCompletionResponse:
        """Build an OpenAI-compatible response from raw text."""
        prompt_tokens = sum(len(m.content.split()) for m in request.messages)
        completion_tokens = len(text.split())

        return ChatCompletionResponse(
            id=f"chatcmpl-{uuid.uuid4().hex[:12]}",
            created=int(time.time()),
            model=model,
            choices=[
                ChatCompletionChoice(
                    index=0,
                    message=ChatMessage(role="assistant", content=text),
                    finish_reason="stop",
                )
            ],
            usage=UsageInfo(
                prompt_tokens=prompt_tokens,
                completion_tokens=completion_tokens,
                total_tokens=prompt_tokens + completion_tokens,
            ),
        )
