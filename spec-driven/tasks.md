# Plate-Watch Master Roadmap & Implementation Plan

> **Canonical Roadmap** | Single source of truth consolidating development tasks, Jira-compatible story keys (`PW-xxx`), and deployment milestones.  
> **Architecture Standard:** **Local Private Cloud ("The Local-First Standard")** in Phase 1; AWS Cloud & Hybrid options live in **Future / Optional**.  
> **Live Jira Scrum Project (`PW`):** [Board](https://maherrt.atlassian.net/jira/software/c/projects/PW/boards/36) · [Backlog](https://maherrt.atlassian.net/jira/software/c/projects/PW/boards/36/backlog) · [Timeline](https://maherrt.atlassian.net/jira/software/c/projects/PW/boards/36/timeline) (`maherrt.atlassian.net`)  
> **Related Docs:** [System Design](./design.md) · [Requirements](./Requirements.md) · [Advanced Analytics Spec](./ADVANCED_ANALYTICS_SPEC.md) · [Deployment Strategy](../DEPLOYMENT_STRATEGY.md) · [Local Setup Guide](../LOCAL_DEPLOYMENT.md)

---

## Roadmap Overview & Jira Timeline Sync

| Phase | Jira Epic | Timeline Window | Sprints | Status |
| :--- | :--- | :--- | :--- | :--- |
| **Phase 1A** | [PW-1](https://maherrt.atlassian.net/browse/PW-1) — Core Foundation, MVP & Closure Fixes | `2026-11-16` → `2026-12-06` | MVP Done (`PW-7`–`PW-10`) + Closure Fixes in Sprint 1 (`PW-11`–`PW-14`) | **Done** |
| **Phase 1B** | [PW-2](https://maherrt.atlassian.net/browse/PW-2) — Backend Hardening, JWT/RBAC & Real-Time Alerts | `2026-11-30` → `2026-12-27` | Sprints 1–2 (`PW-15`–`PW-17` Done; `PW-18`–`PW-20` Planned) | **In Progress (Sprint 1 Done)** |
| **Phase 1C** | [PW-3](https://maherrt.atlassian.net/browse/PW-3) — Syrian Plate ML Models & Raspberry Pi Edge Production | `2026-12-14` → `2027-01-10` | Sprints 2–3 (`PW-21`–`PW-27`) | **Planned** |
| **Phase 1D** | [PW-4](https://maherrt.atlassian.net/browse/PW-4) — Local Private Cloud Server Production Deployment | `2027-01-11` → `2027-01-24` | Sprint 4 (`PW-28`–`PW-31`) | **Planned** |
| **Phase 2** | [PW-5](https://maherrt.atlassian.net/browse/PW-5) — Advanced Intelligence, Pro Analytics & Image Archival | `2027-01-25` → `2027-02-21` | Sprints 5–6 (`PW-32`–`PW-38`) | **Planned** |
| **Future / Optional** | [PW-6](https://maherrt.atlassian.net/browse/PW-6) — Hybrid Control Plane & AWS Cloud Migration (Plan B) | `2027-02-22` → `2027-03-21` | Unscheduled Backlog (`PW-39`–`PW-40`) | **Optional / Backlog** |

### 12-Week Scrum Sprint Schedule (Board `36`)

| Sprint | Dates | Focus & Synced Jira Keys |
| :--- | :--- | :--- |
| **Sprint 1** (ID `36`) | `2026-11-30` → `2026-12-13` | Phase 1A closure gap fixes (`PW-11`–`PW-14`) + Self-Hosted JWT/RBAC (`PW-15`) + WebSocket Alerts (`PW-16`, `PW-17`) |
| **Sprint 2** (ID `37`) | `2026-12-14` → `2026-12-27` | Device health & map status (`PW-18`, `PW-19`) + Hotlist enhancements (`PW-20`) + Pluggable Syrian/EU validators (`PW-21`) + Syrian Dataset & YOLO11n Detector (`PW-22`) |
| **Sprint 3** (ID `38`) | `2026-12-28` → `2027-01-10` | Syrian OCR & ONNX/NCNN Export (`PW-23`) + Pi 4 10+ FPS Optimization (`PW-24`) + Queue cap (`PW-25`) + `deploy_edge.sh` (`PW-26`) + Physical Pi Tailscale Pilot (`PW-27`) |
| **Sprint 4** (ID `39`) | `2027-01-11` → `2027-01-24` | Local Private Cloud Production: `docker-compose.prod.yml` & PostgreSQL 16 + Nginx TLS (`PW-28`), Nightly `pg_dump` backups (`PW-29`), Tailscale ACLs (`PW-30`), JSON Logs & Prometheus (`PW-31`) |
| **Sprint 5** (ID `40`) | `2027-01-25` → `2027-02-07` | Phase 2 Pro Analytics: `A3.5` Routine Analysis (`PW-32`), `A3.6` Stakeout Mode (`PW-33`), Hourly Time-Series Chart (`PW-34`) |
| **Sprint 6** (ID `41`) | `2027-02-08` → `2027-02-21` | Server-Side RAID Image Upload & Modal (`PW-35`), Syrian Active-Learning Misread Loop (`PW-36`), Real Edge MMC/Direction/Dwell (`PW-37`), External Notifications (`PW-38`) |

```mermaid
flowchart LR
    P1A["Phase 1A: Core Foundation (Done)"] --> P1B["Phase 1B: Auth, Hardening & WebSockets"]
    P1A --> P1C["Phase 1C: Syrian ML & Raspberry Pi Edge"]
    P1B --> P1D["Phase 1D: Local Private Cloud Server"]
    P1C --> P1D
    P1D --> P2["Phase 2: Pro Analytics & Image Archival"]
    P2 --> OPT["Future / Optional: Hybrid & AWS Cloud"]
```

---

## Phase 1: Local Private Cloud ("The Local-First Standard")

### Phase 1A: Core Local Foundation & MVP *(Completed)*

- [x] **L1. Local Environment & Quality Tooling**
  - [x] L1.1 `docker-compose.yml` with PostgreSQL (with `pg_isready` healthcheck), FastAPI backend (`python:3.12-slim`), and Adminer
  - [x] L1.2 Local environment config (`.env.example`, `.env` untracked in Git, `deploy_local.sh` supporting `docker compose`)
  - [x] L1.3 Reproducible local test environment (`backend/.venv`, pinned `requirements.txt` / `requirements-dev.txt`, unified `./run_tests.sh`)
  - [x] L1.4 GitHub Actions CI workflow (`.github/workflows/ci.yml` running backend `pytest` + Alembic check, edge `unittest`, and web `node --test` + lint + typecheck + build)

- [x] **L2. Core Backend API & Database**
  - [x] L2.1 FastAPI + SQLAlchemy 2.x + Pydantic v2 project structure with `/health` check and safe CORS config
  - [x] L2.2 Core models & Alembic migration (`0001_initial_schema`: `sightings`, `hotlists`, `devices` with composite indexes and unique plate constraint)
  - [x] L2.3 Ingestion & Query APIs (`POST/GET /api/v1/sightings/`, `/sightings/stats`, `X-Total-Count` pagination header, case-insensitive hotlist matching)
  - [x] L2.4 Fail-closed API key authentication (`verify_api_key`: mock mode for dev, SHA-256 `Device.api_key_hash` lookup in production)
  - [x] L2.5 Core Device Registry & Hotlist CRUD (`/api/v1/devices/`, `/api/v1/hotlists/`)
  - [x] L2.6 Baseline Analytics APIs (batched `/api/v1/analytics/convoy` and SQL `LAG()` `/api/v1/analytics/od-matrix` with date validation)

- [x] **L3. Web Application Foundation & Command Center UI (`PW-303`, `PW-304` Core)**
  - [x] L3.1 React 19 + TypeScript + Vite 7 + MUI 7 + Tailwind CSS v4 + TanStack Query + React Router v7
  - [x] L3.2 `PW-303` Command Center dark theme (`PW-303-1` Void palette, `PW-303-2` glassmorphism panels, `PW-303-3` alert pulse animations, `PW-303-4` dark map tiles, `PW-303-5` monospace plate/time display)
  - [x] L3.3 `PW-304-1` / `PW-304-2` Advanced sighting search & server-backed paginated table (`SightingsList`, debounced fuzzy plate search, UTC date range filters)
  - [x] L3.4 Hotlist Management UI (`HotlistManager` with category badges and delete confirmation dialog)
  - [x] L3.5 `PW-304-5` Interactive Map Dashboard (`MapDashboard`, `CityMap` with Jableh entrances, `leaflet.heat` density layer, numbered vehicle trajectories, grouped location markers)
  - [x] L3.6 Analytics Dashboard (Convoy Analysis & OD Matrix with date range filters) and Devices Management page (`/devices`)
  - [x] L3.7 Operational polish: Axios error formatting + interceptor cleanup, `ErrorBoundary`, lazy route code splitting, and native Node unit tests (`web_app/tests/`)

- [x] **L4. Edge Device Core ANPR & Local Resilience**
  - [x] L4.1 Unified Edge Device app (`edge_device/main.py`) with CLI mode overrides (`mock`/`video`/`camera`) and env var overrides (`PLATEWATCH_*`)
  - [x] L4.2 Real ANPR pipeline (`RealVideoProcessor`: YOLO11 vehicle & plate detection, PaddleOCR, positional consensus voting, normalized confidence, automatic track eviction, live stream reconnect backoff)
  - [x] L4.3 Configurable plate validation (`UK` and `GENERIC` / custom regex)
  - [x] L4.4 Asynchronous `CloudClient` with persistent `requests.Session`, exponential backoff retries, local SQLite offline queue (`pending_sightings.db`), and periodic device heartbeats
  - [x] L4.5 Local representative JPEG capture (`YYYYMMDDHHMMSS_<plate>.jpg`) with 7-day rolling retention pruning (`ImageStorageManager`) and unit test suite (`edge_device/tests/`)

- [x] **L5. Phase 1A Closure Gap Fixes *(Sprint 1 — Review Findings)***
  - [x] `PW-11` Add `SIGTERM` graceful shutdown handler & `EDGE_ROOT`-relative config resolution in `edge_device/main.py`
  - [x] `PW-12` Enforce `^[A-Za-z0-9_-]+$` regex validation on backend `DeviceBase.locationId`
  - [x] `PW-13` Add `Clear Filters` reset button to `SightingsFilter.tsx` in `web_app`
  - [x] `PW-14` Run live `docker compose up --build` + PostgreSQL + Edge video smoke test, relocate `deploy_key` outside repo, and commit Phase 1A branch

---

### Phase 1B: Backend Hardening, User Auth (JWT/RBAC) & Real-Time Alerts

*Goal: Replace shared web API keys with self-hosted per-user JWT/RBAC authentication and upgrade operator alerting from polling to sub-2-second WebSockets.*

- [x] **`PW-101`: Real-Time WebSocket Alerts** *(8 pts · Priority: High)*
  - [x] `PW-101-1` Create WebSocket endpoint `/ws/alerts` in FastAPI (3h · Backend)
  - [x] `PW-101-2` Implement connection manager for multi-client broadcasts (2h · Backend)
  - [x] `PW-101-3` Trigger WebSocket broadcast on hotlist match during sighting creation (2h · Backend)
  - [x] `PW-101-4` Define alert payload schema with severity levels (`critical`, `warning`, `info`) (1h · Backend)
  - [x] `PW-101-5` Write automated integration tests for WebSocket alerts (3h · Backend)

- [ ] **`PW-102`: Complete Device Health & Lifecycle Monitoring** *(5 pts · Priority: High)*
  - [x] `PW-102-2` Create CRUD endpoints `/api/v1/devices`, `/api/v1/devices/{id}` (Done in 1A)
  - [x] `PW-102-3` Implement device heartbeat endpoint `/api/v1/devices/{id}/heartbeat` (Done in 1A)
  - [ ] `PW-102-1` Extend `Device` model & Alembic migration with `status`, `config` JSON, and location metadata (`lat`, `lng`, `label`) (2h · Backend)
  - [ ] `PW-102-4` Add device status enum: `online`, `offline`, `maintenance` (1h · Backend)
  - [ ] `PW-102-5` Add background/periodic check marking devices `offline` when no heartbeat > 5 min (2h · Backend)

- [ ] **`PW-103`: Enhanced Hotlist Management** *(5 pts · Priority: Medium)*
  - [ ] `PW-103-1` Add `priority` and `expiry_date` columns to `Hotlist` model & Alembic migration (1h · Backend)
  - [ ] `PW-103-2` Implement bulk import endpoint (CSV/JSON) with validation summary (3h · Backend)
  - [ ] `PW-103-3` Add category and active/expired filtering to hotlist API (2h · Backend)
  - [ ] `PW-103-4` Create expired hotlist cleanup task (2h · Backend)

- [x] **`PW-104`: Self-Hosted User Authentication (JWT/RBAC) & API Security** *(8 pts · Priority: Highest)*
  - [x] `PW-104-2` SHA-256 hashed API key authentication & provisioning for edge devices (Done in 1A)
  - [x] `PW-104-1` Implement local `users` table (Alembic migration `0002_phase1b_auth_alerts`, `scrypt` password hashing) and self-hosted FastAPI JWT auth (`/api/v1/auth/login`, `/refresh`, `/me`) (4h · Backend)
  - [x] `PW-104-4` Implement role-based access control (`admin`, `operator`, `viewer`) across backend endpoints and web login/protected routes (3h · Backend/Frontend)
  - [x] `PW-104-3` Add per-IP sliding-window rate limiting middleware (2h · Backend)
  - [x] `PW-104-5` Add security audit trail (`audit_logs`) for login, user, hotlist, device, and alert ack mutations (2h · Backend)

- [x] **`PW-301`: Real-Time Alert Panel (WebSockets & Notifications)** *(8 pts · Priority: High)*
  - [x] `PW-301-2` Implement `AlertFeed` component with severity colors & animations (Done in 1A)
  - [x] `PW-301-1` Create reconnecting WebSocket client hook (`useAlertStream`) replacing 2s polling (2h · Frontend)
  - [x] `PW-301-3` Add configurable audio alert chime for critical alerts (2h · Frontend)
  - [x] `PW-301-4` Implement browser Notification API push alerts (2h · Frontend)
  - [x] `PW-301-5` Add alert acknowledgement state & operator audit action (`POST /api/v1/sightings/{id}/ack`) (2h · Frontend)

- [ ] **`PW-302`: Complete Device Management Console** *(8 pts · Priority: High)*
  - [x] `PW-302-1` Create `DevicesPage` with registration, one-time API key banner, active toggle, and delete confirmation (Done in 1A)
  - [ ] `PW-302-2` Render dynamic device status markers on `CityMap` (green/yellow/red) from `/api/v1/devices` instead of static entrance list (3h · Frontend)
  - [ ] `PW-302-3` Implement device detail drawer (last heartbeat, sighting count, sync status) (2h · Frontend)
  - [ ] `PW-302-4` Add device configuration modal (location metadata, status, key rotation) (3h · Frontend)
  - [ ] `PW-302-5` Add fleet health summary tile to `DashboardStats` (2h · Frontend)

---

### Phase 1C: Edge Device Production, Syrian Plate ML Models & Raspberry Pi Pilot

*Goal: Train and deploy custom Syrian license plate detection & OCR models, optimize inference for Raspberry Pi 4, and validate live hardware over Tailscale.*

- [ ] **`PW-201`: Pluggable Multi-Region Plate Validator Architecture** *(8 pts · Priority: High)*
  - [x] `PW-201-2` UK plate validator + generic configurable regex support (Done in 1A)
  - [x] `PW-201-5` Config option (`plateFormat` / `plateRegex`) in `device_config.yaml` (Done in 1A)
  - [ ] `PW-201-1` Refactor into pluggable validator registry (`edge_device/anpr_core/validators/`) supporting multiple active regions (3h · Edge)
  - [ ] `PW-201-3` Implement **Syrian / MENA** plate validator (governorate codes, legacy & modern formats, Arabic-Indic `٠–٩` to Western `0–9` normalization) and **EU** validator (4h · Edge)
  - [ ] `PW-201-4` *(Optional)* Add US state plate validator plugin (3h · Edge)
  - [ ] `PW-201-6` Add comprehensive unit test matrix for UK, Syrian/MENA, EU, and Generic formats (3h · Edge)

- [ ] **`PW-206`: Custom Syrian License Plate Detection & OCR Model Training** *(13 pts · Priority: Highest)*
  - [ ] `PW-206-1` Collect, curate, and annotate Syrian license plate dataset (1,000–3,000+ plates across day, night, glare, motion blur, angles, and legacy/modern plate layouts via Roboflow/CVAT) with train/val/test splits (6h · ML/Edge)
  - [ ] `PW-206-2` Build reproducible training pipeline (offline GPU / Colab scripts + dataset YAML) to fine-tune **YOLO11n plate detector** (`yolo11n-syria-plate.pt`) and evaluate `mAP@0.5` / precision / recall (4h · ML/Edge)
  - [ ] `PW-206-3` Build and train/fine-tune **Syrian plate OCR model** (fine-tuned PaddleOCR recognition model or dedicated character recognizer handling Arabic-Indic `٠–٩` + Western `0–9` digits and governorate/plate-type prefixes) with numeral normalization into `anpr_core` (6h · ML/Edge)
  - [ ] `PW-206-4` Create offline accuracy evaluation harness measuring end-to-end character error rate (CER) and exact-plate accuracy (<5% false positive target) on held-out Syrian street test clips (3h · ML/Edge)
  - [ ] `PW-206-5` Export & quantize trained Syrian detector and OCR models to **ONNX / NCNN** (FP16/INT8) for low-latency Raspberry Pi 4 ARM64 inference (3h · ML/Edge)
  - [ ] `PW-206-6` Version model artifacts outside Git (release/download script + SHA-256 checksums) and wire `yolo11n-syria-plate` selection into `device_config.yaml` (2h · Edge/DevOps)

- [ ] **`PW-202`: Optimize Edge Pipeline for Raspberry Pi 4 Deployment** *(13 pts · Priority: Highest)*
  - [ ] `PW-202-1` Profile and optimize YOLO11 + Syrian OCR inference on ARM64 (input resolution, NCNN/ONNX runtime, threading) (4h · Edge)
  - [ ] `PW-202-2` Tune adaptive frame skipping for thermal/CPU headroom (2h · Edge)
  - [ ] `PW-202-3` Add bounded frame-capture buffer (drop stale frames instead of queuing lag) (2h · Edge)
  - [ ] `PW-202-4` Create verified ARM64-compatible `requirements-pi.txt` (2h · DevOps)
  - [ ] `PW-202-5` Test with Pi Camera Module v2 / RTSP IP camera integration (3h · Edge)
  - [ ] `PW-202-6` Benchmark and verify target **10+ FPS @ 720p** on Raspberry Pi 4 (4h · Edge)
  - [ ] `PW-202-7` Document Pi-specific hardware & installation steps (2h · Docs)

- [ ] **`PW-203`: Complete Edge Offline Resilience** *(8 pts · Priority: High)*
  - [x] `PW-203-1` Local SQLite queue (`pending_sightings.db`) for pending sightings (Done in 1A)
  - [x] `PW-203-2` Background sync worker thread draining offline queue on reconnect (Done in 1A)
  - [x] `PW-203-3` Exponential backoff retries for failed transmissions (Done in 1A)
  - [ ] `PW-203-4` Add max queue size limit & oldest-first overflow protection + low-disk-space guard (2h · Edge)
  - [ ] `PW-203-5` Report pending queue depth & sync status in device heartbeat payload (1h · Edge)

- [ ] **`PW-204` & `PW-405`: Systemd Auto-Start & Edge Deployment Package** *(8 pts · Priority: Highest)*
  - [x] `PW-204-1` Generic `plate-watch.service` systemd unit with `network-online.target` and auto-restart (Done in 1A)
  - [ ] `PW-204-2` Add systemd `WatchdogSec` / health check integration and `logrotate` config (2h · Edge)
  - [ ] `PW-405-1` / `PW-204-3` Create `deploy_edge.sh` one-click installer for Raspberry Pi (OS deps, venv, model download, systemd enable) (3h · DevOps)
  - [ ] `PW-405-2` Pre-build / cache ARM64 Python wheels for fast offline Pi provisioning (2h · DevOps)
  - [ ] `PW-405-3` / `PW-405-4` Create golden SD card image checklist & first-boot configuration guide (`PW-204-4`) (4h · DevOps/Docs)
  - [ ] `PW-405-5` Validate deployment across 3 physical edge devices (3h · QA)

- [ ] **`E1`–`E3`: Physical Raspberry Pi Pilot (Tailscale "Virtual Cable")**
  - [ ] `E1` Flash Raspberry Pi OS Lite (64-bit), enable SSH, install OpenCV/FFmpeg system libs
  - [ ] `E2` Deploy `edge_device` via `deploy_edge.sh`, attach camera, enable `plate-watch.service`
  - [ ] `E3` Connect Pi and local backend host via Tailscale (`PLATEWATCH_API_ENDPOINT`), verify end-to-end live detections and alerts

---

### Phase 1D: Local Private Cloud Server Deployment

*Goal: Migrate the backend from a developer laptop to a dedicated 24/7 Local Private Cloud server (e.g., Intel NUC / Ubuntu Server) supporting 10–20 cameras with zero cloud fees. See [DEPLOYMENT_STRATEGY.md](../DEPLOYMENT_STRATEGY.md).*

- [ ] **`PW-401` (`D1`–`D3`): Production Docker & Reverse Proxy Stack** *(8 pts · Priority: Highest)*
  - [x] `PW-401-6` Optimized, code-split Vite production web bundle (Done in 1A)
  - [ ] `PW-401-1` Create `docker-compose.prod.yml` with `restart: unless-stopped`, production multi-stage backend `Dockerfile`, and static web container (2h · DevOps)
  - [ ] `PW-401-2` Add health checks for `db`, `backend`, `web`, and `nginx` containers (2h · DevOps)
  - [ ] `PW-401-3` Upgrade database image to **PostgreSQL 16** with production connection pooling & memory tuning (`AUTO_CREATE_TABLES=false`, Alembic migrations on deploy; document TimescaleDB hypertable migration trigger at > ~10M sightings) (2h · DevOps)
  - [ ] `PW-401-4` Configure Nginx reverse proxy with TLS/HTTPS termination and WebSocket upgrade headers for `/ws/alerts` (3h · DevOps)
  - [ ] `PW-401-5` Create hardened `.env.prod.example` template & Ubuntu server hardening checklist (`D1`/`D2`) (1h · DevOps)

- [ ] **`PW-402` (`D3.2`): Automated Database Backup & Recovery** *(5 pts · Priority: High)*
  - [ ] `PW-402-1` Create `pg_dump` compressed backup script (`scripts/backup_db.sh`) (2h · DevOps)
  - [ ] `PW-402-2` Configure cron/systemd timer for nightly backups to external drive / NAS (1h · DevOps)
  - [ ] `PW-402-3` Implement 30-day rolling backup rotation (2h · DevOps)
  - [ ] `PW-402-4` / `PW-402-5` Document restore procedure and verify full backup/restore cycle (4h · DevOps/Docs)

- [ ] **`PW-403`: Secure Remote Access via Tailscale** *(3 pts · Priority: Medium)*
  - [ ] `PW-403-1` Document Tailscale server installation & ACL rules (1h · Docs)
  - [ ] `PW-403-2` Join edge devices and operator clients to Tailnet (2h · DevOps)
  - [ ] `PW-403-3` Configure edge `PLATEWATCH_API_ENDPOINT` for Server Tailscale IP / MagicDNS (1h · DevOps)
  - [ ] `PW-403-4` Verify remote dashboard access and edge ingestion from external network (1h · QA)

- [ ] **`PW-404` (`D4`): Monitoring, Structured Logging & Metrics** *(8 pts · Priority: High)*
  - [ ] `PW-404-1` Configure structured JSON logging with request correlation IDs in FastAPI (2h · Backend)
  - [ ] `PW-404-2` Configure Docker `json-file` log rotation (`max-size`, `max-file`) in `docker-compose.prod.yml` (1h · DevOps)
  - [ ] `PW-404-3` Expose `/metrics` Prometheus endpoint (request latency, ingestion rate, hotlist matches, active WS clients) (3h · Backend)
  - [ ] `PW-404-4` *(Optional)* Add Grafana dashboard container for server & camera fleet health (4h · DevOps)
  - [ ] `PW-404-5` Document troubleshooting & log analysis runbook (2h · Docs)

---

## Phase 2: Advanced Intelligence & Pro Analytics

*Goal: Transition Plate-Watch from real-time monitoring to predictive intelligence, visual evidence archival, and iterative model improvement. Detailed specs in [ADVANCED_ANALYTICS_SPEC.md](./ADVANCED_ANALYTICS_SPEC.md).*

- [ ] **`A3.5`: Target Routine Analysis ("Best Time to Intercept")**
  - [ ] Backend: `GET /api/v1/analytics/routine` grouping sightings for a plate by Day-of-Week × Hour-of-Day with recency weighting (`1.0` < 7d, `0.5` < 30d, `0.1` older) and Top-3 predicted reappearance slots
  - [ ] Frontend: "Pattern of Life" 7×24 Heatmap component + "Next Predicted Appearance" panel in `AnalyticsDashboard`

- [ ] **`A3.6`: Location Profiling ("Stakeout Mode")**
  - [ ] Backend: `GET /api/v1/analytics/location/{location_id}/profile` returning Dwell Time distribution (`<5m`, `5-30m`, `>30m`), Peak Activity hours (flagging >200% anomaly spikes), and Top-10 Frequent Visitors (with optional `exclude_residents` filter)
  - [ ] Frontend: Clickable camera markers on `CityMap` opening a Location Profile drawer with Dwell Time histogram, Peak Activity chart, and Frequent Visitors table

- [ ] **`PW-205` & `PW-304-3`: Server-Side Vehicle Image Archival & Active-Learning Retraining** *(5 pts · Priority: Medium)*
  - [x] `PW-205-1` / `PW-205-2` Local representative JPEG capture & 7-day rolling retention on edge (`ImageStorageManager`, Done in 1A)
  - [ ] `PW-205-4` Create authenticated backend image upload & retrieval endpoints backed by Local Server RAID storage (3h · Backend)
  - [ ] `PW-205-3` / `PW-205-5` Add optional `image_url` / upload toggle to edge `CloudClient` and configurable 30-day server-side rolling cleanup (3h · Edge/Backend)
  - [ ] `PW-304-3` Add Sighting Detail Modal in `web_app` displaying cropped vehicle image and metadata (2h · Frontend)
  - [ ] `PW-206-7` **Syrian Plate Active-Learning Loop**: Add "Flag Misread / Correct Plate" action in Sighting Detail Modal to export verified crops into a retraining dataset for v2 Syrian YOLO11/OCR weights (4h · Full-Stack/ML)

- [ ] **`A2` & `PW-304-4`: Real Edge Vehicle Intelligence & Time-Series Charts**
  - [ ] `A2.1` / `A2.2` Replace simulated Make/Model/Color (MMC) and hardcoded `"Exiting"` direction in `RealVideoProcessor` with real classifier & trajectory vector direction inference
  - [ ] `A2.3` Dwell Time calculation across entry/exit camera pairs
  - [ ] `PW-304-4` Add Sightings-per-Hour time-series chart to `AnalyticsDashboard` (3h · Frontend)
  - [ ] `A1.5` External alert notifications (Email / SMTP, Webhook, or SMS gateway on critical hotlist matches)

---

## Future / Optional: Hybrid & AWS Cloud Migration (Plan B)

*These tracks are intentionally deferred while the Local Private Cloud (Phase 1) meets 10–20 camera scale at zero recurring cloud cost. Adopt only when multi-site federation, >50 cameras, or external compliance mandates cloud infrastructure.*

### Option A: Hybrid Control Plane
- [ ] Keep heavy video/image storage and primary DB on Local Private Cloud servers per site
- [ ] Deploy a lightweight cloud control plane (auth, global hotlist sync, cross-site alert dispatcher, external SMS/Email)
- [ ] Sync hotlists downward and critical alerts / device heartbeats upward over TLS/Tailscale

### Option B: Full AWS Cloud Migration *(Distilled Plan B)*
- [ ] **Cloud Networking & Database**: Provision AWS VPC (public/private subnets across 2 AZs), Security Groups, AWS RDS PostgreSQL 16 Multi-AZ (automated backups, encryption at rest, Performance Insights), and AWS Secrets Manager
- [ ] **Backend Compute & Gateway**: Build multi-stage backend image to Amazon ECR, deploy on AWS ECS Fargate behind ALB, configure AWS API Gateway (VPC Link, usage plans/throttling), and migrate observability to AWS CloudWatch & X-Ray
- [ ] **Managed Identity (Optional replacement for Local JWT)**: Provision AWS Cognito User Pool & PKCE App Client, integrate Cognito JWKS validation in FastAPI and AWS Amplify Auth in `web_app`
- [ ] **Web Hosting & Edge Media**: Host Vite production build on Amazon S3 + CloudFront + ACM + AWS WAF; optionally offload archival vehicle images to S3 with lifecycle rules to Glacier
- [ ] **Edge IoT Fleet Management**: Optionally adopt AWS IoT Core (MQTT ingestion, shadow config, OTA updates) and Amazon SNS/SES for cloud-native alerting

---

## Verification, Risk Mitigation & Success Criteria

### Automated Testing Baseline
- **Unified Runner**: `./run_tests.sh` (`backend` `pytest`, `edge_device` `unittest`, `web_app` `node --test` + `eslint` + `tsc --noEmit` + `vite build`)
- **CI**: `.github/workflows/ci.yml` runs all three suites plus Alembic migration verification on every push/PR

### Risk Mitigation

| Risk | Impact | Mitigation |
| :--- | :--- | :--- |
| Syrian plate OCR accuracy (Arabic-Indic digits, lighting, blur, legacy vs. modern layouts) | High | Dedicated `PW-206` curated dataset + fine-tuned YOLO11n/OCR + positional consensus + Phase 2 active-learning misread loop |
| Raspberry Pi 4 thermal/FPS bottleneck | High | ONNX/NCNN quantization (`PW-206-5`), adaptive frame skip (`PW-202`), fallback to Raspberry Pi 5 / Jetson Orin Nano |
| Edge network outage / power loss | High | Local SQLite store-and-forward queue (`pending_sightings.db`) + 7-day local JPEG retention + systemd watchdog |
| WebSocket broadcast scaling | Medium | Connection limits per user; add local Redis pub/sub container if running multiple Uvicorn workers |
| Local server disk failure | High | RAID 1 storage + automated nightly `pg_dump` backups to external NAS/off-site storage (`PW-402`) |

### Phase 1 Production Prototype Success Criteria
- [ ] 3+ edge devices deployed on Raspberry Pi and reporting to Local Private Cloud server
- [ ] Custom Syrian plate detector + OCR achieves <5% false positive rate on local street footage
- [ ] Real-time WebSocket hotlist alerts delivered to operators within 2 seconds
- [ ] Self-hosted JWT/RBAC login enforced for all web operator sessions; SHA-256 keys enforced for all edge devices
- [ ] 95%+ uptime over a 7-day continuous run with verified offline queue recovery
- [ ] Automated nightly `pg_dump` backups and full restore verified
