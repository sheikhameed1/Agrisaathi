"""Auth, session, and farmer settings schemas."""

import re
from datetime import datetime
from decimal import Decimal
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field, field_validator, model_validator

from app.schemas.common import CropType, LanguageType

PHONE_RE = re.compile(r"^[6-9][0-9]{9}$")
PIN_RE = re.compile(r"^[0-9]{6}$")


def _validate_phone(value: str) -> str:
    cleaned = value.strip().replace(" ", "").replace("-", "")
    if cleaned.startswith("+91"):
        cleaned = cleaned[3:]
    if not PHONE_RE.match(cleaned):
        raise ValueError("Enter a valid 10-digit Indian mobile number.")
    return cleaned


def _validate_pin(value: str) -> str:
    cleaned = value.strip()
    if not PIN_RE.match(cleaned):
        raise ValueError("PIN must be exactly 6 digits.")
    return cleaned


class RegisterRequest(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    phone: str
    pin: str
    language: LanguageType = "hi"
    # Optional minimal first plot from self-setup wizard
    crop: CropType | None = None
    area_value: Decimal | None = Field(default=None, gt=0, le=500)
    area_unit: str = Field(default="bigha", pattern="^(bigha|acre|hectare)$")
    bigha_to_ha: Decimal | None = Field(default=Decimal("0.253"), ge=Decimal("0.05"), le=Decimal("1.0"))
    district: str = Field(default="Kanpur Dehat", min_length=2, max_length=80)
    state: str = Field(default="Uttar Pradesh", min_length=2, max_length=80)
    location_label: str | None = Field(default=None, max_length=200)
    location_accuracy: Literal["approximate", "gps"] | None = None
    lat: float | None = Field(default=None, ge=-90, le=90)
    lon: float | None = Field(default=None, ge=-180, le=180)

    @field_validator("phone")
    @classmethod
    def check_phone(cls, v: str) -> str:
        return _validate_phone(v)

    @field_validator("pin")
    @classmethod
    def check_pin(cls, v: str) -> str:
        return _validate_pin(v)

    @model_validator(mode="after")
    def check_coordinates_pair(self) -> "RegisterRequest":
        if (self.lat is None) != (self.lon is None):
            raise ValueError("Latitude and longitude must be provided together.")
        return self


class LoginRequest(BaseModel):
    phone: str
    pin: str

    @field_validator("phone")
    @classmethod
    def check_phone(cls, v: str) -> str:
        return _validate_phone(v)

    @field_validator("pin")
    @classmethod
    def check_pin(cls, v: str) -> str:
        return _validate_pin(v)


class FarmerProfile(BaseModel):
    id: UUID
    name: str
    phone: str
    language: LanguageType
    speech_speed: float = 1.0
    text_scale: float = 1.0
    is_demo: bool = False
    created_at: datetime | None = None


class AuthSessionResponse(BaseModel):
    farmer: FarmerProfile
    csrf_token: str


class UpdatePreferencesRequest(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=100)
    language: LanguageType | None = None
    speech_speed: float | None = Field(default=None, ge=0.6, le=1.6)
    text_scale: float | None = Field(default=None, ge=0.9, le=1.5)


class ChangePinRequest(BaseModel):
    current_pin: str
    new_pin: str

    @field_validator("current_pin", "new_pin")
    @classmethod
    def check_pins(cls, v: str) -> str:
        return _validate_pin(v)


class DeleteDataRequest(BaseModel):
    current_pin: str

    @field_validator("current_pin")
    @classmethod
    def check_pin(cls, v: str) -> str:
        return _validate_pin(v)
