"""Alive-while-open tests (v1.5.2).

B's re-test confusion + "goals and just sitting": an idle
open app did nothing, and a stale face could be reopened
silently. Gates:

(a) version visible: status + whoami payloads and the face
    HTML carry the running version, tied to pyproject;
(b) stale-server guard: a port serving another Mynd version
    refuses plainly; same version opens it; a non-Mynd port
    holder falls back to an ephemeral port;
(c) background tick executes a queued goal end-to-end
    (fixture catalog) with no chat interaction, ledgered;
(d) interval 0 -> no tick thread; shutdown joins the thread;
(e) old home (catalog false, no owner_set, pre-queued goal)
    -> app open migrates -> tick executes the goal.
"""

from __future__ import annotations

import io
import json
import os
import tempfile
import time
import unittest
from contextlib import redirect_stdout
from http.server import BaseHTTPRequestHandler, HTTPServer
from unittest import mock

from rhi_mynd import __version__
from rhi_mynd.api import MyndSession
from rhi_mynd.face import (FaceServer, chat_payload, goals_payload,
                           render_page, status_payload,
                           whoami_payload)
from tests.test_search_when_asked import _inject_fixture_catalog

OLDEST_TREE = "what is the oldest tree in the world"


def _pyproject_version() -> str:
    import tomllib

    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    with open(os.path.join(root, "pyproject.toml"), "rb") as fh:
        return str(tomllib.load(fh)["project"]["version"])


class VersionVisibleTests(unittest.TestCase):
    def setUp(self):
        self._td = tempfile.TemporaryDirectory()
        self.addCleanup(self._td.cleanup)
        self.home = os.path.join(self._td.name, "brain")

    def test_version_tied_to_pyproject(self):
        self.assertEqual(__version__, _pyproject_version())

    def test_status_and_whoami_carry_version(self):
        with MyndSession.open(self.home) as s:
            self.assertEqual(status_payload(s)["version"],
                             __version__)
            self.assertEqual(whoami_payload(s)["version"],
                             __version__)

    def test_face_html_shows_version(self):
        page = render_page()
        self.assertIn(f"v{__version__}", page)
        self.assertIn('id="chip-version"', page)


class StaleServerGuardTests(unittest.TestCase):
    def _run_main(self, argv, probe_result):
        from rhi_mynd import app

        out = io.StringIO()
        with mock.patch.object(app, "probe_mynd",
                               return_value=probe_result), \
                mock.patch("webbrowser.open") as opened:
            with redirect_stdout(out):
                code = app.main(argv)
        return code, out.getvalue(), opened

    def test_probe_recognizes_mynd_status(self):
        from rhi_mynd import app

        payload = json.dumps(
            {"fragments": 3, "ledger_head": {"seq": 1},
             "version": "1.5.1"}).encode()
        found = app.probe_mynd(8765, opener=lambda url: payload)
        self.assertEqual(found["version"], "1.5.1")
        self.assertIsNone(app.probe_mynd(
            8765, opener=lambda url: b"<html>not mynd</html>"))
        self.assertIsNone(app.probe_mynd(
            8765, opener=lambda url: json.dumps(
                {"unrelated": True}).encode()))

    def test_different_version_refuses(self):
        from rhi_mynd import app

        code, out, opened = self._run_main(
            [], {"version": "1.5.1", "status": {}})
        self.assertEqual(code, 2)
        self.assertIn("already running", out)
        self.assertIn("Close its window first", out)
        opened.assert_not_called()

    def test_pre_version_server_refuses(self):
        # Pre-v1.5.2 faces report no version: still a refusal.
        code, out, _ = self._run_main(
            [], {"version": None, "status": {}})
        self.assertEqual(code, 2)
        self.assertIn("Close its window first", out)

    def test_same_version_opens_existing(self):
        code, out, opened = self._run_main(
            [], {"version": __version__, "status": {}})
        self.assertEqual(code, 0)
        self.assertIn("already running", out)
        opened.assert_called_once()

    def test_non_mynd_port_holder_falls_back_ephemeral(self):
        from rhi_mynd import app

        class NotMynd(BaseHTTPRequestHandler):
            def do_GET(self):
                self.send_response(404)
                self.end_headers()
                self.wfile.write(b"some other server")

            def log_message(self, *args):
                pass

        blocker = HTTPServer(("127.0.0.1", 0), NotMynd)
        busy_port = blocker.server_address[1]
        td = tempfile.TemporaryDirectory()
        self.addCleanup(td.cleanup)
        self.addCleanup(blocker.server_close)
        import threading

        thread = threading.Thread(target=blocker.serve_forever,
                                  daemon=True)
        thread.start()
        self.addCleanup(blocker.shutdown)

        real_open = MyndSession.open.__func__

        def open_temp(cls, home=None, app_first_run=False):
            return real_open(cls, os.path.join(td.name, "brain"),
                             app_first_run=app_first_run)

        out = io.StringIO()
        with mock.patch.object(MyndSession, "open",
                               classmethod(open_temp)), \
                mock.patch.object(FaceServer, "serve_forever",
                                  lambda self: None), \
                mock.patch("webbrowser.open"):
            with redirect_stdout(out):
                code = app.main(["--port", str(busy_port)])
        self.assertEqual(code, 0)
        text = out.getvalue()
        self.assertIn("was busy", text)
        self.assertIn("Your Mynd is awake: http://127.0.0.1:",
                      text)
        self.assertNotIn(f"http://127.0.0.1:{busy_port}/", text)


class BackgroundTickTests(unittest.TestCase):
    def setUp(self):
        self._td = tempfile.TemporaryDirectory()
        self.addCleanup(self._td.cleanup)
        self.home = os.path.join(self._td.name, "brain")

    def _queue_goal_catalog_off(self, session):
        result = session.learn(OLDEST_TREE)
        self.assertEqual(result["goal_status"], "open")
        return result["goal_id"]

    def test_tick_executes_queued_goal(self):
        with MyndSession.open(self.home) as s:
            goal_id = self._queue_goal_catalog_off(s)
            goals = goals_payload(s)["research_goals"]
            mine = next(g for g in goals if g["id"] == goal_id)
            self.assertEqual(mine["state"], "waiting-on-catalog")
            _inject_fixture_catalog(s)
            tick = s.app_tick()
            self.assertIn(goal_id, tick["goals_done"])
            self.assertEqual(tick["goals_executed"], 1)
            goals = goals_payload(s)["research_goals"]
            mine = next(g for g in goals if g["id"] == goal_id)
            self.assertEqual(mine["state"], "executed")
            self.assertGreaterEqual(mine["result_claims"], 1)
            self.assertEqual(mine["attempts"], 1)
            events = [e["event"] for e in s.mind.ledger.entries()]
            self.assertIn("app_tick", events)
            self.assertIn("app_goal_attempt", events)
            status = status_payload(s)
            self.assertEqual(status["app"]["goals_executed"], 1)
            self.assertIsNotNone(status["app"]["last_pulse_at"])
            # Learned knowledge answers the next ask.
            hits = s.ask(OLDEST_TREE)
            self.assertTrue(any("Methuselah" in h["text"]
                                or "bristlecone" in h["text"].lower()
                                for h in hits))

    def test_tick_backoff_on_abstaining_goal(self):
        with MyndSession.open(self.home) as s:
            # A topic the fixture catalog cannot answer: the
            # tick attempts it through the catalog provider,
            # the catalog abstains, and the goal stays queued
            # (an abstention is not a failure). The next tick
            # retries it; the catalog's rate limits and the
            # shared daily budget bound the fetch spend.
            result = s.learn("what is the population of atlantis")
            goal_id = result["goal_id"]
            _inject_fixture_catalog(s)
            tick = s.app_tick()
            self.assertIn(goal_id, tick["goals_attempted"])
            self.assertNotIn(goal_id, tick["goals_done"])
            goals = goals_payload(s)["research_goals"]
            mine = next(g for g in goals if g["id"] == goal_id)
            self.assertEqual(mine["state"], "queued")
            self.assertEqual(mine["attempts"], 1)
            tick2 = s.app_tick()
            self.assertIn(goal_id, tick2["goals_attempted"])
            goals = goals_payload(s)["research_goals"]
            mine = next(g for g in goals if g["id"] == goal_id)
            self.assertEqual(mine["state"], "queued")
            self.assertEqual(mine["attempts"], 2)

    def test_old_home_migrates_and_tick_executes(self):
        # Gate (e): pre-v1.5 home, catalog false, no owner
        # marker, goal queued while searching was off.
        with MyndSession.open(self.home) as s:
            goal_id = self._queue_goal_catalog_off(s)
            self.assertFalse(s.store.catalog_owner_set())
        with MyndSession.open(self.home, app_first_run=True) as s:
            self.assertTrue(s.catalog_migrated_on)
            _inject_fixture_catalog(s)
            tick = s.app_tick()
            self.assertIn(goal_id, tick["goals_done"])


class FaceTickThreadTests(unittest.TestCase):
    def setUp(self):
        self._td = tempfile.TemporaryDirectory()
        self.addCleanup(self._td.cleanup)
        self.home = os.path.join(self._td.name, "brain")

    def test_interval_zero_no_thread(self):
        with MyndSession.open(self.home) as s:
            server = FaceServer(s, port=0, pulse_interval_s=0)
            server.start()
            try:
                self.assertIsNone(server._pulse_thread)
                result = server.tick_now()
                self.assertEqual(result["tick"], 1)
            finally:
                server.shutdown()

    def test_thread_ticks_and_shutdown_joins(self):
        with MyndSession.open(self.home) as s:
            server = FaceServer(s, port=0, pulse_interval_s=0.05)
            server.start()
            try:
                deadline = time.time() + 5
                while time.time() < deadline:
                    if s.app_status()["ticks"] >= 1:
                        break
                    time.sleep(0.02)
                self.assertGreaterEqual(s.app_status()["ticks"], 1)
                thread = server._pulse_thread
                self.assertTrue(thread.is_alive())
            finally:
                server.shutdown()
            self.assertFalse(thread.is_alive())
            self.assertIsNone(server._pulse_thread)


class CatalogFailureHardeningTests(unittest.TestCase):
    """v1.5.2 addendum (B's live re-test): a catalog consult
    whose fetches fail must never raise, never fall back to
    silent generic wording, and must diagnose itself."""

    def setUp(self):
        self._td = tempfile.TemporaryDirectory()
        self.addCleanup(self._td.cleanup)
        self.home = os.path.join(self._td.name, "brain")

    def _inject_raising_catalog(self, session):
        organ = _inject_fixture_catalog(session)

        def boom(url, triggered_by):
            import ssl

            raise ssl.SSLError(
                "certificate verify failed: unable to get "
                "local issuer certificate")

        organ.fetcher = boom
        return organ

    def test_raising_fetcher_abstains_never_raises(self):
        with MyndSession.open(self.home, app_first_run=True) as s:
            self._inject_raising_catalog(s)
            result = s.ask_catalog(OLDEST_TREE)
            self.assertTrue(result["abstained"])
            self.assertTrue(result["consult_attempted"])
            failures = result["failures"]
            self.assertGreaterEqual(failures["fetches_failed"], 1)
            self.assertIn("certificate verify failed",
                          failures["first_error"])
            events = [e for e in s.mind.ledger.entries()
                      if e["event"] == "catalog_fetch_error"]
            self.assertTrue(events)
            self.assertEqual(events[0]["data"]["error_class"],
                             "SSLError")
            self.assertTrue(events[0]["data"]["catalog_id"])

    def test_face_wording_names_the_failure(self):
        from rhi_mynd.face import chat_payload

        with MyndSession.open(self.home, app_first_run=True) as s:
            self._inject_raising_catalog(s)
            payload = chat_payload(s, OLDEST_TREE)
            self.assertTrue(payload["abstained"])
            self.assertTrue(payload["catalog_used"])
            self.assertIn("lookups failed", payload["answer"])
            self.assertIn("certificate verify failed",
                          payload["answer"])
            self.assertNotIn("nothing in my record grounds",
                             payload["answer"])
            self.assertGreaterEqual(
                payload["catalog_failures"]["fetches_failed"], 1)

    def test_last_lookup_diagnostics(self):
        with MyndSession.open(self.home, app_first_run=True) as s:
            self._inject_raising_catalog(s)
            s.ask_catalog(OLDEST_TREE)
            status = s.catalog_status()
            last = status["last_lookup"]
            self.assertIsNotNone(last)
            self.assertEqual(last["question"], OLDEST_TREE)
            self.assertTrue(last["routes"])
            self.assertGreaterEqual(last["fetches_failed"], 1)
            self.assertIn("certificate verify failed",
                          last["first_error"])
            face_status = status_payload(s)
            self.assertEqual(
                face_status["catalog"]["last_lookup"]
                ["fetches_failed"], last["fetches_failed"])

    def test_extract_failure_degrades_source_not_ask(self):
        with MyndSession.open(self.home, app_first_run=True) as s:
            organ = _inject_fixture_catalog(s)
            import rhi_mynd.catalog as catalog_mod

            real_extract = catalog_mod.extract_claims

            def bad_extract(*args, **kwargs):
                raise ValueError("malformed payload shape")

            catalog_mod.extract_claims = bad_extract
            try:
                result = s.ask_catalog(OLDEST_TREE)
            finally:
                catalog_mod.extract_claims = real_extract
            self.assertTrue(result["abstained"])
            self.assertGreaterEqual(
                result["failures"]["fetches_failed"], 1)
            errors = [e["error"] for e in
                      result["failures"]["errors"]]
            self.assertTrue(any("malformed payload shape" in e
                                for e in errors), errors)
            ledger_errors = [
                e["data"] for e in s.mind.ledger.entries()
                if e["event"] == "catalog_fetch_error"]
            self.assertTrue(any(
                d["error_class"] == "ValueError"
                for d in ledger_errors))


if __name__ == "__main__":
    unittest.main()


class BReplayTests(unittest.TestCase):
    """B's v1.5.1 Windows ledger replayed (v1.5.2 addendum):
    old home, catalog migrated on, "whats the oldest tree" —
    the consult must ledger catalog_route and answer; a
    queued goal must execute on pulse via provider
    "catalog" with fetches > 0."""

    def setUp(self):
        self._td = tempfile.TemporaryDirectory()
        self.addCleanup(self._td.cleanup)
        self.home = os.path.join(self._td.name, "brain")

    def test_b_sequence_route_ledgers_and_answers(self):
        with MyndSession.open(self.home) as s:
            # Catalog off (pre-v1.5 home): the question queues
            # a goal and cannot execute (provider "none").
            payload = chat_payload(s, "whats the oldest tree")
            self.assertTrue(payload["abstained"])
            self.assertTrue(payload["catalog_off"])
            pulses = [e for e in s.mind.ledger.entries()
                      if e["event"] == "research_pulse"]
            self.assertTrue(pulses)
            self.assertEqual(pulses[-1]["data"]["provider"], "none")
        with MyndSession.open(self.home, app_first_run=True) as s:
            self.assertTrue(s.catalog_migrated_on)
            _inject_fixture_catalog(s)
            payload = chat_payload(
                s, "whats the oldest tree in the world?")
            events = [e["event"] for e in s.mind.ledger.entries()]
            self.assertIn("catalog_route", events)
            self.assertFalse(payload["abstained"])
            self.assertTrue(payload["catalog_used"])
            self.assertFalse(payload["catalog_off"])
            text = payload["answer"].lower()
            self.assertTrue("methuselah" in text
                            or "bristlecone" in text)

    def test_queued_goal_executes_on_pulse_via_catalog(self):
        with MyndSession.open(self.home, app_first_run=True) as s:
            _inject_fixture_catalog(s)
            organ = s._research_organ()
            goal = organ._create_goal(OLDEST_TREE, "owner", None)
            summary = s.research_pulse()
            self.assertEqual(summary["provider"], "catalog")
            self.assertGreater(summary["fetches"], 0)
            self.assertIn(goal["id"], summary["goals_done"])
            pulses = [e for e in s.mind.ledger.entries()
                      if e["event"] == "research_pulse"]
            self.assertEqual(pulses[-1]["data"]["provider"],
                             "catalog")
            self.assertGreater(pulses[-1]["data"]["fetches"], 0)
            # Next ask answers from memory.
            hits = s.ask(OLDEST_TREE)
            self.assertTrue(any(
                "Methuselah" in h["text"]
                or "bristlecone" in h["text"].lower()
                for h in hits))

    def test_consult_build_failure_ledgers_and_surfaces(self):
        with MyndSession.open(self.home, app_first_run=True) as s:
            def boom():
                raise RuntimeError("organ build exploded")
            s._catalog_organ = boom
            verified = s.ask_verified(OLDEST_TREE)
            self.assertFalse(verified["catalog_off"])
            self.assertEqual(verified["crosscheck"]["outcome"],
                             "catalog_error")
            failed = [e for e in s.mind.ledger.entries()
                      if e["event"] == "catalog_consult_failed"]
            self.assertEqual(len(failed), 1)
            self.assertEqual(failed[0]["data"]["error_class"],
                             "RuntimeError")
            payload = chat_payload(s, OLDEST_TREE)
            self.assertTrue(payload["catalog_used"])
            self.assertFalse(payload["catalog_off"])
            self.assertIn("lookups failed", payload["answer"])
