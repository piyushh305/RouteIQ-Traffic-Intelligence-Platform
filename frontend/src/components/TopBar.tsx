import React from "react";
import {
  Activity,
  AlertTriangle,
  Moon,
  Navigation,
  PlusCircle,
  RefreshCw,
  ShieldAlert,
  Sun,
  Wifi,
  WifiOff,
} from "lucide-react";
import { ProvenanceMetadata } from "../types/routeiq";
import { formatRefreshTime } from "../utils/formatters";

interface TopBarProps {
  metadata: ProvenanceMetadata | null;
  wsConnected: boolean;
  loading: boolean;
  dark: boolean;
  incidentsCount: number;
  onToggleTheme: () => void;
  onRefresh: () => void;
  onOpenAnalytics: () => void;
  onOpenReportModal: () => void;
  onToggleIncidents: () => void;
}

export const TopBar: React.FC<TopBarProps> = ({
  metadata,
  wsConnected,
  loading,
  dark,
  incidentsCount,
  onToggleTheme,
  onRefresh,
  onOpenAnalytics,
  onOpenReportModal,
  onToggleIncidents,
}) => {
  const isDemo = metadata?.is_simulated ?? true;
  const isStale = metadata?.is_stale ?? false;

  return (
    <header className="z-30 flex h-14 shrink-0 items-center justify-between border-b border-slate-200 bg-white px-3 shadow-sm dark:border-slate-800 dark:bg-slate-900 sm:px-4">
      <div className="flex items-center gap-2.5">
        <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-blue-600 text-white">
          <Navigation className="h-4 w-4" />
        </div>
        <div className="leading-tight">
          <div className="flex items-center gap-2">
            <span className="text-base font-bold tracking-tight text-slate-900 dark:text-white">
              RouteIQ
            </span>
            {isStale ? (
              <span className="inline-flex items-center gap-1 rounded-full border border-orange-300 bg-orange-50 px-2 py-0.5 text-[11px] font-semibold text-orange-800 dark:border-orange-700 dark:bg-orange-950/60 dark:text-orange-300">
                <AlertTriangle className="h-3 w-3" />
                Stale Cached Data
              </span>
            ) : isDemo ? (
              <span className="inline-flex items-center gap-1 rounded-full border border-amber-300 bg-amber-50 px-2 py-0.5 text-[11px] font-semibold text-amber-800 dark:border-amber-700 dark:bg-amber-950/60 dark:text-amber-300">
                <AlertTriangle className="h-3 w-3" />
                Demo Mode — Simulated Data
              </span>
            ) : (
              <span className="inline-flex items-center gap-1 rounded-full border border-emerald-300 bg-emerald-50 px-2 py-0.5 text-[11px] font-semibold text-emerald-700 dark:border-emerald-700 dark:bg-emerald-950/60 dark:text-emerald-300">
                Live Verified — TomTom
              </span>
            )}
          </div>
          <p className="hidden text-[11px] text-slate-500 dark:text-slate-400 sm:block">
            Last refresh: {formatRefreshTime(metadata?.last_refreshed_at)}
          </p>
        </div>
      </div>

      <div className="flex items-center gap-1.5 sm:gap-2">
        <span
          title={wsConnected ? "Live WebSocket Connected" : "WebSocket Disconnected"}
          className={`hidden items-center gap-1 rounded-md px-2 py-1 text-xs font-medium md:inline-flex ${
            wsConnected
              ? "bg-emerald-50 text-emerald-700 dark:bg-emerald-950/40 dark:text-emerald-300"
              : "bg-slate-100 text-slate-500 dark:bg-slate-800 dark:text-slate-400"
          }`}
        >
          {wsConnected ? <Wifi className="h-3.5 w-3.5" /> : <WifiOff className="h-3.5 w-3.5" />}
          <span>{wsConnected ? "Live Stream" : "Polling Standby"}</span>
        </span>

        <button
          type="button"
          onClick={onRefresh}
          disabled={loading}
          title="Refresh routes and traffic"
          className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 bg-white px-2.5 py-1.5 text-xs font-medium text-slate-700 transition hover:bg-slate-50 disabled:opacity-50 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200 dark:hover:bg-slate-700"
        >
          <RefreshCw className={`h-3.5 w-3.5 ${loading ? "animate-spin" : ""}`} />
          <span className="hidden sm:inline">Refresh</span>
        </button>

        <button
          type="button"
          onClick={onOpenAnalytics}
          className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 bg-white px-2.5 py-1.5 text-xs font-medium text-slate-700 transition hover:bg-slate-50 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200 dark:hover:bg-slate-700"
        >
          <Activity className="h-3.5 w-3.5 text-blue-600 dark:text-blue-400" />
          <span className="hidden md:inline">ML Forecast</span>
        </button>

        <button
          type="button"
          onClick={onOpenReportModal}
          className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 bg-white px-2.5 py-1.5 text-xs font-medium text-slate-700 transition hover:bg-slate-50 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200 dark:hover:bg-slate-700"
        >
          <PlusCircle className="h-3.5 w-3.5 text-violet-600 dark:text-violet-400" />
          <span className="hidden md:inline">Report Hazard</span>
        </button>

        <button
          type="button"
          onClick={onToggleIncidents}
          className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 bg-white px-2.5 py-1.5 text-xs font-medium text-slate-700 transition hover:bg-slate-50 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200 dark:hover:bg-slate-700"
        >
          <ShieldAlert className="h-3.5 w-3.5 text-orange-600 dark:text-orange-400" />
          <span className="hidden sm:inline">Incidents</span>
          <span className="rounded-full bg-slate-100 px-1.5 py-0.2 text-[11px] font-semibold text-slate-700 dark:bg-slate-700 dark:text-slate-200">
            {incidentsCount}
          </span>
        </button>

        <button
          type="button"
          onClick={onToggleTheme}
          aria-label="Toggle light or dark theme"
          className="inline-flex h-8 w-8 items-center justify-center rounded-lg border border-slate-200 bg-white text-slate-700 transition hover:bg-slate-50 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200 dark:hover:bg-slate-700"
        >
          {dark ? <Sun className="h-4 w-4" /> : <Moon className="h-4 w-4" />}
        </button>
      </div>
    </header>
  );
};
