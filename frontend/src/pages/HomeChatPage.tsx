import React, { useEffect, useRef, useState } from "react";
import { useNavigate } from "react-router-dom";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import {
  AlertTriangle,
  ArrowUp,
  Check,
  CloudSun,
  Droplets,
  MapPin,
  Mic,
  MicOff,
  Navigation,
  Square,
  Sprout,
  Sparkles,
  TrendingUp,
  Volume2,
  X,
} from "lucide-react";
import { api } from "../api/endpoints";
import { DecisionCardView } from "../components/decision/DecisionCardView";
import { ErrorBanner } from "../components/common/States";
import { AppShell } from "../components/layout/AppShell";
import { useApp } from "../context/AppContext";
import { useSpeech } from "../hooks/useSpeech";
import { cropLabel, t } from "../i18n/strings";
import type { ChatMessage, PendingAction } from "../types/api";
import { getCurrentLocation, type Coordinates } from "../utils/geolocation";

const stripMarkdown = (text: string) =>
  text.replace(/[*_`]/g, "").replace(/^[-•]\s+/gm, "");

const renderMarkdown = (text: string) =>
  text.split("\n").map((line, index) => {
    if (/^[-•]\s/.test(line)) {
      return (
        <div key={index} className="flex gap-2">
          <span>•</span>
          <span>{line.replace(/^[-•]\s*/, "").replace(/\*\*([^*]+)\*\*/g, "$1")}</span>
        </div>
      );
    }
    const parts = line.split(/(\*\*[^*]+\*\*)/g);
    return (
      <span key={index}>
        {parts.map((part, partIndex) =>
          part.startsWith("**") && part.endsWith("**") ? (
            <strong key={partIndex}>{part.slice(2, -2)}</strong>
          ) : (
            <span key={partIndex}>{part}</span>
          )
        )}
        {index < text.split("\n").length - 1 ? <br /> : null}
      </span>
    );
  });

export const HomeChatPage: React.FC = () => {
  const { farmer, language, speechSpeed, selectedPlot, refreshPlots } = useApp();
  const {
    listening,
    transcribing,
    speaking,
    heardText,
    error: speechErr,
    speak,
    stopSpeaking,
    toggleListening,
    stopAndTranscribe,
  } = useSpeech(language, speechSpeed);
  const queryClient = useQueryClient();
  const navigate = useNavigate();

  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [inputText, setInputText] = useState("");
  const [sending, setSending] = useState(false);
  const [streamStatus, setStreamStatus] = useState<string | null>(null);
  const [quickReplies, setQuickReplies] = useState<string[]>([]);
  const [pendingActions, setPendingActions] = useState<PendingAction[]>([]);
  const [chatErr, setChatErr] = useState<string | null>(null);
  const [deviceCoords, setDeviceCoords] = useState<Coordinates | null>(null);
  const [gpsBusy, setGpsBusy] = useState(false);
  const sendingRef = useRef(false);
  const abortControllerRef = useRef<AbortController | null>(null);
  const typingTimerRef = useRef<number | null>(null);
  const bottomRef = useRef<HTMLDivElement | null>(null);

  useEffect(
    () => () => {
      abortControllerRef.current?.abort();
      if (typingTimerRef.current !== null) {
        window.clearTimeout(typingTimerRef.current);
        typingTimerRef.current = null;
      }
    },
    []
  );

  useEffect(() => {
    const nearEnd =
      window.innerHeight + window.scrollY >
      document.body.scrollHeight - 200;
    if (nearEnd) bottomRef.current?.scrollIntoView({ block: "end" });
  }, [messages]);

  const alertsQuery = useQuery({
    queryKey: ["followUps"],
    queryFn: () => api.getFollowUps(),
    enabled: !!farmer,
  });

  const chatHistoryQuery = useQuery({
    queryKey: ["chatHistory", farmer?.id],
    queryFn: () => api.getChatHistory(),
    enabled: !!farmer,
  });

  const pendingActionsQuery = useQuery({
    queryKey: ["pendingActions", farmer?.id],
    queryFn: () => api.getPendingActions(),
    enabled: !!farmer,
  });

  useEffect(() => {
    if (pendingActionsQuery.data?.length) {
      setPendingActions((prev) => {
        const seen = new Set(prev.map((a) => a.id));
        const merged = [...prev];
        for (const a of pendingActionsQuery.data!) {
          if (!seen.has(a.id)) merged.push(a);
        }
        return merged;
      });
    }
  }, [pendingActionsQuery.data]);

  useEffect(() => {
    if (!messages.length && !sendingRef.current && chatHistoryQuery.data?.length) {
      setMessages(chatHistoryQuery.data);
    }
  }, [chatHistoryQuery.data, messages.length]);

  const toggleLiveGps = async () => {
    if (deviceCoords) {
      setDeviceCoords(null);
      return;
    }
    setGpsBusy(true);
    setChatErr(null);
    try {
      setDeviceCoords(await getCurrentLocation());
    } catch {
      setChatErr(t(language, "locationPermissionError"));
    } finally {
      setGpsBusy(false);
    }
  };

  const sendMessage = async (
    text: string,
    overrideCoords?: Coordinates | null,
    existingUserMessageId?: string
  ) => {
    const trimmed = text.trim();
    if (!trimmed || sendingRef.current) return;

    sendingRef.current = true;
    const controller = new AbortController();
    abortControllerRef.current = controller;
    const requestTimeout = window.setTimeout(() => controller.abort(), 40000);
    const assistantId = `chat-${Date.now()}-${Math.random().toString(36).slice(2)}`;
    const userMessageId = existingUserMessageId ?? `user-${assistantId}`;
    setChatErr(null);
    setStreamStatus(null);
    setQuickReplies([]);
    setMessages((prev) => [
      ...prev,
      ...(existingUserMessageId ? [] : [{ id: userMessageId, role: "user" as const, content: trimmed }]),
      { id: assistantId, role: "assistant" as const, content: "" },
    ]);
    if (!existingUserMessageId) setInputText("");
    setSending(true);

    let activeCoords = overrideCoords ?? deviceCoords;
    if (!activeCoords && navigator.permissions?.query) {
      try {
        const perm = await navigator.permissions.query({ name: "geolocation" });
        if (perm.state === "granted") {
          activeCoords = await getCurrentLocation();
          setDeviceCoords(activeCoords);
        }
      } catch {
        // Ignore permission query errors; proceed without live GPS
      }
    }

    let assistantText = "";
    let streamError: string | null = null;
    let navigateTo: string | null = null;
    let requestLocation = false;
    let retryCoords: Coordinates | null = null;
    let pending = "";
    let finished = false;
    const append = (text: string) =>
      setMessages((prev) =>
        prev.map((message) =>
          message.id === assistantId
            ? { ...message, content: message.content + text }
            : message
        )
      );
    const typing = new Promise<void>((resolve) => {
      const tick = () => {
        typingTimerRef.current = null;
        if (controller.signal.aborted) {
          if (pending) {
            append(pending);
            pending = "";
          }
          resolve();
          return;
        }
        const words = pending.match(/\s*\S+\s*/g);
        if (words) {
          const part = words.slice(0, Math.ceil(words.length / 12)).join("");
          pending = pending.slice(part.length);
          append(part);
        }
        if (finished && !pending.trim()) {
          resolve();
          return;
        }
        typingTimerRef.current = window.setTimeout(tick, 35);
      };
      tick();
    });

    try {
      try {
        await api.streamChat(
          {
            message: trimmed,
            language,
            plotId: selectedPlot?.id,
            deviceLat: activeCoords?.lat,
            deviceLon: activeCoords?.lon,
            signal: controller.signal,
          },
          (event) => {
            if (event.type === "status") {
              setStreamStatus(event.text);
            } else if (event.type === "token") {
              assistantText += event.text;
              pending += event.text;
              setStreamStatus(null);
            } else if (event.type === "card") {
              setMessages((prev) =>
                prev.map((message) =>
                  message.id === assistantId ? { ...message, card: event.card } : message
                )
              );
            } else if (event.type === "pending_action") {
              setPendingActions((prev) => [...event.actions, ...prev]);
            } else if (event.type === "meta") {
              navigateTo = event.navigate_to ?? null;
              requestLocation = Boolean(event.request_location);
              setQuickReplies(event.quick_replies ?? []);
              setMessages((prev) =>
                prev.map((message) =>
                  message.id === assistantId
                    ? {
                        ...message,
                        safety_flag: event.safety_flag,
                        quick_replies: event.quick_replies,
                        external_action: event.external_action ?? null,
                        sources: event.sources,
                        used_fallback: event.used_fallback,
                      }
                    : message
                )
              );
            } else if (event.type === "error") {
              streamError = event.message;
            }
          }
        );
      } finally {
        finished = true;
      }

      await typing;
      if (streamError) throw new Error(streamError);
      if (requestLocation && !activeCoords) {
        try {
          retryCoords = await getCurrentLocation(6000);
          setDeviceCoords(retryCoords);
          setMessages((prev) => prev.filter((message) => message.id !== assistantId));
        } catch {
          const fallbackMsg =
            language === "hi"
              ? "माफ़ कीजिए, आपके फोन की लाइव लोकेशन समय पर नहीं मिल सकी (शायद GPS अनुमति बंद है)। कृपया ब्राउज़र में लोकेशन की अनुमति दें या ऊपर 'मेरा लाइव GPS' बटन दबाएँ।"
              : "Sorry, I couldn't get your live phone GPS in time (permission may be blocked). Please allow location access in your browser or tap 'Share live GPS' above.";
          setMessages((prev) =>
            prev.map((message) =>
              message.id === assistantId ? { ...message, content: fallbackMsg } : message
            )
          );
          setChatErr(t(language, "locationPermissionError"));
          speak(fallbackMsg);
        }
      } else {
        if (assistantText) speak(stripMarkdown(assistantText));
        if (navigateTo) navigate(`/${navigateTo}`);
      }
    } catch (err) {
      if (typingTimerRef.current !== null) {
        window.clearTimeout(typingTimerRef.current);
        typingTimerRef.current = null;
      }
      if (controller.signal.aborted) {
        setMessages((prev) =>
          prev.filter(
            (message) =>
              message.id !== userMessageId &&
              (message.id !== assistantId || Boolean(message.content))
          )
        );
        setInputText((prev) => prev || trimmed);
      } else {
        setChatErr(err instanceof Error ? err.message : "Could not send message.");
        setMessages((prev) =>
          prev.filter((message) => message.id !== assistantId || Boolean(message.content))
        );
      }
    } finally {
      window.clearTimeout(requestTimeout);
      if (abortControllerRef.current === controller) abortControllerRef.current = null;
      sendingRef.current = false;
      setSending(false);
      setStreamStatus(null);
      if (!controller.signal.aborted && !retryCoords) {
        void queryClient.invalidateQueries({ queryKey: ["chatHistory", farmer?.id] });
      }
      void refreshPlots();
      if (retryCoords && !controller.signal.aborted) {
        void sendMessage(trimmed, retryCoords, userMessageId);
      }
    }
  };

  const stopGeneration = () => abortControllerRef.current?.abort();

  const handleConfirmAction = async (id: string) => {
    try {
      await api.confirmAction(id);
      setPendingActions((prev) => prev.filter((action) => action.id !== id));
      void queryClient.invalidateQueries({ queryKey: ["followUps"] });
      void queryClient.invalidateQueries({ queryKey: ["chatHistory", farmer?.id] });
      setChatErr(null);
    } catch (error) {
      setChatErr(error instanceof Error ? error.message : "Confirmation failed or expired.");
    }
  };

  const handleCancelAction = async (id: string) => {
    await api.cancelAction(id);
    setPendingActions((prev) => prev.filter((action) => action.id !== id));
  };

  const handleCardRespond = async (
    recId: string,
    payload: {
      choice: "accept" | "reject" | "remind";
      reason_code?: string;
      reason_text?: string;
      remind_on?: string;
      confirm_constraint?: boolean;
      constraint_type?: string;
      constraint_detail?: Record<string, unknown>;
    }
  ) => {
    const res = await api.respondToCard(recId, payload);
    void queryClient.invalidateQueries({ queryKey: ["followUps"] });
    if (res.revised_card) {
      setMessages((prev) => [
        ...prev,
        {
          role: "assistant",
          content:
            language === "hi"
              ? "आपकी बताई स्थिति सहेजकर सलाह अपडेट कर दी गई है।"
              : "Saved your constraint and updated the advice card.",
          card: res.revised_card,
        },
      ]);
    }
  };

  const greeting = language === "hi" ? `नमस्ते ${farmer?.name || ""}` : `Hello ${farmer?.name || ""}`;
  const welcomeTitle =
    language === "hi" ? "आज मैं आपकी क्या मदद करूँ?" : "What can I help you with today?";
  const thinkingLabel = language === "hi" ? "जवाब तैयार कर रही हूँ..." : "Thinking through your question...";

  const suggestions = [
    {
      icon: TrendingUp,
      label: language === "hi" ? "मंडी भाव और बिक्री" : "Market prices & selling",
      prompt: language === "hi" ? "मेरी फसल का आज का मंडी भाव क्या है?" : "What is today's mandi price for my crop?",
      tone: "bg-leaf-50 text-leaf-700",
    },
    {
      icon: CloudSun,
      label: language === "hi" ? "आज का मौसम" : "Today's weather",
      prompt: language === "hi" ? "आज मौसम कैसा रहेगा?" : "What should I expect from today's weather?",
      tone: "bg-sky-50 text-sky-700",
    },
    {
      icon: Droplets,
      label: language === "hi" ? "सिंचाई की सलाह" : "Irrigation advice",
      prompt: language === "hi" ? "क्या आज मुझे सिंचाई करनी चाहिए?" : "Should I irrigate my field today?",
      tone: "bg-saffron-50 text-saffron-700",
    },
    {
      icon: Sprout,
      label: language === "hi" ? "फसल की देखभाल" : "Crop care",
      prompt: language === "hi" ? "मेरी फसल के लिए अभी क्या ध्यान रखें?" : "What should I watch for in my crop right now?",
      tone: "bg-cream-100 text-soil-800",
    },
  ];

  return (
    <AppShell>
      <div className="mx-auto flex min-h-[calc(100dvh-9rem)] max-w-3xl flex-col">
        <header className="mb-5 flex items-center justify-between gap-3">
          <div className="min-w-0">
            <p className="text-sm font-medium text-soil-800/65">{greeting}</p>
            <div className="mt-1 flex items-center gap-2">
              <h1 className="text-2xl font-bold tracking-tight text-soil-900">
                {language === "hi" ? "आपका खेती साथी" : "Your farming companion"}
              </h1>
              <span className="flex h-8 w-8 items-center justify-center rounded-xl bg-leaf-100 text-leaf-700">
                <Sprout className="h-4 w-4" />
              </span>
            </div>
          </div>
        </header>

        {selectedPlot ? (
          <div className="mb-4 flex items-center gap-2 rounded-2xl border border-leaf-600/15 bg-white px-4 py-3 text-sm shadow-soft">
            <span className="flex h-9 w-9 shrink-0 items-center justify-center rounded-xl bg-leaf-50 text-leaf-700">
              <Sprout className="h-5 w-5" />
            </span>
            <div className="min-w-0 flex-1">
              <p className="truncate font-semibold text-soil-900">
                {selectedPlot.name} <span className="font-normal text-soil-800/60">· {cropLabel(language, selectedPlot.crop)}</span>
              </p>
              <p className="flex items-center gap-1 text-xs text-soil-800/60">
                <MapPin className="h-3 w-3" />
                {selectedPlot.district}
              </p>
            </div>
            <button
              type="button"
              onClick={() => void toggleLiveGps()}
              disabled={gpsBusy}
              className={`inline-flex items-center gap-1 rounded-full px-2.5 py-1 text-[11px] font-semibold transition ${
                deviceCoords
                  ? "bg-leaf-600 text-white"
                  : "bg-leaf-50 text-leaf-700 hover:bg-leaf-100"
              } disabled:opacity-60`}
            >
              <Navigation className="h-3 w-3" />
              {deviceCoords ? t(language, "liveGpsActive") : t(language, "shareLiveGps")}
            </button>
          </div>
        ) : (
          <button
            onClick={() => navigate("/farm")}
            className="mb-4 flex items-center justify-between rounded-2xl border border-dashed border-leaf-600/30 bg-white px-4 py-3 text-left text-sm text-leaf-800"
          >
            <span>{language === "hi" ? "अपनी फसल की खास सलाह के लिए खेत जोड़ें" : "Add a farm for advice tailored to your crops"}</span>
            <Sprout className="h-5 w-5 shrink-0" />
          </button>
        )}

        {alertsQuery.data?.map((alert) => (
          <div
            key={alert.recommendation_id}
            className="mb-3 flex items-start gap-2.5 rounded-2xl border border-harvest-600/25 bg-harvest-50 p-3 text-sm text-harvest-700"
          >
            <AlertTriangle className="mt-0.5 h-5 w-5 shrink-0" />
            <span>{language === "hi" ? alert.message_hi : alert.message_en}</span>
          </div>
        ))}

        {pendingActions.map((action) => {
          const isExpired = action.status === "expired" || new Date(action.expires_at).getTime() <= Date.now();
          const isOffline = typeof navigator !== "undefined" && !navigator.onLine;
          const changes = (action.payload_json as { changes?: Record<string, { old: unknown; new: unknown }> } | undefined)?.changes;
          return (
            <div
              key={action.id}
              className={`mb-3 rounded-2xl border p-4 ${
                isExpired ? "border-soil-300 bg-soil-100/80 opacity-80" : "border-leaf-600/25 bg-leaf-50"
              }`}
            >
              <div className="flex items-center justify-between gap-2">
                <p className="text-sm font-bold text-leaf-800">
                  {language === "hi" ? action.summary_hi : action.summary_en}
                </p>
                {isExpired && (
                  <span className="rounded-full bg-amber-100 px-2 py-0.5 text-[11px] font-bold text-amber-800">
                    {language === "hi" ? "समय समाप्त" : "Expired"}
                  </span>
                )}
              </div>
              {changes && Object.keys(changes).length > 0 && (
                <ul className="mt-2 space-y-1 rounded-xl bg-white/80 p-2.5 text-xs text-soil-800">
                  {Object.entries(changes).map(([field, diff]) => (
                    <li key={field} className="flex flex-wrap gap-1.5">
                      <span className="font-semibold">{field}:</span>
                      <span className="text-soil-700/70 line-through">{String(diff.old ?? "—")}</span>
                      <span>→</span>
                      <span className="font-bold text-leaf-800">{String(diff.new ?? "—")}</span>
                    </li>
                  ))}
                </ul>
              )}
              <div className="mt-3 flex gap-2">
                <button
                  disabled={isExpired || isOffline}
                  onClick={() => void handleConfirmAction(action.id)}
                  className="touch-target flex flex-1 items-center justify-center gap-1.5 rounded-xl bg-leaf-600 py-2 text-sm font-bold text-white disabled:opacity-40"
                >
                  <Check className="h-4 w-4" />
                  {t(language, "confirm")}
                </button>
                <button
                  onClick={() => void handleCancelAction(action.id)}
                  className="touch-target flex items-center justify-center gap-1 rounded-xl border border-soil-800/20 bg-white px-4 py-2 text-sm font-semibold"
                >
                  <X className="h-4 w-4" />
                  {t(language, "cancel")}
                </button>
              </div>
            </div>
          );
        })}

        <section
          aria-live="polite"
          aria-label={language === "hi" ? "चैट संदेश" : "Chat messages"}
          className="flex-1 space-y-5 pb-5"
        >
          {messages.length === 0 && chatHistoryQuery.isLoading ? (
            <div className="flex min-h-48 items-center justify-center text-sm text-soil-800/60" role="status">
              {t(language, "loading")}
            </div>
          ) : messages.length === 0 ? (
            <div className="animate-fade-up py-7 sm:py-12">
              <div className="mx-auto mb-5 flex h-14 w-14 items-center justify-center rounded-2xl bg-leaf-600 text-white shadow-soft">
                <Sparkles className="h-7 w-7" />
              </div>
              <h2 className="text-center text-2xl font-bold tracking-tight text-soil-900 sm:text-3xl">
                {welcomeTitle}
              </h2>
              <p className="mx-auto mt-2 max-w-md text-center text-sm leading-6 text-soil-800/65">
                {language === "hi"
                  ? "मंडी, मौसम, फसल या खेती से जुड़ा कोई भी सवाल पूछें। मैं आपकी भाषा में मदद करूँगी।"
                  : "Ask me anything about markets, weather, crops, or farming. I’m here to help."}
              </p>
              <div className="mt-7 grid grid-cols-1 gap-2.5 sm:grid-cols-2">
                {suggestions.map(({ icon: Icon, label, prompt, tone }) => (
                  <button
                    key={label}
                    type="button"
                    disabled={sending}
                    onClick={() => void sendMessage(prompt)}
                    className="group flex min-h-[76px] items-center gap-3 rounded-2xl border border-soil-800/10 bg-white p-3.5 text-left shadow-soft transition hover:-translate-y-0.5 hover:border-leaf-600/30 hover:shadow-card disabled:opacity-60"
                  >
                    <span className={`flex h-11 w-11 shrink-0 items-center justify-center rounded-xl ${tone}`}>
                      <Icon className="h-5 w-5" />
                    </span>
                    <span className="min-w-0 flex-1">
                      <span className="block text-sm font-semibold text-soil-900">{label}</span>
                      <span className="mt-0.5 block truncate text-xs text-soil-800/55">{prompt}</span>
                    </span>
                    <ArrowUp className="h-4 w-4 rotate-45 text-soil-800/35 transition group-hover:text-leaf-700" />
                  </button>
                ))}
              </div>
            </div>
          ) : (
            messages.map((message, index) => {
              const isUser = message.role === "user";
              const isActiveAssistant = sending && index === messages.length - 1 && !isUser;
              return (
                <article
                  key={message.id || index}
                  className={`animate-fade-up flex gap-2.5 ${isUser ? "justify-end" : "justify-start"}`}
                >
                  {!isUser && (
                    <span className="mt-1 flex h-8 w-8 shrink-0 items-center justify-center rounded-xl bg-leaf-100 text-leaf-700">
                      <Sprout className="h-4 w-4" />
                    </span>
                  )}
                  <div className={`min-w-0 ${isUser ? "max-w-[88%]" : "w-full max-w-[calc(100%-2.75rem)]"}`}>
                    <div
                      className={`rounded-2xl px-4 py-3 text-sm leading-7 ${
                        isUser
                          ? "rounded-br-md bg-leaf-600 text-white shadow-soft"
                          : message.safety_flag?.startsWith("emergency")
                            ? "rounded-tl-md border border-red-300 bg-red-50 text-red-900"
                            : "rounded-tl-md border border-soil-800/10 bg-white text-soil-900 shadow-soft"
                      }`}
                    >
                      <div className={`whitespace-pre-wrap ${isActiveAssistant && message.content ? "streaming-cursor" : ""}`}>
                        {message.content
                          ? renderMarkdown(message.content)
                          : (isActiveAssistant ? streamStatus || thinkingLabel : "")}
                      </div>
                      {isActiveAssistant && !message.content && !streamStatus && (
                        <span className="inline-flex gap-1 pt-1" aria-label={thinkingLabel}>
                          <span className="h-1.5 w-1.5 animate-bounce rounded-full bg-leaf-600 [animation-delay:-0.3s]" />
                          <span className="h-1.5 w-1.5 animate-bounce rounded-full bg-leaf-600 [animation-delay:-0.15s]" />
                          <span className="h-1.5 w-1.5 animate-bounce rounded-full bg-leaf-600" />
                        </span>
                      )}
                    </div>
                    {!isUser && message.content && (
                      <div className="mt-1.5 flex flex-wrap items-center gap-x-3 gap-y-1 px-1">
                        <button
                          type="button"
                          onClick={() => speak(stripMarkdown(message.content))}
                          className="inline-flex items-center gap-1 text-xs font-medium text-soil-800/60 hover:text-leaf-700"
                        >
                          <Volume2 className="h-3.5 w-3.5" />
                          {t(language, "readAloud")}
                        </button>
                        {speaking && (
                          <button
                            type="button"
                            onClick={stopSpeaking}
                            className="inline-flex items-center gap-1 rounded-full bg-saffron-50 px-2.5 py-0.5 text-xs font-semibold text-saffron-700 hover:bg-saffron-100"
                          >
                            <Square className="h-3 w-3 fill-current" />
                            {t(language, "stopRead")}
                          </button>
                        )}
                        {message.used_fallback && (
                          <span className="text-[11px] text-harvest-700">
                            {language === "hi" ? "सीमित सेवा" : "Limited service"}
                          </span>
                        )}
                        {message.sources?.length ? (
                          <span className="flex flex-wrap items-center gap-x-2 gap-y-1 text-[11px] text-soil-800/50">
                            <span>{language === "hi" ? "स्रोत" : "Sources"}:</span>
                            {message.sources.map((source, sourceIndex) =>
                              source.url ? (
                                <a
                                  key={`${source.url}-${sourceIndex}`}
                                  href={source.url}
                                  target="_blank"
                                  rel="noopener noreferrer"
                                  className="underline hover:text-leaf-700"
                                >
                                  {source.name}
                                </a>
                              ) : (
                                <span key={`${source.name}-${sourceIndex}`}>{source.name}</span>
                              )
                            )}
                          </span>
                        ) : null}
                      </div>
                    )}
                    {!isUser && message.external_action?.type === "google_maps" && (
                      <div className="mt-2.5">
                        <button
                          type="button"
                          onClick={() =>
                            window.open(
                              message.external_action!.url,
                              "_blank",
                              "noopener,noreferrer"
                            )
                          }
                          className="touch-target inline-flex items-center gap-2 rounded-xl bg-leaf-600 px-4 py-2.5 text-xs font-bold text-white shadow-soft transition hover:bg-leaf-700"
                        >
                          <Navigation className="h-4 w-4" />
                          {t(language, "openInGoogleMaps")} — {message.external_action.label}
                        </button>
                      </div>
                    )}
                    {message.card && (
                      <div className="mt-3">
                        <DecisionCardView
                          card={message.card}
                          language={language}
                          onSpeak={speak}
                          onRespond={(payload) => handleCardRespond(message.card!.id, payload)}
                          compact
                        />
                      </div>
                    )}
                  </div>
                </article>
              );
            })
          )}
        </section>

        {(chatErr || speechErr) && <ErrorBanner message={chatErr || speechErr || ""} />}

        {heardText && (
          <p className="mb-2 text-center text-xs text-soil-800/65">
            {language === "hi" ? "सुना गया: " : "Heard: "}
            <span className="font-semibold">“{heardText}”</span>
          </p>
        )}

        {messages.length > 0 && quickReplies.length > 0 && !sending && (
          <div className="mb-2 flex flex-wrap justify-center gap-2">
            {quickReplies.map((suggestion) => (
              <button
                key={suggestion}
                type="button"
                disabled={sending}
                onClick={() => void sendMessage(suggestion)}
                className="rounded-full border border-leaf-600/20 bg-white px-3.5 py-2 text-xs font-medium text-leaf-800 transition hover:border-leaf-600/40 hover:bg-leaf-50 disabled:opacity-50"
              >
                {suggestion}
              </button>
            ))}
          </div>
        )}

        <div ref={bottomRef} />

        <form
          onSubmit={(event) => {
            event.preventDefault();
            void (async () => {
              let finalMsg = inputText.trim();
              if (listening) {
                const spoken = (await stopAndTranscribe()).trim();
                finalMsg = [finalMsg, spoken].filter(Boolean).join(" ").trim();
              }
              if (finalMsg) {
                setInputText("");
                void sendMessage(finalMsg);
              }
            })();
          }}
          className="sticky bottom-2 z-10 rounded-[1.6rem] border border-soil-800/10 bg-white/95 p-2.5 shadow-card backdrop-blur-md"
        >
          <div className="flex items-end gap-2">
            <button
              type="button"
              disabled={sending || transcribing}
              onClick={() =>
                toggleListening((transcript) =>
                  setInputText((prev) => (prev.trim() ? `${prev.trim()} ${transcript}` : transcript))
                )
              }
              className={`touch-target flex h-12 w-12 shrink-0 items-center justify-center rounded-2xl text-white transition active:scale-95 disabled:opacity-50 ${
                listening ? "mic-listening bg-red-600" : "bg-saffron-500 hover:bg-saffron-600"
              }`}
              aria-label={listening ? t(language, "listening") : t(language, "tapToSpeak")}
            >
              {listening ? <MicOff className="h-5 w-5" /> : <Mic className="h-5 w-5" />}
            </button>
            <label className="sr-only" htmlFor="chat-message">
              {t(language, "askPlaceholder")}
            </label>
            <textarea
              id="chat-message"
              rows={1}
              value={inputText}
              onChange={(event) => setInputText(event.target.value)}
              onKeyDown={(event) => {
                if (event.key === "Enter" && !event.shiftKey) {
                  event.preventDefault();
                  event.currentTarget.form?.requestSubmit();
                }
              }}
              placeholder={t(language, "askPlaceholder")}
              className="max-h-32 min-h-12 flex-1 resize-y rounded-2xl border-0 bg-transparent px-2 py-3 text-sm leading-6 text-soil-900 outline-none placeholder:text-soil-800/45 focus:ring-0"
            />
            {sending ? (
              <button
                type="button"
                onClick={stopGeneration}
                className="touch-target flex h-12 w-12 shrink-0 items-center justify-center rounded-2xl border border-soil-800/15 bg-soil-50 text-soil-800"
                aria-label={language === "hi" ? "जवाब रोकें" : "Stop response"}
              >
                <Square className="h-4 w-4 fill-current" />
              </button>
            ) : (
              <button
                type="submit"
                disabled={transcribing || (!inputText.trim() && !listening)}
                className="touch-target flex h-12 shrink-0 items-center justify-center gap-1.5 rounded-2xl bg-leaf-600 px-3 text-white transition hover:bg-leaf-700 disabled:bg-soil-100 disabled:text-soil-800/35"
                aria-label={t(language, "send")}
              >
                <ArrowUp className="h-5 w-5" />
                <span className="text-sm font-semibold">
                  {transcribing
                    ? language === "hi"
                      ? "लिख रहे हैं..."
                      : "Transcribing..."
                    : t(language, "send")}
                </span>
              </button>
            )}
          </div>
          <p className="pt-1 text-center text-[10px] text-soil-800/45">
            {sending
              ? language === "hi"
                ? "जवाब तैयार हो रहा है · रोकने के लिए बटन दबाएं"
                : "A reply is being generated · tap stop to cancel"
              : transcribing
                ? language === "hi"
                  ? "आवाज़ को टेक्स्ट में बदला जा रहा है..."
                  : "Transcribing your voice before sending..."
                : listening
                  ? language === "hi"
                    ? "माइक चालू है · बंद करने के लिए माइक दबाएं या सीधे भेजें"
                    : "Mic is on · tap mic to stop or tap Send to transcribe & send"
                  : language === "hi"
                    ? "AI से सलाह लें · ज़रूरी फैसलों में आधिकारिक जानकारी भी जांचें"
                    : "AI guidance · verify important decisions with official sources"}
          </p>
        </form>
      </div>
    </AppShell>
  );
};
