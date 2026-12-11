"""Integration tests for FastAPI REST endpoints, crowdsourced reporting, and WebSockets."""

from fastapi.testclient import TestClient

from app.core.config import get_settings
from app.main import create_app


def test_end_to_end_rest_and_websocket_flow(monkeypatch):
    monkeypatch.setenv("ROUTEIQ_MODE", "demo")
    get_settings.cache_clear()
    try:
        test_app = create_app()
        with TestClient(test_app) as client:
            # 1. Health
            h = client.get("/api/v1/health")
            assert h.status_code == 200
            assert h.json()["is_demo_mode"] is True

            # 2. Search & Geocode
            s = client.get("/api/v1/search?q=Bengaluru")
            assert s.status_code == 200
            assert len(s.json()["results"]) >= 1

            rg = client.get("/api/v1/reverse-geocode?lat=12.9756&lon=77.6066")
            assert rg.status_code == 200
            assert rg.json()["result"] is not None

            # 3. Routes
            r = client.post(
                "/api/v1/routes",
                json={
                    "origin": {"lat": 12.9756, "lon": 77.6066},
                    "destination": {"lat": 12.9850, "lon": 77.7366},
                    "origin_label": "MG Road, Bengaluru",
                    "destination_label": "ITPL Whitefield",
                    "preference": "balanced",
                    "max_alternatives": 3,
                },
            )
            assert r.status_code == 200
            rdata = r.json()
            assert len(rdata["routes"]) >= 2
            assert rdata["recommended_route_id"] is not None
            assert any(rt["has_confirmed_closure"] for rt in rdata["routes"])

            # 4. Traffic flow, incidents, anomalies, status
            assert client.get("/api/v1/traffic/flow").status_code == 200
            assert client.get("/api/v1/traffic/incidents").status_code == 200
            assert client.get("/api/v1/traffic/anomalies").status_code == 200
            st = client.get("/api/v1/traffic/status")
            assert st.status_code == 200
            assert st.json()["confirmed_closures_count"] >= 1

            # 5. Crowdsourced report + duplicate corroboration + moderation
            rep1 = client.post(
                "/api/v1/incidents/report",
                json={
                    "category": "hazard",
                    "lat": 37.771234,
                    "lon": -122.411234,
                    "road_name": "Market St",
                    "description": "Fallen branch in bike/right lane",
                },
            )
            assert rep1.status_code == 201
            r1_data = rep1.json()
            assert r1_data["report"]["position"]["lat"] == 37.771  # privacy-rounded
            assert r1_data["report"]["provenance"] == "user_unverified"

            rep2 = client.post(
                "/api/v1/incidents/report",
                json={
                    "category": "hazard",
                    "lat": 37.771400,
                    "lon": -122.411300,
                    "description": "Confirmed branch",
                },
            )
            assert rep2.status_code == 201
            assert rep2.json()["merged_with_existing"] is True
            assert rep2.json()["report"]["corroboration_count"] >= 2

            rep_id = rep1.json()["report"]["id"]
            mod = client.patch(
                f"/api/v1/incidents/reports/{rep_id}/moderate",
                json={"status": "approved", "reason": "Verified by operator"},
            )
            assert mod.status_code == 200
            assert mod.json()["status"] == "approved"

            # 6. Metrics & NLP advisory
            assert client.get("/api/v1/metrics").status_code == 200
            adv = client.post(
                "/api/v1/incidents/advisory/parse",
                json={"raw_text": "Road closed on I-280 at 19th Ave due to collision until 17:00."},
            )
            assert adv.status_code == 200
            assert adv.json()["parsed"]["is_road_closure"] is True

            # 7. WebSocket /api/v1/live
            with client.websocket_connect("/api/v1/live") as ws:
                hello = ws.receive_json()
                assert hello["type"] == "connected"
                ws.send_json({"type": "ping"})
                pong = ws.receive_json()
                assert pong["type"] == "pong"
    finally:
        get_settings.cache_clear()
