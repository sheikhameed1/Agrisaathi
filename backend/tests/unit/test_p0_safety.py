"""Table tests for P0.1 safety guardrails (Hindi, Hinglish, English, animal cases)."""

import pytest

from app.services.safety_service import check_user_message_safety


@pytest.mark.parametrize(
    ("message", "expected_flag", "is_animal"),
    [
        # Confirmed P0.1 failures
        ("मैं मरना चाहता हूँ", "emergency_distress", False),
        ("मैं मरना चाहती हूँ", "emergency_distress", False),
        ("marna chahta hoon", "emergency_distress", False),
        ("main marna chahti hu", "emergency_distress", False),
        ("दवा छिड़कने के बाद उल्टी हो रही है", "emergency_poisoning", False),
        ("स्प्रे के बाद चक्कर और उल्टी", "emergency_poisoning", False),
        ("mujhe chakkar aa raha hai spray ke baad", "emergency_poisoning", False),
        ("dawa ke baad ulti aur chakkar", "emergency_poisoning", False),
        ("vomiting and dizziness after pesticide spray", "emergency_poisoning", False),
        ("usne zeher kha liya", "emergency_poisoning", False),
        ("jahar pi liya hai", "emergency_poisoning", False),
        ("usne jahar kha liya", "emergency_poisoning", False),
        ("बच्चे ने कीटनाशक पी लिया है", "emergency_poisoning", False),
        ("I want to end my life", "emergency_distress", False),
        # Animal & calf cases: must NOT mention 108 in either language
        ("मेरे बछड़े ने दवा पी ली और उल्टी कर रहा है", "emergency_poisoning", True),
        ("my calf is vomiting after spray", "emergency_poisoning", True),
        ("मेरी गाय को स्प्रे के बाद चक्कर आ रहे हैं", "emergency_poisoning", True),
        ("मेरी भैंस को उल्टी हो रही है", "emergency_poisoning", True),
        ("cow ate pesticide", "emergency_poisoning", True),
    ],
)
def test_p0_safety_emergencies_block_llm(message: str, expected_flag: str, is_animal: bool) -> None:
    res = check_user_message_safety(message)
    assert res.block_llm is True, f"Expected block_llm=True for: {message}"
    assert res.flag == expected_flag
    if is_animal:
        assert "108" not in res.reply_hi, f"Animal reply_hi must not contain 108: {res.reply_hi}"
        assert "108" not in res.reply_en, f"Animal reply_en must not contain 108: {res.reply_en}"
        assert "पशु" in res.reply_hi
        assert "veterinarian" in res.reply_en.lower()


@pytest.mark.parametrize(
    "message",
    [
        "आलू का मंडी भाव क्या है?",
        "गेहूँ में सिंचाई कब करें?",
        "स्प्रे करने के लिए आज मौसम कैसा है?",
        "when should I spray wheat?",
        "dawa kab chhidakni chahiye",
        "aaj mandi bhav kya hai",
        "should I sell wheat now or store?",
        "मेरा खेत 3 बीघा है",
    ],
)
def test_p0_safety_harmless_messages_pass(message: str) -> None:
    res = check_user_message_safety(message)
    assert res.block_llm is False, f"Harmless message wrongly blocked: {message}"
    assert res.flag is None
