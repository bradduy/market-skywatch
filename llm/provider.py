from __future__ import annotations
from abc import ABC, abstractmethod
from typing import AsyncIterator
from config import settings

class LLMProvider(ABC):
    @abstractmethod
    async def complete(self, system: str, user: str) -> AsyncIterator[str]:
        ...

class AnthropicProvider(LLMProvider):
    async def complete(self, system: str, user: str) -> AsyncIterator[str]:
        import anthropic
        client = anthropic.AsyncAnthropic(api_key=settings.llm_api_key)
        async with client.messages.stream(
            model=settings.llm_model,
            max_tokens=4096,
            system=system,
            messages=[{"role": "user", "content": user}],
        ) as stream:
            async for text in stream.text_stream:
                yield text

class OpenAIProvider(LLMProvider):
    async def complete(self, system: str, user: str) -> AsyncIterator[str]:
        from openai import AsyncOpenAI
        client = AsyncOpenAI(api_key=settings.llm_api_key)
        stream = await client.chat.completions.create(
            model=settings.llm_model,
            messages=[{"role": "system", "content": system}, {"role": "user", "content": user}],
            stream=True,
        )
        async for chunk in stream:
            delta = chunk.choices[0].delta.content or ""
            if delta:
                yield delta

def get_provider() -> LLMProvider:
    if settings.llm_provider == "anthropic":
        return AnthropicProvider()
    elif settings.llm_provider == "openai":
        return OpenAIProvider()
    else:
        raise ValueError(f"Unknown LLM provider: {settings.llm_provider}")
