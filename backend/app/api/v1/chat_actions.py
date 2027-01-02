"""Chat, ephemeral voice transcription fallback, and two-step pending action endpoints."""

import asyncio
import json
import logging
from collections.abc import AsyncIterator
from typing import Any
from uuid import UUID

from fastapi import APIRouter, Depends, File, Form, UploadFile
from fastapi.responses import StreamingResponse
from psycopg import AsyncConnection

from app.ai.gemini_provider import GeminiProvider
from app.ai.orchestrator import ChatOrchestrator
from app.ai.rag import RagService
from app.ai.tools import ToolDispatcher
from app.api.deps import (
    CurrentSession,
    build_action_service,
    build_decision_service,
    build_orchestrator,
    build_rag_service,
    check_chat_rate_limit,
    get_current_session,
    get_gemini_provider,
    require_csrf,
)
from app.core.config import Settings, get_settings
from app.core.exceptions import AppError, ExternalServiceError
from app.core.logging import request_id_ctx
from app.db.pool import get_db_conn, get_pool
from app.repositories.domain_repos import (
    ChatRepository,
    ConstraintRepository,
    DecisionRepository,
    KnowledgeRepository,
    MarketRepository,
    WeatherRepository,
)
from app.repositories.plot_repo import PlotRepository
from app.schemas.decision import ChatRequest
from app.services.market_weather_service import MarketWeatherService

router = APIRouter(tags=["chat", "actions"])
logger = logging.getLogger("agrisaathi.api.chat")

MAX_AUDIO_BYTES = 5 * 1024 * 1024  # 5 MB limit for short voice query


@router.get("/chat/history")
async def chat_history(
    limit: int = 30,
    session: CurrentSession = Depends(get_current_session),
    conn: AsyncConnection = Depends(get_db_conn),
) -> list[dict[str, Any]]:
    return await ChatRepository(conn).list_recent(session.farmer_id, min(limit, 100))


@router.get("/actions/pending")
async def list_pending_actions(
    session: CurrentSession = Depends(get_current_session),
    conn: AsyncConnection = Depends(get_db_conn),
) -> list[dict[str, Any]]:
    return await ChatRepository(conn).list_pending_actions(session.farmer_id)


@router.post("/chat")
async def chat(
    req: ChatRequest,
    session: CurrentSession = Depends(require_csrf),
    _rl: None = Depends(check_chat_rate_limit),
    conn: AsyncConnection = Depends(get_db_conn),
    settings: Settings = Depends(get_settings),
    gemini: GeminiProvider | None = Depends(get_gemini_provider),
) -> dict[str, Any]:
    lang = req.language or session.farmer["language"]
    chat_repo = ChatRepository(conn)
    await chat_repo.insert_message(
        farmer_id=session.farmer_id,
        plot_id=req.plot_id,
        role="user",
        content=req.message,
    )
    await conn.commit()
    decision_svc = build_decision_service(conn, settings)
    action_svc = build_action_service(conn, settings)
    rag_svc = build_rag_service(conn, settings, gemini)
    mw_svc = MarketWeatherService(MarketRepository(conn), WeatherRepository(conn), settings)

    device_location = (
        (req.device_lat, req.device_lon)
        if req.device_lat is not None and req.device_lon is not None
        else None
    )
    dispatcher = ToolDispatcher(
        farmer_id=session.farmer_id,
        request_id=request_id_ctx.get(),
        plot_repo=PlotRepository(conn),
        market_repo=MarketRepository(conn),
        decision_repo=DecisionRepository(conn),
        constraint_repo=ConstraintRepository(conn),
        chat_repo=chat_repo,
        market_weather_svc=mw_svc,
        decision_svc=decision_svc,
        action_svc=action_svc,
        rag_svc=rag_svc,
        settings=settings,
        device_location=device_location,
        llm=gemini,
    )
    orchestrator = build_orchestrator(conn, settings, gemini)
    result = await orchestrator.handle_message(
        farmer=session.farmer,
        message=req.message,
        language=lang,
        plot_id=req.plot_id,
        dispatcher=dispatcher,
    )
    await conn.commit()
    return result


@router.post("/chat/stream")
async def chat_stream(
    req: ChatRequest,
    session: CurrentSession = Depends(require_csrf),
    _rl: None = Depends(check_chat_rate_limit),
    settings: Settings = Depends(get_settings),
    gemini: GeminiProvider | None = Depends(get_gemini_provider),
) -> StreamingResponse:
    """Server-Sent Events endpoint streaming tokens, tool status, cards, and follow-up suggestions."""
    lang = req.language or session.farmer["language"]
    pool = get_pool()

    async def event_gen() -> AsyncIterator[str]:
        async with pool.connection() as conn:
            chat_repo = ChatRepository(conn)
            plot_repo = PlotRepository(conn)
            market_repo = MarketRepository(conn)
            weather_repo = WeatherRepository(conn)
            decision_repo = DecisionRepository(conn)
            constraint_repo = ConstraintRepository(conn)
            decision_svc = build_decision_service(conn, settings)
            action_svc = build_action_service(conn, settings)
            rag_svc = RagService(KnowledgeRepository(conn), gemini, settings)
            mw_svc = MarketWeatherService(market_repo, weather_repo, settings)
            device_location = (
                (req.device_lat, req.device_lon)
                if req.device_lat is not None and req.device_lon is not None
                else None
            )
            dispatcher = ToolDispatcher(
                farmer_id=session.farmer_id,
                request_id=request_id_ctx.get(),
                plot_repo=plot_repo,
                market_repo=market_repo,
                decision_repo=decision_repo,
                constraint_repo=constraint_repo,
                chat_repo=chat_repo,
                market_weather_svc=mw_svc,
                decision_svc=decision_svc,
                action_svc=action_svc,
                rag_svc=rag_svc,
                settings=settings,
                pool=pool,
                device_location=device_location,
                llm=gemini,
            )
            orchestrator = ChatOrchestrator(
                llm=gemini,
                settings=settings,
                pool=pool,
            )
            user_message = await chat_repo.insert_message(
                farmer_id=session.farmer_id,
                plot_id=req.plot_id,
                role="user",
                content=req.message,
            )
            await conn.commit()

        try:
            async for event in orchestrator.stream_message(
                farmer=session.farmer,
                message=req.message,
                language=lang,
                plot_id=req.plot_id,
                dispatcher=dispatcher,
                persist_user_message=False,
            ):
                yield f"data: {json.dumps(event, default=str, ensure_ascii=False)}\n\n"
        except asyncio.CancelledError:
            async with pool.connection() as conn:
                deleted = await ChatRepository(conn).delete_message(
                    session.farmer_id,
                    user_message["id"],
                )
                await conn.commit()
            if not deleted:
                logger.warning("Cancelled stream user message was not found for cleanup")
            raise
        except Exception:
            err = {
                "type": "error",
                "message": (
                    "जवाब देने में समस्या आई। कृपया फिर कोशिश करें।"
                    if lang == "hi"
                    else "Could not complete the reply. Please try again."
                ),
            }
            yield f"data: {json.dumps(err, ensure_ascii=False)}\n\n"
            yield f"data: {json.dumps({'type': 'done'})}\n\n"

    return StreamingResponse(
        event_gen(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache, no-transform",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


@router.post("/voice/transcribe")
async def transcribe_voice(
    audio: UploadFile = File(...),
    language: str = Form("hi"),
    _session: CurrentSession = Depends(require_csrf),
    _rl: None = Depends(check_chat_rate_limit),
    gemini: GeminiProvider | None = Depends(get_gemini_provider),
) -> dict[str, str]:
    """Ephemeral Gemini STT fallback. Audio bytes live only in RAM and are never stored."""
    if gemini is None:
        raise ExternalServiceError("Voice fallback is unavailable (Gemini key not configured).")
    mime_type = (audio.content_type or "audio/webm").split(";")[0]
    if not mime_type.startswith("audio/"):
        raise AppError("INVALID_AUDIO", "Please upload a valid audio recording.", status_code=400)
    data = await audio.read()
    if len(data) == 0 or len(data) > MAX_AUDIO_BYTES:
        raise AppError("INVALID_AUDIO_SIZE", "Audio recording must be under 5 MB.", status_code=400)
    transcript = await gemini.transcribe_audio(audio_bytes=data, mime_type=mime_type, language=language)
    return {"transcript": transcript, "language": language}


@router.post("/actions/{action_id}/confirm")
async def confirm_action(
    action_id: UUID,
    session: CurrentSession = Depends(require_csrf),
    conn: AsyncConnection = Depends(get_db_conn),
    settings: Settings = Depends(get_settings),
) -> dict[str, Any]:
    res = await build_action_service(conn, settings).confirm(session.farmer_id, action_id)
    await conn.commit()
    return res


@router.post("/actions/{action_id}/cancel")
async def cancel_action(
    action_id: UUID,
    session: CurrentSession = Depends(require_csrf),
    conn: AsyncConnection = Depends(get_db_conn),
    settings: Settings = Depends(get_settings),
) -> dict[str, Any]:
    res = await build_action_service(conn, settings).cancel(session.farmer_id, action_id)
    await conn.commit()
    return res
