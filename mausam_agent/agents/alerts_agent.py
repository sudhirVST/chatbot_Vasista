"""Alerts and Warnings Agent."""

from __future__ import annotations

from google.adk.agents import LlmAgent

from mausam_agent.agents import fast_gen_config, load_prompt
from mausam_agent.config import get_app_config
from mausam_agent.tools.weather_tools import imd_warnings_cap_feed


def build_alerts_agent() -> LlmAgent:
    cfg = get_app_config()
    return LlmAgent(
        name="alerts_agent",
        model=cfg.models.fast,
        description="Fetches active IMD weather alerts and warnings.",
        instruction=load_prompt("alerts_agent"),
        generate_content_config=fast_gen_config(temperature=0.0),
        tools=[imd_warnings_cap_feed],
        output_key="alerts_result",
    )
