# Advanced Analytics Specification

> **Roadmap Alignment:** Scheduled for **Phase 2 (Advanced Intelligence & Pro Analytics)** in [tasks.md](./tasks.md), building directly on the Phase 1 Local Private Cloud PostgreSQL 16 foundation ([design.md](./design.md)).

## Overview

This document details the "Pro" analytics features inspired by commercial ALPR suites (e.g., Motorola Vigilant) to be implemented in **Phase 2 (Advanced Intelligence & Pro Analytics)**. These features transition Plate-Watch from a real-time monitoring system to a predictive investigative tool running entirely on the Local Private Cloud.

---

## 1. Target Routine Analysis ("Best Time to Intercept") — `A3.5`

**Goal:** Move beyond knowing *where* a suspect was to predicting *when* they will appear again.  
**User Story:** "As an investigator, I want to know a vehicle's routine so I can intercept it without waiting 24/7."

### Visualization: "Pattern of Life" Heatmap
A 7 × 24 grid displaying sighting density for a searched plate:
- **X-Axis**: Hour of Day (`00:00` – `23:00`)
- **Y-Axis**: Day of Week (`Mon` – `Sun`)
- **Cells**: Colored by recency-weighted frequency (Dark = no sightings, Bright Cyan/Red = high probability)

### Algorithm: Prediction Logic
1. **Fetch Data**: Retrieve sightings for normalized `plate_number` over the last `N` days (default `90`).
2. **Binning**: Group sightings into 1-hour slots per day-of-week (e.g., `Tuesday 08:00–09:00`).
3. **Recency-Weighted Scoring**:
   - Multiply each sighting by `1.0` if `< 7` days old, `0.5` if `< 30` days old, `0.1` otherwise.
   - Track the most frequent `location_id` per bin.
4. **Output**: Return the 7×24 matrix plus the **Top 3** highest-scoring slots.
   - *Example Output*: `"High probability of reappearance: Tuesday 08:00–09:00 at JABLEH_NORTH."`

---

## 2. Location Profiling ("Stakeout Mode") — `A3.6`

**Goal:** Analyze a *Location* rather than a single *Vehicle* to surface suspicious patterns around high-value entrances.  
**User Story:** "As a security manager, I want to know who repeatedly visits the Port Entrance at 3 AM."

### Visualization: Digital Stakeout Drawer
Accessible by clicking any camera/entrance marker on [MapDashboard.tsx](../web_app/src/pages/MapDashboard.tsx):

#### A. Dwell Time Distribution
Histogram of vehicle stay durations (calculated from paired entry/exit or consecutive sightings at a zone):
- **Buckets**: `< 5 min` (Pass-through), `5–30 min` (Visit), `> 30 min` (Loitering).

#### B. Peak Activity Hours
Line/area chart showing sighting volume per hour of day (`00:00` – `23:00`):
- **Anomaly Detection**: Flag hours where volume exceeds `200%` of the rolling average for that hour (e.g., an unusual 3 AM spike).

#### C. Frequent Visitors List ("Top 10")
Table of unique plates most frequently seen at the selected location:
- **Columns**: Plate Number, Total Visits, Last Seen, Hotlist Status.
- **Filter**: `"Exclude Residents"` toggle (filters plates seen `> 50` times/month to surface new/unusual regulars).

---

## 3. Implementation Notes (Local-First)

### Backend (`backend/app/api/v1/endpoints/analytics.py`)
- Add `GET /api/v1/analytics/routine` (`A3.5`) and `GET /api/v1/analytics/location/{location_id}/profile` (`A3.6`), both protected by Phase 1B JWT auth and using explicit Pydantic v2 `response_model` schemas.
- Extract day-of-week and hour in PostgreSQL 16 via `func.extract('dow', ...)` / `func.extract('hour', ...)` (keep a dialect-aware fallback or Python grouping helper if needed so `backend/tests/test_backend.py` continues passing on in-memory SQLite).
- Leverage existing composite indexes `ix_sightings_plate_timestamp` and `ix_sightings_location_timestamp`.
- Optional caching: Use lightweight in-memory TTL caching (or an optional local Redis container in `docker-compose.prod.yml`) once table volume exceeds ~1M rows.

### Frontend (`web_app/`)
- **Heatmap**: Build a clean responsive CSS Grid / SVG 7×24 heatmap (zero heavy bundle bloat) or a lightweight charting library split via Vite `manualChunks`.
- **Charts**: Use a lazy-loaded chart module (e.g., `recharts`) for Dwell Time histograms, Peak Activity anomaly charts, and `PW-304-4` hourly time-series charts so the main bundle stays under Vite's 500 kB chunk threshold.
