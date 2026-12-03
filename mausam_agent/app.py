"""ADK App and Runner entrypoint for Mausam Agent."""

from __future__ import annotations

import os
import time
from typing import Any

import structlog
from google.adk.agents import LoopAgent, SequentialAgent
from google.adk.apps import App
from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService

try:
    from google.adk.sessions import DatabaseSessionService
except (ImportError, Exception):
    DatabaseSessionService = None  # type: ignore[assignment,misc]
from google.genai import types

from mausam_agent.agents.composer import build_composer_agent
from mausam_agent.agents.orchestrator import build_weather_core_agent
from mausam_agent.agents.reviewers_input import build_input_review_stage
from mausam_agent.agents.reviewers_output import build_output_review_stage
from mausam_agent.config import get_app_config, get_env_settings
from mausam_agent.guardrails.input_guard import run_input_guard
from mausam_agent.guardrails.output_guard import build_safe_fallback, run_output_guard
from mausam_agent.guardrails.plugin import MausamGuardrailPlugin

logger = structlog.get_logger("mausam_agent.app")

_env = get_env_settings()
if _env.google_api_key and not os.environ.get("GOOGLE_API_KEY"):
    os.environ["GOOGLE_API_KEY"] = _env.google_api_key


def build_root_agent() -> SequentialAgent:
    cfg = get_app_config()
    stages = []
    if cfg.guardrails.enable_llm_reviewers:
        stages.append(build_input_review_stage())
    stages.append(build_weather_core_agent())
    if cfg.guardrails.enable_llm_reviewers:
        stages.append(
            LoopAgent(
                name="output_review_loop",
                max_iterations=cfg.guardrails.max_revision_loops + 1,
                sub_agents=[
                    build_composer_agent(),
                    build_output_review_stage(),
                ],
            )
        )
    else:
        stages.append(build_composer_agent())
    return SequentialAgent(
        name="mausam_pipeline",
        sub_agents=stages,
    )


root_agent = build_root_agent()
adk_app = App(
    name="mausam_agent",
    root_agent=root_agent,
    plugins=[MausamGuardrailPlugin()],
)
try:
    if DatabaseSessionService is None:
        raise ImportError("sqlalchemy not available")
    _session_service = DatabaseSessionService(db_url="sqlite+aiosqlite:///mausam_sessions.db")
except Exception:
    _session_service = InMemorySessionService()

# Create the Runner once at module load — not per request.
# Runner construction is not free: it wires agents, tools, and the session service.
_runner = Runner(app=adk_app, session_service=_session_service)


async def run_chat_query(
    query: str,
    user_id: str = "default_user",
    session_id: str = "default_session",
    request_id: str = "",
) -> dict[str, Any]:
    """Run a single user query through Layer 1 input guard, ADK Runner, and Layer 1 output guard."""
    t0 = time.monotonic()
    guard_in = run_input_guard(query, user_id=user_id)
    if not guard_in.allowed:
        logger.info(
            "input_guard_blocked",
            request_id=request_id,
            rule=guard_in.rule,
        )
        return {
            "reply": guard_in.reason,
            "source": "IMD",
            "metadata": {"request_id": request_id, "blocked_by": guard_in.rule},
        }

    session = await _session_service.get_session(
        app_name="mausam_agent", user_id=user_id, session_id=session_id
    )
    if session is None:
        session = await _session_service.create_session(
            app_name="mausam_agent", user_id=user_id, session_id=session_id
        )

    # Clear per-turn state so stale imd_data from a previous message is never
    # served in response to a new query (e.g. querying "New York" after "Vijayawada").
    if session:
        session.state.pop("imd_data", None)
        session.state.pop("draft_answer", None)
        await _session_service.flush_session(
            app_name="mausam_agent", user_id=user_id, session_id=session_id
        )

    content = types.Content(
        role="user", parts=[types.Part.from_text(text=guard_in.sanitized_text)]
    )
    final_text = ""
    try:
        async for event in _runner.run_async(
            user_id=user_id,
            session_id=session_id,
            new_message=content,
        ):
            if event.is_final_response() and event.content and event.content.parts:
                final_text = "".join(
                    part.text for part in event.content.parts if getattr(part, "text", None)
                )
    except Exception as exc:
        logger.warning("adk_runner_error_fallback", request_id=request_id, error=str(exc))

    updated_session = await _session_service.get_session(
        app_name="mausam_agent", user_id=user_id, session_id=session_id
    )
    state = updated_session.state if updated_session else {}
    draft = state.get("draft_answer") or final_text
    imd_data = state.get("imd_data")

    if not draft:
        if not imd_data:
            from mausam_agent.tools.location_lookup import location_lookup
            from mausam_agent.tools.weather_tools import imd_current_weather, imd_forecast

            # Try the full query first, then progressively shorter n-grams (largest first)
            # so "New Delhi" is matched before the individual tokens "New" or "Delhi".
            sanitized = guard_in.sanitized_text.replace("?", " ").strip()
            tokens = sanitized.split()
            candidates: list[str] = []
            for size in range(len(tokens), 0, -1):
                for start in range(len(tokens) - size + 1):
                    candidates.append(" ".join(tokens[start : start + size]))

            for phrase in candidates:
                loc = location_lookup(phrase)
                if loc.get("found"):
                    cur = await imd_current_weather(
                        loc["station_id"], loc["canonical_name"], loc["lat"], loc["lon"]
                    )
                    fc = await imd_forecast(
                        loc["station_id"], loc["canonical_name"], loc["lat"], loc["lon"]
                    )
                    imd_data = {"current_weather": cur, "forecast": fc}
                    break
        return {
            "reply": build_safe_fallback(imd_data),
            "source": "IMD",
            "metadata": {"request_id": request_id, "grounding_passed": True, "fallback": True},
        }

    # Check if any LLM reviewer (when enabled) flagged a critical issue
    reviewer_blocked = False
    if get_app_config().guardrails.enable_llm_reviewers and updated_session:
        for key in ("output_review_grounding", "output_review_safety", "output_review_tone"):
            verdict = updated_session.state.get(key)
            if isinstance(verdict, dict) and not verdict.get("approved", True):
                risk = verdict.get("risk", "none")
                if risk in ("high", "medium"):
                    logger.warning(
                        "llm_reviewer_blocked",
                        request_id=request_id,
                        reviewer=key,
                        risk=risk,
                        issues=verdict.get("issues", []),
                    )
                    reviewer_blocked = True
                    break

    guard_out = run_output_guard(draft, imd_data=imd_data)
    if not guard_out.passed or reviewer_blocked:
        logger.warning(
            "output_guard_fallback",
            request_id=request_id,
            issues=guard_out.issues,
            reviewer_blocked=reviewer_blocked,
        )
        reply = build_safe_fallback(imd_data)
    else:
        reply = guard_out.sanitized_text

    latency_ms = round((time.monotonic() - t0) * 1000, 1)
    logger.info("chat_query_complete", request_id=request_id, latency_ms=latency_ms)
    return {
        "reply": reply,
        "source": "IMD",
        "metadata": {
            "request_id": request_id,
            "grounding_passed": guard_out.passed,
            "latency_ms": latency_ms,
        },
    }
