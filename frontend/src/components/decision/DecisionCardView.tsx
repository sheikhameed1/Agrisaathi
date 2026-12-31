import React, { useState } from "react";
import { Calendar, CheckCircle2, HelpCircle, Volume2, XCircle } from "lucide-react";
import { t } from "../../i18n/strings";
import type { DecisionCard, Language } from "../../types/api";
import { Badge } from "../common/States";

interface Props {
  card: DecisionCard;
  language: Language;
  onSpeak?: (text: string) => void;
  onRespond?: (payload: {
    choice: "accept" | "reject" | "remind";
    reason_code?: string;
    reason_text?: string;
    remind_on?: string;
    confirm_constraint?: boolean;
    constraint_type?: string;
    constraint_detail?: Record<string, unknown>;
  }) => Promise<void>;
  compact?: boolean;
}

export const DecisionCardView: React.FC<Props> = ({
  card,
  language,
  onSpeak,
  onRespond,
  compact = false,
}) => {
  const [showReject, setShowReject] = useState(false);
  const [reasonCode, setReasonCode] = useState("cash_needed");
  const [reasonNote, setReasonNote] = useState("");
  const [amount, setAmount] = useState("");
  const [busy, setBusy] = useState(false);

  const title = language === "hi" ? card.title_hi : card.title_en;
  const confTone =
    card.confidence === "high" ? "green" : card.confidence === "medium" ? "amber" : "red";

  const handleReadAloud = () => {
    if (!onSpeak) return;
    const summary = `${title}. ${card.reasons.slice(0, 3).join(". ")}`;
    onSpeak(summary);
  };

  const submitReject = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!onRespond) return;
    setBusy(true);
    try {
      const detail: Record<string, unknown> = { note: reasonNote || reasonCode };
      if (reasonCode === "cash_needed" && amount) {
        detail.amount = Number(amount);
      }
      await onRespond({
        choice: "reject",
        reason_code: reasonCode,
        reason_text: reasonNote || reasonCode,
        confirm_constraint: true,
        constraint_type: reasonCode,
        constraint_detail: detail,
      });
      setShowReject(false);
      setReasonNote("");
      setAmount("");
    } finally {
      setBusy(false);
    }
  };

  const submitRemind = async () => {
    if (!onRespond) return;
    const next = new Date();
    next.setDate(next.getDate() + 3);
    setBusy(true);
    try {
      await onRespond({
        choice: "remind",
        remind_on: next.toISOString().slice(0, 10),
        reason_text: "Remind in 3 days",
      });
    } finally {
      setBusy(false);
    }
  };

  return (
    <article className="rounded-3xl border border-leaf-600/20 bg-white p-5 shadow-sm">
      <div className="flex items-start justify-between gap-3">
        <div>
          <div className="mb-1.5 flex flex-wrap items-center gap-2">
            <Badge tone={confTone}>
              {language === "hi" ? "भरोसा" : "Confidence"}: {card.confidence.toUpperCase()}
            </Badge>
            {card.window_end && (
              <Badge>
                <Calendar className="mr-1 h-3 w-3" />
                {card.window_start} → {card.window_end}
              </Badge>
            )}
            {card.sources.some((s) => s.is_demo) && <Badge tone="amber">{t(language, "demoBadge")}</Badge>}
          </div>
          <h3 className="text-lg font-bold text-soil-900">{title}</h3>
        </div>
        {onSpeak && (
          <button
            type="button"
            onClick={handleReadAloud}
            className="touch-target flex shrink-0 items-center justify-center rounded-full bg-leaf-50 p-2.5 text-leaf-700 hover:bg-leaf-100"
            title={t(language, "readAloud")}
          >
            <Volume2 className="h-5 w-5" />
          </button>
        )}
      </div>

      <p className="mt-1.5 text-xs text-soil-800/70">{card.confidence_why}</p>

      {card.reasons.length > 0 && (
        <ul className="mt-3 space-y-1.5 text-sm text-soil-900">
          {(compact ? card.reasons.slice(0, 4) : card.reasons).map((r, i) => (
            <li key={i} className="flex items-start gap-2">
              <span className="mt-1.5 h-1.5 w-1.5 shrink-0 rounded-full bg-leaf-600" />
              <span>{r}</span>
            </li>
          ))}
        </ul>
      )}

      {!compact && card.trade_off && (
        <div className="mt-3 rounded-xl bg-soil-50 p-3 text-xs text-soil-800">
          <span className="font-semibold">{language === "hi" ? "समझौता / जोखिम: " : "Trade-off: "}</span>
          {card.trade_off}
        </div>
      )}

      {!compact && card.what_changes_advice && (
        <div className="mt-2 flex items-start gap-2 text-xs text-soil-800/80">
          <HelpCircle className="mt-0.5 h-3.5 w-3.5 shrink-0 text-harvest-600" />
          <span>
            <span className="font-semibold">
              {language === "hi" ? "क्या बदले तो सलाह बदलेगी: " : "What would change this: "}
            </span>
            {card.what_changes_advice}
          </span>
        </div>
      )}

      {card.sources.length > 0 && (
        <div className="mt-3 border-t border-soil-800/10 pt-2.5 text-xs text-soil-800/70">
          <span className="font-semibold">{language === "hi" ? "स्रोत: " : "Sources: "}</span>
          {card.sources.map((s) => `${s.name}${s.date ? ` (${s.date})` : ""}`).join(" · ")}
        </div>
      )}

      {onRespond && !showReject && (
        <div className="mt-4 flex flex-wrap gap-2">
          <button
            type="button"
            disabled={busy}
            onClick={async () => {
              setBusy(true);
              try {
                await onRespond({ choice: "accept" });
              } finally {
                setBusy(false);
              }
            }}
            className="touch-target flex flex-1 items-center justify-center gap-1.5 rounded-xl bg-leaf-600 px-3 py-2.5 text-sm font-semibold text-white hover:bg-leaf-700 disabled:opacity-60"
          >
            <CheckCircle2 className="h-4 w-4" />
            {t(language, "accept")}
          </button>
          <button
            type="button"
            disabled={busy}
            onClick={() => setShowReject(true)}
            className="touch-target flex flex-1 items-center justify-center gap-1.5 rounded-xl border border-harvest-600/30 bg-harvest-50 px-3 py-2.5 text-sm font-semibold text-harvest-700 hover:bg-harvest-100 disabled:opacity-60"
          >
            <XCircle className="h-4 w-4" />
            {t(language, "reject")}
          </button>
          <button
            type="button"
            disabled={busy}
            onClick={() => void submitRemind()}
            className="touch-target rounded-xl border border-soil-800/15 bg-soil-50 px-3 py-2.5 text-sm font-medium text-soil-800 hover:bg-soil-100 disabled:opacity-60"
          >
            {t(language, "remind")}
          </button>
        </div>
      )}

      {showReject && (
        <form onSubmit={(e) => void submitReject(e)} className="mt-4 space-y-3 rounded-2xl bg-harvest-50 p-3.5">
          <p className="text-sm font-semibold text-soil-900">
            {language === "hi"
              ? "कारण चुनें (इसे आपकी स्थिति के रूप में सहेजकर सलाह बदली जाएगी):"
              : "Why not? (We'll confirm this constraint and revise the card):"}
          </p>
          <select
            value={reasonCode}
            onChange={(e) => setReasonCode(e.target.value)}
            className="w-full rounded-xl border border-soil-800/20 bg-white px-3 py-2.5 text-sm"
          >
            <option value="cash_needed">{language === "hi" ? "अभी पैसों की ज़रूरत है" : "Need cash now"}</option>
            <option value="equipment_unavailable">{language === "hi" ? "पंप / स्प्रेयर खराब है" : "Pump / equipment unavailable"}</option>
            <option value="storage_unavailable">{language === "hi" ? "कोल्ड स्टोरेज उपलब्ध नहीं" : "Storage unavailable"}</option>
            <option value="labour_unavailable">{language === "hi" ? "मज़दूर नहीं मिल रहे" : "Labour unavailable"}</option>
            <option value="other">{language === "hi" ? "अन्य कारण" : "Other reason"}</option>
          </select>
          {reasonCode === "cash_needed" && (
            <input
              type="number"
              min="0"
              value={amount}
              onChange={(e) => setAmount(e.target.value)}
              placeholder={language === "hi" ? "कितने रुपये चाहिए? (उदा. 25000)" : "Amount needed (Rs)"}
              className="w-full rounded-xl border border-soil-800/20 bg-white px-3 py-2.5 text-sm"
            />
          )}
          <input
            type="text"
            value={reasonNote}
            onChange={(e) => setReasonNote(e.target.value)}
            placeholder={language === "hi" ? "थोड़ा विवरण (वैकल्पिक)" : "Short note (optional)"}
            className="w-full rounded-xl border border-soil-800/20 bg-white px-3 py-2.5 text-sm"
          />
          <div className="flex gap-2">
            <button
              type="submit"
              disabled={busy}
              className="flex-1 rounded-xl bg-leaf-600 px-3 py-2.5 text-sm font-semibold text-white"
            >
              {language === "hi" ? "सहेजें और नई सलाह देखें" : "Save & revise advice"}
            </button>
            <button
              type="button"
              onClick={() => setShowReject(false)}
              className="rounded-xl border border-soil-800/20 bg-white px-3 py-2.5 text-sm"
            >
              {t(language, "cancel")}
            </button>
          </div>
        </form>
      )}
    </article>
  );
};
