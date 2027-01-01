import React, { useEffect, useState } from "react";
import { Link, useLocation, useNavigate } from "react-router-dom";
import {
  CloudSun,
  Grid,
  HelpCircle,
  History,
  Home,
  Landmark,
  Phone,
  Sprout,
  TrendingUp,
  User,
  WifiOff,
  X,
} from "lucide-react";
import { useApp } from "../../context/AppContext";
import { useSpeech } from "../../hooks/useSpeech";
import { cropLabel, t } from "../../i18n/strings";

interface Props {
  children: React.ReactNode;
  helpText?: string;
}

export const AppShell: React.FC<Props> = ({ children, helpText }) => {
  const { farmer, language, speechSpeed, plots, selectedPlot, selectPlot } = useApp();
  const { speak } = useSpeech(language, speechSpeed);
  const [menuOpen, setMenuOpen] = useState(false);
  const [offline, setOffline] = useState(() => (typeof navigator !== "undefined" ? !navigator.onLine : false));
  const location = useLocation();
  const navigate = useNavigate();

  useEffect(() => {
    const onOffline = () => setOffline(true);
    const onOnline = () => setOffline(false);
    window.addEventListener("offline", onOffline);
    window.addEventListener("online", onOnline);
    return () => {
      window.removeEventListener("offline", onOffline);
      window.removeEventListener("online", onOnline);
    };
  }, []);

  const handleHelp = () => {
    const defaultHelp =
      language === "hi"
        ? "यह कृषिसाथी ऐप है। नीचे दिए गए मेनू बटन से मंडी भाव, मेरा खेत, मौसम और इतिहास देखें। होम स्क्रीन पर माइक दबाकर बोल सकते हैं।"
        : "This is Agrisaathi. Use the Menu button to open Markets, My Farm, Weather, and History. On Home, tap the mic to ask by voice.";
    speak(helpText || defaultHelp);
  };

  return (
    <div className="flex min-h-screen flex-col bg-soil-50">
      <header className="sticky top-0 z-30 border-b border-soil-800/10 bg-white/95 backdrop-blur">
        <div className="mx-auto flex max-w-4xl items-center justify-between gap-2 px-4 py-2.5">
          <Link to="/" className="flex items-center gap-2 font-bold text-leaf-800">
            <span className="flex h-9 w-9 items-center justify-center rounded-xl bg-leaf-600 text-white">
              <Sprout className="h-5 w-5" />
            </span>
            <span className="text-base">{t(language, "appName")}</span>
          </Link>

          {plots.length > 0 && (
            <select
              aria-label="Selected plot"
              value={selectedPlot?.id || ""}
              onChange={(e) => void selectPlot(e.target.value)}
              className="max-w-[170px] truncate rounded-xl border border-leaf-600/25 bg-leaf-50 px-2.5 py-1.5 text-xs font-semibold text-leaf-800"
            >
              {plots.map((p) => (
                <option key={p.id} value={p.id}>
                  {p.name} ({cropLabel(language, p.crop)})
                </option>
              ))}
            </select>
          )}

          <div className="flex items-center gap-1.5">
            <button
              type="button"
              onClick={handleHelp}
              className="flex h-10 items-center gap-1 rounded-xl bg-harvest-50 px-2.5 text-xs font-semibold text-harvest-700 hover:bg-harvest-100"
              title={t(language, "help")}
            >
              <HelpCircle className="h-4 w-4" />
              <span className="hidden sm:inline">{t(language, "help")}</span>
            </button>
            <button
              type="button"
              onClick={() => setMenuOpen(true)}
              className="flex h-10 items-center gap-1 rounded-xl bg-leaf-600 px-3 text-xs font-semibold text-white hover:bg-leaf-700"
            >
              <Grid className="h-4 w-4" />
              <span>{t(language, "menu")}</span>
            </button>
            <button
              type="button"
              onClick={() => navigate("/settings")}
              aria-label={t(language, "settings")}
              className="flex h-10 w-10 items-center justify-center rounded-xl border border-soil-800/15 bg-white text-soil-800 hover:bg-soil-50"
            >
              <User className="h-5 w-5" />
            </button>
          </div>
        </div>
        {offline && (
          <div className="flex items-center justify-center gap-2 bg-amber-100 px-3 py-1.5 text-xs font-semibold text-amber-900">
            <WifiOff className="h-3.5 w-3.5" />
            {language === "hi"
              ? "ऑफ़लाइन मोड — केवल सहेजा गया डेटा दिख रहा है (पुष्टि अभी उपलब्ध नहीं)"
              : "Offline mode — showing saved data only (confirmations disabled offline)"}
          </div>
        )}
      </header>

      <main className="mx-auto w-full max-w-4xl flex-1 px-4 py-4 pb-10">
        {farmer?.is_demo && (
          <div className="mb-3 rounded-xl border border-harvest-600/20 bg-harvest-50 px-3 py-1.5 text-center text-xs font-medium text-harvest-700">
            {language === "hi"
              ? "डेमो खाता — दिखाए गए भाव/मौसम DEMO हो सकते हैं।"
              : "DEMO account — sample prices/weather may be labelled DEMO DATA."}
          </div>
        )}
        {children}
      </main>

      {/* Single "मेनू" tile drawer (Pesticide QR tile intentionally hidden until Phase 2) */}
      {menuOpen && (
        <div className="fixed inset-0 z-50 flex items-end justify-center bg-black/40 p-4 sm:items-center">
          <div className="w-full max-w-md rounded-3xl bg-white p-5 shadow-xl">
            <div className="mb-4 flex items-center justify-between">
              <h2 className="text-lg font-bold text-soil-900">{t(language, "menu")}</h2>
              <button
                onClick={() => setMenuOpen(false)}
                className="flex h-9 w-9 items-center justify-center rounded-full bg-soil-100"
              >
                <X className="h-5 w-5" />
              </button>
            </div>
            <div className="grid grid-cols-2 gap-3">
              {[
                { to: "/", label: t(language, "home"), icon: Home, color: "bg-leaf-50 text-leaf-700" },
                { to: "/market", label: t(language, "marketTile"), icon: TrendingUp, color: "bg-harvest-50 text-harvest-700" },
                { to: "/farm", label: t(language, "farmTile"), icon: Sprout, color: "bg-leaf-50 text-leaf-700" },
                { to: "/weather", label: t(language, "weatherTile"), icon: CloudSun, color: "bg-sky-50 text-sky-700" },
                { to: "/history", label: t(language, "historyTile"), icon: History, color: "bg-soil-100 text-soil-800" },
                { to: "/schemes", label: t(language, "schemesTile"), icon: Landmark, color: "bg-amber-50 text-amber-800" },
              ].map((tile) => {
                const Icon = tile.icon;
                const active = location.pathname === tile.to;
                return (
                  <button
                    key={tile.to}
                    type="button"
                    onClick={() => {
                      setMenuOpen(false);
                      navigate(tile.to);
                    }}
                    className={`flex flex-col items-center gap-2 rounded-2xl border p-4 font-semibold transition ${
                      active
                        ? "border-leaf-600 bg-leaf-50 ring-2 ring-leaf-600/20"
                        : "border-soil-800/10 bg-white hover:bg-soil-50"
                    }`}
                  >
                    <span className={`flex h-12 w-12 items-center justify-center rounded-2xl ${tile.color}`}>
                      <Icon className="h-6 w-6" />
                    </span>
                    <span className="text-sm">{tile.label}</span>
                  </button>
                );
              })}
            </div>
            <div className="mt-4 flex flex-wrap gap-2 border-t border-soil-800/10 pt-3">
              <a
                href="tel:18001801551"
                className="inline-flex flex-1 items-center justify-center gap-1.5 rounded-xl border border-leaf-600/30 bg-leaf-50 px-3 py-2 text-xs font-bold text-leaf-800"
              >
                <Phone className="h-3.5 w-3.5" />
                {language === "hi" ? "किसान कॉल सेंटर 1800-180-1551" : "KCC 1800-180-1551"}
              </a>
              <a
                href="tel:108"
                className="inline-flex items-center justify-center gap-1.5 rounded-xl border border-red-300 bg-red-50 px-3 py-2 text-xs font-bold text-red-800"
              >
                <Phone className="h-3.5 w-3.5" />
                {language === "hi" ? "आपातकाल 108" : "Emergency 108"}
              </a>
            </div>
          </div>
        </div>
      )}
    </div>
  );
};
