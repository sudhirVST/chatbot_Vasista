"""Phase 1 scaffold tests."""

from fastapi.testclient import TestClient

from mausam_agent.api.server import app
from mausam_agent.config import get_app_config, get_sources_config


def test_config_loads() -> None:
    cfg = get_app_config()
    assert cfg.models.fast
    assert cfg.models.strong
    assert cfg.guardrails.max_input_length == 500
    sources = get_sources_config()
    assert "imd" in sources
    assert "fallback" in sources


def test_health_endpoint() -> None:
    client = TestClient(app)
    resp = client.get("/health")
    assert resp.status_code == 200
    data = resp.json()
    assert data["status"] == "ok"
    assert "fast_model" in data
