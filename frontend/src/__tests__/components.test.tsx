import { render, screen, fireEvent } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { TopBar } from "../components/TopBar";
import { SearchPanel } from "../components/SearchPanel";
import { NavigationOverlay } from "../components/NavigationOverlay";
import { formatDistance, formatDuration, provenanceBadge } from "../utils/formatters";
import { RouteOption } from "../types/routeiq";

const DEMO_META = {
  mode: "demo",
  provenance: "demo_simulated" as const,
  is_simulated: true,
  is_stale: false,
  label: "Demo Mode — Simulated Data",
  last_refreshed_at: "2026-12-12T00:00:00Z",
};

const SAMPLE_ROUTES: RouteOption[] = [
  {
    route_id: "r-bypass",
    name: "I-280 / Parallel Bypass Corridor",
    is_recommended: true,
    is_available: true,
    availability_status: "Available",
    rank: 1,
    score: 1.02,
    distance_meters: 22400,
    travel_time_seconds: 1140,
    traffic_delay_seconds: 90,
    departure_time: "2026-12-12T00:00:00Z",
    arrival_time: "2026-12-12T00:19:00Z",
    congestion_level: "clear",
    data_confidence: 0.92,
    predicted_extra_delay_seconds: 0,
    recommendation_reason: "Recommended because it avoids a confirmed road closure.",
    coordinates: [
      { lat: 37.79, lon: -122.39 },
      { lat: 37.62, lon: -122.38 },
    ],
    traffic_sections: [],
    relevant_incidents: [],
    has_confirmed_closure: false,
    has_suspected_anomaly: false,
  },
  {
    route_id: "r-closed",
    name: "US-101 Direct",
    is_recommended: false,
    is_available: false,
    availability_status: "Blocked — Confirmed Road Closure",
    rank: 2,
    score: 9999,
    distance_meters: 19000,
    travel_time_seconds: 1800,
    traffic_delay_seconds: 720,
    departure_time: "2026-12-12T00:00:00Z",
    arrival_time: "2026-12-12T00:30:00Z",
    congestion_level: "closed",
    data_confidence: 0.9,
    predicted_extra_delay_seconds: 0,
    recommendation_reason: "Excluded from recommendation due to confirmed road closure.",
    coordinates: [
      { lat: 37.79, lon: -122.39 },
      { lat: 37.62, lon: -122.38 },
    ],
    traffic_sections: [],
    relevant_incidents: [],
    has_confirmed_closure: true,
    has_suspected_anomaly: false,
  },
];

describe("RouteIQ formatters and UI components", () => {
  it("formats durations, distances, and provenance badges accurately", () => {
    expect(formatDuration(1140)).toBe("19 min");
    expect(formatDuration(3900)).toBe("1 hr 5 min");
    expect(formatDistance(850)).toBe("850 m");
    expect(formatDistance(22400)).toBe("22.4 km");
    expect(provenanceBadge("demo_simulated").label).toBe("Simulated Data");
    expect(provenanceBadge("suspected_anomaly").label).toBe("Suspected Disruption");
  });

  it("displays explicit Demo Mode label in TopBar", () => {
    render(
      <TopBar
        metadata={DEMO_META}
        wsConnected={false}
        loading={false}
        dark={false}
        incidentsCount={3}
        onToggleTheme={vi.fn()}
        onRefresh={vi.fn()}
        onOpenAnalytics={vi.fn()}
        onOpenReportModal={vi.fn()}
        onToggleIncidents={vi.fn()}
      />
    );
    expect(screen.getByText("Demo Mode — Simulated Data")).toBeInTheDocument();
    expect(screen.getByText("3")).toBeInTheDocument();
  });

  it("renders route comparison cards and distinguishes recommended vs blocked", () => {
    const onSelect = vi.fn();
    render(
      <SearchPanel
        originLabel="Ferry Building"
        destinationLabel="SFO"
        origin={{ lat: 37.7955, lon: -122.3937 }}
        destination={{ lat: 37.6213, lon: -122.379 }}
        preference="balanced"
        avoidTolls={false}
        routes={SAMPLE_ROUTES}
        selectedRouteId="r-bypass"
        loading={false}
        error={null}
        geoLoading={false}
        geoError={null}
        onChangeOrigin={vi.fn()}
        onChangeDestination={vi.fn()}
        onSwap={vi.fn()}
        onUseCurrentLocation={vi.fn()}
        onChangePreference={vi.fn()}
        onToggleAvoidTolls={vi.fn()}
        onCalculateRoutes={vi.fn()}
        onSelectRoute={onSelect}
        onCheckReroute={vi.fn()}
        onApplyPreset={vi.fn()}
      />
    );

    expect(screen.getByText("I-280 / Parallel Bypass Corridor")).toBeInTheDocument();
    expect(screen.getByText("Recommended")).toBeInTheDocument();
    expect(screen.getByText("Blocked")).toBeInTheDocument();
    expect(screen.getByText("19 min")).toBeInTheDocument();
    expect(screen.getByText("22.4 km")).toBeInTheDocument();

    fireEvent.click(screen.getByText("US-101 Direct"));
    expect(onSelect).toHaveBeenCalledWith("r-closed");
  });

  it("renders Google Maps-style NavigationOverlay with turn banner and Exit button", () => {
    const onExit = vi.fn();
    render(
      <NavigationOverlay
        route={{
          ...SAMPLE_ROUTES[0],
          instructions: [
            {
              index: 0,
              maneuver: "DEPART",
              message: "Head south on MG Road",
              street: "MG Road",
              route_offset_meters: 0,
              travel_time_seconds: 0,
              point: { lat: 12.9756, lon: 77.6066 },
            },
            {
              index: 1,
              maneuver: "TURN_RIGHT",
              message: "Turn right onto Outer Ring Road",
              street: "Outer Ring Road",
              route_offset_meters: 1200,
              travel_time_seconds: 180,
              point: { lat: 12.96, lon: 77.65 },
            },
          ],
        }}
        currentPosition={{ lat: 12.9756, lon: 77.6066 }}
        currentStepIndex={0}
        simulating={false}
        voiceEnabled={false}
        followCamera={true}
        speedKmh={40}
        gpsTracking={false}
        onToggleSimulating={vi.fn()}
        onToggleVoice={vi.fn()}
        onRecenterFollow={vi.fn()}
        onJumpToStep={vi.fn()}
        onExit={onExit}
      />
    );
    expect(screen.getByText("Turn right onto Outer Ring Road")).toBeInTheDocument();
    expect(screen.getByText("Outer Ring Road")).toBeInTheDocument();
    fireEvent.click(screen.getByText("Exit"));
    expect(onExit).toHaveBeenCalledTimes(1);
  });
});
