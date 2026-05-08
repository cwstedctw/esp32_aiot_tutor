"""AI provider abstraction.

All providers implement the same `stream()` interface so the rest of the
app (UI, safety, translator) doesn't know which one is in use.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Iterator, Optional

from .auth import ProviderConfig, detect_provider


class Provider(ABC):
    """Streaming chat completion provider."""

    @abstractmethod
    def stream(self, system: str, user: str) -> Iterator[str]:
        """Yield response tokens (or token chunks) one at a time."""

    @property
    @abstractmethod
    def name(self) -> str: ...


# ---------------------------------------------------------------------------
# Anthropic
# ---------------------------------------------------------------------------


class AnthropicProvider(Provider):
    def __init__(self, config: ProviderConfig):
        import anthropic  # local import so missing deps don't break unrelated tests

        self._anthropic = anthropic
        self._config = config
        if config.oauth_token:
            self._client = anthropic.Anthropic(auth_token=config.oauth_token)
        else:
            self._client = anthropic.Anthropic(api_key=config.api_key)

    @property
    def name(self) -> str:
        return "anthropic"

    def stream(self, system: str, user: str) -> Iterator[str]:
        with self._client.messages.stream(
            model=self._config.model or "claude-sonnet-4-6",
            max_tokens=2048,
            system=[
                {
                    "type": "text",
                    "text": system,
                    "cache_control": {"type": "ephemeral"},
                }
            ],
            messages=[{"role": "user", "content": user}],
        ) as stream:
            for chunk in stream.text_stream:
                yield chunk


# ---------------------------------------------------------------------------
# OpenAI (and OpenAI-compatible endpoints: DeepSeek, LM Studio, etc.)
# ---------------------------------------------------------------------------


class OpenAIProvider(Provider):
    def __init__(self, config: ProviderConfig):
        from openai import OpenAI

        kwargs: dict = {"api_key": config.api_key}
        if config.base_url:
            kwargs["base_url"] = config.base_url
        self._client = OpenAI(**kwargs)
        self._config = config

    @property
    def name(self) -> str:
        return "openai"

    def stream(self, system: str, user: str) -> Iterator[str]:
        completion = self._client.chat.completions.create(
            model=self._config.model or "gpt-4o-mini",
            max_tokens=2048,
            messages=[
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
            stream=True,
        )
        for chunk in completion:
            delta = chunk.choices[0].delta
            if delta and delta.content:
                yield delta.content


# ---------------------------------------------------------------------------
# Google Gemini
# ---------------------------------------------------------------------------


class GeminiProvider(Provider):
    def __init__(self, config: ProviderConfig):
        from google import genai

        self._client = genai.Client(api_key=config.api_key)
        self._config = config

    @property
    def name(self) -> str:
        return "gemini"

    def stream(self, system: str, user: str) -> Iterator[str]:
        from google.genai import types

        response = self._client.models.generate_content_stream(
            model=self._config.model or "gemini-2.5-flash",
            contents=user,
            config=types.GenerateContentConfig(
                system_instruction=system,
                max_output_tokens=2048,
            ),
        )
        for chunk in response:
            text = getattr(chunk, "text", None)
            if text:
                yield text


# ---------------------------------------------------------------------------
# Fake / Test provider — used by tests/test_workflow.py
# ---------------------------------------------------------------------------


class FakeProvider(Provider):
    """Returns a fixed response one chunk at a time. For tests."""

    def __init__(self, response: str, chunk_size: int = 8):
        self._response = response
        self._chunk_size = chunk_size

    @property
    def name(self) -> str:
        return "fake"

    def stream(self, system: str, user: str) -> Iterator[str]:
        for i in range(0, len(self._response), self._chunk_size):
            yield self._response[i : i + self._chunk_size]


# ---------------------------------------------------------------------------
# Factory
# ---------------------------------------------------------------------------


def make_provider(config: Optional[ProviderConfig] = None) -> Optional[Provider]:
    """Build the provider implied by .env, or None if nothing configured."""
    cfg = config or detect_provider()
    if not cfg.is_configured:
        return None
    if cfg.name == "anthropic":
        return AnthropicProvider(cfg)
    if cfg.name == "openai":
        return OpenAIProvider(cfg)
    if cfg.name == "gemini":
        return GeminiProvider(cfg)
    return None
