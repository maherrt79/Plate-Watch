import logging
import os
import re
import time
from datetime import datetime, timezone

import cv2

logger = logging.getLogger(__name__)


class ImageStorageManager:
    def __init__(self, storage_dir="./data/images", retention_days=7, jpeg_quality=85):
        self.storage_dir = storage_dir
        self.retention_days = max(1, int(retention_days))
        self.jpeg_quality = int(jpeg_quality)
        os.makedirs(self.storage_dir, exist_ok=True)

    def save_sighting_image(self, frame, plate_number, timestamp=None):
        """
        Save a single representative JPEG frame named YYYYMMDDHHMMSS_<plate>.jpg.
        Returns the saved file path or None on failure.
        """
        if frame is None:
            return None

        ts = timestamp or datetime.now(timezone.utc)
        safe_plate = re.sub(r'[^A-Za-z0-9_-]', '', str(plate_number).replace(' ', '-')) or 'UNKNOWN'
        stem = f"{ts.strftime('%Y%m%d%H%M%S')}_{safe_plate}"
        filepath = os.path.join(self.storage_dir, f"{stem}.jpg")

        if os.path.exists(filepath):
            ms = int(ts.microsecond / 1000)
            filepath = os.path.join(self.storage_dir, f"{stem}_{ms:03d}.jpg")

        try:
            ok = cv2.imwrite(filepath, frame, [cv2.IMWRITE_JPEG_QUALITY, self.jpeg_quality])
            if ok:
                return filepath
            logger.error("cv2.imwrite failed for %s", filepath)
        except Exception as exc:
            logger.error("Failed to save sighting image %s: %s", filepath, exc)
        return None

    def prune_old_images(self, now=None):
        """
        Delete .jpg files in storage_dir older than retention_days.
        Returns the number of deleted files.
        """
        if not os.path.isdir(self.storage_dir):
            return 0

        cutoff = (now if now is not None else time.time()) - (self.retention_days * 86400)
        deleted = 0
        for entry in os.listdir(self.storage_dir):
            if not entry.lower().endswith(".jpg"):
                continue
            path = os.path.join(self.storage_dir, entry)
            try:
                if os.path.isfile(path) and os.path.getmtime(path) < cutoff:
                    os.remove(path)
                    deleted += 1
            except OSError as exc:
                logger.warning("Failed to prune old image %s: %s", path, exc)

        if deleted:
            logger.info("Pruned %d image(s) older than %d days from %s", deleted, self.retention_days, self.storage_dir)
        return deleted
