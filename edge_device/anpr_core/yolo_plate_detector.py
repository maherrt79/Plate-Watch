import logging

from ultralytics import YOLO

logger = logging.getLogger(__name__)


class YoloPlateDetector:
    def __init__(self, model_path="models/yolo11n-plate.pt", conf_threshold=0.25):
        """
        Initialize the YoloPlateDetector.
        :param model_path: Path to the YOLO model file trained on plates.
        :param conf_threshold: Minimum detection confidence threshold.
        """
        logger.info("Loading YOLO plate model from %s...", model_path)
        self.model = YOLO(model_path)
        self.conf_threshold = conf_threshold

    def detect_plate(self, image):
        """
        Detect license plate in the given image (usually a vehicle crop).
        :param image: Input image.
        :return: Bounding box [x, y, w, h] of the best plate, or None.
        """
        results = self.model(image, verbose=False)[0]

        best_box = None
        max_conf = self.conf_threshold

        for box in results.boxes:
            conf = float(box.conf[0])
            if conf >= max_conf:
                max_conf = conf
                x1, y1, x2, y2 = map(int, box.xyxy[0])
                best_box = [x1, y1, x2 - x1, y2 - y1]

        return best_box
