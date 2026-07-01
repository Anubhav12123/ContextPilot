"""Thin, optional LLM client used for diff summarization and convention
extraction. Every caller must work correctly with this returning None
(no ANTHROPIC_API_KEY configured) — LLM calls make ContextPilot *better*,
never *required*. This is what keeps the "zero configuration, fully local"
promise honest while still supporting the higher-quality LLM-powered passes
the blueprint describes.
"""

from __future__ import annotations

from functools import lru_cache

from contextpilot.config import get_settings

DEFAULT_MODEL = "claude-haiku-4-5-20251001"


class LLMClient:
    def __init__(self, api_key: str, model: str = DEFAULT_MODEL):
        import anthropic

        self._client = anthropic.Anthropic(api_key=api_key)
        self._model = model

    def complete(self, prompt: str, max_tokens: int = 300, system: str | None = None) -> str:
        kwargs: dict = {
            "model": self._model,
            "max_tokens": max_tokens,
            "messages": [{"role": "user", "content": prompt}],
        }
        if system:
            kwargs["system"] = system
        response = self._client.messages.create(**kwargs)
        return "".join(block.text for block in response.content if block.type == "text").strip()


@lru_cache(maxsize=1)
def get_llm_client() -> LLMClient | None:
    settings = get_settings()
    if not settings.anthropic_api_key:
        return None
    try:
        return LLMClient(settings.anthropic_api_key)
    except Exception:
        return None
