# Plate-Watch Local Deployment & Functional Testing Guide

This guide walks you through setting up Plate-Watch locally, launching every component, running end-to-end **functional tests** across the UI, API, PostgreSQL, and Edge ANPR runtime, and executing the automated test suites.

---

## 1. Prerequisites & One-Time Setup

### Required Software
- **Docker & Docker Compose** (Docker Desktop or Rancher Desktop running with `docker compose` v2+)
- **Python 3.12+** (for backend test runner and edge device runtime)
- **Node.js 20+** (Node 24 recommended — `web_app` unit tests use native `node --test` TypeScript execution)

### Initial Environment Configuration

1. **Create `.env` from `.env.example`** at the repository root (`.env` is gitignored):
   ```bash
   cp .env.example .env
   ```
   Default local values in `.env.example`:
   - `POSTGRES_USER=postgres`, `POSTGRES_PASSWORD=postgres`, `POSTGRES_DB=platewatch`
   - `USE_MOCK_AUTH=true`, `MOCK_API_KEY=dev-api-key-123`
   - `JWT_SECRET_KEY=dev-local-jwt-secret-change-in-prod`, `BOOTSTRAP_ADMIN_USERNAME=admin`, `BOOTSTRAP_ADMIN_PASSWORD=admin123`
   - `BACKEND_CORS_ORIGINS=["http://localhost:3000", "http://localhost:8080", "http://localhost:5173"]`

2. **Set up Python & Node environments (one-time)**:
   ```bash
   # Backend test venv
   python3 -m venv backend/.venv
   backend/.venv/bin/pip install -r backend/requirements-dev.txt

   # Edge device venv
   python3 -m venv edge_device/venv
   edge_device/venv/bin/pip install -r edge_device/requirements.txt

   # Web dashboard dependencies
   cd web_app && npm install && cd ..
   ```

3. **Make helper scripts executable**:
   ```bash
   chmod +x deploy_local.sh run_tests.sh
   ```

> [!NOTE]
> **Authentication & RBAC Overview (Phase 1B Sprint 1):**
> - **Web Operators (`/login`)**: On first startup with an empty `users` table, FastAPI automatically seeds bootstrap admin credentials (`admin` / `admin123` unless overridden via `BOOTSTRAP_ADMIN_*`). Roles are `admin` (full control + users/devices/audit logs), `operator` (hotlists, sightings, alert acks), and `viewer` (read-only).
> - **Edge Devices (`x-api-key`)**: Provisioned `pw_*` device keys authenticate in **both** `USE_MOCK_AUTH=true` and `USE_MOCK_AUTH=false` modes (updating `last_seen`). `MOCK_API_KEY` (`dev-api-key-123`) works only when `USE_MOCK_AUTH=true`.
> - **Real-Time Alerts (`/ws/alerts`)**: `/alerts` streams live hotlist matches & operator acknowledgements over WebSockets with optional audio chime and desktop notifications. Remaining Phase 1B items (`PW-102` device status enum/map markers, `PW-103` hotlist bulk import/expiry) are tracked in [tasks.md](./spec-driven/tasks.md).

---

## 2. Running the Application Locally

### Option A — Automated All-in-One Script (`deploy_local.sh`)

Start PostgreSQL, FastAPI, Adminer, Vite React Dashboard, and Edge Device in one terminal:

```bash
./deploy_local.sh
```

This script:
1. Starts `db`, `adminer`, and `backend` via `docker compose up -d --build`.
2. Launches the React dev server (`cd web_app && npm run dev`).
3. Starts `edge_device/main.py` using `edge_device/config/device_config.yaml`.
4. Cleans up background PIDs and runs `docker compose down` when you press `Ctrl+C`.

> **Tip:** By default, `edge_device/config/device_config.yaml` sets `inputMode: "VIDEO"` (`test_video.mp4`). For instant synthetic sightings across Jableh map locations without running YOLO/PaddleOCR inference on CPU, run `edge_device/main.py --mode mock` manually (Option B).

### Option B — Manual Component Startup (Recommended for Testing)

Running components in separate terminals makes logs easier to follow and lets you switch Edge modes (`mock` / `video` / `camera`).

#### Terminal 1: Backend API + PostgreSQL + Adminer
```bash
docker compose up -d --build
curl -sf http://localhost:8000/health && echo ""
```
Expected response: `{"status":"ok"}`.

To verify Alembic migrations against PostgreSQL:
```bash
docker compose exec backend alembic upgrade head
```

#### Terminal 2: Command Center Web App
```bash
cd web_app
npm run dev
```
By default ([api.ts](./web_app/src/services/api.ts)), the web app points to `VITE_API_URL=http://localhost:8000/api/v1` and sends `VITE_API_KEY=dev-api-key-123`.

#### Terminal 3: Edge Device (`mock`, `video`, or `camera`)
You can run `edge_device/main.py` from **either** the repository root or inside `edge_device/` (`EDGE_ROOT` resolves `config/device_config.yaml` automatically):

```bash
# 1. Mock mode (fast synthetic plates + locations across Jableh)
edge_device/venv/bin/python edge_device/main.py --mode mock

# 2. Video mode (real YOLO11 + PaddleOCR on bundled edge_device/test_video.mp4)
edge_device/venv/bin/python edge_device/main.py --mode video

# 3. Webcam mode (webcamIndex from config, default 0)
edge_device/venv/bin/python edge_device/main.py --mode camera

# 4. Custom config path or env overrides
PLATEWATCH_LOCATION_ID=JABLEH_NORTH \
PLATEWATCH_API_ENDPOINT=http://localhost:8000/api/v1 \
PLATEWATCH_API_KEY=dev-api-key-123 \
  edge_device/venv/bin/python edge_device/main.py --config edge_device/config/device_config.yaml --mode mock
```

---

## 3. Local Service URLs

| Service | URL | Credentials / Auth |
| :--- | :--- | :--- |
| **Command Center Dashboard** | [http://localhost:5173](http://localhost:5173) | Sign in at `/login` (`admin` / `admin123` default bootstrap user) |
| **FastAPI Swagger / OpenAPI** | [http://localhost:8000/docs](http://localhost:8000/docs) | Bearer JWT (`POST /api/v1/auth/login`) or `x-api-key` (`dev-api-key-123` / `pw_*`) |
| **WebSocket Alert Stream** | `ws://localhost:8000/ws/alerts` | `?token=<ACCESS_JWT>` or `?api_key=<KEY>` |
| **Backend Health Check** | [http://localhost:8000/health](http://localhost:8000/health) | Public (`{"status":"ok"}`) |
| **Adminer DB GUI** | [http://localhost:8080](http://localhost:8080) | System `PostgreSQL`, Server `db`, User `postgres`, Password `postgres`, DB `platewatch` |

---

## 4. Functional Testing Walkthrough

With **Terminal 1 (Docker)**, **Terminal 2 (`npm run dev`)**, and **Terminal 3 (`--mode mock`)** running, step through these scenarios to verify every capability.

### Scenario 0 — Operator JWT Login, RBAC & Audit Trail (`/login`, `/api/v1/auth/*`)
1. Open [http://localhost:5173](http://localhost:5173): unauthenticated navigation redirects to `/login`.
2. Sign in with `admin` / `admin123`. Confirm the header displays `admin (admin)` and navigation links unlock.
3. Obtain a JWT via CLI and verify RBAC + audit logs:
   ```bash
   TOKEN=$(curl -sf -X POST http://localhost:8000/api/v1/auth/login \
     -H "Content-Type: application/json" \
     -d '{"username":"admin","password":"admin123"}' | python3 -c 'import json,sys; print(json.load(sys.stdin)["access_token"])')

   curl -sf http://localhost:8000/api/v1/auth/me -H "Authorization: Bearer $TOKEN" && echo ""
   curl -sf http://localhost:8000/api/v1/auth/audit-logs -H "Authorization: Bearer $TOKEN" | head -c 300 && echo ""
   ```
4. *(Optional RBAC check)* Create a `viewer` account via `POST /api/v1/auth/users` (`role: "viewer"`), log in as that viewer at `/login`, and verify `/hotlists` and `/devices` show read-only notices while hiding create/delete controls (and backend returns `403` on writes).

### Scenario 1 — Fail-Closed API Authentication & Pagination Headers
1. Confirm unauthenticated requests are rejected with `401`:
   ```bash
   curl -i http://localhost:8000/api/v1/sightings/
   ```
   Expected: `HTTP/1.1 401 Unauthorized`.
2. Confirm authenticated requests succeed and expose `X-Total-Count` for server pagination and CORS:
   ```bash
   curl -i -H "x-api-key: dev-api-key-123" \
     -H "Origin: http://localhost:5173" \
     "http://localhost:8000/api/v1/sightings/?skip=0&limit=5"
   ```
   Expected: `HTTP/1.1 200 OK`, `access-control-allow-origin: http://localhost:5173`, `access-control-expose-headers: X-Total-Count`, `x-total-count: <N>`, and JSON array of up to 5 sightings.

### Scenario 2 — Sightings Dashboard Filters, Clear Filters & Pagination (`/`)
1. Open [http://localhost:5173](http://localhost:5173). Verify KPI summary cards (`Total Sightings`, `Active Alerts`) update as `--mode mock` ingests plates.
2. Type `ABC` in **Search Plate**: verify results debounce and filter server-side (`ABC-123` if ingested).
3. Filter by **Location ID** (e.g., `JABLEH_NORTH`), **Start Date** / **End Date**, and **Alert Type** (`All Alerts`, `Danger`, `Banned`, `Info`).
4. Click **Clear Filters**: verify all inputs reset (`Alert Type` returns to `All Sightings`), page resets to `0`, and full paginated sightings return.
5. Change **Rows per page** (`25` / `50` / `100`) and advance pages to verify `X-Total-Count` pagination controls.

### Scenario 3 — Hotlist Watchlist CRUD, WebSocket Live Feed & Alert Ack (`/hotlists` & `/alerts`)
1. Navigate to **Hotlists** (`/hotlists`) and add plate `abc-123` with category `danger` and description `Stolen test vehicle`.
   - Confirm it saves normalized as uppercase `ABC-123` with a red `Danger` badge.
2. Try adding `ABC-123` a second time: confirm backend rejects duplicate plates (`400`) and the toast shows the formatted API error.
3. Open **Live Feed** (`/alerts`) in your browser and verify the header pill shows **WS LIVE** (and toggle **Sound: ON** / **Push: ON** if desired).
4. Keep `--mode mock` running or inject a matching sighting via `curl`:
   ```bash
   curl -s -X POST http://localhost:8000/api/v1/sightings/ \
     -H "Content-Type: application/json" \
     -H "x-api-key: dev-api-key-123" \
     -d '{"plateNumber":"ABC-123","timestamp":"2026-11-29T20:00:00Z","locationId":"JABLEH_NORTH"}'
   ```
   Expected: Response returns `"is_hot": true, "hotlist_category": "danger"`, `/alerts` updates in <2 seconds over `/ws/alerts`, plays the critical chime (if unmuted), and shows an **Acknowledge** button.
5. Click **Acknowledge** on the alert card: verify it switches to `ACK: admin` and records `alert.ack` in `audit_logs`.
6. Return to `/hotlists`, click **Delete** on `ABC-123`, and verify the confirmation dialog prevents accidental one-click deletion before removing the entry.

### Scenario 4 — Device Provisioning & `pw_*` Key Auth (`/devices`)
1. Navigate to **Devices** (`/devices`) as an `admin` user.
2. Try submitting an invalid Location ID (e.g., `BAD LOCATION!` or `LOC/01`): confirm backend regex validation (`^[A-Za-z0-9_-]+$`) rejects it with `422`.
3. Submit valid Location ID `LOC-GATE-01` and click **Register Device**.
   - **Important:** Copy the one-time `pw_...` API key shown in the provisioning dialog immediately (only its SHA-256 hash is stored in PostgreSQL).
4. Test provisioned `pw_*` key authentication (works directly even while `USE_MOCK_AUTH=true`, or with `USE_MOCK_AUTH=false` for strict production mode where `dev-api-key-123` is rejected):
   ```bash
   curl -i -X POST http://localhost:8000/api/v1/sightings/ \
     -H "Content-Type: application/json" \
     -H "x-api-key: <YOUR_PW_KEY>" \
     -d '{"plateNumber":"TEST-999","timestamp":"2026-11-29T20:05:00Z","locationId":"LOC-GATE-01"}'

   curl -i -X POST "http://localhost:8000/api/v1/devices/<DEVICE_UUID>/heartbeat" \
     -H "x-api-key: <YOUR_PW_KEY>"
   ```
   Expected: Both return `201`/`200` and `last_seen` populates in `/devices`.
5. Click the Active toggle on `LOC-GATE-01` to deactivate it, then retry the `curl` above: verify immediate `401` revocation.
6. Note that if a non-admin (`device` or `operator` role) calls `PATCH /api/v1/devices/{id}`, backend enforces RBAC with `403 Forbidden`.

### Scenario 5 — Interactive Jableh Map, Heatmap & Vehicle Trajectory (`/map`)
1. Navigate to **Map** (`/map`) while sightings exist across multiple Jableh locations (`JABLEH_NORTH`, `JABLEH_EAST`, `JABLEH_CENTER`, `JABLEH_PORT`, `JABLEH_SOUTH`).
2. Click grouped location markers to inspect sighting popups.
3. Toggle **Heatmap** to visualize `leaflet.heat` density across camera entrances.
4. Search a specific plate present at multiple locations (e.g. `ABC-123`) and toggle **Trajectory** to render the numbered chronological travel path across Jableh.

### Scenario 6 — Convoy Analysis & Origin-Destination Matrix (`/analytics`)
1. Seed a known trip + convoy sequence (or inspect live `--mode mock` traffic):
   ```bash
   for payload in \
     '{"plateNumber":"CONVOY-1","timestamp":"2026-11-29T18:00:00Z","locationId":"JABLEH_NORTH"}' \
     '{"plateNumber":"CONVOY-2","timestamp":"2026-11-29T18:00:04Z","locationId":"JABLEH_NORTH"}' \
     '{"plateNumber":"CONVOY-1","timestamp":"2026-11-29T18:10:00Z","locationId":"JABLEH_PORT"}'
   do
     curl -sf -X POST http://localhost:8000/api/v1/sightings/ \
       -H "Content-Type: application/json" -H "x-api-key: dev-api-key-123" -d "$payload" > /dev/null
   done
   ```
2. Navigate to **Analytics** (`/analytics`):
   - **Convoy Analysis** tab: Search `CONVOY-1` with a 10-second window → confirms `CONVOY-2` appears as a follower at `JABLEH_NORTH`.
   - **Origin-Destination Matrix** tab: Confirm `JABLEH_NORTH` → `JABLEH_PORT` increments (`LAG()` window query). Test filtering by **Start Date** / **End Date** and clicking **Clear Dates**.

### Scenario 7 — Edge Offline Queue Resilience, Image Storage & Graceful `SIGTERM`
1. **Simulate backend outage** while edge node is running (`--mode mock`):
   ```bash
   docker compose stop backend
   ```
   Watch Terminal 3 logs: after 3 retry backoffs, `CloudClient` logs `Sighting queued offline for <PLATE>` and spools sightings into `pending_sightings.db`.
2. **Restore backend**:
   ```bash
   docker compose start backend
   ```
   Wait a few seconds for the next sighting / background worker flush: `CloudClient` drains queued offline sightings automatically to FastAPI (`pending_sightings.db` empties).
3. **Test real ANPR video inference & local 7-day JPEG storage**:
   ```bash
   edge_device/venv/bin/python edge_device/main.py --mode video
   ```
   As vehicles finalize in `edge_device/test_video.mp4`, inspect `edge_device/data/images/` for `YYYYMMDDHHMMSS_<plate>.jpg` frames.
4. **Verify graceful `SIGTERM` shutdown**: Send `Ctrl+C` (`SIGINT`) or `kill -TERM <pid>` to the edge process and confirm logs print `Received signal 15; shutting down cleanly...` before closing `CloudClient`.

### Scenario 8 — Direct PostgreSQL Inspection via Adminer
1. Open [http://localhost:8080](http://localhost:8080).
2. Log in with System `PostgreSQL`, Server `db`, Username `postgres`, Password `postgres`, Database `platewatch`.
3. Inspect tables `sightings`, `hotlists`, `devices` (and `alembic_version` if `alembic upgrade head` was run).

---

## 5. Automated Test Suites

Automated tests run standalone without requiring Docker, PostgreSQL, or camera hardware (backend tests use isolated in-memory SQLite via FastAPI `TestClient`; edge tests stub ML weights where appropriate).

```bash
# Run everything (matches .github/workflows/ci.yml)
./run_tests.sh

# Or target a single layer
./run_tests.sh backend
./run_tests.sh edge
./run_tests.sh web
```

| Target | Runner Command | Verified Coverage |
| :--- | :--- | :--- |
| `backend` | `backend/.venv/bin/python -m pytest backend/tests -v` | **11 tests**: Fail-closed auth (`mock` & `Device.api_key_hash`), `/health`, JWT login/refresh/`/me`/RBAC/audit logs, rate limiting (`429`), `/ws/alerts` auth/broadcast/`/ack`, hotlist normalization & dedup, `X-Total-Count` pagination, device CRUD & `location_id` regex, batched Convoy, SQL `LAG()` OD Matrix |
| `edge` | `edge_device/venv/bin/python -m unittest discover -s tests -v` | **13 tests**: UK & Generic plate cleaning, positional consensus, `VehicleTracker` eviction & confidence normalization, best-frame retention, `ImageStorageManager` 7-day pruning, `CloudClient` backoff retries/SQLite drain/heartbeats, `EDGE_ROOT` config resolution, `SIGTERM` handler |
| `web` | `npm test && npm run lint && npm run typecheck && npm run build` | **5 Node unit tests** (`formatApiError`, `filterRecentAlerts`, `toUtcDateRange`, `getCategoryStyle`, `alertStream` WS URL & ack merge) + ESLint + TypeScript `tsc --noEmit` + Vite production bundle |

You can also validate Postgres SQL migration generation offline using:
```bash
DATABASE_URL=sqlite:///:memory: backend/.venv/bin/alembic --config backend/alembic.ini upgrade head --sql >/dev/null
```

---

## 6. Troubleshooting

- **Docker not running (`Cannot connect to the Docker daemon`)**: Launch **Docker Desktop** or **Rancher Desktop** before running `docker compose` or `./deploy_local.sh`. On Rancher Desktop, check active context with `docker context ls`.
- **Port Conflicts**: Ensure ports `5432` (PostgreSQL), `8000` (FastAPI), `8080` (Adminer), and `5173` (Vite UI) are free. Stop lingering stacks with `docker compose down`.
- **401 Unauthorized in Web UI**: Confirm `.env` has `USE_MOCK_AUTH=true` and `MOCK_API_KEY=dev-api-key-123` (or update `web_app/.env` `VITE_API_KEY` to match) and restart `backend`.
- **Alembic complains `relation "sightings" already exists`**: An older Postgres volume created tables via `AUTO_CREATE_TABLES=true` before `alembic_version` existed. Reset only if you can discard local dev data (`docker compose down -v && docker compose up -d db && docker compose run --rm -e AUTO_CREATE_TABLES=false backend alembic upgrade head`), or verify against a clean test DB.
- **Slow first startup in `--mode video`**: Initial run loads YOLO11 + PaddleOCR models into memory and may take 15–30 seconds before processing frames.
