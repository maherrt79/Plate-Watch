# Deployment Strategy: 10–20 Camera Scale

> **Active Standard:** **Phase 1 — Local Private Cloud ("The Local-First Standard")**.  
> **Canonical Roadmap & Setup:** [Master Roadmap](./spec-driven/tasks.md) · [System Design](./spec-driven/design.md) · [Local Deployment Guide](./LOCAL_DEPLOYMENT.md)

---

## Executive Summary

For a deployment size of **10–20 Edge Devices (cameras)**, Plate-Watch standardizes on a **Local Private Cloud** in **Phase 1**. This minimizes operating expenses (zero recurring cloud bills), guarantees full data sovereignty, and delivers sub-second dashboard latency while preserving clean upgrade paths to Hybrid or Full Cloud architectures in **Future / Optional** if scale later exceeds local hardware capacity.

| Track | Strategy | Description | Best For |
| :--- | :--- | :--- | :--- |
| **Phase 1 (Active Standard)** | **Local Private Cloud** | Self-hosted Docker stack (Nginx + FastAPI + PostgreSQL 16 + Web App) on local server hardware + Tailscale VPN. | Cost control, data sovereignty, low latency, offline resilience (10–20 cameras). |
| **Future / Optional — Option A** | **Hybrid Control Plane** | Local inference, DB, and heavy image storage per site + lightweight cloud control plane. | Multi-site federation, centralized global hotlists, external SMS/Email alerting. |
| **Future / Optional — Option B** | **Full Cloud (AWS / Plan B)** | Lift-and-shift containers to AWS ECS Fargate + RDS Multi-AZ + S3/CloudFront (+ optional Cognito). | 50–1,000+ cameras, zero server maintenance, external cloud compliance mandates. |

---

## Phase 1 (Active Standard): Local Private Cloud ("The Local-First Standard")

**Concept:** The entire backend stack (Nginx TLS proxy, FastAPI API + WebSockets, PostgreSQL 16, static React Command Center) runs on a dedicated Ubuntu server on the same LAN / Tailscale Tailnet as the Raspberry Pi Edge Devices.

### Architecture

```mermaid
graph TD
    subgraph "Local Network / Tailscale Tailnet"
        Edge["Edge Devices (1-20 Raspberry Pi Units)"] -->|"HTTPS POST + x-api-key"| Proxy["Nginx Reverse Proxy (TLS + WS)"]
        Proxy --> API["FastAPI Container (REST + /ws/alerts + Local JWT/RBAC)"]
        Proxy --> Web["Web App Container (React 19 Build)"]
        API --> DB[("PostgreSQL 16 (Composite Indexes)")]
        DB --> Backup["Nightly pg_dump (30-Day Rotation)"]
        User["Local Operator"] -->|"HTTPS / WSS"| Proxy
    end

    subgraph "Remote Access (Tailscale VPN)"
        RemoteUser["Remote Operator"] -->|"Tailscale Tunnel"| Proxy
    end
```

### Key Technical Standards (Phase 1)
- **Database**: Standard containerized **PostgreSQL 16** with composite indexes (`ix_sightings_plate_timestamp`, `ix_sightings_location_timestamp`) managed via Alembic migrations (`AUTO_CREATE_TABLES=false` in production). Consider enabling **TimescaleDB hypertables** only as an optional scale-up trigger once the table exceeds ~10M sightings.
- **Authentication**: Fail-closed SHA-256 hashed `Device` API keys for edge ingestion + self-hosted FastAPI JWT backed by a local PostgreSQL `users` table with RBAC (`admin`, `operator`, `viewer`) for web operators (`PW-104`).
- **Vehicle Image Storage**:
  - **Phase 1**: Each edge device keeps representative JPEGs locally (`YYYYMMDDHHMMSS_<plate>.jpg`) with 7-day rolling retention (`ImageStorageManager`).
  - **Phase 2 (`PW-205`)**: Optionally enable server-side image upload to local RAID storage with 30-day rolling cleanup and the Web UI Sighting Detail Modal.
- **Remote Access & Edge Connectivity**: **Tailscale** ("Virtual Cable") connects field Raspberry Pi devices and remote operators without exposing public firewall ports.

### Hardware Recommendations (20 Active Streams)
Since Edge Devices run YOLO11 + Syrian OCR locally, the central server handles database writes, WebSocket alerts, and analytics queries:
- **Server**: Intel NUC 13 Pro (i7) or refurbished enterprise server (e.g., Dell PowerEdge R640) running Ubuntu Server LTS
- **CPU**: 8+ cores (Intel Core i7 / Xeon Silver)
- **RAM**: 32 GB (PostgreSQL shared buffers & OS page cache)
- **Storage**:
  - **OS & PostgreSQL 16**: 1 TB NVMe SSD (fast I/O + WAL)
  - **Archival Images & Backups (Phase 2 / `PW-205` & `PW-402`)**: 4 TB+ HDD in RAID 1 (or external NAS)
- **Network**: Gigabit switch + UPS battery backup

### Pros & Cons
- **Pros**: Zero cloud OpEx, full data sovereignty, LAN-speed real-time alerts, full offline operation during ISP outages, reuses existing Docker Compose workflow.
- **Cons**: Hardware/UPS maintenance and automated backup verification (`PW-402`) are self-managed; single-server failure requires a cold spare or off-box backup.

### Execution Checklist
All implementation tasks for local development (`Phase 1A`), auth/WebSockets (`Phase 1B`), Raspberry Pi edge rollout (`Phase 1C`), and server productionization (`Phase 1D`: `PW-401`–`PW-404`, `D1`–`D4`) are tracked in [spec-driven/tasks.md](./spec-driven/tasks.md). For developer machine setup and local testing, see [LOCAL_DEPLOYMENT.md](./LOCAL_DEPLOYMENT.md).

---

## Future / Optional — Option A: Hybrid Strategy

**Concept:** Heavy data (vehicle images, full sighting history, local DB) stays on each site's Local Private Cloud server; lightweight coordination data (multi-site hotlist sync, critical alerts, device health, federated login) runs in a minimal cloud control plane.

```mermaid
graph TD
    subgraph "Local Private Cloud (Per Site)"
        Edge["Edge Devices"] -->|"Sightings & Images"| LocalAPI["Local FastAPI + PostgreSQL"]
    end

    subgraph "Optional Cloud Control Plane"
        CloudAuth["Central Auth / Federation"]
        CloudAlerts["External Alert Dispatcher (SMS / Email)"]
        CloudDash["Multi-Site Overview Dashboard"]
    end

    LocalAPI -->|"Critical Alerts & Heartbeats"| CloudDash
    CloudDash -->|"Global Hotlist Sync"| LocalAPI
    CloudDash --> CloudAlerts
    Operator["Multi-Site Operator"] --> CloudAuth --> CloudDash
```

**Adopt when:**
1. Multiple physical sites (e.g., 10 cameras at Site A + 10 at Site B) need a single unified dashboard.
2. External SMS/Email dispatch must stay online even during a single site's ISP outage.

---

## Future / Optional — Option B: Full Cloud (AWS / Plan B)

**Concept:** Lift-and-shift the containerized FastAPI backend, PostgreSQL schema, and static Vite bundle to managed AWS infrastructure (**ECS Fargate + ALB + API Gateway + RDS PostgreSQL Multi-AZ + S3/CloudFront**, with optional **AWS Cognito** replacing local JWT).

**Adopt when:**
1. Fleet size scales beyond 50–100+ cameras across distributed geographies.
2. Hardware/server maintenance is no longer desirable.
3. Client compliance mandates certified cloud data centers (e.g., ISO 27001 / SOC 2).

### Rough Monthly Cost Estimate (20 Cameras)
- **Traffic**: 20 cams × 10 cars/min × 60 min × 24 h ≈ 288,000 requests/day
- **AWS RDS PostgreSQL**: ~\$50–\$100/mo
- **AWS ECS Fargate**: ~\$40/mo
- **Amazon S3 (Optional Image Archival)**: ~\$20/mo depending on retention
- **Estimated Total**: ~\$150–\$250/mo (variable with bandwidth & CloudWatch retention)

See the **Future / Optional** sections of [spec-driven/tasks.md](./spec-driven/tasks.md) and [spec-driven/design.md](./spec-driven/design.md) for the distilled AWS migration modules.
