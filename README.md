# Mausam Agent (IMD Weather Agentic AI)

A conversational **agentic AI** that answers questions about **current temperature, forecasts, and weather alerts/warnings in India**, using the **India Meteorological Department (IMD)** as the primary authoritative source. Built with **Google Agent Development Kit (ADK)**, **FastAPI**, and layered **deterministic + multi-agent guardrails**.

## Architecture

```
User -> React UI (:5173) -> Vite Proxy (/api) -> FastAPI (:8000) -> ADK Runner (MausamGuardrailPlugin)
  INPUT:  Deterministic guard (length, PII, injection, rate limit) -> [Scope/Intent Reviewer || Safety/Injection Reviewer]
  CORE:   Orchestrator -> Location Resolver -> [Temperature Agent || Alerts Agent] -> Answer Composer
  TOOLS:  imd_current_weather, imd_forecast, imd_warnings_cap_feed, location_lookup, open_meteo_fallback (+TTL cache)
  OUTPUT: Deterministic grounding guard -> [Grounding Reviewer || Safety/Alert Reviewer || Tone Reviewer] -> Safe fallback
```

## Quick Start

### 1. Set up environment

```powershell
cd C:\Users\HP\Documents\chatbot

# Copy and fill in your Google Gemini API key
Copy-Item .env.example .env
# Edit .env and set: GOOGLE_API_KEY=<your_key>
```

### 2. Install Python dependencies

```powershell
# Create virtual environment (skip if .venv already exists)
python -m venv .venv

# Install app + dev extras + SQLite session support
.\.venv\Scripts\pip.exe install -e ".[dev]"
.\.venv\Scripts\pip.exe install "google-adk[db]" aiosqlite
```

> **Note:** `google-adk[db]` installs `sqlalchemy` which is required for persistent SQLite session storage. Without it the app falls back to in-memory sessions automatically, but the install is recommended.

### 3. Install frontend dependencies

```powershell
cd C:\Users\HP\Documents\chatbot\frontend
npm install
```

---

## Running the Servers

Both servers must run **simultaneously** in separate terminal windows.

### Terminal 1 — Backend API (FastAPI + Uvicorn)

```powershell
cd C:\Users\HP\Documents\chatbot
.\.venv\Scripts\uvicorn.exe mausam_agent.api.server:app --reload --host 127.0.0.1 --port 8000
```

| Endpoint | URL |
|---|---|
| API Base | `http://127.0.0.1:8000` |
| Health Check | `http://127.0.0.1:8000/health` |
| Swagger Docs | `http://127.0.0.1:8000/docs` |
| Chat | `POST http://127.0.0.1:8000/chat` |

### Terminal 2 — Frontend UI (React + Vite)

```powershell
cd C:\Users\HP\Documents\chatbot\frontend
npm.cmd run dev
```

- **Open in browser:** `http://localhost:5173`
- The Vite dev server proxies all `/api/*` requests to `http://127.0.0.1:8000`, avoiding browser CORS/Private Network Access restrictions.

### Terminal 3 — ADK Dev UI (Optional)

```powershell
cd C:\Users\HP\Documents\chatbot
.\.venv\Scripts\adk.exe web mausam_agent
```

---

## Testing

```powershell
cd C:\Users\HP\Documents\chatbot
.\.venv\Scripts\pytest.exe
```

Run with coverage:

```powershell
.\.venv\Scripts\pytest.exe --cov=mausam_agent --cov-report=term-missing
```

---

## Troubleshooting

| Symptom | Cause | Fix |
|---|---|---|
| `NetworkError when attempting to fetch resource` | Browser CORS / Private Network Access block | Use `npm.cmd run dev` (Vite proxy is configured); do **not** open `index.html` directly |
| `JSON.parse: unexpected character` | FastAPI returned a 500 HTML error page | Check backend terminal for errors; most likely `sqlalchemy` missing — run `pip install google-adk[db] aiosqlite` and restart uvicorn |
| `ModuleNotFoundError: No module named 'sqlalchemy'` | `google-adk[db]` extra not installed | `.\.venv\Scripts\pip.exe install "google-adk[db]" aiosqlite` |
| `API Offline` badge in UI | Backend not running or wrong port | Start uvicorn on port 8000; check `http://127.0.0.1:8000/health` |
| ADK session errors | SQLite DB file locked | Delete `mausam_sessions.db` in the project root and restart |

---

## Open-Source Dependencies & Licences

- `google-adk` (Apache-2.0)
- `fastapi` (MIT)
- `uvicorn` (BSD-3-Clause)
- `httpx` (BSD-3-Clause)
- `tenacity` (Apache-2.0)
- `cachetools` (MIT)
- `pydantic` / `pydantic-settings` (MIT)
- `rapidfuzz` (MIT)
- `structlog` (Apache-2.0 / MIT)
- `sqlalchemy` / `aiosqlite` (MIT)
