export type DataProvenance =
  | "live_verified"
  | "demo_simulated"
  | "cached_stale"
  | "user_unverified"
  | "suspected_anomaly"
  | "ml_predicted";

export type CongestionLevel =
  | "clear"
  | "moderate"
  | "heavy"
  | "severe"
  | "closed"
  | "unknown";

export type IncidentCategory =
  | "accident"
  | "road_closure"
  | "construction"
  | "lane_restriction"
  | "traffic_jam"
  | "weather"
  | "hazard"
  | "other";

export type IncidentSeverity = "low" | "moderate" | "high" | "critical";

export type RoutePreference = "fastest" | "shortest" | "least_congested" | "balanced";

export interface Coordinate {
  lat: number;
  lon: number;
}

export interface ProvenanceMetadata {
  mode: string;
  provenance: DataProvenance;
  is_simulated: boolean;
  is_stale: boolean;
  label: string;
  last_refreshed_at: string;
  warning?: string | null;
}

export interface LocationSuggestion {
  id: string;
  name: string;
  freeform_address: string;
  category: string;
  municipality?: string | null;
  country?: string | null;
  position?: Coordinate | null;
  score: number;
}

export interface TrafficFlowSegment {
  segment_id: string;
  road_name: string;
  frc?: string | null;
  current_speed_kmh?: number | null;
  free_flow_speed_kmh?: number | null;
  speed_ratio?: number | null;
  current_travel_time_sec?: number | null;
  free_flow_travel_time_sec?: number | null;
  delay_seconds: number;
  confidence: number;
  road_closure: boolean;
  congestion_level: CongestionLevel;
  coordinates: Coordinate[];
  provenance: DataProvenance;
  observed_at: string;
}

export interface TrafficIncidentItem {
  id: string;
  category: IncidentCategory;
  severity: IncidentSeverity;
  title: string;
  description: string;
  road_name?: string | null;
  from_location?: string | null;
  to_location?: string | null;
  delay_seconds: number;
  is_road_closure: boolean;
  position: Coordinate;
  geometry_points: Coordinate[];
  start_time?: string | null;
  end_time?: string | null;
  provenance: DataProvenance;
  confidence: number;
  verified: boolean;
  source_name: string;
}

export interface AnomalyAlert {
  id: string;
  segment_id: string;
  road_name: string;
  position: Coordinate;
  anomaly_score: number;
  current_speed_kmh: number;
  expected_speed_kmh: number;
  speed_drop_pct: number;
  confidence: number;
  provenance: DataProvenance;
  status_label: string;
  reason: string;
  detected_at: string;
}

export interface RouteSectionTraffic {
  start_point_index: number;
  end_point_index: number;
  congestion_level: CongestionLevel;
  delay_seconds: number;
  speed_kmh?: number | null;
  is_closure: boolean;
}

export interface RouteInstruction {
  index: number;
  maneuver: string;
  message: string;
  street?: string | null;
  route_offset_meters: number;
  travel_time_seconds: number;
  point: Coordinate;
}

export interface RouteOption {
  route_id: string;
  name: string;
  is_recommended: boolean;
  is_available: boolean;
  availability_status: string;
  rank: number;
  score: number;
  distance_meters: number;
  travel_time_seconds: number;
  traffic_delay_seconds: number;
  departure_time: string;
  arrival_time: string;
  congestion_level: CongestionLevel;
  data_confidence: number;
  predicted_extra_delay_seconds: number;
  recommendation_reason: string;
  exclusion_reason?: string | null;
  coordinates: Coordinate[];
  traffic_sections: RouteSectionTraffic[];
  instructions?: RouteInstruction[];
  relevant_incidents: TrafficIncidentItem[];
  has_confirmed_closure: boolean;
  has_suspected_anomaly: boolean;
}

export interface RouteResponse {
  origin: Coordinate;
  destination: Coordinate;
  origin_label: string;
  destination_label: string;
  preference: RoutePreference;
  recommended_route_id?: string | null;
  routes: RouteOption[];
  incidents_in_corridor: TrafficIncidentItem[];
  metadata: ProvenanceMetadata;
}

export interface RerouteDecision {
  should_reroute: boolean;
  trigger_reason?: string | null;
  cooldown_active: boolean;
  cooldown_remaining_seconds: number;
  time_saved_seconds: number;
  new_recommended_route?: RouteOption | null;
  metadata: ProvenanceMetadata;
}

export interface CrowdsourcedReportItem {
  id: string;
  category: IncidentCategory;
  position: Coordinate;
  road_name?: string | null;
  description?: string | null;
  status: "unverified" | "corroborated" | "approved" | "rejected" | "expired";
  provenance: DataProvenance;
  confidence_score: number;
  corroboration_count: number;
  created_at: string;
  expires_at: string;
}

export interface HorizonForecast {
  horizon_minutes: number;
  predicted_speed_kmh: number;
  baseline_persistence_kmh: number;
  free_flow_speed_kmh: number;
  predicted_congestion: CongestionLevel;
  confidence_interval_low: number;
  confidence_interval_high: number;
  model_used: string;
}

export interface CongestionForecastResponse {
  segment_id: string;
  road_name: string;
  current_speed_kmh: number;
  free_flow_speed_kmh: number;
  production_ml_enabled: boolean;
  evaluation_gate_note: string;
  forecasts: HorizonForecast[];
  provenance: DataProvenance;
  generated_at: string;
  metadata: ProvenanceMetadata;
}

export interface SystemMetricsResponse {
  mode: string;
  poll_interval_seconds: number;
  reroute_cooldown_seconds: number;
  reroute_min_savings_seconds: number;
  active_ws_sessions: number;
  api_usage: {
    total_requests: number;
    cache_hits: number;
    cache_misses: number;
    stale_fallbacks: number;
    provider_errors: number;
    rate_limited_count: number;
    avg_latency_ms: number;
  };
  ml_status: {
    model_version: string;
    training_dataset: string;
    trained_at?: string | null;
    production_enabled: boolean;
    horizon_metrics: Array<{
      horizon_minutes: number;
      xgboost_mae: number;
      xgboost_rmse: number;
      persistence_mae: number;
      persistence_rmse: number;
      beats_baseline: boolean;
    }>;
    anomaly_detector_ready: boolean;
  };
}

export interface HealthResponse {
  status: string;
  service: string;
  version: string;
  mode: "live" | "demo";
  is_demo_mode: boolean;
  mode_label: string;
  ml_production_enabled: boolean;
  active_ws_sessions: number;
  timestamp: string;
}

export interface AdvisoryParseResponse {
  parsed: {
    road_name: string;
    incident_type: IncidentCategory;
    location_text: string;
    start_time_text?: string | null;
    expected_end_time_text?: string | null;
    severity: IncidentSeverity;
    source: string;
    confidence: number;
    is_road_closure: boolean;
    extracted_keywords: string[];
    provenance: DataProvenance;
  };
  metadata: ProvenanceMetadata;
}
