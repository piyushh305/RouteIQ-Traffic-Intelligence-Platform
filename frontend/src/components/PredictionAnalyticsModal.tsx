import React, { useEffect, useState } from "react";
import { Activity, CheckCircle2, Cpu, X } from "lucide-react";
import {
  CartesianGrid,
  Legend,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { routeiqApi } from "../services/api";
import { CongestionForecastResponse, SystemMetricsResponse } from "../types/routeiq";

interface PredictionAnalyticsModalProps {
  open: boolean;
  onClose: () => void;
  currentSpeedKmh?: number;
  freeFlowSpeedKmh?: number;
  nearbyIncidents?: number;
}

export const PredictionAnalyticsModal: React.FC<PredictionAnalyticsModalProps> = ({
  open,
  onClose,
  currentSpeedKmh = 46,
  freeFlowSpeedKmh = 85,
  nearbyIncidents = 1,
}) => {
  const [forecast, setForecast] = useState<CongestionForecastResponse | null>(null);
  const [metrics, setMetrics] = useState<SystemMetricsResponse | null>(null);
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    if (!open) return;
    setLoading(true);
    Promise.all([
      routeiqApi.getPredictions({
        current_speed_kmh: currentSpeedKmh,
        free_flow_speed_kmh: freeFlowSpeedKmh,
        nearby_incidents: nearbyIncidents,
      }),
      routeiqApi.getMetrics(),
    ])
      .then(([fc, m]) => {
        setForecast(fc);
        setMetrics(m);
      })
      .catch(() => {})
      .finally(() => setLoading(false));
  }, [open, currentSpeedKmh, freeFlowSpeedKmh, nearbyIncidents]);

  if (!open) return null;

  const chartData = forecast
    ? [
        {
          horizon: "Now",
          predicted: forecast.current_speed_kmh,
          persistence: forecast.current_speed_kmh,
          freeFlow: forecast.free_flow_speed_kmh,
        },
        ...forecast.forecasts.map((f) => ({
          horizon: `+${f.horizon_minutes}m`,
          predicted: f.predicted_speed_kmh,
          persistence: f.baseline_persistence_kmh,
          freeFlow: f.free_flow_speed_kmh,
        })),
      ]
    : [];

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/50 p-4">
      <div className="flex max-h-[90vh] w-full max-w-3xl flex-col overflow-hidden rounded-2xl border border-slate-200 bg-white shadow-2xl dark:border-slate-700 dark:bg-slate-900">
        <div className="flex items-center justify-between border-b border-slate-200 px-5 py-3.5 dark:border-slate-800">
          <div className="flex items-center gap-2">
            <Activity className="h-5 w-5 text-blue-600" />
            <div>
              <h2 className="text-sm font-bold text-slate-900 dark:text-white">
                ML Congestion Forecasting & Model Telemetry
              </h2>
              <p className="text-[11px] text-slate-500 dark:text-slate-400">
                15 / 30 / 60-minute horizon forecasts evaluated chronologically against persistence baseline
              </p>
            </div>
          </div>
          <button
            type="button"
            onClick={onClose}
            className="rounded-md p-1 text-slate-500 hover:bg-slate-100 dark:text-slate-400 dark:hover:bg-slate-800"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        <div className="flex-1 space-y-5 overflow-y-auto p-5">
          {loading && (
            <div className="py-12 text-center text-xs text-slate-500">Loading ML forecast & telemetry...</div>
          )}

          {!loading && forecast && (
            <>
              <div className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-sky-200 bg-sky-50/70 px-3.5 py-2.5 text-xs dark:border-sky-900 dark:bg-sky-950/30">
                <div className="flex items-center gap-2 font-medium text-sky-900 dark:text-sky-200">
                  <Cpu className="h-4 w-4 text-sky-600" />
                  <span>{forecast.evaluation_gate_note}</span>
                </div>
                <span className="rounded-full bg-sky-600 px-2 py-0.5 text-[10px] font-semibold text-white">
                  ML Predicted
                </span>
              </div>

              <div className="h-64 w-full rounded-xl border border-slate-200 p-3 dark:border-slate-800">
                <ResponsiveContainer width="100%" height="100%">
                  <LineChart data={chartData}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                    <XAxis dataKey="horizon" tick={{ fontSize: 12 }} />
                    <YAxis unit=" km/h" tick={{ fontSize: 11 }} domain={[0, "auto"]} />
                    <Tooltip />
                    <Legend wrapperStyle={{ fontSize: "12px" }} />
                    <Line
                      type="monotone"
                      dataKey="predicted"
                      name="XGBoost Forecast"
                      stroke="#2563eb"
                      strokeWidth={3}
                      dot={{ r: 4 }}
                    />
                    <Line
                      type="monotone"
                      dataKey="persistence"
                      name="Persistence Baseline"
                      stroke="#94a3b8"
                      strokeDasharray="5 5"
                      strokeWidth={2}
                    />
                    <Line
                      type="monotone"
                      dataKey="freeFlow"
                      name="Free-Flow Speed"
                      stroke="#16a34a"
                      strokeDasharray="2 2"
                      strokeWidth={1.5}
                    />
                  </LineChart>
                </ResponsiveContainer>
              </div>
            </>
          )}

          {!loading && metrics && (
            <div className="grid gap-4 md:grid-cols-2">
              <div className="rounded-xl border border-slate-200 p-3.5 dark:border-slate-800">
                <h3 className="mb-2 text-xs font-bold uppercase tracking-wide text-slate-500">
                  Held-Out Chronological Evaluation
                </h3>
                <table className="w-full text-left text-xs">
                  <thead>
                    <tr className="border-b border-slate-200 text-slate-500 dark:border-slate-700">
                      <th className="py-1">Horizon</th>
                      <th className="py-1">XGB MAE</th>
                      <th className="py-1">Base MAE</th>
                      <th className="py-1">Status</th>
                    </tr>
                  </thead>
                  <tbody>
                    {metrics.ml_status.horizon_metrics.map((hm) => (
                      <tr key={hm.horizon_minutes} className="border-b border-slate-100 dark:border-slate-800">
                        <td className="py-1.5 font-medium">+{hm.horizon_minutes} min</td>
                        <td className="py-1.5 font-semibold text-blue-600">{hm.xgboost_mae}</td>
                        <td className="py-1.5 text-slate-500">{hm.persistence_mae}</td>
                        <td className="py-1.5">
                          {hm.beats_baseline ? (
                            <span className="inline-flex items-center gap-1 text-emerald-600">
                              <CheckCircle2 className="h-3.5 w-3.5" /> Verified
                            </span>
                          ) : (
                            <span className="text-amber-600">Gated</span>
                          )}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>

              <div className="rounded-xl border border-slate-200 p-3.5 text-xs dark:border-slate-800">
                <h3 className="mb-2 text-xs font-bold uppercase tracking-wide text-slate-500">
                  Pipeline & API Usage Telemetry
                </h3>
                <dl className="space-y-1.5">
                  <div className="flex justify-between">
                    <dt className="text-slate-500">Model Version:</dt>
                    <dd className="font-medium">{metrics.ml_status.model_version}</dd>
                  </div>
                  <div className="flex justify-between">
                    <dt className="text-slate-500">Dataset:</dt>
                    <dd className="font-medium text-right">{metrics.ml_status.training_dataset}</dd>
                  </div>
                  <div className="flex justify-between">
                    <dt className="text-slate-500">Poll Interval / Cooldown:</dt>
                    <dd className="font-medium">
                      {metrics.poll_interval_seconds}s / {metrics.reroute_cooldown_seconds}s
                    </dd>
                  </div>
                  <div className="flex justify-between">
                    <dt className="text-slate-500">Cache Hits / Misses / Stale:</dt>
                    <dd className="font-medium">
                      {metrics.api_usage.cache_hits} / {metrics.api_usage.cache_misses} /{" "}
                      {metrics.api_usage.stale_fallbacks}
                    </dd>
                  </div>
                </dl>
              </div>
            </div>
          )}
        </div>
      </div>
    </div>
  );
};
