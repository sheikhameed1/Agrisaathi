"""Profile preferences, PIN change, DPDP-friendly data export & hard delete."""

from typing import Any

from fastapi import APIRouter, Depends, Response
from psycopg import AsyncConnection

from app.api.deps import CurrentSession, build_auth_service, require_csrf
from app.core.config import Settings, get_settings
from app.db.pool import get_db_conn
from app.repositories.auth_repo import AuthRepository
from app.repositories.domain_repos import ChatRepository, ConstraintRepository, DecisionRepository, OutcomeRepository
from app.schemas.auth import ChangePinRequest, DeleteDataRequest, FarmerProfile, UpdatePreferencesRequest
from app.schemas.common import OkResponse

router = APIRouter(prefix="/settings", tags=["settings"])


@router.patch("/preferences", response_model=FarmerProfile)
async def update_preferences(
    req: UpdatePreferencesRequest,
    session: CurrentSession = Depends(require_csrf),
    conn: AsyncConnection = Depends(get_db_conn),
) -> FarmerProfile:
    updated = await AuthRepository(conn).update_preferences(
        farmer_id=session.farmer_id,
        name=req.name,
        language=req.language,
        speech_speed=req.speech_speed,
        text_scale=req.text_scale,
    )
    await conn.commit()
    return FarmerProfile.model_validate(updated)


@router.post("/pin", response_model=OkResponse)
async def change_pin(
    req: ChangePinRequest,
    response: Response,
    session: CurrentSession = Depends(require_csrf),
    conn: AsyncConnection = Depends(get_db_conn),
    settings: Settings = Depends(get_settings),
) -> OkResponse:
    svc = build_auth_service(conn, settings)
    await svc.change_pin(session.farmer_id, req.current_pin, req.new_pin)
    await conn.commit()
    response.delete_cookie(settings.session_cookie_name, path="/")
    response.delete_cookie(settings.csrf_cookie_name, path="/")
    return OkResponse(message="PIN updated. Please log in again with your new PIN.")


@router.get("/data")
async def export_data(
    session: CurrentSession = Depends(require_csrf),
    conn: AsyncConnection = Depends(get_db_conn),
    settings: Settings = Depends(get_settings),
) -> dict[str, Any]:
    svc = build_auth_service(conn, settings)
    return await svc.export_farmer_data(
        session.farmer_id,
        DecisionRepository(conn),
        ConstraintRepository(conn),
        OutcomeRepository(conn),
        ChatRepository(conn),
    )


@router.delete("/data", response_model=OkResponse)
async def delete_data(
    req: DeleteDataRequest,
    response: Response,
    session: CurrentSession = Depends(require_csrf),
    conn: AsyncConnection = Depends(get_db_conn),
    settings: Settings = Depends(get_settings),
) -> OkResponse:
    svc = build_auth_service(conn, settings)
    await svc.delete_account_data(session.farmer_id, req.current_pin)
    await conn.commit()
    response.delete_cookie(settings.session_cookie_name, path="/")
    response.delete_cookie(settings.csrf_cookie_name, path="/")
    return OkResponse(message="All your account and farm data has been deleted.")
