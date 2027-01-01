"""Market prices, MSP, weather, decisions, constraints, outcomes, schemes, knowledge, and chat repositories."""

import json
from datetime import date, datetime
from typing import Any
from uuid import UUID

from psycopg import AsyncConnection

from app.db.sql_loader import get_query


class MarketRepository:
    def __init__(self, conn: AsyncConnection) -> None:
        self.conn = conn

    async def get_agmarknet_commodity(self, crop: str) -> str | None:
        async with self.conn.cursor() as cur:
            await cur.execute(
                get_query("market.sql", "get_agmarknet_commodity"),
                {"crop": crop},
            )
            row = await cur.fetchone()
            return row["agmarknet_commodity"] if row else None

    async def upsert_prices(self, rows: list[dict[str, Any]]) -> int:
        if not rows:
            return 0
        sql = get_query("market.sql", "upsert_market_price")
        async with self.conn.cursor() as cur:
            for row in rows:
                await cur.execute(sql, row)
        return len(rows)

    async def list_latest_prices(
        self, *, district: str | None = None, commodity: str | None = None
    ) -> list[dict[str, Any]]:
        like_commodity = f"%{commodity}%" if commodity else None
        async with self.conn.cursor() as cur:
            await cur.execute(
                get_query("market.sql", "list_latest_prices"),
                {"district": district, "commodity": like_commodity},
            )
            return await cur.fetchall()

    async def list_price_history(
        self, *, district: str, commodity: str, limit: int = 30
    ) -> list[dict[str, Any]]:
        async with self.conn.cursor() as cur:
            await cur.execute(
                get_query("market.sql", "list_price_history"),
                {"district": district, "commodity": f"%{commodity}%", "limit": limit},
            )
            return await cur.fetchall()

    async def get_latest_msp(self, crop: str) -> dict[str, Any] | None:
        async with self.conn.cursor() as cur:
            await cur.execute(get_query("market.sql", "get_latest_msp"), {"crop": crop})
            return await cur.fetchone()


class WeatherRepository:
    def __init__(self, conn: AsyncConnection) -> None:
        self.conn = conn

    async def insert_snapshot(self, data: dict[str, Any]) -> dict[str, Any]:
        payload = {**data, "forecast": json.dumps(data["forecast"])}
        async with self.conn.cursor() as cur:
            await cur.execute(get_query("weather.sql", "insert_weather_snapshot"), payload)
            return await cur.fetchone()

    async def get_latest(
        self, district: str, lat: float | None = None, lon: float | None = None
    ) -> dict[str, Any] | None:
        async with self.conn.cursor() as cur:
            await cur.execute(
                get_query("weather.sql", "get_latest_weather"),
                {"district": district, "lat": lat, "lon": lon},
            )
            return await cur.fetchone()


class DecisionRepository:
    def __init__(self, conn: AsyncConnection) -> None:
        self.conn = conn

    async def insert_recommendation(self, data: dict[str, Any]) -> dict[str, Any]:
        payload = {
            **data,
            "reasons": json.dumps(data.get("reasons", []), ensure_ascii=False),
            "sources": json.dumps(data.get("sources", []), ensure_ascii=False),
            "inputs_snapshot": json.dumps(data.get("inputs_snapshot", {}), default=str, ensure_ascii=False),
        }
        async with self.conn.cursor() as cur:
            await cur.execute(get_query("decisions.sql", "insert_recommendation"), payload)
            return await cur.fetchone()

    async def get_latest(self, farmer_id: UUID, plot_id: UUID) -> dict[str, Any] | None:
        async with self.conn.cursor() as cur:
            await cur.execute(
                get_query("decisions.sql", "get_latest_recommendation"),
                {"farmer_id": farmer_id, "plot_id": plot_id},
            )
            return await cur.fetchone()

    async def get_by_id(self, farmer_id: UUID, rec_id: UUID) -> dict[str, Any] | None:
        async with self.conn.cursor() as cur:
            await cur.execute(
                get_query("decisions.sql", "get_recommendation_by_id"),
                {"farmer_id": farmer_id, "recommendation_id": rec_id},
            )
            return await cur.fetchone()

    async def list_history(
        self, farmer_id: UUID, plot_id: UUID | None = None, limit: int = 50
    ) -> list[dict[str, Any]]:
        async with self.conn.cursor() as cur:
            await cur.execute(
                get_query("decisions.sql", "list_recommendation_history"),
                {"farmer_id": farmer_id, "plot_id": plot_id, "limit": limit},
            )
            return await cur.fetchall()

    async def insert_response(self, data: dict[str, Any]) -> dict[str, Any]:
        async with self.conn.cursor() as cur:
            await cur.execute(get_query("decisions.sql", "insert_response"), data)
            return await cur.fetchone()

    async def list_open_sell_store_cards(self, farmer_id: UUID) -> list[dict[str, Any]]:
        async with self.conn.cursor() as cur:
            await cur.execute(
                get_query("decisions.sql", "list_open_sell_store_cards"),
                {"farmer_id": farmer_id},
            )
            return await cur.fetchall()

    async def create_reminder(self, data: dict[str, Any]) -> dict[str, Any]:
        async with self.conn.cursor() as cur:
            await cur.execute(get_query("decisions.sql", "create_reminder"), data)
            return await cur.fetchone()

    async def list_reminders(self, farmer_id: UUID, only_open: bool = False) -> list[dict[str, Any]]:
        async with self.conn.cursor() as cur:
            await cur.execute(
                get_query("decisions.sql", "list_reminders"),
                {"farmer_id": farmer_id, "only_open": only_open},
            )
            return await cur.fetchall()

    async def update_reminder_status(
        self, farmer_id: UUID, reminder_id: UUID, status: str
    ) -> dict[str, Any] | None:
        async with self.conn.cursor() as cur:
            await cur.execute(
                get_query("decisions.sql", "update_reminder_status"),
                {"farmer_id": farmer_id, "reminder_id": reminder_id, "status": status},
            )
            return await cur.fetchone()

    async def insert_undo_event(
        self,
        *,
        farmer_id: UUID,
        entity_type: str,
        entity_id: UUID,
        operation: str,
        previous_state: dict[str, Any] | None,
        expires_at: datetime,
    ) -> dict[str, Any]:
        async with self.conn.cursor() as cur:
            await cur.execute(
                get_query("decisions.sql", "insert_undo_event"),
                {
                    "farmer_id": farmer_id,
                    "entity_type": entity_type,
                    "entity_id": entity_id,
                    "operation": operation,
                    "previous_state": json.dumps(previous_state, default=str) if previous_state is not None else None,
                    "expires_at": expires_at,
                },
            )
            return await cur.fetchone()

    async def get_last_undo_event(self, farmer_id: UUID) -> dict[str, Any] | None:
        async with self.conn.cursor() as cur:
            await cur.execute(get_query("decisions.sql", "get_last_undo_event"), {"farmer_id": farmer_id})
            return await cur.fetchone()

    async def mark_undo_used(self, farmer_id: UUID, undo_id: UUID) -> None:
        async with self.conn.cursor() as cur:
            await cur.execute(
                get_query("decisions.sql", "mark_undo_used"),
                {"farmer_id": farmer_id, "undo_id": undo_id},
            )


class ConstraintRepository:
    def __init__(self, conn: AsyncConnection) -> None:
        self.conn = conn

    async def list_active(self, farmer_id: UUID, plot_id: UUID | None = None) -> list[dict[str, Any]]:
        async with self.conn.cursor() as cur:
            await cur.execute(
                get_query("constraints.sql", "expire_stale_constraints"),
                {"farmer_id": farmer_id},
            )
            await cur.execute(
                get_query("constraints.sql", "list_active_constraints"),
                {"farmer_id": farmer_id, "plot_id": plot_id},
            )
            return await cur.fetchall()

    async def create(
        self,
        *,
        farmer_id: UUID,
        plot_id: UUID | None,
        ctype: str,
        detail: dict[str, Any],
        expires_on: date,
        origin_response_id: UUID | None = None,
    ) -> dict[str, Any]:
        async with self.conn.cursor() as cur:
            await cur.execute(
                get_query("constraints.sql", "create_constraint"),
                {
                    "farmer_id": farmer_id,
                    "plot_id": plot_id,
                    "type": ctype,
                    "detail": json.dumps(detail, default=str, ensure_ascii=False),
                    "expires_on": expires_on,
                    "origin_response_id": origin_response_id,
                },
            )
            return await cur.fetchone()

    async def get_by_id(self, farmer_id: UUID, constraint_id: UUID) -> dict[str, Any] | None:
        async with self.conn.cursor() as cur:
            await cur.execute(
                get_query("constraints.sql", "get_constraint_by_id"),
                {"farmer_id": farmer_id, "constraint_id": constraint_id},
            )
            return await cur.fetchone()

    async def remove(self, farmer_id: UUID, constraint_id: UUID) -> bool:
        async with self.conn.cursor() as cur:
            await cur.execute(
                get_query("constraints.sql", "remove_constraint"),
                {"farmer_id": farmer_id, "constraint_id": constraint_id},
            )
            return (await cur.fetchone()) is not None

    async def restore(self, farmer_id: UUID, constraint_id: UUID) -> dict[str, Any] | None:
        async with self.conn.cursor() as cur:
            await cur.execute(
                get_query("constraints.sql", "restore_constraint"),
                {"farmer_id": farmer_id, "constraint_id": constraint_id},
            )
            return await cur.fetchone()


class OutcomeRepository:
    def __init__(self, conn: AsyncConnection) -> None:
        self.conn = conn

    async def create(self, data: dict[str, Any]) -> dict[str, Any]:
        async with self.conn.cursor() as cur:
            await cur.execute(get_query("outcomes.sql", "create_outcome"), data)
            return await cur.fetchone()

    async def list(self, farmer_id: UUID, plot_id: UUID | None = None, limit: int = 50) -> list[dict[str, Any]]:
        async with self.conn.cursor() as cur:
            await cur.execute(
                get_query("outcomes.sql", "list_outcomes"),
                {"farmer_id": farmer_id, "plot_id": plot_id, "limit": limit},
            )
            return await cur.fetchall()


class SchemeRepository:
    def __init__(self, conn: AsyncConnection) -> None:
        self.conn = conn

    async def list_active(self) -> list[dict[str, Any]]:
        async with self.conn.cursor() as cur:
            await cur.execute(get_query("schemes.sql", "list_active_schemes"))
            return await cur.fetchall()


class KnowledgeRepository:
    def __init__(self, conn: AsyncConnection) -> None:
        self.conn = conn

    async def list_approved_documents(self, crop: str | None = None, limit: int = 30) -> list[dict[str, Any]]:
        async with self.conn.cursor() as cur:
            await cur.execute(
                get_query("knowledge.sql", "list_approved_documents"),
                {"crop": crop, "limit": limit},
            )
            return await cur.fetchall()

    async def search_similar(
        self,
        *,
        query_embedding: list[float],
        district: str = "Kanpur Dehat",
        crop: str | None = None,
        top_k: int = 4,
    ) -> list[dict[str, Any]]:
        vec_literal = "[" + ",".join(f"{x:.7f}" for x in query_embedding) + "]"
        async with self.conn.cursor() as cur:
            await cur.execute(
                get_query("knowledge.sql", "search_similar_chunks"),
                {"query_embedding": vec_literal, "district": district, "crop": crop, "top_k": top_k},
            )
            return await cur.fetchall()


class ChatRepository:
    def __init__(self, conn: AsyncConnection) -> None:
        self.conn = conn

    async def insert_message(
        self,
        *,
        farmer_id: UUID,
        plot_id: UUID | None,
        role: str,
        content: str,
        safety_flag: str | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        async with self.conn.cursor() as cur:
            await cur.execute(
                get_query("chat.sql", "insert_chat_message"),
                {
                    "farmer_id": farmer_id,
                    "plot_id": plot_id,
                    "role": role,
                    "content": content,
                    "safety_flag": safety_flag,
                    "metadata": json.dumps(metadata or {}, default=str, ensure_ascii=False),
                },
            )
            return await cur.fetchone()

    async def list_recent(self, farmer_id: UUID, limit: int = 20) -> list[dict[str, Any]]:
        """Return recent messages oldest-to-newest, including deterministic same-time turn order."""
        async with self.conn.cursor() as cur:
            await cur.execute(
                get_query("chat.sql", "list_recent_chat_messages"),
                {"farmer_id": farmer_id, "limit": limit},
            )
            rows = await cur.fetchall()
            rows.reverse()
            return rows

    async def list_all(self, farmer_id: UUID) -> list[dict[str, Any]]:
        async with self.conn.cursor() as cur:
            await cur.execute(
                get_query("chat.sql", "list_all_chat_messages"),
                {"farmer_id": farmer_id},
            )
            return await cur.fetchall()

    async def delete_message(self, farmer_id: UUID, message_id: UUID) -> bool:
        async with self.conn.cursor() as cur:
            await cur.execute(
                get_query("chat.sql", "delete_chat_message"),
                {"farmer_id": farmer_id, "message_id": message_id},
            )
            return (await cur.fetchone()) is not None

    async def list_pending_actions(self, farmer_id: UUID) -> list[dict[str, Any]]:
        async with self.conn.cursor() as cur:
            await cur.execute(
                get_query("chat.sql", "list_pending_actions"),
                {"farmer_id": farmer_id},
            )
            return await cur.fetchall()

    async def log_tool_call(
        self,
        *,
        farmer_id: UUID,
        request_id: str,
        tool_name: str,
        args_json: dict[str, Any],
        result_status: str,
        latency_ms: int,
        error_text: str | None = None,
    ) -> None:
        async with self.conn.cursor() as cur:
            await cur.execute(
                get_query("chat.sql", "insert_tool_log"),
                {
                    "farmer_id": farmer_id,
                    "request_id": request_id,
                    "tool_name": tool_name,
                    "args_json": json.dumps(args_json, default=str, ensure_ascii=False),
                    "result_status": result_status,
                    "latency_ms": latency_ms,
                    "error_text": error_text,
                },
            )

    async def create_pending_action(
        self,
        *,
        farmer_id: UUID,
        action_type: str,
        payload_json: dict[str, Any],
        summary_hi: str,
        summary_en: str,
        expires_at: datetime,
    ) -> dict[str, Any]:
        async with self.conn.cursor() as cur:
            await cur.execute(
                get_query("chat.sql", "create_pending_action"),
                {
                    "farmer_id": farmer_id,
                    "action_type": action_type,
                    "payload_json": json.dumps(payload_json, default=str, ensure_ascii=False),
                    "summary_hi": summary_hi,
                    "summary_en": summary_en,
                    "expires_at": expires_at,
                },
            )
            return await cur.fetchone()

    async def get_pending_action_for_update(
        self, farmer_id: UUID, action_id: UUID
    ) -> dict[str, Any] | None:
        async with self.conn.cursor() as cur:
            await cur.execute(
                get_query("chat.sql", "get_pending_action_for_update"),
                {"farmer_id": farmer_id, "action_id": action_id},
            )
            return await cur.fetchone()

    async def mark_pending_action_status(
        self, farmer_id: UUID, action_id: UUID, status: str
    ) -> dict[str, Any] | None:
        async with self.conn.cursor() as cur:
            await cur.execute(
                get_query("chat.sql", "mark_pending_action_status"),
                {"farmer_id": farmer_id, "action_id": action_id, "status": status},
            )
            return await cur.fetchone()
