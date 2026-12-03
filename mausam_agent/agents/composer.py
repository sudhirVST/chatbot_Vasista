"""Answer Composer Agent."""

from __future__ import annotations

from google.adk.agents import LlmAgent

from mausam_agent.agents import fast_gen_config, load_prompt
from mausam_agent.config import get_app_config


def build_composer_agent() -> LlmAgent:
    cfg = get_app_config()
    return LlmAgent(
        name="answer_composer",
        model=cfg.models.strong,
        description="Composes the final plain-language weather answer strictly from tool data.",
        instruction=load_prompt("composer"),
        generate_content_config=fast_gen_config(temperature=cfg.models.temperature_composer),
        output_key="draft_answer",
    )
