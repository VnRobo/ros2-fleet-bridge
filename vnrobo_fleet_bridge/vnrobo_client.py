"""Legacy HTTP transport for private receivers."""

import json
import logging
from datetime import datetime, timezone
from typing import Any

try:
    import requests
except ImportError:
    requests = None

logger = logging.getLogger(__name__)


class VnRoboClient:
    def __init__(
        self, api_key: str, robot_id: str, endpoint: str | None = None, *, base_url: str | None = None
    ):
        """Pass exactly one complete receiver URL. base_url is an alias for endpoint."""
        if (endpoint is None) == (base_url is None):
            raise ValueError("Specify exactly one of endpoint or base_url")
        url = endpoint if endpoint is not None else base_url
        if not url or not url.strip():
            raise ValueError("Receiver URL is empty")
        self._robot_id = robot_id
        self._endpoint = url
        if requests is None:
            self._session = None
            return
        self._session = requests.Session()
        self._session.headers.update({
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
        })

    def send(
        self,
        status: str = "online",
        battery: float | None = None,
        location: dict | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> bool:
        if self._session is None:
            logger.error("requests is required to send telemetry")
            return False
        payload: dict[str, Any] = {
            "robotId": self._robot_id,
            "status": status,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }
        if battery is not None:
            payload["battery"] = battery
        if location is not None:
            payload["location"] = location
        if metadata is not None:
            payload["metadata"] = metadata

        try:
            resp = self._session.post(self._endpoint, data=json.dumps(payload), timeout=10)
            if resp.status_code < 300:
                return True
            logger.warning("VnRobo API %d", resp.status_code)
            return False
        except (requests.RequestException, TypeError, ValueError, OverflowError) as exc:
            logger.warning("VnRobo send failed: %s", type(exc).__name__)
            return False
