"""ADK Plugin wiring global guardrail callbacks and structured JSON audit logging."""

from __future__ import annotations

import time
from typing import Any

import structlog
from google.adk.plugins.base_plugin import BasePlugin

logger = structlog.get_logger("mausam_agent.audit")


class MausamGuardrailPlugin(BasePlugin):
    """Global ADK plugin for guardrail enforcement and structured audit logging."""

    def __init__(self) -> None:
        super().__init__(name="mausam_guardrail_plugin")
        self._tool_starts: dict[str, float] = {}

    async def before_tool_callback(
        self,
        *,
        tool: Any,
        tool_args: dict[str, Any],
        tool_context: Any,
    ) -> dict[str, Any] | None:
        tool_name = getattr(tool, "name", str(tool))
        self._tool_starts[tool_name] = time.monotonic()
        logger.info("tool_call_start", tool=tool_name)
        return None

    async def after_tool_callback(
        self,
        *,
        tool: Any,
        tool_args: dict[str, Any],
        tool_context: Any,
        result: dict[str, Any],
    ) -> dict[str, Any] | None:
        tool_name = getattr(tool, "name", str(tool))
        start = self._tool_starts.pop(tool_name, None)
        latency_ms = round((time.monotonic() - start) * 1000, 2) if start else 0.0
        logger.info("tool_call_end", tool=tool_name, latency_ms=latency_ms)
        return None
