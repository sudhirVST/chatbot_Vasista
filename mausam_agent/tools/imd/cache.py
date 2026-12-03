"""TTL cache for IMD responses."""

from __future__ import annotations

from typing import Any

from cachetools import TTLCache

from mausam_agent.config import get_app_config


class IMDCache:
    """In-memory TTL cache partitioned by data type."""

    def __init__(self) -> None:
        cfg = get_app_config().cache
        self._current: TTLCache[str, Any] = TTLCache(
            maxsize=cfg.max_entries, ttl=cfg.current_weather_ttl_seconds
        )
        self._forecast: TTLCache[str, Any] = TTLCache(
            maxsize=cfg.max_entries, ttl=cfg.forecast_ttl_seconds
        )
        self._warnings: TTLCache[str, Any] = TTLCache(
            maxsize=cfg.max_entries, ttl=cfg.warnings_ttl_seconds
        )

    def get_current(self, key: str) -> Any | None:
        return self._current.get(key.lower())

    def set_current(self, key: str, value: Any) -> None:
        self._current[key.lower()] = value

    def get_forecast(self, key: str) -> Any | None:
        return self._forecast.get(key.lower())

    def set_forecast(self, key: str, value: Any) -> None:
        self._forecast[key.lower()] = value

    def get_warnings(self, key: str) -> Any | None:
        return self._warnings.get(key.lower())

    def set_warnings(self, key: str, value: Any) -> None:
        self._warnings[key.lower()] = value

    def clear(self) -> None:
        self._current.clear()
        self._forecast.clear()
        self._warnings.clear()
