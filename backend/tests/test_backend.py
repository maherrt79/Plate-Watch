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
from app.core.rate_limit import rate_limiter  # noqa: E402
from app.core.security import hash_password  # noqa: E402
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
        settings.RATE_LIMIT_ENABLED = True
        settings.RATE_LIMIT_PER_MINUTE = 120
        settings.LOGIN_RATE_LIMIT_PER_MINUTE = 10
        rate_limiter.reset()
        with self.TestingSessionLocal() as db:
            db.query(models.AuditLog).delete()
            db.query(models.User).delete()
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

        # Provisioned device key works even when USE_MOCK_AUTH=True
        device_headers = {"x-api-key": raw_api_key}
        dev_mock_sighting = self.client.post(
            "/api/v1/sightings/",
            headers=device_headers,
            json={
                "plateNumber": "DEV-000",
                "timestamp": "2026-01-01T14:55:00Z",
                "locationId": "LOC-EDGE-99",
            },
        )
        self.assertEqual(dev_mock_sighting.status_code, 201)

        # Production auth mode using provisioned device key
        settings.USE_MOCK_AUTH = False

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

        # Device role cannot mutate device registry -> 403
        forbidden_patch = self.client.patch(
            f"/api/v1/devices/{device_id}",
            headers=device_headers,
            json={"is_active": False},
        )
        self.assertEqual(forbidden_patch.status_code, 403)

        # Admin deactivates device -> provisioned key rejected with 401
        settings.USE_MOCK_AUTH = True
        deact = self.client.patch(
            f"/api/v1/devices/{device_id}",
            headers=mock_headers,
            json={"is_active": False},
        )
        self.assertEqual(deact.status_code, 200)
        self.assertFalse(deact.json()["is_active"])

        settings.USE_MOCK_AUTH = False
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

    def _seed_user(self, username: str, password: str, role: str) -> None:
        with self.TestingSessionLocal() as db:
            db.add(
                models.User(
                    username=username,
                    password_hash=hash_password(password),
                    role=role,
                    is_active=True,
                )
            )
            db.commit()

    def test_jwt_login_refresh_me_and_rbac(self):
        settings.USE_MOCK_AUTH = False
        self._seed_user("admin1", "Secret123!", "admin")
        self._seed_user("operator1", "Secret123!", "operator")
        self._seed_user("viewer1", "Secret123!", "viewer")

        bad_login = self.client.post(
            "/api/v1/auth/login",
            json={"username": "admin1", "password": "wrong"},
        )
        self.assertEqual(bad_login.status_code, 401)

        admin_login = self.client.post(
            "/api/v1/auth/login",
            json={"username": "admin1", "password": "Secret123!"},
        )
        self.assertEqual(admin_login.status_code, 200)
        admin_tokens = admin_login.json()
        admin_headers = {"Authorization": f"Bearer {admin_tokens['access_token']}"}
        self.assertEqual(admin_tokens["user"]["role"], "admin")

        me = self.client.get("/api/v1/auth/me", headers=admin_headers)
        self.assertEqual(me.status_code, 200)
        self.assertEqual(me.json()["username"], "admin1")

        refreshed = self.client.post(
            "/api/v1/auth/refresh",
            json={"refresh_token": admin_tokens["refresh_token"]},
        )
        self.assertEqual(refreshed.status_code, 200)
        self.assertTrue(refreshed.json()["access_token"])

        viewer_login = self.client.post(
            "/api/v1/auth/login",
            json={"username": "viewer1", "password": "Secret123!"},
        )
        viewer_headers = {"Authorization": f"Bearer {viewer_login.json()['access_token']}"}

        # Viewer can read, cannot write hotlists, sightings, or devices
        self.assertEqual(self.client.get("/api/v1/sightings/", headers=viewer_headers).status_code, 200)
        self.assertEqual(
            self.client.post(
                "/api/v1/hotlists/",
                headers=viewer_headers,
                json={"plate_number": "VIEW-1", "description": "No", "category": "danger"},
            ).status_code,
            403,
        )
        self.assertEqual(
            self.client.post(
                "/api/v1/devices/",
                headers=viewer_headers,
                json={"location_id": "LOC-VIEW-1"},
            ).status_code,
            403,
        )

        # Operator can create hotlists & sightings, cannot register devices
        op_login = self.client.post(
            "/api/v1/auth/login",
            json={"username": "operator1", "password": "Secret123!"},
        )
        op_headers = {"Authorization": f"Bearer {op_login.json()['access_token']}"}
        self.assertEqual(
            self.client.post(
                "/api/v1/hotlists/",
                headers=op_headers,
                json={"plate_number": "OP-999", "description": "Watch", "category": "banned"},
            ).status_code,
            201,
        )
        self.assertEqual(
            self.client.post(
                "/api/v1/devices/",
                headers=op_headers,
                json={"location_id": "LOC-OP-1"},
            ).status_code,
            403,
        )

        # Admin can create new user and view audit logs
        created_user = self.client.post(
            "/api/v1/auth/users",
            headers=admin_headers,
            json={"username": "analyst2", "password": "Password99!", "role": "viewer"},
        )
        self.assertEqual(created_user.status_code, 201)
        logs = self.client.get("/api/v1/auth/audit-logs", headers=admin_headers)
        self.assertEqual(logs.status_code, 200)
        actions = [entry["action"] for entry in logs.json()]
        self.assertIn("hotlist.create", actions)
        self.assertIn("user.create", actions)

    def test_rate_limiting_returns_429(self):
        headers = {"x-api-key": "test-mock-key"}
        orig_limit = settings.RATE_LIMIT_PER_MINUTE
        settings.RATE_LIMIT_PER_MINUTE = 3
        rate_limiter.reset()
        try:
            for _ in range(3):
                self.assertEqual(self.client.get("/api/v1/sightings/", headers=headers).status_code, 200)
            blocked = self.client.get("/api/v1/sightings/", headers=headers)
            self.assertEqual(blocked.status_code, 429)
            self.assertIn("retry-after", {k.lower() for k in blocked.headers.keys()})
        finally:
            settings.RATE_LIMIT_PER_MINUTE = orig_limit
            rate_limiter.reset()

    def test_websocket_alerts_auth_broadcast_and_ack(self):
        from starlette.websockets import WebSocketDisconnect

        settings.USE_MOCK_AUTH = False
        self._seed_user("operator_ws", "Secret123!", "operator")
        login = self.client.post(
            "/api/v1/auth/login",
            json={"username": "operator_ws", "password": "Secret123!"},
        )
        token = login.json()["access_token"]
        op_headers = {"Authorization": f"Bearer {token}"}

        # Unauthenticated WebSocket rejected with 4401
        with self.assertRaises(WebSocketDisconnect) as ctx:
            with self.client.websocket_connect("/ws/alerts"):
                pass
        self.assertEqual(ctx.exception.code, 4401)

        # Create hotlist and listen for real-time alert & ack broadcasts
        self.assertEqual(
            self.client.post(
                "/api/v1/hotlists/",
                headers=op_headers,
                json={"plate_number": "ALERT-99", "description": "Stolen", "category": "danger"},
            ).status_code,
            201,
        )

        with self.client.websocket_connect(f"/ws/alerts?token={token}") as ws:
            hello = ws.receive_json()
            self.assertEqual(hello["type"], "connected")
            self.assertEqual(hello["subject"], "operator_ws")

            sighting = self.client.post(
                "/api/v1/sightings/",
                headers=op_headers,
                json={
                    "plateNumber": "alert-99",
                    "timestamp": "2026-01-01T16:00:00Z",
                    "locationId": "JABLEH_NORTH",
                },
            )
            self.assertEqual(sighting.status_code, 201)
            sighting_id = sighting.json()["id"]

            alert_msg = ws.receive_json()
            self.assertEqual(alert_msg["type"], "alert")
            self.assertEqual(alert_msg["sighting_id"], sighting_id)
            self.assertEqual(alert_msg["plate_number"], "ALERT-99")
            self.assertEqual(alert_msg["severity"], "critical")

            ack = self.client.post(f"/api/v1/sightings/{sighting_id}/ack", headers=op_headers)
            self.assertEqual(ack.status_code, 200)
            self.assertEqual(ack.json()["acknowledged_by"], "operator_ws")

            ack_msg = ws.receive_json()
            self.assertEqual(ack_msg["type"], "alert_ack")
            self.assertEqual(ack_msg["sighting_id"], sighting_id)
            self.assertEqual(ack_msg["acknowledged_by"], "operator_ws")


if __name__ == "__main__":
    unittest.main()
