"""Weather field rules and confidence scoring (configurable prototype thresholds)."""

from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from typing import Literal

from app.core.config import Settings
from app.core.time import today_ist


@dataclass(frozen=True)
class FieldRuleOutcome:
    weather_available: bool
    irrigation_action: str
    irrigation_reason_hi: str
    irrigation_reason_en: str
    spray_action: str
    spray_reason_hi: str
    spray_reason_en: str
    is_stale: bool


def is_price_stale(price_date: date, stale_days: int, today: date | None = None) -> bool:
    ref = today or today_ist()
    return (ref - price_date).days > stale_days


def is_weather_stale(fetched_at: datetime, stale_hours: int, now: datetime | None = None) -> bool:
    ref = now or datetime.now(timezone.utc)
    if fetched_at.tzinfo is None:
        fetched_at = fetched_at.replace(tzinfo=timezone.utc)
    return (ref - fetched_at) > timedelta(hours=stale_hours)


def is_bulletin_stale(issue_date: date | None, stale_days: int, today: date | None = None) -> bool:
    if issue_date is None:
        return True
    ref = today or today_ist()
    return (ref - issue_date).days > stale_days


def evaluate_field_rules(
    *,
    weather_row: dict | None,
    settings: Settings,
    now: datetime | None = None,
) -> FieldRuleOutcome:
    """Evaluate irrigation and spraying suitability using Open-Meteo data.

    If weather is missing or older than settings.weather_stale_hours (default 6 h),
    returns 'unavailable' and refuses to issue an irrigation or spray action.
    """
    if not weather_row:
        return FieldRuleOutcome(
            weather_available=False,
            irrigation_action="weather_unavailable",
            irrigation_reason_hi="मौसम डेटा उपलब्ध नहीं है, इसलिए सिंचाई की सलाह नहीं दी जा सकती।",
            irrigation_reason_en="Weather data is unavailable; no irrigation action can be given.",
            spray_action="weather_unavailable",
            spray_reason_hi="मौसम डेटा उपलब्ध नहीं है, इसलिए छिड़काव की सलाह नहीं दी जा सकती।",
            spray_reason_en="Weather data is unavailable; no spraying action can be given.",
            is_stale=True,
        )

    fetched_at = weather_row["fetched_at"]
    if is_weather_stale(fetched_at, settings.weather_stale_hours, now=now):
        return FieldRuleOutcome(
            weather_available=False,
            irrigation_action="weather_unavailable",
            irrigation_reason_hi=(
                f"सहेजा गया मौसम डेटा {settings.weather_stale_hours} घंटे से पुराना है; "
                "ताज़ा मौसम आने पर ही सिंचाई सलाह मिलेगी।"
            ),
            irrigation_reason_en=(
                f"Saved weather is older than {settings.weather_stale_hours} hours; "
                "cannot recommend irrigation until refreshed."
            ),
            spray_action="weather_unavailable",
            spray_reason_hi=(
                f"सहेजा गया मौसम डेटा {settings.weather_stale_hours} घंटे से पुराना है; "
                "ताज़ा मौसम आने पर ही छिड़काव सलाह मिलेगी।"
            ),
            spray_reason_en=(
                f"Saved weather is older than {settings.weather_stale_hours} hours; "
                "cannot recommend spraying until refreshed."
            ),
            is_stale=True,
        )

    rain_24h = Decimal(str(weather_row.get("rain_24h_mm", 0)))
    rain_prob_24h = int(weather_row.get("rain_prob_24h", 0))
    rain_prob_6h = int(weather_row.get("rain_prob_6h", 0))
    wind_6h = Decimal(str(weather_row.get("wind_max_6h_kmh", 0)))

    # Irrigation rule (prototype thresholds in config)
    if (
        rain_24h >= Decimal(str(settings.irrigation_rain_mm_threshold))
        or rain_prob_24h >= settings.irrigation_rain_prob_threshold
    ):
        irr_action = "delay_irrigation"
        irr_hi = (
            f"अगले 24 घंटे में बारिश का अनुमान ({rain_24h} mm, संभावना {rain_prob_24h}%) — "
            "अभी सिंचाई रोकें।"
        )
        irr_en = (
            f"Forecast rain in 24 h ({rain_24h} mm, {rain_prob_24h}% chance) — delay irrigation."
        )
    else:
        irr_action = "suitable_to_irrigate"
        if rain_24h == 0 and rain_prob_24h == 0:
            irr_hi = (
                "अगले 24 घंटे में बारिश की संभावना 0% है (0 mm) — "
                "फसल अवस्था के अनुसार सिंचाई कर सकते हैं।"
            )
            irr_en = (
                "0% rain chance (0 mm) in the next 24 h — irrigation window is suitable if crop stage needs it."
            )
        else:
            irr_hi = (
                f"अगले 24 घंटे में बहुत कम बारिश के संकेत हैं ({rain_24h} mm, संभावना {rain_prob_24h}%) — "
                "फसल अवस्था के अनुसार सिंचाई कर सकते हैं।"
            )
            irr_en = (
                f"Low rain forecast ({rain_24h} mm, {rain_prob_24h}%) — irrigation window is suitable if crop stage needs it."
            )

    # Spray rule (prototype thresholds in config)
    if (
        rain_prob_6h >= settings.spray_rain_prob_threshold
        or wind_6h > Decimal(str(settings.spray_wind_kmh_threshold))
    ):
        spray_action = "delay_spray"
        spray_hi = (
            f"अगले 6 घंटे में बारिश संभावना {rain_prob_6h}% या हवा {wind_6h} km/h — "
            "छिड़काव टालें।"
        )
        spray_en = (
            f"Next 6 h shows {rain_prob_6h}% rain chance / {wind_6h} km/h wind — delay spraying."
        )
    else:
        spray_action = "weather_suitable_for_spray"
        spray_hi = (
            f"हवा ({wind_6h} km/h) और बारिश संभावना ({rain_prob_6h}%) सीमा में हैं। "
            "दवा/मात्रा केवल आधिकारिक सलाह या KVK से पूछें।"
        )
        spray_en = (
            f"Wind ({wind_6h} km/h) and rain chance ({rain_prob_6h}%) are within limits. "
            "Verify any chemical/dose with an official advisory or KVK."
        )

    return FieldRuleOutcome(
        weather_available=True,
        irrigation_action=irr_action,
        irrigation_reason_hi=irr_hi,
        irrigation_reason_en=irr_en,
        spray_action=spray_action,
        spray_reason_hi=spray_hi,
        spray_reason_en=spray_en,
        is_stale=False,
    )


def compute_confidence(
    *,
    missing_required: list[str],
    stale_or_estimated: list[str],
) -> tuple[Literal["high", "medium", "low"], str]:
    """Compute explainable confidence strictly from inputs the card actually needs.

    - High: zero missing, zero stale/estimated
    - Medium: zero missing, exactly one stale/estimated
    - Low: any missing required input OR two or more stale/estimated
    """
    if missing_required:
        return "low", f"Missing required input(s): {', '.join(missing_required)}."
    if len(stale_or_estimated) >= 2:
        return "low", f"Multiple stale or estimated inputs: {', '.join(stale_or_estimated)}."
    if len(stale_or_estimated) == 1:
        return "medium", f"One stale or estimated input: {stale_or_estimated[0]}."
    return "high", "All required inputs are fresh and sourced."
