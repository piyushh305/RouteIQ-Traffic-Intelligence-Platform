import React, { useEffect, useMemo, useState } from "react";
import {
  APIProvider,
  InfoWindow,
  Map as GoogleMap,
  useMap,
} from "@vis.gl/react-google-maps";
import {
  Crosshair,
  Layers,
  Maximize2,
  Minus,
  Plus,
  ShieldBan,
} from "lucide-react";
import {
  AnomalyAlert,
  Coordinate,
  CrowdsourcedReportItem,
  RouteOption,
  TrafficFlowSegment,
  TrafficIncidentItem,
} from "../types/routeiq";
import { CONGESTION_META } from "../utils/formatters";

interface GoogleMapViewProps {
  apiKey: string;
  dark: boolean;
  origin: Coordinate;
  destination: Coordinate;
  userPosition: Coordinate | null;
  routes: RouteOption[];
  selectedRouteId: string | null;
  flowSegments: TrafficFlowSegment[];
  incidents: TrafficIncidentItem[];
  anomalies: AnomalyAlert[];
  userReports: CrowdsourcedReportItem[];
  showTrafficLayer: boolean;
  pickReportMode: boolean;
  navigationActive?: boolean;
  navPosition?: Coordinate | null;
  navHeading?: number;
  followNavCamera?: boolean;
  onToggleTrafficLayer: () => void;
  onSelectRoute: (routeId: string) => void;
  onMapClickForReport: (coord: Coordinate) => void;
  onRecenter: () => void;
}

interface ActivePopup {
  position: Coordinate;
  title: string;
  subtitle?: string;
  footer?: string;
}

const DARK_MAP_STYLES: google.maps.MapTypeStyle[] = [
  { elementType: "geometry", stylers: [{ color: "#1e293b" }] },
  { elementType: "labels.text.stroke", stylers: [{ color: "#0f172a" }] },
  { elementType: "labels.text.fill", stylers: [{ color: "#94a3b8" }] },
  { featureType: "road", elementType: "geometry", stylers: [{ color: "#334155" }] },
  { featureType: "road.highway", elementType: "geometry", stylers: [{ color: "#475569" }] },
  { featureType: "water", elementType: "geometry", stylers: [{ color: "#0f172a" }] },
];

function makeBadgeSvg(bg: string, label: string): string {
  const safeLabel = label.replace(/[<>&"]/g, "");
  const svg = `<svg xmlns="http://www.w3.org/2000/svg" width="28" height="28" viewBox="0 0 28 28">
    <circle cx="14" cy="14" r="12" fill="${bg}" stroke="#ffffff" stroke-width="2.2"/>
    <text x="14" y="18" text-anchor="middle" font-family="Inter,Arial,sans-serif" font-size="11" font-weight="700" fill="#ffffff">${safeLabel}</text>
  </svg>`;
  return `data:image/svg+xml;charset=UTF-8,${encodeURIComponent(svg)}`;
}

function makeNavArrowSvg(headingDeg: number): string {
  const svg = `<svg xmlns="http://www.w3.org/2000/svg" width="38" height="38" viewBox="0 0 38 38">
    <circle cx="19" cy="19" r="17" fill="#2563eb" fill-opacity="0.22"/>
    <g transform="rotate(${Math.round(headingDeg)} 19 19)">
      <circle cx="19" cy="19" r="11" fill="#ffffff" stroke="#2563eb" stroke-width="2.5"/>
      <polygon points="19,10 25,24 19,20.5 13,24" fill="#2563eb"/>
    </g>
  </svg>`;
  return `data:image/svg+xml;charset=UTF-8,${encodeURIComponent(svg)}`;
}

const GoogleOverlays: React.FC<
  Omit<GoogleMapViewProps, "apiKey" | "dark"> & {
    fitTrigger: number;
    recenterTrigger: number;
    onSelectPopup: (popup: ActivePopup | null) => void;
  }
> = ({
  origin,
  destination,
  userPosition,
  routes,
  selectedRouteId,
  flowSegments,
  incidents,
  anomalies,
  userReports,
  showTrafficLayer,
  pickReportMode,
  navigationActive,
  navPosition,
  navHeading = 0,
  followNavCamera,
  fitTrigger,
  recenterTrigger,
  onSelectRoute,
  onSelectPopup,
}) => {
  const map = useMap();

  // Native Google Maps TrafficLayer
  useEffect(() => {
    if (!map || !showTrafficLayer) return;
    const layer = new google.maps.TrafficLayer();
    layer.setMap(map);
    return () => layer.setMap(null);
  }, [map, showTrafficLayer]);

  // Cursor hint during hazard pin selection
  useEffect(() => {
    if (!map) return;
    map.setOptions({ draggableCursor: pickReportMode ? "crosshair" : null });
  }, [map, pickReportMode]);

  const routesKey = routes.map((r) => `${r.route_id}:${r.coordinates.length}`).join("|");

  // Move map camera to Location A (origin) when origin or calculated routes change
  useEffect(() => {
    if (!map || navigationActive) return;
    map.panTo({ lat: origin.lat, lng: origin.lon });
    map.setZoom(14);
  }, [map, origin.lat, origin.lon, routesKey, navigationActive]);

  // Fit full corridor bounds when user explicitly clicks "Fit routes to viewport"
  useEffect(() => {
    if (!map || navigationActive || fitTrigger === 0) return;
    const pts = routes.flatMap((r) => r.coordinates);
    const bounds = new google.maps.LatLngBounds();
    if (pts.length > 0) {
      pts.forEach((p) => bounds.extend({ lat: p.lat, lng: p.lon }));
    } else {
      bounds.extend({ lat: origin.lat, lng: origin.lon });
      bounds.extend({ lat: destination.lat, lng: destination.lon });
    }
    map.fitBounds(bounds, 70);
  }, [map, fitTrigger]);

  // Follow live vehicle camera during turn-by-turn navigation
  useEffect(() => {
    if (!map || !navigationActive || !followNavCamera || !navPosition) return;
    map.panTo({ lat: navPosition.lat, lng: navPosition.lon });
    if ((map.getZoom() ?? 12) < 15) {
      map.setZoom(16);
    }
  }, [map, navigationActive, followNavCamera, navPosition?.lat, navPosition?.lon]);

  useEffect(() => {
    if (!map || recenterTrigger === 0) return;
    const target = userPosition || origin;
    map.panTo({ lat: target.lat, lng: target.lon });
    map.setZoom(13);
  }, [map, recenterTrigger]);

  // Route polylines + traffic flow overlays
  useEffect(() => {
    if (!map) return;
    const created: google.maps.Polyline[] = [];

    if (showTrafficLayer) {
      flowSegments.forEach((seg) => {
        if (seg.coordinates.length < 2) return;
        const color = CONGESTION_META[seg.congestion_level]?.colorHex || "#64748b";
        const pl = new google.maps.Polyline({
          map,
          path: seg.coordinates.map((c) => ({ lat: c.lat, lng: c.lon })),
          strokeColor: color,
          strokeOpacity: 0.85,
          strokeWeight: 7,
          zIndex: 5,
        });
        created.push(pl);
      });
    }

    routes.forEach((route) => {
      const isSelected = route.route_id === selectedRouteId;
      const isBlocked = route.has_confirmed_closure || !route.is_available;
      const path = route.coordinates.map((c) => ({ lat: c.lat, lng: c.lon }));

      if (isSelected && !isBlocked) {
        created.push(
          new google.maps.Polyline({
            map,
            path,
            strokeColor: "#1e3a8a",
            strokeOpacity: 0.45,
            strokeWeight: 9,
            zIndex: 25,
          })
        );
      }

      const line = new google.maps.Polyline({
        map,
        path,
        strokeColor: isBlocked ? "#dc2626" : isSelected ? "#2563eb" : "#64748b",
        strokeOpacity: isBlocked ? 0 : isSelected ? 0.95 : 0.65,
        strokeWeight: isSelected ? 6 : 5,
        zIndex: isSelected ? 30 : isBlocked ? 10 : 15,
        clickable: true,
        icons: isBlocked
          ? [
              {
                icon: {
                  path: "M 0,-1 0,1",
                  strokeOpacity: 0.9,
                  strokeColor: "#dc2626",
                  scale: 3.5,
                },
                offset: "0",
                repeat: "14px",
              },
            ]
          : undefined,
      });

      line.addListener("click", () => onSelectRoute(route.route_id));
      created.push(line);
    });

    return () => {
      created.forEach((pl) => pl.setMap(null));
    };
  }, [map, routes, selectedRouteId, flowSegments, showTrafficLayer, onSelectRoute]);

  // Markers for Origin, Destination, GPS, Incidents, Anomalies, Reports
  useEffect(() => {
    if (!map) return;
    const markers: google.maps.Marker[] = [];

    const addMarker = (
      coord: Coordinate,
      bg: string,
      label: string,
      zIndex: number,
      popup: ActivePopup
    ) => {
      const marker = new google.maps.Marker({
        map,
        position: { lat: coord.lat, lng: coord.lon },
        zIndex,
        icon: {
          url: makeBadgeSvg(bg, label),
          scaledSize: new google.maps.Size(28, 28),
          anchor: new google.maps.Point(14, 14),
        },
      });
      marker.addListener("click", () => onSelectPopup(popup));
      markers.push(marker);
    };

    addMarker(origin, "#16a34a", "A", 100, {
      position: origin,
      title: "Origin",
      subtitle: `${origin.lat.toFixed(4)}, ${origin.lon.toFixed(4)}`,
    });

    addMarker(destination, "#dc2626", "B", 100, {
      position: destination,
      title: "Destination",
      subtitle: `${destination.lat.toFixed(4)}, ${destination.lon.toFixed(4)}`,
    });

    if (userPosition && !navigationActive) {
      addMarker(userPosition, "#2563eb", "You", 105, {
        position: userPosition,
        title: "Current Location",
      });
    }

    if (navigationActive && navPosition) {
      const navMarker = new google.maps.Marker({
        map,
        position: { lat: navPosition.lat, lng: navPosition.lon },
        zIndex: 130,
        icon: {
          url: makeNavArrowSvg(navHeading),
          scaledSize: new google.maps.Size(38, 38),
          anchor: new google.maps.Point(19, 19),
        },
      });
      markers.push(navMarker);
    }

    incidents.forEach((inc) => {
      const color = inc.is_road_closure ? "#991b1b" : inc.severity === "high" ? "#ea580c" : "#d97706";
      const iconText = inc.is_road_closure ? "X" : inc.category === "construction" ? "!" : "!";
      addMarker(inc.position, color, iconText, inc.is_road_closure ? 90 : 80, {
        position: inc.position,
        title: inc.title,
        subtitle: inc.description,
        footer: `Source: ${inc.source_name}`,
      });
    });

    anomalies.forEach((anom) => {
      addMarker(anom.position, "#e11d48", "?", 85, {
        position: anom.position,
        title: anom.status_label,
        subtitle: `${anom.road_name} — ${anom.reason}`,
      });
    });

    userReports.forEach((rep) => {
      addMarker(rep.position, "#7c3aed", "U", 82, {
        position: rep.position,
        title: `Unverified User Report (${rep.category.replace("_", " ")})`,
        subtitle: rep.description || "Reported by commuter.",
        footer: `Confirmations: ${rep.corroboration_count} · Confidence: ${Math.round(rep.confidence_score * 100)}%`,
      });
    });

    return () => {
      markers.forEach((m) => m.setMap(null));
    };
  }, [map, origin, destination, userPosition, navigationActive, navPosition, navHeading, incidents, anomalies, userReports, onSelectPopup]);

  return null;
};

const GoogleZoomControls: React.FC<{
  onFit: () => void;
  onRecenter: () => void;
  showTrafficLayer: boolean;
  onToggleTrafficLayer: () => void;
}> = ({ onFit, onRecenter, showTrafficLayer, onToggleTrafficLayer }) => {
  const map = useMap();
  return (
    <div className="absolute right-3 top-3 z-20 flex flex-col gap-1.5">
      <button
        type="button"
        onClick={() => map?.setZoom((map.getZoom() ?? 12) + 1)}
        title="Zoom in"
        className="flex h-9 w-9 items-center justify-center rounded-lg border border-slate-200 bg-white text-slate-700 shadow-sm hover:bg-slate-50 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200"
      >
        <Plus className="h-4 w-4" />
      </button>
      <button
        type="button"
        onClick={() => map?.setZoom((map.getZoom() ?? 12) - 1)}
        title="Zoom out"
        className="flex h-9 w-9 items-center justify-center rounded-lg border border-slate-200 bg-white text-slate-700 shadow-sm hover:bg-slate-50 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200"
      >
        <Minus className="h-4 w-4" />
      </button>
      <button
        type="button"
        onClick={onFit}
        title="Fit routes to viewport"
        className="flex h-9 w-9 items-center justify-center rounded-lg border border-slate-200 bg-white text-slate-700 shadow-sm hover:bg-slate-50 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200"
      >
        <Maximize2 className="h-4 w-4" />
      </button>
      <button
        type="button"
        onClick={onRecenter}
        title="Recenter map"
        className="flex h-9 w-9 items-center justify-center rounded-lg border border-slate-200 bg-white text-slate-700 shadow-sm hover:bg-slate-50 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200"
      >
        <Crosshair className="h-4 w-4" />
      </button>
      <button
        type="button"
        onClick={onToggleTrafficLayer}
        title="Toggle Google live traffic layer"
        className={`flex h-9 w-9 items-center justify-center rounded-lg border shadow-sm transition ${
          showTrafficLayer
            ? "border-blue-500 bg-blue-600 text-white"
            : "border-slate-200 bg-white text-slate-700 hover:bg-slate-50 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200"
        }`}
      >
        <Layers className="h-4 w-4" />
      </button>
    </div>
  );
};

export const GoogleMapView: React.FC<GoogleMapViewProps> = (props) => {
  const [popup, setPopup] = useState<ActivePopup | null>(null);
  const [fitTrigger, setFitTrigger] = useState(0);
  const [recenterTrigger, setRecenterTrigger] = useState(0);
  const [loadError, setLoadError] = useState<string | null>(null);

  const defaultCenter = useMemo(
    () => ({ lat: props.origin.lat, lng: props.origin.lon }),
    []
  );

  return (
    <div className="relative h-full w-full overflow-hidden bg-slate-200 dark:bg-slate-900">
      <APIProvider
        apiKey={props.apiKey}
        region="IN"
        language="en"
        onError={() =>
          setLoadError(
            "Google Maps JavaScript API failed to load. Check key restrictions or enable Maps JavaScript API in Google Cloud Console."
          )
        }
      >
        <GoogleMap
          defaultCenter={defaultCenter}
          defaultZoom={12}
          disableDefaultUI
          gestureHandling="greedy"
          styles={props.dark ? DARK_MAP_STYLES : undefined}
          onClick={(e) => {
            if (props.pickReportMode && e.detail.latLng) {
              props.onMapClickForReport({
                lat: Number(e.detail.latLng.lat.toFixed(6)),
                lon: Number(e.detail.latLng.lng.toFixed(6)),
              });
            } else {
              setPopup(null);
            }
          }}
          className="h-full w-full"
        >
          <GoogleOverlays
            {...props}
            fitTrigger={fitTrigger}
            recenterTrigger={recenterTrigger}
            onSelectPopup={setPopup}
          />
          {popup && (
            <InfoWindow
              position={{ lat: popup.position.lat, lng: popup.position.lon }}
              onCloseClick={() => setPopup(null)}
            >
              <div className="max-w-xs text-slate-900">
                <div className="text-xs font-bold">{popup.title}</div>
                {popup.subtitle && <div className="mt-1 text-[11px] text-slate-600">{popup.subtitle}</div>}
                {popup.footer && <div className="mt-1 text-[10px] font-medium text-slate-500">{popup.footer}</div>}
              </div>
            </InfoWindow>
          )}
          <GoogleZoomControls
            onFit={() => setFitTrigger((v) => v + 1)}
            onRecenter={() => {
              props.onRecenter();
              setRecenterTrigger((v) => v + 1);
            }}
            showTrafficLayer={props.showTrafficLayer}
            onToggleTrafficLayer={props.onToggleTrafficLayer}
          />
        </GoogleMap>
      </APIProvider>

      {props.pickReportMode && (
        <div className="pointer-events-none absolute left-1/2 top-4 z-20 -translate-x-1/2 rounded-full border border-violet-300 bg-violet-600 px-4 py-1.5 text-xs font-semibold text-white shadow-md">
          Click anywhere on the map to place your hazard report pin
        </div>
      )}

      {loadError && (
        <div className="absolute left-4 top-4 z-20 max-w-md rounded-lg border border-red-300 bg-red-50 px-3 py-2 text-xs text-red-900 shadow-sm">
          {loadError}
        </div>
      )}

      {!props.navigationActive && (
        <div className="absolute bottom-4 right-3 z-20 hidden rounded-lg border border-slate-200 bg-white/95 px-3 py-2 text-[11px] shadow-sm dark:border-slate-700 dark:bg-slate-900/95 sm:block">
          <div className="mb-1 font-semibold text-slate-700 dark:text-slate-200">
            Google Maps + RouteIQ Traffic Legend
          </div>
          <div className="flex flex-wrap items-center gap-3 text-slate-600 dark:text-slate-300">
            <span className="inline-flex items-center gap-1"><span className="h-2.5 w-2.5 rounded-full bg-emerald-600" /> Clear</span>
            <span className="inline-flex items-center gap-1"><span className="h-2.5 w-2.5 rounded-full bg-amber-500" /> Moderate</span>
            <span className="inline-flex items-center gap-1"><span className="h-2.5 w-2.5 rounded-full bg-orange-500" /> Heavy</span>
            <span className="inline-flex items-center gap-1"><span className="h-2.5 w-2.5 rounded-full bg-red-600" /> Severe</span>
            <span className="inline-flex items-center gap-1 font-medium text-red-700 dark:text-red-400">
              <ShieldBan className="h-3 w-3" /> Closed (Dashed)
            </span>
          </div>
        </div>
      )}
    </div>
  );
};
