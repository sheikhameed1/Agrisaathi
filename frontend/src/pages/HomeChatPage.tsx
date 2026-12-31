import React, { useState } from "react";
import { useNavigate } from "react-router-dom";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { AlertTriangle, Check, Keyboard, Mic, MicOff, Send, Volume2, X } from "lucide-react";
import { api } from "../api/endpoints";
import { DecisionCardView } from "../components/decision/DecisionCardView";
import { EmptyState, ErrorBanner, LoadingState } from "../components/common/States";
import { AppShell } from "../components/layout/AppShell";
import { useApp } from "../context/AppContext";
import { useSpeech } from "../hooks/useSpeech";
import { t } from "../i18n/strings";
import type { ChatMessage, PendingAction } from "../types/api";

export const HomeChatPage: React.FC = () => {
  const { farmer, language, speechSpeed, selectedPlot } = useApp();
  const { listening, speaking, heardText, error: speechErr, speak, stopSpeaking, toggleListening } =
    useSpeech(language, speechSpeed);
  const queryClient = useQueryClient();
  const navigate = useNavigate();

  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [inputText, setInputText] = useState("");
  const [showKeyboard, setShowKeyboard] = useState(false);
  const [sending, setSending] = useState(false);
  const [pendingActions, setPendingActions] = useState<PendingAction[]>([]);
  const [chatErr, setChatErr] = useState<string | null>(null);

  const todayQuery = useQuery({
    queryKey: ["todayCard", selectedPlot?.id],
    queryFn: () => api.getTodayRecommendation(selectedPlot?.id),
    enabled: !!selectedPlot,
  });

  const alertsQuery = useQuery({
    queryKey: ["followUps"],
    queryFn: () => api.getFollowUps(),
    enabled: !!farmer,
  });

  const sendMessage = async (text: string) => {
    const trimmed = text.trim();
    if (!trimmed) return;
    setChatErr(null);
    setMessages((prev) => [...prev, { role: "user", content: trimmed }]);
    setInputText("");
    setSending(true);
    try {
      const res = await api.chat(trimmed, language, selectedPlot?.id);
      setMessages((prev) => [
        ...prev,
        {
          role: "assistant",
          content: res.reply,
          safety_flag: res.safety_flag,
          card: res.card,
          quick_replies: res.quick_replies,
          sources: res.sources,
          used_fallback: res.used_fallback,
        },
      ]);
      if (res.pending_actions?.length) {
        setPendingActions((prev) => [...res.pending_actions, ...prev]);
      }
      if (res.card) {
        void queryClient.invalidateQueries({ queryKey: ["todayCard"] });
      }
      if (res.navigate_to) {
        navigate(`/${res.navigate_to}`);
      }
      speak(res.reply);
    } catch (err) {
      setChatErr(err instanceof Error ? err.message : "Could not send message.");
    } finally {
      setSending(false);
    }
  };

  const handleConfirmAction = async (id: string) => {
    await api.confirmAction(id);
    setPendingActions((prev) => prev.filter((a) => a.id !== id));
    void queryClient.invalidateQueries({ queryKey: ["todayCard"] });
    void queryClient.invalidateQueries({ queryKey: ["followUps"] });
  };

  const handleCancelAction = async (id: string) => {
    await api.cancelAction(id);
    setPendingActions((prev) => prev.filter((a) => a.id !== id));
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
    void queryClient.invalidateQueries({ queryKey: ["todayCard"] });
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

  const greeting =
    language === "hi"
      ? `नमस्ते ${farmer?.name || ""}`
      : `Hello ${farmer?.name || ""}`;

  const starterChips =
    language === "hi"
      ? ["आज बेचूँ या रखूँ?", "मंडी भाव क्या है?", "आज सिंचाई करूँ?"]
      : ["Sell now or store?", "What's the mandi price?", "Should I irrigate today?"];

  return (
    <AppShell>
      <div className="space-y-4">
        {/* Greeting */}
        <div className="flex items-center justify-between">
          <div>
            <h1 className="text-xl font-bold text-soil-900">{greeting}</h1>
            <p className="text-xs text-soil-800/70">
              {selectedPlot
                ? `${selectedPlot.name} · ${selectedPlot.district}`
                : t(language, "noPlot")}
            </p>
          </div>
          {speaking && (
            <button
              onClick={stopSpeaking}
              className="rounded-full bg-harvest-100 px-3 py-1.5 text-xs font-semibold text-harvest-700"
            >
              {t(language, "stopRead")}
            </button>
          )}
        </div>

        {/* S1 Follow-up price move alerts */}
        {alertsQuery.data && alertsQuery.data.length > 0 && (
          <div className="space-y-2">
            {alertsQuery.data.map((al) => (
              <div
                key={al.recommendation_id}
                className="flex items-start gap-2.5 rounded-2xl border border-harvest-600/30 bg-harvest-50 p-3 text-sm text-harvest-700"
              >
                <AlertTriangle className="mt-0.5 h-5 w-5 shrink-0" />
                <span>{language === "hi" ? al.message_hi : al.message_en}</span>
              </div>
            ))}
          </div>
        )}

        {/* Pending two-step action confirmations */}
        {pendingActions.map((pa) => (
          <div
            key={pa.id}
            className="rounded-2xl border-2 border-leaf-600 bg-leaf-50 p-4 shadow-sm"
          >
            <p className="text-sm font-bold text-leaf-800">
              {language === "hi" ? pa.summary_hi : pa.summary_en}
            </p>
            <div className="mt-3 flex gap-2">
              <button
                onClick={() => void handleConfirmAction(pa.id)}
                className="touch-target flex flex-1 items-center justify-center gap-1.5 rounded-xl bg-leaf-600 py-2 text-sm font-bold text-white"
              >
                <Check className="h-4 w-4" />
                {t(language, "confirm")}
              </button>
              <button
                onClick={() => void handleCancelAction(pa.id)}
                className="touch-target flex items-center justify-center gap-1 rounded-xl border border-soil-800/20 bg-white px-4 py-2 text-sm font-semibold"
              >
                <X className="h-4 w-4" />
                {t(language, "cancel")}
              </button>
            </div>
          </div>
        ))}

        {/* Today's Decision Card */}
        {!selectedPlot ? (
          <EmptyState
            title={t(language, "noPlot")}
            action={
              <button
                onClick={() => navigate("/farm")}
                className="rounded-xl bg-leaf-600 px-4 py-2 text-sm font-semibold text-white"
              >
                {t(language, "farmTile")}
              </button>
            }
          />
        ) : todayQuery.isLoading ? (
          <LoadingState label={t(language, "loading")} />
        ) : todayQuery.isError ? (
          <ErrorBanner
            message={language === "hi" ? "आज का कार्ड लोड नहीं हुआ।" : "Could not load today's card."}
            onRetry={() => void todayQuery.refetch()}
            retryLabel={t(language, "retry")}
          />
        ) : todayQuery.data ? (
          <DecisionCardView
            card={todayQuery.data}
            language={language}
            onSpeak={speak}
            onRespond={(payload) => handleCardRespond(todayQuery.data.id, payload)}
          />
        ) : null}

        {/* Chat transcript */}
        <div className="space-y-3">
          {messages.map((m, idx) => (
            <div key={idx} className={`space-y-2 ${m.role === "user" ? "flex justify-end" : ""}`}>
              <div
                className={`max-w-[88%] rounded-2xl px-4 py-3 text-sm leading-relaxed shadow-sm ${
                  m.role === "user"
                    ? "bg-leaf-600 text-white"
                    : m.safety_flag?.startsWith("emergency")
                      ? "border-2 border-red-500 bg-red-50 font-semibold text-red-900"
                      : "border border-soil-800/10 bg-white text-soil-900"
                }`}
              >
                <p className="whitespace-pre-line">{m.content}</p>
                {m.role === "assistant" && (
                  <button
                    type="button"
                    onClick={() => speak(m.content)}
                    className="mt-2 inline-flex items-center gap-1 text-xs font-semibold text-leaf-700"
                  >
                    <Volume2 className="h-3.5 w-3.5" />
                    {t(language, "readAloud")}
                  </button>
                )}
              </div>
              {m.card && (
                <DecisionCardView
                  card={m.card}
                  language={language}
                  onSpeak={speak}
                  onRespond={(payload) => handleCardRespond(m.card!.id, payload)}
                  compact
                />
              )}
            </div>
          ))}
        </div>

        {(chatErr || speechErr) && <ErrorBanner message={(chatErr || speechErr)!} />}

        {heardText && (
          <p className="text-center text-xs text-soil-800/70">
            {language === "hi" ? "सुना गया: " : "Heard: "}
            <span className="font-semibold">“{heardText}”</span>
          </p>
        )}

        {/* Quick starter chips */}
        <div className="flex flex-wrap justify-center gap-2">
          {starterChips.map((chip) => (
            <button
              key={chip}
              type="button"
              disabled={sending}
              onClick={() => void sendMessage(chip)}
              className="rounded-full border border-leaf-600/30 bg-white px-3.5 py-2 text-xs font-semibold text-leaf-800 hover:bg-leaf-50"
            >
              {chip}
            </button>
          ))}
        </div>

        {/* Very large Microphone button + small keyboard toggle */}
        <div className="sticky bottom-3 flex flex-col items-center gap-3 rounded-3xl border border-soil-800/10 bg-white/95 p-4 shadow-lg backdrop-blur">
          {showKeyboard && (
            <form
              onSubmit={(e) => {
                e.preventDefault();
                void sendMessage(inputText);
              }}
              className="flex w-full gap-2"
            >
              <input
                type="text"
                value={inputText}
                onChange={(e) => setInputText(e.target.value)}
                placeholder={t(language, "askPlaceholder")}
                className="flex-1 rounded-2xl border border-soil-800/20 px-4 py-3 text-sm"
              />
              <button
                type="submit"
                disabled={sending || !inputText.trim()}
                className="flex h-12 w-12 items-center justify-center rounded-2xl bg-leaf-600 text-white disabled:opacity-50"
                aria-label={t(language, "send")}
              >
                <Send className="h-5 w-5" />
              </button>
            </form>
          )}

          <div className="flex w-full items-center justify-center gap-5">
            <button
              type="button"
              onClick={() => setShowKeyboard((s) => !s)}
              className="flex h-12 w-12 items-center justify-center rounded-2xl border border-soil-800/15 bg-soil-50 text-soil-800"
              aria-label="Toggle keyboard"
            >
              <Keyboard className="h-5 w-5" />
            </button>

            <button
              type="button"
              disabled={sending}
              onClick={() => toggleListening((transcript) => void sendMessage(transcript))}
              className={`flex h-20 w-20 items-center justify-center rounded-full text-white shadow-lg transition active:scale-95 ${
                listening ? "mic-listening bg-red-600" : "bg-leaf-600 hover:bg-leaf-700"
              }`}
              aria-label={listening ? t(language, "listening") : t(language, "tapToSpeak")}
            >
              {listening ? <MicOff className="h-9 w-9" /> : <Mic className="h-9 w-9" />}
            </button>

            <div className="w-12" />
          </div>
          <p className="text-xs font-medium text-soil-800/70">
            {sending
              ? t(language, "loading")
              : listening
                ? t(language, "listening")
                : t(language, "tapToSpeak")}
          </p>
        </div>
      </div>
    </AppShell>
  );
};
