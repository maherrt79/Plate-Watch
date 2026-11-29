# Plate-Watch System Design Document

> **Architecture Standard:** **Local Private Cloud ("The Local-First Standard")** in Phase 1. Hybrid and AWS Cloud deployments are documented in the **Future / Optional** section at the end.  
> **Related Docs:** [Master Roadmap](./tasks.md) · [Requirements](./Requirements.md) · [Advanced Analytics Spec](./ADVANCED_ANALYTICS_SPEC.md) · [Deployment Strategy](../DEPLOYMENT_STRATEGY.md)

---

## 1. Overview

Plate-Watch is a distributed Automatic Number Plate Recognition (ANPR) and vehicle intelligence platform built around three components:

1. **Edge Device (`edge_device/`)**: Local Python/CV units (Raspberry Pi 4 / Linux edge nodes) running real-time vehicle tracking, license plate detection, OCR, local representative image capture, and resilient store-and-forward transmission.
2. **Local Private Cloud Backend (`backend/`)**: Containerized FastAPI + PostgreSQL 16 API server providing authenticated sighting ingestion, hotlist alerting, device registry management, and traffic analytics.
3. **Web Application (`web_app/`)**: Dark "Command Center" React + TypeScript browser interface for live alert monitoring, interactive mapping, paginated search, hotlist & device administration, and analytics.

---

## 2. Technology Stack (Phase 1: Local-First Standard)

### Edge Device (`edge_device/`)
- **Hardware Target**: Raspberry Pi 4 (4GB+ RAM, 64-bit OS) or x86_64 edge host
- **Language & Runtime**: Python 3.12+ (`venv` with pinned `edge_device/requirements.txt`)
- **Computer Vision & AI**:
  - `OpenCV 4.x` (`opencv-python-headless`) for video capture (local file, USB/Pi camera, RTSP)
  - `Ultralytics YOLO11` (`yolo11n.pt` vehicle detection + tracking; `yolo11n-plate.pt` / custom trained `yolo11n-syria-plate.pt` for plate localization)
  - `PaddleOCR` (with custom Syrian plate OCR fine-tuning & Arabic-Indic numeral normalization in Phase 1C)
  - `ONNX / NCNN` export path for low-latency ARM64 inference on Raspberry Pi 4 (`PW-202`, `PW-206`)
- **Validation & Consensus**: Pluggable multi-region plate validator architecture (UK & Generic/Regex implemented; Syrian/MENA & EU in Phase 1C), resolution/confidence-weighted voting, positional character consensus
- **Resilience & Storage**: Asynchronous `CloudClient` with `requests.Session`, exponential backoff retries, local SQLite offline queue (`pending_sightings.db`), and local 7-day rolling JPEG archival (`ImageStorageManager`)
- **Process Supervision**: `systemd` unit (`edge_device/plate-watch.service`)

### Local Private Cloud Backend (`backend/`)
- **Framework**: FastAPI (Python 3.12+) on Uvicorn
- **Database**: Containerized **PostgreSQL 16** (standard relational tables with composite indexes in Phase 1D; TimescaleDB hypertables as an optional scale-up trigger beyond ~10M sightings)
- **ORM & Migrations**: SQLAlchemy 2.x + Alembic (`backend/alembic/versions/0001_initial_schema.py`)
- **Validation**: Pydantic v2 + `pydantic-settings`
- **Authentication & Security**:
  - **Edge Devices (Implemented)**: Fail-closed `x-api-key` verification against SHA-256 `Device.api_key_hash` in PostgreSQL (with `USE_MOCK_AUTH=true` dev toggle)
  - **Web Operators (Phase 1B — `PW-104`)**: Self-hosted FastAPI JWT (access + refresh tokens) backed by a local PostgreSQL `users` table with Argon2/bcrypt password hashes and RBAC (`admin`, `operator`, `viewer`)
- **Real-Time Alerts (Phase 1B — `PW-101`)**: FastAPI WebSockets (`/ws/alerts`) broadcasting hotlist matches in real time
- **Gateway & Remote Access (Phase 1D)**: Nginx reverse proxy with TLS/HTTPS + WebSocket upgrades; **Tailscale** ("Virtual Cable") for zero-port-forwarding remote access and edge-to-server connectivity

### Web Application (`web_app/`)
- **Framework & Build**: React 19 + TypeScript 5.9 + Vite 7 (route-level lazy loading + `manualChunks`)
- **UI & Styling**: Material UI (MUI v7) + Tailwind CSS v4 (Command Center dark "Void" aesthetic)
- **State & Routing**: TanStack Query v5 + React Router v7 + Axios
- **Mapping**: Leaflet + `react-leaflet` + `leaflet.heat` (dark CartoDB tiles, grouped markers, heatmap layer, numbered vehicle trajectories)
- **Resilience**: React `ErrorBoundary`, global Axios error formatting (`formatApiError`), toast notifications

---

## 3. System Architecture

### 3.1 Local Development Architecture (Active)

Developers run the full stack offline on one machine using `deploy_local.sh` or Docker Compose:
- **Docker Compose (`docker-compose.yml`)**: `db` (PostgreSQL with `pg_isready` healthcheck), `backend` (FastAPI with reload + `USE_MOCK_AUTH=true`), `adminer` (DB UI on `:8080`).
- **Host Processes**: `web_app` Vite dev server (`:5173`) and `edge_device/main.py` in `MOCK`, `VIDEO`, or `WEBCAM` mode.

### 3.2 Local Private Cloud Architecture (Phase 1 Production Standard)

All services run on a dedicated self-hosted server (e.g., Intel NUC / Ubuntu Server) on the local LAN or private Tailscale Tailnet—ensuring full data sovereignty, sub-second dashboard updates, and zero recurring cloud bills.

```mermaid
graph TD
    subgraph "Edge Layer (1-20 Cameras)"
        Edge1["Raspberry Pi Edge 1 (YOLO11 + Syrian OCR + SQLite Queue)"]
        EdgeN["Raspberry Pi Edge N (Local 7-Day JPEG Store)"]
    end

    subgraph "Local Private Cloud Server (Docker Compose Prod)"
        Nginx["Nginx Reverse Proxy (TLS + WS Upgrade)"]
        API["FastAPI Backend (REST + /ws/alerts + Local JWT/RBAC)"]
        Web["Static Web App Container (React 19 Build)"]
        DB[("PostgreSQL 16 (Composite Indexes)")]
        Backup["Nightly pg_dump (30-Day Rotation)"]
    end

    subgraph "Operators (LAN / Tailscale VPN)"
        Op["Operator Browser (Command Center UI)"]
    end

    Edge1 -->|"HTTPS POST + x-api-key"| Nginx
    EdgeN -->|"HTTPS POST + x-api-key"| Nginx
    Op -->|"HTTPS + JWT / WSS"| Nginx
    Nginx --> Web
    Nginx --> API
    API --> DB
    DB --> Backup
```

*See [DEPLOYMENT_STRATEGY.md](../DEPLOYMENT_STRATEGY.md) for hardware sizing, backup procedures, and Phase 2 server-side RAID image storage.*

---

## 4. Component Design & Implemented Structure

### 4.1 Edge Device (`edge_device/`)

```text
edge_device/
├── anpr_core/
│   ├── config.py                # Feature flags, plate formats, shared OCR correction maps
│   ├── core_logic.py            # Plate cleaning/validation, VehicleTracker (voting + eviction)
│   ├── paddle_reader.py         # PaddleOCR wrapper + logic layer
│   ├── vehicle_detector.py      # YOLO11 vehicle detection + ByteTrack/BoT-SORT tracking
│   └── yolo_plate_detector.py   # YOLO11 license plate bounding-box detector
├── config/
│   └── device_config.yaml       # Location ID, endpoint, models, plateFormat, retention
├── core/
│   ├── image_storage.py         # ImageStorageManager (YYYYMMDDHHMMSS_<plate>.jpg + pruning)
│   └── video_processor.py       # MockVideoProcessor & RealVideoProcessor (reconnect backoff)
├── models/                      # Local .pt / ONNX / NCNN weights (versioned externally in 1C)
├── tests/
│   └── test_edge_core.py        # unittest suite (tracker, consensus, storage, CloudClient)
├── transmission/
│   └── cloud_client.py          # Async worker, requests.Session, backoff, SQLite queue, heartbeats
├── main.py                      # Entry point (CLI + PLATEWATCH_* env overrides)
├── plate-watch.service          # Systemd unit template
└── requirements.txt             # Pinned Python dependencies
```

#### Edge Data Flow
1. Frame captured from local video, webcam, or RTSP stream (live disconnects recover with capped exponential backoff `1s -> 30s`).
2. `VehicleDetector` detects and tracks vehicles (`track_id`) every `frameSkipRate` frames.
3. `YoloPlateDetector` localizes the license plate inside each vehicle crop (`10%` padding clamped to crop bounds).
4. `PaddleLicenseReader` extracts plate text; `validate_and_clean_plate` normalizes and validates text per configured `plateFormat`.
5. `VehicleTracker` accumulates reads and keeps the highest-confidence `best_frame` per `track_id`.
6. When a vehicle leaves the frame (`> 15` unseen frames), `VehicleTracker` finalizes the plate using resolution- and confidence-weighted voting (+ positional character consensus for fixed-length formats), computes normalized confidence in `[0.0, 1.0]`, and **evicts** the track from memory.
7. `ImageStorageManager` writes `best_frame` locally as `YYYYMMDDHHMMSS_<plate>.jpg` (pruning JPEGs older than `imageRetentionDays`, default 7).
8. `CloudClient` enqueues the JSON sighting onto its background worker thread (retried with exponential backoff, persisted to SQLite `pending_sightings.db` during outages, drained FIFO on recovery) and emits periodic device heartbeats when `deviceId` is configured.

#### Syrian License Plate ML Training & Deployment Pipeline (Phase 1C — `PW-206`)
Because standard generic/UK models underperform on Syrian plates (distinct aspect ratios, governorate codes, legacy vs. modern layouts, and Arabic-Indic `٠–٩` vs. Western `0–9` digits), Phase 1C introduces a dedicated offline training pipeline:
1. **Dataset Curation**: Collect and annotate 1,000–3,000+ Syrian plate images covering day/night lighting, headlight glare, oblique angles, and legacy/modern plate types (train/val/test split).
2. **Stage 1 — Detector Fine-Tuning**: Fine-tune `yolo11n` on Syrian plate bounding boxes (`yolo11n-syria-plate.pt`) offline on local GPU or Colab; target high recall and tight crops (`mAP@0.5`).
3. **Stage 2 — Syrian Plate OCR**: Fine-tune a lightweight PaddleOCR recognition model (or dedicated character recognizer) on Syrian plate crops, paired with an Arabic-Indic (`٠–٩`) to Western (`0–9`) normalization layer feeding the Syrian pluggable validator (`PW-201`).
4. **Edge Export & Quantization**: Export validated weights to **ONNX / NCNN** (FP16/INT8) for Raspberry Pi 4 ARM64 acceleration, distribute via checksummed release artifacts (outside Git), and select via `device_config.yaml`.
5. **Phase 2 Active-Learning Loop**: Once server-side image archival (`PW-205`) is enabled, operator-flagged misreads in the Web UI export directly into curated retraining batches for v2 weights.

---

### 4.2 Local Private Cloud Backend (`backend/`)

```text
backend/
├── alembic/
│   ├── env.py                   # Imports Base + Sighting, Device, Hotlist
│   ├── script.py.mako
│   └── versions/
│       └── 0001_initial_schema.py
├── app/
│   ├── api/
│   │   ├── deps.py              # get_db(), verify_api_key() (+ Phase 1B get_current_user())
│   │   └── v1/
│   │       ├── api.py           # Router aggregator
│   │       └── endpoints/
│   │           ├── sightings.py # Ingestion, filtered paginated query, stats
│   │           ├── hotlists.py  # Hotlist CRUD + case-insensitive duplicate guard
│   │           ├── devices.py   # Device CRUD, one-time pw_* key issuance, heartbeats
│   │           └── analytics.py # Batched convoy analysis + SQL LAG() OD matrix
│   ├── core/
│   │   └── config.py            # Pydantic v2 Settings (DATABASE_URL, CORS, auth flags)
│   ├── db/
│   │   └── session.py           # SQLAlchemy engine & SessionLocal
│   ├── models/                  # Base, Sighting, Hotlist, Device (+ Phase 1B User)
│   ├── schemas/                 # Pydantic v2 schemas (sighting, hotlist, device, analytics)
│   └── main.py                  # FastAPI app, lifespan, CORS (expose X-Total-Count), /health
├── tests/
│   └── test_backend.py          # pytest/unittest suite against in-memory SQLite
├── Dockerfile.dev               # Python 3.12-slim dev container
├── requirements.txt             # Pinned production dependencies
└── requirements-dev.txt         # Pinned dev/test dependencies (httpx, pytest)
```

#### Current & Planned API Endpoints

| Endpoint | Method | Auth | Status | Description |
| :--- | :--- | :--- | :--- | :--- |
| `/health` | `GET` | Public | **Done (1A)** | Liveness + `SELECT 1` DB check |
| `/api/v1/sightings/` | `POST` | Device `x-api-key` | **Done (1A)** | Ingest sighting, normalize plate, check hotlist |
| `/api/v1/sightings/` | `GET` | API Key → JWT (1B) | **Done (1A)** | Paginated (`skip`, `limit <= 100`) + `X-Total-Count` header + filters |
| `/api/v1/sightings/stats` | `GET` | API Key → JWT (1B) | **Done (1A)** | Total sightings, total alerts, counts by category |
| `/api/v1/hotlists/` | `GET` / `POST` | API Key → JWT (1B) | **Done (1A)** | List / create normalized unique hotlist entries |
| `/api/v1/hotlists/{id}` | `DELETE` | API Key → JWT (1B) | **Done (1A)** | Delete hotlist entry by UUID |
| `/api/v1/devices/` | `GET` / `POST` | API Key → Admin JWT | **Done (1A)** | List devices / register device & issue one-time `pw_*` API key |
| `/api/v1/devices/{id}` | `PATCH` / `DELETE` | API Key → Admin JWT | **Done (1A)** | Activate/deactivate or remove device |
| `/api/v1/devices/{id}/heartbeat` | `POST` | Device `x-api-key` | **Done (1A)** | Update `last_seen` timestamp |
| `/api/v1/analytics/convoy` | `GET` | API Key → JWT (1B) | **Done (1A)** | Batched 2-query convoy detection (`time_window_seconds` 1–300) |
| `/api/v1/analytics/od-matrix` | `GET` | API Key → JWT (1B) | **Done (1A)** | SQL `LAG()` cross-location transition counts + ISO date filters |
| `/api/v1/auth/login`, `/refresh`, `/me` | `POST` / `GET` | Local Credentials / JWT | **Phase 1B** | Self-hosted operator login & RBAC (`PW-104`) |
| `/ws/alerts` | `WS` | JWT | **Phase 1B** | Real-time hotlist match broadcast stream (`PW-101`) |
| `/api/v1/analytics/routine` | `GET` | JWT | **Phase 2** | Target Routine Analysis heatmap & Top-3 predictions (`A3.5`) |
| `/api/v1/analytics/location/{id}/profile` | `GET` | JWT | **Phase 2** | Location Stakeout dwell/peak/frequent visitors (`A3.6`) |
| `/api/v1/sightings/{id}/image` | `POST` / `GET` | Device Key / JWT | **Phase 2** | Vehicle crop upload & retrieval (`PW-205`) |

---

### 4.3 Web Application (`web_app/`)

```text
web_app/
├── src/
│   ├── components/
│   │   ├── AlertFeed/AlertFeed.tsx           # Command Center alert log (WS upgrade in 1B)
│   │   ├── ErrorBoundary.tsx                 # React render error boundary
│   │   ├── Hotlist/{HotlistForm,HotlistTable}.tsx
│   │   ├── HotlistManager.tsx
│   │   ├── Map/{CityMap,DashboardStats,RecentAlerts,constants}.tsx
│   │   ├── Sightings/{SightingsFilter,SightingsTable,SightingsTableSkeleton}.tsx
│   │   └── SightingsList.tsx                 # Server-paginated sightings table
│   ├── contexts/{ToastContext,ToastContextDefinition}.ts(x)
│   ├── hooks/useDebounce.ts
│   ├── pages/
│   │   ├── AlertsPage.tsx
│   │   ├── AnalyticsDashboard.tsx            # Convoy + OD Matrix (+ Phase 2 Routine/Charts)
│   │   ├── DevicesPage.tsx                   # Device registration, key copy, toggle, delete
│   │   └── MapDashboard.tsx                  # Live Jableh map, heatmap, trajectory, alerts
│   ├── services/api.ts                       # Axios client + interceptors + typed endpoints
│   ├── types/sighting.ts
│   ├── utils/{alertFilters,errorFormat,hotlistColors}.ts
│   ├── App.tsx                               # Lazy routes + ErrorBoundary + Navigation
│   └── theme.ts / index.css                  # MUI dark theme + Tailwind v4
├── tests/
│   └── utils.test.ts                         # Node 24 native unit tests
└── vite.config.ts                            # Vendor manualChunks (mui, leaflet, react-vendor)
```

---

## 5. Data Models

### Implemented Tables (`0001_initial_schema`)
- **`sightings`**: `id` (UUID PK), `plate_number` (VARCHAR 20, indexed), `timestamp` (TIMESTAMPTZ, indexed), `location_id` (VARCHAR 100, indexed), `is_hot` (BOOLEAN, indexed), `hotlist_category` (VARCHAR), `vehicle_make`, `vehicle_model`, `vehicle_color`, `direction`, `created_at` (TIMESTAMPTZ). Composite indexes: `(plate_number, timestamp)` and `(location_id, timestamp)`.
- **`hotlists`**: `id` (UUID PK), `plate_number` (VARCHAR, unique + indexed), `description`, `category` (`danger`/`banned`/`info`), `created_at` (TIMESTAMPTZ). *(Phase 1B adds `priority`, `expiry_date`.)*
- **`devices`**: `id` (UUID PK), `location_id` (VARCHAR 100, unique + indexed), `api_key_id` (VARCHAR 100), `api_key_hash` (SHA-256 hex), `is_active` (BOOLEAN), `last_seen` (TIMESTAMPTZ), `created_at` (TIMESTAMPTZ). *(Phase 1B adds `status`, `config` JSON, and geo-metadata.)*

### Planned Phase 1B Table
- **`users`** (`PW-104`): `id` (UUID PK), `email` (unique + indexed), `username` (unique), `password_hash` (Argon2/bcrypt), `role` (`admin` | `operator` | `viewer`), `is_active` (BOOLEAN), `created_at` (TIMESTAMPTZ), `last_login` (TIMESTAMPTZ).

---

## 6. Security, Testing & Operations (Local-First)

### Security Baseline
- **Fail-Closed Auth**: Missing/invalid `x-api-key` always returns `401`. Production mode (`USE_MOCK_AUTH=false`) validates SHA-256 hashes against active `devices` rows; Phase 1B separates human operator endpoints onto short-lived signed JWTs + RBAC while keeping edge ingestion on hashed Device API keys.
- **Transport & Network**: Nginx terminates TLS/HTTPS on LAN; Tailscale provides encrypted WireGuard tunnels for remote operators and Pi edge nodes without exposing public firewall ports.
- **Database Safety**: Parameterized SQLAlchemy queries, Alembic migrations (`AUTO_CREATE_TABLES=false` in prod), automated nightly `pg_dump` backups with 30-day rotation.

### Automated Verification Strategy
- **Local One-Command Suite (`./run_tests.sh`)**:
  - `backend`: `backend/.venv/bin/python -m pytest backend/tests -v` (in-memory SQLite + FastAPI `TestClient`) + Alembic migration check (`upgrade head` / `downgrade base`).
  - `edge_device`: `edge_device/venv/bin/python -m unittest discover -s tests -v`.
  - `web_app`: `npm test` (`node --test tests/*.test.ts`), `npm run lint`, `npm run typecheck`, `npm run build`.
- **CI (`.github/workflows/ci.yml`)**: Runs all three jobs plus Alembic migration verification automatically on push and PR.

---

## 7. Future / Optional: Hybrid & AWS Cloud Architecture (Plan B)

The Local Private Cloud architecture above is designed to remain container-portable so it can upgrade cleanly **only if/when** multi-site scale (>50 cameras) or enterprise compliance requires cloud hosting:

- **Option A — Hybrid Control Plane**: Keep edge inference, PostgreSQL, and heavy vehicle image archives on Local Private Cloud servers at each site; deploy a lightweight cloud control plane for centralized operator auth, global hotlist distribution, and external SMS/Email dispatch.
- **Option B — Full AWS Cloud Migration**:
  - **Compute & Gateway**: Push FastAPI Docker image to **Amazon ECR**, run on **AWS ECS Fargate** behind **ALB** + **AWS API Gateway** (VPC Link, throttling, usage plans).
  - **Database & Secrets**: Migrate local PostgreSQL 16 dump to **AWS RDS PostgreSQL Multi-AZ** with credentials in **AWS Secrets Manager**.
  - **Managed Identity**: Optionally swap local FastAPI JWT (`users` table) for **AWS Cognito** (User Pool + PKCE + JWKS verification + Amplify SDK).
  - **Web & Media**: Host Vite build on **Amazon S3 + CloudFront + ACM + WAF**; store archival vehicle images in S3 with lifecycle tiering to Glacier.
  - **Observability & IoT**: Adopt **AWS CloudWatch / X-Ray**, **Amazon SNS/SES** alerting, and optionally **AWS IoT Core** (MQTT fleet shadows & OTA updates).
