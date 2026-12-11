import React, { useState } from "react";
import {
  AlertOctagon,
  AlertTriangle,
  Construction,
  FileText,
  HelpCircle,
  ShieldAlert,
  UserCheck,
  X,
} from "lucide-react";
import { routeiqApi } from "../services/api";
import {
  AdvisoryParseResponse,
  AnomalyAlert,
  CrowdsourcedReportItem,
  TrafficIncidentItem,
} from "../types/routeiq";
import { formatCategory, provenanceBadge } from "../utils/formatters";

interface IncidentDrawerProps {
  open: boolean;
  incidents: TrafficIncidentItem[];
  anomalies: AnomalyAlert[];
  userReports: CrowdsourcedReportItem[];
  onClose: () => void;
}

const SAMPLE_ADVISORY =
  "Bengaluru Traffic Police Advisory: All lanes closed on Outer Ring Road at Silk Board Junction due to emergency Metro girder work effective 14:30 until 21:00. Expect severe delays.";

export const IncidentDrawer: React.FC<IncidentDrawerProps> = ({
  open,
  incidents,
  anomalies,
  userReports,
  onClose,
}) => {
  const [tab, setTab] = useState<"feed" | "advisory">("feed");
  const [advisoryText, setAdvisoryText] = useState(SAMPLE_ADVISORY);
  const [parsedResult, setParsedResult] = useState<AdvisoryParseResponse | null>(null);
  const [parsing, setParsing] = useState(false);

  if (!open) return null;

  const handleParse = async () => {
    if (!advisoryText.trim()) return;
    setParsing(true);
    try {
      const res = await routeiqApi.parseAdvisory(advisoryText);
      setParsedResult(res);
    } finally {
      setParsing(false);
    }
  };

  return (
    <aside className="absolute bottom-0 right-0 top-0 z-30 flex w-full flex-col border-l border-slate-200 bg-white shadow-xl dark:border-slate-800 dark:bg-slate-900 sm:w-96">
      <div className="flex items-center justify-between border-b border-slate-200 px-4 py-3 dark:border-slate-800">
        <div className="flex items-center gap-2">
          <ShieldAlert className="h-4 w-4 text-orange-600" />
          <h2 className="text-sm font-bold text-slate-900 dark:text-white">
            Traffic Incidents & Advisories
          </h2>
        </div>
        <button
          type="button"
          onClick={onClose}
          aria-label="Close incidents panel"
          className="rounded-md p-1 text-slate-500 hover:bg-slate-100 dark:text-slate-400 dark:hover:bg-slate-800"
        >
          <X className="h-4 w-4" />
        </button>
      </div>

      <div className="flex border-b border-slate-200 px-3 dark:border-slate-800">
        <button
          type="button"
          onClick={() => setTab("feed")}
          className={`border-b-2 px-3 py-2 text-xs font-semibold ${
            tab === "feed"
              ? "border-blue-600 text-blue-600 dark:text-blue-400"
              : "border-transparent text-slate-500 hover:text-slate-700 dark:text-slate-400"
          }`}
        >
          Disruptions ({incidents.length + anomalies.length + userReports.length})
        </button>
        <button
          type="button"
          onClick={() => setTab("advisory")}
          className={`border-b-2 px-3 py-2 text-xs font-semibold ${
            tab === "advisory"
              ? "border-blue-600 text-blue-600 dark:text-blue-400"
              : "border-transparent text-slate-500 hover:text-slate-700 dark:text-slate-400"
          }`}
        >
          NLP Advisory Parser
        </button>
      </div>

      <div className="flex-1 space-y-3 overflow-y-auto p-3.5">
        {tab === "feed" ? (
          <>
            {/* Confirmed / Provider Incidents */}
            {incidents.map((inc) => {
              const prov = provenanceBadge(inc.provenance);
              return (
                <div
                  key={inc.id}
                  className="rounded-xl border border-slate-200 bg-slate-50/60 p-3 dark:border-slate-800 dark:bg-slate-800/40"
                >
                  <div className="flex items-start justify-between gap-2">
                    <div className="flex items-center gap-1.5 text-xs font-bold text-slate-900 dark:text-white">
                      {inc.is_road_closure ? (
                        <AlertOctagon className="h-4 w-4 shrink-0 text-red-600" />
                      ) : inc.category === "construction" ? (
                        <Construction className="h-4 w-4 shrink-0 text-amber-600" />
                      ) : (
                        <AlertTriangle className="h-4 w-4 shrink-0 text-orange-600" />
                      )}
                      <span>{inc.title}</span>
                    </div>
                    <span className={`shrink-0 rounded-full border px-2 py-0.5 text-[10px] font-semibold ${prov.className}`}>
                      {prov.label}
                    </span>
                  </div>
                  <p className="mt-1.5 text-xs text-slate-600 dark:text-slate-300">{inc.description}</p>
                  <div className="mt-2 flex flex-wrap gap-2 text-[11px] text-slate-500 dark:text-slate-400">
                    <span>Category: {formatCategory(inc.category)}</span>
                    <span>·</span>
                    <span>Severity: {inc.severity.toUpperCase()}</span>
                    {inc.delay_seconds > 0 && (
                      <>
                        <span>·</span>
                        <span>+{Math.round(inc.delay_seconds / 60)} min</span>
                      </>
                    )}
                  </div>
                </div>
              );
            })}

            {/* Isolation Forest Suspected Anomalies */}
            {anomalies.map((anom) => (
              <div
                key={anom.id}
                className="rounded-xl border border-rose-200 bg-rose-50/60 p-3 dark:border-rose-900/60 dark:bg-rose-950/20"
              >
                <div className="flex items-start justify-between gap-2">
                  <div className="flex items-center gap-1.5 text-xs font-bold text-rose-900 dark:text-rose-200">
                    <HelpCircle className="h-4 w-4 shrink-0 text-rose-600" />
                    <span>{anom.status_label}</span>
                  </div>
                  <span className="rounded-full border border-rose-300 bg-rose-100 px-2 py-0.5 text-[10px] font-semibold text-rose-800 dark:border-rose-800 dark:bg-rose-950 dark:text-rose-300">
                    Anomaly ({Math.round(anom.confidence * 100)}%)
                  </span>
                </div>
                <p className="mt-1 text-xs font-medium text-slate-800 dark:text-slate-200">{anom.road_name}</p>
                <p className="mt-1 text-xs text-slate-600 dark:text-slate-300">{anom.reason}</p>
              </div>
            ))}

            {/* Crowdsourced Unverified User Reports */}
            {userReports.map((rep) => (
              <div
                key={rep.id}
                className="rounded-xl border border-violet-200 bg-violet-50/60 p-3 dark:border-violet-900/60 dark:bg-violet-950/20"
              >
                <div className="flex items-start justify-between gap-2">
                  <div className="flex items-center gap-1.5 text-xs font-bold text-violet-900 dark:text-violet-200">
                    <UserCheck className="h-4 w-4 shrink-0 text-violet-600" />
                    <span>{formatCategory(rep.category)}</span>
                  </div>
                  <span className="rounded-full border border-violet-300 bg-violet-100 px-2 py-0.5 text-[10px] font-semibold text-violet-800 dark:border-violet-800 dark:bg-violet-950 dark:text-violet-300">
                    {rep.status === "corroborated" ? "Corroborated User Report" : "Unverified User Report"}
                  </span>
                </div>
                {rep.road_name && (
                  <p className="mt-1 text-xs font-medium text-slate-800 dark:text-slate-200">{rep.road_name}</p>
                )}
                <p className="mt-1 text-xs text-slate-600 dark:text-slate-300">
                  {rep.description || "Reported by community commuter."}
                </p>
                <div className="mt-2 text-[11px] text-slate-500 dark:text-slate-400">
                  Confirmations: {rep.corroboration_count} · Confidence: {Math.round(rep.confidence_score * 100)}%
                </div>
              </div>
            ))}

            {incidents.length === 0 && anomalies.length === 0 && userReports.length === 0 && (
              <p className="py-8 text-center text-xs text-slate-500">
                No active disruptions detected in this corridor.
              </p>
            )}
          </>
        ) : (
          <div className="space-y-3">
            <div className="flex items-center gap-1.5 text-xs font-semibold text-slate-700 dark:text-slate-200">
              <FileText className="h-4 w-4 text-blue-600" />
              Extract Structured Incident from Official Advisory
            </div>
            <textarea
              rows={4}
              value={advisoryText}
              onChange={(e) => setAdvisoryText(e.target.value)}
              className="w-full rounded-lg border border-slate-300 bg-white p-2.5 text-xs text-slate-900 focus:border-blue-500 focus:outline-none dark:border-slate-700 dark:bg-slate-800 dark:text-white"
            />
            <button
              type="button"
              onClick={handleParse}
              disabled={parsing}
              className="w-full rounded-lg bg-blue-600 px-3 py-2 text-xs font-semibold text-white hover:bg-blue-700 disabled:opacity-50"
            >
              {parsing ? "Extracting..." : "Parse Advisory Text"}
            </button>

            {parsedResult && (
              <div className="rounded-xl border border-slate-200 bg-slate-50 p-3 text-xs dark:border-slate-700 dark:bg-slate-800">
                <div className="font-bold text-slate-900 dark:text-white">
                  {parsedResult.parsed.road_name} — {formatCategory(parsedResult.parsed.incident_type)}
                </div>
                <dl className="mt-2 space-y-1 text-[11px]">
                  <div className="flex justify-between">
                    <dt className="text-slate-500">Location:</dt>
                    <dd className="font-medium">{parsedResult.parsed.location_text}</dd>
                  </div>
                  <div className="flex justify-between">
                    <dt className="text-slate-500">Severity:</dt>
                    <dd className="font-semibold uppercase">{parsedResult.parsed.severity}</dd>
                  </div>
                  <div className="flex justify-between">
                    <dt className="text-slate-500">Road Closure:</dt>
                    <dd className="font-medium">{parsedResult.parsed.is_road_closure ? "Yes" : "No"}</dd>
                  </div>
                  <div className="flex justify-between">
                    <dt className="text-slate-500">Window:</dt>
                    <dd className="font-medium">
                      {parsedResult.parsed.start_time_text || "N/A"} → {parsedResult.parsed.expected_end_time_text || "N/A"}
                    </dd>
                  </div>
                  <div className="flex justify-between">
                    <dt className="text-slate-500">Confidence:</dt>
                    <dd className="font-medium">{Math.round(parsedResult.parsed.confidence * 100)}%</dd>
                  </div>
                </dl>
              </div>
            )}
          </div>
        )}
      </div>
    </aside>
  );
};
