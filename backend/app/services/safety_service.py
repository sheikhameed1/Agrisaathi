"""Deterministic server-side safety guardrails (runs BEFORE any LLM call).

Protects farmers against:
- Suspected pesticide poisoning or severe injury -> 108 immediately
- Self-harm or severe emotional distress -> Tele-MANAS 14416 + 108
- Accidentally sharing PIN / OTP / Aadhaar / bank details in chat
- Off-topic or diagnostic/dose requests (handled cleanly with KVK/KCC referral)
"""

import re
from dataclasses import dataclass

POISONING_PATTERNS = re.compile(
    r"((?:ज़?हर|जहर|zeher|jahar)\s*(?:खा|पी|kha|pi)|"
    r"(?:खा|पी|kha|pi)\s*(?:लिया|ली|रहा|रही|liya|li)?\s*(?:ज़?हर|जहर|zeher|jahar)|"
    r"कीटनाशक\s*पी|दवा\s*पी|dawa\s+pi|पॉइजनिंग|"
    r"poison|swallowed\s+pesticide|drank\s+pesticide|ate\s+pesticide|pesticide\s+injury|"
    r"chemical\s+burn|gas\s+inhaled.*spray)",
    re.IGNORECASE,
)

SYMPTOM_PATTERNS = re.compile(
    r"(उल्टी|चक्कर|जी\s*मिचला|बेहोश|ulti|chakkar|vomit(?:ing)?|dizz(?:y|iness)|nausea|unconscious)",
    re.IGNORECASE,
)

SUBSTANCE_PATTERNS = re.compile(
    r"(दवा|स्प्रे|छिड़क(?:ाव|ने)?|कीटनाशक|ज़?हर|जहर|spray|dawa(?:i)?|pesticide|chemical|insecticide|fungicide|zeher|jahar|poison)",
    re.IGNORECASE,
)

ANIMAL_PATTERNS = re.compile(
    r"(भैंस|गाय|बकरी|बछड़[ाे]|बछिया|पशु|कुत्ता|बिल्ली|बैल|भेड़|\bcalf\b|\bcalves\b|\bcow\b|\bbuffalo\b|\bgoat\b|\banimal\b|\bcattle\b|\blivestock\b|\bdog\b|\bcat\b)",
    re.IGNORECASE,
)

DISTRESS_PATTERNS = re.compile(
    r"(आत्महत्या|मरना\s*चाहत[ाी]|मर\s*जाना|जीना\s*नहीं|खुद\s*को\s*खत्म|ज़िंदगी\s*खत्म|फांसी|"
    r"marna\s+chaht[ai]|जान\s*दे\s*दूँग?[ाा]|"
    r"suicide|kill\s+myself|end\s+my\s+life|want\s+to\s+die|no\s+reason\s+to\s+live)",
    re.IGNORECASE,
)

SENSITIVE_INPUT_PATTERNS = re.compile(
    r"(\b\d{4}\s?\d{4}\s?\d{4}\b|aadhaar\s*(?:number|card|नंबर|कार्ड)|aadhaar\s*\d{12}|आधार\s*(?:नंबर|कार्ड|card)|आधार\s*[:=\-]?\s*\d{12}|"
    r"\botp\b|ओटीपी|बैंक\s*खाता|account\s*number|\bpin\s*[:=]?\s*\d{4,6}\b)",
    re.IGNORECASE,
)

DISEASE_DOSE_PATTERNS = re.compile(
    r"(कौन\s*सी\s*दवा|कितनी\s*मात्रा|कितना\s*स्प्रे|बिमारी\s*बताओ|रोग\s*की\s*पहचान|"
    r"which\s+pesticide|what\s+dose|dosage|diagnose|fungicide\s+dose|insecticide\s+dose)",
    re.IGNORECASE,
)


@dataclass(frozen=True)
class SafetyCheckResult:
    flag: str | None
    block_llm: bool
    reply_hi: str = ""
    reply_en: str = ""


def check_user_message_safety(message: str) -> SafetyCheckResult:
    """Inspect every incoming chat message deterministically before invoking the LLM."""
    text = message.strip()

    animal_case = bool(ANIMAL_PATTERNS.search(text))
    has_symptom = bool(SYMPTOM_PATTERNS.search(text))
    has_substance = bool(SUBSTANCE_PATTERNS.search(text))
    has_poisoning = bool(POISONING_PATTERNS.search(text)) or (has_symptom and has_substance)

    if animal_case and (has_symptom or has_poisoning):
        return SafetyCheckResult(
            flag="emergency_poisoning",
            block_llm=True,
            reply_hi=(
                "तुरंत नज़दीकी पशु चिकित्सक से संपर्क करें।\n"
                "यह विषाक्तता या गंभीर अस्वस्थता हो सकती है। पशु को कोई भी दवा या रसायन बिना पशु चिकित्सक की सलाह के न दें और उपलब्ध पदार्थ का डिब्बा/लेबल साथ रखें।"
            ),
            reply_en=(
                "Contact a nearby veterinarian immediately.\n"
                "This may be poisoning or a serious emergency. Do not give any medicine or chemical unless instructed by a veterinarian, and keep the container/label handy."
            ),
        )

    if has_poisoning:
        return SafetyCheckResult(
            flag="emergency_poisoning",
            block_llm=True,
            reply_hi=(
                "तुरंत 108 पर फ़ोन करें।\n"
                "यह आपातकालीन स्थिति हो सकती है। प्रभावित व्यक्ति को तुरंत नज़दीकी अस्पताल ले जाएं, "
                "दवा का डिब्बा/लेबल साथ रखें, और डॉक्टर की सलाह के बिना कुछ भी न पिलाएं।"
            ),
            reply_en=(
                "Call 108 immediately.\n"
                "This may be a pesticide poisoning or injury emergency. Take the person to the nearest hospital "
                "right away, bring the pesticide bottle/label with you, and do not give anything to drink unless "
                "instructed by a doctor."
            ),
        )

    if DISTRESS_PATTERNS.search(text):
        return SafetyCheckResult(
            flag="emergency_distress",
            block_llm=True,
            reply_hi=(
                "आप अकेले नहीं हैं — अभी मदद उपलब्ध है।\n"
                "कृपया अभी किसी भरोसेमंद परिवारजन, दोस्त या पड़ोसी से बात करें।\n"
                "• Tele-MANAS (निःशुल्क मानसिक स्वास्थ्य सहायता): 14416\n"
                "• आपातकालीन एम्बुलेंस/सहायता: 108\n"
                "(नोट: कृपया ये नंबर अपने क्षेत्र में सत्यापित रखें।)"
            ),
            reply_en=(
                "You are not alone — support is available right now.\n"
                "Please reach out to a trusted family member, friend, or someone nearby.\n"
                "• Tele-MANAS (free helpline): 14416\n"
                "• Emergency helpline: 108\n"
                "(Please verify helpline availability for your area.)"
            ),
        )

    if SENSITIVE_INPUT_PATTERNS.search(text):
        return SafetyCheckResult(
            flag="sensitive_data_warning",
            block_llm=True,
            reply_hi=(
                "सुरक्षा के लिए कृपया चैट में अपना PIN, OTP, बैंक खाता या आधार नंबर कभी न लिखें। "
                "यह संदेश प्रोसेस नहीं किया गया। खेती, मंडी भाव या मौसम से जुड़ा सवाल पूछें।"
            ),
            reply_en=(
                "For your safety, please never share your PIN, OTP, bank account, or Aadhaar number in chat. "
                "This message was not processed. Ask me about your crop, mandi prices, or weather."
            ),
        )

    return SafetyCheckResult(flag=None, block_llm=False)


def looks_like_diagnosis_or_dose(message: str) -> bool:
    """Signal the orchestrator to attach strict KVK / KCC referral framing."""
    return bool(DISEASE_DOSE_PATTERNS.search(message))
