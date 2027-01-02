import React, { useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { Droplets, RefreshCw, Wind } from "lucide-react";
import { api } from "../api/endpoints";
import { Badge, ErrorBanner, LoadingState } from "../components/common/States";
import { AppShell } from "../components/layout/AppShell";
import { useApp } from "../context/AppContext";
import { t } from "../i18n/strings";

export const WeatherPage: React.FC = () => {
  const { language, selectedPlot } = useApp();
  const queryClient = useQueryClient();
  const [refreshing, setRefreshing] = useState(false);
  const wxQuery = useQuery({
    queryKey: ["weather", selectedPlot?.id],
    queryFn: () => api.getWeather(selectedPlot?.id, false),
  });

  const handleRefresh = async () => {
    if (refreshing) return;
    setRefreshing(true);
    try {
      const fresh = await api.getWeather(selectedPlot?.id, true);
      queryClient.setQueryData(["weather", selectedPlot?.id], fresh);
    } finally {
      setRefreshing(false);
    }
  };

  return (
    <AppShell>
      <div className="space-y-5">
        <div className="flex items-center justify-between">
          <h1 className="text-xl font-bold text-soil-900">{t(language, "weatherTile")}</h1>
          <button
            onClick={() => void handleRefresh()}
            disabled={refreshing}
            className="flex items-center gap-1 rounded-xl border border-soil-800/20 bg-white px-3 py-2 text-xs font-semibold disabled:opacity-60"
          >
            <RefreshCw className={`h-3.5 w-3.5 ${refreshing ? "animate-spin" : ""}`} />
            {t(language, "refresh")}
          </button>
        </div>

        {wxQuery.isLoading ? (
          <LoadingState label={t(language, "loading")} />
        ) : wxQuery.isError ? (
          <ErrorBanner message="Could not load weather." onRetry={() => void wxQuery.refetch()} />
        ) : wxQuery.data ? (
          <div className="space-y-4">
            {wxQuery.data.location_accuracy !== "gps" && (
              <p className="rounded-xl border border-amber-200 bg-amber-50 px-3 py-2 text-xs font-medium text-amber-900">
                {t(language, "approximateWeatherLocation")}
              </p>
            )}
            <div className="grid gap-3 sm:grid-cols-2">
              <div className="rounded-2xl border border-sky-200 bg-white p-4 shadow-sm">
                <div className="mb-2 flex items-center gap-2 font-bold text-sky-900">
                  <Droplets className="h-5 w-5 text-sky-600" />
                  {language === "hi" ? "सिंचाई नियम" : "Irrigation rule"}
                </div>
                <p className="text-sm">
                  {language === "hi"
                    ? wxQuery.data.rules.irrigation_reason_hi
                    : wxQuery.data.rules.irrigation_reason_en}
                </p>
              </div>
              <div className="rounded-2xl border border-amber-200 bg-white p-4 shadow-sm">
                <div className="mb-2 flex items-center gap-2 font-bold text-amber-900">
                  <Wind className="h-5 w-5 text-amber-600" />
                  {language === "hi" ? "छिड़काव नियम" : "Spraying rule"}
                </div>
                <p className="text-sm">
                  {language === "hi"
                    ? wxQuery.data.rules.spray_reason_hi
                    : wxQuery.data.rules.spray_reason_en}
                </p>
              </div>
            </div>

            {wxQuery.data.snapshot && (
              <div className="rounded-2xl border border-soil-800/10 bg-white p-4 shadow-sm">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <p className="font-bold text-soil-900">{wxQuery.data.snapshot.district}</p>
                  <div className="flex gap-1.5">
                    {wxQuery.data.snapshot.is_demo && <Badge tone="amber">{t(language, "demoBadge")}</Badge>}
                    {wxQuery.data.rules.is_stale && <Badge tone="red">{t(language, "staleBadge")}</Badge>}
                  </div>
                </div>
                <div className="mt-3 grid grid-cols-2 gap-3 text-sm sm:grid-cols-4">
                  <div className="rounded-xl bg-soil-50 p-3">
                    <p className="text-xs text-soil-800/60">Rain 24h</p>
                    <p className="font-bold">{wxQuery.data.snapshot.rain_24h_mm} mm</p>
                  </div>
                  <div className="rounded-xl bg-soil-50 p-3">
                    <p className="text-xs text-soil-800/60">Prob 24h</p>
                    <p className="font-bold">{wxQuery.data.snapshot.rain_prob_24h}%</p>
                  </div>
                  <div className="rounded-xl bg-soil-50 p-3">
                    <p className="text-xs text-soil-800/60">Prob 6h</p>
                    <p className="font-bold">{wxQuery.data.snapshot.rain_prob_6h}%</p>
                  </div>
                  <div className="rounded-xl bg-soil-50 p-3">
                    <p className="text-xs text-soil-800/60">Wind 6h max</p>
                    <p className="font-bold">{wxQuery.data.snapshot.wind_max_6h_kmh} km/h</p>
                  </div>
                </div>
                <p className="mt-3 text-xs text-soil-800/60">
                  {wxQuery.data.snapshot.source} · {wxQuery.data.snapshot.fetched_at.slice(0, 16).replace("T", " ")} UTC
                </p>
              </div>
            )}
          </div>
        ) : null}
      </div>
    </AppShell>
  );
};
