import { CongestionLevel, Coordinate, DataProvenance, IncidentCategory } from "../types/routeiq";

export function haversineMeters(a: Coordinate, b: Coordinate): number {
  const R = 6371000;
  const toRad = (deg: number) => (deg * Math.PI) / 180;
  const dLat = toRad(b.lat - a.lat);
  const dLon = toRad(b.lon - a.lon);
  const lat1 = toRad(a.lat);
  const lat2 = toRad(b.lat);
  const sinDLat = Math.sin(dLat / 2);
  const sinDLon = Math.sin(dLon / 2);
  const h = sinDLat * sinDLat + Math.cos(lat1) * Math.cos(lat2) * sinDLon * sinDLon;
  return 2 * R * Math.asin(Math.min(1, Math.sqrt(h)));
}

export function bearingDegrees(a: Coordinate, b: Coordinate): number {
  const toRad = (deg: number) => (deg * Math.PI) / 180;
  const toDeg = (rad: number) => (rad * 180) / Math.PI;
  const lat1 = toRad(a.lat);
  const lat2 = toRad(b.lat);
  const dLon = toRad(b.lon - a.lon);
  const y = Math.sin(dLon) * Math.cos(lat2);
  const x = Math.cos(lat1) * Math.sin(lat2) - Math.sin(lat1) * Math.cos(lat2) * Math.cos(dLon);
  return (toDeg(Math.atan2(y, x)) + 360) % 360;
}

export function formatDuration(seconds: number): string {
  const mins = Math.max(1, Math.round(seconds / 60));
  if (mins < 60) return `${mins} min`;
  const hrs = Math.floor(mins / 60);
  const rem = mins % 60;
  return rem > 0 ? `${hrs} hr ${rem} min` : `${hrs} hr`;
}

export function formatDistance(meters: number): string {
  if (meters < 1000) return `${meters} m`;
  return `${(meters / 1000).toFixed(1)} km`;
}

export function formatEta(isoString: string): string {
  const dt = new Date(isoString);
  if (Number.isNaN(dt.getTime())) return "--:--";
  return dt.toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" });
}

export function formatRefreshTime(isoString?: string | null): string {
  if (!isoString) return "Not yet refreshed";
  const dt = new Date(isoString);
  if (Number.isNaN(dt.getTime())) return "Unknown";
  return dt.toLocaleTimeString([], { hour: "2-digit", minute: "2-digit", second: "2-digit" });
}

export const CONGESTION_META: Record<
  CongestionLevel,
  { label: string; colorHex: string; badgeClass: string; textClass: string }
> = {
  clear: {
    label: "Clear",
    colorHex: "#16a34a",
    badgeClass: "bg-emerald-50 text-emerald-800 border-emerald-200 dark:bg-emerald-950/60 dark:text-emerald-300 dark:border-emerald-800",
    textClass: "text-emerald-700 dark:text-emerald-400",
  },
  moderate: {
    label: "Moderate",
    colorHex: "#eab308",
    badgeClass: "bg-amber-50 text-amber-800 border-amber-200 dark:bg-amber-950/60 dark:text-amber-300 dark:border-amber-800",
    textClass: "text-amber-700 dark:text-amber-400",
  },
  heavy: {
    label: "Heavy",
    colorHex: "#f97316",
    badgeClass: "bg-orange-50 text-orange-800 border-orange-200 dark:bg-orange-950/60 dark:text-orange-300 dark:border-orange-800",
    textClass: "text-orange-700 dark:text-orange-400",
  },
  severe: {
    label: "Severe",
    colorHex: "#dc2626",
    badgeClass: "bg-red-50 text-red-800 border-red-200 dark:bg-red-950/60 dark:text-red-300 dark:border-red-800",
    textClass: "text-red-700 dark:text-red-400",
  },
  closed: {
    label: "Road Closed",
    colorHex: "#991b1b",
    badgeClass: "bg-red-100 text-red-900 border-red-300 dark:bg-red-950 dark:text-red-200 dark:border-red-700",
    textClass: "text-red-800 dark:text-red-300",
  },
  unknown: {
    label: "Unavailable",
    colorHex: "#64748b",
    badgeClass: "bg-slate-100 text-slate-700 border-slate-200 dark:bg-slate-800 dark:text-slate-300 dark:border-slate-700",
    textClass: "text-slate-600 dark:text-slate-400",
  },
};

export function provenanceBadge(provenance: DataProvenance): { label: string; className: string } {
  switch (provenance) {
    case "live_verified":
      return {
        label: "Live Verified",
        className: "bg-emerald-50 text-emerald-700 border-emerald-200 dark:bg-emerald-950/60 dark:text-emerald-300 dark:border-emerald-800",
      };
    case "demo_simulated":
      return {
        label: "Simulated Data",
        className: "bg-amber-50 text-amber-800 border-amber-200 dark:bg-amber-950/60 dark:text-amber-300 dark:border-amber-800",
      };
    case "cached_stale":
      return {
        label: "Stale Cache",
        className: "bg-orange-50 text-orange-800 border-orange-200 dark:bg-orange-950/60 dark:text-orange-300 dark:border-orange-800",
      };
    case "user_unverified":
      return {
        label: "Unverified User Report",
        className: "bg-violet-50 text-violet-800 border-violet-200 dark:bg-violet-950/60 dark:text-violet-300 dark:border-violet-800",
      };
    case "suspected_anomaly":
      return {
        label: "Suspected Disruption",
        className: "bg-rose-50 text-rose-800 border-rose-200 dark:bg-rose-950/60 dark:text-rose-300 dark:border-rose-800",
      };
    case "ml_predicted":
      return {
        label: "ML Predicted",
        className: "bg-sky-50 text-sky-800 border-sky-200 dark:bg-sky-950/60 dark:text-sky-300 dark:border-sky-800",
      };
  }
}

export function formatCategory(cat: IncidentCategory): string {
  return cat
    .split("_")
    .map((w) => w.charAt(0).toUpperCase() + w.slice(1))
    .join(" ");
}
