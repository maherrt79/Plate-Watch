# Plate-Watch

Plate-Watch is a **Local-First Automatic Number Plate Recognition (ANPR)** and situational-awareness platform designed for distributed camera edge nodes, real-time hotlist alerting, and corridor/origin-destination traffic intelligence.

> **Architecture Standard:** **Phase 1A (Local-First MVP)** and **Phase 1B Sprint 1** (Self-Hosted JWT/RBAC, Rate Limiting, Audit Logs, and Real-Time `/ws/alerts` WebSockets) are implemented and runnable locally via Docker Compose, PostgreSQL, FastAPI, React, and Python edge nodes. Remaining Phase 1B–1D, Phase 2, and optional AWS tracks are documented in [spec-driven/tasks.md](./spec-driven/tasks.md).

---

## System Architecture

```mermaid
flowchart LR
    Cam["Camera / Video / Mock Stream"] --> Edge["Edge Device (edge_device/main.py)\nYOLO11 + PaddleOCR + Consensus\nSQLite Queue + 7-Day JPEGs"]
    Edge -->|"POST /api/v1/sightings/\nPOST /api/v1/devices/{id}/heartbeat\n(x-api-key)"| API["FastAPI Backend (backend/)\nFail-Closed Auth · Hotlist Match\nConvoy & SQL LAG() OD Matrix"]
    API <--> DB["PostgreSQL 14+\n(Alembic Migrations)"]
    UI["Command Center UI (web_app/)\nReact 19 · Vite · MUI · Leaflet"] <-->|"/api/v1/*"| API
```

---

## Current Capabilities (Phase 1A)

### 1. Edge ANPR Node (`edge_device/`)
- **Pipeline (`RealVideoProcessor` & `MockVideoProcessor`)**: YOLO11 vehicle and license plate detection, PaddleOCR text recognition, per-track multi-frame positional consensus voting, confidence normalization (`[0.0, 1.0]`), automatic exited-track eviction, and exponential-backoff RTSP/camera stream reconnection.
- **Validation & Modes**: Configurable plate validation (`UK`, `GENERIC`, or custom regex via `plateRegex`), CLI modes (`--mode mock | video | camera`), custom config path (`--config`), and `PLATEWATCH_*` environment overrides.
- **Offline Resilience & Graceful Shutdown**: Background-threaded `CloudClient` using a persistent `requests.Session`, exponential retry backoff, SQLite offline spool (`pending_sightings.db`), periodic device heartbeats, and `SIGTERM` / `SIGINT` clean shutdown.
- **Rolling Local Image Storage**: Saves highest-confidence frame per finalized vehicle pass (`YYYYMMDDHHMMSS_<plate>.jpg`) with 7-day rolling retention (`ImageStorageManager`).

### 2. Backend API (`backend/`)
- **FastAPI + SQLAlchemy 2.1 + `psycopg[binary]`**: Alembic schema management (`0001_initial_schema`, `0002_phase1b_auth_alerts`: `sightings`, `hotlists`, `devices`, `users`, `audit_logs`), `/health` check, sliding-window rate limiting (`429`), and safe CORS exposing `X-Total-Count`.
- **Self-Hosted JWT/RBAC & Device Key Auth (`backend/app/api/deps.py`)**:
  - Human operators authenticate via `POST /api/v1/auth/login` (`scrypt` password hashes in local PostgreSQL `users` table) issuing access/refresh JWTs and enforcing `admin` / `operator` / `viewer` RBAC roles + `audit_logs` tracking.
  - Edge devices authenticate via `x-api-key` checked against SHA-256 `Device.api_key_hash` (`pw_*` keys work in both `USE_MOCK_AUTH=true` and `USE_MOCK_AUTH=false`, while `MOCK_API_KEY` is accepted only when `USE_MOCK_AUTH=true`).
- **Real-Time Alert WebSockets (`/ws/alerts`) & Core REST (`/api/v1`)**:
  - `WS /ws/alerts` authenticated stream (`AlertConnectionManager`) broadcasting hotlist matches (`critical` / `warning` / `info`) and operator acknowledgements (`alert_ack`).
  - `POST /api/v1/auth/{login,refresh,users}`, `GET /api/v1/auth/{me,users,audit-logs}`
  - `POST / GET /api/v1/sightings/`, `POST /api/v1/sightings/{id}/ack`, and `GET /api/v1/sightings/stats`
  - `GET / POST / DELETE /api/v1/hotlists/` (`danger`, `banned`, `info` categories with uniqueness checks)
  - `GET / POST / PATCH / DELETE /api/v1/devices/` and `POST /api/v1/devices/{id}/heartbeat`
  - `GET /api/v1/analytics/convoy` and `GET /api/v1/analytics/od-matrix`

### 3. Command Center Web UI (`web_app/`)
- **Dark Operator UI**: Built with React 19, TypeScript, Vite 7, MUI 7, Tailwind CSS v4, TanStack Query, React Router v7, and route-level code splitting + `ErrorBoundary`.
- **Pages & Routes**:
  - `/login` **Operator Login**: Role-based JWT sign-in (`admin` / `operator` / `viewer`) with automatic token refresh and `ProtectedRoute` guards.
  - `/` **Dashboard**: KPI stats banner, debounced plate/location/UTC-date/category filters with **Clear Filters** reset, and server-paginated `SightingsList`.
  - `/alerts` **Live Feed**: Real-time WebSocket `AlertFeed` (`WS LIVE` / `RECONNECTING` indicator), configurable critical audio chime, browser push notifications, and operator `Acknowledge` controls.
  - `/map` **Map**: Interactive Leaflet Jableh map with grouped markers, `leaflet.heat` density toggle, plate/alert filtering, and numbered vehicle trajectory overlays.
  - `/hotlists` **Hotlists**: Role-gated watchlist management (`admin`/`operator` write, `viewer` read-only) with confirmation dialogs.
  - `/devices` **Devices**: Admin-gated edge device provisioning console, one-time `pw_*` key modal, active/inactive toggle, and deletion.
  - `/analytics` **Analytics**: Convoy Analysis and Origin-Destination Matrix with Start/End date filters (`Clear Dates`).

---

## Repository Structure

| Path | Purpose |
| :--- | :--- |
| `backend/` | FastAPI application, SQLAlchemy models, Alembic migrations, `pytest` suite (`backend/tests/`), `Dockerfile.dev` |
| `edge_device/` | Edge ANPR runtime (`main.py`), `anpr_core/`, `core/`, `transmission/`, `config/device_config.yaml`, `unittest` suite (`edge_device/tests/`) |
| `web_app/` | React + TypeScript Command Center SPA, Vite config, ESLint/TS configs, Node 24 unit tests (`web_app/tests/`) |
| `anpr_source/` | Legacy / standalone ANPR prototypes and sample test media (`anpr_source/tests/`) |
| `spec-driven/` | Canonical engineering docs (`tasks.md`, `design.md`, `Requirements.md`, `ADVANCED_ANALYTICS_SPEC.md`) |
| `docs/archive/` | Historical planning documents retained for reference |
| `docker-compose.yml` | Local stack: PostgreSQL 14 (`db`), Adminer (`8080`), FastAPI (`backend` on `8000`) |
| `deploy_local.sh` | One-command local launcher (Docker stack + Web dev server + Edge mock/config runner) |
| `run_tests.sh` | Unified automated verification script (`all`, `backend`, `edge`, `web`) |

---

## 2-Minute Local Quick Start

1. **Create your local `.env` file** (gitignored):
   ```bash
   cp .env.example .env
   ```
2. **Start Docker**, ensure Docker Desktop or Rancher Desktop is running, then launch all services:
   ```bash
   chmod +x deploy_local.sh run_tests.sh
   ./deploy_local.sh
   ```
3. **Open the local interfaces**:
   - **Command Center UI**: [http://localhost:5173](http://localhost:5173)
   - **FastAPI Interactive Docs (Swagger)**: [http://localhost:8000/docs](http://localhost:8000/docs)
   - **Adminer Database GUI**: [http://localhost:8080](http://localhost:8080) (`PostgreSQL`, Server `db`, User `postgres`, Password `postgres`, DB `platewatch`)
4. **Run the full automated test suite** (does not require Docker running):
   ```bash
   ./run_tests.sh
   ```

For manual startup steps, live `--mode mock` / `--mode video` walkthroughs, and step-by-step **functional testing scenarios** (including API key auth, hotlist alerts, offline SQLite queuing, and analytics verification), see **[LOCAL_DEPLOYMENT.md](./LOCAL_DEPLOYMENT.md)**.

---

## Documentation Index

- **[LOCAL_DEPLOYMENT.md](./LOCAL_DEPLOYMENT.md)** — Complete local setup, manual run instructions, and hands-on functional testing guide
- **[DEPLOYMENT_STRATEGY.md](./DEPLOYMENT_STRATEGY.md)** — Local Private Cloud standard, Raspberry Pi edge deployment, and optional AWS tracks
- **[spec-driven/tasks.md](./spec-driven/tasks.md)** — Master Roadmap & Scrum Backlog (Phase 1A–1D, Phase 2, Future/Optional)
- **[spec-driven/design.md](./spec-driven/design.md)** — System architecture, data models, API contracts, and UI specs
- **[spec-driven/Requirements.md](./spec-driven/Requirements.md)** — Product and non-functional requirements
- **[spec-driven/ADVANCED_ANALYTICS_SPEC.md](./spec-driven/ADVANCED_ANALYTICS_SPEC.md)** — Convoy, OD-Matrix, Routine Analysis, and Stakeout specifications
