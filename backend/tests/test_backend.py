import hashlib
import os
import sys
import unittest
from datetime import datetime, timedelta, timezone

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.ext.compiler import compiles
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

BACKEND_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if BACKEND_ROOT not in sys.path:
    sys.path.insert(0, BACKEND_ROOT)

os.environ.setdefault("DATABASE_URL", "sqlite:///:memory:")
os.environ.setdefault("USE_MOCK_AUTH", "true")
os.environ.setdefault("MOCK_API_KEY", "test-mock-key")


@compiles(PG_UUID, "sqlite")
def compile_pg_uuid_sqlite(type_, compiler, **kw):
    return "CHAR(36)"


from app import models  # noqa: E402
from app.api import deps  # noqa: E402
from app.core.config import settings  # noqa: E402
from app.main import app  # noqa: E402
from app.models.base import Base  # noqa: E402


class TestBackendAPI(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.engine = create_engine(
            "sqlite:///:memory:",
            connect_args={"check_same_thread": False},
            poolclass=StaticPool,
        )
        cls.TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=cls.engine)
        Base.metadata.create_all(bind=cls.engine)

        def override_get_db():
            db = cls.TestingSessionLocal()
            try:
                yield db
            finally:
                db.close()

        app.dependency_overrides[deps.get_db] = override_get_db
        cls.client = TestClient(app)

    @classmethod
    def tearDownClass(cls):
        app.dependency_overrides.clear()
        Base.metadata.drop_all(bind=cls.engine)

    def setUp(self):
        settings.USE_MOCK_AUTH = True
        settings.MOCK_API_KEY = "test-mock-key"
        with self.TestingSessionLocal() as db:
            db.query(models.Sighting).delete()
            db.query(models.Hotlist).delete()
            db.query(models.Device).delete()
            db.commit()

    def test_fail_closed_auth_mock_and_device_modes(self):
        # Missing API key -> 401
        res = self.client.get("/api/v1/sightings/")
        self.assertEqual(res.status_code, 401)

        # Wrong API key in mock mode -> 401
        res = self.client.get("/api/v1/sightings/", headers={"x-api-key": "wrong"})
        self.assertEqual(res.status_code, 401)

        # Valid mock key -> 200
        res = self.client.get("/api/v1/sightings/", headers={"x-api-key": "test-mock-key"})
        self.assertEqual(res.status_code, 200)

        # Production mode (USE_MOCK_AUTH=False) must reject mock/arbitrary key
        settings.USE_MOCK_AUTH = False
        res = self.client.get("/api/v1/sightings/", headers={"x-api-key": "test-mock-key"})
        self.assertEqual(res.status_code, 401)

        # Register active device with SHA-256 hash of key
        raw_device_key = "device-secret-xyz"
        key_hash = hashlib.sha256(raw_device_key.encode("utf-8")).hexdigest()
        with self.TestingSessionLocal() as db:
            dev = models.Device(
                location_id="LOC-TEST-01",
                api_key_id="key-1",
                api_key_hash=key_hash,
                is_active=True,
            )
            db.add(dev)
            db.commit()

        res = self.client.post(
            "/api/v1/sightings/",
            headers={"x-api-key": raw_device_key},
            json={
                "plateNumber": "ab-123",
                "timestamp": "2026-01-01T12:00:00Z",
                "locationId": "LOC-TEST-01",
            },
        )
        self.assertEqual(res.status_code, 201)
        self.assertEqual(res.json()["plate_number"], "AB-123")

        with self.TestingSessionLocal() as db:
            dev = db.query(models.Device).filter(models.Device.location_id == "LOC-TEST-01").first()
            self.assertIsNotNone(dev.last_seen)

    def test_hotlist_normalization_duplicate_and_matching(self):
        headers = {"x-api-key": "test-mock-key"}

        res = self.client.post(
            "/api/v1/hotlists/",
            headers=headers,
            json={"plate_number": " abc-123 ", "description": "Stolen", "category": "danger"},
        )
        self.assertEqual(res.status_code, 201)
        self.assertEqual(res.json()["plate_number"], "ABC-123")

        # Duplicate case-insensitive check -> 400
        dup = self.client.post(
            "/api/v1/hotlists/",
            headers=headers,
            json={"plate_number": "abc-123", "description": "Dup", "category": "danger"},
        )
        self.assertEqual(dup.status_code, 400)

        # Sighting with lowercase plate matches hotlist
        sighting = self.client.post(
            "/api/v1/sightings/",
            headers=headers,
            json={
                "plateNumber": "abc-123",
                "timestamp": "2026-01-01T12:05:00Z",
                "locationId": "JABLEH_NORTH",
            },
        )
        self.assertEqual(sighting.status_code, 201)
        self.assertTrue(sighting.json()["is_hot"])
        self.assertEqual(sighting.json()["hotlist_category"], "danger")

        # Verify stats reflect sighting and hotlist alert
        stats = self.client.get("/api/v1/sightings/stats", headers=headers)
        self.assertEqual(stats.status_code, 200)
        self.assertEqual(stats.json()["total_sightings"], 1)
        self.assertEqual(stats.json()["total_alerts"], 1)
        self.assertEqual(stats.json()["alerts_by_category"], {"danger": 1})

        # Delete hotlist entry by UUID
        hotlist_id = res.json()["id"]
        deleted = self.client.delete(f"/api/v1/hotlists/{hotlist_id}", headers=headers)
        self.assertEqual(deleted.status_code, 200)
        self.assertEqual(deleted.json()["id"], hotlist_id)

        missing = self.client.delete(f"/api/v1/hotlists/{hotlist_id}", headers=headers)
        self.assertEqual(missing.status_code, 404)

    def test_od_matrix_round_trip_and_invalid_date(self):
        headers = {"x-api-key": "test-mock-key"}
        t0 = datetime(2026, 1, 1, 10, 0, 0, tzinfo=timezone.utc)
        for idx, loc in enumerate(["LOC_A", "LOC_B", "LOC_A"]):
            res = self.client.post(
                "/api/v1/sightings/",
                headers=headers,
                json={
                    "plateNumber": "TRIP-01",
                    "timestamp": (t0 + timedelta(minutes=idx * 10)).isoformat(),
                    "locationId": loc,
                },
            )
            self.assertEqual(res.status_code, 201)

        od = self.client.get("/api/v1/analytics/od-matrix", headers=headers)
        self.assertEqual(od.status_code, 200)
        pairs = {(row["origin"], row["destination"]): row["count"] for row in od.json()}
        self.assertEqual(pairs.get(("LOC_A", "LOC_B")), 1)
        self.assertEqual(pairs.get(("LOC_B", "LOC_A")), 1)

        bad_date = self.client.get(
            "/api/v1/analytics/od-matrix?start_date=not-a-date", headers=headers
        )
        self.assertEqual(bad_date.status_code, 422)

    def test_convoy_analysis(self):
        headers = {"x-api-key": "test-mock-key"}
        t0 = datetime(2026, 1, 1, 14, 0, 0, tzinfo=timezone.utc)
        entries = [
            ("LEAD-01", t0, "JABLEH_NORTH"),
            ("FOLL-01", t0 + timedelta(seconds=3), "JABLEH_NORTH"),
            ("FAR-01", t0 + timedelta(seconds=30), "JABLEH_NORTH"),
        ]
        for plate, ts, loc in entries:
            res = self.client.post(
                "/api/v1/sightings/",
                headers=headers,
                json={"plateNumber": plate, "timestamp": ts.isoformat(), "locationId": loc},
            )
            self.assertEqual(res.status_code, 201)

        convoy = self.client.get(
            "/api/v1/analytics/convoy?plate_number=lead-01&time_window_seconds=5",
            headers=headers,
        )
        self.assertEqual(convoy.status_code, 200)
        data = convoy.json()
        self.assertEqual(len(data), 1)
        self.assertEqual(data[0]["leader_sighting"]["plate_number"], "LEAD-01")
        follower_plates = [f["plate_number"] for f in data[0]["followers"]]
        self.assertEqual(follower_plates, ["FOLL-01"])

    def test_device_crud_and_key_lifecycle(self):
        mock_headers = {"x-api-key": "test-mock-key"}

        # Create device and capture one-time API key
        created = self.client.post(
            "/api/v1/devices/",
            headers=mock_headers,
            json={"location_id": "LOC-EDGE-99", "is_active": True},
        )
        self.assertEqual(created.status_code, 201)
        device_data = created.json()
        device_id = device_data["id"]
        raw_api_key = device_data["api_key"]
        self.assertTrue(raw_api_key.startswith("pw_"))

        # Duplicate location_id -> 400
        dup = self.client.post(
            "/api/v1/devices/",
            headers=mock_headers,
            json={"location_id": "LOC-EDGE-99", "is_active": True},
        )
        self.assertEqual(dup.status_code, 400)

        # List devices
        listed = self.client.get("/api/v1/devices/", headers=mock_headers)
        self.assertEqual(listed.status_code, 200)
        self.assertEqual(len(listed.json()), 1)
        self.assertNotIn("api_key", listed.json()[0])

        # Production auth mode using provisioned device key
        settings.USE_MOCK_AUTH = False
        device_headers = {"x-api-key": raw_api_key}

        sighting = self.client.post(
            "/api/v1/sightings/",
            headers=device_headers,
            json={
                "plateNumber": "DEV-001",
                "timestamp": "2026-01-01T15:00:00Z",
                "locationId": "LOC-EDGE-99",
            },
        )
        self.assertEqual(sighting.status_code, 201)

        # Heartbeat updates last_seen
        hb = self.client.post(f"/api/v1/devices/{device_id}/heartbeat", headers=device_headers)
        self.assertEqual(hb.status_code, 200)
        self.assertIsNotNone(hb.json()["last_seen"])

        # Deactivate device -> provisioned key rejected with 401
        deact = self.client.patch(
            f"/api/v1/devices/{device_id}",
            headers=device_headers,
            json={"is_active": False},
        )
        self.assertEqual(deact.status_code, 200)
        self.assertFalse(deact.json()["is_active"])

        rejected = self.client.post(
            "/api/v1/sightings/",
            headers=device_headers,
            json={
                "plateNumber": "DEV-002",
                "timestamp": "2026-01-01T15:05:00Z",
                "locationId": "LOC-EDGE-99",
            },
        )
        self.assertEqual(rejected.status_code, 401)

        # Delete device using mock auth
        settings.USE_MOCK_AUTH = True
        deleted = self.client.delete(f"/api/v1/devices/{device_id}", headers=mock_headers)
        self.assertEqual(deleted.status_code, 200)
        missing = self.client.delete(f"/api/v1/devices/{device_id}", headers=mock_headers)
        self.assertEqual(missing.status_code, 404)

    def test_health_endpoint(self):
        health = self.client.get("/health")
        self.assertEqual(health.status_code, 200)
        self.assertEqual(health.json(), {"status": "ok"})

    def test_sightings_pagination_and_total_count_header(self):
        headers = {"x-api-key": "test-mock-key"}
        t0 = datetime(2026, 1, 1, 9, 0, 0, tzinfo=timezone.utc)
        for i in range(3):
            res = self.client.post(
                "/api/v1/sightings/",
                headers=headers,
                json={
                    "plateNumber": f"PAGE-{i}",
                    "timestamp": (t0 + timedelta(minutes=i)).isoformat(),
                    "locationId": "JABLEH_CENTER",
                },
            )
            self.assertEqual(res.status_code, 201)

        page = self.client.get("/api/v1/sightings/?skip=1&limit=1", headers=headers)
        self.assertEqual(page.status_code, 200)
        self.assertEqual(len(page.json()), 1)
        self.assertEqual(page.json()[0]["plate_number"], "PAGE-1")
        self.assertEqual(page.headers.get("x-total-count"), "3")

        bad_limit = self.client.get("/api/v1/sightings/?limit=101", headers=headers)
        self.assertEqual(bad_limit.status_code, 422)

    def test_device_location_id_validation(self):
        headers = {"x-api-key": "test-mock-key"}

        for invalid_location in ["", "BAD LOCATION!", "LOC/01", "../etc"]:
            res = self.client.post(
                "/api/v1/devices/",
                headers=headers,
                json={"location_id": invalid_location, "is_active": True},
            )
            self.assertEqual(res.status_code, 422, f"Expected 422 for {invalid_location!r}")

        valid = self.client.post(
            "/api/v1/devices/",
            headers=headers,
            json={"location_id": "LOC-001_Gate-A", "is_active": True},
        )
        self.assertEqual(valid.status_code, 201)
        self.assertEqual(valid.json()["location_id"], "LOC-001_Gate-A")


if __name__ == "__main__":
    unittest.main()
