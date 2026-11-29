# Plate-Watch Requirements Document

> **Scope:** Local-First Phase 1 (Local Private Cloud Standard) & Phase 2 (Advanced Intelligence), with cloud-specific items isolated in the **Future / Optional** section.  
> **Related Docs:** [Master Roadmap](./tasks.md) · [System Design](./design.md) · [Advanced Analytics Spec](./ADVANCED_ANALYTICS_SPEC.md) · [Deployment Strategy](../DEPLOYMENT_STRATEGY.md)

---

## Introduction

Plate-Watch is an end-to-end vehicle monitoring and ANPR platform combining edge computer vision, a Local Private Cloud backend, and a Command Center web application. Edge devices (such as Raspberry Pi units) perform real-time vehicle tracking and license plate recognition locally, transmit structured sighting metadata over the local network or Tailscale VPN to a self-hosted backend, and enable operators to search sightings, manage hotlists/devices, receive real-time alerts, and analyze traffic patterns.

---

## Glossary

- **Edge_Device**: A Raspberry Pi or local Linux unit deployed at a physical camera location running real-time vehicle detection, tracking, and ANPR.
- **Backend_Server**: The self-hosted Local Private Cloud API and PostgreSQL database (optionally deployable to cloud infrastructure in Future/Optional).
- **Web_Application**: The browser-based Command Center UI for querying sightings, managing hotlists/devices, viewing live maps/alerts, and running analytics.
- **ANPR**: Automatic Number Plate Recognition — detecting and reading license plate text from vehicle frames.
- **Sighting_Event**: A single finalized detection of a tracked vehicle with a recognized license plate at a specific location.
- **Tracker_ID**: A unique identifier assigned by the object tracker while a vehicle traverses the camera frame.
- **Location_ID**: A unique static string identifier (`^[A-Za-z0-9_-]+$`, e.g., `JABLEH_NORTH` or `LOC-001_Main-St-Bridge`) identifying an Edge_Device's physical location.
- **De-duplication**: Ensuring each vehicle pass emits exactly one Sighting_Event per Tracker_ID lifecycle.
- **Metadata_Payload**: The JSON payload transmitted from an Edge_Device to the Backend_Server.

---

## Core Platform Requirements (Phase 1: Local Private Cloud)

### Requirement 1: Edge Device Identity Management

**User Story:** As a system administrator, I want each Edge Device to have a unique validated location identifier so I can distinguish which camera generated each sighting.

#### Acceptance Criteria
1. WHEN the Edge_Device initializes, THE Edge_Device SHALL load its `locationId` from configuration (with environment variable override support).
2. THE Edge_Device SHALL include `locationId` in every Metadata_Payload transmitted to the Backend_Server (and SHALL NOT randomize `locationId` with mock locations in real camera/video modes).
3. THE Edge_Device SHALL enforce that `locationId` matches `^[A-Za-z0-9_-]+$`.
4. IF `locationId` is missing or invalid during initialization, THEN THE Edge_Device SHALL raise/log a configuration error and refuse to start.

---

### Requirement 2: Real-Time Video Processing & Multi-Region ANPR Pipeline

**User Story:** As a deployment engineer, I want the Edge Device to process live or recorded video streams accurately—including custom-trained Syrian license plate models—at real-time edge speeds.

#### Acceptance Criteria
1. THE Edge_Device SHALL support local video files, USB/Pi cameras, and RTSP streams, with automatic exponential-backoff reconnection when live streams drop.
2. THE Edge_Device SHALL detect and track vehicles using YOLO11 (`yolo11n`) and localize plates using a dedicated plate detector (`yolo11n-plate` or custom fine-tuned `yolo11n-syria-plate`).
3. THE Edge_Device SHALL extract plate text using OCR with configurable frame skipping and confidence thresholds.
4. THE Edge_Device SHALL support a pluggable multi-region plate validation system supporting UK, Generic/custom regex, Syrian/MENA (including Arabic-Indic `٠–٩` to Western `0–9` numeral normalization), and EU formats.
5. THE Edge_Device SHALL support deploying custom-trained Syrian plate detection and OCR models exported to ONNX/NCNN for Raspberry Pi 4 ARM64 inference (target 10+ FPS @ 720p, <5% false positive rate).

---

### Requirement 3: Vehicle Tracking & De-duplication

**User Story:** As an operator, I want each passing vehicle recorded once per pass with the most accurate plate reading across frames.

#### Acceptance Criteria
1. WHEN a new vehicle enters the frame, THE Edge_Device SHALL assign a unique Tracker_ID.
2. WHILE a vehicle remains tracked, THE Edge_Device SHALL accumulate candidate OCR reads and retain the highest-confidence representative frame.
3. WHEN a tracked vehicle exits the frame, THE Edge_Device SHALL finalize a single plate string via resolution- and confidence-weighted voting (with positional character consensus where applicable) and normalize confidence to `[0.0, 1.0]`.
4. UPON finalization, THE Edge_Device SHALL evict the Tracker_ID and its buffered frame from memory to prevent memory leaks.
5. IF the same physical vehicle later re-enters the frame, THE Edge_Device SHALL assign a new Tracker_ID and record a new Sighting_Event.

---

### Requirement 4: Sighting Event Triggering

**User Story:** As a system operator, I want finalized sightings captured and transmitted automatically without manual intervention.

#### Acceptance Criteria
1. WHEN a tracked vehicle exits with at least one valid plate read, THE Edge_Device SHALL trigger exactly one Sighting_Event.
2. WHEN a Sighting_Event is triggered, THE Edge_Device SHALL save a local representative JPEG and enqueue metadata transmission asynchronously so video capture is never blocked.
3. THE Edge_Device SHALL record UTC ISO 8601 timestamps with sub-second precision.
4. IF no valid plate is read before exit, THE Edge_Device SHALL NOT emit a Sighting_Event.

---

### Requirement 5: Edge-to-Backend Data Transmission & Offline Resilience

**User Story:** As a backend engineer, I want Edge Devices to transmit lightweight JSON metadata reliably even across intermittent network outages.

#### Acceptance Criteria
1. THE Edge_Device SHALL construct a JSON Metadata_Payload containing `plateNumber`, `timestamp` (UTC ISO 8601), `locationId`, and optional vehicle attributes (`vehicleMake`, `vehicleModel`, `vehicleColor`, `direction`).
2. THE Edge_Device SHALL transmit payloads via HTTP/HTTPS POST with `x-api-key` authentication over LAN or Tailscale VPN without embedding raw video streams.
3. IF transmission fails, THE Edge_Device SHALL retry with exponential backoff (e.g., `1s`, `2s`, `4s`) without retrying deterministic `4xx` client errors (except `429`).
4. IF all retries fail, THE Edge_Device SHALL persist the payload to a local SQLite store-and-forward queue (`pending_sightings.db`) and drain queued sightings FIFO once connectivity returns.

---

### Requirement 6: Local Image Storage & Retention

**User Story:** As an administrator, I want each Edge Device to save a local verification frame per sighting while preventing SD card exhaustion.

#### Acceptance Criteria
1. WHEN a Sighting_Event is triggered with a captured frame, THE Edge_Device SHALL save one representative JPEG corresponding to the highest OCR confidence read.
2. THE Edge_Device SHALL name saved files `YYYYMMDDHHMMSS_<sanitizedPlate>.jpg` (disambiguating same-second collisions).
3. THE Edge_Device SHALL store JPEGs with configurable compression quality in the configured `storageDirectory`.
4. THE Edge_Device SHALL automatically prune `.jpg` files older than `imageRetentionDays` (default 7 days) on startup and periodically during operation.

---

### Requirement 7: Backend Ingestion API

**User Story:** As a backend developer, I want a secure, validated ingestion endpoint so only authorized Edge Devices can submit sightings.

#### Acceptance Criteria
1. THE Backend_Server SHALL expose `POST /api/v1/sightings/` accepting JSON Metadata_Payload.
2. THE Backend_Server SHALL authenticate requests fail-closed using SHA-256 hashed `Device` API keys in production (or explicitly enabled `USE_MOCK_AUTH=true` in local dev) and return HTTP `401` for missing/invalid keys.
3. THE Backend_Server SHALL normalize `plateNumber` (trim + uppercase), validate all schema constraints (returning HTTP `422` on schema errors), evaluate hotlist matches case-insensitively, and return HTTP `201` on success.

---

### Requirement 8: Local Private Cloud Database Provisioning & Migrations

**User Story:** As a system architect, I want a reliable, version-controlled relational database running on local hardware with automated backups.

#### Acceptance Criteria
1. THE Backend_Server SHALL run on containerized **PostgreSQL 16** (with optional TimescaleDB hypertable migration documented for scale beyond ~10M sightings).
2. THE Backend_Server SHALL manage schema evolution via Alembic migrations (`alembic/versions/`) for `sightings`, `hotlists`, `devices`, and (Phase 1B) `users`.
3. THE `sightings` table SHALL index `plate_number`, `timestamp`, `location_id`, `is_hot`, `(plate_number, timestamp)`, and `(location_id, timestamp)`.
4. THE Local Private Cloud deployment SHALL run automated nightly `pg_dump` backups with 30-day rolling retention and verified restore procedures.

---

### Requirement 9: Data Storage Integrity & Normalization

**User Story:** As an operator, I want consistent timestamps, unique hotlist/device keys, and clean records across all tables.

#### Acceptance Criteria
1. ALL timestamps across `sightings`, `hotlists`, and `devices` SHALL be stored as timezone-aware UTC (`TIMESTAMPTZ`).
2. `hotlists.plate_number` and `devices.location_id` SHALL enforce database-level `UNIQUE` constraints and return HTTP `400` on duplicate creation.
3. THE Backend_Server SHALL expose `GET /health` verifying database reachability (`SELECT 1`) for Docker/Nginx health checks.

---

### Requirement 10: Backend Query & Pagination API

**User Story:** As a frontend developer, I want fast filtered and paginated sighting queries with total counts.

#### Acceptance Criteria
1. THE Backend_Server SHALL expose `GET /api/v1/sightings/` supporting filters for partial `plateNumber`, exact `locationId`, ISO 8601 `startDate`/`endDate`, and `hotlistCategory` (`All`, `All Alerts`, or category).
2. THE Backend_Server SHALL enforce `skip >= 0` and `1 <= limit <= 100`, sort results by `timestamp DESC`, and return `X-Total-Count` in response headers (exposed via CORS).
3. THE Backend_Server SHALL expose `GET /api/v1/sightings/stats` returning total sightings, total alerts, and counts grouped by hotlist category.

---

### Requirement 11: Self-Hosted Web Operator Authentication & RBAC (Phase 1B)

**User Story:** As a system administrator, I want local username/email login and role-based access control without external cloud identity dependencies.

#### Acceptance Criteria
1. THE Backend_Server SHALL provide self-hosted FastAPI JWT authentication (`/api/v1/auth/login`, `/refresh`, `/me`) backed by a local PostgreSQL `users` table with Argon2/bcrypt password hashes.
2. THE System SHALL enforce Role-Based Access Control (`admin`, `operator`, `viewer`) protecting device management, hotlist mutations, and sighting reads.
3. THE Web_Application SHALL require operator login in production, redirect unauthenticated users to `/login`, handle token refresh cleanly, and provide logout clearing stored session credentials.
4. *(Future / Optional)* Managed OIDC/OAuth identity providers (such as AWS Cognito) MAY replace local JWT authentication when migrating to cloud hosting.

---

### Requirement 12: Web Application Plate Search View

**User Story:** As an investigator, I want to search for a full or partial license plate and review its sightings chronologically.

#### Acceptance Criteria
1. THE Web_Application SHALL provide debounced partial plate search (`SightingsList` and `MapDashboard`).
2. Results SHALL display newest sightings first with plate badge, alert status, vehicle attributes, direction, location, and formatted timestamps.
3. Empty result sets SHALL display a clear "No sightings" state.

---

### Requirement 13: Web Application Paginated Data Display

**User Story:** As an operator, I want to navigate large sighting histories smoothly without full page reloads.

#### Acceptance Criteria
1. THE Web_Application SHALL render sightings in a dark Command Center table backed by `skip`/`limit` and `X-Total-Count` pagination controls (`25`/`50`/`100` rows per page).
2. Changing any filter SHALL reset pagination to page 0 and update results reactively via TanStack Query.

---

### Requirement 14: Web Application Filtering & Timezone Handling

**User Story:** As an investigator, I want accurate location, alert-type, and date-range filtering aligned to my local timezone.

#### Acceptance Criteria
1. THE Web_Application SHALL convert local browser date/datetime filter inputs into UTC ISO 8601 boundaries (`T00:00:00` to `T23:59:59.999` for date pickers) before querying the API.
2. Date filters SHALL include the entire selected end date rather than truncating at midnight.

---

### Requirement 15: Error Handling, Logging & Observability

**User Story:** As a system administrator, I want clear UI error handling, resilient React boundaries, and structured server/edge logs.

#### Acceptance Criteria
1. THE Edge_Device SHALL log errors and recovery attempts cleanly via Python `logging` (with rotation in production).
2. THE Backend_Server SHALL log requests, hotlist matches, and errors with structured JSON logging and expose `/metrics` (Phase 1D).
3. THE Web_Application SHALL wrap routes in a React `ErrorBoundary`, format both string and FastAPI `422` array validation errors safely into toast notifications, and eject Axios interceptors cleanly on unmount.

---

### Requirement 16: Local Development & Automated Testing Support

**User Story:** As a developer, I want to run and test the entire stack locally offline with one command.

#### Acceptance Criteria
1. THE Repository SHALL provide `docker-compose.yml` + `deploy_local.sh` for single-command local startup.
2. THE Edge_Device SHALL support `MOCK`, `VIDEO`, and `WEBCAM` modes via `device_config.yaml` and CLI flags (`--mode`).
3. THE Repository SHALL provide `./run_tests.sh` and GitHub Actions CI running backend `pytest` (against in-memory SQLite), edge `unittest`, and web `node --test` + ESLint + TypeScript + Vite production build without requiring Docker or cloud credentials.

---

### Requirement 17: Interactive Map Dashboard

**User Story:** As an operations manager, I want to visualize vehicle sightings, hotspots, alerts, and trajectories on a live city map.

#### Acceptance Criteria
1. THE Web_Application SHALL render an interactive dark-themed Leaflet map of the monitored area (e.g., Jableh) with grouped location markers so overlapping sightings remain inspectable.
2. THE Map Dashboard SHALL support a memoized `leaflet.heat` density Heatmap toggle and chronological numbered vehicle Trajectory lines when an alert is selected.
3. Selecting `"All Alerts"` SHALL display all hotlisted alerts across categories; clicking/panning on the map SHALL NOT inadvertently clear the active trajectory.

---

### Requirement 18: Hotlist Management & Real-Time Alerts

**User Story:** As a security operator, I want to manage hotlisted plates and receive immediate visual/audio alerts when one is detected.

#### Acceptance Criteria
1. THE System SHALL support creating, listing, and deleting hotlist entries (`danger`, `banned`, `info`) with confirmation prompts before deletion (and Phase 1B priorities, expiry dates, and CSV/JSON bulk import).
2. Phase 1B SHALL upgrade the live Alert Feed from polling to FastAPI WebSockets (`/ws/alerts`) with sub-2-second delivery, optional audio chime, browser notifications, and operator acknowledgement.

---

### Requirement 19: Edge Device Management & Fleet Monitoring

**User Story:** As an admin, I want to provision edge API keys, deactivate compromised devices, and monitor camera heartbeats.

#### Acceptance Criteria
1. THE System SHALL expose `/api/v1/devices/` CRUD + heartbeat endpoints and a `/devices` Web Console displaying one-time provisioned `pw_*` API keys (copyable once), active/inactive toggles, last heartbeat timestamps, and delete confirmations.
2. Phase 1B SHALL add device online/offline/maintenance status tracking (marking devices offline when heartbeats exceed 5 minutes) and live camera status markers on the Map Dashboard.

---

### Requirement 20: Traffic Analytics & Advanced Intelligence (Phase 1A & Phase 2)

**User Story:** As an investigator, I want convoy detection, origin-destination traffic flows, routine prediction, and location profiling.

#### Acceptance Criteria
1. **Phase 1A (Implemented)**: THE System SHALL provide batched Convoy Analysis (`/api/v1/analytics/convoy`) and SQL `LAG()` Origin-Destination Matrix (`/api/v1/analytics/od-matrix`) with date range filters accurately capturing round trips.
2. **Phase 2 (`A3.5` / `A3.6`)**: THE System SHALL add Target Routine Analysis ("Pattern of Life" 7×24 heatmap + recency-weighted Top-3 predicted reappearance slots) and Location Profiling ("Stakeout Mode" Dwell Time distribution, Peak Activity anomaly detection, and Top-10 frequent visitors) per [ADVANCED_ANALYTICS_SPEC.md](./ADVANCED_ANALYTICS_SPEC.md).
3. **Phase 2 (`PW-205` / `PW-206-7`)**: THE System SHALL support optional server-side vehicle image archival (RAID storage + Sighting Detail Modal) and operator misread flagging to feed Syrian plate model retraining.

---

## Future / Optional Cloud Requirements (Plan B)

When scaling beyond a single Local Private Cloud server (e.g., >50 cameras, multi-site federation, or enterprise cloud compliance), the system MAY optionally adopt:
- Managed AWS infrastructure (RDS PostgreSQL Multi-AZ, ECS Fargate + ALB, API Gateway, S3 + CloudFront, Secrets Manager, CloudWatch).
- AWS Cognito OAuth 2.0 / OIDC user management in place of local FastAPI JWT.
- MQTT ingestion via AWS IoT Core as an alternative to REST POST.
- Cloud-native notification dispatch via Amazon SNS/SES.
