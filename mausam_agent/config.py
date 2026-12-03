"""Configuration loader for Mausam Agent."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Any

import yaml
from pydantic import BaseModel, Field
from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT_DIR = Path(__file__).resolve().parent.parent


class EnvSettings(BaseSettings):
    """Environment-level settings loaded from .env or environment variables."""

    model_config = SettingsConfigDict(
        env_file=str(ROOT_DIR / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    google_api_key: str = Field(default="", alias="GOOGLE_API_KEY")
    guardrails_engine: str = Field(default="custom", alias="GUARDRAILS_ENGINE")
    enable_fallback: bool = Field(default=True, alias="ENABLE_FALLBACK")
    use_fake_imd: bool = Field(default=False, alias="USE_FAKE_IMD")
    redis_url: str = Field(default="", alias="REDIS_URL")
    log_level: str = Field(default="INFO", alias="LOG_LEVEL")


class ModelsConfig(BaseModel):
    fast: str = "gemini-2.5-flash"
    strong: str = "gemini-2.5-flash"
    temperature_reviewer: float = 0.1
    temperature_composer: float = 0.2
    thinking_budget: int = 0  # 0 = disable chain-of-thought; >0 = token budget for thinking


class CacheConfig(BaseModel):
    current_weather_ttl_seconds: int = 1200
    warnings_ttl_seconds: int = 600
    forecast_ttl_seconds: int = 3600
    max_entries: int = 1000


class GuardrailsConfig(BaseModel):
    max_input_length: int = 500
    max_output_length: int = 2000
    rate_limit_requests_per_minute: int = 30
    max_revision_loops: int = 2
    enable_llm_reviewers: bool = False
    stale_data_threshold_minutes: int = 180
    location_confidence_threshold: float = 70.0
    supported_languages: list[str] = Field(default_factory=lambda: ["en", "hi", "te"])
    allowed_url_hosts: list[str] = Field(
        default_factory=lambda: [
            "mausam.imd.gov.in",
            "city.imd.gov.in",
            "rsmcnewdelhi.imd.gov.in",
            "open-meteo.com",
            "api.open-meteo.com",
        ]
    )


class HttpConfig(BaseModel):
    timeout_seconds: float = 10.0
    max_retries: int = 3
    user_agent: str = "MausamAgent/0.1.0 (https://mausam.imd.gov.in; respectful-weather-bot)"


class AppConfig(BaseModel):
    models: ModelsConfig = Field(default_factory=ModelsConfig)
    cache: CacheConfig = Field(default_factory=CacheConfig)
    guardrails: GuardrailsConfig = Field(default_factory=GuardrailsConfig)
    http: HttpConfig = Field(default_factory=HttpConfig)


def _load_yaml(path: Path) -> dict[str, Any]:
    if not path.exists():
        return {}
    with path.open("r", encoding="utf-8") as f:
        data = yaml.safe_load(f)
    return data if isinstance(data, dict) else {}


@lru_cache(maxsize=1)
def get_env_settings() -> EnvSettings:
    return EnvSettings()


@lru_cache(maxsize=1)
def get_app_config() -> AppConfig:
    raw = _load_yaml(ROOT_DIR / "config" / "settings.yaml")
    return AppConfig(**raw)


@lru_cache(maxsize=1)
def get_sources_config() -> dict[str, Any]:
    return _load_yaml(ROOT_DIR / "config" / "sources.yaml")


def clear_config_caches() -> None:
    """Clear all lru_cache'd config singletons.

    Call this in test fixtures that override environment variables (e.g. USE_FAKE_IMD,
    GOOGLE_API_KEY) so each test starts with a fresh config instead of a stale cached one.

    Example pytest fixture::

        @pytest.fixture(autouse=True)
        def reset_config():
            clear_config_caches()
            yield
            clear_config_caches()
    """
    get_env_settings.cache_clear()
    get_app_config.cache_clear()
    get_sources_config.cache_clear()
