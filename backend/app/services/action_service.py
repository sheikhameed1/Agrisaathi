"""Two-step Pending Action confirmation service.

The LLM can only *prepare* a pending action (5-minute expiry, single-use).
Only the browser tapping/confirming POST /api/v1/actions/{id}/confirm executes it.
"""

from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from typing import Any
from uuid import UUID

from app.core.config import Settings
from app.core.time import today_ist
from app.core.exceptions import AppError, ConflictError, NotFoundError
from app.repositories.domain_repos import ChatRepository, ConstraintRepository, DecisionRepository
from app.repositories.plot_repo import PlotRepository
from app.schemas.decision import CardResponseRequest, OutcomeCreateRequest
from app.services.decision_service import DecisionService
from app.services.unit_converter import convert_to_hectares


class PendingActionService:
    def __init__(
        self,
        chat_repo: ChatRepository,
        plot_repo: PlotRepository,
        constraint_repo: ConstraintRepository,
        decision_repo: DecisionRepository,
        decision_service: DecisionService,
        settings: Settings,
    ) -> None:
        self.chat_repo = chat_repo
        self.plot_repo = plot_repo
        self.constraint_repo = constraint_repo
        self.decision_repo = decision_repo
        self.decision_service = decision_service
        self.settings = settings

    async def prepare(
        self,
        *,
        farmer_id: UUID,
        action_type: str,
        payload: dict[str, Any],
        summary_hi: str,
        summary_en: str,
    ) -> dict[str, Any]:
        expires_at = datetime.now(timezone.utc) + timedelta(seconds=self.settings.pending_action_ttl_seconds)
        return await self.chat_repo.create_pending_action(
            farmer_id=farmer_id,
            action_type=action_type,
            payload_json=payload,
            summary_hi=summary_hi,
            summary_en=summary_en,
            expires_at=expires_at,
        )

    async def confirm(self, farmer_id: UUID, action_id: UUID) -> dict[str, Any]:
        row = await self.chat_repo.get_pending_action_for_update(farmer_id, action_id)
        if not row:
            raise NotFoundError("Pending action not found.")
        if row["status"] != "pending":
            raise ConflictError(f"Action already {row['status']}.")
        if row["expires_at"] <= datetime.now(timezone.utc):
            await self.chat_repo.mark_pending_action_status(farmer_id, action_id, "expired")
            await self.chat_repo.conn.commit()
            raise AppError("ACTION_EXPIRED", "This confirmation expired. Please ask again.", status_code=410)

        payload = row["payload_json"]
        action_type = row["action_type"]
        result: Any = None

        if action_type == "record_constraint":
            expires_on = date.fromisoformat(str(payload["expires_on"])) if payload.get("expires_on") else today_ist() + timedelta(days=14)
            result = await self.constraint_repo.create(
                farmer_id=farmer_id,
                plot_id=UUID(str(payload["plot_id"])) if payload.get("plot_id") else None,
                ctype=payload["type"],
                detail=payload.get("detail") or {},
                expires_on=expires_on,
            )
            # Re-evaluate advice card automatically if a plot is targeted
            if payload.get("plot_id"):
                await self.decision_service.generate_card(
                    farmer_id,
                    UUID(str(payload["plot_id"])),
                    override_note=f"Updated after confirming constraint: {payload['type']}.",
                )
        elif action_type == "remove_constraint":
            cid = UUID(str(payload["constraint_id"]))
            removed = await self.constraint_repo.remove(farmer_id, cid)
            result = {"removed": removed, "constraint_id": str(cid)}
        elif action_type == "set_reminder":
            result = await self.decision_repo.create_reminder(
                {
                    "farmer_id": farmer_id,
                    "plot_id": UUID(str(payload["plot_id"])) if payload.get("plot_id") else None,
                    "recommendation_id": UUID(str(payload["recommendation_id"])) if payload.get("recommendation_id") else None,
                    "title": payload["title"],
                    "due_on": date.fromisoformat(str(payload["due_on"])),
                }
            )
        elif action_type == "add_plot":
            area_val = Decimal(str(payload["area_value"]))
            area_unit = payload.get("area_unit", "bigha")
            bigha_to_ha = Decimal(str(payload.get("bigha_to_ha", "0.253")))
            area_ha = convert_to_hectares(area_val, area_unit, bigha_to_ha)
            count = await self.plot_repo.count_plots(farmer_id)
            result = await self.plot_repo.create_plot(
                {
                    "farmer_id": farmer_id,
                    "name": payload["name"],
                    "district": payload.get("district", self.settings.default_district),
                    "lat": Decimal(str(self.settings.default_lat)),
                    "lon": Decimal(str(self.settings.default_lon)),
                    "location_accuracy": "approximate",
                    "crop": payload["crop"],
                    "variety": payload.get("variety"),
                    "sowing_date": date.fromisoformat(payload["sowing_date"]) if payload.get("sowing_date") else None,
                    "area_ha": area_ha,
                    "local_area_unit": area_unit,
                    "local_area_value": area_val,
                    "bigha_to_ha": bigha_to_ha if area_unit == "bigha" else None,
                    "quantity_q": Decimal(str(payload["quantity_q"])) if payload.get("quantity_q") is not None else None,
                    "irrigation_type": payload.get("irrigation_type", "unknown"),
                    "storage_access": payload.get("storage_access", "unknown"),
                    "min_acceptable_price_q": Decimal(str(payload["min_acceptable_price_q"])) if payload.get("min_acceptable_price_q") is not None else None,
                    "price_later_low_q": Decimal(str(payload["price_later_low_q"])) if payload.get("price_later_low_q") is not None else None,
                    "price_later_expected_q": Decimal(str(payload["price_later_expected_q"])) if payload.get("price_later_expected_q") is not None else None,
                    "price_later_high_q": Decimal(str(payload["price_later_high_q"])) if payload.get("price_later_high_q") is not None else None,
                    "cash_needed": Decimal(str(payload["cash_needed"])) if payload.get("cash_needed") is not None else None,
                    "cash_by": date.fromisoformat(payload["cash_by"]) if payload.get("cash_by") else None,
                    "is_harvested": bool(payload.get("is_harvested", False)),
                    "is_selected": count == 0,
                }
            )
        elif action_type == "update_plot":
            pid = UUID(str(payload["plot_id"]))
            existing = await self.plot_repo.get_plot(farmer_id, pid)
            if not existing:
                raise NotFoundError("Plot not found.")
            updated = {**existing}
            for key in ("name", "district", "variety", "irrigation_type", "storage_access", "is_harvested"):
                if key in payload and payload[key] is not None:
                    updated[key] = payload[key]
            if "crop" in payload and payload["crop"] is not None:
                crop_val = str(payload["crop"]).lower()
                if crop_val not in ("wheat", "paddy", "potato"):
                    raise AppError("INVALID_CROP", f"Unsupported crop: {crop_val}", status_code=400)
                updated["crop"] = crop_val
            for num_key in (
                "quantity_q", "min_acceptable_price_q", "cash_needed",
                "price_later_low_q", "price_later_expected_q", "price_later_high_q",
            ):
                if num_key in payload and payload[num_key] is not None:
                    updated[num_key] = Decimal(str(payload[num_key]))
            for date_key in ("sowing_date", "cash_by"):
                if date_key in payload and payload[date_key]:
                    updated[date_key] = date.fromisoformat(str(payload[date_key]))
            updated["plot_id"] = pid
            result = await self.plot_repo.update_plot(updated)
            await self.decision_service.generate_card(
                farmer_id,
                pid,
                override_note="Updated after confirmed plot change.",
            )
        elif action_type == "respond_to_card":
            req = CardResponseRequest.model_validate(payload["response"])
            result = await self.decision_service.respond_to_card(
                farmer_id, UUID(str(payload["recommendation_id"])), req
            )
        elif action_type == "record_outcome":
            req = OutcomeCreateRequest.model_validate(payload)
            result = await self.decision_service.record_outcome(farmer_id, req)

        await self.chat_repo.mark_pending_action_status(farmer_id, action_id, "confirmed")
        return {"action_id": str(action_id), "action_type": action_type, "status": "confirmed", "result": result}

    async def cancel(self, farmer_id: UUID, action_id: UUID) -> dict[str, Any]:
        row = await self.chat_repo.get_pending_action_for_update(farmer_id, action_id)
        if not row:
            raise NotFoundError("Pending action not found.")
        if row["status"] != "pending":
            raise ConflictError(f"Action already {row['status']}.")
        await self.chat_repo.mark_pending_action_status(farmer_id, action_id, "cancelled")
        return {"action_id": str(action_id), "status": "cancelled"}
