"""Main ROS 2 node — subscribes to standard topics and sends telemetry to VnRobo."""

import math
import os
import re
import threading

import rclpy
from diagnostic_msgs.msg import DiagnosticArray
from geometry_msgs.msg import Twist
from nav_msgs.msg import Odometry
from rclpy.node import Node
from rclpy.qos import (
    DurabilityPolicy,
    QoSProfile,
    ReliabilityPolicy,
    qos_profile_sensor_data,
)
from sensor_msgs.msg import BatteryState
from std_msgs.msg import String

from vnrobo_fleet_bridge.vnrobo_client import VnRoboClient

LATCHED_QOS = QoSProfile(
    depth=1,
    reliability=ReliabilityPolicy.RELIABLE,
    durability=DurabilityPolicy.TRANSIENT_LOCAL,
)


class FleetBridgeNode(Node):
    """Send ROS 2 topic data to VnRobo Fleet Monitor.

    Automatically subscribes to standard topics:
      /battery_state  → battery level
      /diagnostics    → error/warn detection
      /cmd_vel        → moving vs idle detection
      /odom           → local position in the telemetry payload
      /robot_description → robot name auto-detection

    All topic names are configurable via ROS 2 parameters.
    """

    def __init__(self):
        super().__init__("vnrobo_fleet_bridge")

        # --- Parameters ---
        self.declare_parameter("robot_id", "")
        self.declare_parameter("robot_name", "")          # fallback if no /robot_description
        self.declare_parameter("heartbeat_interval", 30)

        self.declare_parameter("topic_battery", "/battery_state")
        self.declare_parameter("topic_diagnostics", "/diagnostics")
        self.declare_parameter("topic_cmd_vel", "/cmd_vel")
        self.declare_parameter("topic_odom", "/odom")
        self.declare_parameter("topic_robot_description", "/robot_description")

        robot_id = self.get_parameter("robot_id").value or os.environ.get("VNROBO_ROBOT_ID", "")
        robot_name = self.get_parameter("robot_name").value
        interval = self.get_parameter("heartbeat_interval").value
        if interval <= 0:
            raise ValueError("heartbeat_interval must be a positive number of seconds")

        self._client = VnRoboClient(
            device_token=os.environ.get("VNROBO_DEVICE_TOKEN", ""),
            robot_id=robot_id,
        )
        self._robot_name = robot_name or robot_id
        self._interval = interval

        # Telemetry state (updated by topic callbacks, read by heartbeat timer)
        self._battery_pct: float | None = None
        self._status: str = "online"
        self._odometry: dict | None = None
        self._moving: bool = False
        self._last_cmd_vel_time: float | None = None
        self._lock = threading.Lock()

        # --- Subscriptions ---
        bat_topic = self.get_parameter("topic_battery").value
        diag_topic = self.get_parameter("topic_diagnostics").value
        vel_topic = self.get_parameter("topic_cmd_vel").value
        odom_topic = self.get_parameter("topic_odom").value
        desc_topic = self.get_parameter("topic_robot_description").value

        self.create_subscription(BatteryState, bat_topic, self._on_battery, qos_profile_sensor_data)
        self.create_subscription(DiagnosticArray, diag_topic, self._on_diagnostics, 10)
        self.create_subscription(Twist, vel_topic, self._on_cmd_vel, 10)
        self.create_subscription(Odometry, odom_topic, self._on_odom, qos_profile_sensor_data)
        self.create_subscription(String, desc_topic, self._on_robot_description, LATCHED_QOS)

        # --- Heartbeat timer ---
        self.create_timer(float(interval), self._send_heartbeat)

        self.get_logger().info(
            f"VnRobo Fleet Bridge started | robot_id={robot_id} | interval={interval}s"
        )
        self.get_logger().info(
            f"Subscribed to: {bat_topic}, {diag_topic}, {vel_topic}, {odom_topic}"
        )

    # ------------------------------------------------------------------ #
    # Topic callbacks                                                       #
    # ------------------------------------------------------------------ #

    def _on_battery(self, msg: BatteryState):
        with self._lock:
            # percentage field: 0.0–1.0 in sensor_msgs/BatteryState
            self._battery_pct = msg.percentage * 100 if 0 <= msg.percentage <= 1 else None
            self.get_logger().debug(f"Battery: {self._battery_pct}%")

    def _on_diagnostics(self, msg: DiagnosticArray):
        with self._lock:
            # ROS Python can represent a byte field as a single octet.
            levels = (status.level for status in msg.status)
            has_error = any(
                (level[0] if isinstance(level, (bytes, bytearray)) else level) >= 2
                for level in levels
            )  # ERROR or STALE
            if has_error and self._status != "offline":
                self._status = "error"
            elif not has_error and self._status == "error":
                self._status = "online"

    def _on_cmd_vel(self, msg: Twist):
        with self._lock:
            moving = (
                abs(msg.linear.x) > 0.01
                or abs(msg.linear.y) > 0.01
                or abs(msg.angular.z) > 0.01
            )
            self._moving = moving
            self._last_cmd_vel_time = self.get_clock().now().nanoseconds / 1e9

    def _on_odom(self, msg: Odometry):
        with self._lock:
            position = msg.pose.pose.position
            if math.isfinite(position.x) and math.isfinite(position.y):
                self._odometry = {"x": round(position.x, 3), "y": round(position.y, 3)}
            else:
                self._odometry = None

    def _on_robot_description(self, msg: String):
        # Extract robot name from URDF <robot name="...">
        match = re.search(r'<robot\s+name=["\']([^"\']+)["\']', msg.data)
        if match:
            with self._lock:
                self._robot_name = match.group(1)
            self.get_logger().info(f"Detected robot name from URDF: {self._robot_name}")

    # ------------------------------------------------------------------ #
    # Heartbeat                                                             #
    # ------------------------------------------------------------------ #

    def _send_heartbeat(self):
        with self._lock:
            metadata = {"robot_name": self._robot_name, "framework": "ros2"}
            if self._odometry is not None:
                metadata["odometry"] = self._odometry
            if self._last_cmd_vel_time is not None:
                now = self.get_clock().now().nanoseconds / 1e9
                if 0 <= now - self._last_cmd_vel_time < self._interval * 2:
                    metadata["motion"] = "moving" if self._moving else "idle"

            payload = {
                "status": self._status,
                "battery": self._battery_pct,
                "metadata": metadata,
            }

        ok = self._client.send(**payload)
        if ok:
            self.get_logger().debug(f"Heartbeat sent: status={payload['status']}")
        else:
            self.get_logger().warning("Heartbeat failed. Check the device token and HTTPS access.")


def main(args=None):
    rclpy.init(args=args)
    node = None
    try:
        node = FleetBridgeNode()
        rclpy.spin(node)
    except ValueError as error:
        raise SystemExit(f"[vnrobo_fleet_bridge] {error}") from None
    except KeyboardInterrupt:
        pass
    finally:
        if node is not None:
            node.destroy_node()
        if rclpy.ok():
            rclpy.shutdown()


if __name__ == "__main__":
    main()
