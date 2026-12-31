import React, { useState } from "react";
import { useNavigate } from "react-router-dom";
import { ArrowRight, Check, MessageCircle, Volume2 } from "lucide-react";
import { FarmerHeroIllustration, LeafLogo } from "../components/common/Illustrations";
import { useApp } from "../context/AppContext";
import { useSpeech } from "../hooks/useSpeech";
import { t } from "../i18n/strings";
import type { Language } from "../types/api";

export const StartPage: React.FC = () => {
  const { language, speechSpeed, setLanguage } = useApp();
  const { speak } = useSpeech(language, speechSpeed);
  const navigate = useNavigate();
  const [showAuthChoice, setShowAuthChoice] = useState(false);

  const previewLanguage = (lang: Language, e: React.MouseEvent) => {
    e.stopPropagation();
    setLanguage(lang);
    const sample =
      lang === "hi"
        ? "नमस्ते! कृषिसाथी में आपका स्वागत है। आगे बढ़ने के लिए हरा बटन दबाएँ।"
        : "Hello! Welcome to Agrisaathi. Tap the green button to continue.";
    speak(sample);
  };

  return (
    <div className="flex min-h-screen flex-col items-center justify-center bg-soil-50 px-4 py-8">
      <div className="animate-fade-up w-full max-w-md rounded-[2rem] border border-soil-200 bg-white px-6 py-8 shadow-card sm:px-8">
        {/* Brand header */}
        <div className="flex items-center justify-center gap-2">
          <LeafLogo className="h-8 w-8" />
          <span className="text-2xl font-bold tracking-tight text-leaf-800">
            {t(language, "appName")}
          </span>
        </div>

        {/* Friendly farmer + wheat illustration */}
        <div className="my-5 flex justify-center">
          <FarmerHeroIllustration className="h-44 w-44 sm:h-48 sm:w-48" />
        </div>

        {!showAuthChoice ? (
          <>
            <h1 className="mb-5 text-center text-2xl font-bold text-soil-900">
              {language === "hi" ? "अपनी भाषा चुनिए" : "Choose your language"}
            </h1>

            <div className="space-y-3.5">
              {/* Hindi option card */}
              <div
                role="button"
                tabIndex={0}
                onClick={() => setLanguage("hi")}
                onKeyDown={(e) => e.key === "Enter" && setLanguage("hi")}
                className={`touch-target flex cursor-pointer items-center justify-between rounded-2xl border-2 px-5 py-4 transition ${
                  language === "hi"
                    ? "border-leaf-600 bg-leaf-600 text-white shadow-soft"
                    : "border-soil-200 bg-cream-50 text-soil-900 hover:border-leaf-600/40"
                }`}
              >
                <div className="flex items-center gap-3">
                  {language === "hi" ? (
                    <Check className="h-5 w-5 shrink-0 stroke-[2.8]" />
                  ) : (
                    <span className="h-5 w-5 shrink-0 rounded-full border-2 border-soil-200" />
                  )}
                  <MessageCircle className={`h-5 w-5 shrink-0 ${language === "hi" ? "text-leaf-100" : "text-leaf-600"}`} />
                  <span className="text-xl font-bold">हिंदी</span>
                </div>
                <button
                  type="button"
                  onClick={(e) => previewLanguage("hi", e)}
                  aria-label="हिंदी सुनें"
                  className={`flex h-10 w-10 items-center justify-center rounded-full transition ${
                    language === "hi" ? "bg-white/15 text-white hover:bg-white/25" : "bg-soil-100 text-soil-700 hover:bg-soil-200"
                  }`}
                >
                  <Volume2 className="h-5 w-5" />
                </button>
              </div>

              {/* English option card */}
              <div
                role="button"
                tabIndex={0}
                onClick={() => setLanguage("en")}
                onKeyDown={(e) => e.key === "Enter" && setLanguage("en")}
                className={`touch-target flex cursor-pointer items-center justify-between rounded-2xl border-2 px-5 py-4 transition ${
                  language === "en"
                    ? "border-leaf-600 bg-leaf-600 text-white shadow-soft"
                    : "border-soil-200 bg-cream-50 text-soil-900 hover:border-leaf-600/40"
                }`}
              >
                <div className="flex items-center gap-3">
                  {language === "en" ? (
                    <Check className="h-5 w-5 shrink-0 stroke-[2.8]" />
                  ) : (
                    <span className="h-5 w-5 shrink-0 rounded-full border-2 border-soil-200" />
                  )}
                  <MessageCircle className={`h-5 w-5 shrink-0 ${language === "en" ? "text-leaf-100" : "text-leaf-600"}`} />
                  <div className="leading-tight">
                    <div className="text-xl font-bold">अंग्रेज़ी</div>
                    <div className={`text-xs ${language === "en" ? "text-leaf-100" : "text-soil-700"}`}>
                      English
                    </div>
                  </div>
                </div>
                <button
                  type="button"
                  onClick={(e) => previewLanguage("en", e)}
                  aria-label="Listen to English"
                  className={`flex h-10 w-10 items-center justify-center rounded-full transition ${
                    language === "en" ? "bg-white/15 text-white hover:bg-white/25" : "bg-soil-100 text-soil-700 hover:bg-soil-200"
                  }`}
                >
                  <Volume2 className="h-5 w-5" />
                </button>
              </div>
            </div>

            <button
              type="button"
              onClick={() => setShowAuthChoice(true)}
              className="touch-target mt-7 flex w-full items-center justify-center gap-2 rounded-2xl bg-leaf-600 py-4 text-lg font-bold text-white shadow-soft transition hover:bg-leaf-700 active:scale-[0.99]"
            >
              <span>{language === "hi" ? "आगे बढ़ें" : "Continue"}</span>
              <ArrowRight className="h-5 w-5" />
            </button>
          </>
        ) : (
          <div className="animate-fade-up space-y-3.5">
            <h1 className="text-center text-2xl font-bold text-soil-900">
              {language === "hi" ? "कैसे शुरू करें?" : "How would you like to start?"}
            </h1>
            <p className="text-center text-sm text-soil-700">
              {t(language, "tagline")}
            </p>
            <button
              type="button"
              onClick={() => navigate("/login")}
              className="touch-target mt-2 w-full rounded-2xl bg-leaf-600 py-4 text-lg font-bold text-white shadow-soft hover:bg-leaf-700"
            >
              {t(language, "loginBtn")}
            </button>
            <button
              type="button"
              onClick={() => navigate("/setup")}
              className="touch-target w-full rounded-2xl border-2 border-leaf-600 bg-leaf-50 py-4 text-lg font-bold text-leaf-800 hover:bg-leaf-100"
            >
              {t(language, "setupBtn")}
            </button>
            <button
              type="button"
              onClick={() => setShowAuthChoice(false)}
              className="w-full py-2 text-sm font-medium text-soil-700 underline"
            >
              {language === "hi" ? "भाषा बदलें" : "Change language"}
            </button>
          </div>
        )}

        <p className="mt-6 text-center text-xs text-soil-700/80">
          {language === "hi"
            ? "कानपुर देहात, उ.प्र. · गेहूँ, धान और आलू"
            : "Kanpur Dehat, UP · Wheat, Paddy & Potato"}
        </p>
      </div>
    </div>
  );
};
