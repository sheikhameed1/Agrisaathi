import React, { useState } from "react";
import { useNavigate } from "react-router-dom";
import { Download, LogOut, Trash2 } from "lucide-react";
import { api } from "../api/endpoints";
import { ErrorBanner } from "../components/common/States";
import { AppShell } from "../components/layout/AppShell";
import { useApp } from "../context/AppContext";
import { t } from "../i18n/strings";

export const SettingsPage: React.FC = () => {
  const { farmer, language, speechSpeed, textScale, setLanguage, setSpeechSpeed, setTextScale, logout } = useApp();
  const navigate = useNavigate();

  const [currentPin, setCurrentPin] = useState("");
  const [newPin, setNewPin] = useState("");
  const [deletePin, setDeletePin] = useState("");
  const [msg, setMsg] = useState<string | null>(null);
  const [err, setErr] = useState<string | null>(null);

  const savePrefs = async (lang = language, speed = speechSpeed, scale = textScale) => {
    setErr(null);
    setMsg(null);
    try {
      await api.updatePreferences({ language: lang, speech_speed: speed, text_scale: scale });
      setLanguage(lang);
      setSpeechSpeed(speed);
      setTextScale(scale);
      setMsg(language === "hi" ? "सेटिंग सहेज ली गई।" : "Preferences saved.");
    } catch (e) {
      setErr(e instanceof Error ? e.message : "Could not save settings.");
    }
  };

  const handleChangePin = async (e: React.FormEvent) => {
    e.preventDefault();
    setErr(null);
    try {
      const res = await api.changePin(currentPin, newPin);
      setMsg(res.message);
      await logout();
      navigate("/login");
    } catch (e2) {
      setErr(e2 instanceof Error ? e2.message : "Could not change PIN.");
    }
  };

  const handleExport = async () => {
    setErr(null);
    try {
      const data = await api.exportData();
      const blob = new Blob([JSON.stringify(data, null, 2)], { type: "application/json" });
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = "agrisaathi-data.json";
      a.click();
      URL.revokeObjectURL(url);
    } catch (e2) {
      setErr(e2 instanceof Error ? e2.message : "Export failed.");
    }
  };

  const handleDeleteAll = async (e: React.FormEvent) => {
    e.preventDefault();
    setErr(null);
    try {
      await api.deleteData(deletePin);
      await logout();
      navigate("/start");
    } catch (e2) {
      setErr(e2 instanceof Error ? e2.message : "Could not delete data.");
    }
  };

  return (
    <AppShell>
      <div className="space-y-5">
        <h1 className="text-xl font-bold text-soil-900">{t(language, "settings")}</h1>

        {msg && <div className="rounded-xl bg-leaf-50 px-3 py-2 text-xs font-semibold text-leaf-800">{msg}</div>}
        {err && <ErrorBanner message={err} />}

        <section className="space-y-3 rounded-2xl border border-soil-800/10 bg-white p-5 shadow-sm">
          <p className="font-bold text-soil-900">{farmer?.name}</p>
          <p className="text-xs text-soil-800/70">{farmer?.phone}</p>

          <div className="grid gap-3 pt-2 sm:grid-cols-3">
            <div>
              <label className="text-xs font-semibold">{language === "hi" ? "भाषा" : "Language"}</label>
              <select
                value={language}
                onChange={(e) => void savePrefs(e.target.value as "hi" | "en", speechSpeed, textScale)}
                className="mt-1 w-full rounded-xl border border-soil-800/20 bg-white px-3 py-2 text-sm"
              >
                <option value="hi">हिन्दी</option>
                <option value="en">English</option>
              </select>
            </div>
            <div>
              <label className="text-xs font-semibold">
                {language === "hi" ? "आवाज़ की गति" : "Speech speed"} ({speechSpeed.toFixed(1)}x)
              </label>
              <input
                type="range"
                min="0.7"
                max="1.4"
                step="0.1"
                value={speechSpeed}
                onChange={(e) => void savePrefs(language, Number(e.target.value), textScale)}
                className="mt-2 w-full accent-leaf-600"
              />
            </div>
            <div>
              <label className="text-xs font-semibold">
                {language === "hi" ? "अक्षर का आकार" : "Text size"} ({Math.round(textScale * 100)}%)
              </label>
              <input
                type="range"
                min="0.9"
                max="1.4"
                step="0.1"
                value={textScale}
                onChange={(e) => void savePrefs(language, speechSpeed, Number(e.target.value))}
                className="mt-2 w-full accent-leaf-600"
              />
            </div>
          </div>
        </section>

        {/* Manual, PIN-gated Change PIN */}
        <form onSubmit={(e) => void handleChangePin(e)} className="space-y-3 rounded-2xl border border-soil-800/10 bg-white p-5 shadow-sm">
          <h2 className="font-bold text-soil-900">{language === "hi" ? "PIN बदलें" : "Change PIN"}</h2>
          <div className="grid gap-3 sm:grid-cols-2">
            <input
              type="password"
              inputMode="numeric"
              maxLength={6}
              required
              value={currentPin}
              onChange={(e) => setCurrentPin(e.target.value.replace(/\D/g, ""))}
              placeholder={language === "hi" ? "पुराना 6-अंक PIN" : "Current 6-digit PIN"}
              className="rounded-xl border border-soil-800/20 px-3 py-2.5 text-sm"
            />
            <input
              type="password"
              inputMode="numeric"
              maxLength={6}
              required
              value={newPin}
              onChange={(e) => setNewPin(e.target.value.replace(/\D/g, ""))}
              placeholder={language === "hi" ? "नया 6-अंक PIN" : "New 6-digit PIN"}
              className="rounded-xl border border-soil-800/20 px-3 py-2.5 text-sm"
            />
          </div>
          <button type="submit" className="rounded-xl bg-leaf-600 px-4 py-2 text-sm font-semibold text-white">
            {language === "hi" ? "PIN अपडेट करें" : "Update PIN"}
          </button>
        </form>

        {/* Export / Delete data */}
        <section className="space-y-3 rounded-2xl border border-red-200 bg-white p-5 shadow-sm">
          <button
            type="button"
            onClick={() => void handleExport()}
            className="flex items-center gap-2 rounded-xl border border-soil-800/20 px-4 py-2 text-sm font-semibold"
          >
            <Download className="h-4 w-4" />
            {language === "hi" ? "मेरा डेटा डाउनलोड करें (JSON)" : "Export my data (JSON)"}
          </button>

          <form onSubmit={(e) => void handleDeleteAll(e)} className="flex flex-wrap items-center gap-2 pt-2">
            <input
              type="password"
              inputMode="numeric"
              maxLength={6}
              required
              value={deletePin}
              onChange={(e) => setDeletePin(e.target.value.replace(/\D/g, ""))}
              placeholder={language === "hi" ? "हटाने के लिए PIN" : "PIN to delete account"}
              className="rounded-xl border border-red-200 px-3 py-2 text-sm"
            />
            <button
              type="submit"
              className="flex items-center gap-1 rounded-xl bg-red-600 px-4 py-2 text-sm font-semibold text-white"
            >
              <Trash2 className="h-4 w-4" />
              {language === "hi" ? "सभी डेटा हटाएं" : "Delete all data"}
            </button>
          </form>
        </section>

        <button
          type="button"
          onClick={async () => {
            await logout();
            navigate("/start");
          }}
          className="touch-target flex w-full items-center justify-center gap-2 rounded-2xl border border-soil-800/20 bg-white py-3 text-sm font-bold text-soil-900"
        >
          <LogOut className="h-4 w-4" />
          {t(language, "logout")}
        </button>
      </div>
    </AppShell>
  );
};
