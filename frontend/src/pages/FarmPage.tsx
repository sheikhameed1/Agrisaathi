import React, { useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { Plus, Trash2, Undo2 } from "lucide-react";
import { api } from "../api/endpoints";
import { Badge, EmptyState, ErrorBanner, LoadingState } from "../components/common/States";
import { AppShell } from "../components/layout/AppShell";
import { useApp } from "../context/AppContext";
import { cropLabel, t } from "../i18n/strings";
import type { CropType } from "../types/api";

export const FarmPage: React.FC = () => {
  const { language, plots, refreshPlots, selectPlot } = useApp();
  const queryClient = useQueryClient();

  const [showAdd, setShowAdd] = useState(false);
  const [name, setName] = useState("");
  const [crop, setCrop] = useState<CropType>("wheat");
  const [areaVal, setAreaVal] = useState("2");
  const [qty, setQty] = useState("");
  const [harvested, setHarvested] = useState(false);
  const [msg, setMsg] = useState<string | null>(null);
  const [err, setErr] = useState<string | null>(null);

  const constraintsQuery = useQuery({
    queryKey: ["constraints"],
    queryFn: () => api.listConstraints(),
  });

  const handleAdd = async (e: React.FormEvent) => {
    e.preventDefault();
    setErr(null);
    try {
      await api.createPlot({
        name: name.trim(),
        crop,
        area_value: Number(areaVal),
        area_unit: "bigha",
        bigha_to_ha: 0.253,
        quantity_q: qty ? Number(qty) : null,
        is_harvested: harvested,
      });
      await refreshPlots();
      setShowAdd(false);
      setName("");
      setQty("");
      setMsg(language === "hi" ? "खेत जुड़ गया।" : "Plot added.");
    } catch (e2) {
      setErr(e2 instanceof Error ? e2.message : "Could not add plot.");
    }
  };

  const handleUndo = async () => {
    setErr(null);
    try {
      const res = await api.undoLast();
      setMsg(res.message);
      await refreshPlots();
      void queryClient.invalidateQueries({ queryKey: ["constraints"] });
    } catch (e2) {
      setErr(e2 instanceof Error ? e2.message : "Nothing to undo.");
    }
  };

  return (
    <AppShell>
      <div className="space-y-5">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h1 className="text-xl font-bold text-soil-900">{t(language, "farmTile")}</h1>
          <div className="flex gap-2">
            <button
              onClick={() => void handleUndo()}
              className="flex items-center gap-1 rounded-xl border border-soil-800/20 bg-white px-3 py-2 text-xs font-semibold"
            >
              <Undo2 className="h-3.5 w-3.5" />
              {language === "hi" ? "पिछला बदलाव वापस लें" : "Undo"}
            </button>
            <button
              onClick={() => setShowAdd((s) => !s)}
              className="flex items-center gap-1 rounded-xl bg-leaf-600 px-3 py-2 text-xs font-semibold text-white"
            >
              <Plus className="h-4 w-4" />
              {language === "hi" ? "खेत जोड़ें" : "Add plot"}
            </button>
          </div>
        </div>

        {msg && <div className="rounded-xl bg-leaf-50 px-3 py-2 text-xs font-semibold text-leaf-800">{msg}</div>}
        {err && <ErrorBanner message={err} />}

        {showAdd && (
          <form onSubmit={(e) => void handleAdd(e)} className="grid gap-3 rounded-2xl border border-leaf-600/20 bg-white p-4 sm:grid-cols-2">
            <input
              required
              value={name}
              onChange={(e) => setName(e.target.value)}
              placeholder={language === "hi" ? "खेत का नाम (उदा. उत्तर वाला खेत)" : "Plot name"}
              className="rounded-xl border border-soil-800/20 px-3 py-2.5 text-sm"
            />
            <select
              value={crop}
              onChange={(e) => setCrop(e.target.value as CropType)}
              className="rounded-xl border border-soil-800/20 bg-white px-3 py-2.5 text-sm"
            >
              <option value="potato">{cropLabel(language, "potato")}</option>
              <option value="wheat">{cropLabel(language, "wheat")}</option>
              <option value="paddy">{cropLabel(language, "paddy")}</option>
            </select>
            <input
              type="number"
              step="0.1"
              min="0.1"
              value={areaVal}
              onChange={(e) => setAreaVal(e.target.value)}
              placeholder={language === "hi" ? "बीघा" : "Area (bigha)"}
              className="rounded-xl border border-soil-800/20 px-3 py-2.5 text-sm"
            />
            <input
              type="number"
              step="0.5"
              value={qty}
              onChange={(e) => setQty(e.target.value)}
              placeholder={language === "hi" ? "पैदावार (क्विंटल, वैकल्पिक)" : "Quantity (q, optional)"}
              className="rounded-xl border border-soil-800/20 px-3 py-2.5 text-sm"
            />
            <label className="flex items-center gap-2 text-xs font-medium">
              <input type="checkbox" checked={harvested} onChange={(e) => setHarvested(e.target.checked)} className="h-4 w-4 accent-leaf-600" />
              {language === "hi" ? "फसल कट / खुद चुकी है" : "Already harvested"}
            </label>
            <button type="submit" className="rounded-xl bg-leaf-600 py-2.5 text-sm font-bold text-white">
              {t(language, "confirm")}
            </button>
          </form>
        )}

        {plots.length === 0 ? (
          <EmptyState title={t(language, "noPlot")} />
        ) : (
          <div className="grid gap-3 sm:grid-cols-2">
            {plots.map((p) => (
              <div
                key={p.id}
                className={`rounded-2xl border p-4 shadow-sm ${
                  p.is_selected ? "border-leaf-600 bg-leaf-50/40" : "border-soil-800/10 bg-white"
                }`}
              >
                <div className="flex items-start justify-between gap-2">
                  <div>
                    <h3 className="font-bold text-soil-900">{p.name}</h3>
                    <p className="text-xs text-soil-800/70">
                      {cropLabel(language, p.crop)} · {p.area_ha} ha ({p.local_area_value} {p.local_area_unit})
                    </p>
                  </div>
                  {p.is_selected && <Badge tone="green">{language === "hi" ? "चयनित" : "Active"}</Badge>}
                </div>
                <div className="mt-2 flex flex-wrap gap-1.5 text-xs">
                  {p.quantity_q && <Badge>{p.quantity_q} q</Badge>}
                  {p.is_harvested && <Badge tone="amber">{language === "hi" ? "कटाई हो चुकी" : "Harvested"}</Badge>}
                  {p.storage_access && <Badge>{p.storage_access.replace(/_/g, " ")}</Badge>}
                </div>
                <div className="mt-3 flex gap-2">
                  {!p.is_selected && (
                    <button
                      onClick={() => void selectPlot(p.id)}
                      className="rounded-xl bg-leaf-600 px-3 py-1.5 text-xs font-semibold text-white"
                    >
                      {language === "hi" ? "चुनें" : "Select"}
                    </button>
                  )}
                  <button
                    onClick={async () => {
                      await api.deletePlot(p.id);
                      await refreshPlots();
                    }}
                    className="rounded-xl border border-red-200 px-2.5 py-1.5 text-xs text-red-700"
                  >
                    <Trash2 className="h-3.5 w-3.5" />
                  </button>
                </div>
              </div>
            ))}
          </div>
        )}

        {/* Active Constraints */}
        <section className="rounded-2xl border border-soil-800/10 bg-white p-4 shadow-sm">
          <h2 className="mb-3 font-bold text-soil-900">
            {language === "hi" ? "सक्रिय परिस्थितियां / बाधाएं" : "Active constraints (drive advice revision)"}
          </h2>
          {constraintsQuery.isLoading ? (
            <LoadingState />
          ) : !constraintsQuery.data?.length ? (
            <p className="text-xs text-soil-800/70">
              {language === "hi" ? "अभी कोई सक्रिय बाधा नहीं।" : "No active constraints."}
            </p>
          ) : (
            <div className="space-y-2">
              {constraintsQuery.data.map((c) => (
                <div key={c.id} className="flex items-center justify-between rounded-xl bg-harvest-50 px-3 py-2.5 text-xs">
                  <div>
                    <p className="font-bold text-harvest-700">{c.type.replace(/_/g, " ")}</p>
                    <p className="text-soil-800">
                      {String(c.detail?.note || "")}{" "}
                      {c.detail?.amount ? `(₹${String(c.detail.amount)})` : ""} · Expires {c.expires_on}
                    </p>
                  </div>
                  <button
                    onClick={async () => {
                      await api.removeConstraint(c.id);
                      void queryClient.invalidateQueries({ queryKey: ["constraints"] });
                    }}
                    className="font-semibold text-red-700 underline"
                  >
                    {language === "hi" ? "हटाएं" : "Remove"}
                  </button>
                </div>
              ))}
            </div>
          )}
        </section>
      </div>
    </AppShell>
  );
};
