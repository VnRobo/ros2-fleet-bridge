"""Send authenticated robot heartbeats to VnRobo Fleet Monitor."""

import json
import logging
import re
from typing import Any

import requests

logger = logging.getLogger(__name__)
FLEET_ORIGIN = "https://app.vnrobo.com"


class VnRoboClient:
    def __init__(self, device_token: str, robot_id: str):
        if not isinstance(robot_id, str) or not re.fullmatch(r"[1-9][0-9]{0,9}", robot_id) or int(robot_id) > 2147483647:
            raise ValueError("robot_id must be a positive integer from the robot detail URL")
        if not isinstance(device_token, str) or not re.fullmatch(r"vnr_[A-Za-z0-9_-]{43}", device_token):
            raise ValueError("Set VNROBO_DEVICE_TOKEN to the token from the robot's Device access panel")

        self._endpoint = f"{FLEET_ORIGIN}/api/robots/{robot_id}/heartbeat"
        self._session = requests.Session()
        self._session.trust_env = False
        self._session.headers["Authorization"] = f"Bearer {device_token}"

    def send(
        self,
        status: str = "online",
        battery: float | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> bool:
        if status not in ("online", "offline", "error"):
            raise ValueError("status must be online, offline, or error")

        body: dict[str, Any] = {"status": status}
        if battery is not None:
            if type(battery) not in (int, float) or not 0 <= battery <= 100:
                raise ValueError("battery must be a finite percentage between 0 and 100")
            body["batteryLevel"] = round(battery)
        if metadata is not None:
            body["payload"] = json.dumps(metadata, allow_nan=False)

        try:
            response = self._session.post(
                self._endpoint, json=body, timeout=10, allow_redirects=False
            )
        except requests.RequestException:
            logger.warning("Heartbeat request failed")
            return False

        if response.status_code != 200:
            logger.warning("Heartbeat rejected (HTTP %d)", response.status_code)
            return False

        try:
            receipt = response.json()
        except ValueError:
            receipt = None
        confirmed = isinstance(receipt, dict) and receipt.get("success") is True
        if not confirmed:
            logger.warning("Fleet Monitor did not confirm the heartbeat")
        return confirmed
