import {
  AdvisoryParseResponse,
  AnomalyAlert,
  CongestionForecastResponse,
  Coordinate,
  CrowdsourcedReportItem,
  HealthResponse,
  IncidentCategory,
  LocationSuggestion,
  ProvenanceMetadata,
  RerouteDecision,
  RoutePreference,
  RouteResponse,
  SystemMetricsResponse,
  TrafficFlowSegment,
  TrafficIncidentItem,
} from "../types/routeiq";

const API_BASE = (import.meta.env.VITE_API_BASE_URL || "").replace(/\/$/, "");
const WS_BASE = (import.meta.env.VITE_WS_BASE_URL || "").replace(/\/$/, "");

function apiUrl(path: string): string {
  return `${API_BASE}${path}`;
}

async function requestJson<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(apiUrl(path), {
    headers: { "Content-Type": "application/json", ...(init?.headers || {}) },
    ...init,
  });
  if (!res.ok) {
    let detail = `HTTP ${res.status}`;
    try {
      const errBody = await res.json();
      detail = errBody.detail || errBody.error || detail;
    } catch {
      // ignore json parse failure
    }
    throw new Error(detail);
  }
  return res.json() as Promise<T>;
}

export const routeiqApi = {
  getHealth: () => requestJson<HealthResponse>("/api/v1/health"),

  searchLocations: (query: string, limit = 7, bias?: Coordinate) => {
    const biasQs = bias ? `&lat=${bias.lat}&lon=${bias.lon}` : "";
    return requestJson<{ query: string; results: LocationSuggestion[]; metadata: ProvenanceMetadata }>(
      `/api/v1/search?q=${encodeURIComponent(query)}&limit=${limit}${biasQs}`
    );
  },

  reverseGeocode: (pos: Coordinate) =>
    requestJson<{ query: string; result: LocationSuggestion | null; metadata: ProvenanceMetadata }>(
      `/api/v1/reverse-geocode?lat=${pos.lat}&lon=${pos.lon}`
    ),

  calculateRoutes: (payload: {
    origin: Coordinate;
    destination: Coordinate;
    origin_label: string;
    destination_label: string;
    preference: RoutePreference;
    max_alternatives?: number;
    avoid_tolls?: boolean;
  }) =>
    requestJson<RouteResponse>("/api/v1/routes", {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  checkReroute: (payload: {
    current_route_id: string;
    current_travel_time_seconds: number;
    origin: Coordinate;
    destination: Coordinate;
    preference: RoutePreference;
    user_position?: Coordinate;
    last_reroute_at?: string | null;
  }) =>
    requestJson<RerouteDecision>("/api/v1/routes/reroute-check", {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  getTrafficFlow: (points?: Coordinate[]) => {
    const query =
      points && points.length > 0
        ? `?points=${encodeURIComponent(points.map((p) => `${p.lat},${p.lon}`).join(";"))}`
        : "";
    return requestJson<{ segments: TrafficFlowSegment[]; metadata: ProvenanceMetadata }>(
      `/api/v1/traffic/flow${query}`
    );
  },

  getTrafficIncidents: (bbox?: { min_lon: number; min_lat: number; max_lon: number; max_lat: number }) => {
    const q = bbox
      ? `?min_lon=${bbox.min_lon}&min_lat=${bbox.min_lat}&max_lon=${bbox.max_lon}&max_lat=${bbox.max_lat}`
      : "";
    return requestJson<{ incidents: TrafficIncidentItem[]; metadata: ProvenanceMetadata }>(
      `/api/v1/traffic/incidents${q}`
    );
  },

  getTrafficAnomalies: (bbox?: { min_lon: number; min_lat: number; max_lon: number; max_lat: number }) => {
    const q = bbox
      ? `?min_lon=${bbox.min_lon}&min_lat=${bbox.min_lat}&max_lon=${bbox.max_lon}&max_lat=${bbox.max_lat}`
      : "";
    return requestJson<{ anomalies: AnomalyAlert[]; metadata: ProvenanceMetadata }>(
      `/api/v1/traffic/anomalies${q}`
    );
  },

  getUserReports: () =>
    requestJson<{ reports: CrowdsourcedReportItem[]; metadata: ProvenanceMetadata }>(
      "/api/v1/incidents/reports"
    ),

  submitUserReport: (payload: {
    category: IncidentCategory;
    lat: number;
    lon: number;
    road_name?: string;
    description?: string;
  }) =>
    requestJson<{
      report: CrowdsourcedReportItem;
      merged_with_existing: boolean;
      message: string;
      metadata: ProvenanceMetadata;
    }>("/api/v1/incidents/report", {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  parseAdvisory: (raw_text: string, source_name = "Official Traffic Advisory Feed") =>
    requestJson<AdvisoryParseResponse>("/api/v1/incidents/advisory/parse", {
      method: "POST",
      body: JSON.stringify({ raw_text, source_name }),
    }),

  getPredictions: (params?: {
    segment_id?: string;
    road_name?: string;
    current_speed_kmh?: number;
    free_flow_speed_kmh?: number;
    nearby_incidents?: number;
  }) => {
    const sp = new URLSearchParams();
    if (params?.segment_id) sp.set("segment_id", params.segment_id);
    if (params?.road_name) sp.set("road_name", params.road_name);
    if (params?.current_speed_kmh !== undefined)
      sp.set("current_speed_kmh", String(params.current_speed_kmh));
    if (params?.free_flow_speed_kmh !== undefined)
      sp.set("free_flow_speed_kmh", String(params.free_flow_speed_kmh));
    if (params?.nearby_incidents !== undefined)
      sp.set("nearby_incidents", String(params.nearby_incidents));
    const qs = sp.toString();
    return requestJson<CongestionForecastResponse>(`/api/v1/predictions${qs ? `?${qs}` : ""}`);
  },

  getMetrics: () => requestJson<SystemMetricsResponse>("/api/v1/metrics"),

  buildWebSocketUrl: () => {
    if (WS_BASE) return `${WS_BASE}/api/v1/live`;
    const proto = window.location.protocol === "https:" ? "wss:" : "ws:";
    return `${proto}//${window.location.host}/api/v1/live`;
  },
};
