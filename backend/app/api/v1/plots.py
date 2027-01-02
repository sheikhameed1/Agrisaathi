"""Plots, crop configs, constraints, and undo endpoints."""

from datetime import datetime, timedelta, timezone
from decimal import Decimal
from typing import Any
from uuid import UUID

from fastapi import APIRouter, Depends, status
from psycopg import AsyncConnection

from app.api.deps import CurrentSession, get_current_session, require_csrf
from app.clients.geocoding_client import reverse_geocode_location
from app.core.config import Settings, get_settings
from app.core.exceptions import NotFoundError
from app.db.pool import get_db_conn
from app.repositories.domain_repos import ConstraintRepository, DecisionRepository
from app.repositories.plot_repo import PlotRepository
from app.schemas.common import OkResponse
from app.schemas.plot import ConstraintCreateRequest, PlotCreateRequest, PlotUpdateRequest
from app.services.unit_converter import convert_to_hectares
from app.services.up_districts import get_up_district_center, normalize_up_district

router = APIRouter(tags=["plots"])


@router.get("/crops")
async def list_crops(conn: AsyncConnection = Depends(get_db_conn)) -> list[dict[str, Any]]:
    return await PlotRepository(conn).list_crop_configs()


@router.get("/plots")
async def list_plots(
    session: CurrentSession = Depends(get_current_session),
    conn: AsyncConnection = Depends(get_db_conn),
) -> list[dict[str, Any]]:
    return await PlotRepository(conn).list_plots(session.farmer_id)


@router.post("/plots", status_code=status.HTTP_201_CREATED)
async def create_plot(
    req: PlotCreateRequest,
    session: CurrentSession = Depends(require_csrf),
    conn: AsyncConnection = Depends(get_db_conn),
    settings: Settings = Depends(get_settings),
) -> dict[str, Any]:
    repo = PlotRepository(conn)
    count = await repo.count_plots(session.farmer_id)
    area_ha = (
        convert_to_hectares(req.area_value, req.area_unit, req.bigha_to_ha)
        if req.area_value is not None
        else None
    )
    district = normalize_up_district(req.district) or req.district.strip()
    state = req.state.strip() if req.state else "Uttar Pradesh"
    location_label = req.location_label
    accuracy = req.location_accuracy or ("gps" if req.lat is not None else "approximate")

    if req.lat is not None and req.lon is not None:
        lat_val = req.lat
        lon_val = req.lon
        if "district" not in req.model_fields_set and not location_label:
            resolved = await reverse_geocode_location(
                req.lat,
                req.lon,
                geoapify_api_key=settings.geoapify_api_key,
            )
            if resolved.get("district"):
                district = str(resolved["district"])
            if resolved.get("state"):
                state = str(resolved["state"])
            if resolved.get("location_label"):
                location_label = str(resolved["location_label"])
    else:
        center = get_up_district_center(district)
        lat_val, lon_val = center if center else (settings.default_lat, settings.default_lon)

    plot = await repo.create_plot(
        {
            "farmer_id": session.farmer_id,
            "name": req.name.strip(),
            "district": district,
            "state": state,
            "location_label": location_label,
            "lat": Decimal(str(lat_val)),
            "lon": Decimal(str(lon_val)),
            "location_accuracy": accuracy,
            "crop": req.crop,
            "variety": req.variety,
            "sowing_date": req.sowing_date,
            "area_ha": area_ha,
            "local_area_unit": req.area_unit,
            "local_area_value": req.area_value,
            "bigha_to_ha": req.bigha_to_ha if req.area_unit == "bigha" else None,
            "quantity_q": req.quantity_q,
            "irrigation_type": req.irrigation_type,
            "storage_access": req.storage_access,
            "min_acceptable_price_q": req.min_acceptable_price_q,
            "price_later_low_q": req.price_later_low_q,
            "price_later_expected_q": req.price_later_expected_q,
            "price_later_high_q": req.price_later_high_q,
            "cash_needed": req.cash_needed,
            "cash_by": req.cash_by,
            "is_harvested": req.is_harvested,
            "is_selected": count == 0,
        }
    )
    await DecisionRepository(conn).insert_undo_event(
        farmer_id=session.farmer_id,
        entity_type="plot",
        entity_id=plot["id"],
        operation="create",
        previous_state=None,
        expires_at=datetime.now(timezone.utc) + timedelta(seconds=settings.undo_ttl_seconds),
    )
    await conn.commit()
    return plot


@router.get("/plots/{plot_id}")
async def get_plot(
    plot_id: UUID,
    session: CurrentSession = Depends(get_current_session),
    conn: AsyncConnection = Depends(get_db_conn),
) -> dict[str, Any]:
    plot = await PlotRepository(conn).get_plot(session.farmer_id, plot_id)
    if not plot:
        raise NotFoundError("Plot not found.")
    return plot


@router.patch("/plots/{plot_id}")
async def update_plot(
    plot_id: UUID,
    req: PlotUpdateRequest,
    session: CurrentSession = Depends(require_csrf),
    conn: AsyncConnection = Depends(get_db_conn),
    settings: Settings = Depends(get_settings),
) -> dict[str, Any]:
    repo = PlotRepository(conn)
    existing = await repo.get_plot(session.farmer_id, plot_id)
    if not existing:
        raise NotFoundError("Plot not found.")

    updates = req.model_dump(exclude_unset=True)
    merged = {**existing}
    for key in (
        "name", "district", "state", "location_label", "crop", "variety", "sowing_date",
        "quantity_q", "irrigation_type", "storage_access",
        "min_acceptable_price_q", "cash_needed", "cash_by", "is_harvested",
        "price_later_low_q", "price_later_expected_q", "price_later_high_q",
    ):
        if key in updates:
            merged[key] = updates[key]

    if "district" in updates and updates["district"]:
        merged["district"] = normalize_up_district(str(updates["district"])) or str(updates["district"]).strip()

    if "lat" in updates and updates["lat"] is not None:
        merged["lat"] = Decimal(str(updates["lat"]))
    if "lon" in updates and updates["lon"] is not None:
        merged["lon"] = Decimal(str(updates["lon"]))

    if updates.get("lat") is not None and updates.get("lon") is not None:
        merged["location_accuracy"] = updates.get("location_accuracy") or "gps"
        if "district" not in updates:
            resolved = await reverse_geocode_location(
                float(updates["lat"]),
                float(updates["lon"]),
                geoapify_api_key=settings.geoapify_api_key,
            )
            if resolved.get("district"):
                merged["district"] = str(resolved["district"])
            if resolved.get("state"):
                merged["state"] = str(resolved["state"])
            if resolved.get("location_label"):
                merged["location_label"] = str(resolved["location_label"])
    elif "district" in updates and updates.get("lat") is None and updates.get("lon") is None:
        center = get_up_district_center(str(merged["district"]))
        if center:
            merged["lat"] = Decimal(str(center[0]))
            merged["lon"] = Decimal(str(center[1]))
            merged["location_accuracy"] = "approximate"

    area_unit = updates.get("area_unit", existing["local_area_unit"])
    area_val = updates.get("area_value", existing["local_area_value"])
    bigha_factor = updates.get("bigha_to_ha", existing["bigha_to_ha"])
    if "area_value" in updates or "area_unit" in updates or "bigha_to_ha" in updates:
        if area_val is not None:
            merged["area_ha"] = convert_to_hectares(Decimal(str(area_val)), area_unit, bigha_factor)
            merged["local_area_unit"] = area_unit
            merged["local_area_value"] = area_val
            merged["bigha_to_ha"] = bigha_factor if area_unit == "bigha" else None
        elif "area_value" in updates and updates["area_value"] is None:
            merged["area_ha"] = None
            merged["local_area_unit"] = area_unit
            merged["local_area_value"] = None
            merged["bigha_to_ha"] = bigha_factor if area_unit == "bigha" else None

    merged["plot_id"] = plot_id
    updated = await repo.update_plot(merged)
    await DecisionRepository(conn).insert_undo_event(
        farmer_id=session.farmer_id,
        entity_type="plot",
        entity_id=plot_id,
        operation="update",
        previous_state=existing,
        expires_at=datetime.now(timezone.utc) + timedelta(seconds=settings.undo_ttl_seconds),
    )
    await conn.commit()
    return updated  # type: ignore[return-value]


@router.post("/plots/{plot_id}/select")
async def select_plot(
    plot_id: UUID,
    session: CurrentSession = Depends(require_csrf),
    conn: AsyncConnection = Depends(get_db_conn),
) -> dict[str, Any]:
    updated = await PlotRepository(conn).select_plot(session.farmer_id, plot_id)
    if not updated:
        raise NotFoundError("Plot not found.")
    await conn.commit()
    return updated


@router.delete("/plots/{plot_id}", response_model=OkResponse)
async def delete_plot(
    plot_id: UUID,
    session: CurrentSession = Depends(require_csrf),
    conn: AsyncConnection = Depends(get_db_conn),
) -> OkResponse:
    deleted = await PlotRepository(conn).delete_plot(session.farmer_id, plot_id)
    if not deleted:
        raise NotFoundError("Plot not found.")
    await conn.commit()
    return OkResponse(message="Plot deleted.")


@router.get("/constraints")
async def list_constraints(
    plot_id: UUID | None = None,
    session: CurrentSession = Depends(get_current_session),
    conn: AsyncConnection = Depends(get_db_conn),
) -> list[dict[str, Any]]:
    rows = await ConstraintRepository(conn).list_active(session.farmer_id, plot_id)
    await conn.commit()
    return rows


@router.post("/constraints", status_code=status.HTTP_201_CREATED)
async def create_constraint(
    req: ConstraintCreateRequest,
    session: CurrentSession = Depends(require_csrf),
    conn: AsyncConnection = Depends(get_db_conn),
    settings: Settings = Depends(get_settings),
) -> dict[str, Any]:
    row = await ConstraintRepository(conn).create(
        farmer_id=session.farmer_id,
        plot_id=req.plot_id,
        ctype=req.type,
        detail=req.detail,
        expires_on=req.expires_on,
    )
    await DecisionRepository(conn).insert_undo_event(
        farmer_id=session.farmer_id,
        entity_type="constraint",
        entity_id=row["id"],
        operation="create",
        previous_state=None,
        expires_at=datetime.now(timezone.utc) + timedelta(seconds=settings.undo_ttl_seconds),
    )
    await conn.commit()
    return row


@router.delete("/constraints/{constraint_id}", response_model=OkResponse)
async def remove_constraint(
    constraint_id: UUID,
    session: CurrentSession = Depends(require_csrf),
    conn: AsyncConnection = Depends(get_db_conn),
    settings: Settings = Depends(get_settings),
) -> OkResponse:
    repo = ConstraintRepository(conn)
    existing = await repo.get_by_id(session.farmer_id, constraint_id)
    if not existing:
        raise NotFoundError("Constraint not found.")
    await repo.remove(session.farmer_id, constraint_id)
    await DecisionRepository(conn).insert_undo_event(
        farmer_id=session.farmer_id,
        entity_type="constraint",
        entity_id=constraint_id,
        operation="delete",
        previous_state=existing,
        expires_at=datetime.now(timezone.utc) + timedelta(seconds=settings.undo_ttl_seconds),
    )
    await conn.commit()
    return OkResponse(message="Constraint removed.")


@router.post("/undo/last", response_model=OkResponse)
async def undo_last_change(
    session: CurrentSession = Depends(require_csrf),
    conn: AsyncConnection = Depends(get_db_conn),
) -> OkResponse:
    dec_repo = DecisionRepository(conn)
    ev = await dec_repo.get_last_undo_event(session.farmer_id)
    if not ev:
        raise NotFoundError("No recent change available to undo.")

    entity_type = ev["entity_type"]
    op = ev["operation"]
    entity_id = ev["entity_id"]
    prev = ev["previous_state"]

    if entity_type == "constraint":
        c_repo = ConstraintRepository(conn)
        if op == "create":
            await c_repo.remove(session.farmer_id, entity_id)
        elif op == "delete":
            await c_repo.restore(session.farmer_id, entity_id)
    elif entity_type == "plot":
        p_repo = PlotRepository(conn)
        if op == "create":
            await p_repo.delete_plot(session.farmer_id, entity_id)
        elif op == "update" and prev:
            prev["plot_id"] = entity_id
            prev["farmer_id"] = session.farmer_id
            await p_repo.update_plot(prev)

    await dec_repo.mark_undo_used(session.farmer_id, ev["id"])
    await conn.commit()
    return OkResponse(message="Last change undone.", data={"entity_type": entity_type, "operation": op})
