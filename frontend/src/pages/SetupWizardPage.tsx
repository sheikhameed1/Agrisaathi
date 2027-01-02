import React, { useState } from "react";
import { useNavigate } from "react-router-dom";
import { ArrowLeft, Check, HelpCircle, MapPin, Mic, MicOff, Pencil, RotateCcw, Volume2 } from "lucide-react";
import { api } from "../api/endpoints";
import { LargePinKeypad } from "../components/auth/LargePinKeypad";
import {
  LeafLogo,
  PlotKachchaIcon,
  PlotPuccaIcon,
  PlotUnknownIcon,
  WaveformBars,
} from "../components/common/Illustrations";
import { ErrorBanner } from "../components/common/States";
import { useApp } from "../context/AppContext";
import { useSpeech } from "../hooks/useSpeech";
import { t } from "../i18n/strings";
import type { CropType } from "../types/api";
import { getCurrentLocation, type Coordinates } from "../utils/geolocation";

const TOTAL_STEPS = 5;

export const SetupWizardPage: React.FC = () => {
  const { language, speechSpeed, setSessionFarmer } = useApp();
  const { listening, speak, toggleListening } = useSpeech(language, speechSpeed);
  const navigate = useNavigate();

  const [step, setStep] = useState(0);
  const [name, setName] = useState("");
  const [phone, setPhone] = useState("");
  const [pin, setPin] = useState("");
  const [crop, setCrop] = useState<CropType | "">("");
  const [bighaKind, setBighaKind] = useState<"pucca" | "kachcha" | "unknown">("unknown");
  const [areaValue, setAreaValue] = useState("");
  const [district, setDistrict] = useState("Kanpur Dehat");
  const [location, setLocation] = useState<Coordinates | null>(null);
  const [locationMessage, setLocationMessage] = useState<string | null>(null);
  const [locationBusy, setLocationBusy] = useState(false);
  const [helperMode, setHelperMode] = useState(false);
  const [manualOpen, setManualOpen] = useState(false);
  const [spokenPreview, setSpokenPreview] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const prompts =
    language === "hi"
      ? [
          "आपका नाम क्या है?",
          "आपका मोबाइल नंबर क्या है?",
          "अपना 6 अंकों का PIN दबाएँ",
          "आपकी मुख्य फसल कौन सी है?",
          "आपका खेत कितने बीघा है?",
        ]
      : [
          "What is your name?",
          "What is your mobile number?",
          "Tap your 6-digit PIN",
          "What is your main crop?",
          "How big is your plot?",
        ];

  const bighaFactor = bighaKind === "kachcha" ? 0.084 : 0.253;

  const captureLocation = async () => {
    setLocationBusy(true);
    setLocationMessage(null);
    try {
      setLocation(await getCurrentLocation());
      setLocationMessage(t(language, "locationSaved"));
    } catch {
      setLocationMessage(t(language, "locationPermissionError"));
    } finally {
      setLocationBusy(false);
    }
  };

  const handleVoiceResult = (text: string) => {
    setSpokenPreview(text);
    const devanagariDigits: Record<string, string> = {
      "०": "0", "१": "1", "२": "2", "३": "3", "४": "4",
      "५": "5", "६": "6", "७": "7", "८": "8", "९": "9",
    };
    const normalizedDigits = text.replace(/[०-९]/g, (digit) => devanagariDigits[digit] || digit);
    const digits = normalizedDigits.replace(/\D/g, "");
    if (step === 0) {
      setName(text);
    } else if (step === 1 && digits.length >= 10) {
      setPhone(digits.slice(-10));
    } else if (step === 3) {
      const lower = text.toLowerCase();
      if (lower.includes("आलू") || lower.includes("potato") || lower.includes("aloo") || lower.includes("alu")) setCrop("potato");
      else if (lower.includes("गेह") || lower.includes("गेंह") || lower.includes("wheat") || lower.includes("gehun")) setCrop("wheat");
      else if (lower.includes("धान") || lower.includes("चावल") || lower.includes("rice") || lower.includes("paddy") || lower.includes("dhan")) setCrop("paddy");
    } else if (step === 4) {
      const hindiNumbers: Record<string, string> = {
        "पचास": "50", "चालीस": "40", "तीस": "30", "पच्चीस": "25", "बीस": "20",
        "पंद्रह": "15", "बारह": "12", "ग्यारह": "11", "दस": "10", "नौ": "9",
        "आठ": "8", "सात": "7", "छह": "6", "पांच": "5", "पाँच": "5", "चार": "4",
        "तीन": "3", "दो": "2", "एक": "1", "आधा": "0.5", "डेढ़": "1.5", "ढाई": "2.5",
        "सौ": "100",
      };
      const numMatch = normalizedDigits.match(/(\d+(?:\.\d+)?)/);
      if (numMatch) setAreaValue(numMatch[1]);
      else {
        const wordMatch = Object.entries(hindiNumbers).find(([word]) => text.includes(word));
        if (wordMatch) setAreaValue(wordMatch[1]);
      }
      if (text.includes("कच्चा") || text.toLowerCase().includes("kachcha")) setBighaKind("kachcha");
      else if (text.includes("पक्का") || text.toLowerCase().includes("pucca")) setBighaKind("pucca");
    }
  };

  const handleFinish = async () => {
    setError(null);
    setBusy(true);
    try {
      const res = await api.register({
        name: name.trim(),
        phone,
        pin,
        language,
        crop: crop || undefined,
        district: district.trim() || "Kanpur Dehat",
        ...(bighaKind === "unknown"
          ? {}
          : {
              area_value: Number(areaValue),
              area_unit: "bigha",
              bigha_to_ha: bighaFactor,
            }),
        ...(location ? { lat: location.lat, lon: location.lon } : {}),
      });
      setSessionFarmer(res.farmer);
      navigate("/");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not complete setup.");
    } finally {
      setBusy(false);
    }
  };

  const phoneValid = /^[6-9]\d{9}$/.test(phone);
  const areaNum = Number(areaValue);
  const areaValid = bighaKind === "unknown" || (Number.isFinite(areaNum) && areaNum > 0 && areaNum <= 500);

  const canNext =
    (step === 0 && name.trim().length >= 1) ||
    (step === 1 && phoneValid) ||
    (step === 2 && pin.length === 6) ||
    (step === 3 && crop !== "") ||
    (step === 4 && areaValid && district.trim().length >= 2);

  const goNext = () => {
    setSpokenPreview(null);
    setManualOpen(false);
    if (step === TOTAL_STEPS - 1) {
      void handleFinish();
    } else {
      setStep(step + 1);
    }
  };

  return (
    <div className="flex min-h-screen flex-col items-center justify-center bg-soil-50 px-4 py-6">
      <div className="animate-fade-up w-full max-w-md rounded-[2rem] border border-soil-200 bg-white shadow-card">
        {/* Header matching reference */}
        <div className="flex items-center justify-between border-b border-soil-100 px-5 py-3.5">
          <button
            type="button"
            onClick={() => {
              setSpokenPreview(null);
              if (step === 0) navigate("/start");
              else setStep(step - 1);
            }}
            className="flex h-10 w-10 items-center justify-center rounded-full hover:bg-cream-100"
            aria-label={t(language, "back")}
          >
            <ArrowLeft className="h-5 w-5 text-soil-900" />
          </button>
          <div className="flex items-center gap-1.5 font-bold text-leaf-800">
            <LeafLogo className="h-6 w-6" />
            <span>{t(language, "appName")}</span>
          </div>
          <div className="w-10" />
        </div>

        <div className="space-y-5 px-6 py-5">
          {/* Progress dots + step counter */}
          <div className="flex flex-col items-center gap-1.5">
            <div className="flex items-center gap-2">
              {Array.from({ length: TOTAL_STEPS }).map((_, i) => (
                <span
                  key={i}
                  className={`h-2.5 w-2.5 rounded-full transition-all ${
                    i === step
                      ? "scale-125 bg-leaf-600"
                      : i < step
                        ? "bg-leaf-500/70"
                        : "bg-soil-200"
                  }`}
                />
              ))}
            </div>
            <p className="text-xs font-medium text-soil-700">
              {language === "hi" ? `चरण ${step + 1} / ${TOTAL_STEPS}` : `Step ${step + 1} of ${TOTAL_STEPS}`}
            </p>
          </div>

          {/* Question + Listen pill */}
          <div className="flex flex-col items-center gap-2.5 text-center">
            <h1 className="text-2xl font-bold leading-tight text-soil-900">{prompts[step]}</h1>
            <button
              type="button"
              onClick={() =>
                speak(
                  step === 2
                    ? language === "hi"
                      ? "अपना 6 अंकों का PIN खुद दबाएँ।"
                      : "Please tap your own 6-digit PIN."
                    : prompts[step]
                )
              }
              className="inline-flex items-center gap-1.5 rounded-full border border-leaf-600/40 bg-leaf-50 px-4 py-1.5 text-sm font-semibold text-leaf-800 hover:bg-leaf-100"
            >
              <Volume2 className="h-4 w-4 text-saffron-600" />
              {t(language, "readAloud")}
            </button>
          </div>

          {error && <ErrorBanner message={error} />}

          {/* Step 0: Name */}
          {step === 0 && (
            <input
              type="text"
              autoFocus
              value={name}
              onChange={(e) => setName(e.target.value)}
              placeholder={language === "hi" ? "उदा. रमेश यादव" : "e.g. Ramesh Yadav"}
              className="touch-target w-full rounded-2xl border border-soil-200 bg-cream-50 px-4 py-3.5 text-center text-lg font-medium focus:border-leaf-600 focus:bg-white focus:outline-none"
            />
          )}

          {/* Step 1: Phone */}
          {step === 1 && (
            <div className="space-y-3">
              <input
                type="tel"
                inputMode="numeric"
                maxLength={10}
                value={phone}
                onChange={(e) => setPhone(e.target.value.replace(/\D/g, ""))}
                placeholder="9876543210"
                className="touch-target w-full rounded-2xl border border-soil-200 bg-cream-50 px-4 py-3.5 text-center text-xl font-bold tracking-widest focus:border-leaf-600 focus:bg-white focus:outline-none"
              />
              {phone.length === 10 && !phoneValid && (
                <p className="text-center text-xs font-semibold text-red-600">
                  {language === "hi"
                    ? "मोबाइल नंबर 6, 7, 8 या 9 से शुरू होना चाहिए।"
                    : "Mobile number must start with 6, 7, 8, or 9."}
                </p>
              )}
              <label className="flex items-center justify-center gap-2 text-xs text-soil-700">
                <input
                  type="checkbox"
                  checked={helperMode}
                  onChange={(e) => setHelperMode(e.target.checked)}
                  className="h-4 w-4 accent-leaf-600"
                />
                {language === "hi"
                  ? "परिवार या कार्यकर्ता मदद कर रहे हैं"
                  : "A relative or helper is assisting"}
              </label>
            </div>
          )}

          {/* Step 2: PIN (never spoken) */}
          {step === 2 && (
            <div className="space-y-3">
              {helperMode && (
                <p className="rounded-xl bg-saffron-50 px-3 py-2 text-center text-xs font-semibold text-saffron-700">
                  {language === "hi"
                    ? "कृपया फ़ोन किसान को दें ताकि वे अपना PIN खुद दर्ज करें।"
                    : "Hand the device to the farmer to enter their own PIN."}
                </p>
              )}
              <LargePinKeypad
                value={pin}
                onChange={setPin}
                disabled={busy}
                backspaceLabel={language === "hi" ? "हटाएं" : "Erase"}
                clearLabel={language === "hi" ? "मिटाएँ" : "Clear"}
              />
            </div>
          )}

          {/* Step 3: Crop visual cards */}
          {step === 3 && (
            <div className="grid grid-cols-3 gap-3">
              {([
                { id: "potato", emoji: "🥔", label: t(language, "potato") },
                { id: "wheat", emoji: "🌾", label: t(language, "wheat") },
                { id: "paddy", emoji: "🌿", label: t(language, "paddy") },
              ] as const).map((item) => {
                const active = crop === item.id;
                return (
                  <button
                    key={item.id}
                    type="button"
                    onClick={() => setCrop(item.id)}
                    className={`relative flex flex-col items-center gap-2 rounded-2xl border-2 px-2 py-4 transition ${
                      active
                        ? "border-leaf-600 bg-leaf-50 shadow-sm"
                        : "border-soil-200 bg-white hover:border-leaf-600/40"
                    }`}
                  >
                    {active && (
                      <span className="absolute right-2 top-2 flex h-5 w-5 items-center justify-center rounded-full bg-leaf-600 text-white">
                        <Check className="h-3 w-3 stroke-[3]" />
                      </span>
                    )}
                    <span className="text-3xl">{item.emoji}</span>
                    <span className="text-sm font-bold text-soil-900">{item.label}</span>
                  </button>
                );
              })}
            </div>
          )}

          {/* Step 4: Isometric Bigha cards matching ref 2 */}
          {step === 4 && (
            <div className="space-y-4">
              <div className="grid grid-cols-3 gap-2.5">
                {([
                  {
                    id: "pucca",
                    Icon: PlotPuccaIcon,
                    title: language === "hi" ? "पक्का बीघा" : "Pucca Bigha",
                    sub: language === "hi" ? "(~3025 वर्ग गज)" : "(Standard)",
                  },
                  {
                    id: "kachcha",
                    Icon: PlotKachchaIcon,
                    title: language === "hi" ? "कच्चा बीघा" : "Kachcha Bigha",
                    sub: language === "hi" ? "(~1008 वर्ग गज)" : "(Small)",
                  },
                  {
                    id: "unknown",
                    Icon: PlotUnknownIcon,
                    title: language === "hi" ? "पता नहीं" : "Not sure",
                    sub: language === "hi" ? "बाद में भरें" : "Add later",
                  },
                ] as const).map(({ id, Icon, title, sub }) => {
                  const active = bighaKind === id;
                  return (
                    <button
                      key={id}
                      type="button"
                      onClick={() => setBighaKind(id)}
                      className={`relative flex flex-col items-center rounded-2xl border-2 px-2 py-3 text-center transition ${
                        active
                          ? "border-leaf-600 bg-leaf-50/70 shadow-sm"
                          : "border-soil-200 bg-white hover:border-leaf-600/40"
                      }`}
                    >
                      {active && (
                        <span className="absolute right-1.5 top-1.5 flex h-5 w-5 items-center justify-center rounded-full bg-leaf-600 text-white">
                          <Check className="h-3 w-3 stroke-[3]" />
                        </span>
                      )}
                      <Icon className="mb-1 h-12 w-14" />
                      <span className="text-xs font-bold leading-tight text-soil-900">{title}</span>
                      <span className="mt-0.5 text-[10px] leading-tight text-soil-700">{sub}</span>
                    </button>
                  );
                })}
              </div>

              {(manualOpen || bighaKind !== "unknown") && (
                <div className="grid grid-cols-2 gap-3 rounded-2xl bg-cream-50 p-3">
                  <div>
                    <label className="text-[11px] font-semibold text-soil-700">
                      {language === "hi" ? "कितने बीघा?" : "How many bigha?"}
                    </label>
                    <input
                      type="number"
                      step="0.5"
                      min="0.1"
                      value={areaValue}
                      onChange={(e) => setAreaValue(e.target.value)}
                      className="mt-1 w-full rounded-xl border border-soil-200 bg-white px-3 py-2 text-base font-bold"
                    />
                  </div>
                  <div>
                    <label className="text-[11px] font-semibold text-soil-700">
                      {language === "hi" ? "ज़िला" : "District"}
                    </label>
                    <input
                      type="text"
                      value={district}
                      onChange={(e) => setDistrict(e.target.value)}
                      className="mt-1 w-full rounded-xl border border-soil-200 bg-white px-3 py-2 text-sm font-semibold"
                    />
                  </div>
                </div>
              )}

              <div className="rounded-2xl border border-leaf-600/20 bg-leaf-50/50 p-3">
                <button
                  type="button"
                  onClick={() => void captureLocation()}
                  disabled={locationBusy}
                  className="flex min-h-11 w-full items-center justify-center gap-2 rounded-xl bg-white px-3 py-2 text-sm font-semibold text-leaf-800 disabled:opacity-60"
                >
                  <MapPin className="h-4 w-4" />
                  {locationBusy ? t(language, "gettingLocation") : t(language, "usePhoneLocation")}
                </button>
                <p className="mt-2 text-center text-xs text-soil-700">
                  {locationMessage ??
                    (location
                      ? t(language, "preciseLocation")
                      : t(language, "approximateLocation"))}
                </p>
                <p className="mt-1 text-center text-[11px] text-soil-700/70">
                  {t(language, "gpsMustBeAtFarm")}
                </p>
              </div>
            </div>
          )}

          {/* Voice transcript confirmation box (from ref 2) */}
          {spokenPreview && step !== 2 && (
            <div className="rounded-2xl border border-soil-200 bg-cream-50 p-3.5 shadow-sm">
              <div className="mb-2.5 flex items-center justify-between gap-2">
                <p className="text-sm font-semibold text-soil-900">
                  <Volume2 className="mr-1 inline h-4 w-4 text-leaf-600" />
                  {language === "hi" ? "आपने कहा: " : "You said: "}
                  <span className="font-bold">{spokenPreview}</span>
                </p>
                <WaveformBars color="#7C8E79" active={listening} className="h-4" />
              </div>
              <div className="grid grid-cols-2 gap-2.5">
                <button
                  type="button"
                  onClick={goNext}
                  className="touch-target flex items-center justify-center gap-1 rounded-xl bg-leaf-600 py-2 text-sm font-bold text-white"
                >
                  <Check className="h-4 w-4" />
                  {language === "hi" ? "हाँ, सही है" : "Yes, correct"}
                </button>
                <button
                  type="button"
                  onClick={() => {
                    setSpokenPreview(null);
                    toggleListening(handleVoiceResult);
                  }}
                  className="touch-target flex items-center justify-center gap-1 rounded-xl border border-saffron-500/60 bg-white py-2 text-sm font-bold text-saffron-700"
                >
                  <RotateCcw className="h-4 w-4" />
                  {language === "hi" ? "फिर बोलें" : "Say again"}
                </button>
              </div>
            </div>
          )}

          {/* Large glowing orange microphone button (except PIN screen) */}
          {step !== 2 && (
            <div className="flex flex-col items-center gap-2 pt-1">
              <p className="text-xs font-semibold text-soil-800">
                {listening
                  ? t(language, "listening")
                  : language === "hi"
                    ? "बोलने के लिए दबाएँ"
                    : "Tap to speak"}
              </p>
              <button
                type="button"
                onClick={() => toggleListening(handleVoiceResult)}
                aria-label={t(language, "tapToSpeak")}
                className={`flex h-16 w-16 items-center justify-center rounded-full bg-saffron-500 text-white transition active:scale-95 ${
                  listening ? "mic-listening bg-red-600" : "shadow-orangeGlow hover:bg-saffron-600"
                }`}
              >
                {listening ? <MicOff className="h-7 w-7" /> : <Mic className="h-7 w-7" />}
              </button>
              <div className="mt-1 flex items-center gap-2.5">
                <button
                  type="button"
                  onClick={() => speak(prompts[step])}
                  className="inline-flex items-center gap-1 rounded-full border border-soil-200 bg-white px-3.5 py-1.5 text-xs font-semibold text-soil-800"
                >
                  <HelpCircle className="h-3.5 w-3.5 text-soil-700" />
                  {t(language, "help")}
                </button>
                <button
                  type="button"
                  onClick={() => setManualOpen(true)}
                  className="inline-flex items-center gap-1 rounded-full border border-soil-200 bg-white px-3.5 py-1.5 text-xs font-semibold text-soil-800"
                >
                  <Pencil className="h-3.5 w-3.5 text-leaf-600" />
                  {language === "hi" ? "हाथ से भरें" : "Type manually"}
                </button>
              </div>
            </div>
          )}

          {/* Primary continue button */}
          <button
            type="button"
            disabled={!canNext || busy}
            onClick={goNext}
            className={`touch-target w-full rounded-2xl py-3.5 text-base font-bold transition ${
              canNext && !busy
                ? "bg-leaf-600 text-white shadow-soft hover:bg-leaf-700"
                : "bg-soil-200/80 text-soil-700/60"
            }`}
          >
            {step === TOTAL_STEPS - 1
              ? busy
                ? t(language, "loading")
                : language === "hi"
                  ? "शुरू करें"
                  : "Finish setup"
              : language === "hi"
                ? "आगे बढ़ें →"
                : "Next →"}
          </button>
        </div>
      </div>
    </div>
  );
};
