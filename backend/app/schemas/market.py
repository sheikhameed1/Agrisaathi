"""Market prices and Sell/Store/Wait calculator schemas."""

from datetime import date, datetime
from decimal import Decimal
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field

from app.schemas.common import CropType


class MarketPriceItem(BaseModel):
    id: int
    state: str
    district: str
    market_name: str
    commodity: str
    variety: str
    min_price: Decimal
    modal_price: Decimal
    max_price: Decimal
    price_date: date
    source: str
    source_url: str | None = None
    is_demo: bool = False
    is_stale: bool = False
    fetched_at: datetime


class CalculatorInput(BaseModel):
    """All line items are editable and labelled as sourced or estimate."""

    plot_id: UUID | None = None
    crop: CropType
    quantity_q: Decimal = Field(gt=0, le=100000)
    price_now_q: Decimal = Field(gt=0, le=100000)
    price_now_source: str = "estimate"
    # Three editable scenario prices (NOT forecasts)
    price_later_low_q: Decimal | None = Field(default=None, gt=0, le=100000)
    price_later_expected_q: Decimal | None = Field(default=None, gt=0, le=100000)
    price_later_high_q: Decimal | None = Field(default=None, gt=0, le=100000)
    # Editable costs
    commission_pct: Decimal = Field(default=Decimal("0"), ge=0, le=20)
    loading_weighing_q: Decimal = Field(default=Decimal("25"), ge=0, le=1000)
    transport_q: Decimal = Field(default=Decimal("30"), ge=0, le=1000)
    storage_rent_q: Decimal = Field(default=Decimal("0"), ge=0, le=2000)
    loss_pct: Decimal = Field(default=Decimal("0"), ge=0, le=50)
    # Potato subsidy flag
    eligible_private_cold_storage: bool = False
    # Decision rule inputs
    min_acceptable_take_home_q: Decimal | None = Field(default=None, ge=0, le=100000)
    cash_needed: Decimal | None = Field(default=None, ge=0, le=10000000)
    cash_by: date | None = None
    # Wheat/Paddy procurement comparison
    msp_price_q: Decimal | None = Field(default=None, ge=0, le=100000)
    procurement_open: bool = False
    procurement_transport_q: Decimal | None = Field(default=None, ge=0, le=1000)
    procurement_other_costs_q: Decimal = Field(default=Decimal("0"), ge=0, le=1000)
    later_sale_date: date | None = None


class ScenarioBreakdown(BaseModel):
    label: Literal["low", "expected", "high"]
    price_later_q: Decimal
    effective_qty_q: Decimal
    gross_revenue: Decimal
    commission: Decimal
    loading_weighing: Decimal
    transport: Decimal
    storage_rent: Decimal
    subsidy: Decimal
    net_take_home: Decimal
    net_per_q: Decimal


class ProcurementBreakdown(BaseModel):
    msp_price_q: Decimal
    gross_revenue: Decimal
    loading_weighing: Decimal
    transport_to_centre: Decimal
    other_costs: Decimal
    net_take_home: Decimal
    net_per_q: Decimal


class CashNeedSplit(BaseModel):
    cash_needed: Decimal
    cash_by: date | None = None
    sell_now_qty_q: Decimal
    remaining_qty_q: Decimal
    net_from_forced_sale: Decimal
    shortfall: Decimal
    covers_full_need: bool


class CalculatorResult(BaseModel):
    crop: CropType
    quantity_q: Decimal
    sell_now_gross: Decimal
    sell_now_commission: Decimal
    sell_now_loading_weighing: Decimal
    sell_now_transport: Decimal
    sell_now_net: Decimal
    sell_now_net_per_q: Decimal
    store_label: str  # "cold_storage" (potato) or "home_storage" (wheat/paddy)
    subsidy_applied: Decimal
    scenarios: list[ScenarioBreakdown]
    procurement: ProcurementBreakdown | None = None
    cash_split: CashNeedSplit | None = None
    suggested_action: Literal[
        "sell_now",
        "store",
        "procurement_msp",
        "split_sell_and_store",
        "ask_minimum_price",
        "need_price_range",
    ]
    reason_lines: list[str]
    labels: dict[str, str]
