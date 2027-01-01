import React, { useEffect, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { Calculator, RefreshCw } from "lucide-react";
import { api } from "../api/endpoints";
import { Badge, EmptyState, ErrorBanner, LoadingState } from "../components/common/States";
import { AppShell } from "../components/layout/AppShell";
import { useApp } from "../context/AppContext";
import { cropLabel, t } from "../i18n/strings";
import type { CalculatorResult, CropType } from "../types/api";

export const MarketPage: React.FC = () => {
  const { language, selectedPlot } = useApp();
  const [commodityFilter, setCommodityFilter] = useState<string>("");

  const pricesQuery = useQuery({
    queryKey: ["prices", selectedPlot?.district, commodityFilter],
    queryFn: () =>
      api.getPrices({
        district: selectedPlot?.district || "Kanpur Dehat",
        commodity: commodityFilter || undefined,
        refresh: true,
      }),
  });

  // Interactive calculator state (editable inputs with clear labels)
  const [crop, setCrop] = useState<CropType>(selectedPlot?.crop || "potato");
  const [qty, setQty] = useState(String(selectedPlot?.quantity_q || 100));
  const [pNow, setPNow] = useState("");
  const [pNowDate, setPNowDate] = useState("");
  const [selectedMarket, setSelectedMarket] = useState("");
  const [pLow, setPLow] = useState("");
  const [pExp, setPExp] = useState("");
  const [pHigh, setPHigh] = useState("");
  const [rent, setRent] = useState(crop === "potato" ? "260" : "45");
  const [loss, setLoss] = useState(crop === "potato" ? "5" : "2.5");
  const [minAcceptable, setMinAcceptable] = useState(
    selectedPlot?.min_acceptable_price_q ? String(selectedPlot.min_acceptable_price_q) : ""
  );
  const [commission, setCommission] = useState("0");
  const [msp, setMsp] = useState("");
  const [procurementOpen, setProcurementOpen] = useState(false);
  const [cashNeeded, setCashNeeded] = useState("");
  const [eligibleCold, setEligibleCold] = useState(crop === "potato");
  const [calcResult, setCalcResult] = useState<CalculatorResult | null>(null);
  const [calcErr, setCalcErr] = useState<string | null>(null);

  const matchesCalcCrop = (commodity: string, targetCrop: CropType) => {
    const lower = commodity.toLowerCase();
    if (targetCrop === "paddy") return lower.includes("paddy") || lower.includes("rice");
    return lower.includes(targetCrop);
  };

  const cropPrices = (pricesQuery.data || []).filter((price) => matchesCalcCrop(price.commodity, crop));

  const resetCropDefaults = (nextCrop: CropType) => {
    setRent(nextCrop === "potato" ? "260" : "45");
    setLoss(nextCrop === "potato" ? "5" : "2.5");
    setEligibleCold(nextCrop === "potato");
    setMsp("");
    setProcurementOpen(false);
    setCalcResult(null);
    setCalcErr(null);
    setPNow("");
    setPNowDate("");
    setSelectedMarket("");
  };

  useEffect(() => {
    const nextCrop = selectedPlot?.crop || "wheat";
    setCrop(nextCrop);
    setQty(selectedPlot?.quantity_q ? String(selectedPlot.quantity_q) : "");
    setMinAcceptable(selectedPlot?.min_acceptable_price_q ? String(selectedPlot.min_acceptable_price_q) : "");
    setPLow(selectedPlot?.price_later_low_q ? String(selectedPlot.price_later_low_q) : "");
    setPExp(selectedPlot?.price_later_expected_q ? String(selectedPlot.price_later_expected_q) : "");
    setPHigh(selectedPlot?.price_later_high_q ? String(selectedPlot.price_later_high_q) : "");
    resetCropDefaults(nextCrop);
  }, [selectedPlot?.id]);

  useEffect(() => {
    const matching = (pricesQuery.data || []).find((price) => matchesCalcCrop(price.commodity, crop));
    if (matching && !selectedMarket) {
      setSelectedMarket(String(matching.id));
      setPNow(String(matching.modal_price));
      setPNowDate(matching.price_date);
    }
  }, [pricesQuery.data, crop, selectedMarket]);

  const runCalc = async (e: React.FormEvent) => {
    e.preventDefault();
    setCalcErr(null);
    try {
      const res = await api.runCalculator({
        crop,
        quantity_q: Number(qty),
        price_now_q: Number(pNow),
        price_later_low_q: pLow ? Number(pLow) : null,
        price_later_expected_q: pExp ? Number(pExp) : null,
        price_later_high_q: pHigh ? Number(pHigh) : null,
        storage_rent_q: Number(rent) || 0,
        loss_pct: Number(loss) || 0,
        commission_pct: Number(commission) || 0,
        msp_price_q: msp ? Number(msp) : null,
        procurement_open: crop !== "potato" && procurementOpen,
        eligible_private_cold_storage: crop === "potato" && eligibleCold,
        min_acceptable_take_home_q: minAcceptable ? Number(minAcceptable) : null,
        cash_needed: cashNeeded ? Number(cashNeeded) : null,
      });
      setCalcResult(res);
    } catch (err) {
      setCalcErr(err instanceof Error ? err.message : "Calculator error.");
    }
  };

  return (
    <AppShell>
      <div className="space-y-6">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h1 className="text-xl font-bold text-soil-900">{t(language, "marketTile")}</h1>
          <div className="flex items-center gap-2">
            <select
              value={commodityFilter}
              onChange={(e) => setCommodityFilter(e.target.value)}
              className="rounded-xl border border-soil-800/20 bg-white px-3 py-2 text-xs font-medium"
            >
              <option value="">{language === "hi" ? "सभी फसलें" : "All crops"}</option>
              <option value="potato">{t(language, "potato")}</option>
              <option value="wheat">{t(language, "wheat")}</option>
              <option value="paddy">{t(language, "paddy")}</option>
            </select>
            <button
              onClick={() => void pricesQuery.refetch()}
              className="flex items-center gap-1 rounded-xl border border-soil-800/20 bg-white px-3 py-2 text-xs font-semibold"
            >
              <RefreshCw className="h-3.5 w-3.5" />
              {t(language, "refresh")}
            </button>
          </div>
        </div>

        {pricesQuery.isLoading ? (
          <LoadingState label={t(language, "loading")} />
        ) : pricesQuery.isError ? (
          <ErrorBanner message="Could not load mandi prices." onRetry={() => void pricesQuery.refetch()} />
        ) : !pricesQuery.data?.length ? (
          <EmptyState title={language === "hi" ? "कोई मंडी भाव नहीं मिला।" : "No mandi prices available."} />
        ) : (
          <div className="grid gap-3 sm:grid-cols-2">
            {pricesQuery.data.map((p) => (
              <div key={p.id} className="rounded-2xl border border-soil-800/10 bg-white p-4 shadow-sm">
                <div className="flex items-start justify-between gap-2">
                  <div>
                    <p className="font-bold text-soil-900">{p.market_name}</p>
                    <p className="text-xs text-soil-800/70">
                      {p.commodity} ({p.variety}) · {p.price_date}
                    </p>
                  </div>
                  <div className="flex gap-1">
                    {p.is_demo && <Badge tone="amber">{t(language, "demoBadge")}</Badge>}
                    {p.is_stale && <Badge tone="red">{t(language, "staleBadge")}</Badge>}
                  </div>
                </div>
                <div className="mt-3 grid grid-cols-3 gap-2 text-center text-xs">
                  <div className="rounded-xl bg-soil-50 p-2">
                    <p className="text-soil-800/60">Min</p>
                    <p className="font-bold">₹{p.min_price}</p>
                  </div>
                  <div className="rounded-xl bg-leaf-50 p-2">
                    <p className="text-leaf-700">Modal</p>
                    <p className="font-bold text-leaf-800">₹{p.modal_price}</p>
                  </div>
                  <div className="rounded-xl bg-soil-50 p-2">
                    <p className="text-soil-800/60">Max</p>
                    <p className="font-bold">₹{p.max_price}</p>
                  </div>
                </div>
                <p className="mt-2 text-[11px] text-soil-800/60">{p.source}</p>
              </div>
            ))}
          </div>
        )}

        {/* Interactive Sell / Store / Wait Calculator */}
        <section className="rounded-3xl border border-leaf-600/20 bg-white p-5 shadow-sm">
          <div className="mb-3 flex items-center gap-2">
            <Calculator className="h-5 w-5 text-leaf-700" />
            <h2 className="text-lg font-bold text-soil-900">
              {language === "hi" ? "बेचें या रखें? कैलकुलेटर" : "Sell vs Store Calculator"}
            </h2>
          </div>
          <p className="mb-4 text-xs text-soil-800/70">
            {language === "hi"
              ? "बाद के भाव केवल आपके अनुमान (scenario) हैं, भविष्यवाणी नहीं। सभी खर्च संपादित किए जा सकते हैं।"
              : "Later prices are editable scenarios, NOT forecasts. Buyer-paid mandi fee is excluded."}
          </p>

          <form onSubmit={(e) => void runCalc(e)} className="grid grid-cols-2 gap-3 sm:grid-cols-3">
            <div>
              <label className="text-xs font-semibold">{language === "hi" ? "फसल" : "Crop"}</label>
              <select
                value={crop}
                onChange={(e) => {
                  const next = e.target.value as CropType;
                  setCrop(next);
                  resetCropDefaults(next);
                }}
                className="mt-1 w-full rounded-xl border border-soil-800/20 bg-white px-3 py-2 text-sm"
              >
                <option value="potato">{cropLabel(language, "potato")}</option>
                <option value="wheat">{cropLabel(language, "wheat")}</option>
                <option value="paddy">{cropLabel(language, "paddy")}</option>
              </select>
            </div>
            <div>
              <label className="text-xs font-semibold">{language === "hi" ? "मात्रा (क्विंटल)" : "Quantity (q)"}</label>
              <input type="number" step="0.5" value={qty} onChange={(e) => setQty(e.target.value)} className="mt-1 w-full rounded-xl border border-soil-800/20 px-3 py-2 text-sm" />
            </div>
            <div>
              <label className="text-xs font-semibold">{language === "hi" ? "आज का भाव (₹/q)" : "Price now (Rs/q)"}</label>
              <select
                value={selectedMarket}
                onChange={(e) => {
                  const market = cropPrices.find((price) => String(price.id) === e.target.value);
                  setSelectedMarket(e.target.value);
                  if (market) {
                    setPNow(String(market.modal_price));
                    setPNowDate(market.price_date);
                  } else {
                    setPNow("");
                    setPNowDate("");
                  }
                }}
                className="mt-1 w-full rounded-xl border border-soil-800/20 bg-white px-3 py-2 text-sm"
              >
                <option value="">{language === "hi" ? "मंडी चुनें" : "Choose mandi"}</option>
                {cropPrices.map((price) => (
                  <option key={price.id} value={String(price.id)}>
                    {price.market_name} - ₹{price.modal_price}
                  </option>
                ))}
              </select>
              {pNowDate && (
                <p className="mt-1 text-[11px] font-semibold text-harvest-700">
                  {language === "hi" ? "भाव की तारीख" : "Price date"}: {pNowDate}
                </p>
              )}
            </div>
            <div>
              <label className="text-xs font-semibold">{language === "hi" ? "बाद में कम भाव" : "Later: Low"}</label>
              <input type="number" value={pLow} onChange={(e) => setPLow(e.target.value)} className="mt-1 w-full rounded-xl border border-soil-800/20 px-3 py-2 text-sm" />
            </div>
            <div>
              <label className="text-xs font-semibold">{language === "hi" ? "बाद में संभावित" : "Later: Expected"}</label>
              <input type="number" value={pExp} onChange={(e) => setPExp(e.target.value)} className="mt-1 w-full rounded-xl border border-soil-800/20 px-3 py-2 text-sm" />
            </div>
            <div>
              <label className="text-xs font-semibold">{language === "hi" ? "बाद में ऊँचा भाव" : "Later: High"}</label>
              <input type="number" value={pHigh} onChange={(e) => setPHigh(e.target.value)} className="mt-1 w-full rounded-xl border border-soil-800/20 px-3 py-2 text-sm" />
            </div>
            <div>
              <label className="text-xs font-semibold">{language === "hi" ? "किराया (₹/q)" : "Storage rent (Rs/q)"}</label>
              <input type="number" value={rent} onChange={(e) => setRent(e.target.value)} className="mt-1 w-full rounded-xl border border-soil-800/20 px-3 py-2 text-sm" />
            </div>
            <div>
              <label className="text-xs font-semibold">{language === "hi" ? "नुकसान (%)" : "Loss (%)"}</label>
              <input type="number" step="0.5" value={loss} onChange={(e) => setLoss(e.target.value)} className="mt-1 w-full rounded-xl border border-soil-800/20 px-3 py-2 text-sm" />
            </div>
            <div>
              <label className="text-xs font-semibold">{language === "hi" ? "कमीशन (%)" : "Commission (%)"}</label>
              <input type="number" step="0.1" value={commission} onChange={(e) => setCommission(e.target.value)} className="mt-1 w-full rounded-xl border border-soil-800/20 px-3 py-2 text-sm" />
            </div>
            <div>
              <label className="text-xs font-semibold">{language === "hi" ? "MSP (₹/q, वैकल्पिक)" : "MSP (Rs/q, optional)"}</label>
              <input type="number" value={msp} onChange={(e) => setMsp(e.target.value)} className="mt-1 w-full rounded-xl border border-soil-800/20 px-3 py-2 text-sm" />
            </div>
            <div>
              <label className="text-xs font-semibold">{language === "hi" ? "न्यूनतम स्वीकार्य (₹/q)" : "Min acceptable (Rs/q)"}</label>
              <input type="number" value={minAcceptable} onChange={(e) => setMinAcceptable(e.target.value)} className="mt-1 w-full rounded-xl border border-soil-800/20 px-3 py-2 text-sm" />
            </div>
            <div>
              <label className="text-xs font-semibold">{language === "hi" ? "तुरंत नकद चाहिए (₹)" : "Cash needed now (Rs)"}</label>
              <input type="number" value={cashNeeded} onChange={(e) => setCashNeeded(e.target.value)} placeholder="Optional" className="mt-1 w-full rounded-xl border border-soil-800/20 px-3 py-2 text-sm" />
            </div>
            {crop !== "potato" && (
              <label className="col-span-2 flex items-center gap-2 self-end pb-2 text-xs font-medium">
                <input
                  type="checkbox"
                  checked={procurementOpen}
                  onChange={(e) => setProcurementOpen(e.target.checked)}
                  className="h-4 w-4 accent-leaf-600"
                />
                {language === "hi"
                  ? "क्या सरकारी खरीद केंद्र खुला है?"
                  : "Is the MSP procurement centre open?"}
              </label>
            )}
            {crop === "potato" && (
              <label className="col-span-2 flex items-center gap-2 self-end pb-2 text-xs font-medium">
                <input
                  type="checkbox"
                  checked={eligibleCold}
                  onChange={(e) => setEligibleCold(e.target.checked)}
                  className="h-4 w-4 accent-leaf-600"
                />
                {language === "hi"
                  ? "पात्र निजी कोल्ड स्टोरेज सब्सिडी जोड़ें (उदा. ₹100/q, अधिकतम ₹20,000)"
                  : "Include example potato subsidy (Rs 100/q, max Rs 20,000)"}
              </label>
            )}
            <button
              type="submit"
              className="touch-target col-span-2 rounded-2xl bg-leaf-600 py-3 text-sm font-bold text-white hover:bg-leaf-700 sm:col-span-3"
            >
              {language === "hi" ? "हिसाब लगाएं" : "Calculate take-home"}
            </button>
          </form>

          {calcErr && <div className="mt-3"><ErrorBanner message={calcErr} /></div>}

          {calcResult && (
            <div className="mt-5 space-y-3 border-t border-soil-800/10 pt-4 text-sm">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <p className="font-bold text-leaf-800">
                  {language === "hi" ? "सुझाव: " : "Suggestion: "}
                  {calcResult.suggested_action.replace(/_/g, " ").toUpperCase()}
                </p>
                {Number(calcResult.subsidy_applied) > 0 && (
                  <Badge tone="green">Subsidy: ₹{calcResult.subsidy_applied}</Badge>
                )}
              </div>
              <div className="rounded-xl bg-soil-50 p-3">
                <p className="font-semibold">
                  {language === "hi" ? "अभी बेचने पर शुद्ध कमाई" : "Sell now net take-home"}: ₹{calcResult.sell_now_net} (₹{calcResult.sell_now_net_per_q}/q)
                </p>
                <p className="text-xs text-soil-800/70">
                  Gross ₹{calcResult.sell_now_gross} − Load ₹{calcResult.sell_now_loading_weighing} − Transport ₹{calcResult.sell_now_transport}
                </p>
              </div>
              {(() => {
                const expSc = calcResult.scenarios.find((s) => s.label === "expected");
                const nowNet = Number(calcResult.sell_now_net);
                const laterNet = expSc ? Number(expSc.net_take_home) : null;
                const diff = laterNet !== null ? laterNet - nowNet : null;
                return (
                  <div className="grid grid-cols-2 gap-2 rounded-xl border border-leaf-600/20 bg-leaf-50/40 p-3 text-xs sm:grid-cols-4">
                    <div>
                      <p className="text-soil-800/70">{language === "hi" ? "अभी पैसा" : "Money now"}</p>
                      <p className="font-bold text-soil-900">₹{calcResult.sell_now_net}</p>
                    </div>
                    <div>
                      <p className="text-soil-800/70">{language === "hi" ? "बाद में पैसा" : "Money later"}</p>
                      <p className="font-bold text-soil-900">{laterNet !== null ? `₹${expSc!.net_take_home}` : "—"}</p>
                    </div>
                    <div>
                      <p className="text-soil-800/70">{language === "hi" ? "अंतर" : "Difference"}</p>
                      <p className={`font-bold ${diff !== null && diff >= 0 ? "text-leaf-700" : "text-red-700"}`}>
                        {diff !== null ? `${diff >= 0 ? "+" : ""}₹${diff.toFixed(2)}` : "—"}
                      </p>
                    </div>
                    <div>
                      <p className="text-soil-800/70">{language === "hi" ? "जोखिम" : "Risk"}</p>
                      <p className="font-semibold text-soil-900">
                        {laterNet !== null
                          ? language === "hi"
                            ? "भाव व भंडारण नुकसान का जोखिम"
                            : "Price & storage loss risk"
                          : language === "hi"
                            ? "कम जोखिम (तुरंत नकद)"
                            : "Lower risk (cash now)"}
                      </p>
                    </div>
                  </div>
                );
              })()}
              <div className="grid gap-2 sm:grid-cols-3">
                {calcResult.scenarios.map((sc) => (
                  <div key={sc.label} className="rounded-xl border border-soil-800/10 p-3 text-xs">
                    <p className="font-bold uppercase text-soil-900">{sc.label} (₹{sc.price_later_q}/q)</p>
                    <p className="mt-1 text-base font-bold text-leaf-700">₹{sc.net_take_home}</p>
                    <p className="text-soil-800/70">₹{sc.net_per_q}/q · Eff. {sc.effective_qty_q}q</p>
                    <p className="text-soil-800/60">Rent ₹{sc.storage_rent} · Sub ₹{sc.subsidy}</p>
                  </div>
                ))}
              </div>
              {calcResult.reason_lines.map((line, i) => (
                <p key={i} className="text-xs text-soil-800">• {line}</p>
              ))}
            </div>
          )}
        </section>
      </div>
    </AppShell>
  );
};
