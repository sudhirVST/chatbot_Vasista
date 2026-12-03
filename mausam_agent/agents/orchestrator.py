"""Orchestrator / Router Agent."""

from __future__ import annotations

from google.adk.agents import LlmAgent

from mausam_agent.agents import fast_gen_config, load_prompt
from mausam_agent.agents.alerts_agent import build_alerts_agent
from mausam_agent.agents.temperature_agent import build_temperature_agent
from mausam_agent.config import get_app_config
from mausam_agent.tools.location_lookup import location_lookup


def build_weather_core_agent() -> LlmAgent:
    cfg = get_app_config()
    return LlmAgent(
        name="weather_core_orchestrator",
        model=cfg.models.fast,
        description="Routes weather requests to temperature and alerts sub-agents after resolving location.",
        instruction=load_prompt("orchestrator"),
        generate_content_config=fast_gen_config(temperature=0.0),
        tools=[location_lookup],          # location_lookup is now a direct tool — no sub-agent round-trip
        sub_agents=[
            build_temperature_agent(),
            build_alerts_agent(),
        ],
    )
