from functools import lru_cache

from pydantic import AliasChoices, Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "Overlay API"
    environment: str = "development"
    database_url: str = "sqlite:///./overlay.db"
    llm_provider: str = "heuristic"
    retrieval_provider: str = "mock"
    transcription_provider: str = "mock"
    openai_model: str = "gpt-5-mini"
    transcription_model: str = "gpt-4o-mini-transcribe"
    openai_api_key: str | None = Field(
        default=None,
        validation_alias=AliasChoices("OPENAI_API_KEY", "OVERLAY_OPENAI_API_KEY"),
    )
    parallel_api_key: str | None = Field(
        default=None,
        validation_alias=AliasChoices("PARALLEL_API_KEY", "OVERLAY_PARALLEL_API_KEY"),
    )
    parallel_base_url: str = "https://api.parallel.ai"
    parallel_processor: str = "base"
    request_timeout_seconds: float = 30.0
    user_country: str = "GB"
    user_city: str | None = None
    user_region: str | None = None
    user_timezone: str = "Europe/London"

    model_config = SettingsConfigDict(
        env_prefix="OVERLAY_",
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
