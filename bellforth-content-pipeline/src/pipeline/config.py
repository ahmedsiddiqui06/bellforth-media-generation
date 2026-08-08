"""Application configuration, loaded from environment variables / .env.

All runtime-tunable values live here. Nothing else in the codebase should
call ``os.environ`` directly -- import :data:`settings` instead.
"""

from __future__ import annotations

import json
from functools import lru_cache
from typing import Literal

from pydantic import BaseModel, Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class CompetitorSourceConfig(BaseModel):
    """Config entry for a single competitor content source.

    ``type`` selects which :class:`~pipeline.sources.base.CompetitorSource`
    implementation is instantiated. Extra fields are source-specific
    (``feed_url`` for rss, ``file_path`` for manual).
    """

    name: str
    type: Literal["rss", "manual"]
    enabled: bool = True
    feed_url: str | None = None
    file_path: str | None = None


class Settings(BaseSettings):
    """Central application settings, populated from environment / .env."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # --- Anthropic ---
    anthropic_api_key: str = Field(default="", alias="ANTHROPIC_API_KEY")
    anthropic_model: str = Field(default="claude-sonnet-4-6", alias="ANTHROPIC_MODEL")
    anthropic_timeout_seconds: float = Field(default=60.0, alias="ANTHROPIC_TIMEOUT_SECONDS")
    anthropic_max_retries: int = Field(default=3, alias="ANTHROPIC_MAX_RETRIES")

    # --- Database ---
    database_url: str = Field(
        default="sqlite:///./bellforth_pipeline.db", alias="DATABASE_URL"
    )

    # --- Competitor sources ---
    competitor_sources_raw: str = Field(default="[]", alias="COMPETITOR_SOURCES")

    # --- Content generation ---
    posts_per_platform: int = Field(default=3, alias="POSTS_PER_PLATFORM")

    # --- Logging ---
    log_level: str = Field(default="INFO", alias="LOG_LEVEL")

    @property
    def competitor_sources(self) -> list[CompetitorSourceConfig]:
        """Parsed competitor source configs from ``COMPETITOR_SOURCES`` JSON."""
        raw = json.loads(self.competitor_sources_raw)
        return [CompetitorSourceConfig(**entry) for entry in raw]

    @field_validator("posts_per_platform")
    @classmethod
    def _positive_count(cls, v: int) -> int:
        if v < 1:
            raise ValueError("POSTS_PER_PLATFORM must be >= 1")
        return v


@lru_cache
def get_settings() -> Settings:
    """Return the process-wide cached :class:`Settings` instance."""
    return Settings()


settings = get_settings()
