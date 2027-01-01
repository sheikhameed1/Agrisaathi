"""Decision cards, responses, history, follow-up alerts, outcomes, schemes, reminders, advisories."""

from typing import Any
from datetime import date
from uuid import UUID

from fastapi import APIRouter, Depends, status
from psycopg import AsyncConnection

from app.api.deps import (
    CurrentSession,
    build_decision_service,
    get_current_session,
    require_csrf,
)
from app.core.config import Settings, get_settings
from app.core.exceptions import NotFoundError
from app.core.time import today_ist
from app.db.pool import get_db_conn
from app.repositories.domain_repos import ConstraintRepository, DecisionRepository, KnowledgeRepository, MarketRepository, OutcomeRepository
from app.schemas.decision import (
    CardResponseRequest,
    OutcomeCreateRequest,
    ReminderCreateRequest,
    ReminderUpdateRequest,
)

router = APIRouter(tags=["decisions"])


@router.get("/recommendations")
async def get_today_recommendation(
    plot_id: UUID | None = None,
    fresh: bool = False,
    session: CurrentSession = Depends(get_current_session),
    conn: AsyncConnection = Depends(get_db_conn),
    settings: Settings = Depends(get_settings),
) -> dict[str, Any]:
    svc = build_decision_service(conn, settings)
    target_plot = await svc._resolve_plot(session.farmer_id, plot_id)
    if not fresh:
        latest = await DecisionRepository(conn).get_latest(session.farmer_id, target_plot["id"])
        if latest:
            window_end = latest.get("window_end")
            unexpired = not window_end or date.fromisoformat(str(window_end)) >= today_ist()
            plot_unchanged = (
                not target_plot.get("updated_at")
                or latest["created_at"] >= target_plot["updated_at"]
            )
            snapshot = latest.get("inputs_snapshot") or {}
            same_plot = snapshot.get("plot_id") == str(target_plot["id"])
            if unexpired and plot_unchanged and same_plot:
                # Check if newer mandi prices or changed constraints invalidate the cached card
                prices = await MarketRepository(conn).list_latest_prices(
                    district=target_plot["district"], commodity=target_plot["crop"]
                )
                newer_price = any(
                    p.get("fetched_at") and p["fetched_at"] > latest["created_at"]
                    for p in prices
                )
                active_constraints = await ConstraintRepository(conn).list_active(
                    session.farmer_id, target_plot["id"]
                )
                snap_constraints = snapshot.get("active_constraints") or []
                constraints_changed = (
                    len(active_constraints) != len(snap_constraints)
                    or [c["type"] for c in active_constraints] != snap_constraints
                    or any(
                        c.get("confirmed_at") and c["confirmed_at"] > latest["created_at"]
                        for c in active_constraints
                    )
                )
                if not newer_price and not constraints_changed:
                    return latest
    card = await svc.generate_card(session.farmer_id, target_plot["id"])
    await conn.commit()
    return card


@router.post("/recommendations", status_code=status.HTTP_201_CREATED)
async def generate_recommendation(
    plot_id: UUID | None = None,
    session: CurrentSession = Depends(require_csrf),
    conn: AsyncConnection = Depends(get_db_conn),
    settings: Settings = Depends(get_settings),
) -> dict[str, Any]:
    card = await build_decision_service(conn, settings).generate_card(session.farmer_id, plot_id)
    await conn.commit()
    return card


@router.post("/recommendations/{recommendation_id}/response")
async def respond_to_recommendation(
    recommendation_id: UUID,
    req: CardResponseRequest,
    session: CurrentSession = Depends(require_csrf),
    conn: AsyncConnection = Depends(get_db_conn),
    settings: Settings = Depends(get_settings),
) -> dict[str, Any]:
    res = await build_decision_service(conn, settings).respond_to_card(
        session.farmer_id, recommendation_id, req
    )
    await conn.commit()
    return res


@router.get("/history")
async def get_history(
    plot_id: UUID | None = None,
    limit: int = 50,
    session: CurrentSession = Depends(get_current_session),
    conn: AsyncConnection = Depends(get_db_conn),
) -> list[dict[str, Any]]:
    return await DecisionRepository(conn).list_history(session.farmer_id, plot_id, min(limit, 100))


@router.get("/alerts/follow-ups")
async def get_follow_ups(
    session: CurrentSession = Depends(get_current_session),
    conn: AsyncConnection = Depends(get_db_conn),
    settings: Settings = Depends(get_settings),
) -> list[dict[str, Any]]:
    return await build_decision_service(conn, settings).get_follow_up_alerts(session.farmer_id)


@router.get("/outcomes")
async def list_outcomes(
    plot_id: UUID | None = None,
    session: CurrentSession = Depends(get_current_session),
    conn: AsyncConnection = Depends(get_db_conn),
) -> list[dict[str, Any]]:
    return await OutcomeRepository(conn).list(session.farmer_id, plot_id)


@router.post("/outcomes", status_code=status.HTTP_201_CREATED)
async def create_outcome(
    req: OutcomeCreateRequest,
    session: CurrentSession = Depends(require_csrf),
    conn: AsyncConnection = Depends(get_db_conn),
    settings: Settings = Depends(get_settings),
) -> dict[str, Any]:
    row = await build_decision_service(conn, settings).record_outcome(session.farmer_id, req)
    await conn.commit()
    return row


@router.get("/schemes/match")
async def match_schemes(
    plot_id: UUID | None = None,
    session: CurrentSession = Depends(get_current_session),
    conn: AsyncConnection = Depends(get_db_conn),
    settings: Settings = Depends(get_settings),
) -> list[dict[str, Any]]:
    return await build_decision_service(conn, settings).match_schemes(session.farmer_id, plot_id)


@router.get("/reminders")
async def list_reminders(
    only_open: bool = False,
    session: CurrentSession = Depends(get_current_session),
    conn: AsyncConnection = Depends(get_db_conn),
) -> list[dict[str, Any]]:
    return await DecisionRepository(conn).list_reminders(session.farmer_id, only_open)


@router.post("/reminders", status_code=status.HTTP_201_CREATED)
async def create_reminder(
    req: ReminderCreateRequest,
    session: CurrentSession = Depends(require_csrf),
    conn: AsyncConnection = Depends(get_db_conn),
) -> dict[str, Any]:
    row = await DecisionRepository(conn).create_reminder(
        {
            "farmer_id": session.farmer_id,
            "plot_id": req.plot_id,
            "recommendation_id": req.recommendation_id,
            "title": req.title.strip(),
            "due_on": req.due_on,
        }
    )
    await conn.commit()
    return row


@router.patch("/reminders/{reminder_id}")
async def update_reminder(
    reminder_id: UUID,
    req: ReminderUpdateRequest,
    session: CurrentSession = Depends(require_csrf),
    conn: AsyncConnection = Depends(get_db_conn),
) -> dict[str, Any]:
    row = await DecisionRepository(conn).update_reminder_status(
        session.farmer_id, reminder_id, req.status
    )
    if not row:
        raise NotFoundError("Reminder not found.")
    await conn.commit()
    return row


@router.get("/advisories")
async def list_advisories(
    crop: str | None = None,
    _session: CurrentSession = Depends(get_current_session),
    conn: AsyncConnection = Depends(get_db_conn),
) -> list[dict[str, Any]]:
    return await KnowledgeRepository(conn).list_approved_documents(crop=crop)
