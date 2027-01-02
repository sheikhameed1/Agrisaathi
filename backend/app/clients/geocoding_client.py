"""Geoapify forward geocoding for user-requested place-distance lookups."""

import logging
import math
from typing import Any

import httpx

from app.core.exceptions import ExternalServiceError
from app.services.up_districts import normalize_up_district

logger = logging.getLogger("agrisaathi.geocoding")


class GeoapifyGeocodingClient:
    def __init__(self, api_key: str, timeout_seconds: float = 8.0) -> None:
        self.api_key = api_key.strip()
        self.timeout_seconds = timeout_seconds

    async def search_place(self, place_name: str, district: str) -> dict[str, Any] | None:
        if not self.api_key:
            raise ExternalServiceError("Place lookup is not configured.")

        params = {
            "text": f"{place_name}, {district}, India",
            "filter": "countrycode:in",
            "limit": 1,
            "format": "json",
            "apiKey": self.api_key,
        }
        try:
            async with httpx.AsyncClient(timeout=self.timeout_seconds) as client:
                response = await client.get(
                    "https://api.geoapify.com/v1/geocode/search",
                    params=params,
                )
                response.raise_for_status()
                payload = response.json()
        except (httpx.HTTPError, ValueError) as exc:
            logger.warning("Geoapify place lookup failed (%s)", type(exc).__name__)
            raise ExternalServiceError("Place lookup is temporarily unavailable.") from exc

        if not isinstance(payload, dict):
            raise ExternalServiceError("Place lookup returned an invalid response.")
        results = payload.get("results", [])
        if not isinstance(results, list) or not results:
            return None

        result = results[0]
        try:
            lat = float(result["lat"])
            lon = float(result["lon"])
        except (KeyError, TypeError, ValueError) as exc:
            logger.warning("Geoapify returned an invalid place result")
            raise ExternalServiceError("Place lookup returned invalid coordinates.") from exc

        if not (math.isfinite(lat) and math.isfinite(lon) and -90 <= lat <= 90 and -180 <= lon <= 180):
            raise ExternalServiceError("Place lookup returned invalid coordinates.")

        return {
            "lat": lat,
            "lon": lon,
            "formatted": str(result.get("formatted") or place_name),
        }

    async def get_road_route(
        self,
        start_lat: float,
        start_lon: float,
        end_lat: float,
        end_lon: float,
    ) -> dict[str, Any] | None:
        """Fetch driving road distance (km) and duration (min) via Geoapify Routing."""
        if not self.api_key:
            return None

        params = {
            "waypoints": f"{start_lat},{start_lon}|{end_lat},{end_lon}",
            "mode": "drive",
            "apiKey": self.api_key,
        }
        try:
            async with httpx.AsyncClient(timeout=self.timeout_seconds) as client:
                response = await client.get(
                    "https://api.geoapify.com/v1/routing",
                    params=params,
                )
                response.raise_for_status()
                payload = response.json()
        except (httpx.HTTPError, ValueError) as exc:
            logger.warning("Geoapify routing failed (%s); falling back to straight-line", type(exc).__name__)
            return None

        features = payload.get("features") if isinstance(payload, dict) else None
        if not isinstance(features, list) or not features:
            return None

        props = features[0].get("properties") if isinstance(features[0], dict) else None
        if not isinstance(props, dict):
            return None

        try:
            distance_m = float(props["distance"])
            time_s = float(props["time"])
        except (KeyError, TypeError, ValueError):
            return None

        if not (math.isfinite(distance_m) and math.isfinite(time_s) and distance_m >= 0 and time_s >= 0):
            return None

        return {
            "distance_km": round(distance_m / 1000.0, 1),
            "duration_min": max(1, round(time_s / 60.0)) if distance_m > 0 else 0,
        }


async def search_place_nominatim(
    place_name: str,
    district: str = "",
    *,
    bias_lat: float | None = None,
    bias_lon: float | None = None,
    timeout_seconds: float = 8.0,
) -> dict[str, Any] | None:
    """Free OpenStreetMap Nominatim geocoding fallback (no API key required)."""
    query = f"{place_name}, {district}, India" if district else f"{place_name}, India"
    headers = {"User-Agent": "Agrisaathi/1.0 (agricultural-assistant)"}

    async def _query(extra_params: dict[str, Any]) -> list[Any] | None:
        params: dict[str, Any] = {
            "q": query,
            "format": "json",
            "limit": 1,
            "countrycodes": "in",
            **extra_params,
        }
        try:
            async with httpx.AsyncClient(timeout=timeout_seconds) as client:
                response = await client.get(
                    "https://nominatim.openstreetmap.org/search",
                    params=params,
                    headers=headers,
                )
                response.raise_for_status()
                data = response.json()
                return data if isinstance(data, list) and data else None
        except (httpx.HTTPError, ValueError) as exc:
            logger.warning("Nominatim place lookup failed (%s)", type(exc).__name__)
            raise ExternalServiceError("Place lookup is temporarily unavailable.") from exc

    results: list[Any] | None = None
    if bias_lat is not None and bias_lon is not None:
        for delta in (0.15, 0.45):
            results = await _query(
                {
                    "viewbox": f"{bias_lon - delta},{bias_lat + delta},{bias_lon + delta},{bias_lat - delta}",
                    "bounded": 1,
                }
            )
            if results:
                break

    if not results:
        results = await _query({})

    if not results:
        return None

    result = results[0]
    try:
        lat = float(result["lat"])
        lon = float(result["lon"])
    except (KeyError, TypeError, ValueError) as exc:
        raise ExternalServiceError("Place lookup returned invalid coordinates.") from exc

    if not (math.isfinite(lat) and math.isfinite(lon) and -90 <= lat <= 90 and -180 <= lon <= 180):
        raise ExternalServiceError("Place lookup returned invalid coordinates.")

    return {
        "lat": lat,
        "lon": lon,
        "formatted": str(result.get("display_name") or place_name),
    }


async def get_osrm_road_route(
    start_lat: float,
    start_lon: float,
    end_lat: float,
    end_lon: float,
    *,
    timeout_seconds: float = 8.0,
) -> dict[str, Any] | None:
    """Free OSRM driving route fallback (no API key required)."""
    url = f"https://router.project-osrm.org/route/v1/driving/{start_lon},{start_lat};{end_lon},{end_lat}"
    headers = {"User-Agent": "Agrisaathi/1.0 (agricultural-assistant)"}
    try:
        async with httpx.AsyncClient(timeout=timeout_seconds) as client:
            response = await client.get(url, params={"overview": "false"}, headers=headers)
            response.raise_for_status()
            payload = response.json()
    except (httpx.HTTPError, ValueError) as exc:
        logger.warning("OSRM routing failed (%s); falling back to straight-line", type(exc).__name__)
        return None

    routes = payload.get("routes") if isinstance(payload, dict) else None
    if not isinstance(routes, list) or not routes:
        return None

    route = routes[0]
    try:
        distance_m = float(route["distance"])
        time_s = float(route["time"] if "time" in route else route["duration"])
    except (KeyError, TypeError, ValueError):
        return None

    if not (math.isfinite(distance_m) and math.isfinite(time_s) and distance_m >= 0 and time_s >= 0):
        return None

    return {
        "distance_km": round(distance_m / 1000.0, 1),
        "duration_min": max(1, round(time_s / 60.0)) if distance_m > 0 else 0,
    }


async def reverse_geocode_location(
    lat: float,
    lon: float,
    *,
    geoapify_api_key: str = "",
    timeout_seconds: float = 8.0,
) -> dict[str, Any]:
    """Resolve coordinates to UP district, state, and human-readable locality label."""
    if geoapify_api_key.strip():
        try:
            async with httpx.AsyncClient(timeout=timeout_seconds) as client:
                resp = await client.get(
                    "https://api.geoapify.com/v1/geocode/reverse",
                    params={
                        "lat": lat,
                        "lon": lon,
                        "format": "json",
                        "apiKey": geoapify_api_key.strip(),
                    },
                )
                resp.raise_for_status()
                payload = resp.json()
            results = payload.get("results") if isinstance(payload, dict) else None
            if isinstance(results, list) and results:
                r = results[0]
                raw_district = r.get("county") or r.get("state_district") or r.get("city")
                district = normalize_up_district(str(raw_district) if raw_district else None) or (
                    str(raw_district).strip() if raw_district else None
                )
                state = str(r.get("state") or "Uttar Pradesh").strip()
                label = str(r.get("formatted") or "").strip() or None
                return {"district": district, "state": state, "location_label": label}
        except (httpx.HTTPError, ValueError) as exc:
            logger.warning("Geoapify reverse geocode failed (%s); falling back to Nominatim", type(exc).__name__)

    headers = {"User-Agent": "Agrisaathi/1.0 (agricultural-assistant)"}
    try:
        async with httpx.AsyncClient(timeout=timeout_seconds) as client:
            resp = await client.get(
                "https://nominatim.openstreetmap.org/reverse",
                params={"lat": lat, "lon": lon, "format": "json", "addressdetails": 1},
                headers=headers,
            )
            resp.raise_for_status()
            payload = resp.json()
    except (httpx.HTTPError, ValueError) as exc:
        logger.warning("Nominatim reverse geocode failed (%s)", type(exc).__name__)
        return {"district": None, "state": "Uttar Pradesh", "location_label": None}

    addr = payload.get("address") if isinstance(payload, dict) else None
    addr = addr if isinstance(addr, dict) else {}
    raw_district = (
        addr.get("state_district")
        or addr.get("county")
        or addr.get("city_district")
        or addr.get("city")
    )
    district = normalize_up_district(str(raw_district) if raw_district else None) or (
        str(raw_district).strip() if raw_district else None
    )
    state = str(addr.get("state") or "Uttar Pradesh").strip()
    parts = [
        str(addr.get(k)).strip()
        for k in ("village", "town", "suburb", "city", "state_district", "state")
        if addr.get(k)
    ]
    label = ", ".join(dict.fromkeys(parts)) if parts else (str(payload.get("display_name") or "").strip() or None)
    return {"district": district, "state": state, "location_label": label}


async def search_up_places(
    query: str,
    *,
    geoapify_api_key: str = "",
    limit: int = 5,
    timeout_seconds: float = 8.0,
) -> list[dict[str, Any]]:
    """Search places in Uttar Pradesh (Nominatim fallback when Geoapify is unconfigured)."""
    cleaned = query.strip()
    if not cleaned:
        return []

    search_text = cleaned if "uttar pradesh" in cleaned.lower() else f"{cleaned}, Uttar Pradesh, India"
    if geoapify_api_key.strip():
        try:
            async with httpx.AsyncClient(timeout=timeout_seconds) as client:
                resp = await client.get(
                    "https://api.geoapify.com/v1/geocode/search",
                    params={
                        "text": search_text,
                        "filter": "countrycode:in",
                        "limit": limit,
                        "format": "json",
                        "apiKey": geoapify_api_key.strip(),
                    },
                )
                resp.raise_for_status()
                payload = resp.json()
            results = payload.get("results") if isinstance(payload, dict) else None
            if isinstance(results, list) and results:
                out: list[dict[str, Any]] = []
                for r in results:
                    try:
                        lat = float(r["lat"])
                        lon = float(r["lon"])
                    except (KeyError, TypeError, ValueError):
                        continue
                    raw_d = r.get("county") or r.get("state_district") or r.get("city")
                    district = normalize_up_district(str(raw_d) if raw_d else None) or (
                        str(raw_d).strip() if raw_d else "Kanpur Dehat"
                    )
                    out.append(
                        {
                            "label": str(r.get("formatted") or cleaned),
                            "district": district,
                            "state": str(r.get("state") or "Uttar Pradesh"),
                            "lat": lat,
                            "lon": lon,
                        }
                    )
                if out:
                    return out
        except (httpx.HTTPError, ValueError) as exc:
            logger.warning("Geoapify UP search failed (%s); falling back to Nominatim", type(exc).__name__)

    headers = {"User-Agent": "Agrisaathi/1.0 (agricultural-assistant)"}
    try:
        async with httpx.AsyncClient(timeout=timeout_seconds) as client:
            resp = await client.get(
                "https://nominatim.openstreetmap.org/search",
                params={
                    "q": search_text,
                    "format": "json",
                    "addressdetails": 1,
                    "limit": limit,
                    "countrycodes": "in",
                },
                headers=headers,
            )
            resp.raise_for_status()
            rows = resp.json()
    except (httpx.HTTPError, ValueError) as exc:
        logger.warning("Nominatim UP search failed (%s)", type(exc).__name__)
        return []

    if not isinstance(rows, list):
        return []

    suggestions: list[dict[str, Any]] = []
    for r in rows:
        try:
            lat = float(r["lat"])
            lon = float(r["lon"])
        except (KeyError, TypeError, ValueError):
            continue
        addr = r.get("address") if isinstance(r.get("address"), dict) else {}
        raw_d = addr.get("state_district") or addr.get("county") or addr.get("city")
        district = normalize_up_district(str(raw_d) if raw_d else None) or (
            str(raw_d).strip() if raw_d else "Kanpur Dehat"
        )
        suggestions.append(
            {
                "label": str(r.get("display_name") or cleaned),
                "district": district,
                "state": str(addr.get("state") or "Uttar Pradesh"),
                "lat": lat,
                "lon": lon,
            }
        )
    return suggestions
