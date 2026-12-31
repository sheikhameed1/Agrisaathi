"""Plot unit conversion helpers (local Bigha / Acre -> Hectares)."""

from decimal import ROUND_HALF_UP, Decimal

ACRE_TO_HA = Decimal("0.404686")
DEFAULT_BIGHA_TO_HA = Decimal("0.253000")  # UP standard pucca bigha approx; user confirms local value


def convert_to_hectares(
    area_value: Decimal,
    area_unit: str,
    bigha_to_ha: Decimal | None = None,
) -> Decimal:
    """Convert bigha, acre, or hectare into standardized hectares."""
    if area_unit == "hectare":
        ha = area_value
    elif area_unit == "acre":
        ha = area_value * ACRE_TO_HA
    elif area_unit == "bigha":
        factor = bigha_to_ha if bigha_to_ha is not None else DEFAULT_BIGHA_TO_HA
        ha = area_value * factor
    else:
        raise ValueError(f"Unsupported area unit: {area_unit}")
    return ha.quantize(Decimal("0.0001"), rounding=ROUND_HALF_UP)
