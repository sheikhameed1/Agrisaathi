"""Small geographic calculations that do not require a spatial database extension."""

from math import asin, cos, radians, sin, sqrt

EARTH_RADIUS_KM = 6371.0088


def great_circle_distance_km(
    start_lat: float,
    start_lon: float,
    end_lat: float,
    end_lon: float,
) -> float:
    lat_delta = radians(end_lat - start_lat)
    lon_delta = radians(end_lon - start_lon)
    start_lat_rad = radians(start_lat)
    end_lat_rad = radians(end_lat)
    haversine = (
        sin(lat_delta / 2) ** 2
        + cos(start_lat_rad) * cos(end_lat_rad) * sin(lon_delta / 2) ** 2
    )
    return 2 * EARTH_RADIUS_KM * asin(sqrt(min(1.0, haversine)))
