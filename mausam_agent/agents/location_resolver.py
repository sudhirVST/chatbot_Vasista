"""Location Resolver Agent."""

from __future__ import annotations

from google.adk.agents import LlmAgent

from mausam_agent.agents import load_prompt
from mausam_agent.config import get_app_config
from mausam_agent.tools.location_lookup import location_lookup


def build_location_resolver_agent() -> LlmAgent:
    cfg = get_app_config()
    return LlmAgent(
        name="location_resolver",
        model=cfg.models.fast,
        description="Resolves Indian cities, districts, and subdivisions to IMD station IDs.",
        instruction=load_prompt("location_resolver"),
        tools=[location_lookup],
        output_key="resolved_location",
    )
