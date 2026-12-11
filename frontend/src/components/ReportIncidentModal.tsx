import React, { useEffect, useState } from "react";
import { MapPin, Shield, X } from "lucide-react";
import { routeiqApi } from "../services/api";
import { Coordinate, CrowdsourcedReportItem, IncidentCategory } from "../types/routeiq";

interface ReportIncidentModalProps {
  open: boolean;
  defaultCoord: Coordinate;
  onClose: () => void;
  onEnableMapPick: () => void;
  onSubmitted: (report: CrowdsourcedReportItem, message: string) => void;
}

const CATEGORIES: Array<{ id: IncidentCategory; label: string }> = [
  { id: "accident", label: "Accident" },
  { id: "road_closure", label: "Blocked Road / Closure" },
  { id: "construction", label: "Construction" },
  { id: "weather", label: "Flooding / Weather" },
  { id: "hazard", label: "Fallen Tree / Hazard" },
];

export const ReportIncidentModal: React.FC<ReportIncidentModalProps> = ({
  open,
  defaultCoord,
  onClose,
  onEnableMapPick,
  onSubmitted,
}) => {
  const [category, setCategory] = useState<IncidentCategory>("hazard");
  const [roadName, setRoadName] = useState("");
  const [description, setDescription] = useState("");
  const [lat, setLat] = useState(defaultCoord.lat);
  const [lon, setLon] = useState(defaultCoord.lon);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    setLat(defaultCoord.lat);
    setLon(defaultCoord.lon);
  }, [defaultCoord.lat, defaultCoord.lon]);

  if (!open) return null;

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setSubmitting(true);
    setError(null);
    try {
      const res = await routeiqApi.submitUserReport({
        category,
        lat,
        lon,
        road_name: roadName || undefined,
        description: description || undefined,
      });
      onSubmitted(res.report, res.message);
      setRoadName("");
      setDescription("");
      onClose();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to submit report");
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/50 p-4">
      <div className="w-full max-w-md rounded-2xl border border-slate-200 bg-white shadow-2xl dark:border-slate-700 dark:bg-slate-900">
        <div className="flex items-center justify-between border-b border-slate-200 px-5 py-3.5 dark:border-slate-800">
          <h2 className="text-sm font-bold text-slate-900 dark:text-white">
            Report Traffic Hazard (Crowdsourced)
          </h2>
          <button
            type="button"
            onClick={onClose}
            className="rounded-md p-1 text-slate-500 hover:bg-slate-100 dark:text-slate-400"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        <form onSubmit={handleSubmit} className="space-y-3.5 p-5 text-xs">
          <div className="flex items-start gap-2 rounded-lg border border-violet-200 bg-violet-50 p-2.5 text-[11px] text-violet-900 dark:border-violet-800 dark:bg-violet-950/40 dark:text-violet-200">
            <Shield className="mt-0.5 h-4 w-4 shrink-0 text-violet-600" />
            <span>
              Reports are clearly marked <strong>Unverified User Report</strong> until corroborated. Exact GPS coordinates are rounded (~110m) to protect your privacy.
            </span>
          </div>

          <div>
            <label className="mb-1 block font-semibold text-slate-700 dark:text-slate-300">
              Incident Type
            </label>
            <select
              value={category}
              onChange={(e) => setCategory(e.target.value as IncidentCategory)}
              className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-xs text-slate-900 dark:border-slate-700 dark:bg-slate-800 dark:text-white"
            >
              {CATEGORIES.map((c) => (
                <option key={c.id} value={c.id}>
                  {c.label}
                </option>
              ))}
            </select>
          </div>

          <div>
            <div className="mb-1 flex items-center justify-between">
              <label className="font-semibold text-slate-700 dark:text-slate-300">Coordinates</label>
              <button
                type="button"
                onClick={() => {
                  onClose();
                  onEnableMapPick();
                }}
                className="inline-flex items-center gap-1 font-medium text-blue-600 hover:underline dark:text-blue-400"
              >
                <MapPin className="h-3 w-3" /> Pick on Map
              </button>
            </div>
            <div className="grid grid-cols-2 gap-2">
              <input
                type="number"
                step="0.0001"
                value={lat}
                onChange={(e) => setLat(Number(e.target.value))}
                className="rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-xs dark:border-slate-700 dark:bg-slate-800"
              />
              <input
                type="number"
                step="0.0001"
                value={lon}
                onChange={(e) => setLon(Number(e.target.value))}
                className="rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-xs dark:border-slate-700 dark:bg-slate-800"
              />
            </div>
          </div>

          <div>
            <label className="mb-1 block font-semibold text-slate-700 dark:text-slate-300">
              Road / Street Name (Optional)
            </label>
            <input
              type="text"
              value={roadName}
              onChange={(e) => setRoadName(e.target.value)}
              placeholder="e.g., Outer Ring Road / Silk Board / NH-48"
              className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-xs dark:border-slate-700 dark:bg-slate-800"
            />
          </div>

          <div>
            <label className="mb-1 block font-semibold text-slate-700 dark:text-slate-300">
              Description (Optional)
            </label>
            <textarea
              rows={2}
              value={description}
              onChange={(e) => setDescription(e.target.value)}
              placeholder="Briefly describe the obstruction or hazard..."
              className="w-full rounded-lg border border-slate-300 bg-white p-2.5 text-xs dark:border-slate-700 dark:bg-slate-800"
            />
          </div>

          {error && <p className="text-xs text-red-600">{error}</p>}

          <div className="flex justify-end gap-2 pt-1">
            <button
              type="button"
              onClick={onClose}
              className="rounded-lg border border-slate-300 px-3.5 py-2 font-medium text-slate-700 hover:bg-slate-50 dark:border-slate-700 dark:text-slate-300"
            >
              Cancel
            </button>
            <button
              type="submit"
              disabled={submitting}
              className="rounded-lg bg-violet-600 px-4 py-2 font-semibold text-white hover:bg-violet-700 disabled:opacity-50"
            >
              {submitting ? "Submitting..." : "Submit Report"}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
};
