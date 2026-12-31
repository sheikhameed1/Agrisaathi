"""Open-Meteo weather client (non-government source, clearly labelled)."""

from datetime import datetime, timezone
from zoneinfo import ZoneInfo
from decimal import Decimal
from typing import Any

import httpx


def slice_hourly_from_kolkata_hour(
    hourly_times: list[str],
    probability: list[int],
    wind: list[float],
    *,
    now_hour: int,
) -> tuple[int, list[int], list[float]]:
    start = 0
    if hourly_times:
        try:
            first_hour = datetime.fromisoformat(hourly_times[0].replace("Z", "+00:00")).hour
        except (TypeError, ValueError):
            first_hour = 0
        start = max(0, now_hour - first_hour)
    end_24 = min(len(probability), start + 24)
    end_6 = min(len(probability), start + 6)
    return start, probability[start:end_6], wind[start:min(len(wind), start + 6)]


class OpenMeteoClient:
    def __init__(
        self,
        base_url: str = "https://api.open-meteo.com/v1/forecast",
        timeout_seconds: float = 12.0,
    ) -> None:
        self.base_url = base_url
        self.timeout_seconds = timeout_seconds

    async def fetch_forecast(self, *, lat: float, lon: float, district: str) -> dict[str, Any]:
        """Fetch hourly & daily forecast and compute 6h / 24h metrics for field rules."""
        params = {
            "latitude": lat,
            "longitude": lon,
            "hourly": "precipitation,precipitation_probability,wind_speed_10m,temperature_2m",
            "daily": "temperature_2m_max,temperature_2m_min,precipitation_sum,precipitation_probability_max",
            "forecast_days": 3,
            "timezone": "Asia/Kolkata",
        }
        async with httpx.AsyncClient(timeout=self.timeout_seconds) as client:
            resp = await client.get(self.base_url, params=params)
            resp.raise_for_status()
            data = resp.json()

        hourly = data.get("hourly", {})
        daily = data.get("daily", {})

        hourly_times = hourly.get("time", [])
        kolkata_hour = datetime.now(ZoneInfo("Asia/Kolkata")).hour
        start, prob_6, wind_6 = slice_hourly_from_kolkata_hour(
            hourly_times,
            [int(x or 0) for x in hourly.get("precipitation_probability", [])],
            [float(x or 0) for x in hourly.get("wind_speed_10m", [])],
            now_hour=kolkata_hour,
        )
        precip_24 = [float(x or 0) for x in hourly.get("precipitation", [])[start:start + 24]]
        prob_24 = [int(x or 0) for x in hourly.get("precipitation_probability", [])[start:start + 24]]

        daily_rows = []
        dates = daily.get("time", [])
        tmax = daily.get("temperature_2m_max", [])
        tmin = daily.get("temperature_2m_min", [])
        psum = daily.get("precipitation_sum", [])
        pprob = daily.get("precipitation_probability_max", [])
        for i, d_str in enumerate(dates):
            daily_rows.append(
                {
                    "date": d_str,
                    "temp_max_c": tmax[i] if i < len(tmax) else None,
                    "temp_min_c": tmin[i] if i < len(tmin) else None,
                    "rain_mm": psum[i] if i < len(psum) else 0,
                    "rain_prob": pprob[i] if i < len(pprob) else 0,
                }
            )

        return {
            "district": district,
            "lat": Decimal(str(lat)),
            "lon": Decimal(str(lon)),
            "forecast": {
                "daily": daily_rows,
                "hourly_next_12": {
                    "time": hourly.get("time", [])[:12],
                    "precipitation": hourly.get("precipitation", [])[:12],
                    "precipitation_probability": hourly.get("precipitation_probability", [])[:12],
                    "wind_speed_10m": hourly.get("wind_speed_10m", [])[:12],
                    "temperature_2m": hourly.get("temperature_2m", [])[:12],
                },
            },
            "rain_24h_mm": Decimal(str(round(sum(precip_24), 2))),
            "rain_prob_24h": max(prob_24) if prob_24 else 0,
            "rain_prob_6h": max(prob_6) if prob_6 else 0,
            "wind_max_6h_kmh": Decimal(str(round(max(wind_6) if wind_6 else 0.0, 2))),
            "temp_min_c": Decimal(str(tmin[0])) if tmin and tmin[0] is not None else None,
            "temp_max_c": Decimal(str(tmax[0])) if tmax and tmax[0] is not None else None,
            "source": "Open-Meteo (non-government)",
            "data_time": datetime.now(timezone.utc),
            "is_demo": False,
        }
