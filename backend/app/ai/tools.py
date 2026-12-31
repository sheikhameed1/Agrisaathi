"""Validated AI tool declarations and safe dispatcher.

Security invariants:
- farmer_id ALWAYS comes from the authenticated session, NEVER from model args.
- Read tools execute immediately.
- Mutation tools ONLY create a pending_action (5-min expiry, single-use confirmation).
- NO tool exists for changing PIN, deleting data, logging out, or confirming pending actions.
"""

import logging
import time
from datetime import date
from decimal import Decimal
from typing import Any
from uuid import UUID

from app.ai.rag import RagService
from app.core.config import Settings
from app.repositories.domain_repos import (
    ChatRepository,
    ConstraintRepository,
    DecisionRepository,
    MarketRepository,
)
from app.repositories.plot_repo import PlotRepository
from app.schemas.market import CalculatorInput
from app.services.action_service import PendingActionService
from app.services.calculator_service import calculate_sell_or_store
from app.services.decision_service import DecisionService
from app.services.market_weather_service import MarketWeatherService

logger = logging.getLogger("agrisaathi.ai.tools")

ALLOWED_SCREENS = {"market", "farm", "weather", "settings", "history", "schemes"}

TOOL_DECLARATIONS: list[dict[str, Any]] = [
    # --- Read tools (run immediately) ---
    {
        "name": "get_farm_profile",
        "description": "Get the farmer's selected plot profile and preferences.",
        "parameters": {"type": "OBJECT", "properties": {}},
    },
    {
        "name": "list_plots",
        "description": "List all plots belonging to the current farmer.",
        "parameters": {"type": "OBJECT", "properties": {}},
    },
    {
        "name": "get_market_prices",
        "description": "Get saved mandi min/modal/max prices for a commodity and district with date and staleness.",
        "parameters": {
            "type": "OBJECT",
            "properties": {
                "commodity": {"type": "STRING", "description": "Crop name: potato, wheat, or paddy"},
                "district": {"type": "STRING", "description": "District name, default Kanpur Dehat"},
            },
        },
    },
    {
        "name": "compare_markets",
        "description": "Compare saved mandi prices across markets for a crop.",
        "parameters": {
            "type": "OBJECT",
            "properties": {"commodity": {"type": "STRING"}},
            "required": ["commodity"],
        },
    },
    {
        "name": "get_weather",
        "description": "Get latest weather forecast and irrigation/spray suitability rules (Open-Meteo, non-government).",
        "parameters": {"type": "OBJECT", "properties": {}},
    },
    {
        "name": "calculate_sell_or_store",
        "description": "Run the deterministic Sell / Store / Wait / MSP calculator with explicit cost lines.",
        "parameters": {
            "type": "OBJECT",
            "properties": {
                "crop": {"type": "STRING", "description": "potato, wheat, or paddy"},
                "quantity_q": {"type": "NUMBER"},
                "sowing_date": {"type": "STRING", "description": "YYYY-MM-DD"},
                "price_now_q": {"type": "NUMBER"},
                "min_acceptable_take_home_q": {"type": "NUMBER"},
                "storage_rent_q": {"type": "NUMBER"},
                "cash_needed": {"type": "NUMBER"},
            },
            "required": ["crop", "quantity_q", "price_now_q"],
        },
    },
    {
        "name": "get_advice_card",
        "description": "Generate a fresh explainable Decision Card only when the farmer asks for a card or sell/store advice.",
        "parameters": {
            "type": "OBJECT",
            "properties": {"plot_id": {"type": "STRING"}},
        },
    },
    {
        "name": "get_past_decisions",
        "description": "Fetch recent decision cards and the farmer's responses/reasons.",
        "parameters": {
            "type": "OBJECT",
            "properties": {"limit": {"type": "INTEGER"}},
        },
    },
    {
        "name": "list_constraints",
        "description": "List the farmer's active constraints (cash needed, equipment/storage/labour unavailable).",
        "parameters": {"type": "OBJECT", "properties": {}},
    },
    {
        "name": "list_reminders",
        "description": "List open reminders for the farmer.",
        "parameters": {"type": "OBJECT", "properties": {}},
    },
    {
        "name": "get_procurement_info",
        "description": "Get stored MSP rate and procurement window status for wheat or paddy.",
        "parameters": {
            "type": "OBJECT",
            "properties": {"crop": {"type": "STRING"}},
            "required": ["crop"],
        },
    },
    {
        "name": "match_schemes",
        "description": "Check potentially relevant UP agricultural schemes for the farmer's selected plot.",
        "parameters": {"type": "OBJECT", "properties": {}},
    },
    {
        "name": "search_knowledge",
        "description": "Search approved official agricultural advisories (RAG over pgvector) with citations and dates.",
        "parameters": {
            "type": "OBJECT",
            "properties": {
                "query": {"type": "STRING"},
                "crop": {"type": "STRING"},
            },
            "required": ["query"],
        },
    },
    # --- Mutation tools (ONLY create pending_actions awaiting explicit user confirmation) ---
    {
        "name": "record_constraint",
        "description": "Prepare a pending confirmation card to store a farmer constraint (e.g., cash_needed, equipment_unavailable, storage_unavailable, labour_unavailable).",
        "parameters": {
            "type": "OBJECT",
            "properties": {
                "type": {"type": "STRING"},
                "note": {"type": "STRING"},
                "amount": {"type": "NUMBER"},
                "expires_on": {"type": "STRING", "description": "YYYY-MM-DD"},
                "plot_id": {"type": "STRING"},
            },
            "required": ["type", "note"],
        },
    },
    {
        "name": "set_reminder",
        "description": "Prepare a pending confirmation card to set a reminder date.",
        "parameters": {
            "type": "OBJECT",
            "properties": {
                "title": {"type": "STRING"},
                "due_on": {"type": "STRING", "description": "YYYY-MM-DD"},
            },
            "required": ["title", "due_on"],
        },
    },
    {
        "name": "update_plot",
        "description": "Prepare a pending confirmation card to update plot fields (quantity, sowing date, min price, cash needed).",
        "parameters": {
            "type": "OBJECT",
            "properties": {
                "plot_id": {"type": "STRING"},
                "quantity_q": {"type": "NUMBER"},
                "min_acceptable_price_q": {"type": "NUMBER"},
                "cash_needed": {"type": "NUMBER"},
                "cash_by": {"type": "STRING"},
                "is_harvested": {"type": "BOOLEAN"},
                "price_later_low_q": {"type": "NUMBER"},
                "price_later_expected_q": {"type": "NUMBER"},
                "price_later_high_q": {"type": "NUMBER"},
            },
            "required": ["plot_id"],
        },
    },
    # --- Screen navigation ---
    {
        "name": "open_screen",
        "description": "Suggest opening a dedicated app screen (market, farm, weather, settings, history, schemes).",
        "parameters": {
            "type": "OBJECT",
            "properties": {"screen": {"type": "STRING"}},
            "required": ["screen"],
        },
    },
]


class ToolDispatcher:
    def __init__(
        self,
        *,
        farmer_id: UUID,
        request_id: str,
        plot_repo: PlotRepository,
        market_repo: MarketRepository,
        decision_repo: DecisionRepository,
        constraint_repo: ConstraintRepository,
        chat_repo: ChatRepository,
        market_weather_svc: MarketWeatherService,
        decision_svc: DecisionService,
        action_svc: PendingActionService,
        rag_svc: RagService,
        settings: Settings,
    ) -> None:
        self.farmer_id = farmer_id
        self.request_id = request_id
        self.plot_repo = plot_repo
        self.market_repo = market_repo
        self.decision_repo = decision_repo
        self.constraint_repo = constraint_repo
        self.chat_repo = chat_repo
        self.market_weather_svc = market_weather_svc
        self.decision_svc = decision_svc
        self.action_svc = action_svc
        self.rag_svc = rag_svc
        self.settings = settings
        # Captured side effects to surface neatly to the UI
        self.generated_card: dict[str, Any] | None = None
        self.pending_actions: list[dict[str, Any]] = []
        self.navigate_to: str | None = None
        self.sources: list[dict[str, Any]] = []

    async def execute(self, name: str, args: dict[str, Any]) -> dict[str, Any]:
        start = time.perf_counter()
        status = "ok"
        error_text: str | None = None
        try:
            conn = getattr(self.chat_repo, "conn", None)
            if conn is not None:
                async with conn.transaction():
                    result = await self._dispatch(name, args)
            else:
                result = await self._dispatch(name, args)
            return result
        except Exception as exc:
            status = "error"
            error_text = type(exc).__name__
            logger.warning("Tool %s failed (%s)", name, error_text)
            return {"error": f"Could not complete {name}."}
        finally:
            latency_ms = int((time.perf_counter() - start) * 1000)
            try:
                await self.chat_repo.log_tool_call(
                    farmer_id=self.farmer_id,
                    request_id=self.request_id,
                    tool_name=name,
                    args_json=args,
                    result_status=status,
                    latency_ms=latency_ms,
                    error_text=error_text,
                )
            except Exception:
                logger.debug("Failed to persist tool log for %s", name)

    async def _dispatch(self, name: str, args: dict[str, Any]) -> dict[str, Any]:
        if name == "get_farm_profile":
            plot = await self.plot_repo.get_selected_plot(self.farmer_id)
            return {"selected_plot": plot or {}}

        if name == "list_plots":
            plots = await self.plot_repo.list_plots(self.farmer_id)
            return {"plots": plots}

        if name in {"get_market_prices", "compare_markets"}:
            commodity = args.get("commodity")
            district = args.get("district") or self.settings.default_district
            prices = await self.market_weather_svc.get_prices(
                district=district,
                commodity=commodity,
                refresh=True,
            )
            for p in prices[:3]:
                self.sources.append(
                    {"name": f"{p['market_name']} ({p['source']})", "date": str(p["price_date"])}
                )
            return {"prices": prices}

        if name == "get_weather":
            wx = await self.market_weather_svc.get_weather(district=self.settings.default_district)
            snap = wx.get("snapshot")
            if snap:
                self.sources.append({"name": snap["source"], "date": str(snap["fetched_at"].date())})
            return wx

        if name == "calculate_sell_or_store":
            crop = str(args["crop"]).lower()
            cfg = await self.plot_repo.get_crop_config(crop)
            inp = CalculatorInput(
                crop=crop,  # type: ignore[arg-type]
                quantity_q=Decimal(str(args["quantity_q"])),
                price_now_q=Decimal(str(args["price_now_q"])),
                min_acceptable_take_home_q=(
                    Decimal(str(args["min_acceptable_take_home_q"]))
                    if args.get("min_acceptable_take_home_q") is not None
                    else None
                ),
                storage_rent_q=Decimal(
                    str(args.get("storage_rent_q", cfg["default_storage_rent_q"] if cfg else 0))
                ),
                loss_pct=Decimal(str(cfg["default_loss_pct"] if cfg else 5)),
                loading_weighing_q=Decimal(str(cfg["default_loading_q"] if cfg else 25)),
                transport_q=Decimal(str(cfg["default_transport_q"] if cfg else 30)),
                cash_needed=Decimal(str(args["cash_needed"])) if args.get("cash_needed") else None,
            )
            res = calculate_sell_or_store(inp, store_advantage_pct=Decimal(str(self.settings.store_advantage_pct)))
            return res.model_dump(mode="json")

        if name == "get_advice_card":
            pid = UUID(args["plot_id"]) if args.get("plot_id") else None
            card = await self.decision_svc.generate_card(self.farmer_id, pid)
            self.generated_card = card
            return card

        if name == "get_past_decisions":
            limit = min(int(args.get("limit") or 5), 15)
            rows = await self.decision_repo.list_history(self.farmer_id, limit=limit)
            return {"history": rows}

        if name == "list_constraints":
            rows = await self.constraint_repo.list_active(self.farmer_id)
            return {"constraints": rows}

        if name == "list_reminders":
            rows = await self.decision_repo.list_reminders(self.farmer_id, only_open=True)
            return {"reminders": rows}

        if name == "get_procurement_info":
            crop = str(args["crop"]).lower()
            msp = await self.market_repo.get_latest_msp(crop)
            return {"msp": msp or "No MSP procurement data stored for this crop."}

        if name == "match_schemes":
            matches = await self.decision_svc.match_schemes(self.farmer_id)
            return {"schemes": matches}

        if name == "search_knowledge":
            res = await self.rag_svc.search(
                query=str(args["query"]),
                district=self.settings.default_district,
                crop=args.get("crop"),
            )
            for p in res.get("passages", []):
                self.sources.append(
                    {"name": f"{p['title']} ({p['publisher']})", "date": p.get("issue_date")}
                )
            return res

        # --- Mutation tools: ONLY prepare pending_actions ---
        if name == "record_constraint":
            allowed_types = {"cash_needed", "equipment_unavailable", "storage_unavailable", "labour_unavailable", "other"}
            if args.get("type") not in allowed_types:
                return {"error": "Unknown constraint type."}
            if args.get("amount") is not None and Decimal(str(args["amount"])) < 0:
                return {"error": "Negative amounts are not allowed."}
            if args.get("expires_on"):
                try:
                    expires_on = date.fromisoformat(str(args["expires_on"]))
                except ValueError:
                    return {"error": "Invalid expiry date."}
                if expires_on < date.today():
                    return {"error": "Expiry date cannot be in the past."}
            detail: dict[str, Any] = {"note": str(args.get("note", ""))}
            if args.get("amount") is not None:
                detail["amount"] = args["amount"]
            payload = {
                "type": args["type"],
                "detail": detail,
                "expires_on": args.get("expires_on"),
                "plot_id": args.get("plot_id"),
            }
            pa = await self.action_svc.prepare(
                farmer_id=self.farmer_id,
                action_type="record_constraint",
                payload=payload,
                summary_hi=f"नई स्थिति सहेजें: {detail['note']} ({args['type']})",
                summary_en=f"Save constraint: {detail['note']} ({args['type']})",
            )
            self.pending_actions.append(pa)
            return {"status": "pending_confirmation", "pending_action_id": str(pa["id"]), "note": "Ask the farmer to tap Confirm."}

        if name == "set_reminder":
            try:
                due_on = date.fromisoformat(str(args["due_on"]))
            except (KeyError, ValueError):
                return {"error": "Invalid reminder date."}
            if due_on < date.today():
                return {"error": "Reminder date cannot be in the past."}
            payload = {"title": str(args["title"])[:160], "due_on": str(args["due_on"])}
            pa = await self.action_svc.prepare(
                farmer_id=self.farmer_id,
                action_type="set_reminder",
                payload=payload,
                summary_hi=f"रिमाइंडर सेट करें: {payload['title']} ({payload['due_on']})",
                summary_en=f"Set reminder: {payload['title']} on {payload['due_on']}",
            )
            self.pending_actions.append(pa)
            return {"status": "pending_confirmation", "pending_action_id": str(pa["id"])}

        if name == "update_plot":
            try:
                pid = UUID(str(args["plot_id"]))
            except (KeyError, ValueError, TypeError):
                return {"error": "Invalid plot ID."}
            existing = await self.plot_repo.get_plot(self.farmer_id, pid)
            if not existing:
                return {"error": "Plot not found for this farmer."}
            for key in (
                "quantity_q", "min_acceptable_price_q", "cash_needed",
                "price_later_low_q", "price_later_expected_q", "price_later_high_q",
            ):
                if args.get(key) is not None and Decimal(str(args[key])) < 0:
                    return {"error": "Negative numbers are not allowed."}
            for key in ("cash_by", "sowing_date"):
                if args.get(key):
                    try:
                        date.fromisoformat(str(args[key]))
                    except ValueError:
                        return {"error": f"Invalid date for {key}."}
            pa = await self.action_svc.prepare(
                farmer_id=self.farmer_id,
                action_type="update_plot",
                payload=args,
                summary_hi="पुराने और नए खेत विवरण की पुष्टि करें",
                summary_en="Confirm old vs new plot details",
            )
            self.pending_actions.append(pa)
            return {"status": "pending_confirmation", "pending_action_id": str(pa["id"])}

        if name == "open_screen":
            screen = str(args.get("screen", "")).lower()
            if screen in ALLOWED_SCREENS:
                self.navigate_to = screen
                return {"navigate_to": screen}
            return {"error": f"Unknown screen '{screen}'"}

        return {"error": f"Tool '{name}' is not allowed."}
