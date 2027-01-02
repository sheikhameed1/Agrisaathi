"""Uttar Pradesh district list, forward place search, and GPS reverse geocoding endpoints."""

from typing import Any

from fastapi import APIRouter, Depends, Query

from app.clients.geocoding_client import reverse_geocode_location, search_up_places
from app.core.config import Settings, get_settings
from app.services.up_districts import UP_DISTRICTS

router = APIRouter(prefix="/location", tags=["location"])


@router.get("/districts")
async def list_up_districts() -> list[dict[str, Any]]:
    """Return all 75 Uttar Pradesh districts with approximate center coordinates."""
    return [dict(d) for d in UP_DISTRICTS]


@router.get("/search")
async def search_location(
    q: str = Query(min_length=2, max_length=120),
    settings: Settings = Depends(get_settings),
) -> list[dict[str, Any]]:
    """Search towns, villages, or districts across Uttar Pradesh."""
    q_lower = q.strip().lower()
    district_matches = [
        {
            "label": f"{d['name']}, Uttar Pradesh",
            "district": d["name"],
            "state": "Uttar Pradesh",
            "lat": d["lat"],
            "lon": d["lon"],
        }
        for d in UP_DISTRICTS
        if q_lower in d["name"].lower()
    ][:3]

    remote = await search_up_places(q, geoapify_api_key=settings.geoapify_api_key, limit=5)
    seen_labels = {m["label"].lower() for m in district_matches}
    merged = list(district_matches)
    for item in remote:
        if item["label"].lower() not in seen_labels:
            seen_labels.add(item["label"].lower())
            merged.append(item)
    return merged[:6]


@router.get("/reverse")
async def reverse_location(
    lat: float = Query(ge=-90, le=90),
    lon: float = Query(ge=-180, le=180),
    settings: Settings = Depends(get_settings),
) -> dict[str, Any]:
    """Resolve GPS coordinates to UP district, state, and locality label."""
    resolved = await reverse_geocode_location(lat, lon, geoapify_api_key=settings.geoapify_api_key)
    return {
        "lat": lat,
        "lon": lon,
        "district": resolved["district"],
        "state": resolved["state"],
        "location_label": resolved["location_label"],
    }
