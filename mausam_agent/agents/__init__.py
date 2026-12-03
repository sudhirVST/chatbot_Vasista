"""Agent definitions and prompt loader for Mausam Agent."""

from __future__ import annotations

from pathlib import Path

from google.genai import types

PROMPTS_DIR = Path(__file__).resolve().parent / "prompts"


def load_prompt(name: str) -> str:
    """Load a version-controlled system prompt from agents/prompts/<name>.md."""
    path = PROMPTS_DIR / f"{name}.md"
    if not path.exists():
        raise FileNotFoundError(f"Prompt file not found: {path}")
    return path.read_text(encoding="utf-8").strip()


def fast_gen_config(temperature: float = 0.0) -> types.GenerateContentConfig:
    """Return a GenerateContentConfig for fast agents with thinking disabled.

    Setting thinking_config budget_tokens=0 tells the Gemini 2.5 Flash model to skip
    chain-of-thought reasoning entirely, saving 1–3 seconds per LLM call.
    """
    from mausam_agent.config import get_app_config

    cfg = get_app_config().models
    thinking_cfg: types.ThinkingConfig | None = None
    if cfg.thinking_budget == 0:
        thinking_cfg = types.ThinkingConfig(thinking_budget=0)
    elif cfg.thinking_budget > 0:
        thinking_cfg = types.ThinkingConfig(thinking_budget=cfg.thinking_budget)

    return types.GenerateContentConfig(
        temperature=temperature,
        thinking_config=thinking_cfg,
    )
