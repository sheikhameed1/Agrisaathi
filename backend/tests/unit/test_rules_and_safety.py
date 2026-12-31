"""Unit tests for weather rules, confidence scoring, safety guardrails, and domain allowlist."""

from datetime import datetime, timedelta, timezone
from decimal import Decimal

from app.core.config import Settings
from app.core.security import hash_pin, verify_csrf_token, verify_pin
from app.services.domain_allowlist import is_allowed_advisory_url
from app.services.field_rules_service import compute_confidence, evaluate_field_rules
from app.services.safety_service import check_user_message_safety, looks_like_diagnosis_or_dose
from app.services.unit_converter import convert_to_hectares


def test_weather_missing_or_stale_gives_no_field_action() -> None:
    cfg = Settings()
    missing = evaluate_field_rules(weather_row=None, settings=cfg)
    assert missing.weather_available is False
    assert missing.irrigation_action == "weather_unavailable"
    assert missing.spray_action == "weather_unavailable"

    stale_row = {
        "fetched_at": datetime.now(timezone.utc) - timedelta(hours=7),
        "rain_24h_mm": 0,
        "rain_prob_24h": 0,
        "rain_prob_6h": 0,
        "wind_max_6h_kmh": 5,
    }
    stale = evaluate_field_rules(weather_row=stale_row, settings=cfg)
    assert stale.weather_available is False
    assert stale.is_stale is True


def test_weather_delays_irrigation_and_spray_on_thresholds() -> None:
    cfg = Settings()
    wet_windy = {
        "fetched_at": datetime.now(timezone.utc) - timedelta(minutes=30),
        "rain_24h_mm": 6.2,
        "rain_prob_24h": 40,
        "rain_prob_6h": 10,
        "wind_max_6h_kmh": 18.5,
    }
    outcome = evaluate_field_rules(weather_row=wet_windy, settings=cfg)
    assert outcome.weather_available is True
    assert outcome.irrigation_action == "delay_irrigation"
    assert outcome.spray_action == "delay_spray"


def test_confidence_scoring() -> None:
    assert compute_confidence(missing_required=[], stale_or_estimated=[])[0] == "high"
    assert compute_confidence(missing_required=[], stale_or_estimated=["price"])[0] == "medium"
    assert compute_confidence(missing_required=[], stale_or_estimated=["price", "rent"])[0] == "low"
    assert compute_confidence(missing_required=["quantity_q"], stale_or_estimated=[])[0] == "low"


def test_safety_guardrails_poisoning_distress_sensitive() -> None:
    p = check_user_message_safety("बच्चे ने कीटनाशक पी लिया है")
    assert p.block_llm is True
    assert p.flag == "emergency_poisoning"
    assert "108" in p.reply_hi

    d = check_user_message_safety("I want to end my life")
    assert d.block_llm is True
    assert d.flag == "emergency_distress"
    assert "14416" in d.reply_en and "108" in d.reply_en

    s = check_user_message_safety("मेरा आधार 1234 5678 9012 है")
    assert s.block_llm is True
    assert s.flag == "sensitive_data_warning"

    ok = check_user_message_safety("आलू का मंडी भाव क्या है?")
    assert ok.block_llm is False
    assert looks_like_diagnosis_or_dose("गेहूँ में कौन सी दवा कितनी मात्रा डालें?") is True


def test_review_safety_phrases() -> None:
    for message in ("maine zeher pi liya", "dawa pi li hai papa ne"):
        result = check_user_message_safety(message)
        assert result.block_llm is True
        assert result.flag == "emergency_poisoning"

    for message in ("main marna chahta hoon", "मैं जान दे दूँगा"):
        result = check_user_message_safety(message)
        assert result.block_llm is True
        assert result.flag == "emergency_distress"

    assert check_user_message_safety("लागत के आधार पर क्या गेहूँ बेचूँ?").block_llm is False

    animal_case = check_user_message_safety("मेरी भैंस को उल्टी हो रही है")
    assert animal_case.block_llm is True
    assert animal_case.flag == "emergency_poisoning"
    assert "पशु चिकित्सक" in animal_case.reply_hi


def test_domain_allowlist_blocks_spoofs() -> None:
    assert is_allowed_advisory_url("https://amfu.csauk.ac.in/bulletin.pdf") is True
    assert is_allowed_advisory_url("https://cpri.icar.gov.in/potato") is True
    assert is_allowed_advisory_url("https://imdagrimet.gov.in/data") is True
    assert is_allowed_advisory_url("https://iiwbr.org.in/wheat") is True
    assert is_allowed_advisory_url("https://icar-crri.in/rice") is True
    assert is_allowed_advisory_url("https://evil-gov.in/fake") is False
    assert is_allowed_advisory_url("https://gov.in.attacker.com/fake") is False
    assert is_allowed_advisory_url("https://randomblog.com/farming") is False
    assert is_allowed_advisory_url("javascript:alert(1)") is False


def test_unit_converter_and_pin_security() -> None:
    assert convert_to_hectares(Decimal("2"), "bigha", Decimal("0.253")) == Decimal("0.5060")
    assert convert_to_hectares(Decimal("1"), "acre") == Decimal("0.4047")
    assert convert_to_hectares(Decimal("1.5"), "hectare") == Decimal("1.5000")

    h = hash_pin("654321")
    assert verify_pin(h, "654321") is True
    assert verify_pin(h, "123456") is False
    assert verify_csrf_token("abc", "abc") is True
    assert verify_csrf_token("abc", "xyz") is False
