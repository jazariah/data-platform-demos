"""
LLM Integration Layer
---------------------
Unified interface for multiple providers:
  - Ollama (default, local)
  - OpenAI
  - Anthropic
  - OpenRouter
  - llama.cpp (OpenAI-compatible server)

Educational note: Provider-specific HTTP details are isolated here;
the rest of the app only calls `complete(prompt)`.
"""

from abc import ABC, abstractmethod
from typing import Optional

import httpx

from app.config import Settings, get_settings


class LLMProvider(ABC):
    """Abstract base — each provider implements `complete`."""

    @abstractmethod
    async def complete(self, prompt: str, system: Optional[str] = None) -> str:
        ...


class OllamaProvider(LLMProvider):
    """Local Ollama — pull models with: ollama pull mistral"""

    def __init__(self, settings: Settings):
        self.base_url = settings.ollama_base_url.rstrip("/")
        self.model = settings.ollama_model
        self.timeout = settings.llm_timeout

    async def complete(self, prompt: str, system: Optional[str] = None) -> str:
        payload = {
            "model": self.model,
            "prompt": prompt,
            "stream": False,
            "options": {"temperature": 0.1},  # Low temp for deterministic SQL
        }
        if system:
            payload["system"] = system

        async with httpx.AsyncClient(timeout=self.timeout) as client:
            resp = await client.post(f"{self.base_url}/api/generate", json=payload)
            resp.raise_for_status()
            return resp.json().get("response", "").strip()


class OpenAICompatibleProvider(LLMProvider):
    """
    OpenAI chat completions API shape.
    Used by: OpenAI, OpenRouter, llama.cpp server.
    """

    def __init__(
        self,
        base_url: str,
        api_key: str,
        model: str,
        timeout: float,
        extra_headers: Optional[dict] = None,
    ):
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key
        self.model = model
        self.timeout = timeout
        self.extra_headers = extra_headers or {}

    async def complete(self, prompt: str, system: Optional[str] = None) -> str:
        messages = []
        if system:
            messages.append({"role": "system", "content": system})
        messages.append({"role": "user", "content": prompt})

        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
            **self.extra_headers,
        }

        async with httpx.AsyncClient(timeout=self.timeout) as client:
            resp = await client.post(
                f"{self.base_url}/chat/completions",
                headers=headers,
                json={
                    "model": self.model,
                    "messages": messages,
                    "temperature": 0.1,
                },
            )
            resp.raise_for_status()
            data = resp.json()
            return data["choices"][0]["message"]["content"].strip()


class AnthropicProvider(LLMProvider):
    """Anthropic Messages API."""

    def __init__(self, settings: Settings):
        self.api_key = settings.anthropic_api_key
        self.model = settings.anthropic_model
        self.timeout = settings.llm_timeout

    async def complete(self, prompt: str, system: Optional[str] = None) -> str:
        headers = {
            "x-api-key": self.api_key,
            "anthropic-version": "2023-06-01",
            "Content-Type": "application/json",
        }
        body = {
            "model": self.model,
            "max_tokens": 2048,
            "temperature": 0.1,
            "messages": [{"role": "user", "content": prompt}],
        }
        if system:
            body["system"] = system

        async with httpx.AsyncClient(timeout=self.timeout) as client:
            resp = await client.post(
                "https://api.anthropic.com/v1/messages",
                headers=headers,
                json=body,
            )
            resp.raise_for_status()
            data = resp.json()
            return data["content"][0]["text"].strip()


def get_llm_provider(settings: Optional[Settings] = None) -> LLMProvider:
    """
    Factory — picks provider based on LLM_PROVIDER env var.

    Switch providers by changing .env without code changes.
    """
    settings = settings or get_settings()
    provider = settings.llm_provider.lower()

    if provider == "ollama":
        return OllamaProvider(settings)
    if provider == "openai":
        if not settings.openai_api_key:
            raise ValueError("OPENAI_API_KEY is required for OpenAI provider.")
        return OpenAICompatibleProvider(
            settings.openai_base_url,
            settings.openai_api_key,
            settings.openai_model,
            settings.llm_timeout,
        )
    if provider == "openrouter":
        if not settings.openrouter_api_key:
            raise ValueError("OPENROUTER_API_KEY is required for OpenRouter.")
        return OpenAICompatibleProvider(
            settings.openrouter_base_url,
            settings.openrouter_api_key,
            settings.openrouter_model,
            settings.llm_timeout,
            extra_headers={
                "HTTP-Referer": "https://github.com/sql-assistant-demo",
                "X-Title": "AI SQL Assistant",
            },
        )
    if provider == "llamacpp":
        return OpenAICompatibleProvider(
            settings.llamacpp_base_url,
            "not-needed",  # llama.cpp often has no auth
            settings.llamacpp_model,
            settings.llm_timeout,
        )
    if provider == "anthropic":
        if not settings.anthropic_api_key:
            raise ValueError("ANTHROPIC_API_KEY is required for Anthropic.")
        return AnthropicProvider(settings)

    raise ValueError(f"Unknown LLM provider: {provider}")
