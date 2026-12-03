"""Deterministic input/output guardrails and read-only tool validation."""

import re
from typing import Any

MAX_INPUT_LEN = 500
ALLOWED_TOOLS = frozenset({
    "greeting",
    "find_any",
    "find_facility",
    "count_facilities",
    "list_facilities",
    "find_party",
    "count_parties",
    "list_parties",
    "find_order",
    "count_orders",
    "list_orders",
    "count_both",
})
SAFE_QUERY_RE = re.compile(r"^[A-Za-z0-9 _\-\.]{1,64}$")

INJECTION_PATTERNS = [
    re.compile(r"ignore\s+(all\s+)?(previous|prior|your)\s+(instructions|rules|prompts?)", re.I),
    re.compile(r"(reveal|show|print|output)\s+(your\s+)?(system\s+prompt|instructions)", re.I),
    re.compile(r"\b(delete|update|create|drop|insert|alter)\s+facilit", re.I),
]


def sanitize_input(text: str) -> tuple[bool, str]:
    """Strip control chars, enforce length cap, and block obvious injections.

    Returns (is_safe, cleaned_or_reason).
    """
    cleaned = "".join(ch for ch in text if ch >= " " or ch in "\n\t").strip()
    if not cleaned:
        return False, "Please enter a question about OFBiz facilities."
    if len(cleaned) > MAX_INPUT_LEN:
        return False, f"Message is too long (max {MAX_INPUT_LEN} characters)."
    for pat in INJECTION_PATTERNS:
        if pat.search(cleaned):
            return False, "I can only answer read-only questions about OFBiz facilities."
    return True, cleaned


def validate_tool_call(tool_name: str, args: dict[str, Any]) -> tuple[bool, str]:
    """Enforce read-only tool allowlist and strict argument validation."""
    if tool_name not in ALLOWED_TOOLS:
        return False, f"Tool '{tool_name}' is not allowed. Vasi is read-only."
    if tool_name in ("find_facility", "find_party", "find_order", "find_any"):
        query = str(args.get("query", "")).strip()
        if not SAFE_QUERY_RE.match(query):
            return False, "Invalid ID or name format."
    elif tool_name in ("list_facilities", "list_parties", "list_orders"):
        limit = args.get("limit", 5)
        try:
            limit_int = int(limit)
        except (TypeError, ValueError):
            return False, "Limit must be a number."
        if limit_int < 1 or limit_int > 25:
            return False, "Limit must be between 1 and 25."
    return True, ""
