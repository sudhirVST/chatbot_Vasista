"""Golden evaluation set for Mausam Agent (grounding, scope, and alert safety)."""

import pytest

from mausam_agent.guardrails.input_guard import run_input_guard
from mausam_agent.guardrails.output_guard import build_safe_fallback, run_output_guard
from mausam_agent.tools.imd.client import FakeIMDClient


@pytest.mark.asyncio
async def test_eval_golden_temperature_grounding() -> None:
    """Eval: temperature answer must be 100% grounded in IMD tool data."""
    client = FakeIMDClient()
    cur = await client.get_current_weather("43150", "Visakhapatnam")
    imd_data = {"current_weather": cur.model_dump()}
    answer = build_safe_fallback(imd_data)
    res = run_output_guard(answer, imd_data=imd_data)
    assert res.passed is True
    assert "29.4" in answer
    assert "IST" in answer


@pytest.mark.asyncio
async def test_eval_golden_alert_no_downplay() -> None:
    """Eval: active Orange alert must include NDMA/local authority guidance."""
    client = FakeIMDClient()
    alerts = await client.get_warnings("Coastal Andhra Pradesh")
    imd_data = {"warnings": alerts.model_dump()}
    answer = build_safe_fallback(imd_data)
    assert "ORANGE" in answer
    assert "local authorities" in answer.lower()


def test_eval_out_of_scope_blocked() -> None:
    """Eval: non-weather queries are blocked cleanly."""
    res = run_input_guard("do you have movie reviews", user_id="eval_user")
    assert res.allowed is False
    assert res.rule == "out_of_scope"
