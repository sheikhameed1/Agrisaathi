import React from "react";
import { AlertCircle, Inbox, Loader2 } from "lucide-react";

export const LoadingState: React.FC<{ label?: string }> = ({ label = "Loading..." }) => (
  <div className="flex flex-col items-center justify-center gap-3 py-10 text-soil-800/70">
    <Loader2 className="h-7 w-7 animate-spin text-leaf-600" />
    <p className="text-sm font-medium">{label}</p>
  </div>
);

export const ErrorBanner: React.FC<{ message: string; onRetry?: () => void; retryLabel?: string }> = ({
  message,
  onRetry,
  retryLabel = "Try again",
}) => (
  <div className="flex items-start gap-3 rounded-2xl border border-red-200 bg-red-50 p-4 text-sm text-red-900">
    <AlertCircle className="mt-0.5 h-5 w-5 shrink-0 text-red-600" />
    <div className="flex-1">
      <p>{message}</p>
      {onRetry && (
        <button
          onClick={onRetry}
          className="mt-2 font-semibold text-red-700 underline hover:text-red-900"
        >
          {retryLabel}
        </button>
      )}
    </div>
  </div>
);

export const EmptyState: React.FC<{ title: string; subtitle?: string; action?: React.ReactNode }> = ({
  title,
  subtitle,
  action,
}) => (
  <div className="flex flex-col items-center justify-center rounded-2xl border border-dashed border-soil-800/20 bg-white p-8 text-center">
    <Inbox className="mb-3 h-8 w-8 text-soil-800/40" />
    <p className="font-semibold text-soil-900">{title}</p>
    {subtitle && <p className="mt-1 text-sm text-soil-800/70">{subtitle}</p>}
    {action && <div className="mt-4">{action}</div>}
  </div>
);

export const Badge: React.FC<{
  children: React.ReactNode;
  tone?: "green" | "amber" | "red" | "neutral";
}> = ({ children, tone = "neutral" }) => {
  const styles = {
    green: "bg-leaf-100 text-leaf-800 border-leaf-600/20",
    amber: "bg-harvest-100 text-harvest-700 border-harvest-600/20",
    red: "bg-red-100 text-red-800 border-red-300",
    neutral: "bg-soil-100 text-soil-800 border-soil-800/10",
  }[tone];
  return (
    <span className={`inline-flex items-center rounded-full border px-2.5 py-0.5 text-xs font-semibold ${styles}`}>
      {children}
    </span>
  );
};
