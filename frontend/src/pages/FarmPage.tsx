import React, { useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { MapPin, Plus, Trash2, Undo2 } from "lucide-react";
import { api } from "../api/endpoints";
import { LocationPicker, type SelectedLocation } from "../components/common/LocationPicker";
import { Badge, EmptyState, ErrorBanner, LoadingState } from "../components/common/States";
import { AppShell } from "../components/layout/AppShell";
import { useApp } from "../context/AppContext";
import { cropLabel, t } from "../i18n/strings";
import type { CropType, Plot } from "../types/api";
import { getCurrentLocation } from "../utils/geolocation";

export const FarmPage: React.FC = () => {
  const { language, plots, refreshPlots, selectPlot } = useApp();
  const queryClient = useQueryClient();

  const [showAdd, setShowAdd] = useState(false);
  const [name, setName] = useState("");
  const [crop, setCrop] = useState<CropType | "">("");
  const [areaVal, setAreaVal] = useState("");
  const [areaUnit, setAreaUnit] = useState<"bigha" | "acre" | "hectare" | "">("");
  const [bighaFactor, setBighaFactor] = useState("");
  const [editing, setEditing] = useState<Plot | null>(null);
  const [editValues, setEditValues] = useState<Record<string, string | number | boolean>>({});
  const [qty, setQty] = useState("");
  const [harvested, setHarvested] = useState(false);
  const [addLocation, setAddLocation] = useState<SelectedLocation>({
    district: "Kanpur Dehat",
    state: "Uttar Pradesh",
    location_label: "Kanpur Dehat, Uttar Pradesh",
    lat: 26.38,
    lon: 79.95,
    location_accuracy: "approximate",
  });
  const [msg, setMsg] = useState<string | null>(null);
  const [err, setErr] = useState<string | null>(null);
  const [locationBusyPlot, setLocationBusyPlot] = useState<string | null>(null);

  const constraintsQuery = useQuery({
    queryKey: ["constraints"],
    queryFn: () => api.listConstraints(),
  });

  const handleAdd = async (e: React.FormEvent) => {
    e.preventDefault();
    setErr(null);
    if (!crop || !areaVal || !areaUnit) {
      setErr(language === "hi" ? "फसल और खेत का बीघा/एकड़ का प्रकार चुनें।" : "Choose a crop and area unit.");
      return;
    }
    try {
      await api.createPlot({
        name: name.trim(),
        crop,
        district: addLocation.district,
        state: addLocation.state,
        location_label: addLocation.location_label,
        location_accuracy: addLocation.location_accuracy,
        lat: addLocation.lat,
        lon: addLocation.lon,
        area_value: Number(areaVal),
        area_unit: areaUnit,
        bigha_to_ha: areaUnit === "bigha" ? Number(bighaFactor || "0.253") : undefined,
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

  const capturePlotLocation = async (plotId: string) => {
    setErr(null);
    setMsg(null);
    setLocationBusyPlot(plotId);
    try {
      const location = await getCurrentLocation();
      await api.updatePlot(plotId, { lat: location.lat, lon: location.lon });
      await refreshPlots();
      setMsg(t(language, "locationSaved"));
    } catch {
      setErr(t(language, "locationPermissionError"));
    } finally {
      setLocationBusyPlot(null);
    }
  };

  const startEdit = (plot: Plot) => {
    setEditing(plot);
    setEditValues({
      name: plot.name,
      crop: plot.crop,
      district: plot.district,
      state: plot.state || "Uttar Pradesh",
      location_label: plot.location_label || `${plot.district}, Uttar Pradesh`,
      location_accuracy: plot.location_accuracy || "approximate",
      lat: Number(plot.lat),
      lon: Number(plot.lon),
      variety: plot.variety ?? "",
      sowing_date: plot.sowing_date ?? "",
      cash_by: plot.cash_by ?? "",
      area_value: plot.local_area_value != null ? String(plot.local_area_value) : "",
      area_unit: plot.local_area_unit || "bigha",
      bigha_to_ha: plot.bigha_to_ha != null ? String(plot.bigha_to_ha) : "",
      irrigation_type: plot.irrigation_type || "unknown",
      quantity_q: plot.quantity_q ? String(plot.quantity_q) : "",
      min_acceptable_price_q: plot.min_acceptable_price_q ? String(plot.min_acceptable_price_q) : "",
      cash_needed: plot.cash_needed ? String(plot.cash_needed) : "",
      storage_access: plot.storage_access || "unknown",
      is_harvested: plot.is_harvested,
      price_later_low_q: plot.price_later_low_q ? String(plot.price_later_low_q) : "",
      price_later_expected_q: plot.price_later_expected_q ? String(plot.price_later_expected_q) : "",
      price_later_high_q: plot.price_later_high_q ? String(plot.price_later_high_q) : "",
    });
  };

  const saveEdit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!editing) return;
    const numericKeys = [
      "quantity_q",
      "min_acceptable_price_q",
      "cash_needed",
      "price_later_low_q",
      "price_later_expected_q",
      "price_later_high_q",
      "area_value",
      "bigha_to_ha",
    ] as const;
    const payload: Record<string, unknown> = {
      name: String(editValues.name ?? "").trim() || editing.name,
      crop: editValues.crop,
      district: editValues.district,
      variety: String(editValues.variety ?? "").trim() || null,
      sowing_date: String(editValues.sowing_date ?? "").trim() || null,
      cash_by: String(editValues.cash_by ?? "").trim() || null,
      area_unit: editValues.area_unit || "bigha",
      irrigation_type: editValues.irrigation_type || null,
      storage_access: editValues.storage_access,
      is_harvested: editValues.is_harvested,
    };
    for (const key of numericKeys) {
      const value = String(editValues[key] ?? "").trim();
      if (value === "") {
        payload[key] = null;
      } else {
        const number = Number(value);
        if (!Number.isFinite(number) || number < 0) {
          setErr(language === "hi" ? "नकारात्मक संख्या स्वीकार नहीं है।" : "Negative numbers are not allowed.");
          return;
        }
        payload[key] = number;
      }
    }
    try {
      await api.updatePlot(editing.id, payload);
      await refreshPlots();
      setEditing(null);
      setMsg(language === "hi" ? "खेत अपडेट हो गया।" : "Plot updated.");
    } catch (e2) {
      setErr(e2 instanceof Error ? e2.message : "Could not update plot.");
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
              <option value="">फसल चुनें / Choose crop</option>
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
              placeholder={language === "hi" ? "क्षेत्र" : "Area"}
              className="rounded-xl border border-soil-800/20 px-3 py-2.5 text-sm"
            />
            <select
              value={areaUnit}
              onChange={(e) => setAreaUnit(e.target.value as "bigha" | "acre" | "hectare")}
              className="rounded-xl border border-soil-800/20 bg-white px-3 py-2.5 text-sm"
            >
              <option value="">बीघा/एकड़ चुनें / Choose unit</option>
              <option value="bigha">बीघा / Bigha</option>
              <option value="acre">एकड़ / Acre</option>
              <option value="hectare">हेक्टेयर / Hectare</option>
            </select>
            {areaUnit === "bigha" && (
              <input
                type="number"
                step="0.001"
                min="0.05"
                max="1"
                value={bighaFactor}
                onChange={(e) => setBighaFactor(e.target.value)}
                placeholder="स्थानीय बीघा का हेक्टेयर मान / Local bigha factor"
                className="rounded-xl border border-soil-800/20 px-3 py-2.5 text-sm"
              />
            )}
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
            <div className="col-span-full">
              <LocationPicker
                language={language}
                value={addLocation}
                onChange={setAddLocation}
              />
            </div>
            <button type="submit" className="col-span-full rounded-xl bg-leaf-600 py-2.5 text-sm font-bold text-white">
              {t(language, "confirm")}
            </button>
          </form>
        )}

        {editing && (
          <form onSubmit={(e) => void saveEdit(e)} className="grid gap-3 rounded-2xl border border-leaf-600/20 bg-white p-4 sm:grid-cols-2">
            <h2 className="col-span-full font-bold text-soil-900">
              {language === "hi" ? "खेत संपादित करें" : "Edit plot"}
            </h2>
            <input
              value={String(editValues.name ?? "")}
              onChange={(e) => setEditValues((v) => ({ ...v, name: e.target.value }))}
              placeholder={language === "hi" ? "खेत का नाम" : "Plot name"}
              className="rounded-xl border border-soil-800/20 px-3 py-2.5 text-sm"
            />
            <select
              value={String(editValues.crop)}
              onChange={(e) => setEditValues((v) => ({ ...v, crop: e.target.value }))}
              className="rounded-xl border border-soil-800/20 bg-white px-3 py-2.5 text-sm"
            >
              <option value="potato">{cropLabel(language, "potato")}</option>
              <option value="wheat">{cropLabel(language, "wheat")}</option>
              <option value="paddy">{cropLabel(language, "paddy")}</option>
            </select>
            <div className="col-span-full">
              <LocationPicker
                language={language}
                value={{
                  district: String(editValues.district || "Kanpur Dehat"),
                  state: String(editValues.state || "Uttar Pradesh"),
                  location_label: String(editValues.location_label || editValues.district || "Uttar Pradesh"),
                  lat: Number(editValues.lat ?? 26.38),
                  lon: Number(editValues.lon ?? 79.95),
                  location_accuracy: (editValues.location_accuracy as "approximate" | "gps") || "approximate",
                }}
                onChange={(loc) =>
                  setEditValues((v) => ({
                    ...v,
                    district: loc.district,
                    state: loc.state,
                    location_label: loc.location_label,
                    lat: loc.lat,
                    lon: loc.lon,
                    location_accuracy: loc.location_accuracy,
                  }))
                }
              />
            </div>
            <input
              value={String(editValues.variety ?? "")}
              onChange={(e) => setEditValues((v) => ({ ...v, variety: e.target.value }))}
              placeholder={language === "hi" ? "किस्म (वैकल्पिक)" : "Variety (optional)"}
              className="rounded-xl border border-soil-800/20 px-3 py-2.5 text-sm"
            />
            <div>
              <label className="text-[11px] text-soil-800/70">{language === "hi" ? "बुवाई की तारीख" : "Sowing date"}</label>
              <input
                type="date"
                value={String(editValues.sowing_date ?? "")}
                onChange={(e) => setEditValues((v) => ({ ...v, sowing_date: e.target.value }))}
                className="w-full rounded-xl border border-soil-800/20 px-3 py-2 text-sm"
              />
            </div>
            <div>
              <label className="text-[11px] text-soil-800/70">{language === "hi" ? "नकद चाहिए तारीख" : "Cash-needed date"}</label>
              <input
                type="date"
                value={String(editValues.cash_by ?? "")}
                onChange={(e) => setEditValues((v) => ({ ...v, cash_by: e.target.value }))}
                className="w-full rounded-xl border border-soil-800/20 px-3 py-2 text-sm"
              />
            </div>
            <input
              type="number"
              step="0.1"
              min="0"
              value={String(editValues.area_value ?? "")}
              onChange={(e) => setEditValues((v) => ({ ...v, area_value: e.target.value }))}
              placeholder={language === "hi" ? "क्षेत्रफल (खाली छोड़ने पर अज्ञात)" : "Area (blank = unknown)"}
              className="rounded-xl border border-soil-800/20 px-3 py-2.5 text-sm"
            />
            <select
              value={String(editValues.area_unit ?? "bigha")}
              onChange={(e) => setEditValues((v) => ({ ...v, area_unit: e.target.value }))}
              className="rounded-xl border border-soil-800/20 bg-white px-3 py-2.5 text-sm"
            >
              <option value="bigha">बीघा / Bigha</option>
              <option value="acre">एकड़ / Acre</option>
              <option value="hectare">हेक्टेयर / Hectare</option>
            </select>
            {editValues.area_unit === "bigha" && (
              <input
                type="number"
                step="0.001"
                min="0.05"
                max="1"
                value={String(editValues.bigha_to_ha ?? "")}
                onChange={(e) => setEditValues((v) => ({ ...v, bigha_to_ha: e.target.value }))}
                placeholder={language === "hi" ? "बीघा से हेक्टेयर मान (जैसे 0.253)" : "Bigha to ha factor (e.g. 0.253)"}
                className="rounded-xl border border-soil-800/20 px-3 py-2.5 text-sm"
              />
            )}
            <select
              value={String(editValues.irrigation_type ?? "unknown")}
              onChange={(e) => setEditValues((v) => ({ ...v, irrigation_type: e.target.value }))}
              className="rounded-xl border border-soil-800/20 bg-white px-3 py-2.5 text-sm"
            >
              <option value="unknown">{language === "hi" ? "सिंचाई पता नहीं" : "Irrigation unknown"}</option>
              <option value="tubewell">{language === "hi" ? "ट्यूबवेल" : "Tubewell"}</option>
              <option value="canal">{language === "hi" ? "नहर" : "Canal"}</option>
              <option value="rainfed">{language === "hi" ? "वर्षा आधारित" : "Rainfed"}</option>
              <option value="mixed">{language === "hi" ? "मिश्रित" : "Mixed"}</option>
            </select>
            {([
              ["quantity_q", language === "hi" ? "पैदावार (क्विंटल)" : "Quantity (q)"],
              ["min_acceptable_price_q", language === "hi" ? "न्यूनतम भाव (₹/q)" : "Minimum price (Rs/q)"],
              ["cash_needed", language === "hi" ? "तुरंत नकद (₹)" : "Cash needed (Rs)"],
              ["price_later_low_q", language === "hi" ? "बाद में कम भाव" : "Later low price"],
              ["price_later_expected_q", language === "hi" ? "बाद में संभावित भाव" : "Later expected price"],
              ["price_later_high_q", language === "hi" ? "बाद में ऊँचा भाव" : "Later high price"],
            ] as const).map(([key, label]) => (
              <input
                key={key}
                type="number"
                min="0"
                value={String(editValues[key] ?? "")}
                onChange={(e) => setEditValues((v) => ({ ...v, [key]: e.target.value }))}
                placeholder={label}
                className="rounded-xl border border-soil-800/20 px-3 py-2.5 text-sm"
              />
            ))}
            <select
              value={String(editValues.storage_access)}
              onChange={(e) => setEditValues((v) => ({ ...v, storage_access: e.target.value }))}
              className="rounded-xl border border-soil-800/20 bg-white px-3 py-2.5 text-sm"
            >
              <option value="unknown">{language === "hi" ? "स्टोरेज पता नहीं" : "Storage unknown"}</option>
              <option value="none">{language === "hi" ? "स्टोरेज नहीं" : "No storage"}</option>
              <option value="home">{language === "hi" ? "घर में" : "Home storage"}</option>
              <option value="private_cold_storage">{language === "hi" ? "निजी कोल्ड स्टोरेज" : "Private cold storage"}</option>
              <option value="cooperative_cold_storage">{language === "hi" ? "सहकारी कोल्ड स्टोरेज" : "Cooperative cold storage"}</option>
            </select>
            <label className="flex items-center gap-2 text-xs font-medium">
              <input
                type="checkbox"
                checked={Boolean(editValues.is_harvested)}
                onChange={(e) => setEditValues((v) => ({ ...v, is_harvested: e.target.checked }))}
              />
              {language === "hi" ? "फसल कट चुकी है" : "Crop harvested"}
            </label>
            <div className="col-span-full flex gap-2">
              <button type="submit" className="rounded-xl bg-leaf-600 px-4 py-2 text-sm font-bold text-white">
                {t(language, "confirm")}
              </button>
              <button type="button" onClick={() => setEditing(null)} className="rounded-xl border border-soil-800/20 px-4 py-2 text-sm">
                {t(language, "cancel")}
              </button>
            </div>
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
                      {cropLabel(language, p.crop)} ·{" "}
                      {p.area_ha != null
                        ? `${p.area_ha} ha (${p.local_area_value ?? ""} ${p.local_area_unit})`
                        : language === "hi"
                          ? "क्षेत्रफल अज्ञात"
                          : "Area unknown"}
                    </p>
                  </div>
                  {p.is_selected && <Badge tone="green">{language === "hi" ? "चयनित" : "Active"}</Badge>}
                </div>
                <div className="mt-2 flex flex-wrap gap-1.5 text-xs">
                  {p.quantity_q && <Badge>{p.quantity_q} q</Badge>}
                  {p.is_harvested && <Badge tone="amber">{language === "hi" ? "कटाई हो चुकी" : "Harvested"}</Badge>}
                  {p.storage_access && <Badge>{p.storage_access.replace(/_/g, " ")}</Badge>}
                </div>
                <p className="mt-2 text-xs text-soil-800/70">
                  {t(language, p.location_accuracy === "gps" ? "preciseLocation" : "approximateLocation")} ·{" "}
                  {p.location_label || `${p.district}, Uttar Pradesh`} ({Number(p.lat).toFixed(4)}, {Number(p.lon).toFixed(4)})
                </p>
                <p className="mt-1 text-[11px] text-soil-800/60">{t(language, "gpsMustBeAtFarm")}</p>
                <div className="mt-3 flex gap-2">
                  <button
                    type="button"
                    onClick={() => void capturePlotLocation(p.id)}
                    disabled={locationBusyPlot === p.id}
                    className="flex items-center gap-1 rounded-xl border border-leaf-600/30 px-3 py-1.5 text-xs font-semibold text-leaf-700 disabled:opacity-60"
                  >
                    <MapPin className="h-3.5 w-3.5" />
                    {locationBusyPlot === p.id
                      ? t(language, "gettingLocation")
                      : t(language, "usePhoneLocation")}
                  </button>
                  {!p.is_selected && (
                    <button
                      onClick={() => void selectPlot(p.id)}
                      className="rounded-xl bg-leaf-600 px-3 py-1.5 text-xs font-semibold text-white"
                    >
                      {language === "hi" ? "चुनें" : "Select"}
                    </button>
                  )}
                  <button
                    onClick={() => startEdit(p)}
                    className="rounded-xl border border-leaf-600/30 px-3 py-1.5 text-xs font-semibold text-leaf-700"
                  >
                    {language === "hi" ? "संपादित करें" : "Edit"}
                  </button>
                  <button
                    onClick={async () => {
                      const confirmed = window.confirm(
                        language === "hi"
                          ? "क्या यह खेत हटाना है?"
                          : "Delete this plot?"
                      );
                      if (!confirmed) return;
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
