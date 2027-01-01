"""Market price & weather snapshot services with DB fallback and freshness rules."""

import logging
from datetime import date
from typing import Any

from app.clients.agmarknet_client import AgmarknetClient
from app.clients.open_meteo_client import OpenMeteoClient
from app.core.config import Settings
from app.core.time import today_ist
from app.repositories.domain_repos import MarketRepository, WeatherRepository
from app.services.field_rules_service import evaluate_field_rules, is_price_stale, is_weather_stale

logger = logging.getLogger("agrisaathi.services.market_weather")


class MarketWeatherService:
    def __init__(
        self,
        market_repo: MarketRepository,
        weather_repo: WeatherRepository,
        settings: Settings,
    ) -> None:
        self.market_repo = market_repo
        self.weather_repo = weather_repo
        self.settings = settings
        self.agmarknet = AgmarknetClient(
            api_key=settings.data_gov_api_key,
            resource_id=settings.data_gov_resource_id,
            timeout_seconds=settings.data_gov_timeout_seconds,
        )
        self.open_meteo = OpenMeteoClient(
            base_url=settings.open_meteo_base_url,
            timeout_seconds=settings.open_meteo_timeout_seconds,
        )

    async def get_prices(
        self,
        *,
        district: str | None = None,
        commodity: str | None = None,
        refresh: bool = False,
    ) -> list[dict[str, Any]]:
        target_district = district or self.settings.default_district
        if refresh and self.settings.data_gov_api_key.strip():
            try:
                api_commodity = (
                    await self.market_repo.get_agmarknet_commodity(commodity)
                    if commodity
                    else None
                )
                live = await self.agmarknet.fetch_prices(
                    state=self.settings.default_state,
                    district=target_district,
                    commodity=api_commodity or commodity,
                )
                if live:
                    await self.market_repo.upsert_prices(live)
            except Exception as exc:
                logger.warning(
                    "AGMARKNET refresh failed (%s); serving saved DB copy",
                    type(exc).__name__,
                )

        rows = await self.market_repo.list_latest_prices(district=target_district, commodity=commodity)
        today = today_ist()
        return [
            {**r, "is_stale": is_price_stale(r["price_date"], self.settings.price_stale_days, today)}
            for r in rows
        ]

    async def get_weather(
        self,
        *,
        district: str | None = None,
        lat: float | None = None,
        lon: float | None = None,
        refresh: bool = False,
    ) -> dict[str, Any]:
        target_district = district or self.settings.default_district
        row = await self.weather_repo.get_latest(target_district, lat=lat, lon=lon)
        needs_refresh = refresh or (row is None) or is_weather_stale(
            row["fetched_at"], self.settings.weather_stale_hours
        )
        if needs_refresh:
            try:
                live = await self.open_meteo.fetch_forecast(
                    lat=lat if lat is not None else self.settings.default_lat,
                    lon=lon if lon is not None else self.settings.default_lon,
                    district=target_district,
                )
                row = await self.weather_repo.insert_snapshot(live)
            except Exception as exc:
                logger.warning(
                    "Open-Meteo fetch failed (%s); serving saved snapshot if any",
                    type(exc).__name__,
                )

        rules = evaluate_field_rules(weather_row=row, settings=self.settings)
        return {
            "snapshot": row,
            "rules": {
                "weather_available": rules.weather_available,
                "is_stale": rules.is_stale,
                "irrigation_action": rules.irrigation_action,
                "irrigation_reason_hi": rules.irrigation_reason_hi,
                "irrigation_reason_en": rules.irrigation_reason_en,
                "spray_action": rules.spray_action,
                "spray_reason_hi": rules.spray_reason_hi,
                "spray_reason_en": rules.spray_reason_en,
            },
        }
