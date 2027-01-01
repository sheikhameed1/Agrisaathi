import React, { useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { api } from "../api/endpoints";
import { DecisionCardView } from "../components/decision/DecisionCardView";
import { EmptyState, ErrorBanner, LoadingState } from "../components/common/States";
import { AppShell } from "../components/layout/AppShell";
import { useApp } from "../context/AppContext";
import { t } from "../i18n/strings";

export const HistoryPage: React.FC = () => {
  const { language, plots, selectedPlot } = useApp();
  const queryClient = useQueryClient();

  const historyQuery = useQuery({ queryKey: ["history"], queryFn: () => api.getHistory() });
  const outcomesQuery = useQuery({ queryKey: ["outcomes"], queryFn: () => api.listOutcomes() });

  const [plotId, setPlotId] = useState(selectedPlot?.id || "");
  const [soldQty, setSoldQty] = useState("");
  const [price, setPrice] = useState("");
  const [costs, setCosts] = useState("0");
  const [saleDate, setSaleDate] = useState(new Date().toISOString().slice(0, 10));
  const [err, setErr] = useState<string | null>(null);

  const handleLogOutcome = async (e: React.FormEvent) => {
    e.preventDefault();
    setErr(null);
    try {
      await api.createOutcome({
        plot_id: plotId || selectedPlot?.id,
        sold_qty_q: Number(soldQty),
        actual_price_q: Number(price),
        total_costs: Number(costs) || 0,
        sale_date: saleDate,
        channel: "mandi",
      });
      setSoldQty("");
      setPrice("");
      void queryClient.invalidateQueries({ queryKey: ["outcomes"] });
    } catch (e2) {
      setErr(e2 instanceof Error ? e2.message : "Could not save outcome.");
    }
  };

  return (
    <AppShell>
      <div className="space-y-6">
        <h1 className="text-xl font-bold text-soil-900">{t(language, "historyTile")}</h1>

        {/* S3 Outcome log */}
        <section className="rounded-3xl border border-soil-800/10 bg-white p-5 shadow-sm">
          <h2 className="mb-3 font-bold text-soil-900">
            {language === "hi" ? "असली बिक्री दर्ज करें (सलाह से तुलना)" : "Log actual sale (compare with advice)"}
          </h2>
          {err && <ErrorBanner message={err} />}
          <form onSubmit={(e) => void handleLogOutcome(e)} className="grid gap-3 sm:grid-cols-4">
            <select
              value={plotId || selectedPlot?.id || ""}
              onChange={(e) => setPlotId(e.target.value)}
              className="rounded-xl border border-soil-800/20 bg-white px-3 py-2 text-sm"
            >
              {plots.map((p) => (
                <option key={p.id} value={p.id}>{p.name}</option>
              ))}
            </select>
            <input required type="number" step="0.5" value={soldQty} onChange={(e) => setSoldQty(e.target.value)} placeholder="Qty (q)" className="rounded-xl border border-soil-800/20 px-3 py-2 text-sm" />
            <input required type="number" value={price} onChange={(e) => setPrice(e.target.value)} placeholder="Actual ₹/q" className="rounded-xl border border-soil-800/20 px-3 py-2 text-sm" />
            <input type="number" value={costs} onChange={(e) => setCosts(e.target.value)} placeholder="Costs ₹" className="rounded-xl border border-soil-800/20 px-3 py-2 text-sm" />
            <input type="date" value={saleDate} onChange={(e) => setSaleDate(e.target.value)} className="rounded-xl border border-soil-800/20 px-3 py-2 text-sm" />
            <button type="submit" className="rounded-xl bg-leaf-600 px-4 py-2 text-sm font-bold text-white sm:col-span-3">
              {language === "hi" ? "बिक्री सहेजें" : "Save outcome"}
            </button>
          </form>
          {outcomesQuery.data && outcomesQuery.data.length > 0 && (
            <div className="mt-4 space-y-2 text-xs">
              {outcomesQuery.data.map((o) => (
                <div key={o.id} className="flex flex-wrap items-center justify-between gap-2 rounded-xl bg-soil-50 px-3 py-2">
                  <span className="font-semibold">
                    {o.plot_name} · {o.sold_qty_q}q @ ₹{o.actual_price_q}
                  </span>
                  <div className="flex items-center gap-3">
                    {o.predicted_net_at_advice != null && (
                      <span className="text-soil-800/70">
                        {language === "hi" ? "अनुमानित शुद्ध" : "Advised net"}: ₹{o.predicted_net_at_advice}
                      </span>
                    )}
                    <span className="font-bold text-leaf-800">
                      {language === "hi" ? "असली शुद्ध" : "Actual net"}: ₹{o.net_take_home}
                    </span>
                  </div>
                </div>
              ))}
            </div>
          )}
        </section>

        {/* Decision cards history */}
        <section className="space-y-3">
          <h2 className="font-bold text-soil-900">
            {language === "hi" ? "पिछले निर्णय कार्ड" : "Past decision cards"}
          </h2>
          {historyQuery.isLoading ? (
            <LoadingState />
          ) : !historyQuery.data?.length ? (
            <EmptyState title={language === "hi" ? "अभी कोई इतिहास नहीं है।" : "No past cards yet."} />
          ) : (
            historyQuery.data.map((card) => (
              <div key={card.id} className="space-y-1">
                {card.last_choice && (
                  <p className="text-xs font-semibold text-harvest-700">
                    Response: {card.last_choice} {card.last_reason_text ? `— ${card.last_reason_text}` : ""}
                  </p>
                )}
                <DecisionCardView card={card} language={language} compact />
              </div>
            ))
          )}
        </section>
      </div>
    </AppShell>
  );
};
