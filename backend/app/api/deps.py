"""FastAPI dependencies: DB connection, session cookie auth, CSRF check, service wiring."""

from dataclasses import dataclass
import ipaddress
from typing import Any
from uuid import UUID

from fastapi import Depends, Request
from psycopg import AsyncConnection

from app.ai.gemini_provider import GeminiProvider
from app.ai.orchestrator import ChatOrchestrator
from app.ai.rag import RagService
from app.core.config import Settings, get_settings
from app.core.exceptions import ForbiddenError, UnauthorizedError
from app.core.rate_limit import SlidingWindowRateLimiter
from app.core.security import hash_session_token, verify_csrf_token
from app.db.pool import get_db_conn, get_pool
from app.repositories.auth_repo import AuthRepository
from app.repositories.domain_repos import (
    ChatRepository,
    ConstraintRepository,
    DecisionRepository,
    KnowledgeRepository,
    MarketRepository,
    OutcomeRepository,
    SchemeRepository,
    WeatherRepository,
)
from app.repositories.plot_repo import PlotRepository
from app.services.action_service import PendingActionService
from app.services.auth_service import AuthService
from app.services.decision_service import DecisionService
from app.services.market_weather_service import MarketWeatherService

_auth_limiter: SlidingWindowRateLimiter | None = None
_chat_limiter: SlidingWindowRateLimiter | None = None
_gemini_provider_cache: GeminiProvider | None = None
_gemini_provider_key: tuple[str, str, float] | None = None


def _get_auth_limiter(settings: Settings) -> SlidingWindowRateLimiter:
    global _auth_limiter
    if _auth_limiter is None:
        _auth_limiter = SlidingWindowRateLimiter(
            max_requests=settings.rate_limit_auth_per_minute,
            window_seconds=60,
        )
    return _auth_limiter


def _get_chat_limiter(settings: Settings) -> SlidingWindowRateLimiter:
    global _chat_limiter
    if _chat_limiter is None:
        _chat_limiter = SlidingWindowRateLimiter(
            max_requests=settings.rate_limit_chat_per_minute,
            window_seconds=60,
        )
    return _chat_limiter


def _is_trusted_proxy(ip_str: str, settings: Settings) -> bool:
    try:
        ip_obj = ipaddress.ip_address(ip_str)
    except ValueError:
        return False
    return any(
        ip_obj in ipaddress.ip_network(cidr.strip(), strict=False)
        for cidr in settings.trusted_proxy_cidrs.split(",")
        if cidr.strip()
    )


def _real_client_ip(request: Request, settings: Settings) -> str:
    peer = request.client.host if request.client else ""
    if _is_trusted_proxy(peer, settings):
        forwarded = request.headers.get("X-Forwarded-For", "")
        if forwarded:
            # Walk from right to left and return the rightmost untrusted IP
            for raw in reversed(forwarded.split(",")):
                candidate = raw.strip()
                try:
                    ipaddress.ip_address(candidate)
                except ValueError:
                    continue
                if not _is_trusted_proxy(candidate, settings):
                    return candidate
    return peer or "unknown"


@dataclass
class CurrentSession:
    session_id: UUID
    farmer_id: UUID
    csrf_token: str
    farmer: dict[str, Any]
    raw_token: str


def check_auth_rate_limit(
    request: Request,
    settings: Settings = Depends(get_settings),
) -> None:
    ip = _real_client_ip(request, settings)
    _get_auth_limiter(settings).check(f"auth:{ip}")


async def get_current_session(
    request: Request,
    settings: Settings = Depends(get_settings),
) -> CurrentSession:
    raw_token = request.cookies.get(settings.session_cookie_name)
    if not raw_token:
        raise UnauthorizedError("Please log in to continue.")
    pool = get_pool()
    async with pool.connection() as conn:
        auth_repo = AuthRepository(conn)
        row = await auth_repo.get_active_session(hash_session_token(raw_token))
    if not row:
        raise UnauthorizedError("Your session has expired. Please log in again.")
    farmer = {
        "id": row["farmer_id"],
        "name": row["name"],
        "phone": row["phone"],
        "language": row["language"],
        "speech_speed": float(row["speech_speed"]),
        "text_scale": float(row["text_scale"]),
        "is_demo": bool(row["is_demo"]),
    }
    return CurrentSession(
        session_id=row["id"],
        farmer_id=row["farmer_id"],
        csrf_token=row["csrf_token"],
        farmer=farmer,
        raw_token=raw_token,
    )


async def require_csrf(
    request: Request,
    session: CurrentSession = Depends(get_current_session),
) -> CurrentSession:
    """Protect every authenticated state-changing endpoint against CSRF."""
    if request.method in {"POST", "PUT", "PATCH", "DELETE"}:
        provided = request.headers.get("X-CSRF-Token")
        if not verify_csrf_token(session.csrf_token, provided):
            raise ForbiddenError("Invalid or missing CSRF token.")
    return session


def check_chat_rate_limit(
    session: CurrentSession = Depends(get_current_session),
    settings: Settings = Depends(get_settings),
) -> None:
    _get_chat_limiter(settings).check(f"chat:{session.farmer_id}")


def get_gemini_provider(settings: Settings = Depends(get_settings)) -> GeminiProvider | None:
    if not settings.gemini_api_key.strip():
        return None
    global _gemini_provider_cache, _gemini_provider_key
    key = (
        settings.gemini_api_key.strip(),
        tuple(settings.gemini_model_chain),
        settings.gemini_timeout_seconds,
    )
    if _gemini_provider_cache is None or _gemini_provider_key != key:
        _gemini_provider_cache = GeminiProvider(settings)
        _gemini_provider_key = key
    return _gemini_provider_cache


def build_auth_service(conn: AsyncConnection, settings: Settings) -> AuthService:
    return AuthService(AuthRepository(conn), PlotRepository(conn), settings)


def build_decision_service(conn: AsyncConnection, settings: Settings) -> DecisionService:
    return DecisionService(
        plot_repo=PlotRepository(conn),
        market_repo=MarketRepository(conn),
        weather_repo=WeatherRepository(conn),
        decision_repo=DecisionRepository(conn),
        constraint_repo=ConstraintRepository(conn),
        outcome_repo=OutcomeRepository(conn),
        scheme_repo=SchemeRepository(conn),
        settings=settings,
    )


def build_action_service(conn: AsyncConnection, settings: Settings) -> PendingActionService:
    decision_svc = build_decision_service(conn, settings)
    return PendingActionService(
        chat_repo=ChatRepository(conn),
        plot_repo=PlotRepository(conn),
        constraint_repo=ConstraintRepository(conn),
        decision_repo=DecisionRepository(conn),
        decision_service=decision_svc,
        settings=settings,
    )


def build_orchestrator(
    conn: AsyncConnection,
    settings: Settings,
    gemini: GeminiProvider | None,
) -> ChatOrchestrator:
    return ChatOrchestrator(
        llm=gemini,
        settings=settings,
        plot_repo=PlotRepository(conn),
        chat_repo=ChatRepository(conn),
        decision_svc=build_decision_service(conn, settings),
    )


def build_rag_service(
    conn: AsyncConnection,
    settings: Settings,
    gemini: GeminiProvider | None,
) -> RagService:
    return RagService(KnowledgeRepository(conn), gemini, settings)
