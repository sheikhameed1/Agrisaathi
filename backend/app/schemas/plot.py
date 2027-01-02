"""Plot and constraint schemas."""

from datetime import date, datetime
from decimal import Decimal
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, Field, model_validator

from app.schemas.common import CropType

IrrigationType = Literal["tubewell", "canal", "rainfed", "mixed", "unknown"]
StorageAccessType = Literal["none", "home", "private_cold_storage", "cooperative_cold_storage", "unknown"]
AreaUnit = Literal["bigha", "acre", "hectare"]
ConstraintType = Literal[
    "cash_needed",
    "equipment_unavailable",
    "storage_unavailable",
    "labour_unavailable",
    "other",
]


class PlotCreateRequest(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    district: str = Field(default="Kanpur Dehat", min_length=2, max_length=80)
    state: str = Field(default="Uttar Pradesh", min_length=2, max_length=80)
    location_label: str | None = Field(default=None, max_length=200)
    location_accuracy: Literal["approximate", "gps"] | None = None
    lat: float | None = Field(default=None, ge=-90, le=90)
    lon: float | None = Field(default=None, ge=-180, le=180)
    crop: CropType
    variety: str | None = Field(default=None, max_length=80)
    sowing_date: date | None = None
    area_value: Decimal | None = Field(default=None, gt=0, le=500)
    area_unit: AreaUnit = "bigha"
    bigha_to_ha: Decimal | None = Field(default=Decimal("0.253"), ge=Decimal("0.05"), le=Decimal("1.0"))
    quantity_q: Decimal | None = Field(default=None, ge=0, le=100000)
    irrigation_type: IrrigationType | None = None
    storage_access: StorageAccessType | None = None
    min_acceptable_price_q: Decimal | None = Field(default=None, ge=0, le=100000)
    price_later_low_q: Decimal | None = Field(default=None, ge=0, le=100000)
    price_later_expected_q: Decimal | None = Field(default=None, ge=0, le=100000)
    price_later_high_q: Decimal | None = Field(default=None, ge=0, le=100000)
    cash_needed: Decimal | None = Field(default=None, ge=0, le=10000000)
    cash_by: date | None = None
    is_harvested: bool = False

    @model_validator(mode="after")
    def check_coordinates_pair(self) -> "PlotCreateRequest":
        if (self.lat is None) != (self.lon is None):
            raise ValueError("Latitude and longitude must be provided together.")
        return self


class PlotUpdateRequest(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=80)
    district: str | None = Field(default=None, min_length=2, max_length=80)
    state: str | None = Field(default=None, min_length=2, max_length=80)
    location_label: str | None = Field(default=None, max_length=200)
    location_accuracy: Literal["approximate", "gps"] | None = None
    lat: float | None = Field(default=None, ge=-90, le=90)
    lon: float | None = Field(default=None, ge=-180, le=180)
    crop: CropType | None = None
    variety: str | None = Field(default=None, max_length=80)
    sowing_date: date | None = None
    area_value: Decimal | None = Field(default=None, gt=0, le=500)
    area_unit: AreaUnit | None = None
    bigha_to_ha: Decimal | None = Field(default=None, ge=Decimal("0.05"), le=Decimal("1.0"))
    quantity_q: Decimal | None = Field(default=None, ge=0, le=100000)
    irrigation_type: IrrigationType | None = None
    storage_access: StorageAccessType | None = None
    min_acceptable_price_q: Decimal | None = Field(default=None, ge=0, le=100000)
    price_later_low_q: Decimal | None = Field(default=None, ge=0, le=100000)
    price_later_expected_q: Decimal | None = Field(default=None, ge=0, le=100000)
    price_later_high_q: Decimal | None = Field(default=None, ge=0, le=100000)
    cash_needed: Decimal | None = Field(default=None, ge=0, le=10000000)
    cash_by: date | None = None
    is_harvested: bool | None = None

    @model_validator(mode="after")
    def check_coordinates_pair(self) -> "PlotUpdateRequest":
        if (self.lat is None) != (self.lon is None):
            raise ValueError("Latitude and longitude must be provided together.")
        return self


class PlotResponse(BaseModel):
    id: UUID
    farmer_id: UUID
    name: str
    district: str
    state: str = "Uttar Pradesh"
    location_label: str | None = None
    lat: Decimal
    lon: Decimal
    location_accuracy: Literal["approximate", "gps"] = "approximate"
    crop: CropType
    variety: str | None = None
    sowing_date: date | None = None
    area_ha: Decimal | None = None
    local_area_unit: AreaUnit
    local_area_value: Decimal | None = None
    bigha_to_ha: Decimal | None = None
    quantity_q: Decimal | None = None
    irrigation_type: IrrigationType | None = None
    storage_access: StorageAccessType | None = None
    min_acceptable_price_q: Decimal | None = None
    price_later_low_q: Decimal | None = None
    price_later_expected_q: Decimal | None = None
    price_later_high_q: Decimal | None = None
    cash_needed: Decimal | None = None
    cash_by: date | None = None
    is_harvested: bool
    is_selected: bool
    created_at: datetime
    updated_at: datetime


class ConstraintCreateRequest(BaseModel):
    plot_id: UUID | None = None
    type: ConstraintType
    detail: dict[str, Any] = Field(default_factory=dict)
    expires_on: date


class ConstraintResponse(BaseModel):
    id: UUID
    farmer_id: UUID
    plot_id: UUID | None = None
    type: ConstraintType
    detail: dict[str, Any]
    status: str
    origin_response_id: UUID | None = None
    confirmed_at: datetime
    expires_on: date
    active: bool
    created_at: datetime
