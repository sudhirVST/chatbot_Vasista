"""Temperature and Forecast Agent."""

from __future__ import annotations

from google.adk.agents import LlmAgent

from mausam_agent.agents import fast_gen_config, load_prompt
from mausam_agent.config import get_app_config
from mausam_agent.tools.weather_tools import imd_current_and_forecast, imd_current_weather, imd_forecast


def build_temperature_agent() -> LlmAgent:
    cfg = get_app_config()
    return LlmAgent(
        name="temperature_agent",
        model=cfg.models.fast,
        description="Fetches current temperature and forecast from IMD (with Open-Meteo fallback).",
        instruction=load_prompt("temperature_agent"),
        generate_content_config=fast_gen_config(temperature=0.0),
        # imd_current_and_forecast runs both fetches concurrently — prefer it over calling
        # imd_current_weather and imd_forecast separately to save one Gemini round-trip.
        tools=[imd_current_and_forecast, imd_current_weather, imd_forecast],
        output_key="temperature_result",
    )
