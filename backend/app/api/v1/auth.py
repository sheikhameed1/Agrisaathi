"""Auth endpoints using HttpOnly SameSite=Strict session cookie + CSRF token."""

from fastapi import APIRouter, Depends, Request, Response, status
from psycopg import AsyncConnection

from app.api.deps import (
    CurrentSession,
    build_auth_service,
    check_auth_rate_limit,
    get_current_session,
    require_csrf,
)
from app.core.config import Settings, get_settings
from app.db.pool import get_db_conn
from app.schemas.auth import AuthSessionResponse, FarmerProfile, LoginRequest, RegisterRequest
from app.schemas.common import OkResponse

router = APIRouter(prefix="/auth", tags=["auth"])


def _set_session_cookies(
    response: Response,
    settings: Settings,
    raw_token: str,
    csrf_token: str,
) -> None:
    max_age = settings.session_ttl_days * 24 * 60 * 60
    # Session token is HttpOnly (unreadable by JavaScript)
    response.set_cookie(
        key=settings.session_cookie_name,
        value=raw_token,
        max_age=max_age,
        httponly=True,
        secure=settings.cookie_secure,
        samesite=settings.cookie_samesite,
        path="/",
    )
    # CSRF token is readable by JS so frontend echoes it in X-CSRF-Token
    response.set_cookie(
        key=settings.csrf_cookie_name,
        value=csrf_token,
        max_age=max_age,
        httponly=False,
        secure=settings.cookie_secure,
        samesite=settings.cookie_samesite,
        path="/",
    )


def _clear_session_cookies(response: Response, settings: Settings) -> None:
    response.delete_cookie(settings.session_cookie_name, path="/")
    response.delete_cookie(settings.csrf_cookie_name, path="/")


@router.post("/register", response_model=AuthSessionResponse, status_code=status.HTTP_201_CREATED)
async def register(
    req: RegisterRequest,
    request: Request,
    response: Response,
    _rl: None = Depends(check_auth_rate_limit),
    conn: AsyncConnection = Depends(get_db_conn),
    settings: Settings = Depends(get_settings),
) -> AuthSessionResponse:
    svc = build_auth_service(conn, settings)
    farmer, raw_token, csrf_token, _exp = await svc.register(req, request.headers.get("User-Agent"))
    await conn.commit()
    _set_session_cookies(response, settings, raw_token, csrf_token)
    return AuthSessionResponse(farmer=farmer, csrf_token=csrf_token)


@router.post("/login", response_model=AuthSessionResponse)
async def login(
    req: LoginRequest,
    request: Request,
    response: Response,
    _rl: None = Depends(check_auth_rate_limit),
    conn: AsyncConnection = Depends(get_db_conn),
    settings: Settings = Depends(get_settings),
) -> AuthSessionResponse:
    svc = build_auth_service(conn, settings)
    farmer, raw_token, csrf_token, _exp = await svc.login(
        req.phone, req.pin, request.headers.get("User-Agent")
    )
    await conn.commit()
    _set_session_cookies(response, settings, raw_token, csrf_token)
    return AuthSessionResponse(farmer=farmer, csrf_token=csrf_token)


@router.get("/me", response_model=AuthSessionResponse)
async def me(session: CurrentSession = Depends(get_current_session)) -> AuthSessionResponse:
    return AuthSessionResponse(
        farmer=FarmerProfile.model_validate(session.farmer),
        csrf_token=session.csrf_token,
    )


@router.post("/logout", response_model=OkResponse)
async def logout(
    response: Response,
    session: CurrentSession = Depends(require_csrf),
    conn: AsyncConnection = Depends(get_db_conn),
    settings: Settings = Depends(get_settings),
) -> OkResponse:
    svc = build_auth_service(conn, settings)
    await svc.logout(session.raw_token)
    await conn.commit()
    _clear_session_cookies(response, settings)
    return OkResponse(message="Logged out successfully.")
