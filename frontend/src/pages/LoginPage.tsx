import React, { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { ArrowLeft, Lock, Volume2 } from "lucide-react";
import { api } from "../api/endpoints";
import { LargePinKeypad } from "../components/auth/LargePinKeypad";
import { LeafLogo } from "../components/common/Illustrations";
import { ErrorBanner } from "../components/common/States";
import { useApp } from "../context/AppContext";
import { useSpeech } from "../hooks/useSpeech";
import { t } from "../i18n/strings";

export const LoginPage: React.FC = () => {
  const { language, speechSpeed, setSessionFarmer } = useApp();
  const { speak } = useSpeech(language, speechSpeed);
  const navigate = useNavigate();

  const [phone, setPhone] = useState("");
  const [pin, setPin] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const speakInstruction = () => {
    // Never speaks digits — only explains how to log in
    speak(
      language === "hi"
        ? "अपना 10 अंकों का मोबाइल नंबर लिखें और फिर 6 अंकों का PIN दबाएँ। PIN किसी को न बताएँ।"
        : "Enter your 10-digit mobile number and then tap your 6-digit PIN. Do not share your PIN."
    );
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    if (pin.length !== 6) {
      setError(language === "hi" ? "कृपया 6 अंकों का PIN दर्ज करें।" : "Please enter your 6-digit PIN.");
      return;
    }
    setBusy(true);
    try {
      const res = await api.login(phone, pin);
      setSessionFarmer(res.farmer);
      navigate("/");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Login failed.");
      setPin("");
    } finally {
      setBusy(false);
    }
  };

  const ready = phone.length === 10 && pin.length === 6 && !busy;

  return (
    <div className="flex min-h-screen flex-col items-center justify-center bg-soil-50 px-4 py-6">
      <div className="animate-fade-up w-full max-w-md rounded-[2rem] border border-soil-200 bg-white shadow-card">
        {/* Clean top bar */}
        <div className="flex items-center justify-between border-b border-soil-100 px-5 py-3.5">
          <Link to="/start" className="flex h-10 w-10 items-center justify-center rounded-full hover:bg-cream-100" aria-label={t(language, "back")}>
            <ArrowLeft className="h-5 w-5 text-soil-900" />
          </Link>
          <div className="flex items-center gap-1.5 font-bold text-leaf-800">
            <LeafLogo className="h-6 w-6" />
            <span>{t(language, "appName")}</span>
          </div>
          <div className="w-10" />
        </div>

        <form onSubmit={(e) => void handleSubmit(e)} className="space-y-5 px-6 py-6">
          <div className="text-center">
            <h1 className="inline text-2xl font-bold leading-snug text-soil-900">
              {language === "hi" ? "अपना 6 अंकों का PIN दबाएँ " : "Enter your 6-digit PIN "}
            </h1>
            <button
              type="button"
              onClick={speakInstruction}
              className="ml-1 inline-flex items-center gap-1 rounded-full bg-saffron-500 px-3 py-1 align-middle text-sm font-bold text-white shadow-sm hover:bg-saffron-600"
            >
              <Volume2 className="h-4 w-4" />
              {t(language, "readAloud")}
            </button>
          </div>

          {error && <ErrorBanner message={error} />}

          <div>
            <label className="mb-1.5 block text-xs font-semibold text-soil-700">
              {t(language, "phoneLabel")}
            </label>
            <input
              type="tel"
              inputMode="numeric"
              maxLength={10}
              required
              value={phone}
              onChange={(e) => setPhone(e.target.value.replace(/\D/g, ""))}
              placeholder="9999900001"
              className="touch-target w-full rounded-2xl border border-soil-200 bg-cream-50 px-4 py-3 text-lg font-semibold tracking-wider text-soil-900 focus:border-leaf-600 focus:bg-white focus:outline-none"
            />
          </div>

          <LargePinKeypad
            value={pin}
            onChange={setPin}
            disabled={busy}
            backspaceLabel={language === "hi" ? "हटाएं" : "Erase"}
            clearLabel={language === "hi" ? "मिटाएँ" : "Clear"}
          />

          <p className="flex items-center justify-center gap-1.5 text-xs font-medium text-soil-700">
            <Lock className="h-3.5 w-3.5" />
            {language === "hi" ? "PIN किसी को न बताएँ" : "Never share your PIN with anyone"}
          </p>

          <button
            type="submit"
            disabled={!ready}
            className={`touch-target w-full rounded-2xl py-4 text-lg font-bold transition ${
              ready
                ? "bg-leaf-600 text-white shadow-soft hover:bg-leaf-700 active:scale-[0.99]"
                : "bg-soil-200/80 text-soil-700/60"
            }`}
          >
            {busy ? t(language, "loading") : language === "hi" ? "आगे बढ़ें" : "Continue"}
          </button>

          <p className="text-center text-xs text-soil-700/80">
            {language === "hi"
              ? "नए किसान हैं? "
              : "New here? "}
            <Link to="/setup" className="font-semibold text-leaf-700 underline">
              {t(language, "setupBtn")}
            </Link>
          </p>
        </form>
      </div>
    </div>
  );
};
