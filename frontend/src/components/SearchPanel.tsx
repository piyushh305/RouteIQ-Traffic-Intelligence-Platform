import React, { useEffect, useState } from "react";
import {
  AlertTriangle,
  ArrowUpDown,
  CheckCircle2,
  ChevronDown,
  ChevronUp,
  Clock,
  LocateFixed,
  MapPin,
  Navigation,
  Route as RouteIcon,
  ShieldBan,
  Sparkles,
} from "lucide-react";
import { routeiqApi } from "../services/api";
import {
  Coordinate,
  LocationSuggestion,
  RouteOption,
  RoutePreference,
} from "../types/routeiq";
import {
  CONGESTION_META,
  formatDistance,
  formatDuration,
  formatEta,
} from "../utils/formatters";

interface SearchPanelProps {
  originLabel: string;
  destinationLabel: string;
  origin: Coordinate;
  destination: Coordinate;
  preference: RoutePreference;
  avoidTolls: boolean;
  routes: RouteOption[];
  selectedRouteId: string | null;
  loading: boolean;
  error: string | null;
  geoLoading: boolean;
  geoError: string | null;
  onChangeOrigin: (label: string, coord: Coordinate) => void;
  onChangeDestination: (label: string, coord: Coordinate) => void;
  onSwap: () => void;
  onUseCurrentLocation: () => void;
  onChangePreference: (pref: RoutePreference) => void;
  onToggleAvoidTolls: () => void;
  onCalculateRoutes: () => void;
  onSelectRoute: (routeId: string) => void;
  onStartNavigation?: (routeId: string) => void;
  onCheckReroute: () => void;
  onApplyPreset: (preset: {
    originLabel: string;
    origin: Coordinate;
    destinationLabel: string;
    destination: Coordinate;
  }) => void;
}

const PRESETS = [
  {
    name: "Bengaluru MG Rd → Whitefield",
    originLabel: "MG Road Metro Station, Bengaluru",
    origin: { lat: 12.9756, lon: 77.6066 },
    destinationLabel: "ITPL Whitefield, Bengaluru",
    destination: { lat: 12.985, lon: 77.7366 },
  },
  {
    name: "Delhi CP → Cyber City Gurugram",
    originLabel: "Connaught Place, New Delhi",
    origin: { lat: 28.6315, lon: 77.2167 },
    destinationLabel: "DLF Cyber City, Gurugram",
    destination: { lat: 28.495, lon: 77.0895 },
  },
  {
    name: "Mumbai CSMT → BKC",
    originLabel: "CSMT Railway Terminus, Mumbai",
    origin: { lat: 18.9398, lon: 72.8355 },
    destinationLabel: "Bandra-Kurla Complex (BKC), Mumbai",
    destination: { lat: 19.0653, lon: 72.8673 },
  },
  {
    name: "Hyderabad HITEC → RGIA Airport",
    originLabel: "HITEC City, Hyderabad",
    origin: { lat: 17.4504, lon: 78.3812 },
    destinationLabel: "Rajiv Gandhi Intl Airport (HYD)",
    destination: { lat: 17.2403, lon: 78.4294 },
  },
];

export const SearchPanel: React.FC<SearchPanelProps> = ({
  originLabel,
  destinationLabel,
  origin,
  destination,
  preference,
  avoidTolls,
  routes,
  selectedRouteId,
  loading,
  error,
  geoLoading,
  geoError,
  onChangeOrigin,
  onChangeDestination,
  onSwap,
  onUseCurrentLocation,
  onChangePreference,
  onToggleAvoidTolls,
  onCalculateRoutes,
  onSelectRoute,
  onStartNavigation,
  onCheckReroute,
  onApplyPreset,
}) => {
  const [originInput, setOriginInput] = useState(originLabel);
  const [destInput, setDestInput] = useState(destinationLabel);
  const [originSuggs, setOriginSuggs] = useState<LocationSuggestion[]>([]);
  const [destSuggs, setDestSuggs] = useState<LocationSuggestion[]>([]);
  const [activeField, setActiveField] = useState<"origin" | "dest" | null>(null);
  const [mobileExpanded, setMobileExpanded] = useState(true);

  useEffect(() => setOriginInput(originLabel), [originLabel]);
  useEffect(() => setDestInput(destinationLabel), [destinationLabel]);

  useEffect(() => {
    if (activeField !== "origin" || originInput.trim().length < 2) {
      setOriginSuggs([]);
      return;
    }
    const timer = setTimeout(async () => {
      try {
        const res = await routeiqApi.searchLocations(originInput, 5, origin);
        setOriginSuggs(res.results);
      } catch {
        setOriginSuggs([]);
      }
    }, 240);
    return () => clearTimeout(timer);
  }, [originInput, activeField]);

  useEffect(() => {
    if (activeField !== "dest" || destInput.trim().length < 2) {
      setDestSuggs([]);
      return;
    }
    const timer = setTimeout(async () => {
      try {
        const res = await routeiqApi.searchLocations(destInput, 5, destination);
        setDestSuggs(res.results);
      } catch {
        setDestSuggs([]);
      }
    }, 240);
    return () => clearTimeout(timer);
  }, [destInput, activeField]);

  return (
    <aside
      className={`z-20 flex flex-col border-slate-200 bg-white shadow-lg dark:border-slate-800 dark:bg-slate-900 md:h-full md:w-[400px] md:shrink-0 md:border-r md:shadow-none ${
        mobileExpanded
          ? "max-h-[72vh] rounded-t-2xl border-t md:max-h-none md:rounded-none md:border-t-0"
          : "max-h-14 overflow-hidden rounded-t-2xl border-t md:max-h-none md:rounded-none md:border-t-0"
      }`}
    >
      {/* Mobile sheet handle */}
      <button
        type="button"
        onClick={() => setMobileExpanded((v) => !v)}
        className="flex w-full items-center justify-between border-b border-slate-100 px-4 py-3 text-xs font-semibold text-slate-700 dark:border-slate-800 dark:text-slate-200 md:hidden"
      >
        <span>Route Search & Alternatives ({routes.length})</span>
        {mobileExpanded ? <ChevronDown className="h-4 w-4" /> : <ChevronUp className="h-4 w-4" />}
      </button>

      <div className="flex flex-1 flex-col overflow-y-auto p-3.5 sm:p-4">
        {/* Search inputs */}
        <div className="space-y-2.5">
          <div className="relative">
            <label className="mb-1 block text-[11px] font-semibold uppercase tracking-wide text-slate-500 dark:text-slate-400">
              Origin
            </label>
            <div className="flex items-center gap-1.5">
              <div className="relative flex-1">
                <MapPin className="pointer-events-none absolute left-2.5 top-2.5 h-4 w-4 text-emerald-600" />
                <input
                  type="text"
                  value={originInput}
                  onFocus={() => setActiveField("origin")}
                  onChange={(e) => setOriginInput(e.target.value)}
                  onKeyDown={async (e) => {
                    if (e.key !== "Enter") return;
                    e.preventDefault();
                    let pick = originSuggs[0];
                    if (!pick && originInput.trim().length >= 2) {
                      try {
                        const res = await routeiqApi.searchLocations(originInput.trim(), 1, origin);
                        pick = res.results[0];
                      } catch {
                        // ignore
                      }
                    }
                    if (pick?.position) {
                      onChangeOrigin(pick.name, pick.position);
                      setOriginInput(pick.name);
                      setActiveField(null);
                    }
                  }}
                  placeholder="Enter starting location..."
                  className="w-full rounded-lg border border-slate-300 bg-white py-2 pl-8 pr-3 text-sm text-slate-900 focus:border-blue-500 focus:outline-none dark:border-slate-700 dark:bg-slate-800 dark:text-white"
                />
              </div>
              <button
                type="button"
                onClick={onUseCurrentLocation}
                disabled={geoLoading}
                title="Use my current location (requires browser permission)"
                className="inline-flex h-9 w-9 shrink-0 items-center justify-center rounded-lg border border-slate-300 bg-white text-slate-600 hover:bg-slate-50 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-300"
              >
                <LocateFixed className={`h-4 w-4 ${geoLoading ? "animate-pulse text-blue-600" : ""}`} />
              </button>
            </div>
            {originSuggs.length > 0 && activeField === "origin" && (
              <ul className="absolute left-0 right-0 top-full z-30 mt-1 max-h-52 overflow-y-auto rounded-lg border border-slate-200 bg-white py-1 shadow-lg dark:border-slate-700 dark:bg-slate-800">
                {originSuggs.map((s) => (
                  <li key={s.id}>
                    <button
                      type="button"
                      onClick={() => {
                        if (s.position) onChangeOrigin(s.name, s.position);
                        setOriginInput(s.name);
                        setActiveField(null);
                      }}
                      className="flex w-full flex-col px-3 py-1.5 text-left hover:bg-slate-50 dark:hover:bg-slate-700"
                    >
                      <span className="text-xs font-semibold text-slate-900 dark:text-white">{s.name}</span>
                      <span className="text-[11px] text-slate-500 dark:text-slate-400">{s.freeform_address}</span>
                    </button>
                  </li>
                ))}
              </ul>
            )}
          </div>

          <div className="flex justify-end">
            <button
              type="button"
              onClick={onSwap}
              className="inline-flex items-center gap-1 rounded-md px-2 py-0.5 text-[11px] font-medium text-slate-500 hover:bg-slate-100 dark:text-slate-400 dark:hover:bg-slate-800"
            >
              <ArrowUpDown className="h-3 w-3" /> Swap
            </button>
          </div>

          <div className="relative -mt-2">
            <label className="mb-1 block text-[11px] font-semibold uppercase tracking-wide text-slate-500 dark:text-slate-400">
              Destination
            </label>
            <div className="relative">
              <MapPin className="pointer-events-none absolute left-2.5 top-2.5 h-4 w-4 text-red-600" />
              <input
                type="text"
                value={destInput}
                onFocus={() => setActiveField("dest")}
                onChange={(e) => setDestInput(e.target.value)}
                onKeyDown={async (e) => {
                  if (e.key !== "Enter") return;
                  e.preventDefault();
                  let pick = destSuggs[0];
                  if (!pick && destInput.trim().length >= 2) {
                    try {
                      const res = await routeiqApi.searchLocations(destInput.trim(), 1, destination);
                      pick = res.results[0];
                    } catch {
                      // ignore
                    }
                  }
                  if (pick?.position) {
                    onChangeDestination(pick.name, pick.position);
                    setDestInput(pick.name);
                    setActiveField(null);
                  }
                }}
                placeholder="Enter destination..."
                className="w-full rounded-lg border border-slate-300 bg-white py-2 pl-8 pr-3 text-sm text-slate-900 focus:border-blue-500 focus:outline-none dark:border-slate-700 dark:bg-slate-800 dark:text-white"
              />
            </div>
            {destSuggs.length > 0 && activeField === "dest" && (
              <ul className="absolute left-0 right-0 top-full z-30 mt-1 max-h-52 overflow-y-auto rounded-lg border border-slate-200 bg-white py-1 shadow-lg dark:border-slate-700 dark:bg-slate-800">
                {destSuggs.map((s) => (
                  <li key={s.id}>
                    <button
                      type="button"
                      onClick={() => {
                        if (s.position) onChangeDestination(s.name, s.position);
                        setDestInput(s.name);
                        setActiveField(null);
                      }}
                      className="flex w-full flex-col px-3 py-1.5 text-left hover:bg-slate-50 dark:hover:bg-slate-700"
                    >
                      <span className="text-xs font-semibold text-slate-900 dark:text-white">{s.name}</span>
                      <span className="text-[11px] text-slate-500 dark:text-slate-400">{s.freeform_address}</span>
                    </button>
                  </li>
                ))}
              </ul>
            )}
          </div>

          {geoError && (
            <p className="rounded-md bg-amber-50 px-2.5 py-1.5 text-[11px] text-amber-800 dark:bg-amber-950/50 dark:text-amber-300">
              {geoError}
            </p>
          )}

          {/* Preferences */}
          <div className="grid grid-cols-4 gap-1.5 pt-1">
            {(
              [
                { id: "balanced", label: "Balanced" },
                { id: "fastest", label: "Fastest" },
                { id: "shortest", label: "Shortest" },
                { id: "least_congested", label: "Low Traffic" },
              ] as const
            ).map((opt) => (
              <button
                key={opt.id}
                type="button"
                onClick={() => onChangePreference(opt.id)}
                className={`rounded-md border px-1.5 py-1.5 text-[11px] font-medium transition ${
                  preference === opt.id
                    ? "border-blue-600 bg-blue-50 text-blue-700 dark:bg-blue-950/60 dark:text-blue-300"
                    : "border-slate-200 bg-white text-slate-600 hover:bg-slate-50 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-300"
                }`}
              >
                {opt.label}
              </button>
            ))}
          </div>

          <div className="flex items-center justify-between pt-0.5">
            <label className="inline-flex cursor-pointer items-center gap-1.5 text-xs text-slate-600 dark:text-slate-300">
              <input
                type="checkbox"
                checked={avoidTolls}
                onChange={onToggleAvoidTolls}
                className="rounded border-slate-300 text-blue-600 focus:ring-blue-500"
              />
              Avoid toll roads
            </label>
            <button
              type="button"
              onClick={onCheckReroute}
              className="text-[11px] font-medium text-blue-600 hover:underline dark:text-blue-400"
            >
              Check Dynamic Reroute
            </button>
          </div>

          <button
            type="button"
            onClick={onCalculateRoutes}
            disabled={loading}
            className="flex w-full items-center justify-center gap-2 rounded-lg bg-blue-600 px-4 py-2.5 text-sm font-semibold text-white shadow-sm transition hover:bg-blue-700 disabled:opacity-60"
          >
            <RouteIcon className="h-4 w-4" />
            {loading ? "Analyzing Traffic & Routes..." : "Find Optimal Routes"}
          </button>

          {/* Quick corridor presets */}
          <div className="pt-1">
            <div className="mb-1 text-[10px] font-semibold uppercase tracking-wide text-slate-400">
              Quick Corridor Presets
            </div>
            <div className="flex flex-wrap gap-1.5">
              {PRESETS.map((p) => (
                <button
                  key={p.name}
                  type="button"
                  onClick={() => onApplyPreset(p)}
                  className="rounded-md border border-slate-200 bg-slate-50 px-2 py-1 text-[11px] text-slate-700 hover:bg-slate-100 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-300 dark:hover:bg-slate-700"
                >
                  {p.name}
                </button>
              ))}
            </div>
          </div>
        </div>

        {error && (
          <div className="mt-3 rounded-lg border border-red-200 bg-red-50 p-2.5 text-xs text-red-800 dark:border-red-900 dark:bg-red-950/50 dark:text-red-300">
            {error}
          </div>
        )}

        {/* Route Comparison Cards */}
        <div className="mt-4 space-y-2.5">
          <div className="flex items-center justify-between">
            <h2 className="text-xs font-semibold uppercase tracking-wide text-slate-500 dark:text-slate-400">
              Route Alternatives ({routes.length})
            </h2>
          </div>

          {routes.length === 0 && !loading && (
            <div className="rounded-lg border border-dashed border-slate-300 p-4 text-center text-xs text-slate-500 dark:border-slate-700 dark:text-slate-400">
              Enter an origin and destination to compare traffic-aware routes.
            </div>
          )}

          {routes.map((route) => {
            const isSelected = route.route_id === selectedRouteId;
            const cong = CONGESTION_META[route.congestion_level] || CONGESTION_META.unknown;
            const delayMins = Math.round(route.traffic_delay_seconds / 60);

            return (
              <div
                key={route.route_id}
                role="button"
                tabIndex={0}
                onClick={() => onSelectRoute(route.route_id)}
                onKeyDown={(e) => {
                  if (e.key === "Enter" || e.key === " ") onSelectRoute(route.route_id);
                }}
                className={`cursor-pointer rounded-xl border p-3 transition ${
                  route.has_confirmed_closure
                    ? "border-red-300 bg-red-50/70 dark:border-red-800 dark:bg-red-950/30"
                    : isSelected
                      ? "border-blue-600 bg-blue-50/50 ring-1 ring-blue-600 dark:border-blue-500 dark:bg-blue-950/30"
                      : "border-slate-200 bg-white hover:border-slate-300 dark:border-slate-800 dark:bg-slate-800/60 dark:hover:border-slate-700"
                }`}
              >
                <div className="flex items-start justify-between gap-2">
                  <div>
                    <div className="flex flex-wrap items-center gap-1.5">
                      <span className="text-sm font-semibold text-slate-900 dark:text-white">
                        {route.name}
                      </span>
                      {route.is_recommended && (
                        <span className="inline-flex items-center gap-1 rounded-full bg-blue-600 px-2 py-0.5 text-[10px] font-semibold text-white">
                          <Sparkles className="h-2.5 w-2.5" /> Recommended
                        </span>
                      )}
                      {route.has_confirmed_closure && (
                        <span className="inline-flex items-center gap-1 rounded-full bg-red-700 px-2 py-0.5 text-[10px] font-semibold text-white">
                          <ShieldBan className="h-2.5 w-2.5" /> Blocked
                        </span>
                      )}
                    </div>
                  </div>
                  <div className="text-right">
                    <div className="text-base font-bold text-slate-900 dark:text-white">
                      {formatDuration(route.travel_time_seconds)}
                    </div>
                    <div className="text-[11px] text-slate-500 dark:text-slate-400">
                      {formatDistance(route.distance_meters)}
                    </div>
                  </div>
                </div>

                <div className="mt-2 flex flex-wrap items-center gap-2 text-[11px]">
                  <span className="inline-flex items-center gap-1 text-slate-600 dark:text-slate-300">
                    <Clock className="h-3 w-3" /> ETA {formatEta(route.arrival_time)}
                  </span>
                  <span className={`inline-flex items-center gap-1 rounded-md border px-1.5 py-0.5 font-medium ${cong.badgeClass}`}>
                    {route.has_confirmed_closure ? (
                      <ShieldBan className="h-3 w-3" />
                    ) : (
                      <CheckCircle2 className="h-3 w-3" />
                    )}
                    {cong.label}
                  </span>
                  {delayMins > 0 && (
                    <span className="font-medium text-orange-700 dark:text-orange-400">
                      +{delayMins} min delay
                    </span>
                  )}
                  {route.relevant_incidents.length > 0 && (
                    <span className="inline-flex items-center gap-1 font-medium text-red-700 dark:text-red-400">
                      <AlertTriangle className="h-3 w-3" /> {route.relevant_incidents.length} incident(s)
                    </span>
                  )}
                </div>

                <p className="mt-2 text-xs leading-relaxed text-slate-600 dark:text-slate-300">
                  {route.recommendation_reason}
                </p>

                {route.is_available && onStartNavigation && (
                  <div className="mt-2.5 flex items-center justify-end">
                    <button
                      type="button"
                      onClick={(e) => {
                        e.stopPropagation();
                        onSelectRoute(route.route_id);
                        onStartNavigation(route.route_id);
                      }}
                      className={`inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-xs font-semibold transition ${
                        isSelected
                          ? "bg-emerald-600 text-white shadow-sm hover:bg-emerald-700"
                          : "border border-emerald-600 text-emerald-700 hover:bg-emerald-50 dark:border-emerald-500 dark:text-emerald-400 dark:hover:bg-emerald-950/50"
                      }`}
                    >
                      <Navigation className="h-3.5 w-3.5" />
                      Start Navigation
                    </button>
                  </div>
                )}
              </div>
            );
          })}
        </div>
      </div>
    </aside>
  );
};
