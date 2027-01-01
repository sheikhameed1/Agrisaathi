"""CLI sync jobs for scheduled cron/container refresh of market prices & weather.

Usage:
    python -m scripts.sync_external
"""

import asyncio
import logging

import psycopg
from psycopg.rows import dict_row

from app.core.config import get_settings
from app.repositories.domain_repos import MarketRepository, WeatherRepository
from app.services.market_weather_service import MarketWeatherService

logger = logging.getLogger("agrisaathi.sync")


async def sync_all() -> None:
    settings = get_settings()
    async with await psycopg.AsyncConnection.connect(settings.database_url, row_factory=dict_row) as conn:
        svc = MarketWeatherService(MarketRepository(conn), WeatherRepository(conn), settings)
        async with conn.cursor() as cur:
            await cur.execute("SELECT DISTINCT district, lat, lon FROM plots;")
            locations = await cur.fetchall()
        if not locations:
            locations = [{"district": settings.default_district, "lat": settings.default_lat, "lon": settings.default_lon}]

        for loc in locations:
            district = loc["district"]
            try:
                wx = await svc.get_weather(
                    district=district,
                    lat=float(loc["lat"]),
                    lon=float(loc["lon"]),
                    refresh=True,
                )
                logger.info("Weather synced for %s (available=%s)", district, wx["rules"]["weather_available"])
            except Exception as exc:
                logger.error("Weather sync failed for %s (%s)", district, type(exc).__name__)

        if settings.data_gov_api_key:
            for district in {loc["district"] for loc in locations}:
                try:
                    prices = await svc.get_prices(district=district, refresh=True)
                    logger.info("Market prices synced for %s (rows=%d)", district, len(prices))
                except Exception as exc:
                    logger.error("Market price sync failed for %s (%s)", district, type(exc).__name__)
        else:
            logger.warning("DATA_GOV_API_KEY not set; skipping live AGMARKNET fetch.")
        await conn.commit()


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    asyncio.run(sync_all())
