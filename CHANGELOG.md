# Changelog

All notable changes to **RouteIQ** will be documented in this file.

## [0.2.6] - 2026-12-12
### Added
- **Auto Route Display & Focus on Origin (Location A):** Selecting an autocomplete result or pressing Enter in Origin/Destination search (`SearchPanel.tsx` + `App.tsx`) automatically computes and displays the route on the map and moves the map camera to Location A (`origin`) at street/city zoom in both `GoogleMapView.tsx` and `MapView.tsx` (while the Fit Routes control remains available for full-corridor bounds).
- **Google Maps-Style Turn-by-Turn Navigation:**
  - Added `RouteInstruction` schema (`backend/app/schemas/routing.py`) and turn-by-turn instruction parsing in `TomTomProvider` (`instructionsType=text`) and `DemoTrafficProvider`.
  - Added `NavigationOverlay.tsx` with top emerald turn banner, maneuver icons, live distance countdown, "Then..." next-step strip, expandable steps drawer, optional voice guidance (`SpeechSynthesis`), live GPS `watchPosition` tracking, **Simulate Drive** preview mode, directional vehicle puck on both Google Maps & MapLibre, live ETA/speed bottom bar, and Exit control.

## [0.2.5] - 2026-12-12
### Added
- **Vercel Services Deployment Config (`vercel.json`):** Configured unified `frontend` (Vite) and `backend` (FastAPI `app/main.py`) deployment under Vercel Services (Beta), with SPA deep-link rewrite and `/api/(.*)` / `/docs` routing.
- Added `/tmp/routeiq.db` SQLite fallback when running on Vercel's read-only filesystem (`config.py`, `session.py`) and inline ML feature fallback (`forecasting.py`) for isolated backend service bundles.

## [0.2.4] - 2026-12-12
### Fixed
- Automatically clamped oversized bounding boxes (`> 8,000 km^2`) in `TomTomProvider.get_traffic_incidents` and split long inter-city route corridors into up to 3 checkpoint bounding boxes (`corridor_incident_bboxes`) so TomTom Incident Details v5 never rejects wide inter-city routes with HTTP 400 (`10,000 km^2` cap).
- Clamped anomaly detection bounding boxes in `frontend/src/App.tsx`.

## [0.2.3] - 2026-12-12
### Added
- **Google Maps Platform Frontend Support:** Installed `@vis.gl/react-google-maps` and added `frontend/src/components/GoogleMapView.tsx` with `google.maps.TrafficLayer`, route polylines, closure dashed lines, custom SVG incident/anomaly/report markers, InfoWindows, dark/light styling, and India region bias.
- Automatically routes Google Maps keys (`VITE_GOOGLE_MAPS_API_KEY`, or `AIza...` keys placed in `VITE_TOMTOM_MAP_KEY`) to `GoogleMapView` so TomTom tile endpoints are never called with a Google Maps key.

## [0.2.2] - 2026-12-12
### Changed
- **India-First Localization:**
  - Set `DEFAULT_COUNTRY_SET=IN` and `DEFAULT_LANGUAGE=en-GB` in `config.py`, `.env.example`, and `tomtom.py` so TomTom Search prioritizes Indian cities, highways, and landmarks.
  - Updated default corridor to **MG Road Metro Station, Bengaluru → ITPL Whitefield, Bengaluru** and added Indian presets across **Bengaluru**, **Delhi NCR (CP → Cyber City Gurugram)**, **Mumbai (CSMT → BKC)**, and **Hyderabad (HITEC City → RGIA)**.
  - Localized `DemoTrafficProvider`, NetworkX road network graph (`graph_router.py`), default traffic bounding boxes, NLP advisory parser (`NH-`, `SH-`, `ORR`, `Marg`, `Flyover`, `Junction`, `Chowk`), and report placeholders for India.

## [0.2.1] - 2026-12-12
### Fixed
- Replaced deprecated `sectionType=tollRoad` with `sectionType=traffic&sectionType=motorway&sectionType=toll` in `backend/app/providers/tomtom.py` (verified live against TomTom Routing API v1).
- Redacted `key=...` query parameter from exception strings in `backend/app/providers/tomtom.py` so API keys are never exposed in logs or error payloads.
- Configured `envDir: ".."` in `frontend/vite.config.ts`, added TomTom traffic tile layer overlay in `frontend/src/components/MapView.tsx`, and added geographic coordinate bias to frontend search autocomplete.
- Isolated `test_end_to_end_rest_and_websocket_flow` in Demo Mode so tests stay deterministic when a live `.env` key is configured.

## [0.2.0] - 2026-12-12
### Added
- **Backend (`backend/app/`):** Complete FastAPI + SQLAlchemy (async SQLite / PostgreSQL+PostGIS) + Alembic + Hybrid TTL/Redis cache + WebSocket server (`/api/v1/live`).
- **Providers (`backend/app/providers/`):** Official TomTom REST v1/v2/v4/v5 client (`tomtom.py`) with retries, sliding-window rate limiting, request deduplication, and stale-cache fallback; deterministic `DemoTrafficProvider` (`demo.py`).
- **Routing (`backend/app/routing/`):** Multi-preference ranking engine (`ranker.py`), 250m corridor intersection geometry (`geometry.py`), cooldown-guarded dynamic rerouting, and NetworkX Dijkstra/A* directed road graph router (`graph_router.py`).
- **AI & ML (`ml/`, `backend/app/ml/`):** 30-day synthetic traffic dataset generator, chronological 70/15/15 XGBoost forecasters (15/30/60 min) beating persistence baseline on MAE & RMSE, Isolation Forest anomaly detector, and NLP official advisory extractor.
- **Crowdsourcing (`backend/app/services/crowdsource.py`):** Privacy-rounded (~110m) hazard reports with Haversine duplicate corroboration, TTL expiry, and moderation endpoints.
- **Frontend (`frontend/src/`):** Map-first React + TypeScript + Vite + Tailwind CSS + MapLibre GL JS + Recharts + Lucide UI with responsive desktop/mobile layout, light/dark modes, route comparison cards, incident drawer, NLP parser view, ML forecast modal, and hazard report modal.
- **Tests & Docs:** 12 backend `pytest` tests, 3 frontend `vitest` tests, `scripts/dev.sh`, `docker-compose.yml`, and `docs/ARCHITECTURE.md`.

### Fixed
- Fixed SQLite naive vs UTC-aware datetime comparison in `services/crowdsource.py` (`_ensure_utc`).
- Fixed macOS `libxgboost.dylib` OpenMP `@rpath/libomp.dylib` loading by linking `sklearn/.dylibs` rpath in local `.venv` and adding `HistGradientBoostingRegressor` fallback in `ml/training/train_models.py`.

## [0.1.0] - 2026-12-12
### Added
- Initialized RouteIQ repository, `AGENTS.md`, `PROJECT_CONTEXT.md`, `.gitignore`, `.env.example`, and `README.md`.
