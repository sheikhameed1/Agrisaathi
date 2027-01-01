"""Shared PostgreSQL + pgvector fixtures for integration tests."""

import asyncio
import os
import sys
from typing import AsyncIterator

if sys.platform == "win32":
    asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())

import pytest
import pytest_asyncio
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient

from app.core.config import Settings, get_settings
from app.db.migrate import run_migrations
from app.db.pool import close_pool, init_pool
from app.db.seed import run_seed
from app.main import create_app


def _test_dsn() -> str:
    if os.environ.get("TEST_DATABASE_URL"):
        return os.environ["TEST_DATABASE_URL"]
    base = get_settings().database_url
    return base.rsplit("/", 1)[0] + "/agrisaathi_test"


@pytest.fixture(scope="session")
def test_db_url() -> str:
    dsn = _test_dsn()
    run_migrations(dsn)
    run_seed(dsn)
    return dsn


@pytest_asyncio.fixture
async def db_pool(test_db_url: str):
    await close_pool()
    pool = await init_pool(test_db_url, min_size=2, max_size=10)
    yield pool
    await close_pool()


@pytest_asyncio.fixture
async def app_client(test_db_url: str) -> AsyncIterator[AsyncClient]:
    import app.api.deps as deps

    deps._auth_limiter = None
    deps._chat_limiter = None
    os.environ["DATABASE_URL"] = test_db_url
    os.environ["APP_ENV"] = "test"
    os.environ["RATE_LIMIT_AUTH_PER_MINUTE"] = "50"
    get_settings.cache_clear()
    app: FastAPI = create_app()
    async with app.router.lifespan_context(app):
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://testserver") as client:
            yield client
    get_settings.cache_clear()
