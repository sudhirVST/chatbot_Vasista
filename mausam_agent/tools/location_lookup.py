"""Location lookup tool using bundled Indian gazetteer + rapidfuzz."""

from __future__ import annotations

import csv
from functools import lru_cache
from pathlib import Path
from typing import Any

from pydantic import BaseModel
from rapidfuzz import fuzz, process

from mausam_agent.config import get_app_config

GAZETTEER_PATH = Path(__file__).resolve().parent.parent / "data" / "gazetteer.csv"


class LocationMatch(BaseModel):
    canonical_name: str
    district: str
    state: str
    subdivision: str
    station_id: str
    lat: float
    lon: float
    confidence: float
    is_confident: bool


@lru_cache(maxsize=1)
def _load_gazetteer() -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    if not GAZETTEER_PATH.exists():
        return rows
    with GAZETTEER_PATH.open("r", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for row in reader:
            aliases = [a.strip() for a in row.get("aliases", "").split("|") if a.strip()]
            rows.append(
                {
                    "canonical_name": row["canonical_name"].strip(),
                    "aliases": aliases,
                    "district": row["district"].strip(),
                    "state": row["state"].strip(),
                    "subdivision": row["subdivision"].strip(),
                    "station_id": row["station_id"].strip(),
                    "lat": float(row["lat"]),
                    "lon": float(row["lon"]),
                }
            )
    return rows


@lru_cache(maxsize=1)
def _build_choices() -> tuple[dict[str, dict[str, Any]], list[str]]:
    """Build the name→row lookup dict and sorted key list once; reuse forever."""
    rows = _load_gazetteer()
    choices: dict[str, dict[str, Any]] = {}
    for row in rows:
        choices[row["canonical_name"].lower()] = row
        for alias in row["aliases"]:
            choices[alias.lower()] = row
    return choices, list(choices.keys())


def location_lookup(query: str) -> dict[str, Any]:
    """Resolve an Indian city, district, or subdivision name to IMD identifiers."""
    threshold = get_app_config().guardrails.location_confidence_threshold
    choices, choice_keys = _build_choices()
    if not choices or not query.strip():
        return {"found": False, "confidence": 0.0, "message": "Empty or unavailable gazetteer."}

    q_lower = query.strip().lower()
    if q_lower in choices:
        row = choices[q_lower]
        return {
            "found": True,
            **LocationMatch(
                canonical_name=row["canonical_name"],
                district=row["district"],
                state=row["state"],
                subdivision=row["subdivision"],
                station_id=row["station_id"],
                lat=row["lat"],
                lon=row["lon"],
                confidence=100.0,
                is_confident=True,
            ).model_dump(),
        }

    best = process.extractOne(q_lower, choice_keys, scorer=fuzz.WRatio)
    if best is None:
        return {"found": False, "confidence": 0.0, "message": f"Could not resolve '{query}'."}

    matched_key, score, _ = best
    row = choices[matched_key]
    is_confident = float(score) >= threshold
    return {
        "found": is_confident,
        **LocationMatch(
            canonical_name=row["canonical_name"],
            district=row["district"],
            state=row["state"],
            subdivision=row["subdivision"],
            station_id=row["station_id"],
            lat=row["lat"],
            lon=row["lon"],
            confidence=round(float(score), 1),
            is_confident=is_confident,
        ).model_dump(),
    }
