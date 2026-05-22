"""Application settings — multi-provider LLM config via env vars only."""

from __future__ import annotations

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Settings loaded from environment / `.env`.

    Switch LLM providers by changing ``LLM_MODEL`` only — no code changes.
    LiteLLM expects the form ``<provider>/<model>``.
    """

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # --- App ------------------------------------------------------------------
    app_env: str = "development"
    log_level: str = "INFO"
    cors_origins: list[str] = ["http://localhost:8000"]

    # --- LLM (LiteLLM) --------------------------------------------------------
    # Default: DeepSeek — cheap, Asia-hosted. Recommended alternatives:
    #   anthropic/claude-haiku-4-5-20251001   (low latency)
    #   openai/gpt-4o-mini                    (balanced)
    #   gemini/gemini-1.5-flash               (cheap, fast in US/EU)
    llm_model: str = "deepseek/deepseek-chat"
    llm_api_key: str = ""
    llm_api_base: str = ""
    llm_timeout: int = 120
    llm_max_tokens: int = 1024

    # --- Cache ----------------------------------------------------------------
    redis_url: str = "redis://localhost:6379/0"
    cache_ttl_seconds: int = 86400  # 24h
    cache_enabled: bool = True


settings = Settings()
