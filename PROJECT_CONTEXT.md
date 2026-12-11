# RouteIQ — Persistent Project Context

> **Purpose:** This file is the permanent memory of the RouteIQ project. Any developer or AI assistant resuming work on another device or in a fresh session MUST read this file first before inspecting or editing code.

---

## 1. Project Overview

- **Project Name:** RouteIQ — AI-Powered Real-Time Traffic Intelligence and Dynamic Route Optimization System
- **Objective:** Map-first intelligent navigation platform enabling users to enter source and destination locations, compute traffic-aware routes and alternatives, detect disruptions (closures, accidents, construction, anomalies), rank and explain route recommendations, dynamically reroute around emerging delays, collect moderated crowdsourced incident reports, and predict short-term future congestion (15/30/60 min) using ML.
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
  - **Phase 8 (Verification):** Backend `pytest` suite (12/12 passing), frontend `vitest` suite (3/3 passing), `tsc && vite build` passing, live Vite+FastAPI proxy verification passing.
- **Partially Implemented Features:**
  - Interactive live Chrome UI click-through via `chrome_devtools` MCP was not executed in this environment because `chrome_devtools` failed to launch (`"npx" is not installed or not on PATH`). Live HTTP/Vite proxy checks verified serving and API responses.
  - TomTom Live Mode was verified via unit tests with mocked `httpx` responses (including stale-cache fallback) because no `TOMTOM_API_KEY` is configured locally.
- **Pending Features / Future Enhancements:**
  - Live end-to-end QA with a real TomTom API key (`TOMTOM_API_KEY`) and restricted map tile key (`VITE_TOMTOM_MAP_KEY`).
  - Automated OSMnx road-graph ingestion pipeline (requires installing `osmnx`/`geopandas` when full city-scale local graph routing is enabled).
  - Running `chrome_devtools` visual inspection once `npx` is on system PATH.
- **Known Bugs:** None open in verified unit/integration/build checks.
- **Current Blockers:** No `TOMTOM_API_KEY` configured in environment; `chrome_devtools` MCP unavailable without `npx` on global PATH.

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
- **Frontend:** React 18.3, TypeScript 5.6.3, Vite 5.4.21, Tailwind CSS 3.4.15, MapLibre GL JS 4.7.1, Recharts 2.15.x, Lucide React 0.468.x, Vitest 2.1.9, Testing Library.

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

- **Backend (`backend/.venv/bin/pytest -v`):** **12 passed, 0 failed** (after final edit).
  - `test_api_and_crowdsourcing.py`: REST + SQLite crowdsourced report + duplicate merge + moderation + WebSocket `/api/v1/live`.
  - `test_ml_and_nlp.py`: ML baseline gate + 3 horizons + Isolation Forest suspected anomaly + NLP advisory parser.
  - `test_providers_resilience.py`: Demo provenance, congestion edge cases, rate limiter, TomTom mocked stale-cache fallback, offline error handling.
  - `test_routing_and_reroute.py`: Confirmed closure exclusion, 250m off-corridor filtering, reroute cooldown, NetworkX A* graph routing.
- **Frontend (`npm test`):** **3 passed, 0 failed** (Vitest + Testing Library component/formatter tests).
- **Frontend Build (`npm run build`):** `tsc && vite build` **succeeded (0 errors)**, built `dist/` in 2.70s.
- **Live Server Proxy Check:** Verified live Vite (`127.0.0.1:5173`) proxying `/api/v1/health` and `POST /api/v1/routes` to Uvicorn (`127.0.0.1:8000`), confirming 4 routes returned with `US-101 / Central Expressway (Direct)` marked `Blocked — Confirmed Road Closure` and `I-280 / Parallel Bypass Corridor` recommended.
- **Untested / Blocked:** Visual Chrome DevTools E2E browser click-through was blocked because `chrome_devtools` MCP requires `npx` on system PATH. Live TomTom API calls require user-supplied `TOMTOM_API_KEY`.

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

- **Last Updated:** 2026-12-12T00:32:00+05:30
- **Last Completed Task:** Completed full MVP + AI/ML + Crowdsourcing implementation, ran all backend (`12/12`) and frontend (`3/3` + `tsc && vite build`) tests, verified live Vite-to-FastAPI proxy, and updated project documentation.
- **Files Created or Modified:** Full `backend/`, `frontend/`, `ml/`, `docs/ARCHITECTURE.md`, `scripts/dev.sh`, `docker-compose.yml`, `README.md`, `CHANGELOG.md`, `PROJECT_CONTEXT.md`, `AGENTS.md`, `.env.example`, `.gitignore`.
- **Last Verified Working State:** All backend tests (12/12), frontend tests (3/3), `tsc && vite build`, ML training (`beats_baseline=true` across 15/30/60m), and live Vite+Uvicorn proxy check pass cleanly.
- **Instructions for Resuming Development:** Read `PROJECT_CONTEXT.md`, check `git status` and `git log`, start dev servers with `./scripts/dev.sh` (ensure `~/.local/node/bin` is in `PATH`), and continue from Section 12.
