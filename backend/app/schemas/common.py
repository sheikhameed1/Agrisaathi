"""Shared Pydantic schemas and validators."""

from typing import Any, Literal

from pydantic import BaseModel

CropType = Literal["wheat", "paddy", "potato"]
LanguageType = Literal["hi", "en"]
ConfidenceLevel = Literal["high", "medium", "low"]


class OkResponse(BaseModel):
    ok: bool = True
    message: str = "Done"
    data: dict[str, Any] | None = None
