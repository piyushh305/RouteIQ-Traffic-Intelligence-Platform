# RouteIQ — Persistent Project Context

> **Purpose:** This file is the permanent memory of the RouteIQ project. Any developer or AI assistant resuming work on another device or in a fresh session MUST read this file first before inspecting or editing code.

---

## 1. Project Overview

- **Project Name:** RouteIQ — AI-Powered Real-Time Traffic Intelligence and Dynamic Route Optimization System
- **Objective:** India-first, map-first intelligent navigation platform enabling users to enter source and destination locations (defaulting to Indian metropolitan corridors with `countrySet=IN` search), compute traffic-aware routes and alternatives, detect disruptions (closures, accidents, construction, anomalies), rank and explain route recommendations, dynamically reroute around emerging delays, collect moderated crowdsourced incident reports, and predict short-term future congestion (15/30/60 min) using ML.
- **Intended Users:** Commuters, fleet/logistics coordinators, and urban mobility operators on desktop and mobile viewports.
- **Core Provenance Rule:** Explicitly distinguishes `live_verified`, `demo_simulated` (`Demo Mode — Simulated Data`), `cached_stale`, `user_unverified`, `suspected_anomaly` (`Suspected Disruption — Unconfirmed`), and `ml_predicted`. Never presents simulated or stale data as verified live data.

---

## 2. Current Project Status

- **Current Development Phase:** Phase 8 — Testing & Documentation Complete (MVP + AI/ML + Crowdsourcing Functional)
- **Completed Features:**
  - **Phase 1 (Foundation):** Git repo, `AGENTS.md`, `PROJECT_CONTEXT.md`, `.env.example`, `.gitignore`, `docker-compose.yml`, `README.md`, `CHANGELOG.md`, Python 3.14 venv (`backend/.venv`), Node 22.14.0 (`~/.local/node/bin`).
  - **Phase 2 (Map & Basic Routing):** MapLibre GL JS interactive map (`MapView.tsx`), search & autocomplete (`/api/v1/search`, `/api/v1/geocode`, `/api/v1/reverse-geocode`), route polylines, ETA/distance, route comparison cards (`SearchPanel.tsx`), geolocation consent (`useGeolocation.ts`).
  - **Phase 3 (Live Traffic Intelligence):** Official TomTom API v1/v2/v4/v5 integration (`tomtom.py`) + deterministic Demo Mode (`demo.py`), traffic flow congestion classification (`analyzer.py`), incident markers, confirmed closure detection, last refresh timestamp, stale-cache fallback.
  - **Phase 4 (Dynamic Route Optimization):** Independent route ranking (`fastest`, `shortest`, `least_congested`, `balanced`), 250m corridor intersection filtering (`geometry.py`), plain-English recommendation explanations, cooldown/threshold-guarded dynamic rerouting (`ranker.py`), WebSocket live stream (`WS /api/v1/live`, `polling.py`), NetworkX Dijkstra/A* custom directed graph router (`graph_router.py`).
  - **Phase 5 (Data Engineering):** Async SQLAlchemy ORM + SQLite local / PostgreSQL+PostGIS Docker support, Alembic migrations (`backend/alembic/`), Hybrid TTL/Redis cache (`cache.py`), rate limiter & singleflight request deduplicator (`rate_limit.py`), structured JSON logging & API usage metrics (`logging.py`).
  - **Phase 6 (Artificial Intelligence):** Synthetic 30-day urban traffic generator (`ml/datasets/generate_synthetic_traffic.py`), chronological 70/15/15 XGBoost forecasters (15/30/60m) beating persistence baseline (`ml/training/train_models.py`, `backend/app/ml/forecasting.py`), Isolation Forest anomaly detector (`anomaly.py`), NLP advisory parser (`nlp_advisory.py`), Recharts forecast & evaluation modal (`PredictionAnalyticsModal.tsx`).
  - **Phase 7 (Crowdsourcing & UX):** Privacy-rounded crowdsourced reporting with Haversine duplicate detection, TTL expiry, moderation (`services/crowdsource.py`, `ReportIncidentModal.tsx`), collapsible `IncidentDrawer.tsx`, light/dark theme (`useTheme.ts`), desktop & mobile responsive layout.
  - **Phase 8 (Verification):** Backend `pytest` suite (12/12 passing), frontend `vitest` suite (3/3 passing), `tsc && vite build` passing, and **Live TomTom API verification passing** (`Search v2`, `Routing v1`, `Traffic Flow v4`, and `Traffic Incidents v5` all returning HTTP 200 live data with `Live Verified — TomTom Traffic`).
- **Partially Implemented Features:**
  - Interactive live Chrome UI click-through via `chrome_devtools` MCP was not executed in this environment because `chrome_devtools` failed to launch (`"npx" is not installed or not on PATH`). Live HTTP/Vite proxy checks verified both Demo Mode and Live TomTom Mode responses.
- **Pending Features / Future Enhancements:**
  - Automated OSMnx road-graph ingestion pipeline (requires installing `osmnx`/`geopandas` when full city-scale local graph routing is enabled).
  - Running `chrome_devtools` visual inspection once `npx` is on system PATH.
- **Known Bugs:** None open in verified unit/integration/build/live checks.
- **Current Blockers:** `chrome_devtools` MCP unavailable without `npx` on global PATH.

---

## 3. System Architecture

```
TomTom Live APIs (v1/v2/v4/v5)  OR  DemoTrafficProvider (Simulated)
        │
        ▼
Provider Integration Layer (HTTPX timeouts, exponential backoff, sliding-window rate limit,
                            singleflight dedup, HybridTTLCache with stale fallback)
        │
        ▼
Traffic Analysis & AI/ML Engine
  ├─ Congestion Classifier (speed ratio + closure + safe null/zero handling)
  ├─ Isolation Forest Anomaly Detector (strictly "Suspected Disruption — Unconfirmed")
  ├─ XGBoost 15/30/60m Forecaster (gated on beating persistence baseline MAE/RMSE)
  └─ NLP Advisory Parser (structured extraction from official advisory text)
        │
        ▼
Routing & Ranking Engine (250m corridor intersection, closure exclusion, preference weighting,
                          plain-English reasons, cooldown-guarded rerouting, NetworkX A*/Dijkstra)
        │
        ▼
FastAPI REST + WebSocket Server (/api/v1/*, /api/v1/live) + SQLAlchemy/Alembic Persistence
        │
        ▼
React + TypeScript + Vite + Tailwind + MapLibre GL JS + Recharts Frontend
```

---

## 4. Technology Stack

- **Local Verified Runtime:** macOS Darwin (arm64), Python 3.14.3 (`backend/.venv`), Node.js v22.14.0 (`~/.local/node/bin`), npm 10.9.2, Git.
- **Backend:** FastAPI 0.167.0, Uvicorn 0.56.0, Pydantic 2.14.4, pydantic-settings 2.16.4, HTTPX 0.29.0, SQLAlchemy 2.1.10 (`aiosqlite` + `greenlet`), Alembic 1.20.1, Redis 8.2.0, WebSockets 17.4, Pytest 9.2.0.
- **AI/ML & Geospatial:** NumPy 2.5.5, Pandas 3.1.2, Scikit-learn 1.10.0, XGBoost 3.4.1, NetworkX 3.7, Shapely 2.2.0, Joblib 1.6.0.
- **Frontend:** React 18.3, TypeScript 5.6.3, Vite 5.4.21, Tailwind CSS 3.4.15, MapLibre GL JS 4.7.1, `@vis.gl/react-google-maps` (Google Maps JS API), Recharts 2.15.x, Lucide React 0.468.x, Vitest 2.1.9, Testing Library.

---

## 5. Repository Structure

- `AGENTS.md` — Permanent rules for all developers/AI assistants.
- `PROJECT_CONTEXT.md` — This persistent memory file.
- `README.md`, `CHANGELOG.md`, `docs/ARCHITECTURE.md` — Documentation.
- `.env.example`, `.gitignore`, `docker-compose.yml`, `scripts/dev.sh` — Config & orchestration.
- `backend/app/main.py` — FastAPI entry point & lifespan.
- `backend/app/core/` — `config.py`, `logging.py`, `cache.py`, `rate_limit.py`.
- `backend/app/database/` — `session.py`, `models.py` + `backend/alembic/`.
- `backend/app/schemas/` — `common.py`, `search.py`, `traffic.py`, `routing.py`, `ml.py`, `reports.py`.
- `backend/app/providers/` — `base.py`, `tomtom.py`, `demo.py`, `factory.py`.
- `backend/app/traffic/` — `analyzer.py`, `polling.py`.
- `backend/app/routing/` — `geometry.py`, `ranker.py`, `graph_router.py`.
- `backend/app/ml/` — `forecasting.py`, `anomaly.py`, `nlp_advisory.py`.
- `backend/app/services/` — `crowdsource.py`.
- `backend/app/api/v1/` — `health.py`, `search.py`, `routing.py`, `traffic.py`, `incidents.py`, `predictions.py`, `ws.py`, `router.py`.
- `backend/tests/` — `conftest.py`, `test_providers_resilience.py`, `test_routing_and_reroute.py`, `test_ml_and_nlp.py`, `test_api_and_crowdsourcing.py`.
- `ml/` — `datasets/generate_synthetic_traffic.py`, `preprocessing/features.py`, `training/train_models.py`, `models/` (`xgb_15m.joblib`, `xgb_30m.joblib`, `xgb_60m.joblib`, `isolation_forest.joblib`, `model_metadata.json`).
- `frontend/src/` — `App.tsx`, `types/routeiq.ts`, `services/api.ts`, `utils/formatters.ts`, `hooks/` (`useGeolocation.ts`, `useTheme.ts`, `useRouteLive.ts`), `components/` (`TopBar.tsx`, `MapView.tsx`, `SearchPanel.tsx`, `IncidentDrawer.tsx`, `PredictionAnalyticsModal.tsx`, `ReportIncidentModal.tsx`, `NotificationToast.tsx`), `__tests__/components.test.tsx`.

---

## 6. API Integrations

- **TomTom Routing API v1:** `GET /routing/1/calculateRoute/{orig}:{dest}/json` (`traffic=true`, `routeType`, `maxAlternatives`, `sectionType=traffic,motorway,tollRoad`, `computeTravelTimeFor=all`).
- **TomTom Traffic Flow Segment Data API v4:** `GET /traffic/services/4/flowSegmentData/absolute/10/json` (`point`, `unit=KMPH`).
- **TomTom Traffic Incident Details API v5:** `GET /traffic/services/5/incidentDetails` (`bbox`, `fields`, `timeValidityFilter=present`).
- **TomTom Search API v2:** `GET /search/2/search/{query}.json` (`typeahead=true`), `GET /search/2/reverseGeocode/{lat},{lon}.json`.
- **Internal REST + WS API:**
  - `GET /api/v1/health`, `GET /api/v1/search`, `GET /api/v1/geocode`, `GET /api/v1/reverse-geocode`
  - `POST /api/v1/routes`, `POST /api/v1/routes/reroute-check`, `POST /api/v1/routes/graph`, `GET /api/v1/routes/graph/nodes`
  - `GET /api/v1/traffic/flow`, `GET /api/v1/traffic/incidents`, `GET /api/v1/traffic/anomalies`, `GET /api/v1/traffic/status`
  - `POST /api/v1/incidents/report`, `GET /api/v1/incidents/reports`, `PATCH /api/v1/incidents/reports/{id}/moderate`, `POST /api/v1/incidents/advisory/parse`
  - `GET /api/v1/predictions`, `GET /api/v1/metrics`, `WS /api/v1/live`

---

## 7. Database Architecture

- **Tables:** `traffic_observations`, `traffic_incidents`, `crowdsourced_reports`, `route_calculations`, `ml_model_registry`, `api_usage_logs`.
- **Migrations:** Alembic initial migration `backend/alembic/versions/0001_initial.py`.
- **Local vs Production:** Defaults to SQLite (`sqlite+aiosqlite:///./routeiq.db`) for zero-dependency execution; switches cleanly to PostgreSQL/PostGIS (`postgresql+asyncpg://...`) + Redis via `docker-compose.yml`.

---

## 8. Implementation Decisions

1. **MapLibre GL JS directly:** Avoids legacy TomTom v6 SDK lock-in; works out of the box in Demo Mode with CARTO/OSM tiles and supports TomTom map tiles when `VITE_TOMTOM_MAP_KEY` is provided.
2. **macOS XGBoost OpenMP handling:** `xgboost` 3.4.1 requires `libomp.dylib`. Locally we linked `@loader_path/../../sklearn/.dylibs` on `backend/.venv/.../libxgboost.dylib` AND added a `HistGradientBoostingRegressor` fallback in `ml/training/train_models.py` so fresh setups without `brew install libomp` never crash.
3. **Chronological ML Evaluation Gate:** Trained on 30-day synthetic urban traffic (25,920 rows total; 18,120 train / 3,882 val / 3,882 test) with chronological split (`70/15/15`):
   - 15m: XGB MAE `4.087` vs Persistence `4.756` | RMSE `6.003` vs `7.094` (beats baseline)
   - 30m: XGB MAE `4.879` vs Persistence `6.506` | RMSE `7.100` vs `9.429` (beats baseline)
   - 60m: XGB MAE `5.151` vs Persistence `8.753` | RMSE `7.446` vs `12.097` (beats baseline)
4. **Vercel Services Deployment (`vercel.json`):** Configured unified `frontend` (Vite) and `backend` (FastAPI `app/main.py` on Fluid Compute) under Vercel Services (Beta), with `/tmp/routeiq.db` SQLite fallback on Vercel (`VERCEL=1`) and inline ML feature fallback in `forecasting.py`.

---

## 9. Environment Setup

- **macOS / Linux:**
  1. `python3 -m venv backend/.venv && backend/.venv/bin/pip install -r backend/requirements.txt`
  2. (If macOS without Homebrew `libomp`): `install_name_tool -add_rpath "@loader_path/../../sklearn/.dylibs" backend/.venv/lib/python3.*/site-packages/xgboost/lib/libxgboost.dylib` or `brew install libomp`
  3. `cd frontend && npm install`
  4. Start both: `./scripts/dev.sh` (or run `uvicorn` and `npm run dev` separately)
- **Windows:** Create venv with `python -m venv backend\.venv`, install `requirements.txt`, run `uvicorn app.main:app --host 127.0.0.1 --port 8000` in `backend`, and `npm run dev` in `frontend`.
- **Docker:** `docker compose up --build` (brings up PostGIS 16-3.4, Redis 7, Backend, Frontend).

---

## 10. Current Testing Status

- **Verified Post-Move (`0.2.6`):**
  - Backend `pytest` (`/Users/piyushyadav/Desktop/rerouter/backend/.venv/bin/python -m pytest backend/tests`): `13 passed, 0 failed` (2.29s). *(Note: `.venv/bin/pytest` script shebang still points to pre-move path; run via `backend/.venv/bin/python -m pytest` or recreate `.venv`.)*
  - Frontend `vitest` (`npm test`): `4 passed, 0 failed` (including `NavigationOverlay` test).
  - Frontend production build (`npm run build` / `tsc && vite build`): succeeded cleanly in 2.63s.
- **Prior Baseline Verification (`0.2.4` / commit `e7d096a`):**
  - Live TomTom India verification passed across Bengaluru, Delhi NCR, Mumbai, and Jodhpur → New Delhi (`shortest`).
  - Live Vercel Services deploy (`dpl_3KJSae3hvGbV1PZkczLHT58FePed`) reached `READY` (`https://rerouter-nine.vercel.app`).

---

## 11. Known Issues and Technical Debt

- `chrome_devtools` MCP server could not launch because `npx` was not on global PATH (Node 22 was installed locally under `~/.local/node/bin`).
- Frontend bundle triggers Vite chunk-size warning (~1.4 MB single chunk due to MapLibre + Recharts); can add `manualChunks` code-splitting in `vite.config.ts` later.
- Local `.db` file (`backend/routeiq.db`) is created during local runs and excluded by `.gitignore`.

---

## 12. Next Development Tasks

1. Add a real `TOMTOM_API_KEY` (and optional domain-restricted `VITE_TOMTOM_MAP_KEY`) to `.env` to verify Live Verified TomTom responses end to end.
2. Open `http://127.0.0.1:5173/` in a local browser (or add `~/.local/node/bin` to system PATH so `npx` is available to `chrome_devtools` MCP) for visual QA across desktop and mobile viewports.
3. Optional: Configure `vite.config.ts` `manualChunks` for MapLibre and Recharts to reduce initial JS bundle size.
4. Optional: Add OSMnx road graph import script for custom city-scale offline graph routing where map data licenses permit.

---

## 13. Session Handover

- **Last Updated:** 2026-12-12T09:30:00+05:30
- **Last Completed Task:** Recovered `NavigationOverlay.tsx` into `~/Desktop/rerouter`, implemented focus-on-origin (`Location A`) map camera behavior on route search (`GoogleMapView.tsx`, `MapView.tsx`), and verified all backend (`13 passed`) and frontend (`4 passed`, `tsc && vite build`) suites cleanly.
- **Files Created or Modified (Uncommitted in `~/Desktop/rerouter`):** `vercel.json`, `.vercelignore`, `backend/app/core/config.py`, `backend/app/database/session.py`, `backend/app/ml/forecasting.py`, `backend/app/schemas/routing.py`, `backend/app/providers/tomtom.py`, `backend/app/providers/demo.py`, `frontend/src/types/routeiq.ts`, `frontend/src/utils/formatters.ts`, `frontend/src/components/NavigationOverlay.tsx`, `frontend/src/components/SearchPanel.tsx`, `frontend/src/components/GoogleMapView.tsx`, `frontend/src/components/MapView.tsx`, `frontend/src/App.tsx`, `frontend/src/__tests__/components.test.tsx`, `CHANGELOG.md`, `PROJECT_CONTEXT.md`.
- **Last Verified Working State:** Post-move `0.2.6` verified locally (`13` backend tests + `4` frontend tests + `tsc && vite build` passing). Prior deployed baseline `dpl_3KJSae3hvGbV1PZkczLHT58FePed` is live at `https://rerouter-nine.vercel.app`.
- **Latest Map & Navigation Update:** Updated `GoogleMapView.tsx` and `MapView.tsx` so searching Location A -> Location B moves/centers the map onto Location A (`origin`) while displaying the routes, alongside the Google Maps-style turn-by-turn navigation system (`NavigationOverlay.tsx`).
- **Instructions for Resuming Development:** Open `/Users/piyushyadav/Desktop/rerouter` as workspace, commit and push to trigger Vercel Git auto-deploy (`git add -A && git commit && git push`).
