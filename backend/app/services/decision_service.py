"""Market, Weather, Decision Engine, Alert, Scheme, and Outcome services.

All manual REST endpoints AND AI chat tools call these exact same services,
so the app remains fully functional even when Gemini is unavailable.
"""

import logging
from datetime import date, datetime, timedelta, timezone

from app.core.time import today_ist
from decimal import Decimal
from typing import Any
from uuid import UUID

from app.core.config import Settings
from app.core.exceptions import NotFoundError
from app.repositories.domain_repos import (
    ConstraintRepository,
    DecisionRepository,
    MarketRepository,
    OutcomeRepository,
    SchemeRepository,
    WeatherRepository,
)
from app.repositories.plot_repo import PlotRepository
from app.schemas.decision import CardResponseRequest, OutcomeCreateRequest
from app.schemas.market import CalculatorInput
from app.services.calculator_service import calculate_sell_or_store
from app.services.field_rules_service import (
    compute_confidence,
    evaluate_field_rules,
    is_price_stale,
)

logger = logging.getLogger("agrisaathi.services.decisions")


class DecisionService:
    def __init__(
        self,
        plot_repo: PlotRepository,
        market_repo: MarketRepository,
        weather_repo: WeatherRepository,
        decision_repo: DecisionRepository,
        constraint_repo: ConstraintRepository,
        outcome_repo: OutcomeRepository,
        scheme_repo: SchemeRepository,
        settings: Settings,
    ) -> None:
        self.plot_repo = plot_repo
        self.market_repo = market_repo
        self.weather_repo = weather_repo
        self.decision_repo = decision_repo
        self.constraint_repo = constraint_repo
        self.outcome_repo = outcome_repo
        self.scheme_repo = scheme_repo
        self.settings = settings

    async def _resolve_plot(self, farmer_id: UUID, plot_id: UUID | None) -> dict[str, Any]:
        if plot_id is not None:
            plot = await self.plot_repo.get_plot(farmer_id, plot_id)
            if not plot:
                raise NotFoundError("Plot not found.")
            return plot
        selected = await self.plot_repo.get_selected_plot(farmer_id)
        if selected:
            return selected
        plots = await self.plot_repo.list_plots(farmer_id)
        if not plots:
            raise NotFoundError("No plot found. Please add a plot first.")
        return plots[0]

    async def generate_card(
        self,
        farmer_id: UUID,
        plot_id: UUID | None = None,
        *,
        parent_id: UUID | None = None,
        override_note: str | None = None,
    ) -> dict[str, Any]:
        plot = await self._resolve_plot(farmer_id, plot_id)
        crop_cfg = await self.plot_repo.get_crop_config(plot["crop"])
        constraints = await self.constraint_repo.list_active(farmer_id, plot["id"])

        # Pull active constraints into effective decision inputs
        cash_needed = plot.get("cash_needed")
        cash_by = plot.get("cash_by")
        storage_blocked = False
        equipment_blocked = False
        constraint_notes: list[str] = []

        for c in constraints:
            ctype = c["type"]
            detail = c.get("detail") or {}
            if ctype == "cash_needed":
                amt = detail.get("amount")
                if amt is not None:
                    amt_dec = Decimal(str(amt))
                    cash_needed = max(cash_needed, amt_dec) if cash_needed else amt_dec
                if detail.get("by_date"):
                    cash_by = date.fromisoformat(str(detail["by_date"]))
                constraint_notes.append(f"Active constraint: cash needed Rs {cash_needed} (expires {c['expires_on']}).")
            elif ctype == "storage_unavailable":
                storage_blocked = True
                constraint_notes.append("Active constraint: storage unavailable.")
            elif ctype == "equipment_unavailable":
                equipment_blocked = True
                constraint_notes.append(f"Active constraint: equipment unavailable ({detail.get('item', 'pump/sprayer')}).")
            elif ctype == "labour_unavailable":
                constraint_notes.append("Active constraint: labour unavailable.")
            else:
                constraint_notes.append(f"Active constraint: {detail.get('note', ctype)}.")

        today = today_ist()
        commodity_name = crop_cfg["agmarknet_commodity"] if crop_cfg else plot["crop"]

        # Branch: Harvested plot -> Sell / Store / Wait / MSP card
        if plot.get("is_harvested"):
            prices = await self.market_repo.list_latest_prices(
                district=plot["district"], commodity=plot["crop"]
            )
            if not prices:
                prices = await self.market_repo.list_latest_prices(
                    district=self.settings.default_district, commodity=commodity_name.split("(")[0]
                )
            variety_matched = False
            best_price = None
            if prices:
                plot_variety = (plot.get("variety") or "").strip().lower()
                if plot_variety:
                    matching_var = [
                        p for p in prices
                        if plot_variety in (p.get("variety") or "").lower()
                    ]
                    if matching_var:
                        best_price = max(matching_var, key=lambda p: p["modal_price"])
                        variety_matched = True
                if best_price is None:
                    best_price = max(prices, key=lambda p: p["modal_price"])
            msp_row = await self.market_repo.get_latest_msp(plot["crop"]) if (crop_cfg and crop_cfg["supports_msp"]) else None

            missing: list[str] = []
            stale_or_est: list[str] = []
            if not plot.get("quantity_q") or Decimal(str(plot["quantity_q"])) <= 0:
                missing.append("quantity_q")
            if not best_price:
                missing.append("market_price")
            else:
                if is_price_stale(best_price["price_date"], self.settings.price_stale_days, today):
                    stale_or_est.append(f"mandi price from {best_price['price_date']} (stale)")
                if best_price.get("is_demo"):
                    stale_or_est.append("DEMO market price")
                if plot.get("variety") and not variety_matched:
                    stale_or_est.append("general mandi variety (not variety-specific)")
            if not plot.get("min_acceptable_price_q"):
                stale_or_est.append("minimum acceptable price not set")

            confidence, confidence_why = compute_confidence(
                missing_required=missing, stale_or_estimated=stale_or_est
            )

            reasons: list[str] = []
            sources: list[dict[str, Any]] = []
            if override_note:
                reasons.append(override_note)
            reasons.extend(constraint_notes)

            calc_dump: dict[str, Any] = {}
            action = "needs_data"
            title_hi = "और जानकारी चाहिए"
            title_en = "More details needed"
            trade_off = None
            what_changes = "Update quantity, mandi prices, or minimum acceptable take-home."

            if best_price and plot.get("quantity_q") and Decimal(str(plot["quantity_q"])) > 0:
                sources.append(
                    {
                        "name": f"{best_price['market_name']} ({best_price['source']})",
                        "date": str(best_price["price_date"]),
                        "url": best_price.get("source_url"),
                        "is_demo": bool(best_price.get("is_demo")),
                    }
                )
                if msp_row:
                    sources.append(
                        {
                            "name": f"MSP {msp_row['season_label']}",
                            "date": str(msp_row["verified_date"]),
                            "url": msp_row.get("source_url"),
                            "is_demo": bool(msp_row.get("is_demo")),
                        }
                    )

                eligible_cold = (
                    bool(crop_cfg and crop_cfg["supports_cold_storage"])
                    and plot.get("storage_access") == "private_cold_storage"
                    and not storage_blocked
                )
                calc_input = CalculatorInput(
                    plot_id=plot["id"],
                    crop=plot["crop"],
                    quantity_q=Decimal(str(plot["quantity_q"])),
                    price_now_q=Decimal(str(best_price["modal_price"])),
                    price_now_source=f"{best_price['market_name']} ({best_price['price_date']})",
                    commission_pct=Decimal(str(crop_cfg["default_commission_pct"])) if crop_cfg else Decimal("0"),
                    loading_weighing_q=Decimal(str(crop_cfg["default_loading_q"])) if crop_cfg else Decimal("25"),
                    transport_q=Decimal(str(crop_cfg["default_transport_q"])) if crop_cfg else Decimal("30"),
                    storage_rent_q=Decimal(str(crop_cfg["default_storage_rent_q"])) if crop_cfg else Decimal("0"),
                    loss_pct=Decimal(str(crop_cfg["default_loss_pct"])) if crop_cfg else Decimal("5"),
                    eligible_private_cold_storage=eligible_cold,
                    min_acceptable_take_home_q=Decimal(str(plot["min_acceptable_price_q"]))
                    if plot.get("min_acceptable_price_q") is not None
                    else None,
                    price_later_low_q=Decimal(str(plot["price_later_low_q"]))
                    if plot.get("price_later_low_q") is not None else None,
                    price_later_expected_q=Decimal(str(plot["price_later_expected_q"]))
                    if plot.get("price_later_expected_q") is not None else None,
                    price_later_high_q=Decimal(str(plot["price_later_high_q"]))
                    if plot.get("price_later_high_q") is not None else None,
                    cash_needed=Decimal(str(cash_needed)) if cash_needed else None,
                    cash_by=cash_by,
                    msp_price_q=Decimal(str(msp_row["price_per_q"])) if msp_row else None,
                    procurement_open=bool(msp_row["procurement_open"]) if msp_row else False,
                )
                calc_res = calculate_sell_or_store(
                    calc_input,
                    store_advantage_pct=Decimal(str(self.settings.store_advantage_pct)),
                    confidence=confidence,
                )
                calc_dump = calc_res.model_dump(mode="json")
                action = calc_res.suggested_action
                if storage_blocked and action == "store":
                    action = "sell_now"
                    reasons.append("Changed to sell now because storage is marked unavailable.")

                titles = {
                    "sell_now": ("अभी बेचने की सलाह", "Consider selling now"),
                    "store": ("भंडारण पर विचार करें", "Consider storing"),
                    "procurement_msp": ("MSP सरकारी खरीद तुलना में बेहतर", "MSP procurement looks better"),
                    "split_sell_and_store": ("कुछ हिस्सा अभी बेचें, बाकी रखें", "Sell part now, evaluate rest"),
                    "ask_minimum_price": ("न्यूनतम स्वीकार्य भाव बताएं", "Set your minimum acceptable price"),
                    "need_price_range": ("बाद के भाव की सीमा दर्ज करें", "Enter later price range"),
                }
                title_hi, title_en = titles.get(action, ("निर्णय कार्ड", "Decision card"))
                reasons.extend(calc_res.reason_lines)
                trade_off = (
                    f"Sell now nets Rs {calc_res.sell_now_net} (Rs {calc_res.sell_now_net_per_q}/q) with no storage risk; "
                    f"storage results depend on later mandi prices."
                )
                what_changes = (
                    "A fresh mandi price move, updated cold-store rent/loss, cash-need constraint, "
                    "or changing your minimum acceptable take-home price."
                )
            else:
                reasons.append("Add harvested quantity (quintals) and ensure mandi prices are available.")

            snapshot = {
                "plot_id": str(plot["id"]),
                "crop": plot["crop"],
                "quantity_q": str(plot.get("quantity_q")),
                "modal_price": str(best_price["modal_price"]) if best_price else None,
                "price_date": str(best_price["price_date"]) if best_price else None,
                "market_name": best_price["market_name"] if best_price else None,
                "cash_needed": str(cash_needed) if cash_needed else None,
                "cash_by": str(cash_by) if cash_by else None,
                "active_constraints": [c["type"] for c in constraints],
                "calculator": calc_dump,
            }
            return await self.decision_repo.insert_recommendation(
                {
                    "farmer_id": farmer_id,
                    "plot_id": plot["id"],
                    "parent_id": parent_id,
                    "card_type": "sell_store",
                    "action": action,
                    "title_hi": title_hi,
                    "title_en": title_en,
                    "window_start": today,
                    "window_end": today + timedelta(days=3),
                    "reasons": reasons,
                    "sources": sources,
                    "trade_off": trade_off,
                    "what_changes_advice": what_changes,
                    "confidence": confidence,
                    "confidence_why": confidence_why,
                    "inputs_snapshot": snapshot,
                }
            )

        # Branch: Standing crop -> Weather + Stage irrigation/spray card
        weather_row = await self.weather_repo.get_latest(plot["district"])
        rules = evaluate_field_rules(weather_row=weather_row, settings=self.settings)
        stages = await self.plot_repo.list_crop_stages(plot["crop"])
        current_stage = None
        days_since_sowing = None
        if plot.get("sowing_date"):
            days_since_sowing = (today - plot["sowing_date"]).days
            for st in stages:
                if st["min_day"] <= days_since_sowing <= st["max_day"]:
                    current_stage = st
                    break

        missing_wx = []
        stale_wx = []
        if not rules.weather_available:
            missing_wx.append("fresh weather forecast")
        elif weather_row and weather_row.get("is_demo"):
            stale_wx.append("DEMO weather snapshot")
        if not plot.get("sowing_date"):
            stale_wx.append("sowing date not entered")
        confidence, confidence_why = compute_confidence(
            missing_required=missing_wx, stale_or_estimated=stale_wx
        )

        reasons = []
        if override_note:
            reasons.append(override_note)
        reasons.extend(constraint_notes)
        if current_stage:
            reasons.append(f"Stage (~day {days_since_sowing}): {current_stage['stage_en']} / {current_stage['stage_hi']}.")
        if equipment_blocked:
            reasons.append("Pump/sprayer marked unavailable — field task paused until repaired/available.")
            action = "wait_equipment"
            title_hi, title_en = "उपकरण उपलब्ध होने की प्रतीक्षा करें", "Wait for equipment availability"
        else:
            action = rules.irrigation_action
            title_hi = rules.irrigation_reason_hi
            title_en = rules.irrigation_reason_en
            reasons.append(rules.irrigation_reason_en)
            reasons.append(rules.spray_reason_en)

        sources = []
        if weather_row:
            sources.append(
                {
                    "name": weather_row["source"],
                    "date": str(weather_row["fetched_at"].date()),
                    "url": "https://open-meteo.com",
                    "is_demo": bool(weather_row.get("is_demo")),
                }
            )
        return await self.decision_repo.insert_recommendation(
            {
                "farmer_id": farmer_id,
                "plot_id": plot["id"],
                "parent_id": parent_id,
                "card_type": "irrigation",
                "action": action,
                "title_hi": title_hi,
                "title_en": title_en,
                "window_start": today,
                "window_end": today + timedelta(days=1),
                "reasons": reasons,
                "sources": sources,
                "trade_off": "Delaying irrigation before expected rain saves diesel/electricity and avoids waterlogging.",
                "what_changes_advice": "Fresh weather update, sowing date, or pump/equipment availability.",
                "confidence": confidence,
                "confidence_why": confidence_why,
                "inputs_snapshot": {
                    "plot_id": str(plot["id"]),
                    "crop": plot["crop"],
                    "days_since_sowing": days_since_sowing,
                    "stage": current_stage["stage_code"] if current_stage else None,
                    "weather_available": rules.weather_available,
                    "spray_action": rules.spray_action,
                },
            }
        )

    async def respond_to_card(
        self, farmer_id: UUID, rec_id: UUID, req: CardResponseRequest
    ) -> dict[str, Any]:
        rec = await self.decision_repo.get_by_id(farmer_id, rec_id)
        if not rec:
            raise NotFoundError("Recommendation not found.")

        resp_row = await self.decision_repo.insert_response(
            {
                "recommendation_id": rec_id,
                "farmer_id": farmer_id,
                "choice": req.choice,
                "reason_code": req.reason_code,
                "reason_text": req.reason_text,
                "remind_on": req.remind_on,
            }
        )

        revised_card = None
        created_constraint = None
        created_reminder = None

        if req.choice == "remind" and req.remind_on:
            created_reminder = await self.decision_repo.create_reminder(
                {
                    "farmer_id": farmer_id,
                    "plot_id": rec["plot_id"],
                    "recommendation_id": rec_id,
                    "title": f"Follow up: {rec['title_en']}",
                    "due_on": req.remind_on,
                }
            )

        # Inferred constraints only get created when explicitly confirmed by the farmer
        if req.confirm_constraint and req.constraint_type:
            expires = req.constraint_expires_on or (today_ist() + timedelta(days=14))
            created_constraint = await self.constraint_repo.create(
                farmer_id=farmer_id,
                plot_id=rec["plot_id"],
                ctype=req.constraint_type,
                detail=req.constraint_detail or {"note": req.reason_text or req.reason_code or ""},
                expires_on=expires,
                origin_response_id=resp_row["id"],
            )
            revised_card = await self.generate_card(
                farmer_id,
                rec["plot_id"],
                parent_id=rec_id,
                override_note=f"Revised because you reported: {req.reason_text or req.constraint_type}.",
            )
        elif req.choice == "edit":
            revised_card = await self.generate_card(
                farmer_id,
                rec["plot_id"],
                parent_id=rec_id,
                override_note="Re-evaluated after updating your inputs.",
            )

        return {
            "response": resp_row,
            "constraint": created_constraint,
            "reminder": created_reminder,
            "revised_card": revised_card,
        }

    async def get_follow_up_alerts(self, farmer_id: UUID) -> list[dict[str, Any]]:
        """Flag open sell/store decisions whose market modal price moved >= configured %."""
        open_cards = await self.decision_repo.list_open_sell_store_cards(farmer_id)
        alerts: list[dict[str, Any]] = []
        threshold = Decimal(str(self.settings.price_alert_move_pct))

        for card in open_cards:
            snap = card.get("inputs_snapshot") or {}
            old_price_raw = snap.get("modal_price")
            if not old_price_raw:
                continue
            old_price = Decimal(str(old_price_raw))
            if old_price <= 0:
                continue
            prices = await self.market_repo.list_latest_prices(
                district=card["district"], commodity=card["crop"]
            )
            if not prices:
                continue
            latest_price = max(p["modal_price"] for p in prices)
            pct_move = ((latest_price - old_price) / old_price) * Decimal("100")
            if abs(pct_move) >= threshold:
                alerts.append(
                    {
                        "recommendation_id": card["id"],
                        "plot_id": card["plot_id"],
                        "plot_name": card["plot_name"],
                        "crop": card["crop"],
                        "old_modal_price": float(old_price),
                        "current_modal_price": float(latest_price),
                        "change_pct": round(float(pct_move), 1),
                        "message_hi": (
                            f"{card['plot_name']}: मंडी भाव {round(float(pct_move), 1):+.1f}% बदला है "
                            f"(₹{old_price} → ₹{latest_price}/क्विंटल)।"
                        ),
                        "message_en": (
                            f"{card['plot_name']}: modal price moved {round(float(pct_move), 1):+.1f}% "
                            f"(Rs {old_price} → Rs {latest_price}/q)."
                        ),
                    }
                )
        return alerts

    async def match_schemes(self, farmer_id: UUID, plot_id: UUID | None = None) -> list[dict[str, Any]]:
        plot = await self._resolve_plot(farmer_id, plot_id)
        schemes = await self.scheme_repo.list_active()
        matches: list[dict[str, Any]] = []
        for s in schemes:
            rules = s.get("eligibility_rules") or {}
            crop_ok = (s.get("crop") is None and "crops" not in rules)
            if s.get("crop") == plot["crop"]:
                crop_ok = True
            if "crops" in rules and plot["crop"] in rules["crops"]:
                crop_ok = True
            if not crop_ok:
                continue
            storage_ok = True
            if "storage_access" in rules:
                storage_ok = plot.get("storage_access") in rules["storage_access"]
            matches.append(
                {
                    **s,
                    "match_status": "may_be_eligible" if storage_ok else "check_requirements",
                    "disclaimer_hi": "आप पात्र हो सकते हैं — आवेदन से पहले आधिकारिक पोर्टल पर जांचें।",
                    "disclaimer_en": "May be eligible — verify current rules on the official portal.",
                }
            )
        return matches

    async def record_outcome(self, farmer_id: UUID, req: OutcomeCreateRequest) -> dict[str, Any]:
        plot = await self.plot_repo.get_plot(farmer_id, req.plot_id)
        if not plot:
            raise NotFoundError("Plot not found.")
        net_take_home = (req.sold_qty_q * req.actual_price_q) - req.total_costs
        predicted = req.predicted_net_at_advice
        if predicted is None and req.recommendation_id is not None:
            rec = await self.decision_repo.get_by_id(farmer_id, req.recommendation_id)
            if rec:
                calc = (rec.get("inputs_snapshot") or {}).get("calculator") or {}
                if calc.get("sell_now_net") is not None:
                    predicted = Decimal(str(calc["sell_now_net"]))
        return await self.outcome_repo.create(
            {
                "farmer_id": farmer_id,
                "plot_id": req.plot_id,
                "recommendation_id": req.recommendation_id,
                "channel": req.channel,
                "sold_qty_q": req.sold_qty_q,
                "actual_price_q": req.actual_price_q,
                "total_costs": req.total_costs,
                "net_take_home": net_take_home,
                "predicted_net_at_advice": predicted,
                "sale_date": req.sale_date,
                "notes": req.notes,
            }
        )
