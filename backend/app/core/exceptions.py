"""Consistent API error envelope and FastAPI exception handlers."""

import logging
from typing import Any

from fastapi import FastAPI, HTTPException, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from app.core.logging import request_id_ctx

logger = logging.getLogger("agrisaathi.errors")


class AppError(Exception):
    """Base domain error mapped cleanly to an HTTP response."""

    def __init__(
        self,
        code: str,
        message: str,
        status_code: int = status.HTTP_400_BAD_REQUEST,
        details: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.status_code = status_code
        self.details = details or {}


class NotFoundError(AppError):
    def __init__(self, message: str = "Resource not found", details: dict[str, Any] | None = None) -> None:
        super().__init__("NOT_FOUND", message, status.HTTP_404_NOT_FOUND, details)


class UnauthorizedError(AppError):
    def __init__(self, message: str = "Authentication required") -> None:
        super().__init__("UNAUTHORIZED", message, status.HTTP_401_UNAUTHORIZED)


class ForbiddenError(AppError):
    def __init__(self, message: str = "You do not have permission for this action") -> None:
        super().__init__("FORBIDDEN", message, status.HTTP_403_FORBIDDEN)


class ConflictError(AppError):
    def __init__(self, message: str, details: dict[str, Any] | None = None) -> None:
        super().__init__("CONFLICT", message, status.HTTP_409_CONFLICT, details)


class RateLimitError(AppError):
    def __init__(self, message: str = "Too many requests. Please wait a moment.") -> None:
        super().__init__("RATE_LIMITED", message, status.HTTP_429_TOO_MANY_REQUESTS)


class ExternalServiceError(AppError):
    def __init__(self, message: str, details: dict[str, Any] | None = None) -> None:
        super().__init__("EXTERNAL_SERVICE_ERROR", message, status.HTTP_503_SERVICE_UNAVAILABLE, details)


def _error_response(
    status_code: int,
    code: str,
    message: str,
    details: dict[str, Any] | None = None,
    request_id: str | None = None,
) -> JSONResponse:
    correlation_id = request_id if request_id is not None else request_id_ctx.get()
    return JSONResponse(
        status_code=status_code,
        content={
            "code": code,
            "message": message,
            "details": details or {},
            "request_id": correlation_id,
        },
        headers={"X-Request-ID": correlation_id},
    )


def register_exception_handlers(app: FastAPI) -> None:
    """Attach uniform JSON exception handlers to the FastAPI app."""

    @app.exception_handler(AppError)
    async def handle_app_error(_request: Request, exc: AppError) -> JSONResponse:
        return _error_response(exc.status_code, exc.code, exc.message, exc.details)

    @app.exception_handler(HTTPException)
    async def handle_http_error(_request: Request, exc: HTTPException) -> JSONResponse:
        detail = exc.detail if isinstance(exc.detail, str) else "Request failed"
        return _error_response(exc.status_code, f"HTTP_{exc.status_code}", detail)

    @app.exception_handler(RequestValidationError)
    async def handle_validation_error(_request: Request, exc: RequestValidationError) -> JSONResponse:
        clean_errors = [
            {
                "field": ".".join(str(part) for part in err.get("loc", []) if part != "body"),
                "msg": err.get("msg", "Invalid value"),
            }
            for err in exc.errors()
        ]
        summary = (
            f"{clean_errors[0]['field']}: {clean_errors[0]['msg']}"
            if clean_errors
            else "Please check the entered values."
        )
        return _error_response(
            status.HTTP_422_UNPROCESSABLE_ENTITY,
            "VALIDATION_ERROR",
            summary,
            {"errors": clean_errors},
        )

    @app.exception_handler(Exception)
    async def handle_unexpected_error(request: Request, exc: Exception) -> JSONResponse:
        request_id = getattr(request.state, "request_id", request_id_ctx.get())
        token = request_id_ctx.set(request_id)
        try:
            logger.exception("Unhandled server error: %s", exc)
            return _error_response(
                status.HTTP_500_INTERNAL_SERVER_ERROR,
                "INTERNAL_ERROR",
                "Something went wrong on the server. Please try again.",
                request_id=request_id,
            )
        finally:
            request_id_ctx.reset(token)
