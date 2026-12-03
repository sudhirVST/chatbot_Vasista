"""Layer 1 deterministic output guardrails and safe fallback template."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field

from mausam_agent.config import get_app_config
from mausam_agent.guardrails.grounding import verify_grounding
from mausam_agent.guardrails.pii import mask_pii


class OutputGuardResult(BaseModel):
    passed: bool
    sanitized_text: str
    issues: list[str] = Field(default_factory=list)


def run_output_guard(answer_text: str, imd_data: dict[str, Any] | None = None) -> OutputGuardResult:
    """Run deterministic Layer 1 output checks (grounding, PII, length, footer)."""
    cfg = get_app_config().guardrails
    issues: list[str] = []

    masked, pii_found = mask_pii(answer_text)
    if pii_found:
        issues.append(f"PII detected and masked in output: {', '.join(pii_found)}")

    if len(masked) > cfg.max_output_length:
        masked = masked[: cfg.max_output_length].rstrip() + "..."
        issues.append("Output truncated to max_output_length.")

    grounding = verify_grounding(masked, imd_data)
    if not grounding.passed:
        issues.extend(grounding.issues)

    # Check mandatory footer elements with flexible patterns
    lower = masked.lower()
    # Source: accept "imd", "india meteorological", "open-meteo", "open meteo"
    has_source = (
        "imd" in lower
        or "india meteorological" in lower
        or "open-meteo" in lower
        or "open meteo" in lower
    )
    if not has_source:
        issues.append("Missing source attribution (IMD or Open-Meteo fallback).")
    # Timestamp: accept "ist", "utc+5", "utc+05:30", "india standard"
    has_timestamp = (
        "ist" in lower
        or "utc+5" in lower
        or "utc+05:30" in lower
        or "india standard" in lower
    )
    if not has_timestamp:
        issues.append("Missing IST timestamp.")
    # URL: accept imd.gov.in or open-meteo variants
    has_url = "imd.gov.in" in lower or "open-meteo.com" in lower or "open_meteo.com" in lower
    if not has_url:
        issues.append("Missing official source URL.")

    return OutputGuardResult(
        passed=len(issues) == 0,
        sanitized_text=masked,
        issues=issues,
    )


def build_safe_fallback(imd_data: dict[str, Any] | None = None) -> str:
    """Deterministic template fallback when output reviewers or grounding fail."""
    if not imd_data:
        return (
            "Weather data is currently unavailable. Please check the official IMD portal at "
            "https://mausam.imd.gov.in for the latest observations and warnings.\n\n"
            "Source: IMD | https://mausam.imd.gov.in\n"
            "Note: This is informational and not a substitute for official IMD advisories."
        )

    parts: list[str] = []
    warnings = imd_data.get("warnings", {})
    alerts = warnings.get("alerts", []) if isinstance(warnings, dict) else []
    if alerts:
        for a in alerts:
            parts.append(
                f"ACTIVE IMD {a.get('color_code', '').upper()} ALERT ({a.get('type', 'Weather')}): "
                f"{a.get('text', '')} (Valid: {a.get('valid_from_ist', '')} to {a.get('valid_to_ist', '')}). "
                "Follow instructions from local authorities and the official IMD / NDMA channels."
            )

    cur = imd_data.get("current_weather")
    if isinstance(cur, dict) and "temp_c" in cur:
        lines = [
            f"Current weather in {cur.get('location', 'selected location')} "
            f"({cur.get('observed_at_ist', 'N/A IST')}):",
            f"🌡️ Temperature: {cur['temp_c']} °C",
        ]
        if cur.get("condition"):
            lines.append(f"🌤️ Condition: {cur['condition']}")
        if cur.get("max_c") is not None or cur.get("min_c") is not None:
            lines.append(f"🔺/🔻 Max / Min: {cur.get('max_c', 'N/A')} °C / {cur.get('min_c', 'N/A')} °C")
        if cur.get("humidity_pct") is not None:
            lines.append(f"💧 Humidity: {cur['humidity_pct']}%")
        if cur.get("wind_kmph") is not None:
            lines.append(f"💨 Wind: {cur['wind_kmph']} km/h")
        parts.append("\n".join(lines))

    fc = imd_data.get("forecast")
    if isinstance(fc, dict) and fc.get("days"):
        day_lines = [
            f"- {d.get('date')}: {d.get('min_c', 'N/A')}–{d.get('max_c', 'N/A')} °C, {d.get('condition', '')}"
            for d in fc["days"][:5]
        ]
        parts.append(
            f"Forecast for {fc.get('location', 'selected location')} "
            f"(issued {fc.get('issued_at_ist', 'N/A IST')}):\n" + "\n".join(day_lines)
        )

    if not parts:
        parts.append("Please refer to the official IMD portal for detailed weather updates.")

    source = (cur or {}).get("source", "IMD") if isinstance(cur, dict) else "IMD"
    url = (cur or {}).get("source_url", "https://mausam.imd.gov.in") if isinstance(cur, dict) else "https://mausam.imd.gov.in"
    parts.append(
        f"\nSource: {source} | Official link: {url}\n"
        "Note: This is informational and not a substitute for official IMD advisories."
    )
    return "\n".join(parts)
