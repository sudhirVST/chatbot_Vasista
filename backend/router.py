"""Deterministic fast-path intent router for common OFBiz facility queries."""

import re
from typing import Any

COUNT_FAC_RE = re.compile(
    r"^\s*(?:how many|count|total|number of)\s+(?:all\s+|the\s+)?facilit(y|ies)(?:\s+are\s+there|\s+in\s+(?:the\s+)?system)?\s*\??\s*$",
    re.I,
)
LIST_FAC_RE = re.compile(
    r"\b(list|show|get|display)\b.*?\b(\d+)?\s*\bfacilit(y|ies)\b", re.I
)
FIND_FAC_RE = re.compile(
    r"(?:is\s+facility\s+|find\s+facility\s+|lookup\s+facility\s+|check\s+facility\s+|facility\s+)([A-Za-z0-9_\-\.]+)",
    re.I,
)

COUNT_PTY_RE = re.compile(
    r"^\s*(?:how many|count|total|number of)\s+(?:all\s+|the\s+)?part(y|ies)(?:\s+are\s+there|\s+in\s+(?:the\s+)?system)?\s*\??\s*$",
    re.I,
)
LIST_PTY_RE = re.compile(
    r"\b(list|show|get|display)\b.*?\b(\d+)?\s*\bpart(y|ies)\b", re.I
)
FIND_PTY_RE = re.compile(
    r"(?:is\s+party\s+|find\s+party\s+|lookup\s+party\s+|check\s+party\s+|party\s+)([A-Za-z0-9_\-\.]+)",
    re.I,
)
COUNT_ORD_RE = re.compile(
    r"^\s*(?:how many|count|total|number of)\s+(?:all\s+|the\s+)?orders?(?:\s+are\s+there|\s+in\s+(?:the\s+)?system)?\s*\??\s*$",
    re.I,
)
LIST_ORD_RE = re.compile(
    r"\b(list|show|get|display)\b.*?\b(\d+)?\s*\borders?\b", re.I
)
FIND_ORD_RE = re.compile(
    r"(?:is\s+order\s+|find\s+order\s+|lookup\s+order\s+|check\s+order\s+|order\s+)([A-Za-z0-9_\-\.]+)",
    re.I,
)
NATURAL_CUSTOMER_RE = re.compile(
    r"\b(?:check\s+if|is)\s+([A-Za-z0-9_\-\.]+)\s+(?:is\s+)?(?:registered\s+as\s+a\s+|a\s+)?(?:customer|party|person|company|user)\b",
    re.I,
)
NATURAL_ABOUT_RE = re.compile(
    r"^\s*(?:tell\s+me\s+about|details\s+(?:of|for)|info\s+(?:on|about)|about)\s+([A-Za-z0-9_\-\.]+)\s*\??\s*$",
    re.I,
)


FOLLOWUP_LIST_RE = re.compile(
    r"^\s*(?:list|show|get|display)\s+(?:them|all|(\d+))\s*$", re.I
)


GREETING_RE = re.compile(r"^\s*(hi|hello|hey|good\s+(morning|afternoon|evening))\s*[!?.]*\s*$", re.I)


def route_intent(text: str, last_topic: str | None = None) -> tuple[str, dict[str, Any]] | None:
    """Match common facility and party questions without calling the LLM."""
    if GREETING_RE.match(text):
        return ("greeting", {})
    followup = FOLLOWUP_LIST_RE.match(text)
    if followup and last_topic in ("facilities", "parties", "orders"):
        raw_num = followup.group(1)
        limit = min(max(int(raw_num), 1), 25) if raw_num else 5
        tool = (
            "list_facilities"
            if last_topic == "facilities"
            else "list_parties"
            if last_topic == "parties"
            else "list_orders"
        )
        return (tool, {"limit": limit})
    has_fac_count = bool(COUNT_FAC_RE.search(text))
    has_pty_count = bool(COUNT_PTY_RE.search(text))
    if has_fac_count and has_pty_count:
        return ("count_both", {})
    if has_fac_count:
        return ("count_facilities", {})
    if has_pty_count:
        return ("count_parties", {})
    if COUNT_ORD_RE.search(text):
        return ("count_orders", {})

    list_fac = LIST_FAC_RE.search(text)
    if list_fac:
        raw_num = list_fac.group(2)
        limit = min(max(int(raw_num), 1), 25) if raw_num else 5
        return ("list_facilities", {"limit": limit})

    list_pty = LIST_PTY_RE.search(text)
    if list_pty:
        raw_num = list_pty.group(2)
        limit = min(max(int(raw_num), 1), 25) if raw_num else 5
        return ("list_parties", {"limit": limit})

    list_ord = LIST_ORD_RE.search(text)
    if list_ord:
        raw_num = list_ord.group(2)
        limit = min(max(int(raw_num), 1), 25) if raw_num else 5
        return ("list_orders", {"limit": limit})

    find_fac = FIND_FAC_RE.search(text)
    if find_fac:
        query = find_fac.group(1).strip()
        if query.lower() not in {"found", "there", "list", "count", "all"}:
            return ("find_facility", {"query": query})

    find_pty = FIND_PTY_RE.search(text)
    if find_pty:
        query = find_pty.group(1).strip()
        if query.lower() not in {"found", "there", "list", "count", "all"}:
            return ("find_party", {"query": query})

    find_ord = FIND_ORD_RE.search(text)
    if find_ord:
        query = find_ord.group(1).strip()
        if query.lower() not in {"found", "there", "list", "count", "all"}:
            return ("find_order", {"query": query})

    nat_cust = NATURAL_CUSTOMER_RE.search(text)
    if nat_cust:
        return ("find_party", {"query": nat_cust.group(1).strip()})

    nat_about = NATURAL_ABOUT_RE.match(text)
    if nat_about:
        return ("find_any", {"query": nat_about.group(1).strip()})

    return None
