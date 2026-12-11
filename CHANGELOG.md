# Changelog

All notable changes to **RouteIQ** will be documented in this file.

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
