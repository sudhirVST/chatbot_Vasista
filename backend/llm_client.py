"""Local Ollama client for Qwen3 tool-calling."""

import json
import os
import re
from typing import Any

import httpx

OLLAMA_URL = os.getenv("OLLAMA_URL", "http://127.0.0.1:11434/api/chat")
OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "qwen2.5:1.5b")
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-2.5-flash-lite")

SYSTEM_PROMPT = (
    "You are Vasi, a polite, formal, read-only assistant for Apache OFBiz facilities and parties. "
    "Understand simple, natural-language questions and call the appropriate tool.\n"
    "Examples:\n"
    "- 'how many facilities?' or 'total warehouses' -> call count_facilities()\n"
    "- 'show 5 facilities' or 'list warehouses' -> call list_facilities(limit=5)\n"
    "- 'is Sid a facility?' or 'check FAC_SID' -> call find_facility(query='Sid')\n"
    "- 'how many parties?' or 'total customers' -> call count_parties()\n"
    "- 'list 5 parties' -> call list_parties(limit=5)\n"
    "- 'find party Sid' or 'is Company there?' -> call find_party(query='Sid')\n"
    "If you do not know the answer or the question is outside OFBiz facilities and parties, "
    "do NOT call any tool and reply with: "
    "'Currently, I don't have that information.'"
)

TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "find_facility",
            "description": "Look up a single OFBiz facility by ID or name.",
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {
                        "type": "string",
                        "description": "Facility ID or name to search for.",
                    }
                },
                "required": ["query"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "count_facilities",
            "description": "Count the total number of facilities in OFBiz.",
            "parameters": {"type": "object", "properties": {}},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "list_facilities",
            "description": "List the first N facilities in OFBiz.",
            "parameters": {
                "type": "object",
                "properties": {
                    "limit": {
                        "type": "integer",
                        "description": "Number of facilities to return (1-25).",
                    }
                },
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "find_party",
            "description": "Look up a single OFBiz party by ID or name.",
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {
                        "type": "string",
                        "description": "Party ID or name to search for.",
                    }
                },
                "required": ["query"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "count_parties",
            "description": "Count the total number of parties in OFBiz.",
            "parameters": {"type": "object", "properties": {}},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "list_parties",
            "description": "List the first N parties in OFBiz.",
            "parameters": {
                "type": "object",
                "properties": {
                    "limit": {
                        "type": "integer",
                        "description": "Number of parties to return (1-25).",
                    }
                },
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "find_order",
            "description": "Look up a single OFBiz order by ID or name.",
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {
                        "type": "string",
                        "description": "Order ID or name to search for.",
                    }
                },
                "required": ["query"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "count_orders",
            "description": "Count the total number of orders in OFBiz.",
            "parameters": {"type": "object", "properties": {}},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "list_orders",
            "description": "List the first N orders in OFBiz.",
            "parameters": {
                "type": "object",
                "properties": {
                    "limit": {
                        "type": "integer",
                        "description": "Number of orders to return (1-25).",
                    }
                },
            },
        },
    },
]

THINK_RE = re.compile(r"<think>.*?</think>", re.S)


async def call_gemini_router(user_message: str) -> tuple[str | None, dict[str, Any], str | None]:
    """Ask Gemini to pick a tool or return a polite refusal."""
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{GEMINI_MODEL}:generateContent?key={GEMINI_API_KEY}"
    declarations = [t["function"] for t in TOOLS]
    payload = {
        "systemInstruction": {"parts": [{"text": SYSTEM_PROMPT}]},
        "contents": [{"role": "user", "parts": [{"text": user_message}]}],
        "tools": [{"functionDeclarations": declarations}],
        "generationConfig": {"temperature": 0.1},
    }
    try:
        async with httpx.AsyncClient(timeout=20.0) as client:
            resp = await client.post(url, json=payload)
            resp.raise_for_status()
            data = resp.json()
    except Exception:
        return None, {}, None

    candidates = data.get("candidates") or []
    if not candidates:
        return None, {}, "Currently, I don't have that information."

    parts = candidates[0].get("content", {}).get("parts") or []
    for part in parts:
        fc = part.get("functionCall")
        if fc:
            return fc.get("name"), fc.get("args") or {}, None

    text = "".join(p.get("text", "") for p in parts).strip()
    return None, {}, text or "Currently, I don't have that information."


async def call_ollama_router(user_message: str) -> tuple[str | None, dict[str, Any], str | None]:
    """Route via Gemini if GEMINI_API_KEY is set; fall back to local Ollama if unavailable."""
    if GEMINI_API_KEY:
        tool_name, args, direct_reply = await call_gemini_router(user_message)
        if tool_name is not None or direct_reply is not None:
            return tool_name, args, direct_reply
    payload = {
        "model": OLLAMA_MODEL,
        "stream": False,
        "think": False,
        "options": {"temperature": 0.1},
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": user_message},
        ],
        "tools": TOOLS,
    }
    try:
        async with httpx.AsyncClient(timeout=60.0) as client:
            resp = await client.post(OLLAMA_URL, json=payload)
            resp.raise_for_status()
            data = resp.json()
    except Exception:
        return (
            None,
            {},
            "Currently, I don't have that information.",
        )

    msg = data.get("message", {})
    tool_calls = msg.get("tool_calls") or []
    if tool_calls:
        fn = tool_calls[0].get("function", {})
        name = fn.get("name")
        args = fn.get("arguments") or {}
        if isinstance(args, str):
            try:
                args = json.loads(args)
            except json.JSONDecodeError:
                args = {}
        return name, args, None

    content = THINK_RE.sub("", msg.get("content", "")).strip()
    if not content:
        content = "Currently, I don't have that information."
    return None, {}, content
