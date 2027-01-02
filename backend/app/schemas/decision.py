"""Decision card, response, outcome, scheme, reminder, chat, and pending action schemas."""

from datetime import date, datetime
from decimal import Decimal
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, Field, model_validator

from app.schemas.common import ConfidenceLevel


class DecisionCardResponse(BaseModel):
    id: UUID
    farmer_id: UUID
    plot_id: UUID
    parent_id: UUID | None = None
    card_type: str
    action: str
    title_hi: str
    title_en: str
    window_start: date | None = None
    window_end: date | None = None
    reasons: list[str]
    sources: list[dict[str, Any]]
    trade_off: str | None = None
    what_changes_advice: str | None = None
    confidence: ConfidenceLevel
    confidence_why: str
    inputs_snapshot: dict[str, Any]
    created_at: datetime


class CardResponseRequest(BaseModel):
    choice: Literal["accept", "reject", "edit", "remind"]
    reason_code: str | None = Field(default=None, max_length=60)
    reason_text: str | None = Field(default=None, max_length=400)
    remind_on: date | None = None
    confirm_constraint: bool = False
    constraint_type: Literal[
        "cash_needed",
        "equipment_unavailable",
        "storage_unavailable",
        "labour_unavailable",
        "other",
    ] | None = None
    constraint_detail: dict[str, Any] | None = None
    constraint_expires_on: date | None = None


class OutcomeCreateRequest(BaseModel):
    plot_id: UUID
    recommendation_id: UUID | None = None
    channel: Literal["mandi", "procurement", "cold_store", "home_sale", "other"] = "mandi"
    sold_qty_q: Decimal = Field(gt=0, le=100000)
    actual_price_q: Decimal = Field(ge=0, le=100000)
    total_costs: Decimal = Field(default=Decimal("0"), ge=0, le=10000000)
    predicted_net_at_advice: Decimal | None = None
    sale_date: date
    notes: str | None = Field(default=None, max_length=400)


class ReminderCreateRequest(BaseModel):
    plot_id: UUID | None = None
    recommendation_id: UUID | None = None
    title: str = Field(min_length=1, max_length=160)
    due_on: date


class ReminderUpdateRequest(BaseModel):
    status: Literal["open", "done", "dismissed"]


class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=1000)
    plot_id: UUID | None = None
    language: Literal["hi", "en"] | None = None
    device_lat: float | None = Field(default=None, ge=-90, le=90)
    device_lon: float | None = Field(default=None, ge=-180, le=180)

    @model_validator(mode="after")
    def check_coordinates_pair(self) -> "ChatRequest":
        if (self.device_lat is None) != (self.device_lon is None):
            raise ValueError("Device latitude and longitude must be provided together.")
        return self


class PendingActionSummary(BaseModel):
    id: UUID
    action_type: str
    summary_hi: str
    summary_en: str
    payload_json: dict[str, Any]
    status: str
    expires_at: datetime


class ChatResponse(BaseModel):
    reply: str
    error: str | None = None
    language: str
    safety_flag: str | None = None
    card: DecisionCardResponse | None = None
    pending_actions: list[PendingActionSummary] = Field(default_factory=list)
    quick_replies: list[str] = Field(default_factory=list)
    navigate_to: str | None = None
    sources: list[dict[str, Any]] = Field(default_factory=list)
    used_fallback: bool = False
