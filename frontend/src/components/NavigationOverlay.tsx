import React, { useState } from "react";
import {
  ArrowUp,
  CornerUpLeft,
  CornerUpRight,
  Crosshair,
  Flag,
  List,
  Navigation,
  Pause,
  Play,
  RotateCw,
  Volume2,
  VolumeX,
  X,
} from "lucide-react";
import { Coordinate, RouteInstruction, RouteOption } from "../types/routeiq";
import {
  formatDistance,
  formatDuration,
  formatEta,
  haversineMeters,
} from "../utils/formatters";

interface NavigationOverlayProps {
  route: RouteOption;
  currentPosition: Coordinate;
  currentStepIndex: number;
  simulating: boolean;
  voiceEnabled: boolean;
  followCamera: boolean;
  speedKmh: number | null;
  gpsTracking: boolean;
  onToggleSimulating: () => void;
  onToggleVoice: () => void;
  onRecenterFollow: () => void;
  onJumpToStep: (stepIndex: number) => void;
  onExit: () => void;
}

function ManeuverIcon({ maneuver, className }: { maneuver: string; className?: string }) {
  const m = maneuver.toUpperCase();
  if (m.includes("ARRIVE")) return <Flag className={className} />;
  if (m.includes("DEPART")) return <Navigation className={className} />;
  if (m.includes("ROUNDABOUT")) return <RotateCw className={className} />;
  if (m.includes("LEFT")) return <CornerUpLeft className={className} />;
  if (m.includes("RIGHT")) return <CornerUpRight className={className} />;
  return <ArrowUp className={className} />;
}

export const NavigationOverlay: React.FC<NavigationOverlayProps> = ({
  route,
  currentPosition,
  currentStepIndex,
  simulating,
  voiceEnabled,
  followCamera,
  speedKmh,
  gpsTracking,
  onToggleSimulating,
  onToggleVoice,
  onRecenterFollow,
  onJumpToStep,
  onExit,
}) => {
  const [stepsOpen, setStepsOpen] = useState(false);

  const instructions: RouteInstruction[] =
    route.instructions && route.instructions.length > 0
      ? route.instructions
      : [
          {
            index: 0,
            maneuver: "DEPART",
            message: `Follow ${route.name} toward destination`,
            street: route.name,
            route_offset_meters: 0,
            travel_time_seconds: 0,
            point: route.coordinates[0] || currentPosition,
          },
          {
            index: 1,
            maneuver: "ARRIVE",
            message: "Arrive at your destination",
            street: null,
            route_offset_meters: route.distance_meters,
            travel_time_seconds: route.travel_time_seconds,
            point: route.coordinates[route.coordinates.length - 1] || currentPosition,
          },
        ];

  const safeIdx = Math.min(Math.max(0, currentStepIndex), instructions.length - 1);
  const activeStep = instructions[safeIdx];
  const nextStep = safeIdx + 1 < instructions.length ? instructions[safeIdx + 1] : null;

  // Distance to upcoming maneuver point (use nextStep if currently at DEPART step 0)
  const targetStep = safeIdx === 0 && nextStep ? nextStep : activeStep;
  const distToManeuverM = Math.max(
    0,
    Math.round(haversineMeters(currentPosition, targetStep.point))
  );

  // Remaining route distance & ETA proportion
  const completedOffsetM = activeStep.route_offset_meters;
  const remainingMeters = Math.max(
    0,
    route.distance_meters - completedOffsetM
  );
  const progressRatio =
    route.distance_meters > 0
      ? Math.min(1, Math.max(0, remainingMeters / route.distance_meters))
      : 0;
  const remainingSeconds = Math.max(
    60,
    Math.round(route.travel_time_seconds * progressRatio)
  );
  const liveEtaIso = new Date(Date.now() + remainingSeconds * 1000).toISOString();

  return (
    <>
      {/* Top Google Maps-style Turn Banner */}
      <div className="pointer-events-none absolute left-3 right-3 top-3 z-30 flex flex-col items-center">
        <div className="pointer-events-auto w-full max-w-xl overflow-hidden rounded-2xl bg-emerald-700 text-white shadow-xl ring-1 ring-emerald-900/20">
          <div className="flex items-center gap-3.5 px-4 py-3.5">
            <div className="flex h-12 w-12 shrink-0 items-center justify-center rounded-xl bg-emerald-800/80">
              <ManeuverIcon maneuver={targetStep.maneuver} className="h-7 w-7 text-white" />
            </div>
            <div className="min-w-0 flex-1">
              <div className="text-lg font-extrabold leading-tight tracking-tight">
                {distToManeuverM > 0 ? formatDistance(distToManeuverM) : "Now"}
              </div>
              <div className="truncate text-sm font-semibold text-emerald-50">
                {targetStep.message}
              </div>
              {targetStep.street && (
                <div className="truncate text-xs text-emerald-200">{targetStep.street}</div>
              )}
            </div>
            <div className="flex shrink-0 items-center gap-1.5">
              <button
                type="button"
                onClick={onToggleVoice}
                title={voiceEnabled ? "Mute voice guidance" : "Enable voice guidance"}
                className="flex h-9 w-9 items-center justify-center rounded-lg bg-emerald-800/70 text-white transition hover:bg-emerald-800"
              >
                {voiceEnabled ? <Volume2 className="h-4 w-4" /> : <VolumeX className="h-4 w-4" />}
              </button>
              <button
                type="button"
                onClick={() => setStepsOpen((v) => !v)}
                title="Show all turn-by-turn steps"
                className={`flex h-9 w-9 items-center justify-center rounded-lg transition ${
                  stepsOpen
                    ? "bg-white text-emerald-800"
                    : "bg-emerald-800/70 text-white hover:bg-emerald-800"
                }`}
              >
                <List className="h-4 w-4" />
              </button>
            </div>
          </div>

          {nextStep && safeIdx > 0 && (
            <div className="flex items-center gap-2 border-t border-emerald-600/60 bg-emerald-800/70 px-4 py-1.5 text-xs text-emerald-100">
              <span className="font-semibold uppercase tracking-wide text-emerald-200">Then</span>
              <ManeuverIcon maneuver={nextStep.maneuver} className="h-3.5 w-3.5 shrink-0" />
              <span className="truncate">{nextStep.message}</span>
            </div>
          )}
        </div>

        {/* Expandable Turn-by-Turn Steps List */}
        {stepsOpen && (
          <div className="pointer-events-auto mt-2 max-h-64 w-full max-w-xl overflow-y-auto rounded-xl border border-slate-200 bg-white shadow-xl dark:border-slate-700 dark:bg-slate-900">
            <div className="sticky top-0 flex items-center justify-between border-b border-slate-200 bg-slate-50 px-4 py-2 text-xs font-bold text-slate-700 dark:border-slate-800 dark:bg-slate-800 dark:text-slate-200">
              <span>Turn-by-Turn Directions ({instructions.length} steps)</span>
              <button
                type="button"
                onClick={() => setStepsOpen(false)}
                className="rounded p-0.5 text-slate-500 hover:bg-slate-200 dark:hover:bg-slate-700"
              >
                <X className="h-3.5 w-3.5" />
              </button>
            </div>
            <ul className="divide-y divide-slate-100 dark:divide-slate-800">
              {instructions.map((step, i) => {
                const isCurrent = i === safeIdx;
                return (
                  <li key={`${step.index}-${i}`}>
                    <button
                      type="button"
                      onClick={() => {
                        onJumpToStep(i);
                        setStepsOpen(false);
                      }}
                      className={`flex w-full items-center gap-3 px-4 py-2.5 text-left text-xs transition ${
                        isCurrent
                          ? "bg-emerald-50 text-emerald-900 dark:bg-emerald-950/40 dark:text-emerald-200"
                          : "hover:bg-slate-50 dark:hover:bg-slate-800/60"
                      }`}
                    >
                      <div
                        className={`flex h-7 w-7 shrink-0 items-center justify-center rounded-lg ${
                          isCurrent
                            ? "bg-emerald-600 text-white"
                            : "bg-slate-100 text-slate-700 dark:bg-slate-800 dark:text-slate-300"
                        }`}
                      >
                        <ManeuverIcon maneuver={step.maneuver} className="h-4 w-4" />
                      </div>
                      <div className="min-w-0 flex-1">
                        <div className="font-semibold text-slate-900 dark:text-white">
                          {step.message}
                        </div>
                        <div className="text-[11px] text-slate-500 dark:text-slate-400">
                          At {formatDistance(step.route_offset_meters)}
                          {step.street ? ` · ${step.street}` : ""}
                        </div>
                      </div>
                    </button>
                  </li>
                );
              })}
            </ul>
          </div>
        )}
      </div>

      {/* Bottom Google Maps-style Navigation Control Bar */}
      <div className="pointer-events-none absolute bottom-4 left-3 right-3 z-30 flex justify-center">
        <div className="pointer-events-auto flex w-full max-w-xl flex-wrap items-center justify-between gap-2 rounded-2xl border border-slate-200 bg-white px-4 py-3 shadow-xl dark:border-slate-700 dark:bg-slate-900">
          <div className="flex items-center gap-3">
            <div>
              <div className="text-lg font-extrabold leading-none text-emerald-700 dark:text-emerald-400">
                {formatDuration(remainingSeconds)}
              </div>
              <div className="mt-1 flex items-center gap-2 text-xs text-slate-600 dark:text-slate-300">
                <span>{formatDistance(remainingMeters)}</span>
                <span>·</span>
                <span>ETA {formatEta(liveEtaIso)}</span>
                {speedKmh !== null && (
                  <>
                    <span>·</span>
                    <span className="font-semibold text-slate-800 dark:text-slate-200">
                      {Math.round(speedKmh)} km/h
                    </span>
                  </>
                )}
              </div>
            </div>
          </div>

          <div className="flex items-center gap-1.5">
            <span
              className={`hidden rounded-full px-2 py-0.5 text-[10px] font-semibold sm:inline-block ${
                simulating
                  ? "bg-blue-50 text-blue-700 dark:bg-blue-950/60 dark:text-blue-300"
                  : gpsTracking
                    ? "bg-emerald-50 text-emerald-700 dark:bg-emerald-950/60 dark:text-emerald-300"
                    : "bg-slate-100 text-slate-600 dark:bg-slate-800 dark:text-slate-300"
              }`}
            >
              {simulating ? "Preview Drive" : gpsTracking ? "Live GPS" : "Standby"}
            </span>

            <button
              type="button"
              onClick={onToggleSimulating}
              title={simulating ? "Pause drive simulation" : "Simulate drive along route"}
              className={`inline-flex items-center gap-1 rounded-xl px-3 py-2 text-xs font-semibold transition ${
                simulating
                  ? "bg-amber-100 text-amber-900 hover:bg-amber-200 dark:bg-amber-950 dark:text-amber-200"
                  : "bg-blue-600 text-white hover:bg-blue-700"
              }`}
            >
              {simulating ? <Pause className="h-3.5 w-3.5" /> : <Play className="h-3.5 w-3.5" />}
              <span>{simulating ? "Pause" : "Simulate"}</span>
            </button>

            <button
              type="button"
              onClick={onRecenterFollow}
              title="Re-center camera on vehicle"
              className={`flex h-9 w-9 items-center justify-center rounded-xl border transition ${
                followCamera
                  ? "border-blue-500 bg-blue-50 text-blue-700 dark:bg-blue-950/50 dark:text-blue-300"
                  : "border-slate-200 bg-white text-slate-700 hover:bg-slate-50 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200"
              }`}
            >
              <Crosshair className="h-4 w-4" />
            </button>

            <button
              type="button"
              onClick={onExit}
              className="inline-flex items-center gap-1 rounded-xl bg-red-600 px-3.5 py-2 text-xs font-bold text-white shadow-sm transition hover:bg-red-700"
            >
              <X className="h-3.5 w-3.5" />
              Exit
            </button>
          </div>
        </div>
      </div>
    </>
  );
};
