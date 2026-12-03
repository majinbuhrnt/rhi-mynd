"""robots.txt restraint for S4 fetch (RFC 9309).

Loopback HTTP server only; no external network.
"""

import http.server
import os
import tempfile
import threading
import unittest

from rhi_mynd.lattice import Gate, WorldPolicy
from rhi_mynd.ledger import Ledger
from rhi_mynd.world import WorldInterface


class _Handler(http.server.BaseHTTPRequestHandler):
    robots = "User-agent: *\nDisallow: /private\n"

    def do_GET(self):
        if self.path == "/robots.txt":
            body = self.robots.encode()
            self.send_response(200)
            self.send_header("Content-Type", "text/plain")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
        elif self.path in ("/public", "/private"):
            body = f"page {self.path}".encode()
            self.send_response(200)
            self.send_header("Content-Type", "text/plain")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
        else:
            self.send_response(404)
            self.end_headers()

    def log_message(self, *args):
        pass


class TestRobotsRestraint(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self._server = http.server.HTTPServer(("127.0.0.1", 0), _Handler)
        self._thread = threading.Thread(target=self._server.serve_forever, daemon=True)
        self._thread.start()
        self.addCleanup(self._server.shutdown)
        self.port = self._server.server_address[1]
        self.base = f"http://127.0.0.1:{self.port}"

    def _world(self, respect_robots=True):
        home = os.path.join(self._tmp.name, "home")
        os.makedirs(home, exist_ok=True)
        ledger = Ledger(os.path.join(home, "ledger.jsonl"))
        policy = WorldPolicy(
            inbox_roots=[os.path.join(home, "inbox")],
            outbox_dir=os.path.join(home, "outbox"),
            http_enabled=True,
            http_allowlist=["127.0.0.1"],
            allow_http=True,
            respect_robots=respect_robots,
        )
        return WorldInterface(home, policy, Gate(), ledger), ledger

    def test_allowed_path_fetches(self):
        world, ledger = self._world()
        result = world.fetch_url(f"{self.base}/public", triggered_by=1)
        self.assertTrue(result.ok, result.reason)
        self.assertIn("page /public", result.text)
        checks = [e for e in ledger.entries() if e["event"] == "robots_check"]
        self.assertEqual(len(checks), 1)
        self.assertTrue(checks[0]["data"]["allowed"])

    def test_disallowed_path_refused_and_ledgered(self):
        world, ledger = self._world()
        result = world.fetch_url(f"{self.base}/private", triggered_by=1)
        self.assertFalse(result.ok)
        self.assertIn("robots.txt disallows", result.reason)
        checks = [e for e in ledger.entries() if e["event"] == "robots_check"]
        self.assertEqual(len(checks), 1)
        self.assertFalse(checks[0]["data"]["allowed"])
        fetches = [e for e in ledger.entries() if e["event"] == "world_fetch"]
        self.assertEqual(fetches, [])

    def test_owner_can_disable_robots_check(self):
        world, _ledger = self._world(respect_robots=False)
        result = world.fetch_url(f"{self.base}/private", triggered_by=1)
        self.assertTrue(result.ok, result.reason)


if __name__ == "__main__":
    unittest.main()
