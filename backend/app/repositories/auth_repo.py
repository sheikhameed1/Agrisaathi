"""Auth and session repository backed by backend/app/db/queries/auth.sql."""

from datetime import datetime
from typing import Any
from uuid import UUID

from psycopg import AsyncConnection

from app.db.sql_loader import get_query


class AuthRepository:
    def __init__(self, conn: AsyncConnection) -> None:
        self.conn = conn

    async def create_farmer(
        self, *, name: str, phone: str, pin_hash: str, language: str = "hi"
    ) -> dict[str, Any]:
        async with self.conn.cursor() as cur:
            await cur.execute(
                get_query("auth.sql", "create_farmer"),
                {"name": name.strip(), "phone": phone, "pin_hash": pin_hash, "language": language},
            )
            return await cur.fetchone()

    async def get_farmer_by_phone(self, phone: str) -> dict[str, Any] | None:
        async with self.conn.cursor() as cur:
            await cur.execute(get_query("auth.sql", "get_farmer_by_phone"), {"phone": phone})
            return await cur.fetchone()

    async def get_farmer_by_id(self, farmer_id: UUID) -> dict[str, Any] | None:
        async with self.conn.cursor() as cur:
            await cur.execute(get_query("auth.sql", "get_farmer_by_id"), {"farmer_id": farmer_id})
            return await cur.fetchone()

    async def get_farmer_pin_hash(self, farmer_id: UUID) -> dict[str, Any] | None:
        async with self.conn.cursor() as cur:
            await cur.execute(get_query("auth.sql", "get_farmer_pin_hash"), {"farmer_id": farmer_id})
            return await cur.fetchone()

    async def record_failed_login(
        self, *, farmer_id: UUID, max_attempts: int, locked_until: datetime
    ) -> dict[str, Any] | None:
        async with self.conn.cursor() as cur:
            await cur.execute(
                get_query("auth.sql", "record_failed_login"),
                {
                    "farmer_id": farmer_id,
                    "max_attempts": max_attempts,
                    "locked_until": locked_until,
                },
            )
            return await cur.fetchone()

    async def reset_failed_login(self, farmer_id: UUID) -> None:
        async with self.conn.cursor() as cur:
            await cur.execute(get_query("auth.sql", "reset_failed_login"), {"farmer_id": farmer_id})

    async def update_preferences(
        self,
        *,
        farmer_id: UUID,
        name: str | None = None,
        language: str | None = None,
        speech_speed: float | None = None,
        text_scale: float | None = None,
    ) -> dict[str, Any]:
        async with self.conn.cursor() as cur:
            await cur.execute(
                get_query("auth.sql", "update_farmer_preferences"),
                {
                    "farmer_id": farmer_id,
                    "name": name.strip() if name else None,
                    "language": language,
                    "speech_speed": speech_speed,
                    "text_scale": text_scale,
                },
            )
            return await cur.fetchone()

    async def update_pin(self, *, farmer_id: UUID, pin_hash: str) -> None:
        async with self.conn.cursor() as cur:
            await cur.execute(
                get_query("auth.sql", "update_farmer_pin"),
                {"farmer_id": farmer_id, "pin_hash": pin_hash},
            )

    async def delete_farmer(self, farmer_id: UUID) -> None:
        async with self.conn.cursor() as cur:
            await cur.execute(get_query("auth.sql", "delete_farmer_account"), {"farmer_id": farmer_id})

    async def create_session(
        self,
        *,
        farmer_id: UUID,
        token_hash: str,
        csrf_token: str,
        user_agent: str | None,
        expires_at: datetime,
    ) -> dict[str, Any]:
        async with self.conn.cursor() as cur:
            await cur.execute(
                get_query("auth.sql", "create_session"),
                {
                    "farmer_id": farmer_id,
                    "token_hash": token_hash,
                    "csrf_token": csrf_token,
                    "user_agent": (user_agent or "")[:250],
                    "expires_at": expires_at,
                },
            )
            return await cur.fetchone()

    async def get_active_session(self, token_hash: str) -> dict[str, Any] | None:
        async with self.conn.cursor() as cur:
            await cur.execute(get_query("auth.sql", "get_active_session"), {"token_hash": token_hash})
            return await cur.fetchone()

    async def revoke_session(self, token_hash: str) -> None:
        async with self.conn.cursor() as cur:
            await cur.execute(get_query("auth.sql", "revoke_session_by_hash"), {"token_hash": token_hash})

    async def revoke_all_sessions(self, farmer_id: UUID) -> None:
        async with self.conn.cursor() as cur:
            await cur.execute(get_query("auth.sql", "revoke_all_farmer_sessions"), {"farmer_id": farmer_id})
