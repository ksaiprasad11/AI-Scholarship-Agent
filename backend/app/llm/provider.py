"""
LLM provider abstraction.

All agent code uses the `LLMProvider` protocol.  The concrete implementation
is selected at startup via `get_llm_provider()` which reads `LLM_PROVIDER`
from the environment.

No provider SDK is imported outside this package.
"""

from __future__ import annotations

import logging
from functools import lru_cache
from typing import Any, TypeVar

from pydantic import BaseModel

logger = logging.getLogger(__name__)

T = TypeVar("T", bound=BaseModel)


class Message(BaseModel):
    role: str   # "system" | "user" | "assistant"
    content: str


class LLMProvider:
    """Base class / interface for LLM providers."""

    async def complete(self, messages: list[Message], **kwargs: Any) -> str:
        """Send messages and return the assistant's response text."""
        raise NotImplementedError

    async def complete_structured(
        self, messages: list[Message], schema: type[T], **kwargs: Any
    ) -> T:
        """Send messages, parse the JSON response into the given Pydantic schema."""
        raise NotImplementedError


@lru_cache(maxsize=1)
def get_llm_provider() -> LLMProvider:
    """
    Factory that reads LLM_PROVIDER from environment and returns the
    matching provider instance.  Cached so the same instance is reused.
    """
    from app.config import get_settings

    settings = get_settings()
    provider_name = settings.llm_provider.lower()

    if provider_name == "openai":
        from app.llm.openai_provider import OpenAIProvider

        return OpenAIProvider(
            api_key=settings.llm_api_key,
            model=settings.llm_model,
        )
    elif provider_name == "anthropic":
        from app.llm.anthropic_provider import AnthropicProvider

        return AnthropicProvider(
            api_key=settings.llm_api_key,
            model=settings.llm_model,
        )
    elif provider_name == "openai_compat":
        from app.llm.openai_compat import OpenAICompatProvider

        return OpenAICompatProvider(
            api_key=settings.llm_api_key,
            model=settings.llm_model,
            base_url=settings.llm_base_url,
        )
    else:
        raise ValueError(
            f"Unknown LLM_PROVIDER={provider_name!r}. "
            "Expected: openai | anthropic | openai_compat"
        )
