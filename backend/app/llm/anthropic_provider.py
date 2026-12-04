"""Anthropic LLM provider implementation."""

from __future__ import annotations

import json
import logging
from typing import Any, TypeVar

from pydantic import BaseModel

from app.llm.provider import LLMProvider, Message

logger = logging.getLogger(__name__)
T = TypeVar("T", bound=BaseModel)

_SYSTEM_ROLE = "system"


class AnthropicProvider(LLMProvider):
    def __init__(self, api_key: str, model: str) -> None:
        from anthropic import AsyncAnthropic  # type: ignore[import-untyped]

        self._client = AsyncAnthropic(api_key=api_key)
        self._model = model

    def _split_messages(
        self, messages: list[Message]
    ) -> tuple[str, list[dict[str, str]]]:
        """Anthropic requires the system prompt to be separate."""
        system = ""
        chat: list[dict[str, str]] = []
        for m in messages:
            if m.role == _SYSTEM_ROLE:
                system = m.content
            else:
                chat.append({"role": m.role, "content": m.content})
        return system, chat

    async def complete(self, messages: list[Message], **kwargs: Any) -> str:
        system, chat = self._split_messages(messages)
        response = await self._client.messages.create(
            model=self._model,
            max_tokens=kwargs.pop("max_tokens", 4096),
            system=system,
            messages=chat,
            **kwargs,
        )
        return response.content[0].text

    async def complete_structured(
        self, messages: list[Message], schema: type[T], **kwargs: Any
    ) -> T:
        # Ask the model to respond with JSON
        system, chat = self._split_messages(messages)
        if system:
            system += "\nRespond with valid JSON only, no markdown fences."
        else:
            system = "Respond with valid JSON only, no markdown fences."

        response = await self._client.messages.create(
            model=self._model,
            max_tokens=kwargs.pop("max_tokens", 4096),
            system=system,
            messages=chat,
            **kwargs,
        )
        raw = response.content[0].text
        return schema.model_validate(json.loads(raw))
