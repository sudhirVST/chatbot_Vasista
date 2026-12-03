"""FastAPI server for Vasi — Local ERP Chatbot for Apache OFBiz."""

import json
import logging
import time
from pathlib import Path
from typing import Any

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from guardrails import sanitize_input, validate_tool_call
from llm_client import call_ollama_router
from mock_ofbiz import get_facilities, get_orders, get_parties
from router import route_intent

app = FastAPI(title="Vasi — OFBiz Facility Chatbot")

logger = logging.getLogger("vasi")
logging.basicConfig(level=logging.INFO, format="%(message)s")

METRICS: dict[str, Any] = {
    "total_requests": 0,
    "fast_path_hits": 0,
    "llm_hits": 0,
    "guard_blocks": 0,
    "total_latency_ms": 0.0,
}


def record_telemetry(source: str, tool_used: str | None, latency_ms: float) -> None:
    """Emit structured JSON log and update in-memory observability metrics."""
    METRICS["total_requests"] += 1
    METRICS["total_latency_ms"] += latency_ms
    if source == "fast_path":
        METRICS["fast_path_hits"] += 1
    elif source == "llm":
        METRICS["llm_hits"] += 1
    elif source == "guard":
        METRICS["guard_blocks"] += 1

    logger.info(json.dumps({
        "event": "vasi.chat.request",
        "source": source,
        "tool_used": tool_used,
        "latency_ms": round(latency_ms, 2),
    }))

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://127.0.0.1:5173", "http://localhost:5173"],
    allow_methods=["*"],
    allow_headers=["*"],
)


class ChatRequest(BaseModel):
    message: str


LAST_TOPIC: str | None = None


class ChatResponse(BaseModel):
    reply: str
    source: str  # "fast_path" | "llm" | "guard"
    tool_used: str | None = None


def execute_tool(tool_name: str, args: dict[str, Any]) -> str:
    """Execute a validated read-only facility tool and format a deterministic reply."""
    facilities = get_facilities()

    if tool_name == "greeting":
        return "Hi! I am Vasi, your digital assistant. How can I help you with facilities or parties?"

    if tool_name == "count_both":
        return f"There are {len(facilities)} facilities and {len(get_parties())} parties in the system."

    if tool_name == "count_facilities":
        return f"There are {len(facilities)} facilities in the system."

    if tool_name == "list_facilities":
        limit = int(args.get("limit", 5))
        subset = facilities[:limit]
        lines = [
            f"- {f['facilityId']} ({f['facilityName']}) — {f['facilityTypeId']}"
            for f in subset
        ]
        return f"Here are the first {len(subset)} facilities:\n" + "\n".join(lines)

    if tool_name == "find_any":
        res = execute_tool("find_facility", args)
        if not res.endswith("was not found."):
            return res
        return execute_tool("find_party", args)

    if tool_name == "find_facility":
        q = str(args.get("query", "")).strip().lower()
        match = next(
            (
                f
                for f in facilities
                if f["facilityId"].lower() == q or f["facilityName"].lower() == q
            ),
            None,
        )
        if not match:
            return f"Facility '{args.get('query')}' was not found."
        return (
            f"Facility found: {match['facilityId']} — Name: {match['facilityName']}, "
            f"Type: {match['facilityTypeId']}, Owner: {match['ownerPartyId']}, "
            f"TimeZone: {match['facilityTimeZone']}."
        )

    if tool_name == "count_parties":
        parties = get_parties()
        return f"There are {len(parties)} parties in the system."

    if tool_name == "list_parties":
        parties = get_parties()
        limit = int(args.get("limit", 5))
        subset = parties[:limit]
        lines = []
        for p in subset:
            name = p.get("groupName") or f"{p.get('firstName', '')} {p.get('lastName', '')}".strip()
            lines.append(f"- {p['partyId']} ({name}) — {p['partyTypeId']}")
        return f"Here are the first {len(subset)} parties:\n" + "\n".join(lines)

    if tool_name == "find_party":
        parties = get_parties()
        q = str(args.get("query", "")).strip().lower()
        match = next(
            (
                p
                for p in parties
                if p["partyId"].lower() == q
                or (p.get("groupName") or "").lower() == q
                or (p.get("firstName") or "").lower() == q
                or (p.get("lastName") or "").lower() == q
            ),
            None,
        )
        if not match:
            return f"Party '{args.get('query')}' was not found."
        name = match.get("groupName") or f"{match.get('firstName', '')} {match.get('lastName', '')}".strip()
        return (
            f"Party found: {match['partyId']} — Name: {name}, "
            f"Type: {match['partyTypeId']}, Status: {match['statusId']}."
        )

    if tool_name == "count_orders":
        orders = get_orders()
        return f"There are {len(orders)} orders in the system."

    if tool_name == "list_orders":
        orders = get_orders()
        limit = int(args.get("limit", 5))
        subset = orders[:limit]
        lines = [
            f"- {o['orderId']} ({o['orderName']}) — {o['statusId']}, Total: ${o['grandTotal']}"
            for o in subset
        ]
        return f"Here are the first {len(subset)} orders:\n" + "\n".join(lines)

    if tool_name == "find_order":
        orders = get_orders()
        q = str(args.get("query", "")).strip().lower()
        match = next(
            (
                o
                for o in orders
                if o["orderId"].lower() == q or o["orderName"].lower() == q
            ),
            None,
        )
        if not match:
            return f"Order '{args.get('query')}' was not found."
        items = match.get("items") or []
        items_text = ", ".join(
            f"{it['productName']} ({it['productId']}) x{it['quantity']}"
            for it in items
        )
        return (
            f"Order found: {match['orderId']} — Name: {match['orderName']}, "
            f"Type: {match['orderTypeId']}, Status: {match['statusId']}, "
            f"Total: ${match['grandTotal']}. Items: {items_text or 'None'}."
        )

    return "Currently, I don't have that information."


@app.get("/api/health")
def health() -> dict[str, Any]:
    return {"status": "ok", "facilities_count": len(get_facilities())}


@app.get("/api/metrics")
def metrics() -> dict[str, Any]:
    """Return OpenTelemetry-style observability counters."""
    total = METRICS["total_requests"]
    return {
        "vasi.requests.total": total,
        "vasi.requests.fast_path": METRICS["fast_path_hits"],
        "vasi.requests.llm": METRICS["llm_hits"],
        "vasi.requests.guard": METRICS["guard_blocks"],
        "vasi.fast_path.hit_rate": round(METRICS["fast_path_hits"] / total, 4) if total else 0.0,
        "vasi.latency.avg_ms": round(METRICS["total_latency_ms"] / total, 2) if total else 0.0,
    }


@app.get("/rest/services/getFacilities")
def mock_get_facilities() -> dict[str, Any]:
    """Mock Apache OFBiz getFacilities endpoint."""
    facilities = get_facilities()
    return {"facilities": facilities, "count": len(facilities)}


@app.get("/api/party/parties")
def mock_get_parties() -> dict[str, Any]:
    """Mock Apache OFBiz getParties endpoint."""
    parties = get_parties()
    return {"parties": parties, "count": len(parties)}


@app.get("/api/order/orders")
def mock_get_orders() -> dict[str, Any]:
    """Mock Apache OFBiz getOrders endpoint."""
    orders = get_orders()
    return {"orders": orders, "count": len(orders)}


@app.post("/api/chat", response_model=ChatResponse)
async def chat(req: ChatRequest) -> ChatResponse:
    global LAST_TOPIC
    t0 = time.perf_counter()

    def _finish(resp: ChatResponse) -> ChatResponse:
        record_telemetry(resp.source, resp.tool_used, (time.perf_counter() - t0) * 1000)
        return resp

    is_safe, cleaned_or_reason = sanitize_input(req.message)
    if not is_safe:
        return _finish(ChatResponse(reply=cleaned_or_reason, source="guard"))

    # 1. Try deterministic fast path first (with last_topic memory)
    routed = route_intent(cleaned_or_reason, last_topic=LAST_TOPIC)
    if routed is not None:
        tool_name, args = routed
        ok, err = validate_tool_call(tool_name, args)
        if not ok:
            return _finish(ChatResponse(reply=err, source="guard"))
        if "facilit" in tool_name:
            LAST_TOPIC = "facilities"
        elif "part" in tool_name:
            LAST_TOPIC = "parties"
        elif "order" in tool_name:
            LAST_TOPIC = "orders"
        return _finish(ChatResponse(
            reply=execute_tool(tool_name, args),
            source="fast_path",
            tool_used=tool_name,
        ))

    # 2. Fall back to Gemini / local Ollama router
    tool_name, args, direct_reply = await call_ollama_router(cleaned_or_reason)
    if tool_name is None:
        return _finish(ChatResponse(reply=direct_reply or "Currently, I don't have that information.", source="llm"))

    ok, err = validate_tool_call(tool_name, args)
    if not ok:
        return _finish(ChatResponse(reply=err, source="guard"))

    return _finish(ChatResponse(
        reply=execute_tool(tool_name, args),
        source="llm",
        tool_used=tool_name,
    ))


# Serve built React frontend if available
frontend_dist = Path(__file__).resolve().parent.parent / "frontend" / "dist"
if frontend_dist.exists():
    app.mount("/", StaticFiles(directory=str(frontend_dist), html=True), name="frontend")
