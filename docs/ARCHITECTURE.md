# RouteIQ System Architecture & Deployment Guide

## 1. End-to-End Pipeline

1. **Provider Layer (`backend/app/providers/`):**
   - `TomTomProvider` (`tomtom.py`) wraps official TomTom Search v2, Routing v1, Traffic Flow Segment v4, and Traffic Incident Details v5 APIs with `httpx.AsyncClient` timeouts, exponential-backoff retries, sliding-window rate limiting, singleflight request deduplication, TTL + stale caching, and API usage tracking.
   - `DemoTrafficProvider` (`demo.py`) provides deterministic, clearly labelled `"Demo Mode — Simulated Data"` fixtures when `TOMTOM_API_KEY` is unset or `ROUTEIQ_MODE=demo`.
2. **Traffic Analysis & AI/ML (`backend/app/traffic/`, `backend/app/ml/`):**
   - Speed-ratio congestion classification handling zero/missing/invalid speeds and road closures.
   - Isolation Forest (`anomaly.py`) detects sudden speed drops and flags them strictly as *Suspected Disruption — Unconfirmed*.
   - XGBoost congestion forecaster (`forecasting.py`) predicts 15/30/60-minute speeds and is gated behind chronological evaluation against a persistence baseline (`MAE` & `RMSE`).
   - NLP Advisory Parser (`nlp_advisory.py`) extracts structured road, incident type, severity, and time windows from official advisory text.
3. **Intelligent Routing & Dynamic Rerouting (`backend/app/routing/`):**
   - Geometric corridor intersection (`250m` polyline proximity) prevents off-corridor incidents from falsely disqualifying routes.
   - Confirmed road closures are strictly excluded from recommendations.
   - Multi-preference ranking (`fastest`, `shortest`, `least_congested`, `balanced`) generates plain-English explanations without double-counting provider-embedded traffic delays.
   - Cooldown- and savings-threshold-guarded rerouting triggers via REST or `WS /api/v1/live`.
   - `RoadNetworkGraph` (`graph_router.py`) implements Dijkstra and A* on a directed NetworkX graph respecting one-way streets, access flags, and turn restrictions.
4. **Crowdsourcing & Persistence (`backend/app/services/crowdsource.py`, `backend/app/database/`):**
   - Privacy-rounded coordinates (`~110m`), Haversine duplicate merging/corroboration, TTL expiry, and moderation endpoints.
   - Dual SQLAlchemy support: SQLite (`aiosqlite`) out of the box locally, PostgreSQL + PostGIS + Redis via `docker-compose.yml`.

## 2. Data Licensing & Privacy

- `TOMTOM_API_KEY` stays strictly on the backend. If a map tile key is configured for the frontend (`VITE_TOMTOM_MAP_KEY`), it must be a separate domain-restricted browser key.
- Proprietary TomTom traffic responses are cached only for short-term operational TTLs and are **not** used to train ML models. ML models train exclusively on the synthetic dataset in `ml/datasets/`.
- User geolocation requires explicit browser consent and is never stored as location history; crowdsourced hazard reports store 3-decimal rounded coordinates.
