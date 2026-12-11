"""Active-session WebSocket connection manager and configurable traffic polling service."""

import asyncio
from dataclasses import dataclass, field
from datetime import datetime, timezone
import logging
from typing import Optional

from fastapi import WebSocket

from app.core.config import Settings
from app.providers.factory import ProviderRegistry
from app.routing.geometry import route_corridor_bbox, sample_polyline_points
from app.routing.ranker import evaluate_reroute, rank_routes
from app.schemas.common import Coordinate
from app.schemas.routing import RerouteCheckRequest, RoutePreference

logger = logging.getLogger(__name__)


@dataclass
class ActiveNavigationSession:
    websocket: WebSocket
    origin: Coordinate
    destination: Coordinate
    preference: RoutePreference = RoutePreference.BALANCED
    active_route_id: str = ""
    active_travel_time_seconds: int = 0
    last_reroute_at: Optional[datetime] = None
    last_polled_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))


class LiveTrafficManager:
    """Polls traffic updates ONLY while active WebSocket navigation clients exist."""

    def __init__(self, settings: Settings, registry: ProviderRegistry) -> None:
        self._settings = settings
        self._registry = registry
        self._sessions: dict[WebSocket, ActiveNavigationSession] = {}
        self._task: Optional[asyncio.Task] = None
        self._lock = asyncio.Lock()

    @property
    def active_connections(self) -> int:
        return len(self._sessions)

    async def register(self, ws: WebSocket, origin: Coordinate, destination: Coordinate, preference: RoutePreference, active_route_id: str = "", active_travel_time_seconds: int = 0) -> None:
        async with self._lock:
            self._sessions[ws] = ActiveNavigationSession(
                websocket=ws,
                origin=origin,
                destination=destination,
                preference=preference,
                active_route_id=active_route_id,
                active_travel_time_seconds=active_travel_time_seconds,
            )
            if self._task is None or self._task.done():
                self._task = asyncio.create_task(self._poll_loop())
        logger.info("Registered live session (%d active)", len(self._sessions))

    async def update_session(self, ws: WebSocket, **kwargs) -> None:
        async with self._lock:
            sess = self._sessions.get(ws)
            if sess is None:
                return
            for key, val in kwargs.items():
                if hasattr(sess, key) and val is not None:
                    setattr(sess, key, val)

    async def unregister(self, ws: WebSocket) -> None:
        async with self._lock:
            self._sessions.pop(ws, None)
            if not self._sessions and self._task is not None and not self._task.done():
                self._task.cancel()
                self._task = None
        logger.info("Unregistered live session (%d remaining)", len(self._sessions))

    async def broadcast_incident(self, payload: dict) -> None:
        async with self._lock:
            sockets = list(self._sessions.keys())
        for ws in sockets:
            try:
                await ws.send_json(payload)
            except Exception:
                await self.unregister(ws)

    async def _poll_loop(self) -> None:
        try:
            while True:
                await asyncio.sleep(self._settings.traffic_poll_interval_seconds)
                async with self._lock:
                    sessions = list(self._sessions.values())
                if not sessions:
                    break
                await asyncio.gather(*(self._refresh_session(s) for s in sessions), return_exceptions=True)
        except asyncio.CancelledError:
            logger.info("Live traffic polling paused (no active sessions)")

    async def _refresh_session(self, session: ActiveNavigationSession) -> None:
        provider = self._registry.get_provider()
        bbox = route_corridor_bbox([session.origin, session.destination])
        try:
            routes, route_meta = await provider.calculate_routes(
                session.origin, session.destination, session.preference
            )
            incidents, inc_meta = await provider.get_traffic_incidents(bbox)
            sample_pts = sample_polyline_points(routes[0].coordinates, max_samples=4) if routes else [session.origin, session.destination]
            flows, _ = await provider.get_traffic_flow(sample_pts)
            ranked, rec_id = rank_routes(routes, session.preference, incidents, [])

            reroute = None
            if session.active_route_id:
                reroute = evaluate_reroute(
                    RerouteCheckRequest(
                        current_route_id=session.active_route_id,
                        current_travel_time_seconds=max(1, session.active_travel_time_seconds or 600),
                        origin=session.origin,
                        destination=session.destination,
                        preference=session.preference,
                        last_reroute_at=session.last_reroute_at,
                    ),
                    ranked,
                    route_meta,
                    self._settings,
                )
                if reroute.should_reroute:
                    session.last_reroute_at = datetime.now(timezone.utc)

            await session.websocket.send_json(
                {
                    "type": "traffic_update",
                    "timestamp": datetime.now(timezone.utc).isoformat(),
                    "recommended_route_id": rec_id,
                    "incidents_count": len(incidents),
                    "flows_count": len(flows),
                    "metadata": inc_meta.model_dump(mode="json"),
                    "incidents": [i.model_dump(mode="json") for i in incidents],
                    "reroute": reroute.model_dump(mode="json") if reroute else None,
                }
            )
        except Exception as exc:
            logger.warning("Session poll refresh failed: %s", exc)
            try:
                await session.websocket.send_json(
                    {
                        "type": "provider_warning",
                        "timestamp": datetime.now(timezone.utc).isoformat(),
                        "message": f"Live traffic refresh warning: {exc}",
                    }
                )
            except Exception:
                await self.unregister(session.websocket)
