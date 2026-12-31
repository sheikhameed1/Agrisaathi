"""Tests for live market-price refresh and safe upstream error handling."""

from datetime import date
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest

from app.core.config import Settings
from app.clients.open_meteo_client import slice_hourly_from_kolkata_hour
from app.services.market_weather_service import MarketWeatherService


def _service(api_key: str = "test-key") -> tuple[MarketWeatherService, SimpleNamespace]:
    market_repo = SimpleNamespace(
        get_agmarknet_commodity=AsyncMock(return_value="Paddy(Dhan)(Common)"),
        upsert_prices=AsyncMock(return_value=1),
        list_latest_prices=AsyncMock(
            return_value=[
                {
                    "commodity": "Paddy(Dhan)(Common)",
                    "price_date": date.today(),
                }
            ]
        ),
    )
    service = MarketWeatherService(
        market_repo,
        SimpleNamespace(),
        Settings(data_gov_api_key=api_key),
    )
    service.agmarknet.fetch_prices = AsyncMock(return_value=[{"commodity": "Paddy(Dhan)(Common)"}])
    return service, market_repo


async def test_market_refresh_uses_configured_agmarknet_commodity() -> None:
    service, market_repo = _service()

    prices = await service.get_prices(commodity="paddy", refresh=True)

    service.agmarknet.fetch_prices.assert_awaited_once_with(
        state="Uttar Pradesh",
        district="Kanpur Dehat",
        commodity="Paddy(Dhan)(Common)",
    )
    market_repo.upsert_prices.assert_awaited_once_with([{"commodity": "Paddy(Dhan)(Common)"}])
    assert prices[0]["is_stale"] is False


async def test_market_refresh_does_not_log_upstream_error_details(caplog: pytest.LogCaptureFixture) -> None:
    service, _ = _service()
    service.agmarknet.fetch_prices = AsyncMock(
        side_effect=RuntimeError("request URL contained api-key=secret-test-value")
    )

    await service.get_prices(commodity="potato", refresh=True)

    assert "secret-test-value" not in caplog.text
    assert "RuntimeError" in caplog.text


def test_weather_next_6_hours_starts_at_current_kolkata_hour() -> None:
    hourly_times = [f"2027-01-01T{hour:02d}:00" for hour in range(24)]
    probabilities = list(range(24))
    wind = [float(hour) for hour in range(24)]

    start, probabilities_6, wind_6 = slice_hourly_from_kolkata_hour(
        hourly_times,
        probabilities,
        wind,
        now_hour=15,
    )

    assert start == 15
    assert probabilities_6 == probabilities[15:21]
    assert wind_6 == wind[15:21]
