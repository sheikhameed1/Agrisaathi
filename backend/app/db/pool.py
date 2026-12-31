"""Async psycopg v3 connection pool with pgvector support."""

import logging
from typing import AsyncIterator

from pgvector.psycopg import register_vector_async
from psycopg import AsyncConnection
from psycopg.rows import dict_row
from psycopg_pool import AsyncConnectionPool

logger = logging.getLogger("agrisaathi.db")

_pool: AsyncConnectionPool | None = None


async def _configure_connection(conn: AsyncConnection) -> None:
    """Register pgvector codec if extension is already installed."""
    conn.row_factory = dict_row
    try:
        await register_vector_async(conn)
    except Exception:
        # Extension may not exist yet before migration 001 runs; ignore safely.
        logger.debug("pgvector type not yet registered on connection")


async def init_pool(dsn: str, min_size: int = 2, max_size: int = 10) -> AsyncConnectionPool:
    """Initialize global psycopg async connection pool."""
    global _pool
    if _pool is not None:
        return _pool
    _pool = AsyncConnectionPool(
        conninfo=dsn,
        min_size=min_size,
        max_size=max_size,
        open=False,
        configure=_configure_connection,
        kwargs={"row_factory": dict_row},
    )
    await _pool.open(wait=True, timeout=10)
    logger.info("PostgreSQL connection pool initialized (min=%d, max=%d)", min_size, max_size)
    return _pool


async def close_pool() -> None:
    """Gracefully close the global connection pool."""
    global _pool
    if _pool is not None:
        await _pool.close()
        _pool = None
        logger.info("PostgreSQL connection pool closed")


def get_pool() -> AsyncConnectionPool:
    """Return initialized pool or raise clear runtime error."""
    if _pool is None:
        raise RuntimeError("Database pool is not initialized")
    return _pool


async def get_db_conn() -> AsyncIterator[AsyncConnection]:
    """FastAPI dependency yielding one pooled psycopg connection."""
    pool = get_pool()
    async with pool.connection() as conn:
        yield conn


async def check_db_readiness() -> dict[str, object]:
    """Verify database connectivity and pgvector availability."""
    pool = get_pool()
    async with pool.connection() as conn:
        async with conn.cursor() as cur:
            await cur.execute("SELECT 1 AS ok;")
            await cur.fetchone()
            await cur.execute(
                "SELECT EXISTS (SELECT 1 FROM pg_extension WHERE extname = 'vector') AS has_vector;"
            )
            row = await cur.fetchone()
            return {
                "database": "ok",
                "pgvector": bool(row["has_vector"]) if row else False,
            }
