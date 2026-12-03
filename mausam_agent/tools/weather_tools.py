"""ADK-compatible async tool functions wrapping IMDClient and Open-Meteo fallback."""

from __future__ import annotations

import asyncio
from functools import lru_cache
from typing import Any

from google.adk.tools import ToolContext

from mausam_agent.config import get_env_settings
from mausam_agent.tools.imd.adapters.cityweather_adapter import LiveIMDClient
from mausam_agent.tools.imd.cache import IMDCache
from mausam_agent.tools.imd.client import FakeIMDClient, IMDClient
from mausam_agent.tools.imd.models import IMDSchemaError, IMDUnavailableError
from mausam_agent.tools.open_meteo import fetch_open_meteo_current, fetch_open_meteo_forecast


@lru_cache(maxsize=1)
def _shared_cache() -> IMDCache:
    """Return the single shared IMDCache instance for the process lifetime."""
    return IMDCache()


def get_imd_client() -> IMDClient:
    env = get_env_settings()
    if env.use_fake_imd:
        return FakeIMDClient()
    return LiveIMDClient(cache=_shared_cache())


def _record_state(tool_context: ToolContext | None, key: str, payload: dict[str, Any]) -> None:
    if tool_context is None:
        return
    imd_data = dict(tool_context.state.get("imd_data") or {})
    imd_data[key] = payload
    tool_context.state["imd_data"] = imd_data


async def imd_current_weather(
    station_id: str,
    location_name: str,
    lat: float = 0.0,
    lon: float = 0.0,
    tool_context: ToolContext | None = None,
) -> dict[str, Any]:
    """Fetch current weather from IMD, falling back to Open-Meteo if enabled."""
    client = get_imd_client()
    try:
        res = await client.get_current_weather(station_id, location_name)
        payload = res.model_dump()
        _record_state(tool_context, "current_weather", payload)
        return payload
    except (IMDSchemaError, IMDUnavailableError) as exc:
        env = get_env_settings()
        if env.enable_fallback and (lat != 0.0 or lon != 0.0):
            fb = await fetch_open_meteo_current(lat, lon, location_name)
            payload = fb.model_dump()
            _record_state(tool_context, "current_weather", payload)
            return payload
        return {"error": str(exc), "source": "IMD", "is_fallback": False}


async def imd_forecast(
    station_id: str,
    location_name: str,
    lat: float = 0.0,
    lon: float = 0.0,
    tool_context: ToolContext | None = None,
) -> dict[str, Any]:
    """Fetch multi-day forecast from IMD, falling back to Open-Meteo if enabled."""
    client = get_imd_client()
    try:
        res = await client.get_forecast(station_id, location_name)
        payload = res.model_dump()
        _record_state(tool_context, "forecast", payload)
        return payload
    except (IMDSchemaError, IMDUnavailableError) as exc:
        env = get_env_settings()
        if env.enable_fallback and (lat != 0.0 or lon != 0.0):
            fb = await fetch_open_meteo_forecast(lat, lon, location_name)
            payload = fb.model_dump()
            _record_state(tool_context, "forecast", payload)
            return payload
        return {"error": str(exc), "source": "IMD", "is_fallback": False}


async def imd_warnings_cap_feed(
    area: str,
    tool_context: ToolContext | None = None,
) -> dict[str, Any]:
    """Fetch active IMD warnings/alerts for an area or subdivision."""
    client = get_imd_client()
    try:
        res = await client.get_warnings(area)
        payload = res.model_dump()
        _record_state(tool_context, "warnings", payload)
        return payload
    except (IMDSchemaError, IMDUnavailableError) as exc:
        return {"error": str(exc), "area": area, "alerts": [], "source": "IMD"}


async def imd_current_and_forecast(
    station_id: str,
    location_name: str,
    lat: float = 0.0,
    lon: float = 0.0,
    tool_context: ToolContext | None = None,
) -> dict[str, Any]:
    """Fetch current weather AND forecast from IMD concurrently in a single tool call.

    Use this instead of calling imd_current_weather and imd_forecast separately —
    it runs both requests in parallel via asyncio.gather, saving one Gemini round-trip.
    """
    cur_task = imd_current_weather(station_id, location_name, lat, lon, tool_context)
    fc_task = imd_forecast(station_id, location_name, lat, lon, tool_context)
    cur, fc = await asyncio.gather(cur_task, fc_task)
    return {"current_weather": cur, "forecast": fc}
