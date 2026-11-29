import logging
from threading import Lock
from typing import Any, Dict, Optional, Set

from fastapi import WebSocket

logger = logging.getLogger(__name__)


def map_category_to_severity(category: Optional[str]) -> str:
    """Map hotlist category labels to standardized WebSocket alert severity levels."""
    normalized = (category or "").strip().lower()
    if normalized == "danger":
        return "critical"
    if normalized == "banned":
        return "warning"
    return "info"


class AlertConnectionManager:
    """Tracks authenticated WebSocket clients subscribed to /ws/alerts."""

    def __init__(self) -> None:
        self._connections: Set[WebSocket] = set()
        self._lock = Lock()

    async def connect(self, websocket: WebSocket) -> None:
        await websocket.accept()
        with self._lock:
            self._connections.add(websocket)

    def disconnect(self, websocket: WebSocket) -> None:
        with self._lock:
            self._connections.discard(websocket)

    def active_count(self) -> int:
        with self._lock:
            return len(self._connections)

    async def broadcast_json(self, payload: Dict[str, Any]) -> None:
        with self._lock:
            clients = list(self._connections)

        stale: list[WebSocket] = []
        for ws in clients:
            try:
                await ws.send_json(payload)
            except Exception as exc:
                logger.debug("Removing closed WebSocket client during broadcast: %s", exc)
                stale.append(ws)

        if stale:
            with self._lock:
                for ws in stale:
                    self._connections.discard(ws)


alert_manager = AlertConnectionManager()
