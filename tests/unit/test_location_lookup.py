"""Phase 3 tests for location_lookup and core agent construction."""

from mausam_agent.agents.orchestrator import build_weather_core_agent
from mausam_agent.tools.location_lookup import location_lookup


def test_location_lookup_exact_and_alias() -> None:
    res = location_lookup("Visakhapatnam")
    assert res["found"] is True
    assert res["station_id"] == "43150"
    assert res["confidence"] == 100.0

    alias_res = location_lookup("Vizag")
    assert alias_res["found"] is True
    assert alias_res["canonical_name"] == "Visakhapatnam"


def test_location_lookup_fuzzy() -> None:
    res = location_lookup("Hyderabd")
    assert res["found"] is True
    assert res["canonical_name"] == "Hyderabad"


def test_location_lookup_unknown() -> None:
    res = location_lookup("Atlantis")
    assert res["found"] is False
    assert res["is_confident"] is False


def test_build_weather_core_agent() -> None:
    agent = build_weather_core_agent()
    assert agent.name == "weather_core_orchestrator"
    # location_resolver was collapsed into the orchestrator as a direct tool (Opt 1 latency fix),
    # so there are now 2 sub-agents: temperature_agent and alerts_agent.
    assert len(agent.sub_agents) == 2
    assert any(t.__name__ == "location_lookup" for t in agent.tools)
