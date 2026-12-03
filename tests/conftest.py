"""Shared pytest fixtures for Mausam Agent test suite."""

from __future__ import annotations

import pytest

from mausam_agent.config import clear_config_caches
from mausam_agent.guardrails.input_guard import _rate_limiter
from mausam_agent.tools.location_lookup import _build_choices, _load_gazetteer
from mausam_agent.tools.weather_tools import _shared_cache


@pytest.fixture(autouse=True)
def reset_singletons():
    """Reset all lru_cache'd singletons before every test.

    This prevents stale config (e.g. cached USE_FAKE_IMD=False when a test
    sets it to True), a dirty rate-limiter state, and a polluted IMD cache
    from leaking between tests.
    """
    # Clear config caches so env-var overrides take effect
    clear_config_caches()
    # Clear location lookup caches (depends on config threshold)
    _load_gazetteer.cache_clear()
    _build_choices.cache_clear()
    # Clear shared IMD cache so cached responses don't bleed between tests
    _shared_cache.cache_clear()
    # Reset rate limiter so rate-limit tests don't affect each other
    _rate_limiter.reset()
    yield
    # Also clear after so a failed test doesn't dirty the next
    clear_config_caches()
    _shared_cache.cache_clear()
    _rate_limiter.reset()
