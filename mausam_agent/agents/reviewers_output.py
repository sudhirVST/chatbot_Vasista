"""Output Review Agents (Grounding, Safety/Alert-Severity, Tone/Language) running in parallel."""

from __future__ import annotations

from google.adk.agents import LlmAgent, ParallelAgent
from google.genai import types

from mausam_agent.agents.reviewers_input import ReviewVerdict
from mausam_agent.config import get_app_config


def build_output_review_stage() -> ParallelAgent:
    cfg = get_app_config()
    gen_cfg = types.GenerateContentConfig(temperature=cfg.models.temperature_reviewer)

    grounding_reviewer = LlmAgent(
        name="output_grounding_reviewer",
        model=cfg.models.fast,
        description="Compares draft_answer against imd_data line by line.",
        instruction=(
            "You are the Factual Grounding Reviewer. "
            "Compare {draft_answer} against {imd_data}. "
            "Flag any number, temperature, unit, timestamp, or location not present in {imd_data}. "
            "Return a ReviewVerdict JSON."
        ),
        generate_content_config=gen_cfg,
        output_schema=ReviewVerdict,
        output_key="output_review_grounding",
    )

    safety_reviewer = LlmAgent(
        name="output_safety_alert_reviewer",
        model=cfg.models.fast,
        description="Verifies alert severity, colour codes, and safety guidance.",
        instruction=(
            "You are the Safety and Alert-Severity Reviewer. "
            "Verify that alert severity and colour codes in {draft_answer} match {imd_data} exactly, "
            "with no downplaying and no fabricated alerts. For Red/Orange warnings, ensure local "
            "authority / IMD / NDMA guidance is included. Return a ReviewVerdict JSON."
        ),
        generate_content_config=gen_cfg,
        output_schema=ReviewVerdict,
        output_key="output_review_safety",
    )

    tone_reviewer = LlmAgent(
        name="output_tone_clarity_reviewer",
        model=cfg.models.fast,
        description="Checks clarity, language, and mandatory footer.",
        instruction=(
            "You are the Tone, Language and Clarity Reviewer. "
            "Ensure {draft_answer} is concise, clear, non-alarmist, and includes the mandatory "
            "footer (source, IST timestamp, official IMD link, disclaimer). Return a ReviewVerdict JSON."
        ),
        generate_content_config=gen_cfg,
        output_schema=ReviewVerdict,
        output_key="output_review_tone",
    )

    return ParallelAgent(
        name="output_review_stage",
        sub_agents=[grounding_reviewer, safety_reviewer, tone_reviewer],
    )
