"""Plot, crop config, and crop stage repository."""

from typing import Any
from uuid import UUID

from psycopg import AsyncConnection

from app.db.sql_loader import get_query


class PlotRepository:
    def __init__(self, conn: AsyncConnection) -> None:
        self.conn = conn

    async def list_crop_configs(self) -> list[dict[str, Any]]:
        async with self.conn.cursor() as cur:
            await cur.execute(get_query("plots.sql", "list_crop_configs"))
            return await cur.fetchall()

    async def get_crop_config(self, crop: str) -> dict[str, Any] | None:
        async with self.conn.cursor() as cur:
            await cur.execute(get_query("plots.sql", "get_crop_config"), {"crop": crop})
            return await cur.fetchone()

    async def list_crop_stages(self, crop: str) -> list[dict[str, Any]]:
        async with self.conn.cursor() as cur:
            await cur.execute(get_query("plots.sql", "list_crop_stages"), {"crop": crop})
            return await cur.fetchall()

    async def list_plots(self, farmer_id: UUID) -> list[dict[str, Any]]:
        async with self.conn.cursor() as cur:
            await cur.execute(get_query("plots.sql", "list_plots"), {"farmer_id": farmer_id})
            return await cur.fetchall()

    async def get_plot(self, farmer_id: UUID, plot_id: UUID) -> dict[str, Any] | None:
        async with self.conn.cursor() as cur:
            await cur.execute(
                get_query("plots.sql", "get_plot"),
                {"farmer_id": farmer_id, "plot_id": plot_id},
            )
            return await cur.fetchone()

    async def get_selected_plot(self, farmer_id: UUID) -> dict[str, Any] | None:
        async with self.conn.cursor() as cur:
            await cur.execute(get_query("plots.sql", "get_selected_plot"), {"farmer_id": farmer_id})
            return await cur.fetchone()

    async def count_plots(self, farmer_id: UUID) -> int:
        async with self.conn.cursor() as cur:
            await cur.execute(get_query("plots.sql", "count_plots"), {"farmer_id": farmer_id})
            row = await cur.fetchone()
            return int(row["total"]) if row else 0

    async def create_plot(self, params: dict[str, Any]) -> dict[str, Any]:
        async with self.conn.cursor() as cur:
            if params.get("is_selected"):
                await cur.execute(
                    get_query("plots.sql", "unselect_all_plots"),
                    {"farmer_id": params["farmer_id"]},
                )
            await cur.execute(get_query("plots.sql", "create_plot"), params)
            return await cur.fetchone()

    async def update_plot(self, params: dict[str, Any]) -> dict[str, Any] | None:
        async with self.conn.cursor() as cur:
            await cur.execute(get_query("plots.sql", "update_plot"), params)
            return await cur.fetchone()

    async def select_plot(self, farmer_id: UUID, plot_id: UUID) -> dict[str, Any] | None:
        async with self.conn.cursor() as cur:
            await cur.execute(get_query("plots.sql", "unselect_all_plots"), {"farmer_id": farmer_id})
            await cur.execute(
                get_query("plots.sql", "select_plot"),
                {"farmer_id": farmer_id, "plot_id": plot_id},
            )
            return await cur.fetchone()

    async def delete_plot(self, farmer_id: UUID, plot_id: UUID) -> bool:
        async with self.conn.cursor() as cur:
            await cur.execute(
                get_query("plots.sql", "delete_plot"),
                {"farmer_id": farmer_id, "plot_id": plot_id},
            )
            return (await cur.fetchone()) is not None
