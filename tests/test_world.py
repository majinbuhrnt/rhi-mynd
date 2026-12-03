import http.server
import os
import tempfile
import threading
import unittest

from rhi_mynd.scheduler import Scheduler
from rhi_mynd.store import Store

TEXT_A = "the harbor bell rings over quiet water\n\nshe writes the weather in a leather book"
TEXT_B = "a new note about winter roads and lantern light"


class _Handler(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path == "/ok":
            body = b"fetched text about tides and ledgers"
            self.send_response(200)
            self.send_header("Content-Type", "text/plain")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
        elif self.path == "/redir":
            self.send_response(302)
            self.send_header("Location", "http://example.com/elsewhere")
            self.end_headers()
        else:
            self.send_response(404)
            self.end_headers()

    def log_message(self, *args):
        pass


class TestWorld(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.home = os.path.join(self.tmp.name, "home")
        self.store = Store(self.home)
        self.mind = self.store.open()
        self.world = self.store.open_world(self.mind)
        self.sched = Scheduler(self.store, self.mind, world=self.world)
        self.inbox = self.world.policy.inbox_roots[0]
        self.outbox = self.world.policy.outbox_dir

    def tearDown(self):
        self.sched.close()
        self.tmp.cleanup()

    def _drop(self, name: str, data) -> str:
        path = os.path.join(self.inbox, name)
        mode = "wb" if isinstance(data, bytes) else "w"
        with open(path, mode) as fh:
            fh.write(data)
        return path

    def _events(self, name: str) -> list[dict]:
        return [e for e in self.mind.ledger.entries() if e["event"] == name]

    def test_inbox_ingest_seen_and_changed(self):
        self._drop("note.txt", TEXT_A)
        records = self.sched.world_pulse()
        self.assertEqual(len(records), 1)
        self.assertTrue(records[0]["ok"])
        self.assertEqual(records[0]["pulses"], 2)  # two paragraphs
        self.assertGreater(len(self.mind.memory), 0)
        # Unchanged: nothing new.
        self.assertEqual(self.sched.world_pulse(), [])
        # Changed content: re-proposed and ingested.
        self._drop("note.txt", TEXT_B)
        records = self.sched.world_pulse()
        self.assertEqual(len(records), 1)
        self.assertTrue(records[0]["ok"])

    def test_world_provenance_ledgered(self):
        self._drop("note.txt", TEXT_A)
        self.sched.world_pulse()
        self.assertTrue(self._events("world_request"))
        decisions = [e for e in self._events("gate_decision")
                     if e["data"]["kind"] == "world:read_file"]
        self.assertTrue(decisions and decisions[0]["data"]["allowed"])
        reads = self._events("world_read")
        self.assertTrue(reads and reads[0]["data"]["sha256"])
        inputs = [e for e in self._events("input")
                  if e["data"]["kind"] == "world:inbox"]
        self.assertEqual(len(inputs), 2)
        ok, _ = self.mind.ledger.verify()
        self.assertTrue(ok)

    def test_escape_denied_including_symlink(self):
        outside = os.path.join(self.tmp.name, "secret.txt")
        with open(outside, "w") as fh:
            fh.write("outside the roots")
        req = self.sched._world_request("read_file", outside, "test")
        result = self.world.read_file(outside, req)
        self.assertFalse(result.ok)
        self.assertIn("outside allowed roots", result.reason)
        # Symlink inside the inbox pointing out: realpath escapes -> denied.
        link = os.path.join(self.inbox, "link.txt")
        os.symlink(outside, link)
        records = self.sched.world_pulse()
        self.assertEqual(len(records), 1)
        self.assertFalse(records[0]["ok"])
        self.assertIn("outside allowed roots", records[0]["reason"])

    def test_binary_denied(self):
        self._drop("blob.bin", b"\x00\x01\x02\xff\xfe binary")
        records = self.sched.world_pulse()
        self.assertEqual(len(records), 1)
        self.assertFalse(records[0]["ok"])
        self.assertIn("binary refused", records[0]["reason"])
        # Denied-and-unchanged is not re-denied every scan.
        self.assertEqual(self.sched.world_pulse(), [])

    def test_user_named_fetch_outside_inbox(self):
        path = os.path.join(self.tmp.name, "named.txt")
        with open(path, "w") as fh:
            fh.write(TEXT_B)
        rec = self.sched.fetch_file(path)
        self.assertTrue(rec["ok"])
        inputs = [e for e in self._events("input")
                  if e["data"]["kind"] == "world:file"]
        self.assertEqual(len(inputs), 1)

    def test_no_trigger_denied(self):
        path = self._drop("note.txt", TEXT_A)
        result = self.world.read_file(path, triggered_by=None)
        self.assertFalse(result.ok)
        self.assertIn("capability is not initiative", result.reason)

    def test_http_disabled_by_default(self):
        rec = self.sched.fetch_url("https://example.com/page")
        self.assertFalse(rec["ok"])
        self.assertIn("disabled", rec["reason"])

    def test_http_allowlist_redirect_and_fetch(self):
        server = http.server.HTTPServer(("127.0.0.1", 0), _Handler)
        port = server.server_address[1]
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            policy = self.world.policy
            policy.http_enabled = True
            policy.allow_http = True
            policy.http_allowlist = ["127.0.0.1"]
            # Non-allowlisted host: denied at the gate, no network.
            rec = self.sched.fetch_url("http://example.com/page")
            self.assertFalse(rec["ok"])
            self.assertIn("not allowlisted", rec["reason"])
            # Redirect to a non-allowlisted host: re-gated, denied.
            rec = self.sched.fetch_url(f"http://127.0.0.1:{port}/redir")
            self.assertFalse(rec["ok"])
            self.assertIn("redirect denied", rec["reason"])
            # Allowlisted fetch works and is ledgered with its hash.
            rec = self.sched.fetch_url(f"http://127.0.0.1:{port}/ok")
            self.assertTrue(rec["ok"], rec)
            fetches = self._events("world_fetch")
            self.assertTrue(fetches and fetches[0]["data"]["sha256"])
            inputs = [e for e in self._events("input")
                      if e["data"]["kind"] == "world:http"]
            self.assertEqual(len(inputs), 1)
        finally:
            server.shutdown()
            server.server_close()

    def test_outbox_write_no_overwrite_and_escape_denied(self):
        rec = self.sched.write_note("note.md", "first version")
        self.assertTrue(rec["ok"])
        rec2 = self.sched.write_note("note.md", "second version")
        self.assertTrue(rec2["ok"])
        self.assertNotEqual(rec["source"], rec2["source"])
        self.assertTrue(rec2["source"].endswith("note_2.md"))
        with open(rec["source"]) as fh:
            self.assertEqual(fh.read(), "first version")  # never overwritten
        evil = self.sched.write_note("../evil.md", "escape attempt")
        self.assertFalse(evil["ok"])
        self.assertIn("unsafe outbox filename", evil["reason"])
        self.assertEqual(len(self._events("world_write")), 2)

    def test_daemon_watch_ingests(self):
        self._drop("watched.txt", TEXT_B)
        seen_records = []
        ran = self.sched.run_daemon(interval_s=0.0, max_pulses=1, watch=True,
                                    on_world=seen_records.extend)
        self.assertEqual(ran, 1)
        self.assertEqual(len(seen_records), 1)
        self.assertTrue(seen_records[0]["ok"])
        self.assertGreater(len(self.mind.memory), 0)


if __name__ == "__main__":
    unittest.main()


class TextContentTypeTests(unittest.TestCase):
    """v1.5: JSON/XML suffix types are text payloads. The NWS
    API serves application/geo+json; rejecting it silently
    broke a primary weather source (found in live QA)."""

    def test_suffix_json_and_xml_accepted(self):
        from rhi_mynd.world import _is_text_content_type
        self.assertTrue(_is_text_content_type("application/geo+json"))
        self.assertTrue(_is_text_content_type("application/atom+xml"))
        self.assertTrue(_is_text_content_type("application/json"))
        self.assertTrue(_is_text_content_type("text/html"))
        self.assertTrue(_is_text_content_type("application/xml"))
        # DuckDuckGo Instant Answers serve JSON as x-javascript.
        self.assertTrue(
            _is_text_content_type("application/x-javascript"))

    def test_binary_types_still_rejected(self):
        from rhi_mynd.world import _is_text_content_type
        self.assertFalse(_is_text_content_type("image/png"))
        self.assertFalse(_is_text_content_type("application/pdf"))
        self.assertFalse(_is_text_content_type("application/octet-stream"))
        self.assertFalse(_is_text_content_type(""))
