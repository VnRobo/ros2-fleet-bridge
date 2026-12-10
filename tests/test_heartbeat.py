import json
import threading
import unittest
from http.server import BaseHTTPRequestHandler, HTTPServer
from unittest.mock import patch

import requests

from vnrobo_fleet_bridge.vnrobo_client import VnRoboClient

TOKEN = "vnr_" + "A" * 43


class FleetEndpoint(BaseHTTPRequestHandler):
    def do_POST(self):
        length = int(self.headers["Content-Length"])
        self.server.calls.append((
            self.path,
            self.headers.get("Authorization"),
            self.headers.get("Content-Type"),
            json.loads(self.rfile.read(length)),
        ))
        status, body = self.server.next_response
        self.send_response(status)
        if 300 <= status < 400:
            self.send_header("Location", f"http://localhost:{self.server.server_port}/other")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        self.server.calls.append((self.path, self.headers.get("Authorization")))
        self.send_error(404)

    def log_message(self, *_args):
        pass


class HeartbeatTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = HTTPServer(("127.0.0.1", 0), FleetEndpoint)
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        cls.thread.join(timeout=2)

    def setUp(self):
        self.server.calls = []
        self.server.next_response = (200, b'{"success":true}')
        origin = f"http://127.0.0.1:{self.server.server_port}"
        with patch("vnrobo_fleet_bridge.vnrobo_client.FLEET_ORIGIN", origin):
            self.client = VnRoboClient(TOKEN, "42")

    def test_sends_fleet_schema_and_preserves_local_coordinates_in_payload(self):
        metadata = {"framework": "ros2", "motion": "moving", "odometry": {"x": 3, "y": -5}}
        self.assertTrue(self.client.send(status="error", battery=83.6, metadata=metadata))
        path, authorization, content_type, body = self.server.calls[0]
        self.assertEqual((path, authorization, content_type), (
            "/api/robots/42/heartbeat", f"Bearer {TOKEN}", "application/json",
        ))
        self.assertEqual(body, {
            "status": "error", "batteryLevel": 84, "payload": json.dumps(metadata),
        })
        self.assertTrue(self.client.send())
        self.assertEqual(self.server.calls[-1][-1], {"status": "online"})

    def test_rejects_redirect_without_contacting_target(self):
        for status in (302, 307, 308):
            with self.subTest(status=status):
                self.server.next_response = (status, b"")
                self.server.calls.clear()
                self.assertFalse(self.client.send())
                self.assertEqual([call[0] for call in self.server.calls], ["/api/robots/42/heartbeat"])

    def test_only_explicit_confirmation_is_reported_as_accepted(self):
        for response in (
            (401, b'{"success":true}'), (201, b'{"success":true}'),
            (200, b'{"success":1}'), (200, b"<html>"), (200, b"[]"),
        ):
            with self.subTest(response=response):
                self.server.next_response = response
                self.assertFalse(self.client.send())

    def test_rejects_invalid_configuration_or_state_before_request(self):
        for identifier in ("", "01", "r1", "0", "2147483648", "1/2", "1?x", "١", "1\n", 42):
            with self.subTest(identifier=identifier), self.assertRaises(ValueError):
                VnRoboClient(TOKEN, identifier)
        VnRoboClient(TOKEN, "2147483647")
        for token in ("", "legacy-api-key", TOKEN + "\n"):
            with self.subTest(token=token), self.assertRaises(ValueError):
                VnRoboClient(token, "42")
        for invalid in ({"status": "idle"}, {"battery": float("nan")}, {"battery": -1}, {"battery": True}):
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                self.client.send(**invalid)
        self.assertEqual(self.server.calls, [])

    def test_exception_and_response_body_do_not_leak_token_to_logs(self):
        self.server.next_response = (500, TOKEN.encode())
        with self.assertLogs("vnrobo_fleet_bridge.vnrobo_client", "WARNING") as logs:
            self.assertFalse(self.client.send())
            with patch.object(self.client._session, "post", side_effect=requests.Timeout(TOKEN)):
                self.assertFalse(self.client.send())
        self.assertNotIn(TOKEN, "\n".join(logs.output))


if __name__ == "__main__":
    unittest.main()
