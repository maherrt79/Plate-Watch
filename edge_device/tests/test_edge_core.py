import os
import signal
import sys
import tempfile
import time
import types
import unittest
from datetime import datetime, timezone
from unittest.mock import MagicMock, patch

import numpy as np

EDGE_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if EDGE_ROOT not in sys.path:
    sys.path.insert(0, EDGE_ROOT)

import anpr_core.config as anpr_config  # noqa: E402
import main as edge_main  # noqa: E402
from anpr_core.core_logic import VehicleTracker, validate_and_clean_plate  # noqa: E402
from core.image_storage import ImageStorageManager  # noqa: E402
from core.video_processor import MockVideoProcessor, RealVideoProcessor, validate_location_id  # noqa: E402
from transmission.cloud_client import CloudClient  # noqa: E402


class TestPlateValidationAndTracker(unittest.TestCase):
    def setUp(self):
        self._orig_flags = (
            anpr_config.ENABLE_CHAR_CORRECTION,
            anpr_config.ENABLE_STRICT_REGEX,
            anpr_config.ENABLE_POSITIONAL_VOTING,
            anpr_config.ENABLE_RESOLUTION_WEIGHTING,
            anpr_config.ENABLE_CONFIDENCE_WEIGHTING,
            anpr_config.PLATE_FORMAT,
            anpr_config.CUSTOM_PLATE_REGEX,
        )
        anpr_config.ENABLE_CHAR_CORRECTION = True
        anpr_config.ENABLE_STRICT_REGEX = True
        anpr_config.ENABLE_POSITIONAL_VOTING = True
        anpr_config.ENABLE_RESOLUTION_WEIGHTING = True
        anpr_config.ENABLE_CONFIDENCE_WEIGHTING = True
        anpr_config.PLATE_FORMAT = "UK"
        anpr_config.CUSTOM_PLATE_REGEX = None

    def tearDown(self):
        (
            anpr_config.ENABLE_CHAR_CORRECTION,
            anpr_config.ENABLE_STRICT_REGEX,
            anpr_config.ENABLE_POSITIONAL_VOTING,
            anpr_config.ENABLE_RESOLUTION_WEIGHTING,
            anpr_config.ENABLE_CONFIDENCE_WEIGHTING,
            anpr_config.PLATE_FORMAT,
            anpr_config.CUSTOM_PLATE_REGEX,
        ) = self._orig_flags

    def test_validate_and_clean_plate(self):
        self.assertEqual(validate_and_clean_plate("ab12cde"), (True, "AB12 CDE"))
        # 0->O in letter pos, I->1 and Z->2 in digit pos
        self.assertEqual(validate_and_clean_plate("0BIZ CDE"), (True, "OB12 CDE"))
        self.assertEqual(validate_and_clean_plate("123"), (False, None))

    def test_generic_plate_format(self):
        anpr_config.PLATE_FORMAT = "GENERIC"
        self.assertEqual(validate_and_clean_plate("abc-123"), (True, "ABC123"))
        self.assertEqual(validate_and_clean_plate("12"), (False, None))

    def test_tracker_evicts_exited_vehicles_and_normalizes_confidence(self):
        tracker = VehicleTracker()
        tracker.update(1, 1)
        tracker.add_read(1, "AB12 CDE", 0.92, 50000)

        self.assertEqual(tracker.check_exiting_vehicles(10), {})
        self.assertIn(1, tracker.vehicle_data)

        exited = tracker.check_exiting_vehicles(20)
        self.assertIn(1, exited)
        self.assertEqual(exited[1]["best_plate"], "AB12 CDE")
        self.assertGreaterEqual(exited[1]["confidence"], 0.0)
        self.assertLessEqual(exited[1]["confidence"], 1.0)
        self.assertAlmostEqual(exited[1]["confidence"], 0.92, places=4)
        self.assertNotIn(1, tracker.vehicle_data)

    def test_tracker_keeps_best_confidence_frame(self):
        tracker = VehicleTracker()
        tracker.update(3, 1)
        low_frame = np.zeros((10, 10, 3), dtype=np.uint8)
        high_frame = np.full((10, 10, 3), 255, dtype=np.uint8)

        tracker.add_read(3, "AB12 CDE", 0.60, 5000, frame=low_frame)
        tracker.add_read(3, "AB12 CDE", 0.95, 5000, frame=high_frame)

        exited = tracker.check_exiting_vehicles(25)
        self.assertIn(3, exited)
        self.assertTrue(np.array_equal(exited[3]["best_frame"], high_frame))
        self.assertNotIn(3, tracker.vehicle_data)

    def test_positional_consensus_overrides_single_winner(self):
        tracker = VehicleTracker()
        tracker.update(7, 1)
        # Single highest-scoring read has an error at pos 4 ('X'),
        # while the other two reads agree on 'C' at pos 4 and 'D','E' at pos 5,6.
        tracker.add_read(7, "AB12 XDE", 0.95, 5000)
        tracker.add_read(7, "AB12 CYE", 0.80, 5000)
        tracker.add_read(7, "AB12 CDZ", 0.80, 5000)

        exited = tracker.check_exiting_vehicles(25)
        self.assertEqual(exited[7]["best_plate"], "AB12 CDE")


class TestLocationAndVideoProcessor(unittest.TestCase):
    def test_validate_location_id(self):
        self.assertEqual(validate_location_id("LOC-001_Gate-A"), "LOC-001_Gate-A")
        with self.assertRaises(ValueError):
            validate_location_id("")
        with self.assertRaises(ValueError):
            validate_location_id("BAD LOCATION!")

    def test_mock_processor_rejects_invalid_location(self):
        with self.assertRaises(ValueError):
            MockVideoProcessor({"locationId": ""}, MagicMock())

    def test_real_processor_never_uses_mock_locations(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            cfg = {
                "locationId": "GATE_NORTH_01",
                "mockLocations": ["FAKE_LOC_A", "FAKE_LOC_B"],
                "confidenceThreshold": 0.4,
                "storageDirectory": tmpdir,
            }
            client = MagicMock()

            fake_vd_mod = types.ModuleType("anpr_core.vehicle_detector")
            fake_vd_mod.VehicleDetector = MagicMock()
            fake_vd_mod.VehicleDetector.return_value.detect_vehicles.return_value = []

            fake_pr_mod = types.ModuleType("anpr_core.paddle_reader")
            fake_pr_mod.PaddleLicenseReader = MagicMock()

            fake_pd_mod = types.ModuleType("anpr_core.yolo_plate_detector")
            fake_pd_mod.YoloPlateDetector = MagicMock()

            with patch.dict(
                sys.modules,
                {
                    "anpr_core.vehicle_detector": fake_vd_mod,
                    "anpr_core.paddle_reader": fake_pr_mod,
                    "anpr_core.yolo_plate_detector": fake_pd_mod,
                },
            ):
                proc = RealVideoProcessor(cfg, client)
                proc.tracker.update(1, 1)
                proc.tracker.add_read(1, "AB12 CDE", 0.9, 5000)
                proc.process_frame(frame=None, frame_count=20)

            client.send_sighting.assert_called_once()
            payload = client.send_sighting.call_args[0][0]
            self.assertEqual(payload["locationId"], "GATE_NORTH_01")
            self.assertEqual(payload["plateNumber"], "AB12 CDE")


class TestImageStorage(unittest.TestCase):
    def test_save_and_prune_old_images(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            storage = ImageStorageManager(storage_dir=tmpdir, retention_days=7, jpeg_quality=80)
            frame = np.zeros((32, 64, 3), dtype=np.uint8)
            ts = datetime(2026, 1, 1, 12, 30, 45, tzinfo=timezone.utc)

            saved_path = storage.save_sighting_image(frame, "AB12 CDE", timestamp=ts)
            self.assertIsNotNone(saved_path)
            self.assertEqual(os.path.basename(saved_path), "20260101123045_AB12-CDE.jpg")
            self.assertTrue(os.path.isfile(saved_path))

            # Mark saved file as 10 days old and prune
            now = time.time()
            old_mtime = now - (10 * 86400)
            os.utime(saved_path, (old_mtime, old_mtime))

            fresh_path = storage.save_sighting_image(frame, "XY99 ZZZ", timestamp=ts)
            self.assertEqual(storage.prune_old_images(now=now), 1)
            self.assertFalse(os.path.exists(saved_path))
            self.assertTrue(os.path.exists(fresh_path))


class TestCloudClient(unittest.TestCase):
    def test_retries_and_offline_sqlite_drain(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            db_path = os.path.join(tmpdir, "pending.db")
            cfg = {
                "apiEndpoint": "http://localhost:8000/api/v1",
                "apiKey": "test-key",
                "queueDbPath": db_path,
            }
            client = CloudClient(cfg, retry_delays=(0.0, 0.0), start_worker=False)
            try:
                ok_resp = MagicMock(status_code=201, text="Created")

                # 1. Transient failure twice, succeeds on 3rd attempt
                client.session.post = MagicMock(
                    side_effect=[ConnectionError("down"), ConnectionError("down"), ok_resp]
                )
                self.assertTrue(
                    client.send_sighting_sync({"plateNumber": "AB12 CDE", "locationId": "LOC-1"})
                )
                self.assertEqual(client.session.post.call_count, 3)

                # 2. Full outage queues offline
                client.session.post = MagicMock(side_effect=ConnectionError("offline"))
                self.assertFalse(
                    client.send_sighting_sync({"plateNumber": "XY99 ZZZ", "locationId": "LOC-1"})
                )
                self.assertEqual(client._pending_count(), 1)

                # 3. Subsequent success drains offline queue too
                client.session.post = MagicMock(return_value=ok_resp)
                self.assertTrue(
                    client.send_sighting_sync({"plateNumber": "CD34 EFG", "locationId": "LOC-1"})
                )
                self.assertEqual(client._pending_count(), 0)
                self.assertEqual(client.session.post.call_count, 2)
            finally:
                client.close()

    def test_cloud_client_send_heartbeat(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            db_path = os.path.join(tmpdir, "pending.db")
            cfg = {
                "apiEndpoint": "http://localhost:8000/api/v1",
                "apiKey": "test-key",
                "queueDbPath": db_path,
            }
            client = CloudClient(cfg, retry_delays=(0.0,), start_worker=False)
            try:
                self.assertFalse(client.send_heartbeat())

                client.session.post = MagicMock(return_value=MagicMock(status_code=200))
                self.assertTrue(client.send_heartbeat("dev-uuid-1"))
                client.session.post.assert_called_once_with(
                    "http://localhost:8000/api/v1/devices/dev-uuid-1/heartbeat",
                    timeout=5,
                )

                client.session.post = MagicMock(side_effect=ConnectionError("unreachable"))
                self.assertFalse(client.send_heartbeat("dev-uuid-1"))
            finally:
                client.close()


class TestEdgeMain(unittest.TestCase):
    def test_load_config_resolves_from_edge_root_across_cwd(self):
        orig_cwd = os.getcwd()
        with tempfile.TemporaryDirectory() as tmpdir:
            try:
                os.chdir(tmpdir)
                with patch.dict(os.environ, {"PLATEWATCH_LOCATION_ID": "OVERRIDE-LOC-99"}, clear=False):
                    cfg = edge_main.load_config()
                    rel_cfg = edge_main.load_config("config/device_config.yaml")
            finally:
                os.chdir(orig_cwd)

        self.assertEqual(cfg["locationId"], "OVERRIDE-LOC-99")
        self.assertIn("apiEndpoint", cfg)
        self.assertEqual(rel_cfg["apiEndpoint"], cfg["apiEndpoint"])

    def test_register_shutdown_handlers_triggers_processor_stop_on_sigterm(self):
        processor = MagicMock()
        previous_handler = edge_main.register_shutdown_handlers(processor)
        try:
            handler = signal.getsignal(signal.SIGTERM)
            self.assertTrue(callable(handler))
            handler(signal.SIGTERM, None)
            processor.stop.assert_called_once()
        finally:
            if previous_handler is not None:
                signal.signal(signal.SIGTERM, previous_handler)


if __name__ == "__main__":
    unittest.main()
