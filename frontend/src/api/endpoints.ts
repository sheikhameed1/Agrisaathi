import type {
  AuthSessionResponse,
  CalculatorResult,
  ChatMessage,
  ConstraintItem,
  DecisionCard,
  ExternalAction,
  FarmerProfile,
  FollowUpAlert,
  Language,
  LocationSuggestion,
  MarketPrice,
  OutcomeItem,
  Plot,
  ReverseLocationResult,
  SchemeMatch,
  UPDistrict,
  WeatherResponse,
  PendingAction,
} from "../types/api";
import { apiFetch, getCsrfToken, setCsrfToken } from "./client";

export type StreamChatEvent =
  | { type: "status"; text: string }
  | { type: "token"; text: string }
  | { type: "card"; card: DecisionCard }
  | { type: "pending_action"; actions: PendingAction[] }
  | {
      type: "meta";
      safety_flag?: string | null;
      quick_replies?: string[];
      navigate_to?: string | null;
      external_action?: ExternalAction | null;
      request_location?: boolean;
      sources?: Array<{ name: string; date?: string; url?: string }>;
      used_fallback?: boolean;
    }
  | { type: "error"; message: string }
  | { type: "done" };

export const api = {
  async me(): Promise<AuthSessionResponse> {
    const res = await apiFetch<AuthSessionResponse>("/auth/me");
    setCsrfToken(res.csrf_token);
    return res;
  },

  async login(phone: string, pin: string): Promise<AuthSessionResponse> {
    const res = await apiFetch<AuthSessionResponse>("/auth/login", {
      method: "POST",
      body: JSON.stringify({ phone, pin }),
    });
    setCsrfToken(res.csrf_token);
    return res;
  },

  async register(payload: {
    name: string;
    phone: string;
    pin: string;
    language: Language;
    crop?: string;
    area_value?: number;
    area_unit?: string;
    bigha_to_ha?: number;
    district?: string;
    state?: string;
    location_label?: string;
    location_accuracy?: "approximate" | "gps";
    lat?: number;
    lon?: number;
  }): Promise<AuthSessionResponse> {
    const res = await apiFetch<AuthSessionResponse>("/auth/register", {
      method: "POST",
      body: JSON.stringify(payload),
    });
    setCsrfToken(res.csrf_token);
    return res;
  },

  async logout(): Promise<void> {
    await apiFetch("/auth/logout", { method: "POST" });
    setCsrfToken(null);
  },

  listPlots(): Promise<Plot[]> {
    return apiFetch<Plot[]>("/plots");
  },

  createPlot(payload: Record<string, unknown>): Promise<Plot> {
    return apiFetch<Plot>("/plots", { method: "POST", body: JSON.stringify(payload) });
  },

  updatePlot(plotId: string, payload: Record<string, unknown>): Promise<Plot> {
    return apiFetch<Plot>(`/plots/${plotId}`, { method: "PATCH", body: JSON.stringify(payload) });
  },

  selectPlot(plotId: string): Promise<Plot> {
    return apiFetch<Plot>(`/plots/${plotId}/select`, { method: "POST" });
  },

  deletePlot(plotId: string): Promise<{ ok: boolean }> {
    return apiFetch(`/plots/${plotId}`, { method: "DELETE" });
  },

  listUpDistricts(): Promise<UPDistrict[]> {
    return apiFetch<UPDistrict[]>("/location/districts");
  },

  searchLocations(q: string): Promise<LocationSuggestion[]> {
    return apiFetch<LocationSuggestion[]>(`/location/search?q=${encodeURIComponent(q)}`);
  },

  reverseLocation(lat: number, lon: number): Promise<ReverseLocationResult> {
    return apiFetch<ReverseLocationResult>(`/location/reverse?lat=${lat}&lon=${lon}`);
  },

  listConstraints(plotId?: string): Promise<ConstraintItem[]> {
    const q = plotId ? `?plot_id=${plotId}` : "";
    return apiFetch<ConstraintItem[]>(`/constraints${q}`);
  },

  createConstraint(payload: Record<string, unknown>): Promise<ConstraintItem> {
    return apiFetch<ConstraintItem>("/constraints", { method: "POST", body: JSON.stringify(payload) });
  },

  removeConstraint(id: string): Promise<{ ok: boolean }> {
    return apiFetch(`/constraints/${id}`, { method: "DELETE" });
  },

  undoLast(): Promise<{ ok: boolean; message: string }> {
    return apiFetch("/undo/last", { method: "POST" });
  },

  getPrices(params?: { district?: string; commodity?: string; refresh?: boolean }): Promise<MarketPrice[]> {
    const sp = new URLSearchParams();
    if (params?.district) sp.set("district", params.district);
    if (params?.commodity) sp.set("commodity", params.commodity);
    if (params?.refresh) sp.set("refresh", "true");
    const q = sp.toString() ? `?${sp.toString()}` : "";
    return apiFetch<MarketPrice[]>(`/prices${q}`);
  },

  runCalculator(payload: Record<string, unknown>): Promise<CalculatorResult> {
    return apiFetch<CalculatorResult>("/calculator/sell-store", {
      method: "POST",
      body: JSON.stringify(payload),
    });
  },

  getWeather(plotId?: string, refresh = false): Promise<WeatherResponse> {
    const sp = new URLSearchParams();
    if (plotId) sp.set("plot_id", plotId);
    if (refresh) sp.set("refresh", "true");
    const q = sp.toString() ? `?${sp.toString()}` : "";
    return apiFetch<WeatherResponse>(`/weather${q}`);
  },

  getTodayRecommendation(plotId?: string, fresh = false): Promise<DecisionCard> {
    const sp = new URLSearchParams();
    if (plotId) sp.set("plot_id", plotId);
    if (fresh) sp.set("fresh", "true");
    const q = sp.toString() ? `?${sp.toString()}` : "";
    return apiFetch<DecisionCard>(`/recommendations${q}`);
  },

  respondToCard(
    recId: string,
    payload: {
      choice: "accept" | "reject" | "edit" | "remind";
      reason_code?: string;
      reason_text?: string;
      remind_on?: string;
      confirm_constraint?: boolean;
      constraint_type?: string;
      constraint_detail?: Record<string, unknown>;
    }
  ): Promise<{ revised_card?: DecisionCard | null }> {
    return apiFetch(`/recommendations/${recId}/response`, {
      method: "POST",
      body: JSON.stringify(payload),
    });
  },

  getHistory(plotId?: string): Promise<DecisionCard[]> {
    const q = plotId ? `?plot_id=${plotId}` : "";
    return apiFetch<DecisionCard[]>(`/history${q}`);
  },

  getFollowUps(): Promise<FollowUpAlert[]> {
    return apiFetch<FollowUpAlert[]>("/alerts/follow-ups");
  },

  listOutcomes(): Promise<OutcomeItem[]> {
    return apiFetch<OutcomeItem[]>("/outcomes");
  },

  createOutcome(payload: Record<string, unknown>): Promise<OutcomeItem> {
    return apiFetch<OutcomeItem>("/outcomes", { method: "POST", body: JSON.stringify(payload) });
  },

  matchSchemes(plotId?: string): Promise<SchemeMatch[]> {
    const q = plotId ? `?plot_id=${plotId}` : "";
    return apiFetch<SchemeMatch[]>(`/schemes/match${q}`);
  },

  chat(
    message: string,
    language: Language,
    plotId?: string,
    deviceLat?: number,
    deviceLon?: number
  ): Promise<{
    reply: string;
    error?: string | null;
    language: string;
    safety_flag?: string | null;
    card?: DecisionCard | null;
    pending_actions: PendingAction[];
    quick_replies: string[];
    navigate_to?: string | null;
    external_action?: ExternalAction | null;
    sources: Array<{ name: string; date?: string; url?: string }>;
    used_fallback: boolean;
  }> {
    return apiFetch("/chat", {
      method: "POST",
      body: JSON.stringify({
        message,
        language,
        plot_id: plotId,
        ...(deviceLat !== undefined && deviceLon !== undefined
          ? { device_lat: deviceLat, device_lon: deviceLon }
          : {}),
      }),
    });
  },

  getChatHistory(limit = 30): Promise<ChatMessage[]> {
    return apiFetch<ChatMessage[]>(`/chat/history?limit=${limit}`);
  },

  getPendingActions(): Promise<PendingAction[]> {
    return apiFetch<PendingAction[]>("/actions/pending");
  },

  async streamChat(
    params: {
      message: string;
      language: Language;
      plotId?: string;
      deviceLat?: number;
      deviceLon?: number;
      signal?: AbortSignal;
    },
    onEvent: (event: StreamChatEvent) => void
  ): Promise<void> {
    const headers: Record<string, string> = {
      "Content-Type": "application/json",
      Accept: "text/event-stream",
      "Cache-Control": "no-cache",
    };
    const csrf = getCsrfToken();
    if (csrf) headers["X-CSRF-Token"] = csrf;

    const resp = await fetch("/api/v1/chat/stream", {
      method: "POST",
      headers,
      credentials: "include",
      signal: params.signal,
      body: JSON.stringify({
        message: params.message,
        language: params.language,
        plot_id: params.plotId,
        ...(params.deviceLat !== undefined && params.deviceLon !== undefined
          ? { device_lat: params.deviceLat, device_lon: params.deviceLon }
          : {}),
      }),
    });

    if (!resp.ok || !resp.body) {
      throw new Error(
        params.language === "hi"
          ? "चैट शुरू नहीं हो सकी। कृपया फिर कोशिश करें।"
          : "Could not start streaming chat. Please try again."
      );
    }

    const reader = resp.body.getReader();
    const decoder = new TextDecoder("utf-8");
    let buffer = "";

    while (true) {
      const { value, done } = await reader.read();
      if (done) break;
      buffer += decoder.decode(value, { stream: true });

      const frames = buffer.split("\n\n");
      buffer = frames.pop() || "";

      for (const frame of frames) {
        const line = frame
          .split("\n")
          .find((l) => l.startsWith("data: "));
        if (!line) continue;
        try {
          const parsed = JSON.parse(line.slice(6)) as StreamChatEvent;
          onEvent(parsed);
        } catch {
          // Skip malformed SSE frame safely
        }
      }
    }
  },

  async transcribeAudio(blob: Blob, language: Language): Promise<{ transcript: string }> {
    const fd = new FormData();
    fd.append("audio", blob, "query.webm");
    fd.append("language", language);
    return apiFetch<{ transcript: string }>("/voice/transcribe", { method: "POST", body: fd });
  },

  confirmAction(actionId: string): Promise<{ status: string; action_type: string }> {
    return apiFetch(`/actions/${actionId}/confirm`, { method: "POST" });
  },

  cancelAction(actionId: string): Promise<{ status: string }> {
    return apiFetch(`/actions/${actionId}/cancel`, { method: "POST" });
  },

  updatePreferences(payload: Partial<Pick<FarmerProfile, "name" | "language" | "speech_speed" | "text_scale">>): Promise<FarmerProfile> {
    return apiFetch<FarmerProfile>("/settings/preferences", {
      method: "PATCH",
      body: JSON.stringify(payload),
    });
  },

  changePin(current_pin: string, new_pin: string): Promise<{ ok: boolean; message: string }> {
    return apiFetch("/settings/pin", {
      method: "POST",
      body: JSON.stringify({ current_pin, new_pin }),
    });
  },

  exportData(): Promise<Record<string, unknown>> {
    return apiFetch<Record<string, unknown>>("/settings/data");
  },

  deleteData(current_pin: string): Promise<{ ok: boolean; message: string }> {
    return apiFetch("/settings/data", {
      method: "DELETE",
      body: JSON.stringify({ current_pin }),
    });
  },
};
