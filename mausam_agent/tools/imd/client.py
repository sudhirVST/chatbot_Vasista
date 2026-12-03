"""IMDClient interface and FakeIMDClient for offline testing."""

from __future__ import annotations

from abc import ABC, abstractmethod
from datetime import datetime, timedelta, timezone

from mausam_agent.tools.imd.models import (
    AlertsResponse,
    CurrentWeather,
    ForecastDay,
    WeatherAlert,
    WeatherForecast,
)

_IST = timezone(timedelta(hours=5, minutes=30))


def _now_ist() -> str:
    return datetime.now(_IST).strftime("%Y-%m-%d %H:%M IST")


def _today_ist() -> str:
    return datetime.now(_IST).strftime("%Y-%m-%d")


class IMDClient(ABC):
    """Abstract interface for India Meteorological Department data sources."""

    @abstractmethod
    async def get_current_weather(self, station_id: str, location_name: str) -> CurrentWeather:
        """Fetch current weather for a station."""

    @abstractmethod
    async def get_forecast(self, station_id: str, location_name: str) -> WeatherForecast:
        """Fetch multi-day forecast for a station."""

    @abstractmethod
    async def get_warnings(self, area: str) -> AlertsResponse:
        """Fetch active weather warnings/alerts for an area."""


class FakeIMDClient(IMDClient):
    """Offline fixture-backed IMD client for tests and local development."""

    # Fixed weather values — only the values are fixtures, timestamps are live
    _CURRENT_FIXTURES: dict[str, dict] = {
        "43150": dict(location="Visakhapatnam", station_id="43150", temp_c=29.4, min_c=23.0, max_c=31.2, humidity_pct=74, wind_kmph=14.0, condition="Partly cloudy", source_url="https://mausam.imd.gov.in/api/cityweather_loc.php?id=43150"),
        "43128": dict(location="Hyderabad",      station_id="43128", temp_c=28.0, min_c=18.5, max_c=30.5, humidity_pct=52, wind_kmph=10.0, condition="Clear sky",    source_url="https://mausam.imd.gov.in/api/cityweather_loc.php?id=43128"),
        "42182": dict(location="New Delhi",       station_id="42182", temp_c=22.6, min_c=11.4, max_c=25.8, humidity_pct=58, wind_kmph=8.5,  condition="Shallow fog", source_url="https://mausam.imd.gov.in/api/cityweather_loc.php?id=42182"),
    }

    async def get_current_weather(self, station_id: str, location_name: str) -> CurrentWeather:
        fx = self._CURRENT_FIXTURES.get(station_id)
        if fx:
            return CurrentWeather(
                **fx,
                observed_at_ist=_now_ist(),
                source="IMD",
                is_fallback=False,
            )
        return CurrentWeather(
            location=location_name,
            station_id=station_id,
            observed_at_ist=_now_ist(),
            temp_c=27.0,
            min_c=20.0,
            max_c=31.0,
            humidity_pct=60,
            condition="Mainly clear",
            source="IMD",
            source_url=f"https://mausam.imd.gov.in/api/cityweather_loc.php?id={station_id}",
        )

    async def get_forecast(self, station_id: str, location_name: str) -> WeatherForecast:
        from datetime import timedelta as td

        base = datetime.now(_IST)
        days = [
            ForecastDay(date=(base + td(days=i)).strftime("%Y-%m-%d"), min_c=22.0 + i * 0.5, max_c=31.0 + i * 0.5, condition="Partly cloudy")
            for i in range(3)
        ]
        return WeatherForecast(
            location=location_name,
            station_id=station_id,
            issued_at_ist=_now_ist(),
            days=days,
            source="IMD",
            source_url="https://mausam.imd.gov.in",
        )

    async def get_warnings(self, area: str) -> AlertsResponse:
        key = area.strip().lower()
        alerts: list[WeatherAlert] = []
        if key == "coastal andhra pradesh":
            alerts = [
                WeatherAlert(
                    alert_id=f"IMD-AP-{_today_ist()}-01",
                    type="Heavy Rain",
                    color_code="Orange",
                    severity="Alert",
                    area="Coastal Andhra Pradesh",
                    valid_from_ist=_now_ist(),
                    valid_to_ist=_now_ist(),
                    issued_at_ist=_now_ist(),
                    text="Heavy to very heavy rainfall likely at isolated places over Coastal Andhra Pradesh.",
                    source_url="https://mausam.imd.gov.in/imd_latest/contents/subdivisionwise-warning.php",
                )
            ]
        return AlertsResponse(
            area=area,
            checked_at_ist=_now_ist(),
            alerts=alerts,
            source="IMD",
            source_url="https://mausam.imd.gov.in/imd_latest/contents/subdivisionwise-warning.php",
        )
