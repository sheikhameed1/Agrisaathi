import React from "react";
import { useQuery } from "@tanstack/react-query";
import { ExternalLink } from "lucide-react";
import { api } from "../api/endpoints";
import { Badge, EmptyState, LoadingState } from "../components/common/States";
import { AppShell } from "../components/layout/AppShell";
import { useApp } from "../context/AppContext";
import { t } from "../i18n/strings";

export const SchemesPage: React.FC = () => {
  const { language, selectedPlot } = useApp();
  const schemesQuery = useQuery({
    queryKey: ["schemes", selectedPlot?.id],
    queryFn: () => api.matchSchemes(selectedPlot?.id),
    enabled: !!selectedPlot,
  });

  return (
    <AppShell>
      <div className="space-y-4">
        <h1 className="text-xl font-bold text-soil-900">{t(language, "schemesTile")}</h1>
        {!selectedPlot ? (
          <EmptyState title={t(language, "noPlot")} />
        ) : schemesQuery.isLoading ? (
          <LoadingState />
        ) : !schemesQuery.data?.length ? (
          <EmptyState title={language === "hi" ? "कोई मिलती योजना नहीं मिली।" : "No matching schemes found."} />
        ) : (
          <div className="space-y-3">
            {schemesQuery.data.map((s) => (
              <div key={s.id} className="rounded-2xl border border-soil-800/10 bg-white p-5 shadow-sm">
                <div className="flex flex-wrap items-center gap-2">
                  <Badge tone="green">
                    {language === "hi" ? "पात्र हो सकते हैं" : "May be eligible"}
                  </Badge>
                  {s.is_demo && <Badge tone="amber">{t(language, "demoBadge")}</Badge>}
                </div>
                <h2 className="mt-2 font-bold text-soil-900">
                  {language === "hi" ? s.title_hi : s.title_en}
                </h2>
                <p className="mt-1 text-sm text-soil-800">
                  {language === "hi" ? s.summary_hi : s.summary_en}
                </p>
                <p className="mt-2 text-xs font-medium text-harvest-700">
                  {language === "hi" ? s.disclaimer_hi : s.disclaimer_en}
                </p>
                <a
                  href={s.portal_url}
                  target="_blank"
                  rel="noreferrer"
                  className="mt-3 inline-flex items-center gap-1 text-sm font-semibold text-leaf-700 underline"
                >
                  {language === "hi" ? "आधिकारिक पोर्टल खोलें" : "Open official portal"}
                  <ExternalLink className="h-4 w-4" />
                </a>
              </div>
            ))}
          </div>
        )}
      </div>
    </AppShell>
  );
};
