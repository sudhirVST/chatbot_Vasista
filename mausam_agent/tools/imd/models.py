"""Pydantic models and exceptions for IMD weather data."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field


class IMDSchemaError(Exception):
    """Raised when an IMD response does not match the expected schema."""


class IMDUnavailableError(Exception):
    """Raised when IMD endpoints are unreachable or return an error."""


class CurrentWeather(BaseModel):
    location: str
    station_id: str | None = None
    observed_at_ist: str
    temp_c: float
    min_c: float | None = None
    max_c: float | None = None
    humidity_pct: int | None = None
    wind_kmph: float | None = None
    condition: str | None = None
    source: str = "IMD"
    source_url: str = "https://mausam.imd.gov.in"
    is_fallback: bool = False


class ForecastDay(BaseModel):
    date: str
    min_c: float | None = None
    max_c: float | None = None
    condition: str
    rain_prob_pct: int | None = None


class WeatherForecast(BaseModel):
    location: str
    station_id: str | None = None
    issued_at_ist: str
    days: list[ForecastDay] = Field(default_factory=list)
    source: str = "IMD"
    source_url: str = "https://mausam.imd.gov.in"
    is_fallback: bool = False


class WeatherAlert(BaseModel):
    alert_id: str
    type: str
    color_code: Literal["Green", "Yellow", "Orange", "Red"]
    severity: Literal["None", "Watch", "Alert", "Warning"]
    area: str
    valid_from_ist: str
    valid_to_ist: str
    issued_at_ist: str
    text: str
    source_url: str = "https://mausam.imd.gov.in"


class AlertsResponse(BaseModel):
    area: str
    checked_at_ist: str
    alerts: list[WeatherAlert] = Field(default_factory=list)
    source: str = "IMD"
    source_url: str = "https://mausam.imd.gov.in"
