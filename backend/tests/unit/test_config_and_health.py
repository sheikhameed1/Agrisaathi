"""Milestone 0 smoke tests: config safety rules, logging redaction, health endpoint."""

import pytest
from httpx import ASGITransport, AsyncClient
from pydantic import ValidationError

from app.core.config import Settings, get_settings
from app.main import create_app


def test_production_rejects_default_secret() -> None:
    with pytest.raises(ValidationError, match="SESSION_SECRET"):
        Settings(
            app_env="production",
            cookie_secure=True,
            session_secret="change-me-dev-only-session-secret-minimum-32-chars",
        )


def test_production_rejects_insecure_cookie() -> None:
    with pytest.raises(ValidationError, match="COOKIE_SECURE"):
        Settings(
            app_env="production",
            cookie_secure=False,
            session_secret="a" * 40,
        )


def test_production_rejects_wildcard_cors() -> None:
    with pytest.raises(ValidationError, match="wildcard"):
        Settings(
            app_env="production",
            cookie_secure=True,
            session_secret="a" * 40,
            cors_origins="*",
        )


def test_production_accepts_valid_config() -> None:
    cfg = Settings(
        app_env="production",
        cookie_secure=True,
        session_secret="z" * 48,
        cors_origins="https://agrisaathi.example.com",
    )
    assert cfg.is_production is True
    assert cfg.cors_origin_list == ["https://agrisaathi.example.com"]


async def test_health_endpoint_returns_ok(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("APP_ENV", "test")
    get_settings.cache_clear()
    app = create_app()
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        resp = await client.get("/api/v1/health")
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "ok"
    assert "X-Request-ID" in resp.headers
    assert resp.headers["X-Content-Type-Options"] == "nosniff"
    get_settings.cache_clear()
