"""Exercise the adapter's callbacks with message doubles, not a ROS runtime."""

import importlib.util
import os
import sys
import unittest
from pathlib import Path
from types import ModuleType, SimpleNamespace
from unittest.mock import Mock, patch


def load_node():
    class FakeNode:
        def __init__(self, _name):
            self.parameters = {}
            self.logger = Mock()
            self.create_subscription = Mock()
            self.create_timer = Mock()
            self.seconds = 0

        def declare_parameter(self, name, value):
            self.parameters[name] = value

        def get_parameter(self, name):
            return SimpleNamespace(value=self.parameters[name])

        def get_logger(self):
            return self.logger

        def get_clock(self):
            return SimpleNamespace(now=lambda: SimpleNamespace(nanoseconds=self.seconds * 10**9))

    attrs = {
        "rclpy": {},
        "rclpy.node": {"Node": FakeNode},
        "rclpy.qos": {
            "qos_profile_sensor_data": object(),
            "QoSProfile": lambda **kwargs: kwargs,
            "ReliabilityPolicy": SimpleNamespace(RELIABLE=1),
            "DurabilityPolicy": SimpleNamespace(TRANSIENT_LOCAL=1),
        },
    }
    for module, message in [
        ("sensor_msgs", "BatteryState"), ("nav_msgs", "Odometry"),
        ("diagnostic_msgs", "DiagnosticArray"), ("geometry_msgs", "Twist"),
        ("std_msgs", "String"),
    ]:
        attrs[module] = {}
        attrs[module + ".msg"] = {message: object}
    modules = {}
    for name, members in attrs.items():
        modules[name] = ModuleType(name)
        vars(modules[name]).update(members)
    path = Path(__file__).resolve().parents[1] / "vnrobo_fleet_bridge/fleet_bridge_node.py"
    spec = importlib.util.spec_from_file_location("bridge_node_fixture", path)
    module = importlib.util.module_from_spec(spec)
    with patch.dict(sys.modules, modules):
        spec.loader.exec_module(module)
    return module


class BridgeTests(unittest.TestCase):
    def test_topic_callbacks_keep_status_and_metadata_distinct(self):
        module = load_node()
        with patch.dict(os.environ, {
            "VNROBO_ROBOT_ID": "42",
            "VNROBO_DEVICE_TOKEN": "fixture only",
            "VNROBO_API_KEY": "untouched",
        }), patch.object(module, "VnRoboClient") as client:
            node = module.FleetBridgeNode()
            client.assert_called_once_with(device_token="fixture only", robot_id="42")
            self.assertNotIn("device_token", node.parameters)
            self.assertNotIn("api_key", node.parameters)
            self.assertEqual(os.environ["VNROBO_API_KEY"], "untouched")
        self.assertEqual(node.create_subscription.call_count, 5)
        subscriptions = {call.args[1]: call.args[3] for call in node.create_subscription.call_args_list}
        for topic in ("/battery_state", "/odom"):
            self.assertIs(subscriptions[topic], module.qos_profile_sensor_data)
        node.create_timer.assert_called_once_with(30, node._send_heartbeat)

        node._on_robot_description(SimpleNamespace(data='<robot name="Test rover">'))
        node._on_battery(SimpleNamespace(percentage=0.84))
        node._on_odom(SimpleNamespace(pose=SimpleNamespace(pose=SimpleNamespace(
            position=SimpleNamespace(x=4.25, y=-2),
        ))))
        node._on_cmd_vel(SimpleNamespace(
            linear=SimpleNamespace(x=0.2, y=0), angular=SimpleNamespace(z=0),
        ))
        node._on_diagnostics(SimpleNamespace(status=[SimpleNamespace(level=b"\x02")]))
        node._send_heartbeat()
        node._client.send.assert_called_with(
            status="error", battery=84.0, metadata={
                "robot_name": "Test rover", "framework": "ros2",
                "odometry": {"x": 4.25, "y": -2}, "motion": "moving",
            },
        )

        node._on_battery(SimpleNamespace(percentage=float("nan")))
        node._on_diagnostics(SimpleNamespace(status=[SimpleNamespace(level=0)]))
        node.seconds = 62
        node._send_heartbeat()
        node._client.send.assert_called_with(
            status="online", battery=None, metadata={
                "robot_name": "Test rover", "framework": "ros2",
                "odometry": {"x": 4.25, "y": -2},
            },
        )
