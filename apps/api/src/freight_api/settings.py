from __future__ import annotations

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    app_env: str = "development"
    log_level: str = "INFO"
    api_port: int = 8000

    opencall_webhook_secret: str = Field(default="dev-secret")
    opencall_base_url: str = "https://api.opencall.ai"
    opencall_api_key: str = ""

    primary_model: str = "claude-sonnet-4-6"
    fallback_model: str = "groq/llama-3.3-70b-versatile"


_settings: Settings | None = None


def get_settings() -> Settings:
    global _settings
    if _settings is None:
        _settings = Settings()
    return _settings
