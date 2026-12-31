"""Health and readiness probe endpoints."""

import logging

from fastapi import APIRouter, status
from fastapi.responses import JSONResponse

from app.core.config import get_settings
from app.db.pool import check_db_readiness

logger = logging.getLogger("agrisaathi.health")
router = APIRouter(tags=["health"])


@router.get("/health", summary="Liveness check")
async def health() -> dict[str, str]:
    settings = get_settings()
    return {"status": "ok", "env": settings.app_env, "service": settings.app_name}


@router.get("/ready", summary="Readiness check (DB + pgvector)")
async def ready() -> JSONResponse:
    try:
        db_status = await check_db_readiness()
    except Exception as exc:
        logger.warning("Readiness check failed: %s", exc)
        return JSONResponse(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            content={"status": "not_ready", "database": "error", "pgvector": False},
        )
    is_ready = db_status["database"] == "ok" and db_status["pgvector"] is True
    overall = "ready" if is_ready else "not_ready"
    code = status.HTTP_200_OK if overall == "ready" else status.HTTP_503_SERVICE_UNAVAILABLE
    return JSONResponse(status_code=code, content={"status": overall, **db_status})
