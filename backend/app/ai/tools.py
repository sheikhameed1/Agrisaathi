"""Validated AI tool declarations and safe dispatcher.

Security invariants:
- farmer_id ALWAYS comes from the authenticated session, NEVER from model args.
- Read tools execute immediately.
- Mutation tools ONLY create a pending_action (5-min expiry, single-use confirmation).
- NO tool exists for changing PIN, deleting data, logging out, or confirming pending actions.
"""

import logging
import math
import time
from datetime import date
from decimal import Decimal
from typing import Any
from uuid import UUID

from psycopg_pool import AsyncConnectionPool

from app.ai.rag import RagService
from app.clients.geocoding_client import (
    GeoapifyGeocodingClient,
    get_osrm_road_route,
    search_place_nominatim,
)
from app.clients.news_client import fetch_google_news_rss
from app.core.config import Settings
from app.core.time import today_ist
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
from app.services.geospatial import great_circle_distance_km
from app.services.market_weather_service import MarketWeatherService

logger = logging.getLogger("agrisaathi.ai.tools")

ALLOWED_SCREENS = {"market", "farm", "weather", "settings", "history", "schemes"}

TOOL_DECLARATIONS: list[dict[str, Any]] = [
    # --- Read tools (run immediately) ---
    {
        "name": "get_farm_profile",
        "description": "Get the selected plot profile, including saved latitude, longitude, and whether its location is approximate or phone GPS.",
        "parameters": {"type": "OBJECT", "properties": {}},
    },
    {
        "name": "get_current_device_location",
        "description": "Check or request the farmer's live phone GPS location when they ask if you can see their current location or want to use their exact live position.",
        "parameters": {"type": "OBJECT", "properties": {}},
    },
    {
        "name": "get_distance_from_farm",
        "description": "Find a named place in India and calculate driving road distance from the farmer's current device GPS (if shared) or saved farm coordinates.",
        "parameters": {
            "type": "OBJECT",
            "properties": {
                "place_name": {
                    "type": "STRING",
                    "description": "A destination, such as a town, market, village, or named landmark.",
                },
                "origin": {
                    "type": "STRING",
                    "description": "Use 'device' for the farmer's live phone location (default) or 'farm' for the saved plot.",
                },
            },
            "required": ["place_name"],
        },
    },
    {
        "name": "open_google_maps",
        "description": "Prepare a button to open Google Maps driving directions from the origin coordinates to the destination coordinates after the farmer confirms they want to go.",
        "parameters": {
            "type": "OBJECT",
            "properties": {
                "origin_lat": {"type": "NUMBER"},
                "origin_lon": {"type": "NUMBER"},
                "destination_lat": {"type": "NUMBER"},
                "destination_lon": {"type": "NUMBER"},
                "destination_name": {"type": "STRING"},
            },
            "required": [
                "origin_lat",
                "origin_lon",
                "destination_lat",
                "destination_lon",
                "destination_name",
            ],
        },
    },
    {
        "name": "search_latest_news",
        "description": "Search the web for latest news, government policy updates, or current events using Google Search grounding.",
        "parameters": {
            "type": "OBJECT",
            "properties": {
                "query": {"type": "STRING", "description": "News search query"},
                "region": {
                    "type": "STRING",
                    "description": "Optional region focus, default 'Uttar Pradesh, India'",
                },
            },
            "required": ["query"],
        },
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
                "district": {"type": "STRING", "description": "Uttar Pradesh district name; defaults to the selected plot's district"},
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
                "plot_id": {"type": "STRING", "description": "Optional plot UUID; defaults to selected plot"},
                "crop": {"type": "STRING", "description": "potato, wheat, or paddy"},
                "quantity_q": {"type": "NUMBER"},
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
        "description": "Prepare a pending confirmation card to update plot fields (crop, district, quantity, sowing date, min price, cash needed).",
        "parameters": {
            "type": "OBJECT",
            "properties": {
                "plot_id": {"type": "STRING"},
                "crop": {"type": "STRING", "description": "wheat, paddy, or potato"},
                "district": {"type": "STRING"},
                "sowing_date": {"type": "STRING", "description": "YYYY-MM-DD"},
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
        pool: AsyncConnectionPool | None = None,
        device_location: tuple[float, float] | None = None,
        llm: Any | None = None,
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
        self.pool = pool
        self.device_location = device_location
        self.llm = llm
        # Captured side effects to surface neatly to the UI
        self.generated_card: dict[str, Any] | None = None
        self.pending_actions: list[dict[str, Any]] = []
        self.navigate_to: str | None = None
        self.external_action: dict[str, str] | None = None
        self.request_location: bool = False
        self.sources: list[dict[str, Any]] = []

    async def execute(self, name: str, args: dict[str, Any]) -> dict[str, Any]:
        if self.pool is not None:
            return await self._execute_with_pool(name, args)
        return await self._execute_on_current_conn(name, args)

    async def _execute_with_pool(self, name: str, args: dict[str, Any]) -> dict[str, Any]:
        from app.repositories.domain_repos import (
            KnowledgeRepository,
            OutcomeRepository,
            SchemeRepository,
            WeatherRepository,
        )

        assert self.pool is not None
        start = time.perf_counter()
        status = "ok"
        error_text: str | None = None
        result: dict[str, Any]
        async with self.pool.connection() as conn:
            plot_repo = PlotRepository(conn)
            market_repo = MarketRepository(conn)
            weather_repo = WeatherRepository(conn)
            decision_repo = DecisionRepository(conn)
            constraint_repo = ConstraintRepository(conn)
            chat_repo = ChatRepository(conn)
            mw_svc = MarketWeatherService(market_repo, weather_repo, self.settings)
            decision_svc = DecisionService(
                plot_repo=plot_repo,
                market_repo=market_repo,
                weather_repo=weather_repo,
                decision_repo=decision_repo,
                constraint_repo=constraint_repo,
                outcome_repo=OutcomeRepository(conn),
                scheme_repo=SchemeRepository(conn),
                settings=self.settings,
            )
            action_svc = PendingActionService(
                chat_repo=chat_repo,
                plot_repo=plot_repo,
                constraint_repo=constraint_repo,
                decision_repo=decision_repo,
                decision_service=decision_svc,
                settings=self.settings,
            )
            rag_svc = RagService(KnowledgeRepository(conn), self.rag_svc.embedder, self.settings)
            scoped = ToolDispatcher(
                farmer_id=self.farmer_id,
                request_id=self.request_id,
                plot_repo=plot_repo,
                market_repo=market_repo,
                decision_repo=decision_repo,
                constraint_repo=constraint_repo,
                chat_repo=chat_repo,
                market_weather_svc=mw_svc,
                decision_svc=decision_svc,
                action_svc=action_svc,
                rag_svc=rag_svc,
                settings=self.settings,
                pool=None,
                device_location=self.device_location,
                llm=self.llm,
            )
            try:
                async with conn.transaction():
                    result = await scoped._dispatch(name, args)
                await conn.commit()
            except Exception as exc:
                await conn.rollback()
                status = "error"
                error_text = type(exc).__name__
                logger.warning("Tool %s failed (%s)", name, error_text)
                result = {"error": f"Could not complete {name}."}
            finally:
                if scoped.generated_card is not None:
                    self.generated_card = scoped.generated_card
                if scoped.pending_actions:
                    self.pending_actions.extend(scoped.pending_actions)
                if scoped.navigate_to is not None:
                    self.navigate_to = scoped.navigate_to
                if scoped.external_action is not None:
                    self.external_action = scoped.external_action
                if scoped.request_location:
                    self.request_location = True
                if scoped.sources:
                    self.sources.extend(scoped.sources)
                latency_ms = int((time.perf_counter() - start) * 1000)
                try:
                    await chat_repo.log_tool_call(
                        farmer_id=self.farmer_id,
                        request_id=self.request_id,
                        tool_name=name,
                        args_json=args,
                        result_status=status,
                        latency_ms=latency_ms,
                        error_text=error_text,
                    )
                    await conn.commit()
                except Exception:
                    logger.debug("Failed to persist tool log for %s", name)
        return result

    async def _execute_on_current_conn(self, name: str, args: dict[str, Any]) -> dict[str, Any]:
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

        if name == "get_current_device_location":
            if self.device_location is not None:
                return {
                    "available": True,
                    "lat": float(self.device_location[0]),
                    "lon": float(self.device_location[1]),
                }
            self.request_location = True
            return {
                "available": False,
                "status": "requesting_from_device",
                "instruction": "Live GPS is being requested from the farmer's phone right now. Reply in one short sentence saying you are fetching their location.",
            }

        if name == "get_distance_from_farm":
            plot = await self.plot_repo.get_selected_plot(self.farmer_id)
            requested_origin = str(args.get("origin") or "device").strip().lower()
            use_device = requested_origin != "farm" and self.device_location is not None

            if requested_origin != "farm" and self.device_location is None:
                self.request_location = True
                return {
                    "available": False,
                    "status": "requesting_from_device",
                    "instruction": "Live phone GPS is being requested right now. Do NOT guess any distance; tell the farmer in one short sentence that you are fetching their live location.",
                }

            if use_device:
                assert self.device_location is not None
                origin_lat, origin_lon = float(self.device_location[0]), float(self.device_location[1])
                origin_type = "device_gps"
                location_accuracy = "gps"
            elif plot:
                origin_lat, origin_lon = float(plot["lat"]), float(plot["lon"])
                origin_type = "saved_farm"
                location_accuracy = str(plot.get("location_accuracy", "approximate"))
            else:
                return {
                    "error": "No device GPS or selected farm location is available. Ask the farmer to share GPS location."
                }

            place_name = str(args.get("place_name") or "").strip()
            if not place_name or len(place_name) > 120:
                return {"error": "Provide a destination name up to 120 characters."}

            # Do not force the saved farm's district onto live device GPS queries (farmer may be in another city).
            district = "" if use_device else (str(plot["district"]) if plot else self.settings.default_district)
            destination: dict[str, Any] | None = None
            used_provider = "OpenStreetMap Nominatim & OSRM"

            if self.settings.geoapify_api_key.strip():
                geocoder = GeoapifyGeocodingClient(self.settings.geoapify_api_key)
                try:
                    destination = await geocoder.search_place(place_name, district or self.settings.default_district)
                    if destination is not None:
                        used_provider = "Geoapify; © OpenStreetMap contributors"
                except Exception as exc:
                    logger.warning("Geoapify search failed (%s); falling back to Nominatim", type(exc).__name__)

            if destination is None:
                destination = await search_place_nominatim(
                    place_name,
                    district,
                    bias_lat=origin_lat if use_device else None,
                    bias_lon=origin_lon if use_device else None,
                )
                if destination is None and district:
                    destination = await search_place_nominatim(place_name, "")

            if destination is None:
                return {"error": "The destination could not be found. Ask for a more specific place name."}

            route: dict[str, Any] | None = None
            if self.settings.geoapify_api_key.strip():
                route = await GeoapifyGeocodingClient(self.settings.geoapify_api_key).get_road_route(
                    origin_lat,
                    origin_lon,
                    destination["lat"],
                    destination["lon"],
                )
            if route is None:
                route = await get_osrm_road_route(
                    origin_lat,
                    origin_lon,
                    destination["lat"],
                    destination["lon"],
                )

            self.sources.extend(
                [
                    {
                        "name": "© OpenStreetMap contributors",
                        "url": "https://www.openstreetmap.org/copyright",
                    },
                ]
            )
            if route is not None:
                distance_km = route["distance_km"]
                duration_min = route["duration_min"]
                distance_type = "road distance (driving)"
            else:
                distance_km = round(
                    great_circle_distance_km(
                        origin_lat,
                        origin_lon,
                        destination["lat"],
                        destination["lon"],
                    ),
                    1,
                )
                duration_min = None
                distance_type = "straight-line fallback (road route unavailable)"

            return {
                "destination": destination["formatted"],
                "origin_lat": origin_lat,
                "origin_lon": origin_lon,
                "destination_lat": destination["lat"],
                "destination_lon": destination["lon"],
                "origin_type": origin_type,
                "distance_km": distance_km,
                "duration_min": duration_min,
                "distance_type": distance_type,
                "farm_location_accuracy": location_accuracy,
                "geocoding_attribution": used_provider,
            }

        if name == "open_google_maps":
            try:
                o_lat = float(args["origin_lat"])
                o_lon = float(args["origin_lon"])
                d_lat = float(args["destination_lat"])
                d_lon = float(args["destination_lon"])
            except (KeyError, TypeError, ValueError):
                return {"error": "Valid origin and destination coordinates are required."}

            coords_ok = all(math.isfinite(v) for v in (o_lat, o_lon, d_lat, d_lon))
            if not (coords_ok and -90 <= o_lat <= 90 and -90 <= d_lat <= 90 and -180 <= o_lon <= 180 and -180 <= d_lon <= 180):
                return {"error": "Coordinates are out of valid range."}

            dest_name = str(args.get("destination_name") or "Destination").strip()[:120]
            maps_url = (
                f"https://www.google.com/maps/dir/?api=1"
                f"&origin={o_lat:.6f},{o_lon:.6f}"
                f"&destination={d_lat:.6f},{d_lon:.6f}"
                f"&travelmode=driving"
            )
            self.external_action = {
                "type": "google_maps",
                "label": dest_name,
                "url": maps_url,
            }
            return {"ready": True, "destination": dest_name, "maps_url": maps_url}

        if name == "search_latest_news":
            query = str(args.get("query") or "").strip()
            if not query or len(query) > 200:
                return {"error": "Provide a search query up to 200 characters."}
            region = str(args.get("region") or "Uttar Pradesh, India").strip()[:80]
            res: dict[str, Any] | None = None
            if self.llm is not None and hasattr(self.llm, "search_web"):
                try:
                    res = await self.llm.search_web(query=query, region=region)
                except Exception as exc:
                    logger.warning("Gemini search_web failed (%s); falling back to Google News RSS", type(exc).__name__)
            if res is None or not str(res.get("summary") or "").strip():
                res = await fetch_google_news_rss(query=query, region=region)
            for src in res.get("sources") or []:
                self.sources.append(src)
            return res

        if name == "list_plots":
            plots = await self.plot_repo.list_plots(self.farmer_id)
            return {"plots": plots}

        if name in {"get_market_prices", "compare_markets"}:
            plot_repo = getattr(self, "plot_repo", None)
            plot = await plot_repo.get_selected_plot(self.farmer_id) if plot_repo is not None else None
            commodity = args.get("commodity") or (plot["crop"] if plot else None)
            district = args.get("district") or (plot["district"] if plot else self.settings.default_district)
            prices = await self.market_weather_svc.get_prices(
                district=district,
                commodity=commodity,
                refresh=True,
            )
            for p in prices[:3]:
                self.sources.append(
                    {"name": f"{p['market_name']} ({p['source']})", "date": str(p["price_date"])}
                )
            if name == "compare_markets":
                cfg = await self.plot_repo.get_crop_config(str(commodity).lower()) if commodity else None
                comm_pct = Decimal(str(cfg["default_commission_pct"])) if cfg else Decimal("0")
                load_q = Decimal(str(cfg["default_loading_q"])) if cfg else Decimal("25")
                trans_q = Decimal(str(cfg["default_transport_q"])) if cfg else Decimal("30")
                ranked = []
                for p in prices:
                    modal = Decimal(str(p["modal_price"]))
                    net_q = modal - (modal * comm_pct / Decimal("100")) - load_q - trans_q
                    ranked.append(
                        {
                            **p,
                            "distance_km": None,
                            "transport_cost_q": str(trans_q),
                            "estimated_take_home_q": str(net_q.quantize(Decimal("0.01"))),
                        }
                    )
                ranked.sort(key=lambda r: (bool(r.get("is_stale")), -Decimal(r["estimated_take_home_q"])))
                return {"prices": ranked, "district": district}
            return {"prices": prices, "district": district}

        if name == "get_weather":
            plot = await self.plot_repo.get_selected_plot(self.farmer_id)
            district = plot["district"] if plot else self.settings.default_district
            lat = float(plot["lat"]) if plot and plot.get("lat") is not None else self.settings.default_lat
            lon = float(plot["lon"]) if plot and plot.get("lon") is not None else self.settings.default_lon
            wx = await self.market_weather_svc.get_weather(district=district, lat=lat, lon=lon)
            wx["location_accuracy"] = (
                plot.get("location_accuracy", "approximate") if plot else "approximate"
            )
            snap = wx.get("snapshot")
            if snap:
                self.sources.append({"name": snap["source"], "date": str(snap["fetched_at"].date())})
            return wx

        if name == "calculate_sell_or_store":
            crop = str(args["crop"]).lower()
            plot = None
            if args.get("plot_id"):
                try:
                    plot = await self.plot_repo.get_plot(self.farmer_id, UUID(str(args["plot_id"])))
                except (ValueError, TypeError):
                    plot = None
            if plot is None:
                plot = await self.plot_repo.get_selected_plot(self.farmer_id)
            cfg = await self.plot_repo.get_crop_config(crop)
            msp_row = await self.market_repo.get_latest_msp(crop) if (cfg and cfg["supports_msp"]) else None
            plot_matches_crop = plot is not None and plot.get("crop") == crop
            eligible_cold = (
                bool(cfg and cfg["supports_cold_storage"])
                and plot_matches_crop
                and plot.get("storage_access") == "private_cold_storage"
            )
            min_acc = args.get("min_acceptable_take_home_q")
            if min_acc is None and plot_matches_crop:
                min_acc = plot.get("min_acceptable_price_q")
            cash_needed_val = args.get("cash_needed")
            if cash_needed_val is None and plot_matches_crop:
                cash_needed_val = plot.get("cash_needed")
            inp = CalculatorInput(
                plot_id=plot["id"] if plot_matches_crop else None,
                crop=crop,  # type: ignore[arg-type]
                quantity_q=Decimal(str(args["quantity_q"])),
                price_now_q=Decimal(str(args["price_now_q"])),
                price_later_low_q=(
                    Decimal(str(plot["price_later_low_q"]))
                    if plot_matches_crop and plot.get("price_later_low_q") is not None
                    else None
                ),
                price_later_expected_q=(
                    Decimal(str(plot["price_later_expected_q"]))
                    if plot_matches_crop and plot.get("price_later_expected_q") is not None
                    else None
                ),
                price_later_high_q=(
                    Decimal(str(plot["price_later_high_q"]))
                    if plot_matches_crop and plot.get("price_later_high_q") is not None
                    else None
                ),
                commission_pct=Decimal(str(cfg["default_commission_pct"])) if cfg else Decimal("0"),
                min_acceptable_take_home_q=Decimal(str(min_acc)) if min_acc is not None else None,
                storage_rent_q=Decimal(
                    str(args.get("storage_rent_q", cfg["default_storage_rent_q"] if cfg else 0))
                ),
                loss_pct=Decimal(str(cfg["default_loss_pct"] if cfg else 5)),
                loading_weighing_q=Decimal(str(cfg["default_loading_q"] if cfg else 25)),
                transport_q=Decimal(str(cfg["default_transport_q"] if cfg else 30)),
                eligible_private_cold_storage=eligible_cold,
                cash_needed=Decimal(str(cash_needed_val)) if cash_needed_val is not None else None,
                cash_by=plot.get("cash_by") if plot_matches_crop else None,
                msp_price_q=Decimal(str(msp_row["price_per_q"])) if msp_row else None,
                procurement_open=bool(msp_row["procurement_open"]) if msp_row else False,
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
            plot = await self.plot_repo.get_selected_plot(self.farmer_id)
            district = plot["district"] if plot else self.settings.default_district
            crop = args.get("crop") or (plot["crop"] if plot else None)
            res = await self.rag_svc.search(
                query=str(args["query"]),
                district=district,
                crop=crop,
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
                if expires_on < today_ist():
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
            if due_on < today_ist():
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
            changes: dict[str, dict[str, Any]] = {}
            for k, v in args.items():
                if k == "plot_id":
                    continue
                old_v = existing.get(k)
                if str(old_v) != str(v):
                    changes[k] = {"old": old_v, "new": v}
            payload = {**args, "changes": changes}
            change_summary = ", ".join(f"{k}: {c['old']} -> {c['new']}" for k, c in changes.items()) or "no changes"
            pa = await self.action_svc.prepare(
                farmer_id=self.farmer_id,
                action_type="update_plot",
                payload=payload,
                summary_hi=f"खेत विवरण बदलें ({change_summary})",
                summary_en=f"Confirm plot changes ({change_summary})",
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
