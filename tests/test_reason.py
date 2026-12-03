"""Reasoning loop + local-mind preset tests (v0.8.0 sections 4-5).

All offline: fake providers, a loopback fake Ollama server for
detection, no external network.
"""

import hashlib
import http.server
import io
import json
import os
import tempfile
import threading
import unittest
from contextlib import redirect_stdout

from rhi_mynd.api import MyndSession
from rhi_mynd.cli import main as cli_main
from rhi_mynd.preset import apply_preset, detect_ollama, local_mind_preset
from rhi_mynd.reason import Reasoner, evaluate_expression, parse_proposal
from rhi_mynd.store import Store


class TestReasoning(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.home = os.path.join(self._tmp.name, "brain")
        self.session = MyndSession.open(self.home)

    def tearDown(self):
        self.session.close()
        self._tmp.cleanup()

    def _events(self, name):
        return [e for e in self.session.mind.ledger.entries()
                if e["event"] == name]

    def test_multi_step_verifiable_task(self):
        self.session.ingest("tides repeat in a lunar rhythm of patterns")
        self.session.ingest("ledgers remember what patterns survive")
        outcome = self.session.reason("write a note about tides and patterns")
        self.assertEqual(outcome["status"], "complete", outcome)
        names = [s["step"] for s in outcome["steps"]]
        self.assertEqual(names, ["retrieve", "write_outbox", "answer"])
        write_step = outcome["steps"][1]
        self.assertEqual(write_step["status"], "executed")
        self.assertTrue(write_step["verified"], write_step)
        # The outbox file exists and its content hash matches the ledger.
        self.assertEqual(len(outcome["written"]), 1)
        outbox_path = os.path.join(
            self.home, "outbox", os.path.basename(outcome["written"][0]))
        with open(outbox_path, "rb") as fh:
            content = fh.read()
        step_events = [e for e in self._events("reason_step")
                       if e["data"]["step"] == "write_outbox"]
        self.assertEqual(step_events[0]["data"]["detail"]["sha256"],
                         hashlib.sha256(content).hexdigest())
        self.assertIn(b"tides", content)
        # Episode bookkeeping is ledgered end to end.
        self.assertEqual(len(self._events("reason_episode_start")), 1)
        self.assertEqual(len(self._events("reason_plan")), 1)
        self.assertEqual(len(self._events("reason_outcome")), 1)
        outcome_event = self._events("reason_outcome")[0]["data"]
        self.assertEqual(outcome_event["status"], "complete")
        self.assertGreaterEqual(outcome_event["steps_verified"], 2)
        # The outcome was ingested as experience for CLARION/loops.
        reason_inputs = [e for e in self._events("input")
                         if e["data"]["kind"] == "reason"]
        self.assertEqual(len(reason_inputs), 1)
        ok, bad = self.session.mind.ledger.verify()
        self.assertTrue(ok, f"ledger verify failed at {bad}")

    def test_compute_goal_records_result(self):
        outcome = self.session.reason("what is 17 * 6 + 3")
        self.assertEqual(outcome["status"], "complete", outcome)
        self.assertEqual(outcome["compute_result"], "105")
        self.assertIn("105", outcome["answer"])
        compute_events = [e for e in self._events("reason_step")
                          if e["data"]["step"] == "compute"]
        self.assertEqual(compute_events[0]["data"]["detail"]["result"], "105")

    def test_gate_denied_step_never_executes_and_episode_stops(self):
        outcome = self.session.reason(
            "fetch https://example.com/notes.txt and summarize it")
        self.assertEqual(outcome["status"], "stopped", outcome)
        self.assertEqual(len(outcome["denials"]), 1)
        self.assertEqual(outcome["denials"][0]["step"], "http_get")
        # The denied fetch never executed: no successful world_fetch,
        # no http ingest, and the answer step never ran.
        self.assertFalse([e for e in self._events("world_fetch")
                          if e["data"].get("ok")])
        self.assertFalse([e for e in self._events("input")
                          if e["data"]["kind"] == "world:http"])
        step_names = [s["step"] for s in outcome["steps"]]
        self.assertNotIn("answer", step_names)
        denied = [e for e in self._events("reason_step")
                  if e["data"]["status"] == "denied"]
        self.assertEqual(len(denied), 1)
        self.assertEqual(len(self._events("reason_outcome")), 1)

    def test_mcp_sourced_python_replans_to_compute(self):
        outcome = self.session.reason(
            "use python to compute 9 * 9", source="mcp")
        self.assertEqual(outcome["status"], "complete", outcome)
        self.assertEqual(outcome["compute_result"], "81")
        self.assertEqual(outcome["replans"], 1)
        # run_python was refused and never executed.
        self.assertFalse(self._events("tool_run"))
        self.assertEqual(len(self._events("reason_replan")), 1)
        denied = [s for s in outcome["steps"] if s["status"] == "denied"]
        self.assertEqual(denied[0]["step"], "run_python")

    def test_user_sourced_python_runs_and_verifies(self):
        outcome = self.session.reason("use python to compute 9 * 9")
        self.assertEqual(outcome["status"], "complete", outcome)
        self.assertEqual(outcome["compute_result"], "81")
        runs = self._events("tool_run")
        self.assertEqual(len(runs), 1)
        self.assertEqual(runs[0]["data"]["exit_code"], 0)

    def test_step_bound_enforced(self):
        config_path = os.path.join(self.home, "config.json")
        with open(config_path, "r", encoding="utf-8") as fh:
            config = json.load(fh)
        config["reason"] = {"max_steps_per_episode": 1, "max_replans": 0}
        with open(config_path, "w", encoding="utf-8") as fh:
            json.dump(config, fh)
        self.session.close()
        self.session = MyndSession.open(self.home)
        outcome = self.session.reason("write a note about tides")
        self.assertEqual(outcome["steps_attempted"], 1)
        self.assertTrue(outcome["bound_hit"], outcome)
        self.assertEqual(outcome["status"], "stopped")
        self.assertIn("step bound", outcome["stop_reason"])
        # The write step never ran.
        self.assertFalse(outcome["written"])

    def test_determinism_same_seed_same_event_sequence(self):
        def run(home):
            with MyndSession.open(home) as session:
                session.ingest("tides repeat in a lunar rhythm of patterns")
                session.reason("write a note about tides and patterns")
                # save_point checksums embed wall-clock saved_at and
                # instance_created carries a random instance id;
                # determinism is judged on the reasoning/pulse
                # event sequence, as in the C12 conformance check.
                return [(e["event"], e["data"])
                        for e in session.mind.ledger.entries()
                        if e["event"] not in ("save_point", "instance_created")]

        with tempfile.TemporaryDirectory() as td:
            seq_a = run(os.path.join(td, "a"))
            seq_b = run(os.path.join(td, "b"))
        self.assertEqual(seq_a, seq_b)

    def test_language_proposal_accepted_and_gated(self):
        proposal = json.dumps([
            {"op": "retrieve", "args": {"query": "tides", "k": 3}},
            {"tool": "run_python", "args": {"code": "print(2 + 2)"}},
            {"op": "answer", "args": {}},
        ])
        self.session.ingest("tides repeat in a lunar rhythm")
        outcome = self.session.reason(
            "answer about tides", proposer=lambda goal, ctx: proposal)
        # The proposal planned the episode, but its run_python step
        # is language-sourced code: refused, re-planned to compute.
        self.assertEqual(outcome["compute_result"], "4", outcome)
        self.assertFalse(self._events("tool_run"))
        proposals = self._events("reason_proposal")
        self.assertTrue(proposals[0]["data"]["accepted"])

    def test_malformed_proposal_falls_back_to_rule_planner(self):
        outcome = self.session.reason(
            "what is 2 + 3",
            proposer=lambda goal, ctx: "Sure! First I would think really hard...")
        self.assertEqual(outcome["compute_result"], "5", outcome)
        proposals = self._events("reason_proposal")
        self.assertFalse(proposals[0]["data"]["accepted"])

    def test_proposal_parser_refuses_unknown_tools(self):
        steps, reason = parse_proposal(
            '[{"tool": "shell", "args": {"cmd": "id"}}]', 12)
        self.assertIsNone(steps)
        self.assertIn("unknown tool", reason)
        steps, reason = parse_proposal("no json here", 12)
        self.assertIsNone(steps)

    def test_expression_evaluator_whitelist(self):
        self.assertEqual(evaluate_expression("2 + 3 * 4"), 14)
        self.assertEqual(evaluate_expression("(2 + 3) * -4"), -20)
        for bad in ("__import__('os')", "x + 1", "open('f')", "1; 2"):
            with self.assertRaises(Exception, msg=bad):
                evaluate_expression(bad)

    def test_cli_reason(self):
        self.session.close()
        out = io.StringIO()
        with redirect_stdout(out):
            rc = cli_main(["--home", self.home, "reason", "what is 6 * 7"])
        self.assertEqual(rc, 0, out.getvalue())
        self.assertIn("42", out.getvalue())
        self.assertIn("complete", out.getvalue())
        self.session = MyndSession.open(self.home)


class _OllamaHandler(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path == "/api/tags":
            body = json.dumps({"models": [
                {"name": "llama3.2:latest"},
                {"name": "nomic-embed-text:latest"},
            ]}).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
        else:
            self.send_response(404)
            self.end_headers()

    def log_message(self, *args):
        pass


class TestLocalMindPreset(unittest.TestCase):
    def setUp(self):
        self._server = http.server.HTTPServer(("127.0.0.1", 0), _OllamaHandler)
        self._thread = threading.Thread(target=self._server.serve_forever,
                                        daemon=True)
        self._thread.start()
        self.base_url = f"http://127.0.0.1:{self._server.server_address[1]}"

    def tearDown(self):
        self._server.shutdown()
        self._server.server_close()

    def test_detect_lists_models(self):
        models = detect_ollama(self.base_url, timeout_s=2.0)
        self.assertEqual(models, ["llama3.2:latest", "nomic-embed-text:latest"])

    def test_detect_no_server_returns_none(self):
        # Port 1 on loopback: nothing listens there in the test env.
        self.assertIsNone(detect_ollama("http://127.0.0.1:1", timeout_s=0.5))

    def test_preset_wiring_and_apply(self):
        models = detect_ollama(self.base_url, timeout_s=2.0)
        preset = local_mind_preset("llama3.2:latest", self.base_url, models)
        self.assertEqual(preset["preset"], "local_mind")
        self.assertEqual(preset["language"]["provider"], "ollama")
        self.assertEqual(preset["language"]["model"], "llama3.2:latest")
        self.assertTrue(preset["language"]["enabled"])
        self.assertEqual(preset["embedder"], "ollama")
        # Embeddings prefer the embed-named model from the list.
        self.assertEqual(preset["embed_model"], "nomic-embed-text:latest")
        self.assertTrue(preset["research"]["enabled"])
        self.assertGreater(preset["research"]["max_fetches_per_day"], 0)

        with tempfile.TemporaryDirectory() as home:
            store = Store(home)
            config = apply_preset(store, preset)
            self.assertEqual(config["preset"], "local_mind")
            reread = Store(home).config()
            self.assertEqual(reread["language"]["provider"], "ollama")
            self.assertEqual(reread["embedder"], "ollama")
            self.assertTrue(reread["research"]["enabled"])
            # Untouched defaults survive the merge.
            self.assertEqual(reread["threshold"], 120.0)
            self.assertEqual(reread["reason"]["max_steps_per_episode"], 12)

    def test_start_detect_noninteractive_keeps_defaults(self):
        with tempfile.TemporaryDirectory() as home:
            out = io.StringIO()
            with redirect_stdout(out):
                rc = cli_main(["--home", home, "start", "--detect",
                               "--ollama-url", self.base_url,
                               "--text", "Patterns repeat in tides and seasons."])
            self.assertEqual(rc, 0, out.getvalue())
            self.assertIn("llama3.2:latest", out.getvalue())
            # Non-interactive: no consent possible, defaults kept.
            config = Store(home).config()
            self.assertIsNone(config["preset"])
            self.assertFalse(config["language"]["enabled"])

    def test_start_detect_no_server_keeps_defaults(self):
        with tempfile.TemporaryDirectory() as home:
            out = io.StringIO()
            with redirect_stdout(out):
                rc = cli_main(["--home", home, "start", "--detect",
                               "--ollama-url", "http://127.0.0.1:1",
                               "--text", "Patterns repeat in tides and seasons."])
            self.assertEqual(rc, 0, out.getvalue())
            self.assertIn("keeping the offline defaults", out.getvalue())
            self.assertIsNone(Store(home).config()["preset"])


if __name__ == "__main__":
    unittest.main()
