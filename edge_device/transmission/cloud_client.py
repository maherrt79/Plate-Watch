import json
import logging
import os
import queue
import sqlite3
import threading
import time

import requests

logger = logging.getLogger(__name__)


class CloudClient:
    def __init__(self, config, retry_delays=(1.0, 2.0, 4.0), start_worker=True):
        self.api_url = config['apiEndpoint'].rstrip('/')
        self.api_key = config['apiKey']
        self.device_id = config.get('deviceId')
        self.heartbeat_interval = float(config.get('heartbeatIntervalSeconds', 60))
        self._last_heartbeat = 0.0
        self.retry_delays = tuple(retry_delays)
        self.headers = {
            "x-api-key": self.api_key,
            "Content-Type": "application/json",
        }
        self.session = requests.Session()
        self.session.headers.update(self.headers)

        self.db_path = config.get('queueDbPath', './data/pending_sightings.db')
        db_dir = os.path.dirname(os.path.abspath(self.db_path))
        if db_dir:
            os.makedirs(db_dir, exist_ok=True)
        self._db_lock = threading.Lock()
        self._init_db()

        self._queue = queue.Queue()
        self._stop_event = threading.Event()
        self._worker = None
        if start_worker:
            self._worker = threading.Thread(target=self._worker_loop, daemon=True, name="cloud-client-worker")
            self._worker.start()

    def _init_db(self):
        with self._db_lock:
            with sqlite3.connect(self.db_path) as conn:
                conn.execute(
                    """
                    CREATE TABLE IF NOT EXISTS pending_sightings (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        payload TEXT NOT NULL,
                        created_at REAL NOT NULL
                    )
                    """
                )
                conn.commit()

    def _enqueue_offline(self, payload):
        serialized = json.dumps(payload)
        with self._db_lock:
            with sqlite3.connect(self.db_path) as conn:
                conn.execute(
                    "INSERT INTO pending_sightings (payload, created_at) VALUES (?, ?)",
                    (serialized, time.time()),
                )
                conn.commit()

    def _pending_count(self):
        with self._db_lock:
            with sqlite3.connect(self.db_path) as conn:
                row = conn.execute("SELECT COUNT(*) FROM pending_sightings").fetchone()
                return row[0] if row else 0

    def _post_with_retries(self, payload):
        url = f"{self.api_url}/sightings/"
        max_attempts = len(self.retry_delays) + 1
        for attempt in range(max_attempts):
            try:
                response = self.session.post(url, json=payload, timeout=5)
                if response.status_code == 201:
                    logger.info("Successfully sent sighting: %s", payload['plateNumber'])
                    return True
                logger.error(
                    "Failed to send sighting (attempt %d/%d). Status: %s, Response: %s",
                    attempt + 1,
                    max_attempts,
                    response.status_code,
                    response.text,
                )
                # Do not retry deterministic 4xx client errors (except 429)
                if 400 <= response.status_code < 500 and response.status_code != 429:
                    return False
            except Exception as exc:
                logger.error(
                    "Error sending sighting (attempt %d/%d): %s",
                    attempt + 1,
                    max_attempts,
                    exc,
                )

            if attempt < len(self.retry_delays):
                delay = self.retry_delays[attempt]
                if delay > 0:
                    time.sleep(delay)

        return False

    def drain_pending(self, max_items=50):
        """
        Attempt to deliver persisted offline sightings in FIFO order.
        Stops on first failure to preserve ordering and avoid hammering an offline backend.
        """
        sent = 0
        while sent < max_items:
            with self._db_lock:
                with sqlite3.connect(self.db_path) as conn:
                    row = conn.execute(
                        "SELECT id, payload FROM pending_sightings ORDER BY id ASC LIMIT 1"
                    ).fetchone()
            if not row:
                break

            row_id, raw_payload = row
            payload = json.loads(raw_payload)
            if self._post_with_retries(payload):
                with self._db_lock:
                    with sqlite3.connect(self.db_path) as conn:
                        conn.execute("DELETE FROM pending_sightings WHERE id = ?", (row_id,))
                        conn.commit()
                sent += 1
            else:
                break
        return sent

    def send_sighting_sync(self, payload):
        """
        Synchronously deliver a sighting (or queue to SQLite on outage).
        Drains any previously queued sightings upon success.
        """
        if self._post_with_retries(payload):
            self.drain_pending()
            return True

        self._enqueue_offline(payload)
        logger.warning("Sighting queued offline for %s", payload.get('plateNumber'))
        return False

    def send_sighting(self, payload):
        """
        Queue a sighting for non-blocking background delivery.
        Falls back to synchronous delivery if worker thread is disabled.
        """
        if self._worker is None:
            return self.send_sighting_sync(payload)
        self._queue.put(payload)
        return True

    def send_heartbeat(self, device_id=None):
        target_id = device_id or self.device_id
        if not target_id:
            return False
        url = f"{self.api_url}/devices/{target_id}/heartbeat"
        try:
            response = self.session.post(url, timeout=5)
            if response.status_code == 200:
                logger.debug("Heartbeat acknowledged for device %s", target_id)
                return True
            logger.warning("Heartbeat failed for device %s. Status: %s", target_id, response.status_code)
            return False
        except Exception as exc:
            logger.warning("Error sending heartbeat for device %s: %s", target_id, exc)
            return False

    def _worker_loop(self):
        while not self._stop_event.is_set() or not self._queue.empty():
            if self.device_id and not self._stop_event.is_set():
                now = time.time()
                if now - self._last_heartbeat >= self.heartbeat_interval:
                    self.send_heartbeat()
                    self._last_heartbeat = now

            try:
                payload = self._queue.get(timeout=0.5)
            except queue.Empty:
                if not self._stop_event.is_set() and self._pending_count() > 0:
                    self.drain_pending()
                continue

            try:
                self.send_sighting_sync(payload)
            finally:
                self._queue.task_done()

    def close(self, timeout=5.0):
        self._stop_event.set()
        if self._worker is not None and self._worker.is_alive():
            self._worker.join(timeout=timeout)
        self.session.close()
