# RouteIQ — AI-Powered Real-Time Traffic Intelligence and Dynamic Route Optimization System

RouteIQ is a map-first intelligent navigation platform that combines live traffic feeds (via TomTom APIs, or an independent deterministic **Demo Mode — Simulated Data** when no API key is configured), independent route ranking and dynamic rerouting, anomaly detection, NLP advisory extraction, moderated crowdsourced incident reporting, and ML short-term congestion forecasting.

## Key Capabilities

- **Map-First Navigation UI:** Responsive desktop & mobile layout built with React, TypeScript, Vite, Tailwind CSS, MapLibre GL JS, Lucide React, and Recharts.
- **Explicit Data Provenance:** Distinguishes `Live Verified — TomTom`, `Demo Mode — Simulated Data`, `Stale Cached Data`, `Unverified User Report`, `Suspected Disruption` (Isolation Forest), and `ML Predicted`.
- **Resilient TomTom Provider (`backend/app/providers/tomtom.py`):** Integrates TomTom Search v2, Routing v1, Traffic Flow Segment v4, and Traffic Incident Details v5 with timeouts, exponential backoff retries, sliding-window rate limiting, singleflight request deduplication, and stale-cache fallback.
- **Intelligent Routing Engine (`backend/app/routing/`):**
  - Supports `balanced`, `fastest`, `shortest`, and `least_congested` preferences.
  - Excludes confirmed road closures while avoiding false rejections from off-corridor incidents (250m polyline intersection check).
  - Avoids double-counting provider-included traffic delays and generates plain-English recommendation explanations.
  - Evaluates dynamic reroutes with configurable cooldown (`90s`) and savings thresholds (`120s`), pushed over `WS /api/v1/live`.
  - Includes a custom directed road network router (`backend/app/routing/graph_router.py`) using NetworkX Dijkstra & A* respecting one-way edges and turn restrictions.
- **AI & ML Modules (`ml/`, `backend/app/ml/`):**
  - **Congestion Forecasting (15 / 30 / 60 min):** XGBoost regressors trained on a clearly labelled 30-day synthetic urban traffic dataset with chronological splits (70/15/15) and gated behind outperforming a persistence baseline on MAE and RMSE.
  - **Anomaly Detection:** Isolation Forest flagging sudden speed drops strictly as *Suspected Disruption — Unconfirmed*.
  - **NLP Advisory Parser:** Extracts road name, incident category, location, severity, and time window from official advisory text.
- **Crowdsourced Reporting (`backend/app/services/crowdsource.py`):** Privacy-rounded coordinates (~110m), Haversine duplicate corroboration, TTL expiry, and moderation workflow.

## Quick Start

### 1. Environment Configuration
```bash
cp .env.example .env
# Optional: set TOMTOM_API_KEY=<your-backend-key> for Live Verified mode
# Leave blank to run in Demo Mode — Simulated Data
```

### 2. Backend Setup & ML Training
```bash
python3 -m venv backend/.venv
backend/.venv/bin/pip install -r backend/requirements.txt

# (Optional) Train/refresh ML artifacts (already pre-generated in ml/models/)
backend/.venv/bin/python ml/training/train_models.py

# Start FastAPI server (Swagger UI at http://127.0.0.1:8000/docs)
cd backend && .venv/bin/uvicorn app.main:app --host 127.0.0.1 --port 8000
```

### 3. Frontend Setup
```bash
cd frontend
npm install
npm run dev
```
Open `http://127.0.0.1:5173/`.

### 4. Docker Compose (PostgreSQL + PostGIS + Redis)
```bash
docker compose up --build
```

## Testing & Verification
```bash
# Backend unit & integration tests (12 tests)
cd backend && .venv/bin/pytest -v

# Frontend unit & component tests + production build
cd frontend && npm test && npm run build
```

See [PROJECT_CONTEXT.md](./PROJECT_CONTEXT.md) and [docs/ARCHITECTURE.md](./docs/ARCHITECTURE.md) for full architecture and resumption details.
