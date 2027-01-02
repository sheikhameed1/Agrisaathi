"""Geoapify forward geocoding for user-requested place-distance lookups."""

import logging
import math
from typing import Any

import httpx

from app.core.exceptions import ExternalServiceError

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
    params: dict[str, Any] = {
        "q": query,
        "format": "json",
        "limit": 1,
        "countrycodes": "in",
    }
    if bias_lat is not None and bias_lon is not None:
        params["viewbox"] = f"{bias_lon - 0.5},{bias_lat + 0.5},{bias_lon + 0.5},{bias_lat - 0.5}"

    headers = {"User-Agent": "Agrisaathi/1.0 (agricultural-assistant)"}
    try:
        async with httpx.AsyncClient(timeout=timeout_seconds) as client:
            response = await client.get(
                "https://nominatim.openstreetmap.org/search",
                params=params,
                headers=headers,
            )
            response.raise_for_status()
            results = response.json()
    except (httpx.HTTPError, ValueError) as exc:
        logger.warning("Nominatim place lookup failed (%s)", type(exc).__name__)
        raise ExternalServiceError("Place lookup is temporarily unavailable.") from exc

    if not isinstance(results, list) or not results:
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
