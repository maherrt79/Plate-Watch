import logging
import os
import random
import re
import sys
import time
from datetime import datetime, timezone

logger = logging.getLogger(__name__)

EDGE_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if EDGE_ROOT not in sys.path:
    sys.path.append(EDGE_ROOT)

LOCATION_ID_PATTERN = re.compile(r'^[A-Za-z0-9_-]+$')


def validate_location_id(location_id):
    if not location_id or not isinstance(location_id, str) or not LOCATION_ID_PATTERN.fullmatch(location_id):
        raise ValueError(f"Invalid or missing locationId: {location_id!r}")
    return location_id


def resolve_model_path(configured_path, default_rel_path):
    candidate = configured_path or default_rel_path
    if os.path.isabs(candidate):
        return candidate

    direct = os.path.join(EDGE_ROOT, candidate)
    if os.path.exists(direct):
        return direct

    in_models = os.path.join(EDGE_ROOT, "models", os.path.basename(candidate))
    if os.path.exists(in_models):
        return in_models

    return direct


def utc_now_iso():
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


class MockVideoProcessor:
    def __init__(self, config, cloud_client):
        self.config = config
        self.cloud_client = cloud_client
        self.location_id = validate_location_id(config.get('locationId'))
        self.mock_plates = config.get('mockPlates', [])
        self.mock_locations = config.get('mockLocations', [])
        self.running = False

    def start(self):
        self.running = True
        logger.info("Starting Mock Video Processor...")

        while self.running:
            time.sleep(random.uniform(0.5, 1.5))
            if random.random() < 0.5:
                self._trigger_mock_sighting()

    def stop(self):
        self.running = False
        logger.info("Stopping Mock Video Processor...")

    def _trigger_mock_sighting(self):
        plate = random.choice(self.mock_plates) if self.mock_plates else self._generate_random_plate()
        location = random.choice(self.mock_locations) if self.mock_locations else self.location_id

        vehicle_make = None
        vehicle_model = None
        vehicle_color = None

        if random.random() < 0.8:
            makes = ["Toyota", "Honda", "Ford", "Chevrolet", "BMW", "Mercedes", "Tesla"]
            models_map = {
                "Toyota": ["Camry", "Corolla", "RAV4"],
                "Honda": ["Civic", "Accord", "CR-V"],
                "Ford": ["F-150", "Mustang", "Explorer"],
                "Chevrolet": ["Silverado", "Malibu", "Equinox"],
                "BMW": ["3 Series", "5 Series", "X5"],
                "Mercedes": ["C-Class", "E-Class", "GLC"],
                "Tesla": ["Model 3", "Model Y", "Model S"],
            }
            colors = ["White", "Black", "Silver", "Gray", "Red", "Blue", "Green"]

            vehicle_make = random.choice(makes)
            vehicle_model = random.choice(models_map[vehicle_make])
            vehicle_color = random.choice(colors)

        direction = random.choice(["Entering", "Exiting"]) if random.random() < 0.9 else None

        sighting = {
            "plateNumber": plate,
            "timestamp": utc_now_iso(),
            "locationId": location,
            "vehicleMake": vehicle_make,
            "vehicleModel": vehicle_model,
            "vehicleColor": vehicle_color,
            "direction": direction,
        }

        logger.info("Mock Sighting Detected: %s at %s", plate, location)
        self.cloud_client.send_sighting(sighting)

    def _generate_random_plate(self):
        letters = "".join(random.choices("ABCDEFGHIJKLMNOPQRSTUVWXYZ", k=3))
        numbers = "".join(random.choices("0123456789", k=3))
        return f"{letters}-{numbers}"


class RealVideoProcessor:
    def __init__(self, config, cloud_client):
        self.config = config
        self.cloud_client = cloud_client
        self.location_id = validate_location_id(config.get('locationId'))
        self.camera_source = config.get('cameraSource')
        self.running = False

        import anpr_core.config as anpr_config
        from anpr_core.core_logic import VehicleTracker, process_plate_detection
        from anpr_core.paddle_reader import PaddleLicenseReader
        from anpr_core.vehicle_detector import VehicleDetector
        from anpr_core.yolo_plate_detector import YoloPlateDetector
        from core.image_storage import ImageStorageManager

        self._process_plate_detection = process_plate_detection
        self._anpr_config = anpr_config
        self._anpr_config.FRAME_SKIP_RATE = int(config.get('frameSkipRate', 5))
        self._anpr_config.PLATE_FORMAT = str(config.get('plateFormat', 'UK')).upper()
        if config.get('plateRegex'):
            self._anpr_config.CUSTOM_PLATE_REGEX = config['plateRegex']
        if 'strictPlateValidation' in config:
            self._anpr_config.ENABLE_STRICT_REGEX = bool(config['strictPlateValidation'])
        elif 'strictPlateRegex' in config:
            self._anpr_config.ENABLE_STRICT_REGEX = bool(config['strictPlateRegex'])

        storage_dir = config.get('storageDirectory', './data/images')
        if not os.path.isabs(storage_dir):
            storage_dir = os.path.join(EDGE_ROOT, storage_dir)
        retention_days = int(config.get('imageRetentionDays', 7))
        self.image_storage = ImageStorageManager(storage_dir=storage_dir, retention_days=retention_days)
        self.image_storage.prune_old_images()
        self._last_prune_time = time.time()

        conf_threshold = float(config.get('confidenceThreshold', 0.25))
        vehicle_model_path = resolve_model_path(config.get('yoloModel'), "models/yolo11n.pt")
        plate_model_path = resolve_model_path(config.get('plateModel'), "models/yolo11n-plate.pt")

        logger.info("Initializing ANPR Core Models...")
        self.vehicle_detector = VehicleDetector(model_path=vehicle_model_path, conf_threshold=conf_threshold)
        self.reader = PaddleLicenseReader(lang='en')
        self.plate_detector = YoloPlateDetector(model_path=plate_model_path, conf_threshold=conf_threshold)
        self.tracker = VehicleTracker()

    def stop(self):
        self.running = False
        logger.info("Stopping Real Video Processor...")

    def _resolve_camera_source(self):
        if isinstance(self.camera_source, str) and not os.path.isabs(self.camera_source):
            candidate = os.path.join(EDGE_ROOT, self.camera_source)
            if os.path.exists(candidate):
                return candidate
        return self.camera_source

    def start(self):
        import cv2

        self.running = True
        source = self._resolve_camera_source()
        is_video_file = isinstance(source, str) and os.path.isfile(source)
        logger.info("Starting Real Video Processor using source: %s", source)

        cap = cv2.VideoCapture(source)
        if not cap.isOpened():
            logger.error("Failed to open video source: %s", source)
            return

        frame_count = 0
        reconnect_delay = 1.0

        try:
            while self.running:
                ret, frame = cap.read()
                if not ret:
                    if is_video_file:
                        logger.info("End of video stream. Looping...")
                        cap.set(cv2.CAP_PROP_POS_FRAMES, 0)
                        continue

                    logger.warning(
                        "Lost live camera stream (%s). Reconnecting in %.1fs...",
                        source,
                        reconnect_delay,
                    )
                    cap.release()
                    time.sleep(reconnect_delay)
                    if not self.running:
                        break
                    cap = cv2.VideoCapture(source)
                    if cap.isOpened():
                        logger.info("Reconnected to live stream: %s", source)
                        reconnect_delay = 1.0
                    else:
                        reconnect_delay = min(reconnect_delay * 2.0, 30.0)
                    continue

                reconnect_delay = 1.0
                frame_count += 1
                if frame_count % self._anpr_config.FRAME_SKIP_RATE == 0:
                    self.process_frame(frame, frame_count)

                time.sleep(0.001)
        finally:
            cap.release()

    def process_frame(self, frame, frame_count):
        detections = self.vehicle_detector.detect_vehicles(frame)

        if detections:
            for (x1, y1, x2, y2, conf, class_id, track_id) in detections:
                if track_id != -1:
                    self.tracker.update(track_id, frame_count)

                    plate_text, plate_conf, plate_area = self._process_plate_detection(
                        frame, (x1, y1, x2, y2), self.plate_detector, self.reader, None
                    )

                    if plate_text:
                        self.tracker.add_read(track_id, plate_text, plate_conf, plate_area, frame=frame)

        exiting_vehicles = self.tracker.check_exiting_vehicles(frame_count)

        now = time.time()
        if now - self._last_prune_time >= 3600:
            self.image_storage.prune_old_images(now=now)
            self._last_prune_time = now

        for _, plate_data in exiting_vehicles.items():
            final_plate = plate_data['best_plate']
            confidence = plate_data['confidence']
            history = plate_data['history']
            best_frame = plate_data.get('best_frame')

            logger.info(
                "FINALIZED PLATE: %s (Conf: %.2f, Reads: %d)",
                final_plate,
                confidence,
                len(history),
            )

            if best_frame is not None:
                self.image_storage.save_sighting_image(best_frame, final_plate)

            sighting = {
                "plateNumber": final_plate,
                "timestamp": utc_now_iso(),
                "locationId": self.location_id,
                "vehicleMake": None,
                "vehicleModel": None,
                "vehicleColor": None,
                "direction": "Exiting",
            }
            self.cloud_client.send_sighting(sighting)
