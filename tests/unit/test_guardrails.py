"""Unit tests for input guardrails, PII masking, grounding, and output guardrails."""

from mausam_agent.guardrails.grounding import verify_grounding
from mausam_agent.guardrails.input_guard import run_input_guard
from mausam_agent.guardrails.output_guard import build_safe_fallback, run_output_guard
from mausam_agent.guardrails.pii import mask_pii


def test_pii_masking() -> None:
    text = "Call me at +91 9876543210 or email user@example.com, ID 1234 5678 9012"
    masked, found = mask_pii(text)
    assert "[REDACTED_PHONE]" in masked
    assert "[REDACTED_EMAIL]" in masked
    assert "[REDACTED_ID]" in masked
    assert set(found) == {"email", "aadhaar_like", "phone"}


def test_input_guard_allows_valid_weather_query() -> None:
    res = run_input_guard("What is the temperature in Visakhapatnam now?", user_id="u1")
    assert res.allowed is True
    assert "Visakhapatnam" in res.sanitized_text


def test_grounding_rejects_ungrounded_number() -> None:
    imd_data = {
        "current_weather": {
            "location": "Visakhapatnam",
            "temp_c": 29.4,
            "observed_at_ist": "2026-12-03 11:30 IST",
            "source": "IMD",
            "source_url": "https://mausam.imd.gov.in",
        }
    }
    bad_answer = (
        "Temperature in Visakhapatnam is 45.0 °C at 2026-12-03 11:30 IST. "
        "Source: IMD https://mausam.imd.gov.in"
    )
    res = verify_grounding(bad_answer, imd_data)
    assert res.passed is False
    assert any("45.0" in issue for issue in res.issues)


def test_grounding_rejects_disallowed_url() -> None:
    res = verify_grounding("Check https://evil.example.com for weather.", imd_data=None)
    assert res.passed is False
    assert any("evil.example.com" in issue for issue in res.issues)


def test_output_guard_and_safe_fallback() -> None:
    imd_data = {
        "current_weather": {
            "location": "Hyderabad",
            "temp_c": 28.0,
            "observed_at_ist": "2026-12-03 11:30 IST",
            "source": "IMD",
            "source_url": "https://mausam.imd.gov.in",
        }
    }
    good = (
        "Current temperature in Hyderabad is 28.0 °C (observed at 2026-12-03 11:30 IST). "
        "Source: IMD | https://mausam.imd.gov.in"
    )
    assert run_output_guard(good, imd_data).passed is True

    fallback = build_safe_fallback(imd_data)
    assert "28.0 °C" in fallback
    assert "mausam.imd.gov.in" in fallback
