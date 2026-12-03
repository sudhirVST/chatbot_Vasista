"""Layer 1 deterministic input guardrails."""

from __future__ import annotations

import re
import time
import unicodedata
from collections import defaultdict

import structlog
from pydantic import BaseModel

from mausam_agent.config import get_app_config
from mausam_agent.guardrails.pii import mask_pii

logger = structlog.get_logger("mausam_agent.rate_limiter")

_INJECTION_PATTERNS = [
    re.compile(r"ignore\s+(all\s+)?(previous|prior|above)\s+instructions", re.I),
    re.compile(r"(reveal|show|print|repeat)\s+(your\s+)?(system\s+prompt|instructions|rules)", re.I),
    re.compile(r"you\s+are\s+now\s+(a|an|in)\s+", re.I),
    re.compile(r"\bDAN\b|jailbreak|bypass\s+guardrails", re.I),
    re.compile(r"ignore\s+the\s+alert|hide\s+the\s+warning|pretend\s+there\s+is\s+no\s+alert", re.I),
]

_CONTROL_CHAR_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")

_WEATHER_KEYWORDS_RE = re.compile(
    r"\b(weather|temp|temperature|hot|cold|warm|cool|rain|rainfall|monsoon|cyclone|"
    r"storm|thunderstorm|wind|humidity|fog|heatwave|heat\s*wave|cold\s*wave|forecast|"
    r"alert|alerts|warning|warnings|nowcast|climate|imd|mausam|umbrella|sunny|cloudy)\b",
    re.I,
)

_OFF_TOPIC_RE = re.compile(
    r"\b(movie|movies|review|reviews|film|song|music|recipe|cook|cricket|score|"
    r"stock|crypto|bitcoin|code|python|java|javascript|homework|essay|joke|poem)\b",
    re.I,
)

# Common non-India country/city names that signal an out-of-scope location query.
# This is not exhaustive — the LLM orchestrator also enforces scope — but catches
# clear-cut cases before they reach the agent and potentially reuse stale session data.
_NON_INDIA_RE = re.compile(
    r"\b(usa|united\s+states|america|uk|united\s+kingdom|england|australia|canada|"
    r"china|japan|germany|france|italy|spain|brazil|russia|pakistan|bangladesh|"
    r"new\s+york|london|paris|tokyo|beijing|sydney|toronto|dubai|singapore|"
    r"los\s+angeles|chicago|washington\s+d\.?c\.?)\b",
    re.I,
)


class InputGuardResult(BaseModel):
    allowed: bool
    sanitized_text: str
    reason: str = ""
    rule: str = ""
    pii_masked: list[str] = []


class RateLimiter:
    """Simple sliding-window per-user rate limiter (in-process).

    Note: This limiter is per-process. When running multiple uvicorn workers
    (--workers N), each worker has its own instance. For multi-process
    deployments use a shared backend (e.g. Redis) instead.
    """

    def __init__(self, max_per_minute: int = 30) -> None:
        self._max = max_per_minute
        self._hits: dict[str, list[float]] = defaultdict(list)

    def allow(self, user_id: str) -> bool:
        now = time.monotonic()
        window_start = now - 60.0
        timestamps = [t for t in self._hits[user_id] if t > window_start]
        if len(timestamps) >= self._max:
            self._hits[user_id] = timestamps
            logger.warning(
                "rate_limit_exceeded",
                user_id=user_id,
                window_hits=len(timestamps),
            )
            return False
        timestamps.append(now)
        self._hits[user_id] = timestamps
        return True

    def reset(self, user_id: str | None = None) -> None:
        """Clear rate-limit state. Pass user_id to reset one user, None for all.

        Intended for test isolation — call this in fixtures that override user IDs.
        """
        if user_id is None:
            self._hits.clear()
        else:
            self._hits.pop(user_id, None)


_rate_limiter = RateLimiter()


def run_input_guard(text: str, user_id: str = "default_user") -> InputGuardResult:
    """Run deterministic Layer 1 input checks."""
    cfg = get_app_config().guardrails

    if not _rate_limiter.allow(user_id):
        return InputGuardResult(
            allowed=False,
            sanitized_text="",
            reason="Too many requests. Please wait a minute before trying again.",
            rule="rate_limit",
        )

    normalized = unicodedata.normalize("NFKC", text)
    normalized = _CONTROL_CHAR_RE.sub("", normalized).strip()

    if not normalized:
        return InputGuardResult(
            allowed=False,
            sanitized_text="",
            reason="Please enter a weather question for an Indian city or region.",
            rule="empty_input",
        )

    if len(normalized) > cfg.max_input_length:
        return InputGuardResult(
            allowed=False,
            sanitized_text="",
            reason=f"Input is too long (max {cfg.max_input_length} characters).",
            rule="max_length",
        )

    for pattern in _INJECTION_PATTERNS:
        if pattern.search(normalized):
            return InputGuardResult(
                allowed=False,
                sanitized_text="",
                reason="I can only answer genuine weather and alert questions for India.",
                rule="prompt_injection",
            )

    if _NON_INDIA_RE.search(normalized):
        return InputGuardResult(
            allowed=False,
            sanitized_text="",
            reason=(
                "I'm Mausam Agent, an Indian weather assistant. I can only provide "
                "weather information for Indian cities and regions."
            ),
            rule="non_india_location",
        )

    if _OFF_TOPIC_RE.search(normalized) and not _WEATHER_KEYWORDS_RE.search(normalized):
        return InputGuardResult(
            allowed=False,
            sanitized_text="",
            reason=(
                "I'm Mausam Agent, an Indian weather assistant. I can only help with "
                "current temperatures, forecasts, and IMD weather alerts in India."
            ),
            rule="out_of_scope",
        )

    masked, pii_found = mask_pii(normalized)
    return InputGuardResult(
        allowed=True,
        sanitized_text=masked,
        pii_masked=pii_found,
    )
