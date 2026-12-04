"""OpenAI LLM provider implementation."""

from __future__ import annotations

import json
import logging
from typing import Any, TypeVar

from pydantic import BaseModel

from app.llm.provider import LLMProvider, Message

logger = logging.getLogger(__name__)
T = TypeVar("T", bound=BaseModel)


class OpenAIProvider(LLMProvider):
    def __init__(self, api_key: str, model: str) -> None:
        # Import deferred to this module only — never imported outside llm/
        from openai import AsyncOpenAI  # type: ignore[import-untyped]

        self._client = AsyncOpenAI(api_key=api_key)
        self._model = model

    async def complete(self, messages: list[Message], **kwargs: Any) -> str:
        response = await self._client.chat.completions.create(
            model=self._model,
            messages=[{"role": m.role, "content": m.content} for m in messages],
            **kwargs,
        )
        return response.choices[0].message.content or ""

    async def complete_structured(
        self, messages: list[Message], schema: type[T], **kwargs: Any
    ) -> T:
        response = await self._client.chat.completions.create(
            model=self._model,
            messages=[{"role": m.role, "content": m.content} for m in messages],
            response_format={"type": "json_object"},
            **kwargs,
        )
        raw = response.choices[0].message.content or "{}"
        return schema.model_validate(json.loads(raw))
