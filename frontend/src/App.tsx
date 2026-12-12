import React, { useCallback, useEffect, useRef, useState } from "react";
import { IncidentDrawer } from "./components/IncidentDrawer";
import { MapView } from "./components/MapView";
import { NavigationOverlay } from "./components/NavigationOverlay";
import { AppNotification, NotificationToast } from "./components/NotificationToast";
import { PredictionAnalyticsModal } from "./components/PredictionAnalyticsModal";
import { ReportIncidentModal } from "./components/ReportIncidentModal";
import { SearchPanel } from "./components/SearchPanel";
import { TopBar } from "./components/TopBar";
import { useGeolocation } from "./hooks/useGeolocation";
import { useRouteLive } from "./hooks/useRouteLive";
import { useTheme } from "./hooks/useTheme";
import { routeiqApi } from "./services/api";
import { bearingDegrees, haversineMeters } from "./utils/formatters";
import {
  AnomalyAlert,
  Coordinate,
  CrowdsourcedReportItem,
  ProvenanceMetadata,
  RouteOption,
  RoutePreference,
  TrafficFlowSegment,
  TrafficIncidentItem,
} from "./types/routeiq";

const DEFAULT_ORIGIN: Coordinate = { lat: 12.9756, lon: 77.6066 };
const DEFAULT_DEST: Coordinate = { lat: 12.985, lon: 77.7366 };

export function App() {
  const { dark, toggleTheme } = useTheme();
  const geo = useGeolocation();

  const [originLabel, setOriginLabel] = useState("MG Road Metro Station, Bengaluru");
  const [origin, setOrigin] = useState<Coordinate>(DEFAULT_ORIGIN);
  const [destinationLabel, setDestinationLabel] = useState("ITPL Whitefield, Bengaluru");
  const [destination, setDestination] = useState<Coordinate>(DEFAULT_DEST);
  const [preference, setPreference] = useState<RoutePreference>("balanced");
  const [avoidTolls, setAvoidTolls] = useState(false);

  const [routes, setRoutes] = useState<RouteOption[]>([]);
  const [selectedRouteId, setSelectedRouteId] = useState<string | null>(null);
  const [flowSegments, setFlowSegments] = useState<TrafficFlowSegment[]>([]);
  const [incidents, setIncidents] = useState<TrafficIncidentItem[]>([]);
  const [anomalies, setAnomalies] = useState<AnomalyAlert[]>([]);
  const [userReports, setUserReports] = useState<CrowdsourcedReportItem[]>([]);
  const [metadata, setMetadata] = useState<ProvenanceMetadata | null>(null);

  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [showTrafficLayer, setShowTrafficLayer] = useState(true);
  const [incidentsOpen, setIncidentsOpen] = useState(false);
  const [analyticsOpen, setAnalyticsOpen] = useState(false);
  const [reportOpen, setReportOpen] = useState(false);
  const [pickReportMode, setPickReportMode] = useState(false);
  const [reportCoord, setReportCoord] = useState<Coordinate>(DEFAULT_ORIGIN);
  const [notification, setNotification] = useState<AppNotification | null>(null);
  const [lastRerouteAt, setLastRerouteAt] = useState<string | null>(null);

  // Turn-by-turn navigation state
  const [navigationActive, setNavigationActive] = useState(false);
  const [navStepIndex, setNavStepIndex] = useState(0);
  const navCoordIndexRef = useRef(0);
  const [navPosition, setNavPosition] = useState<Coordinate | null>(null);
  const [navHeading, setNavHeading] = useState(0);
  const [simulatingDrive, setSimulatingDrive] = useState(false);
  const [followCamera, setFollowCamera] = useState(true);
  const [voiceEnabled, setVoiceEnabled] = useState(false);
  const [navSpeedKmh, setNavSpeedKmh] = useState<number | null>(null);
  const [gpsTracking, setGpsTracking] = useState(false);
  const watchIdRef = useRef<number | null>(null);
  const lastSpokenStepRef = useRef<number>(-1);

  const fetchAllCorridorData = useCallback(
    async (
      orig: Coordinate,
      origLbl: string,
      dest: Coordinate,
      destLbl: string,
      pref: RoutePreference,
      noTolls: boolean
    ) => {
      setLoading(true);
      setError(null);
      try {
        const routeRes = await routeiqApi.calculateRoutes({
          origin: orig,
          destination: dest,
          origin_label: origLbl,
          destination_label: destLbl,
          preference: pref,
          max_alternatives: 3,
          avoid_tolls: noTolls,
        });
        setRoutes(routeRes.routes);
        setSelectedRouteId(routeRes.recommended_route_id || routeRes.routes[0]?.route_id || null);
        setIncidents(routeRes.incidents_in_corridor);
        setMetadata(routeRes.metadata);

        const allPts = routeRes.routes.flatMap((r) => r.coordinates);
        const lats = allPts.length ? allPts.map((p) => p.lat) : [orig.lat, dest.lat];
        const lons = allPts.length ? allPts.map((p) => p.lon) : [orig.lon, dest.lon];
        const minLat = Math.min(...lats) - 0.03;
        const maxLat = Math.max(...lats) + 0.03;
        const minLon = Math.min(...lons) - 0.03;
        const maxLon = Math.max(...lons) + 0.03;
        const midLat = (minLat + maxLat) / 2;
        const midLon = (minLon + maxLon) / 2;
        const bbox = {
          min_lon: Math.max(minLon, midLon - 0.35),
          min_lat: Math.max(minLat, midLat - 0.35),
          max_lon: Math.min(maxLon, midLon + 0.35),
          max_lat: Math.min(maxLat, midLat + 0.35),
        };

        const samplePts = routeRes.routes[0]?.coordinates?.slice(0, 6).filter((_, i) => i % 2 === 0) || [orig, dest];
        const [flowRes, anomRes, reportRes] = await Promise.all([
          routeiqApi.getTrafficFlow(samplePts),
          routeiqApi.getTrafficAnomalies(bbox),
          routeiqApi.getUserReports(),
        ]);
        setFlowSegments(flowRes.segments);
        setAnomalies(anomRes.anomalies);
        setUserReports(reportRes.reports);

        const closedCount = routeRes.routes.filter((r) => r.has_confirmed_closure).length;
        if (closedCount > 0 && routeRes.recommended_route_id) {
          const rec = routeRes.routes.find((r) => r.route_id === routeRes.recommended_route_id);
          setNotification({
            id: `closure-${Date.now()}`,
            tone: "warning",
            title: "Confirmed Road Closure Avoided",
            message: rec?.recommendation_reason || "RouteIQ automatically selected a clear detour.",
          });
        }
      } catch (err) {
        setError(err instanceof Error ? err.message : "Unable to load route & traffic data.");
      } finally {
        setLoading(false);
      }
    },
    []
  );

  useEffect(() => {
    fetchAllCorridorData(origin, originLabel, destination, destinationLabel, preference, avoidTolls);
  }, []);

  const selectedRoute = routes.find((r) => r.route_id === selectedRouteId) || routes[0] || null;

  const { wsConnected } = useRouteLive({
    enabled: routes.length > 0,
    origin,
    destination,
    preference,
    activeRouteId: selectedRoute?.route_id,
    activeTravelTimeSeconds: selectedRoute?.travel_time_seconds,
    onTrafficUpdate: (payload) => {
      setIncidents(payload.incidents);
      if (payload.metadata) setMetadata(payload.metadata);
      if (payload.reroute?.should_reroute && payload.reroute.new_recommended_route) {
        const nextRoute = payload.reroute.new_recommended_route;
        setNotification({
          id: `reroute-${Date.now()}`,
          tone: "reroute",
          title: "Dynamic Reroute Recommended",
          message: payload.reroute.trigger_reason || "A faster clear corridor is available.",
          actionLabel: `Switch to ${nextRoute.name}`,
          onAction: () => {
            setSelectedRouteId(nextRoute.route_id);
            setLastRerouteAt(new Date().toISOString());
            setNotification(null);
          },
        });
      }
    },
    onNewReport: (rep) => {
      setUserReports((prev) => {
        const idx = prev.findIndex((p) => p.id === rep.id);
        if (idx >= 0) {
          const copy = [...prev];
          copy[idx] = rep;
          return copy;
        }
        return [rep, ...prev];
      });
    },
  });

  const handleUseCurrentLocation = async () => {
    const coord = await geo.requestLocation();
    if (!coord) return;
    try {
      const rgeo = await routeiqApi.reverseGeocode(coord);
      const label = rgeo.result?.name || `Current Location (${coord.lat.toFixed(4)}, ${coord.lon.toFixed(4)})`;
      setOrigin(coord);
      setOriginLabel(label);
      fetchAllCorridorData(coord, label, destination, destinationLabel, preference, avoidTolls);
    } catch {
      const label = `Current Location (${coord.lat.toFixed(4)}, ${coord.lon.toFixed(4)})`;
      setOrigin(coord);
      setOriginLabel(label);
    }
  };

  const handleCheckReroute = async () => {
    if (!selectedRoute) return;
    try {
      const decision = await routeiqApi.checkReroute({
        current_route_id: selectedRoute.route_id,
        current_travel_time_seconds: selectedRoute.travel_time_seconds,
        origin,
        destination,
        preference,
        user_position: geo.position || undefined,
        last_reroute_at: lastRerouteAt,
      });
      if (decision.should_reroute && decision.new_recommended_route) {
        const nextRoute = decision.new_recommended_route;
        setNotification({
          id: `manual-reroute-${Date.now()}`,
          tone: "reroute",
          title: "Better Route Available",
          message: decision.trigger_reason || "Switching route saves travel time.",
          actionLabel: `Switch to ${nextRoute.name}`,
          onAction: () => {
            setSelectedRouteId(nextRoute.route_id);
            setLastRerouteAt(new Date().toISOString());
            setNotification(null);
          },
        });
      } else {
        setNotification({
          id: `reroute-ok-${Date.now()}`,
          tone: "info",
          title: decision.cooldown_active ? "Reroute Cooldown Active" : "Active Route Optimal",
          message: decision.trigger_reason || "No reroute needed at this time.",
        });
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to evaluate reroute");
    }
  };

  const avgCurrSpeed = flowSegments.length
    ? Math.round(
        flowSegments.reduce((acc, s) => acc + (s.current_speed_kmh ?? 45), 0) / flowSegments.length
      )
    : 46;

  const speakInstruction = useCallback(
    (text: string) => {
      if (!voiceEnabled || typeof window === "undefined" || !("speechSynthesis" in window)) return;
      try {
        window.speechSynthesis.cancel();
        const utter = new SpeechSynthesisUtterance(text);
        utter.lang = "en-IN";
        utter.rate = 1.0;
        window.speechSynthesis.speak(utter);
      } catch {
        // ignore speech synthesis failures
      }
    },
    [voiceEnabled]
  );

  const stopNavigation = useCallback(() => {
    setNavigationActive(false);
    setSimulatingDrive(false);
    setGpsTracking(false);
    setNavSpeedKmh(null);
    lastSpokenStepRef.current = -1;
    if (watchIdRef.current !== null && navigator.geolocation) {
      navigator.geolocation.clearWatch(watchIdRef.current);
      watchIdRef.current = null;
    }
    if (typeof window !== "undefined" && "speechSynthesis" in window) {
      try {
        window.speechSynthesis.cancel();
      } catch {
        // ignore
      }
    }
  }, []);

  const startNavigation = useCallback(
    (routeId: string) => {
      const target = routes.find((r) => r.route_id === routeId);
      if (!target || target.coordinates.length === 0) return;
      setSelectedRouteId(routeId);
      setNavigationActive(true);
      setSimulatingDrive(false);
      setFollowCamera(true);
      setNavStepIndex(0);
      navCoordIndexRef.current = 0;
      const startPt = target.coordinates[0];
      const nextPt = target.coordinates[1] || startPt;
      setNavPosition(startPt);
      setNavHeading(bearingDegrees(startPt, nextPt));
      lastSpokenStepRef.current = 0;

      const firstMsg = target.instructions?.[0]?.message || `Starting navigation on ${target.name}`;
      speakInstruction(firstMsg);

      if (navigator.geolocation) {
        if (watchIdRef.current !== null) {
          navigator.geolocation.clearWatch(watchIdRef.current);
        }
        watchIdRef.current = navigator.geolocation.watchPosition(
          (pos) => {
            setGpsTracking(true);
            setSimulatingDrive(false);
            const nextCoord: Coordinate = {
              lat: Number(pos.coords.latitude.toFixed(6)),
              lon: Number(pos.coords.longitude.toFixed(6)),
            };
            setNavPosition((prev) => {
              if (prev) setNavHeading(pos.coords.heading ?? bearingDegrees(prev, nextCoord));
              return nextCoord;
            });
            setNavSpeedKmh(
              pos.coords.speed !== null && pos.coords.speed >= 0
                ? Number((pos.coords.speed * 3.6).toFixed(0))
                : null
            );
          },
          () => {
            setGpsTracking(false);
          },
          { enableHighAccuracy: true, maximumAge: 3000, timeout: 10000 }
        );
      }
    },
    [routes, speakInstruction]
  );

  // Advance preview drive simulation smoothly along selected route coordinates
  useEffect(() => {
    if (!navigationActive || !simulatingDrive || !selectedRoute) return;
    const coords = selectedRoute.coordinates;
    if (coords.length < 2) return;

    const timer = window.setInterval(() => {
      const prevIdx = navCoordIndexRef.current;
      const stepStride = Math.max(1, Math.floor(coords.length / 80));
      const nextIdx = prevIdx + stepStride;
      if (nextIdx >= coords.length - 1) {
        navCoordIndexRef.current = coords.length - 1;
        setSimulatingDrive(false);
        setNavPosition(coords[coords.length - 1]);
        if (selectedRoute.instructions && selectedRoute.instructions.length > 0) {
          const lastStep = selectedRoute.instructions.length - 1;
          setNavStepIndex(lastStep);
          if (lastSpokenStepRef.current !== lastStep) {
            lastSpokenStepRef.current = lastStep;
            speakInstruction(selectedRoute.instructions[lastStep].message);
          }
        }
        return;
      }
      const curPt = coords[prevIdx];
      const nextPt = coords[nextIdx];
      navCoordIndexRef.current = nextIdx;
      setNavPosition(nextPt);
      setNavHeading(bearingDegrees(curPt, nextPt));
      setNavSpeedKmh(44);
    }, 600);

    return () => window.clearInterval(timer);
  }, [navigationActive, simulatingDrive, selectedRoute, speakInstruction]);

  // Update active turn step based on closest upcoming instruction along route
  useEffect(() => {
    if (!navigationActive || !navPosition || !selectedRoute?.instructions?.length) return;
    const insts = selectedRoute.instructions;
    const curStep = insts[navStepIndex];
    const nextStep = insts[navStepIndex + 1];
    if (nextStep && haversineMeters(navPosition, nextStep.point) < 90) {
      const nextIdx = navStepIndex + 1;
      setNavStepIndex(nextIdx);
      if (lastSpokenStepRef.current !== nextIdx) {
        lastSpokenStepRef.current = nextIdx;
        speakInstruction(nextStep.message);
      }
    } else if (curStep && navStepIndex === 0 && haversineMeters(navPosition, curStep.point) > 120 && nextStep) {
      setNavStepIndex(1);
      if (lastSpokenStepRef.current !== 1) {
        lastSpokenStepRef.current = 1;
        speakInstruction(nextStep.message);
      }
    }
  }, [navigationActive, navPosition, selectedRoute, navStepIndex, speakInstruction]);

  // Cleanup geolocation watch on unmount
  useEffect(() => {
    return () => {
      if (watchIdRef.current !== null && navigator.geolocation) {
        navigator.geolocation.clearWatch(watchIdRef.current);
      }
    };
  }, []);

  return (
    <div className="flex h-screen w-screen flex-col overflow-hidden bg-slate-50 text-slate-900 dark:bg-slate-950 dark:text-slate-100">
      <TopBar
        metadata={metadata}
        wsConnected={wsConnected}
        loading={loading}
        dark={dark}
        incidentsCount={incidents.length + anomalies.length + userReports.length}
        onToggleTheme={toggleTheme}
        onRefresh={() =>
          fetchAllCorridorData(origin, originLabel, destination, destinationLabel, preference, avoidTolls)
        }
        onOpenAnalytics={() => setAnalyticsOpen(true)}
        onOpenReportModal={() => {
          setReportCoord(selectedRoute?.coordinates[Math.floor((selectedRoute?.coordinates.length || 1) / 2)] || origin);
          setReportOpen(true);
        }}
        onToggleIncidents={() => setIncidentsOpen((v) => !v)}
      />

      <main className="relative flex flex-1 flex-col-reverse overflow-hidden md:flex-row">
        {!navigationActive && (
          <SearchPanel
            originLabel={originLabel}
            destinationLabel={destinationLabel}
            origin={origin}
            destination={destination}
            preference={preference}
            avoidTolls={avoidTolls}
            routes={routes}
            selectedRouteId={selectedRouteId}
            loading={loading}
            error={error}
            geoLoading={geo.loading}
            geoError={geo.error}
            onChangeOrigin={(lbl, coord) => {
              setOriginLabel(lbl);
              setOrigin(coord);
              fetchAllCorridorData(coord, lbl, destination, destinationLabel, preference, avoidTolls);
            }}
            onChangeDestination={(lbl, coord) => {
              setDestinationLabel(lbl);
              setDestination(coord);
              fetchAllCorridorData(origin, originLabel, coord, lbl, preference, avoidTolls);
            }}
            onSwap={() => {
              setOrigin(destination);
              setDestination(origin);
              setOriginLabel(destinationLabel);
              setDestinationLabel(originLabel);
              fetchAllCorridorData(destination, destinationLabel, origin, originLabel, preference, avoidTolls);
            }}
            onUseCurrentLocation={handleUseCurrentLocation}
            onChangePreference={(pref) => {
              setPreference(pref);
              fetchAllCorridorData(origin, originLabel, destination, destinationLabel, pref, avoidTolls);
            }}
            onToggleAvoidTolls={() => {
              const next = !avoidTolls;
              setAvoidTolls(next);
              fetchAllCorridorData(origin, originLabel, destination, destinationLabel, preference, next);
            }}
            onCalculateRoutes={() =>
              fetchAllCorridorData(origin, originLabel, destination, destinationLabel, preference, avoidTolls)
            }
            onSelectRoute={(id) => setSelectedRouteId(id)}
            onStartNavigation={startNavigation}
            onCheckReroute={handleCheckReroute}
            onApplyPreset={(preset) => {
              setOriginLabel(preset.originLabel);
              setOrigin(preset.origin);
              setDestinationLabel(preset.destinationLabel);
              setDestination(preset.destination);
              fetchAllCorridorData(
                preset.origin,
                preset.originLabel,
                preset.destination,
                preset.destinationLabel,
                preference,
                avoidTolls
              );
            }}
          />
        )}

        <div className="relative flex-1 overflow-hidden">
          <MapView
            dark={dark}
            origin={origin}
            destination={destination}
            userPosition={geo.position}
            routes={routes}
            selectedRouteId={selectedRouteId}
            flowSegments={flowSegments}
            incidents={incidents}
            anomalies={anomalies}
            userReports={userReports}
            showTrafficLayer={showTrafficLayer}
            pickReportMode={pickReportMode}
            navigationActive={navigationActive}
            navPosition={navPosition}
            navHeading={navHeading}
            followNavCamera={followCamera}
            onToggleTrafficLayer={() => setShowTrafficLayer((v) => !v)}
            onSelectRoute={(id) => setSelectedRouteId(id)}
            onMapClickForReport={(coord) => {
              setPickReportMode(false);
              setReportCoord(coord);
              setReportOpen(true);
            }}
            onRecenter={() => setFollowCamera(true)}
          />

          {navigationActive && selectedRoute && navPosition && (
            <NavigationOverlay
              route={selectedRoute}
              currentPosition={navPosition}
              currentStepIndex={navStepIndex}
              simulating={simulatingDrive}
              voiceEnabled={voiceEnabled}
              followCamera={followCamera}
              speedKmh={navSpeedKmh}
              gpsTracking={gpsTracking}
              onToggleSimulating={() => {
                if (watchIdRef.current !== null && navigator.geolocation) {
                  navigator.geolocation.clearWatch(watchIdRef.current);
                  watchIdRef.current = null;
                }
                setGpsTracking(false);
                setFollowCamera(true);
                setSimulatingDrive((v) => !v);
              }}
              onToggleVoice={() => setVoiceEnabled((v) => !v)}
              onRecenterFollow={() => setFollowCamera(true)}
              onJumpToStep={(idx) => {
                const targetInst = selectedRoute.instructions?.[idx];
                setNavStepIndex(idx);
                if (targetInst) {
                  setNavPosition(targetInst.point);
                  setFollowCamera(true);
                  const nearCoordIdx = selectedRoute.coordinates.findIndex(
                    (c) => haversineMeters(c, targetInst.point) < 120
                  );
                  if (nearCoordIdx >= 0) {
                    navCoordIndexRef.current = nearCoordIdx;
                  }
                }
              }}
              onExit={stopNavigation}
            />
          )}

          <NotificationToast
            notification={notification}
            onDismiss={() => setNotification(null)}
          />

          <IncidentDrawer
            open={incidentsOpen}
            incidents={incidents}
            anomalies={anomalies}
            userReports={userReports}
            onClose={() => setIncidentsOpen(false)}
          />
        </div>
      </main>

      <PredictionAnalyticsModal
        open={analyticsOpen}
        onClose={() => setAnalyticsOpen(false)}
        currentSpeedKmh={avgCurrSpeed}
        freeFlowSpeedKmh={85}
        nearbyIncidents={incidents.length}
      />

      <ReportIncidentModal
        open={reportOpen}
        defaultCoord={reportCoord}
        onClose={() => setReportOpen(false)}
        onEnableMapPick={() => setPickReportMode(true)}
        onSubmitted={(rep, message) => {
          setUserReports((prev) => [rep, ...prev.filter((p) => p.id !== rep.id)]);
          setNotification({
            id: `rep-${Date.now()}`,
            tone: "info",
            title: "Hazard Report Recorded",
            message,
          });
        }}
      />
    </div>
  );
}

export default App;
