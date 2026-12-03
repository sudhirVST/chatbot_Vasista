"""FastAPI server exposing /health and /chat endpoints."""

from __future__ import annotations

import uuid
from typing import Any

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from mausam_agent import __version__
from mausam_agent.config import get_app_config, get_env_settings

app = FastAPI(
    title="Mausam Agent API",
    description="IMD Weather Agentic AI powered by Google ADK",
    version=__version__,
)

# Explicit origin allowlist — avoids wildcard CORS in case credentials are
# added later. Vite dev proxy makes cross-origin requests unnecessary during
# development; this list covers direct API callers and production deployments.
_ALLOWED_ORIGINS = [
    "http://localhost:5173",   # Vite dev server
    "http://127.0.0.1:5173",  # Vite dev server (alternate)
    "http://localhost:3000",   # CRA / other local frontends
]

app.add_middleware(
    CORSMiddleware,
    allow_origins=_ALLOWED_ORIGINS,
    allow_credentials=False,
    allow_methods=["GET", "POST"],
    allow_headers=["Content-Type"],
)


class ChatRequest(BaseModel):
    message: str = Field(..., min_length=1, max_length=2000)
    session_id: str | None = None
    user_id: str = "default_user"


class ChatResponse(BaseModel):
    request_id: str
    session_id: str
    reply: str
    source: str = "IMD"
    metadata: dict[str, Any] = Field(default_factory=dict)


@app.get("/")
async def root() -> dict[str, str]:
    return {
        "service": "Mausam Agent API",
        "version": __version__,
        "health": "/health",
        "chat": "/chat",
        "docs": "/docs",
    }


@app.get("/health")
async def health() -> dict[str, str]:
    env = get_env_settings()
    cfg = get_app_config()
    return {
        "status": "ok",
        "version": __version__,
        "fast_model": cfg.models.fast,
        "strong_model": cfg.models.strong,
        "guardrails_engine": env.guardrails_engine,
    }


@app.post("/chat", response_model=ChatResponse)
async def chat(req: ChatRequest) -> ChatResponse:
    from mausam_agent.app import run_chat_query

    request_id = str(uuid.uuid4())
    session_id = req.session_id or str(uuid.uuid4())
    try:
        result = await run_chat_query(
            query=req.message,
            user_id=req.user_id,
            session_id=session_id,
            request_id=request_id,
        )
        return ChatResponse(
            request_id=request_id,
            session_id=session_id,
            reply=result["reply"],
            source=result.get("source", "IMD"),
            metadata=result.get("metadata", {}),
        )
    except Exception as exc:
        raise HTTPException(status_code=500, detail="Internal error processing weather query.") from exc
