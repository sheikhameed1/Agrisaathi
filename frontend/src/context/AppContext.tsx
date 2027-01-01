import React, { createContext, useCallback, useContext, useEffect, useState } from "react";
import { api } from "../api/endpoints";
import type { FarmerProfile, Language, Plot } from "../types/api";

interface AppState {
  farmer: FarmerProfile | null;
  authLoading: boolean;
  language: Language;
  speechSpeed: number;
  textScale: number;
  plots: Plot[];
  selectedPlot: Plot | null;
  setLanguage: (lang: Language) => void;
  setSpeechSpeed: (speed: number) => void;
  setTextScale: (scale: number) => void;
  setSessionFarmer: (farmer: FarmerProfile | null) => void;
  refreshPlots: () => Promise<void>;
  selectPlot: (plotId: string) => Promise<void>;
  logout: () => Promise<void>;
}

const AppContext = createContext<AppState | null>(null);

export const AppProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const [farmer, setFarmer] = useState<FarmerProfile | null>(null);
  const [authLoading, setAuthLoading] = useState(true);
  const [language, setLangState] = useState<Language>(() => {
    const saved = localStorage.getItem("agrisaathi_lang");
    return saved === "en" ? "en" : "hi";
  });
  const [speechSpeed, setSpeedState] = useState(1.0);
  const [textScale, setScaleState] = useState(1.0);
  const [plots, setPlots] = useState<Plot[]>([]);

  useEffect(() => {
    document.documentElement.style.setProperty("--text-scale", String(textScale));
    document.documentElement.lang = language;
  }, [textScale, language]);

  const refreshPlots = useCallback(async () => {
    try {
      const list = await api.listPlots();
      setPlots(list);
    } catch {
      setPlots([]);
    }
  }, []);

  useEffect(() => {
    (async () => {
      try {
        const res = await api.me();
        setFarmer(res.farmer);
        setLangState(res.farmer.language);
        setSpeedState(res.farmer.speech_speed || 1.0);
        setScaleState(res.farmer.text_scale || 1.0);
        await refreshPlots();
      } catch {
        setFarmer(null);
      } finally {
        setAuthLoading(false);
      }
    })();
  }, [refreshPlots]);

  const setLanguage = (lang: Language) => {
    setLangState(lang);
    localStorage.setItem("agrisaathi_lang", lang);
  };

  const setSessionFarmer = (f: FarmerProfile | null) => {
    setFarmer(f);
    if (f) {
      setLanguage(f.language);
      setSpeedState(f.speech_speed || 1.0);
      setScaleState(f.text_scale || 1.0);
      void refreshPlots();
    } else {
      setPlots([]);
    }
  };

  const selectPlot = async (plotId: string) => {
    await api.selectPlot(plotId);
    await refreshPlots();
  };

  const logout = async () => {
    try {
      await api.logout();
    } finally {
      setFarmer(null);
      setPlots([]);
      if ("serviceWorker" in navigator && navigator.serviceWorker.controller) {
        navigator.serviceWorker.controller.postMessage({ type: "CLEAR_AUTH_CACHE" });
      }
      if ("caches" in window) {
        void caches.keys().then((keys) => Promise.all(keys.map((k) => caches.delete(k))));
      }
    }
  };

  const selectedPlot = plots.find((p) => p.is_selected) || plots[0] || null;

  return (
    <AppContext.Provider
      value={{
        farmer,
        authLoading,
        language,
        speechSpeed,
        textScale,
        plots,
        selectedPlot,
        setLanguage,
        setSpeechSpeed: setSpeedState,
        setTextScale: setScaleState,
        setSessionFarmer,
        refreshPlots,
        selectPlot,
        logout,
      }}
    >
      {children}
    </AppContext.Provider>
  );
};

export function useApp(): AppState {
  const ctx = useContext(AppContext);
  if (!ctx) throw new Error("useApp must be used inside AppProvider");
  return ctx;
}
