import logging

from ultralytics import YOLO

logger = logging.getLogger(__name__)


class VehicleDetector:
    def __init__(self, model_path="models/yolo11n.pt", conf_threshold=0.25):
        """
        Initialize the VehicleDetector with a YOLO model.
        :param model_path: Path to the YOLO model file.
        :param conf_threshold: Minimum detection confidence threshold.
        """
        logger.info("Loading YOLO vehicle model from %s...", model_path)
        self.model = YOLO(model_path)
        self.conf_threshold = conf_threshold
        # Class IDs for vehicles in COCO dataset:
        # 2: car, 3: motorcycle, 5: bus, 7: truck
        self.vehicle_classes = [2, 3, 5, 7]

    def detect_vehicles(self, frame):
        """
        Detect and track vehicles in the given frame.
        :param frame: Input image frame.
        :return: List of detections [(x1, y1, x2, y2, score, class_id, track_id), ...]
        """
        results = self.model.track(frame, persist=True, verbose=False)[0]
        detections = []

        for box in results.boxes:
            class_id = int(box.cls[0])
            score = float(box.conf[0])
            if class_id in self.vehicle_classes and score >= self.conf_threshold:
                x1, y1, x2, y2 = map(int, box.xyxy[0])
                track_id = int(box.id[0]) if box.id is not None else -1
                detections.append((x1, y1, x2, y2, score, class_id, track_id))

        return detections
