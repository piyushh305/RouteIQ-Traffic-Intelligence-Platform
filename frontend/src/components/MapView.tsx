import React, { useEffect, useRef, useState } from "react";
import maplibregl from "maplibre-gl";
import "maplibre-gl/dist/maplibre-gl.css";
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
import { GoogleMapView } from "./GoogleMapView";

interface MapViewProps {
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

const RAW_TOMTOM_KEY = import.meta.env.VITE_TOMTOM_MAP_KEY || "";
const GOOGLE_MAPS_KEY =
  import.meta.env.VITE_GOOGLE_MAPS_API_KEY ||
  (RAW_TOMTOM_KEY.startsWith("AIza") ? RAW_TOMTOM_KEY : "");
const TOMTOM_MAP_KEY = RAW_TOMTOM_KEY.startsWith("AIza") ? "" : RAW_TOMTOM_KEY;

function buildMapStyle(dark: boolean): maplibregl.StyleSpecification {
  const tileUrl = TOMTOM_MAP_KEY
    ? `https://api.tomtom.com/map/1/tile/basic/${dark ? "night" : "main"}/{z}/{x}/{y}.png?key=${TOMTOM_MAP_KEY}`
    : dark
      ? "https://a.basemaps.cartocdn.com/dark_all/{z}/{x}/{y}.png"
      : "https://a.basemaps.cartocdn.com/light_all/{z}/{x}/{y}.png";

  return {
    version: 8,
    sources: {
      basemap: {
        type: "raster",
        tiles: [tileUrl],
        tileSize: 256,
        attribution: TOMTOM_MAP_KEY ? "© TomTom" : "© OpenStreetMap © CARTO",
      },
    },
    layers: [
      {
        id: "basemap-layer",
        type: "raster",
        source: "basemap",
        minzoom: 0,
        maxzoom: 20,
      },
    ],
  };
}

export const MapView: React.FC<MapViewProps> = (props) => {
  if (GOOGLE_MAPS_KEY) {
    return <GoogleMapView apiKey={GOOGLE_MAPS_KEY} {...props} />;
  }
  return <MapLibreMapView {...props} />;
};

const MapLibreMapView: React.FC<MapViewProps> = ({
  dark,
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
  onToggleTrafficLayer,
  onSelectRoute,
  onMapClickForReport,
  onRecenter,
}) => {
  const containerRef = useRef<HTMLDivElement | null>(null);
  const mapRef = useRef<maplibregl.Map | null>(null);
  const markersRef = useRef<maplibregl.Marker[]>([]);
  const [mapReady, setMapReady] = useState(false);
  const [tileWarning, setTileWarning] = useState<string | null>(null);

  const pickReportRef = useRef(pickReportMode);
  const onMapClickRef = useRef(onMapClickForReport);
  const onSelectRouteRef = useRef(onSelectRoute);
  pickReportRef.current = pickReportMode;
  onMapClickRef.current = onMapClickForReport;
  onSelectRouteRef.current = onSelectRoute;

  useEffect(() => {
    if (!containerRef.current) return;

    const map = new maplibregl.Map({
      container: containerRef.current,
      style: buildMapStyle(dark),
      center: [origin.lon, origin.lat],
      zoom: 11,
      attributionControl: { compact: true },
    });

    map.on("load", () => {
      setMapReady(true);
    });

    map.on("error", () => {
      // Non-fatal tile loading error (e.g., offline environment)
      setTileWarning("Base map tiles could not be loaded (offline or restricted); route & traffic overlays remain active.");
    });

    map.on("click", (e) => {
      if (pickReportRef.current) {
        onMapClickRef.current({
          lat: Number(e.lngLat.lat.toFixed(6)),
          lon: Number(e.lngLat.lng.toFixed(6)),
        });
      }
    });

    mapRef.current = map;
    return () => {
      markersRef.current.forEach((m) => m.remove());
      markersRef.current = [];
      map.remove();
      mapRef.current = null;
      setMapReady(false);
    };
  }, []);

  // Update basemap style on theme change
  useEffect(() => {
    const map = mapRef.current;
    if (!map) return;
    setMapReady(false);
    map.setStyle(buildMapStyle(dark));
    map.once("style.load", () => setMapReady(true));
  }, [dark]);

  // Cursor hint when picking report coordinates
  useEffect(() => {
    const map = mapRef.current;
    if (!map) return;
    map.getCanvas().style.cursor = pickReportMode ? "crosshair" : "";
  }, [pickReportMode]);

  // Render route polylines & traffic flow overlays
  useEffect(() => {
    const map = mapRef.current;
    if (!map || !mapReady) return;

    const routeFeatures = routes.map((route) => {
      const isSelected = route.route_id === selectedRouteId;
      let status = "alt";
      if (route.has_confirmed_closure || !route.is_available) status = "closed";
      else if (isSelected) status = "selected";

      return {
        type: "Feature" as const,
        properties: {
          route_id: route.route_id,
          status,
          name: route.name,
        },
        geometry: {
          type: "LineString" as const,
          coordinates: route.coordinates.map((c) => [c.lon, c.lat]),
        },
      };
    });

    const routeGeoJson: GeoJSON.FeatureCollection = {
      type: "FeatureCollection",
      features: routeFeatures,
    };

    const flowFeatures = showTrafficLayer
      ? flowSegments
          .filter((s) => s.coordinates.length >= 2)
          .map((seg) => ({
            type: "Feature" as const,
            properties: {
              segment_id: seg.segment_id,
              color: CONGESTION_META[seg.congestion_level]?.colorHex || "#64748b",
              is_closed: seg.road_closure ? 1 : 0,
            },
            geometry: {
              type: "LineString" as const,
              coordinates: seg.coordinates.map((c) => [c.lon, c.lat]),
            },
          }))
      : [];

    const flowGeoJson: GeoJSON.FeatureCollection = {
      type: "FeatureCollection",
      features: flowFeatures,
    };

    // Update or create sources & layers
    const existingRoutesSrc = map.getSource("routeiq-routes") as maplibregl.GeoJSONSource | undefined;
    if (existingRoutesSrc) {
      existingRoutesSrc.setData(routeGeoJson);
    } else {
      map.addSource("routeiq-routes", { type: "geojson", data: routeGeoJson });
      map.addLayer({
        id: "routeiq-routes-alt",
        type: "line",
        source: "routeiq-routes",
        filter: ["==", ["get", "status"], "alt"],
        layout: { "line-join": "round", "line-cap": "round" },
        paint: { "line-color": "#64748b", "line-width": 5, "line-opacity": 0.65 },
      });
      map.addLayer({
        id: "routeiq-routes-closed",
        type: "line",
        source: "routeiq-routes",
        filter: ["==", ["get", "status"], "closed"],
        layout: { "line-join": "round", "line-cap": "round" },
        paint: {
          "line-color": "#dc2626",
          "line-width": 5,
          "line-dasharray": [2, 2],
          "line-opacity": 0.85,
        },
      });
      map.addLayer({
        id: "routeiq-routes-selected-casing",
        type: "line",
        source: "routeiq-routes",
        filter: ["==", ["get", "status"], "selected"],
        layout: { "line-join": "round", "line-cap": "round" },
        paint: { "line-color": "#1e3a8a", "line-width": 9, "line-opacity": 0.45 },
      });
      map.addLayer({
        id: "routeiq-routes-selected",
        type: "line",
        source: "routeiq-routes",
        filter: ["==", ["get", "status"], "selected"],
        layout: { "line-join": "round", "line-cap": "round" },
        paint: { "line-color": "#2563eb", "line-width": 6, "line-opacity": 0.95 },
      });

      const clickHandler = (e: maplibregl.MapLayerMouseEvent) => {
        const rid = e.features?.[0]?.properties?.route_id;
        if (rid) onSelectRouteRef.current(String(rid));
      };
      ["routeiq-routes-alt", "routeiq-routes-closed", "routeiq-routes-selected"].forEach((layerId) => {
        map.on("click", layerId, clickHandler);
        map.on("mouseenter", layerId, () => {
          if (!pickReportRef.current) map.getCanvas().style.cursor = "pointer";
        });
        map.on("mouseleave", layerId, () => {
          if (!pickReportRef.current) map.getCanvas().style.cursor = "";
        });
      });
    }

    const existingFlowSrc = map.getSource("routeiq-flow") as maplibregl.GeoJSONSource | undefined;
    if (existingFlowSrc) {
      existingFlowSrc.setData(flowGeoJson);
    } else {
      map.addSource("routeiq-flow", { type: "geojson", data: flowGeoJson });
      map.addLayer({
        id: "routeiq-flow-line",
        type: "line",
        source: "routeiq-flow",
        layout: { "line-join": "round", "line-cap": "round" },
        paint: {
          "line-color": ["get", "color"],
          "line-width": 7,
          "line-opacity": 0.85,
        },
      });
    }

    if (TOMTOM_MAP_KEY) {
      const ttLayerExists = map.getLayer("tomtom-traffic-tiles");
      if (!ttLayerExists) {
        map.addSource("tomtom-traffic-src", {
          type: "raster",
          tiles: [
            `https://api.tomtom.com/traffic/map/4/tile/flow/relative/{z}/{x}/{y}.png?key=${TOMTOM_MAP_KEY}`,
          ],
          tileSize: 256,
        });
        map.addLayer(
          {
            id: "tomtom-traffic-tiles",
            type: "raster",
            source: "tomtom-traffic-src",
            paint: { "raster-opacity": 0.78 },
          },
          "routeiq-routes-alt"
        );
      }
      map.setLayoutProperty(
        "tomtom-traffic-tiles",
        "visibility",
        showTrafficLayer ? "visible" : "none"
      );
    }
  }, [mapReady, routes, selectedRouteId, flowSegments, showTrafficLayer]);

  // Fit bounds when routes change
  const fitRoutes = () => {
    const map = mapRef.current;
    if (!map) return;
    const pts = routes.flatMap((r) => r.coordinates);
    if (pts.length === 0) {
      const b = new maplibregl.LngLatBounds([origin.lon, origin.lat], [origin.lon, origin.lat]);
      b.extend([destination.lon, destination.lat]);
      map.fitBounds(b, { padding: 80, duration: 500 });
      return;
    }
    const bounds = new maplibregl.LngLatBounds([pts[0].lon, pts[0].lat], [pts[0].lon, pts[0].lat]);
    pts.forEach((p) => bounds.extend([p.lon, p.lat]));
    map.fitBounds(bounds, { padding: 70, duration: 500 });
  };

  const routesKey = routes.map((r) => `${r.route_id}:${r.coordinates.length}`).join("|");

  useEffect(() => {
    if (!mapReady || navigationActive) return;
    mapRef.current?.flyTo({ center: [origin.lon, origin.lat], zoom: 13.5, duration: 600 });
  }, [mapReady, origin.lat, origin.lon, routesKey, navigationActive]);

  useEffect(() => {
    const map = mapRef.current;
    if (!map || !mapReady || !navigationActive || !followNavCamera || !navPosition) return;
    map.easeTo({
      center: [navPosition.lon, navPosition.lat],
      zoom: Math.max(map.getZoom(), 15.5),
      duration: 450,
    });
  }, [mapReady, navigationActive, followNavCamera, navPosition?.lat, navPosition?.lon]);

  // Render markers (Origin, Destination, User GPS, Incidents, Anomalies, Reports)
  useEffect(() => {
    const map = mapRef.current;
    if (!map) return;

    markersRef.current.forEach((m) => m.remove());
    markersRef.current = [];

    const addPin = (
      coord: Coordinate,
      bg: string,
      text: string,
      popupHtml: string
    ) => {
      const el = document.createElement("div");
      el.className =
        "flex h-7 w-7 items-center justify-center rounded-full border-2 border-white text-[11px] font-bold text-white shadow-md cursor-pointer";
      el.style.backgroundColor = bg;
      el.textContent = text;
      const popup = new maplibregl.Popup({ offset: 18 }).setHTML(popupHtml);
      const marker = new maplibregl.Marker({ element: el })
        .setLngLat([coord.lon, coord.lat])
        .setPopup(popup)
        .addTo(map);
      markersRef.current.push(marker);
    };

    addPin(origin, "#16a34a", "A", `<div class="text-xs font-semibold text-slate-900">Origin</div><div class="text-[11px] text-slate-600">${origin.lat.toFixed(4)}, ${origin.lon.toFixed(4)}</div>`);
    addPin(destination, "#dc2626", "B", `<div class="text-xs font-semibold text-slate-900">Destination</div><div class="text-[11px] text-slate-600">${destination.lat.toFixed(4)}, ${destination.lon.toFixed(4)}</div>`);

    if (userPosition && !navigationActive) {
      addPin(userPosition, "#2563eb", "You", `<div class="text-xs font-semibold text-slate-900">Current Location</div>`);
    }

    if (navigationActive && navPosition) {
      const navEl = document.createElement("div");
      navEl.className = "flex h-9 w-9 items-center justify-center rounded-full bg-blue-600/20";
      navEl.innerHTML = `<div style="transform: rotate(${Math.round(navHeading)}deg)" class="flex h-6 w-6 items-center justify-center rounded-full border-2 border-blue-600 bg-white shadow-md"><span style="color:#2563eb;font-size:12px;font-weight:900;line-height:1">▲</span></div>`;
      const navMarker = new maplibregl.Marker({ element: navEl })
        .setLngLat([navPosition.lon, navPosition.lat])
        .addTo(map);
      markersRef.current.push(navMarker);
    }

    incidents.forEach((inc) => {
      const color = inc.is_road_closure ? "#991b1b" : inc.severity === "high" ? "#ea580c" : "#d97706";
      const iconText = inc.is_road_closure ? "✕" : inc.category === "construction" ? "⚠" : "!";
      addPin(
        inc.position,
        color,
        iconText,
        `<div class="max-w-xs text-slate-900">
          <div class="text-xs font-bold">${inc.title}</div>
          <div class="mt-1 text-[11px] text-slate-600">${inc.description}</div>
          <div class="mt-1 text-[10px] font-medium text-slate-500">Source: ${inc.source_name}</div>
        </div>`
      );
    });

    anomalies.forEach((anom) => {
      addPin(
        anom.position,
        "#e11d48",
        "?",
        `<div class="max-w-xs text-slate-900">
          <div class="text-xs font-bold text-rose-700">${anom.status_label}</div>
          <div class="mt-0.5 text-[11px] font-medium">${anom.road_name}</div>
          <div class="mt-1 text-[11px] text-slate-600">${anom.reason}</div>
        </div>`
      );
    });

    userReports.forEach((rep) => {
      addPin(
        rep.position,
        "#7c3aed",
        "U",
        `<div class="max-w-xs text-slate-900">
          <div class="text-xs font-bold text-violet-700">Unverified User Report (${rep.category.replace("_", " ")})</div>
          <div class="mt-0.5 text-[11px] text-slate-600">${rep.description || "No description provided."}</div>
          <div class="mt-1 text-[10px] text-slate-500">Corroborations: ${rep.corroboration_count} · Confidence: ${Math.round(rep.confidence_score * 100)}%</div>
        </div>`
      );
    });
  }, [origin, destination, userPosition, navigationActive, navPosition, navHeading, incidents, anomalies, userReports]);

  return (
    <div className="relative h-full w-full overflow-hidden bg-slate-200 dark:bg-slate-900">
      <div ref={containerRef} className="h-full w-full" />

      {pickReportMode && (
        <div className="pointer-events-none absolute left-1/2 top-4 z-20 -translate-x-1/2 rounded-full border border-violet-300 bg-violet-600 px-4 py-1.5 text-xs font-semibold text-white shadow-md">
          Click anywhere on the map to place your hazard report pin
        </div>
      )}

      {tileWarning && (
        <div className="absolute left-4 top-4 z-20 max-w-sm rounded-lg border border-amber-300 bg-amber-50 px-3 py-2 text-xs text-amber-900 shadow-sm">
          {tileWarning}
        </div>
      )}

      {/* Map Controls */}
      <div className="absolute right-3 top-3 z-20 flex flex-col gap-1.5">
        <button
          type="button"
          onClick={() => mapRef.current?.zoomIn()}
          title="Zoom in"
          className="flex h-9 w-9 items-center justify-center rounded-lg border border-slate-200 bg-white text-slate-700 shadow-sm hover:bg-slate-50 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200"
        >
          <Plus className="h-4 w-4" />
        </button>
        <button
          type="button"
          onClick={() => mapRef.current?.zoomOut()}
          title="Zoom out"
          className="flex h-9 w-9 items-center justify-center rounded-lg border border-slate-200 bg-white text-slate-700 shadow-sm hover:bg-slate-50 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200"
        >
          <Minus className="h-4 w-4" />
        </button>
        <button
          type="button"
          onClick={fitRoutes}
          title="Fit routes to viewport"
          className="flex h-9 w-9 items-center justify-center rounded-lg border border-slate-200 bg-white text-slate-700 shadow-sm hover:bg-slate-50 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200"
        >
          <Maximize2 className="h-4 w-4" />
        </button>
        <button
          type="button"
          onClick={() => {
            onRecenter();
            const target = userPosition || origin;
            mapRef.current?.flyTo({ center: [target.lon, target.lat], zoom: 12 });
          }}
          title="Recenter map"
          className="flex h-9 w-9 items-center justify-center rounded-lg border border-slate-200 bg-white text-slate-700 shadow-sm hover:bg-slate-50 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200"
        >
          <Crosshair className="h-4 w-4" />
        </button>
        <button
          type="button"
          onClick={onToggleTrafficLayer}
          title="Toggle traffic flow overlay"
          className={`flex h-9 w-9 items-center justify-center rounded-lg border shadow-sm transition ${
            showTrafficLayer
              ? "border-blue-500 bg-blue-600 text-white"
              : "border-slate-200 bg-white text-slate-700 hover:bg-slate-50 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200"
          }`}
        >
          <Layers className="h-4 w-4" />
        </button>
      </div>

      {/* Accessible Legend */}
      {!navigationActive && (
        <div className="absolute bottom-4 right-3 z-20 hidden rounded-lg border border-slate-200 bg-white/95 px-3 py-2 text-[11px] shadow-sm dark:border-slate-700 dark:bg-slate-900/95 sm:block">
          <div className="mb-1 font-semibold text-slate-700 dark:text-slate-200">Traffic & Disruption Legend</div>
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
