"""WebSocket endpoint (/api/v1/live) for active navigation updates and reroute alerts."""

from datetime import datetime, timezone
import logging

from fastapi import APIRouter, WebSocket, WebSocketDisconnect

from app.schemas.common import Coordinate
from app.schemas.routing import RoutePreference

router = APIRouter(tags=["WebSockets"])
logger = logging.getLogger(__name__)


@router.websocket("/live")
async def live_traffic_ws(websocket: WebSocket) -> None:
    await websocket.accept()
    live_manager = websocket.app.state.live_manager

    # Default Indian corridor (MG Road -> ITPL Whitefield, Bengaluru) if client connects before subscribe
    default_origin = Coordinate(lat=12.9756, lon=77.6066)
    default_dest = Coordinate(lat=12.9850, lon=77.7366)

    await live_manager.register(
        ws=websocket,
        origin=default_origin,
        destination=default_dest,
        preference=RoutePreference.BALANCED,
    )

    await websocket.send_json(
        {
            "type": "connected",
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "poll_interval_seconds": websocket.app.state.settings.traffic_poll_interval_seconds,
        }
    )

    try:
        while True:
            msg = await websocket.receive_json()
            msg_type = msg.get("type")
            if msg_type == "subscribe":
                origin_raw = msg.get("origin") or {}
                dest_raw = msg.get("destination") or {}
                if "lat" in origin_raw and "lon" in origin_raw and "lat" in dest_raw and "lon" in dest_raw:
                    pref_raw = msg.get("preference", "balanced")
                    try:
                        pref = RoutePreference(pref_raw)
                    except ValueError:
                        pref = RoutePreference.BALANCED
                    await live_manager.update_session(
                        websocket,
                        origin=Coordinate(lat=float(origin_raw["lat"]), lon=float(origin_raw["lon"])),
                        destination=Coordinate(lat=float(dest_raw["lat"]), lon=float(dest_raw["lon"])),
                        preference=pref,
                        active_route_id=str(msg.get("active_route_id") or ""),
                        active_travel_time_seconds=int(msg.get("active_travel_time_seconds") or 0),
                    )
                    await websocket.send_json(
                        {
                            "type": "subscribed",
                            "timestamp": datetime.now(timezone.utc).isoformat(),
                        }
                    )
            elif msg_type == "ping":
                await websocket.send_json({"type": "pong", "timestamp": datetime.now(timezone.utc).isoformat()})
    except WebSocketDisconnect:
        await live_manager.unregister(websocket)
    except Exception as exc:
        logger.warning("WebSocket closed with error: %s", exc)
        await live_manager.unregister(websocket)
