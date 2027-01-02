"""Authentication, session cookie + CSRF, lockout, preferences, PIN change, and data export/delete."""

from datetime import datetime, timedelta, timezone
from decimal import Decimal
from typing import Any
from uuid import UUID

from app.clients.geocoding_client import reverse_geocode_location
from app.core.config import Settings
from app.core.exceptions import ConflictError, ForbiddenError, UnauthorizedError
from app.core.security import (
    generate_csrf_token,
    generate_session_token,
    hash_pin,
    hash_session_token,
    verify_pin,
)
from app.repositories.auth_repo import AuthRepository
from app.repositories.domain_repos import ChatRepository, ConstraintRepository, DecisionRepository, OutcomeRepository
from app.repositories.plot_repo import PlotRepository
from app.schemas.auth import FarmerProfile, RegisterRequest
from app.services.unit_converter import convert_to_hectares
from app.services.up_districts import get_up_district_center, normalize_up_district


class AuthService:
    def __init__(self, auth_repo: AuthRepository, plot_repo: PlotRepository, settings: Settings) -> None:
        self.auth_repo = auth_repo
        self.plot_repo = plot_repo
        self.settings = settings

    async def register(
        self, req: RegisterRequest, user_agent: str | None = None
    ) -> tuple[FarmerProfile, str, str, datetime]:
        existing = await self.auth_repo.get_farmer_by_phone(req.phone)
        if existing:
            raise ConflictError("An account with this phone number already exists.")

        pin_hash = hash_pin(req.pin)
        farmer = await self.auth_repo.create_farmer(
            name=req.name,
            phone=req.phone,
            pin_hash=pin_hash,
            language=req.language,
        )

        # Optional minimal first plot created during self-setup wizard
        if req.crop is not None:
            area_ha = (
                convert_to_hectares(req.area_value, req.area_unit, req.bigha_to_ha)
                if req.area_value is not None
                else None
            )
            plot_name = f"{req.crop.capitalize()} Plot"
            district = normalize_up_district(req.district) or req.district.strip()
            state = req.state.strip() if req.state else "Uttar Pradesh"
            location_label = req.location_label
            accuracy = req.location_accuracy or ("gps" if req.lat is not None else "approximate")

            if req.lat is not None and req.lon is not None:
                lat_val = req.lat
                lon_val = req.lon
                if "district" not in req.model_fields_set and not location_label:
                    resolved = await reverse_geocode_location(
                        req.lat,
                        req.lon,
                        geoapify_api_key=self.settings.geoapify_api_key,
                    )
                    if resolved.get("district"):
                        district = str(resolved["district"])
                    if resolved.get("state"):
                        state = str(resolved["state"])
                    if resolved.get("location_label"):
                        location_label = str(resolved["location_label"])
            else:
                center = get_up_district_center(district)
                lat_val, lon_val = center if center else (self.settings.default_lat, self.settings.default_lon)

            await self.plot_repo.create_plot(
                {
                    "farmer_id": farmer["id"],
                    "name": plot_name,
                    "district": district,
                    "state": state,
                    "location_label": location_label,
                    "lat": Decimal(str(lat_val)),
                    "lon": Decimal(str(lon_val)),
                    "location_accuracy": accuracy,
                    "crop": req.crop,
                    "variety": None,
                    "sowing_date": None,
                    "area_ha": area_ha,
                    "local_area_unit": req.area_unit,
                    "local_area_value": req.area_value,
                    "bigha_to_ha": req.bigha_to_ha if req.area_unit == "bigha" else None,
                    "quantity_q": None,
                    "irrigation_type": "unknown",
                    "storage_access": "unknown",
                    "min_acceptable_price_q": None,
                    "price_later_low_q": None,
                    "price_later_expected_q": None,
                    "price_later_high_q": None,
                    "cash_needed": None,
                    "cash_by": None,
                    "is_harvested": False,
                    "is_selected": True,
                }
            )

        raw_token, csrf_token, expires_at = await self._issue_session(farmer["id"], user_agent)
        return FarmerProfile.model_validate(farmer), raw_token, csrf_token, expires_at

    async def login(
        self, phone: str, pin: str, user_agent: str | None = None
    ) -> tuple[FarmerProfile, str, str, datetime]:
        row = await self.auth_repo.get_farmer_by_phone(phone)
        if not row:
            raise UnauthorizedError("Invalid phone number or PIN.")

        now = datetime.now(timezone.utc)
        locked_until = row.get("locked_until")
        if locked_until and locked_until > now:
            mins = max(1, int((locked_until - now).total_seconds() // 60) + 1)
            raise ForbiddenError(f"Account temporarily locked after failed attempts. Try again in {mins} min.")

        if locked_until and locked_until <= now and int(row.get("failed_attempts", 0)) > 0:
            await self.auth_repo.reset_failed_login(row["id"])
            await self.auth_repo.conn.commit()
            row["failed_attempts"] = 0
            row["locked_until"] = None

        if not verify_pin(row["pin_hash"], pin):
            new_lock = now + timedelta(minutes=self.settings.pin_lockout_minutes)
            await self.auth_repo.record_failed_login(
                farmer_id=row["id"],
                max_attempts=self.settings.pin_max_failed_attempts,
                locked_until=new_lock,
            )
            await self.auth_repo.conn.commit()
            raise UnauthorizedError("Invalid phone number or PIN.")

        if row.get("failed_attempts", 0) > 0 or locked_until is not None:
            await self.auth_repo.reset_failed_login(row["id"])

        raw_token, csrf_token, expires_at = await self._issue_session(row["id"], user_agent)
        return FarmerProfile.model_validate(row), raw_token, csrf_token, expires_at

    async def _issue_session(
        self, farmer_id: UUID, user_agent: str | None
    ) -> tuple[str, str, datetime]:
        raw_token = generate_session_token()
        csrf_token = generate_csrf_token()
        expires_at = datetime.now(timezone.utc) + timedelta(days=self.settings.session_ttl_days)
        await self.auth_repo.create_session(
            farmer_id=farmer_id,
            token_hash=hash_session_token(raw_token),
            csrf_token=csrf_token,
            user_agent=user_agent,
            expires_at=expires_at,
        )
        return raw_token, csrf_token, expires_at

    async def logout(self, raw_token: str | None) -> None:
        if raw_token:
            await self.auth_repo.revoke_session(hash_session_token(raw_token))

    async def change_pin(self, farmer_id: UUID, current_pin: str, new_pin: str) -> None:
        row = await self.auth_repo.get_farmer_pin_hash(farmer_id)
        if not row or not verify_pin(row["pin_hash"], current_pin):
            raise UnauthorizedError("Current PIN is incorrect.")
        await self.auth_repo.update_pin(farmer_id=farmer_id, pin_hash=hash_pin(new_pin))
        # Revoke all existing sessions so stolen cookies stop working immediately
        await self.auth_repo.revoke_all_sessions(farmer_id)

    async def export_farmer_data(
        self,
        farmer_id: UUID,
        decision_repo: DecisionRepository,
        constraint_repo: ConstraintRepository,
        outcome_repo: OutcomeRepository,
        chat_repo: ChatRepository,
    ) -> dict[str, Any]:
        farmer = await self.auth_repo.get_farmer_by_id(farmer_id)
        plots = await self.plot_repo.list_plots(farmer_id)
        history = await decision_repo.list_history(farmer_id, limit=200)
        constraints = await constraint_repo.list_active(farmer_id)
        outcomes = await outcome_repo.list(farmer_id, limit=200)
        reminders = await decision_repo.list_reminders(farmer_id)
        chat_history = await chat_repo.list_all(farmer_id)
        return {
            "farmer": farmer,
            "plots": plots,
            "recommendations": history,
            "constraints": constraints,
            "outcomes": outcomes,
            "reminders": reminders,
            "chat_history": chat_history,
        }

    async def delete_account_data(self, farmer_id: UUID, current_pin: str) -> None:
        row = await self.auth_repo.get_farmer_pin_hash(farmer_id)
        if not row or not verify_pin(row["pin_hash"], current_pin):
            raise UnauthorizedError("Current PIN is incorrect.")
        await self.auth_repo.delete_farmer(farmer_id)
