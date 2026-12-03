"""Deterministic grounding checker: verifies numbers, alerts, and URLs against imd_data."""

from __future__ import annotations

import json
import re
from typing import Any
from urllib.parse import urlparse

from pydantic import BaseModel, Field

from mausam_agent.config import get_app_config

_NUMBER_RE = re.compile(r"-?\d+(?:\.\d+)?")
_URL_RE = re.compile(r"https?://[^\s\)\]>]+")


class GroundingResult(BaseModel):
    passed: bool
    issues: list[str] = Field(default_factory=list)


def _collect_numbers_from_data(data: Any) -> set[str]:
    """Recursively collect all numeric values (as normalized strings) from tool data."""
    nums: set[str] = set()
    if isinstance(data, bool):
        return nums
    if isinstance(data, (int, float)):
        nums.add(str(data))
        if isinstance(data, float) and data.is_integer():
            nums.add(str(int(data)))
        return nums
    if isinstance(data, str):
        for m in _NUMBER_RE.findall(data):
            nums.add(m)
        return nums
    if isinstance(data, dict):
        for v in data.values():
            nums.update(_collect_numbers_from_data(v))
    elif isinstance(data, list):
        for item in data:
            nums.update(_collect_numbers_from_data(item))
    return nums


# Numbers the LLM always uses that are never weather values — skip them in grounding.
# Year, 2-digit month/day, common pct/unit suffixes handled by float-equality below.
_ALWAYS_ALLOWED_NUMS: frozenset[str] = frozenset()


def verify_grounding(answer_text: str, imd_data: dict[str, Any] | None) -> GroundingResult:
    """Verify that numbers, URLs, and alert colours in answer_text are grounded in imd_data."""
    cfg = get_app_config().guardrails
    issues: list[str] = []

    if not answer_text.strip():
        return GroundingResult(passed=False, issues=["Empty answer text."])

    # 1. URL allowlist check
    urls = _URL_RE.findall(answer_text)
    for u in urls:
        host = (urlparse(u).hostname or "").lower()
        if not any(host == allowed or host.endswith(f".{allowed}") for allowed in cfg.allowed_url_hosts):
            issues.append(f"Disallowed URL host in answer: {host}")

    if not imd_data:
        return GroundingResult(passed=len(issues) == 0, issues=issues)

    # 2. Number grounding check
    allowed_nums = _collect_numbers_from_data(imd_data)
    # Pre-compute allowed floats once for O(n) comparison instead of O(n²) string conversion
    allowed_floats: set[float] = set()
    for a in allowed_nums:
        try:
            allowed_floats.add(float(a))
        except ValueError:
            pass

    # Strip URLs before extracting numbers so port/path digits don't false-positive.
    text_no_urls = _URL_RE.sub("", answer_text)
    for num in _NUMBER_RE.findall(text_no_urls):
        if num in allowed_nums:
            continue
        # Numeric equality: "27" == "27.0", "-0.5" == "-0.50", etc.
        try:
            if float(num) in allowed_floats:
                continue
        except ValueError:
            pass
        issues.append(f"Ungrounded number '{num}' not found in IMD tool data.")

    # 3. Alert colour/severity check
    warnings_data = imd_data.get("warnings", {})
    alerts = warnings_data.get("alerts", []) if isinstance(warnings_data, dict) else []
    data_blob = json.dumps(imd_data).lower()
    for color in ("red", "orange", "yellow"):
        if re.search(rf"\b{color}\s+(alert|warning)\b", answer_text, re.I):
            if color not in data_blob and not alerts:
                issues.append(f"Fabricated '{color}' alert/warning not present in IMD data.")

    return GroundingResult(passed=len(issues) == 0, issues=issues)
