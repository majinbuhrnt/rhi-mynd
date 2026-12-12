import contextlib
import io
import json
import os
import tempfile
import unittest

from rhi_mynd import cli
from rhi_mynd.scheduler import Scheduler
from rhi_mynd.store import Store, StoreError

INPUTS = [
    "quartz lantern flickers beside frozen harbors",
    "velvet compass points toward unmapped orchards",
    "the system holds the pattern and the pattern holds the system",
    "silent abacus counts falling maple seeds",
    "the system holds the pattern and the pattern holds the system",
    "copper kettle hums beneath winter windows",
    "the system holds the pattern and the pattern holds the system",
    "paper crane drifts over midnight reservoirs",
]


class TestShell(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.home = os.path.join(self.tmp.name, "home")

    def tearDown(self):
        self.tmp.cleanup()

    def _open(self):
        store = Store(self.home)
        mind = store.open()
        return store, Scheduler(store, mind)

    def test_restart_continuity(self):
        """Stage D acceptance: stop it, restart it, resumes intact."""
        store, sched = self._open()
        for text in INPUTS * 2:
            sched.pulse_input(text)
        canons_before = {c["hash"] for c in sched.mind.canons()}
        frags_before = len(sched.mind.memory)
        head_before = sched.mind.ledger.head()
        sched.close()

        store2, sched2 = self._open()
        self.assertEqual(len(sched2.mind.memory), frags_before)
        self.assertEqual({c["hash"] for c in sched2.mind.canons()}, canons_before)
        entries = sched2.mind.ledger.entries()
        self.assertEqual(entries[int(head_before["seq"])]["hash"], head_before["hash"])
        self.assertTrue(any(e["event"] == "session_resumed" for e in entries))
        ok, bad = sched2.mind.ledger.verify()
        self.assertTrue(ok, f"ledger failed at {bad}")
        # Resumed mind keeps pulsing.
        result = sched2.pulse_input("fresh material after restart")
        self.assertFalse(result.unresolved_collapse)
        sched2.close()

    def test_crash_recovery_from_rotated(self):
        store, sched = self._open()
        for text in INPUTS:
            sched.pulse_input(text)
        sched.close()
        # Corrupt the latest savepoint (simulated crash damage).
        with open(os.path.join(self.home, "savepoint.json"), "w") as fh:
            fh.write("{ torn write")
        store2, sched2 = self._open()
        events = [e["event"] for e in sched2.mind.ledger.entries()]
        self.assertIn("store_recovery", events)
        self.assertGreater(len(sched2.mind.memory), 0)
        ok, _ = sched2.mind.ledger.verify()
        self.assertTrue(ok)
        sched2.close()

    def test_atomic_save_and_rotation_cap(self):
        store, sched = self._open()
        for text in INPUTS * 2:
            sched.pulse_input(text)
        sched.close()
        with open(os.path.join(self.home, "savepoint.json")) as fh:
            json.load(fh)  # valid JSON after every save
        rotated = os.listdir(os.path.join(self.home, "savepoints"))
        self.assertLessEqual(len(rotated), 5)
        self.assertGreater(len(rotated), 0)

    def test_lock_refuses_second_writer(self):
        store, sched = self._open()
        # Simulate another live process holding the lock.
        with open(store.lock_path, "w") as fh:
            fh.write("1")  # pid 1 is alive
        store2 = Store(self.home)
        with self.assertRaises(StoreError):
            store2.open()
        sched.close()

    def test_idle_pulse_metabolism(self):
        store, sched = self._open()
        for text in INPUTS:
            sched.pulse_input(text)
        results = sched.run_idle(5)
        self.assertTrue(all(r.idle for r in results))
        events = [e["event"] for e in sched.mind.ledger.entries()]
        self.assertEqual(events.count("tick"), 5)
        self.assertIn("gate_decision", events)
        self.assertFalse(any(r.unresolved_collapse for r in results))
        sched.close()

    def test_daemon_bounded(self):
        store, sched = self._open()
        sched.pulse_input(INPUTS[0])
        ran = sched.run_daemon(interval_s=0.0, max_pulses=3)
        self.assertEqual(ran, 3)
        sched.close()

    def test_cli_end_to_end(self):
        src = os.path.join(self.tmp.name, "input.txt")
        with open(src, "w") as fh:
            fh.write("\n\n".join(INPUTS))
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = cli.main(["--home", self.home, "ingest", src])
        self.assertEqual(code, 0)
        self.assertIn("Ingested 8 fragment(s)", out.getvalue())

        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = cli.main(["--home", self.home, "status", "--json"])
        self.assertEqual(code, 0)
        payload = json.loads(out.getvalue())
        self.assertGreater(payload["status"]["fragments"], 0)
        self.assertIn("emergence_score", payload["metrics9d"]["values"])

        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = cli.main(["--home", self.home, "verify"])
        self.assertEqual(code, 0)
        self.assertIn("ok: True", out.getvalue())

        export_path = os.path.join(self.tmp.name, "export.md")
        with contextlib.redirect_stdout(io.StringIO()):
            code = cli.main(["--home", self.home, "export", export_path])
        self.assertEqual(code, 0)
        with open(export_path) as fh:
            self.assertIn("## Canons", fh.read())

    def test_cli_repl(self):
        store, sched = self._open()
        script = iter([INPUTS[0], "/idle 2", "/canons", "/quit"])
        lines = []
        code = cli.run_repl(store, sched, input_fn=lambda prompt: next(script),
                            out=lines.append)
        self.assertEqual(code, 0)
        joined = "\n".join(lines)
        self.assertIn("C=", joined)
        self.assertIn("[idle]", joined)
        self.assertTrue(os.path.exists(os.path.join(self.home, "savepoint.json")))

    def test_offline_audit(self):
        """Offline by default (B's rule): network code exists only in
        gated modules (world.py S4, language.py, embed.py,
        rerank.py, face.py),
        each behind config that defaults to off/localhost-only.
        face.py is a *server*: it opens no outbound connections,
        binds loopback by default, and runs only on the explicit
        `mynd face` command — assertions below pin those defaults."""
        pkg_dir = os.path.join(os.path.dirname(__file__), "..", "rhi_mynd")
        banned = ("import socket", "import urllib", "import requests",
                  "http.client", "import http", "urlopen")
        gated = {"world.py", "language.py", "embed.py",
                 "rerank.py", "face.py"}
        offenders = []
        for name in os.listdir(pkg_dir):
            if not name.endswith(".py") or name in gated:
                continue
            with open(os.path.join(pkg_dir, name)) as fh:
                text = fh.read()
            for marker in banned:
                # conformance.py imports socket only to *disable* it and
                # prove the core runs offline; it opens no connections.
                if name == "conformance.py" and marker == "import socket":
                    continue
                if marker in text:
                    offenders.append(f"{name}: {marker}")
        self.assertEqual(offenders, [])
        from rhi_mynd.store import DEFAULT_CONFIG
        self.assertFalse(DEFAULT_CONFIG["world"]["http_enabled"])
        self.assertEqual(DEFAULT_CONFIG["world"]["http_allowlist"], [])
        self.assertFalse(DEFAULT_CONFIG["language"]["enabled"])
        self.assertEqual(DEFAULT_CONFIG["embedder"], "hash")
        self.assertEqual(DEFAULT_CONFIG["reranker"], "null")
        self.assertFalse(DEFAULT_CONFIG["rerank_enabled"])
        self.assertEqual(DEFAULT_CONFIG["mcp_servers"], {})
        from rhi_mynd.language import language_config_from
        from rhi_mynd.embed import embedder_config_from
        self.assertFalse(language_config_from({}).is_enabled)
        self.assertEqual(embedder_config_from({})["embedder"], "hash")
        # Face defaults (v1.0.0): loopback bind, no token unless LAN
        # is explicitly requested; nothing auto-starts it.
        from rhi_mynd.face import DEFAULT_PORT, LOOPBACK_HOST, FaceServer
        import inspect
        sig = inspect.signature(FaceServer.__init__)
        self.assertEqual(sig.parameters["host"].default, LOOPBACK_HOST)
        self.assertEqual(sig.parameters["port"].default, DEFAULT_PORT)
        self.assertFalse(sig.parameters["lan"].default)
        self.assertIsNone(sig.parameters["token"].default)
        self.assertNotIn("face", DEFAULT_CONFIG)


if __name__ == "__main__":
    unittest.main()
