"""Live IMD cityweather_loc.php adapter."""

from __future__ import annotations

import re
from datetime import datetime, timedelta, timezone
from typing import Any

import httpx
from tenacity import retry, retry_if_exception_type, stop_after_attempt, wait_exponential

from mausam_agent.config import get_app_config, get_sources_config
from mausam_agent.tools.imd.cache import IMDCache
from mausam_agent.tools.imd.client import IMDClient
from mausam_agent.tools.imd.models import (
    AlertsResponse,
    CurrentWeather,
    ForecastDay,
    IMDSchemaError,
    IMDUnavailableError,
    WeatherAlert,
    WeatherForecast,
)

IST = timezone(timedelta(hours=5, minutes=30))


def _now_ist_str() -> str:
    return datetime.now(IST).strftime("%Y-%m-%d %H:%M IST")


def _extract_float(obj: dict[str, Any], *keys: str) -> float | None:
    for k in keys:
        val = obj.get(k)
        if val not in (None, "", "NA", "-"):
            try:
                return float(val)
            except (TypeError, ValueError):
                continue
    return None


def _extract_int(obj: dict[str, Any], *keys: str) -> int | None:
    val = _extract_float(obj, *keys)
    return int(round(val)) if val is not None else None


def _extract_str(obj: dict[str, Any], *keys: str) -> str | None:
    for k in keys:
        val = obj.get(k)
        if isinstance(val, str) and val.strip() and val.strip().upper() != "NA":
            return val.strip()
    return None


class LiveIMDClient(IMDClient):
    """Concrete IMD client backed by mausam.imd.gov.in public endpoints."""

    def __init__(self, cache: IMDCache | None = None) -> None:
        self._cache = cache or IMDCache()
        self._cfg = get_app_config()
        self._sources = get_sources_config()

    def _cityweather_url(self, station_id: str) -> str:
        base = (
            self._sources.get("imd", {})
            .get("city_weather_api", {})
            .get("url", "https://mausam.imd.gov.in/api/cityweather_loc.php")
        )
        return f"{base}?id={station_id}"

    @retry(
        retry=retry_if_exception_type((httpx.TimeoutException, httpx.TransportError)),
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=0.5, min=0.5, max=3.0),
        reraise=True,
    )
    async def _fetch_json(self, url: str) -> Any:
        headers = {
            "User-Agent": self._cfg.http.user_agent,
            "Accept": "application/json,text/plain,*/*",
        }
        async with httpx.AsyncClient(timeout=self._cfg.http.timeout_seconds) as client:
            resp = await client.get(url, headers=headers)
            if resp.status_code != 200:
                raise IMDUnavailableError(f"IMD returned HTTP {resp.status_code} for {url}")
            try:
                return resp.json()
            except ValueError as exc:
                raise IMDSchemaError(f"Invalid JSON from IMD endpoint {url}") from exc

    async def get_current_weather(self, station_id: str, location_name: str) -> CurrentWeather:
        cached = self._cache.get_current(station_id)
        if cached is not None:
            return cached

        url = self._cityweather_url(station_id)
        try:
            raw = await self._fetch_json(url)
        except httpx.HTTPError as exc:
            raise IMDUnavailableError(f"IMD request failed: {exc}") from exc

        obj: dict[str, Any]
        if isinstance(raw, list):
            if not raw or not isinstance(raw[0], dict):
                raise IMDSchemaError(f"Empty or invalid list from IMD for station {station_id}")
            obj = raw[0]
        elif isinstance(raw, dict):
            obj = raw
        else:
            raise IMDSchemaError(f"Unexpected JSON type from IMD for station {station_id}")

        temp_c = _extract_float(obj, "Temp", "temp", "Current_Temp", "curr_temp", "Max_Temp")
        min_c = _extract_float(obj, "Min_Temp", "min_temp", "Min")
        max_c = _extract_float(obj, "Max_Temp", "max_temp", "Max")
        if temp_c is None:
            raise IMDSchemaError(f"Missing temperature field in IMD response for {station_id}")

        observed_at = _extract_str(obj, "Date_Time", "Last_Updated", "date") or _now_ist_str()
        if "IST" not in observed_at:
            observed_at = f"{observed_at} IST"

        weather = CurrentWeather(
            location=location_name,
            station_id=station_id,
            observed_at_ist=observed_at,
            temp_c=temp_c,
            min_c=min_c,
            max_c=max_c,
            humidity_pct=_extract_int(obj, "Humidity", "humidity", "RH", "Relative_Humidity"),
            wind_kmph=_extract_float(obj, "Wind_Speed", "wind_speed"),
            condition=_extract_str(obj, "Weather", "weather", "Todays_Forecast", "condition"),
            source="IMD",
            source_url=url,
            is_fallback=False,
        )
        self._cache.set_current(station_id, weather)
        return weather

    async def get_forecast(self, station_id: str, location_name: str) -> WeatherForecast:
        cached = self._cache.get_forecast(station_id)
        if cached is not None:
            return cached

        url = self._cityweather_url(station_id)
        try:
            raw = await self._fetch_json(url)
        except httpx.HTTPError as exc:
            raise IMDUnavailableError(f"IMD forecast request failed: {exc}") from exc

        obj = raw[0] if isinstance(raw, list) and raw else raw
        if not isinstance(obj, dict):
            raise IMDSchemaError(f"Unexpected forecast JSON for station {station_id}")

        days: list[ForecastDay] = []
        for idx in range(1, 8):
            cond = _extract_str(obj, f"Day{idx}_Forecast", f"day{idx}_forecast")
            d_min = _extract_float(obj, f"Day{idx}_Min", f"day{idx}_min")
            d_max = _extract_float(obj, f"Day{idx}_Max", f"day{idx}_max")
            if cond or d_min is not None or d_max is not None:
                days.append(
                    ForecastDay(
                        date=f"Day +{idx}",
                        min_c=d_min,
                        max_c=d_max,
                        condition=cond or "Forecast available",
                    )
                )

        if not days:
            todays = _extract_str(obj, "Todays_Forecast", "Weather")
            if todays:
                days.append(
                    ForecastDay(
                        date=datetime.now(IST).strftime("%Y-%m-%d"),
                        min_c=_extract_float(obj, "Min_Temp", "min_temp"),
                        max_c=_extract_float(obj, "Max_Temp", "max_temp"),
                        condition=todays,
                    )
                )

        forecast = WeatherForecast(
            location=location_name,
            station_id=station_id,
            issued_at_ist=_now_ist_str(),
            days=days,
            source="IMD",
            source_url=url,
            is_fallback=False,
        )
        self._cache.set_forecast(station_id, forecast)
        return forecast

    # Colour-code keywords IMD uses in HTML warning pages
    _COLOR_RE = re.compile(
        r"\b(Red|Orange|Yellow|Green)\s+(?:Alert|Warning|Watch)\b", re.I
    )
    _ALERT_TYPE_RE = re.compile(
        r"\b(Heavy\s+Rain(?:fall)?|Cyclone|Thunderstorm|Heatwave|Heat\s+Wave|"
        r"Cold\s+Wave|Fog|Strong\s+Wind|Storm|Flood)\b",
        re.I,
    )

    async def get_warnings(self, area: str) -> AlertsResponse:
        cached = self._cache.get_warnings(area)
        if cached is not None:
            return cached

        warnings_url = (
            self._sources.get("imd", {})
            .get("warnings_portal", {})
            .get("url", "https://mausam.imd.gov.in/imd_latest/contents/subdivisionwise-warning.php")
        )
        alerts: list[WeatherAlert] = []
        try:
            async with httpx.AsyncClient(timeout=self._cfg.http.timeout_seconds) as client:
                resp = await client.get(
                    warnings_url,
                    headers={"User-Agent": self._cfg.http.user_agent},
                    follow_redirects=True,
                )
            if resp.status_code == 200:
                html = resp.text
                area_lower = area.strip().lower()
                # Scan paragraphs / table rows that mention this area
                for segment in re.split(r"<(?:tr|p|div|td)[^>]*>", html, flags=re.I):
                    clean = re.sub(r"<[^>]+>", "", segment).strip()
                    if area_lower not in clean.lower():
                        continue
                    color_m = self._COLOR_RE.search(clean)
                    if not color_m:
                        continue
                    raw_color = color_m.group(1).capitalize()
                    # Map to Literal values
                    color_map = {"Red": "Red", "Orange": "Orange", "Yellow": "Yellow", "Green": "Green"}
                    color_code = color_map.get(raw_color, "Yellow")
                    severity_map = {"Red": "Warning", "Orange": "Alert", "Yellow": "Watch", "Green": "None"}
                    severity = severity_map[color_code]
                    type_m = self._ALERT_TYPE_RE.search(clean)
                    alert_type = type_m.group(0).strip() if type_m else "Weather Warning"
                    # Truncate segment text to a reasonable length
                    text = " ".join(clean.split())[:400]
                    alerts.append(
                        WeatherAlert(
                            alert_id=f"IMD-{area[:6].upper().replace(' ', '')}-{_now_ist_str()[:10]}",
                            type=alert_type,
                            color_code=color_code,  # type: ignore[arg-type]
                            severity=severity,  # type: ignore[arg-type]
                            area=area,
                            valid_from_ist=_now_ist_str(),
                            valid_to_ist=_now_ist_str(),
                            issued_at_ist=_now_ist_str(),
                            text=text,
                            source_url=warnings_url,
                        )
                    )
        except (httpx.HTTPError, Exception):
            # Network/parse failure → return empty rather than crash
            pass

        resp_obj = AlertsResponse(
            area=area,
            checked_at_ist=_now_ist_str(),
            alerts=alerts,
            source="IMD",
            source_url=warnings_url,
        )
        self._cache.set_warnings(area, resp_obj)
        return resp_obj
