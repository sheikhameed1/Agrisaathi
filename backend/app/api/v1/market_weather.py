"""Market prices, interactive calculator, MSP info, and weather rule endpoints."""

from decimal import Decimal
from typing import Any
from uuid import UUID

from fastapi import APIRouter, Depends, Query
from psycopg import AsyncConnection

from app.api.deps import CurrentSession, get_current_session
from app.core.config import Settings, get_settings
from app.db.pool import get_db_conn
from app.repositories.domain_repos import MarketRepository, WeatherRepository
from app.repositories.plot_repo import PlotRepository
from app.schemas.market import CalculatorInput, CalculatorResult
from app.services.calculator_service import calculate_sell_or_store
from app.services.market_weather_service import MarketWeatherService

router = APIRouter(tags=["market", "weather"])


@router.get("/prices")
async def get_prices(
    district: str | None = None,
    commodity: str | None = None,
    refresh: bool = False,
    _session: CurrentSession = Depends(get_current_session),
    conn: AsyncConnection = Depends(get_db_conn),
    settings: Settings = Depends(get_settings),
) -> list[dict[str, Any]]:
    svc = MarketWeatherService(MarketRepository(conn), WeatherRepository(conn), settings)
    rows = await svc.get_prices(district=district, commodity=commodity, refresh=refresh)
    if refresh:
        await conn.commit()
    return rows


@router.get("/msp/{crop}")
async def get_msp(
    crop: str,
    _session: CurrentSession = Depends(get_current_session),
    conn: AsyncConnection = Depends(get_db_conn),
) -> dict[str, Any]:
    row = await MarketRepository(conn).get_latest_msp(crop.lower())
    return {"msp": row}


@router.post("/calculator/sell-store", response_model=CalculatorResult)
async def run_calculator(
    req: CalculatorInput,
    _session: CurrentSession = Depends(get_current_session),
    conn: AsyncConnection = Depends(get_db_conn),
    settings: Settings = Depends(get_settings),
) -> CalculatorResult:
    # Fill crop defaults from DB if caller didn't customize costs
    cfg = await PlotRepository(conn).get_crop_config(req.crop)
    if cfg and req.crop != "potato":
        req.eligible_private_cold_storage = False
    return calculate_sell_or_store(
        req,
        store_advantage_pct=Decimal(str(settings.store_advantage_pct)),
        confidence="medium",
    )


@router.get("/weather")
async def get_weather(
    plot_id: UUID | None = None,
    district: str | None = None,
    refresh: bool = Query(default=False),
    session: CurrentSession = Depends(get_current_session),
    conn: AsyncConnection = Depends(get_db_conn),
    settings: Settings = Depends(get_settings),
) -> dict[str, Any]:
    target_district = district
    lat: float | None = None
    lon: float | None = None
    location_accuracy = "approximate"
    if plot_id:
        plot = await PlotRepository(conn).get_plot(session.farmer_id, plot_id)
        if plot:
            target_district = plot["district"]
            lat = float(plot["lat"])
            lon = float(plot["lon"])
            location_accuracy = plot.get("location_accuracy", "approximate")
    svc = MarketWeatherService(MarketRepository(conn), WeatherRepository(conn), settings)
    result = await svc.get_weather(district=target_district, lat=lat, lon=lon, refresh=refresh)
    await conn.commit()
    result["location_accuracy"] = location_accuracy
    return result
