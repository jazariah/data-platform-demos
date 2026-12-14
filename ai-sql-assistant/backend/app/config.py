"""
Application configuration loaded from environment variables.

Educational note: pydantic-settings validates env vars at startup,
so misconfiguration fails fast with a clear error message.
"""

from functools import lru_cache
from typing import Literal

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Central config — override via .env or docker-compose environment."""

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    # Which LLM backend to use
    llm_provider: Literal["ollama", "openai", "anthropic", "openrouter", "llamacpp"] = "ollama"

    # Ollama
    ollama_base_url: str = "http://localhost:11434"
    ollama_model: str = "mistral"

    # OpenAI
    openai_api_key: str = ""
    openai_model: str = "gpt-4o-mini"
    openai_base_url: str = "https://api.openai.com/v1"

    # Anthropic
    anthropic_api_key: str = ""
    anthropic_model: str = "claude-3-5-haiku-20241022"

    # OpenRouter
    openrouter_api_key: str = ""
    openrouter_model: str = "meta-llama/llama-3.1-8b-instruct"
    openrouter_base_url: str = "https://openrouter.ai/api/v1"

    # llama.cpp (OpenAI-compatible HTTP server)
    llamacpp_base_url: str = "http://localhost:8080/v1"
    llamacpp_model: str = "local-model"

    # Database
    database_path: str = "data/analytics.duckdb"

    # Features
    enable_semantic_cache: bool = True
    explain_sql_default: bool = False

    # HTTP timeouts for LLM calls (seconds)
    llm_timeout: float = 120.0


@lru_cache
def get_settings() -> Settings:
    """Cached settings singleton — safe to call from any module."""
    return Settings()
