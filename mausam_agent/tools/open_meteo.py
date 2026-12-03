"""Open-Meteo fallback adapter (clearly labelled non-IMD)."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

import httpx

from mausam_agent.config import get_app_config, get_sources_config
from mausam_agent.tools.imd.models import CurrentWeather, ForecastDay, WeatherForecast

IST = timezone(timedelta(hours=5, minutes=30))


async def fetch_open_meteo_current(lat: float, lon: float, location_name: str) -> CurrentWeather:
    """Fetch current weather from Open-Meteo as a clearly labelled fallback."""
    from mausam_agent.tools.imd.models import IMDUnavailableError

    cfg = get_app_config()
    sources = get_sources_config()
    base_url = (
        sources.get("fallback", {})
        .get("open_meteo", {})
        .get("url", "https://api.open-meteo.com/v1/forecast")
    )
    params = {
        "latitude": lat,
        "longitude": lon,
        "current": "temperature_2m,relative_humidity_2m,wind_speed_10m",
        "timezone": "Asia/Kolkata",
    }
    try:
        async with httpx.AsyncClient(timeout=cfg.http.timeout_seconds) as client:
            resp = await client.get(base_url, params=params)
            resp.raise_for_status()
            data = resp.json()
    except httpx.HTTPError as exc:
        raise IMDUnavailableError(f"Open-Meteo request failed: {exc}") from exc

    current = data.get("current", {})
    temp_raw = current.get("temperature_2m")
    if temp_raw is None:
        raise IMDUnavailableError("Open-Meteo response missing 'temperature_2m'")

    hum_raw = current.get("relative_humidity_2m")
    wind_raw = current.get("wind_speed_10m")
    return CurrentWeather(
        location=location_name,
        station_id=None,
        observed_at_ist=datetime.now(IST).strftime("%Y-%m-%d %H:%M IST"),
        temp_c=float(temp_raw),
        humidity_pct=int(hum_raw) if hum_raw is not None else None,
        wind_kmph=float(wind_raw) if wind_raw is not None else None,
        condition="IMD data unavailable, showing Open-Meteo data",
        source="Open-Meteo (IMD fallback)",
        source_url="https://open-meteo.com",
        is_fallback=True,
    )


async def fetch_open_meteo_forecast(lat: float, lon: float, location_name: str) -> WeatherForecast:
    """Fetch 5-day forecast from Open-Meteo as a clearly labelled fallback."""
    from mausam_agent.tools.imd.models import IMDUnavailableError

    cfg = get_app_config()
    sources = get_sources_config()
    base_url = (
        sources.get("fallback", {})
        .get("open_meteo", {})
        .get("url", "https://api.open-meteo.com/v1/forecast")
    )
    params = {
        "latitude": lat,
        "longitude": lon,
        "daily": "temperature_2m_max,temperature_2m_min",
        "forecast_days": 5,
        "timezone": "Asia/Kolkata",
    }
    try:
        async with httpx.AsyncClient(timeout=cfg.http.timeout_seconds) as client:
            resp = await client.get(base_url, params=params)
            resp.raise_for_status()
            data = resp.json()
    except httpx.HTTPError as exc:
        raise IMDUnavailableError(f"Open-Meteo forecast request failed: {exc}") from exc

    daily = data.get("daily", {})
    dates = daily.get("time", [])
    mins = daily.get("temperature_2m_min", [])
    maxs = daily.get("temperature_2m_max", [])
    days = [
        ForecastDay(
            date=d,
            min_c=mins[i] if i < len(mins) else None,
            max_c=maxs[i] if i < len(maxs) else None,
            condition="Open-Meteo fallback forecast",
        )
        for i, d in enumerate(dates)
    ]
    return WeatherForecast(
        location=location_name,
        station_id=None,
        issued_at_ist=datetime.now(IST).strftime("%Y-%m-%d %H:%M IST"),
        days=days,
        source="Open-Meteo (IMD fallback)",
        source_url="https://open-meteo.com",
        is_fallback=True,
    )
