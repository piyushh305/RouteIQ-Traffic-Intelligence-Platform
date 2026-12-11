import { useEffect, useRef, useState } from "react";
import { routeiqApi } from "../services/api";
import {
  Coordinate,
  CrowdsourcedReportItem,
  ProvenanceMetadata,
  RerouteDecision,
  RoutePreference,
  TrafficIncidentItem,
} from "../types/routeiq";

interface LiveOptions {
  enabled: boolean;
  origin: Coordinate;
  destination: Coordinate;
  preference: RoutePreference;
  activeRouteId?: string;
  activeTravelTimeSeconds?: number;
  onTrafficUpdate?: (payload: {
    incidents: TrafficIncidentItem[];
    metadata: ProvenanceMetadata;
    reroute?: RerouteDecision | null;
  }) => void;
  onNewReport?: (report: CrowdsourcedReportItem) => void;
}

export function useRouteLive(opts: LiveOptions) {
  const [connected, setConnected] = useState(false);
  const wsRef = useRef<WebSocket | null>(null);
  const onTrafficRef = useRef(opts.onTrafficUpdate);
  const onReportRef = useRef(opts.onNewReport);
  onTrafficRef.current = opts.onTrafficUpdate;
  onReportRef.current = opts.onNewReport;

  useEffect(() => {
    if (!opts.enabled) return;

    let closedByEffect = false;
    let ws: WebSocket;
    try {
      ws = new WebSocket(routeiqApi.buildWebSocketUrl());
      wsRef.current = ws;
    } catch {
      return;
    }

    ws.onopen = () => {
      setConnected(true);
      ws.send(
        JSON.stringify({
          type: "subscribe",
          origin: opts.origin,
          destination: opts.destination,
          preference: opts.preference,
          active_route_id: opts.activeRouteId || "",
          active_travel_time_seconds: opts.activeTravelTimeSeconds || 0,
        })
      );
    };

    ws.onmessage = (event) => {
      try {
        const msg = JSON.parse(event.data);
        if (msg.type === "traffic_update" && onTrafficRef.current) {
          onTrafficRef.current({
            incidents: msg.incidents || [],
            metadata: msg.metadata,
            reroute: msg.reroute,
          });
        } else if (msg.type === "crowdsourced_report" && msg.report && onReportRef.current) {
          onReportRef.current(msg.report);
        }
      } catch {
        // ignore malformed frames
      }
    };

    ws.onclose = () => {
      if (!closedByEffect) setConnected(false);
    };

    ws.onerror = () => {
      setConnected(false);
    };

    return () => {
      closedByEffect = true;
      setConnected(false);
      if (ws.readyState === WebSocket.OPEN || ws.readyState === WebSocket.CONNECTING) {
        ws.close();
      }
    };
  }, [
    opts.enabled,
    opts.origin.lat,
    opts.origin.lon,
    opts.destination.lat,
    opts.destination.lon,
    opts.preference,
    opts.activeRouteId,
    opts.activeTravelTimeSeconds,
  ]);

  return { wsConnected: connected };
}
