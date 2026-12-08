"""Tool registry tests (item 3): gate, S4 tools, run_python, skills."""

import contextlib
import http.server
import io
import json
import os
import tempfile
import threading
import time
import unittest

from rhi_mynd.api import MyndSession
from rhi_mynd.cli import main as cli_main
from rhi_mynd.tools import BUILTIN_TOOLS, ToolRegistry


class _Handler(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        body = b"fetched text about tides and ledgers"
        self.send_response(200)
        self.send_header("Content-Type", "text/plain")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args):
        pass


class TestTools(unittest.TestCase):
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

    def _write_config(self, **updates):
        path = os.path.join(self.home, "config.json")
        with open(path, "r", encoding="utf-8") as fh:
            config = json.load(fh)
        for key, value in updates.items():
            if isinstance(value, dict) and isinstance(config.get(key), dict):
                config[key].update(value)
            else:
                config[key] = value
        with open(path, "w", encoding="utf-8") as fh:
            json.dump(config, fh)

    # -- registry -------------------------------------------------------------

    def test_registry_lists_builtins(self):
        registry = ToolRegistry(self.home)
        tools = registry.list_tools()
        names = [t["name"] for t in tools]
        self.assertEqual(names, ["read_file", "write_outbox",
                                 "http_get", "run_python"])
        for tool in tools:
            self.assertTrue(tool["description"])
            self.assertEqual(tool["input_schema"]["type"], "object")
            self.assertEqual(tool["origin"], "builtin")
        by_name = {t["name"]: t for t in tools}
        self.assertTrue(by_name["run_python"]["requires_user_source"])
        self.assertEqual(set(BUILTIN_TOOLS), set(names))
        # Session listing matches.
        self.assertEqual([t["name"] for t in self.session.tools()], names)

    def test_unknown_tool_denied_and_ledgered(self):
        result = self.session.call_tool("nope", {}, triggered_by=True)
        self.assertFalse(result["ok"])
        self.assertIn("unknown tool", result["reason"])
        calls = [e for e in self._events("tool_call")
                 if e["data"]["tool"] == "nope"]
        self.assertTrue(calls and not calls[0]["data"]["ok"])

    # -- gate -------------------------------------------------------------------

    def test_gate_denies_without_triggered_by(self):
        for name, args in (
            ("run_python", {"code": "print(1)"}),
            ("read_file", {"path": __file__}),
            ("write_outbox", {"name": "x.txt", "text": "hi"}),
            ("http_get", {"url": "https://example.com/x"}),
        ):
            result = self.session.call_tool(name, args)
            self.assertFalse(result["ok"], name)
            self.assertIn("not initiative", result["reason"], name)
        self.assertEqual(self._events("tool_run"), [])
        decisions = [e for e in self._events("gate_decision")
                     if e["data"]["kind"].startswith("tool:")
                     and not e["data"]["allowed"]]
        self.assertEqual(len(decisions), 4)
        ok, _ = self.session.mind.ledger.verify()
        self.assertTrue(ok)

    def test_direct_handler_calls_stay_gated(self):
        # handler(session, args) with no gate context must not act:
        # world handlers deny via S4, run_python denies explicitly.
        run = BUILTIN_TOOLS["run_python"].handler(
            self.session, {"code": "print(1)"})
        self.assertFalse(run["ok"])
        self.assertIn("not initiative", run["reason"])
        read = BUILTIN_TOOLS["read_file"].handler(
            self.session, {"path": __file__})
        self.assertFalse(read["ok"])
        self.assertIn("not initiative", read["reason"])
        self.assertEqual(self._events("tool_run"), [])

    def test_triggered_by_int_seq_accepted(self):
        # v1.5.4 (RHI-AUD-002): the seq must name an existing
        # entry of an authorizing kind — a person input here.
        # (Previously any int was caller-attested; a "probe"
        # entry no longer authorizes anything.)
        entry = self.session.mind.ledger.append(
            "input", {"kind": "text", "text": "run it"})
        result = self.session.call_tool(
            "run_python", {"code": "print(7)"},
            triggered_by=int(entry["seq"]))
        self.assertTrue(result["ok"], result)
        self.assertEqual(result["stdout"].strip(), "7")

    # -- run_python ---------------------------------------------------------------

    def test_run_python_executes_and_ledgers(self):
        result = self.session.call_tool(
            "run_python", {"code": "print(2+2)"}, triggered_by=True)
        self.assertTrue(result["ok"], result)
        self.assertEqual(result["stdout"].strip(), "4")
        self.assertEqual(result["exit_code"], 0)
        runs = self._events("tool_run")
        self.assertEqual(len(runs), 1)
        data = runs[0]["data"]
        self.assertEqual(data["tool"], "run_python")
        self.assertEqual(data["exit_code"], 0)
        self.assertIn("duration_ms", data)
        self.assertEqual(len(data["code_hash"]), 64)
        self.assertNotIn("print(2+2)", json.dumps(data))

    def test_run_python_timeout_kills_infinite_loop(self):
        started = time.monotonic()
        result = self.session.call_tool(
            "run_python",
            {"code": "while True:\n    pass", "timeout": 1},
            triggered_by=True)
        elapsed = time.monotonic() - started
        self.assertFalse(result["ok"])
        self.assertTrue(result["timed_out"])
        self.assertIsNone(result["exit_code"])
        self.assertLess(elapsed, 10)
        runs = self._events("tool_run")
        self.assertTrue(runs[0]["data"]["timed_out"])
        self.assertIsNone(runs[0]["data"]["exit_code"])

    def test_run_python_env_has_no_secrets(self):
        os.environ["RHI_TEST_SECRET"] = "s3cr3t-value"
        try:
            code = ("import os\n"
                    "print(os.environ.get('RHI_TEST_SECRET'))\n"
                    "print(sorted(os.environ))\n")
            result = self.session.call_tool(
                "run_python", {"code": code}, triggered_by=True)
        finally:
            del os.environ["RHI_TEST_SECRET"]
        self.assertTrue(result["ok"], result)
        self.assertIn("None", result["stdout"])
        self.assertNotIn("s3cr3t-value", result["stdout"])
        self.assertNotIn("RHI_TEST_SECRET", result["stdout"])

    def test_run_python_world_sourced_code_denied(self):
        for source in ("world", "mcp", "language", "host", "world:inbox"):
            result = self.session.call_tool(
                "run_python", {"code": "print(1)"},
                triggered_by=True, source=source)
            self.assertFalse(result["ok"], source)
            self.assertIn("user", result["reason"], source)
        self.assertEqual(self._events("tool_run"), [])

    def test_run_python_truncates_output_and_reports_exit(self):
        result = self.session.call_tool(
            "run_python", {"code": "print('x' * 10000)"},
            triggered_by=True)
        self.assertTrue(result["ok"], result)
        self.assertEqual(len(result["stdout"]), 4000)
        self.assertTrue(result["stdout_truncated"])
        failed = self.session.call_tool(
            "run_python", {"code": "raise SystemExit(3)"},
            triggered_by=True)
        self.assertFalse(failed["ok"])
        self.assertEqual(failed["exit_code"], 3)

    def test_run_python_bad_args(self):
        for args in ({}, {"code": ""}, {"code": 42},
                     {"code": "print(1)", "timeout": "soon"}):
            result = self.session.call_tool(
                "run_python", args, triggered_by=True)
            self.assertFalse(result["ok"], args)

    # -- S4 tools -------------------------------------------------------------------

    def test_read_file_user_named_and_confined(self):
        outside = os.path.join(self._tmp.name, "named.txt")
        with open(outside, "w", encoding="utf-8") as fh:
            fh.write("a note about winter roads")
        named = self.session.call_tool(
            "read_file", {"path": outside}, triggered_by=True)
        self.assertTrue(named["ok"], named)
        self.assertIn("winter roads", named["text"])
        self.assertTrue(named["sha256"])
        self.assertEqual(named["ingested"], 0)
        self.assertTrue(self._events("world_read"))
        # Confined read (no user naming) outside the inbox: denied.
        confined = self.session.call_tool(
            "read_file", {"path": outside, "user_named": False},
            triggered_by=True)
        self.assertFalse(confined["ok"])
        self.assertIn("outside allowed roots", confined["reason"])
        # Non-user sources cannot claim user_named.
        sneaky = self.session.call_tool(
            "read_file", {"path": outside, "user_named": True},
            triggered_by=True, source="mcp")
        self.assertFalse(sneaky["ok"])
        # Ingest opt-in.
        ingested = self.session.call_tool(
            "read_file", {"path": outside, "ingest": True},
            triggered_by=True)
        self.assertEqual(ingested["ingested"], 1)
        inputs = [e for e in self._events("input")
                  if e["data"]["kind"] == "world:file"]
        self.assertEqual(len(inputs), 1)

    def test_write_outbox_no_overwrite_and_escape_denied(self):
        first = self.session.call_tool(
            "write_outbox", {"name": "note.md", "text": "first"},
            triggered_by=True)
        self.assertTrue(first["ok"], first)
        second = self.session.call_tool(
            "write_outbox", {"name": "note.md", "text": "second"},
            triggered_by=True)
        self.assertTrue(second["ok"])
        self.assertNotEqual(first["source"], second["source"])
        self.assertTrue(second["source"].endswith("note_2.md"))
        with open(first["source"], encoding="utf-8") as fh:
            self.assertEqual(fh.read(), "first")
        evil = self.session.call_tool(
            "write_outbox", {"name": "../evil.md", "text": "x"},
            triggered_by=True)
        self.assertFalse(evil["ok"])
        self.assertIn("unsafe outbox filename", evil["reason"])
        self.assertEqual(len(self._events("world_write")), 2)

    def test_http_get_disabled_by_default(self):
        result = self.session.call_tool(
            "http_get", {"url": "https://example.com/page"},
            triggered_by=True)
        self.assertFalse(result["ok"])
        self.assertIn("disabled", result["reason"])

    def test_http_get_allowlisted_fetch(self):
        server = http.server.HTTPServer(("127.0.0.1", 0), _Handler)
        port = server.server_address[1]
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            self._write_config(world={
                "http_enabled": True, "allow_http": True,
                "http_allowlist": ["127.0.0.1"],
            })
            denied = self.session.call_tool(
                "http_get", {"url": "http://example.com/page"},
                triggered_by=True)
            self.assertFalse(denied["ok"])
            self.assertIn("not allowlisted", denied["reason"])
            result = self.session.call_tool(
                "http_get",
                {"url": f"http://127.0.0.1:{port}/ok", "ingest": True},
                triggered_by=True)
            self.assertTrue(result["ok"], result)
            self.assertIn("tides", result["text"])
            self.assertEqual(result["ingested"], 1)
            self.assertTrue(self._events("world_fetch"))
        finally:
            server.shutdown()
            server.server_close()

    # -- skills -----------------------------------------------------------------------

    def _write_skill(self, filename, payload):
        skills_dir = os.path.join(self.home, "skills")
        os.makedirs(skills_dir, exist_ok=True)
        path = os.path.join(skills_dir, filename)
        if isinstance(payload, str):
            with open(path, "w", encoding="utf-8") as fh:
                fh.write(payload)
        else:
            with open(path, "w", encoding="utf-8") as fh:
                json.dump(payload, fh)
        return path

    def test_skill_file_loading_valid_and_invalid(self):
        self._write_skill("aliases.json", {
            "cat": "read_file",
            "note": {"handler": "write_outbox",
                     "description": "Write a note to the outbox"},
        })
        self._write_skill("evil.json", {
            "pwn": {"handler": "os.system"},
            "sneak": {"handler": "read_file", "code": "import os"},
            "read_file": "http_get",
        })
        self._write_skill("broken.json", "{ not json")
        summary = self.session.reload_skills()
        self.assertEqual(summary["loaded"], ["cat", "note"])
        rejected_names = {r["name"] for r in summary["rejected"]}
        self.assertIn("pwn", rejected_names)
        self.assertIn("sneak", rejected_names)
        self.assertIn("read_file", rejected_names)
        rejections = self._events("skill_rejected")
        self.assertGreaterEqual(len(rejections), 4)
        # Alias works and carries its origin.
        tools = {t["name"]: t for t in self.session.tools()}
        self.assertEqual(tools["cat"]["origin"], "skill:aliases.json")
        self.assertEqual(tools["note"]["description"],
                         "Write a note to the outbox")
        path = os.path.join(self._tmp.name, "via-skill.txt")
        with open(path, "w", encoding="utf-8") as fh:
            fh.write("read through a skill alias")
        result = self.session.call_tool(
            "cat", {"path": path}, triggered_by=True)
        self.assertTrue(result["ok"], result)
        self.assertIn("skill alias", result["text"])
        # Rejected names are not callable.
        denied = self.session.call_tool("pwn", {}, triggered_by=True)
        self.assertFalse(denied["ok"])
        self.assertIn("unknown tool", denied["reason"])

    def test_skill_alias_to_run_python_keeps_user_source_rule(self):
        self._write_skill("py.json", {"py": "run_python"})
        self.session.reload_skills()
        denied = self.session.call_tool(
            "py", {"code": "print(1)"}, triggered_by=True, source="world")
        self.assertFalse(denied["ok"])
        allowed = self.session.call_tool(
            "py", {"code": "print(9)"}, triggered_by=True)
        self.assertTrue(allowed["ok"], allowed)
        self.assertEqual(allowed["stdout"].strip(), "9")


class TestToolsCli(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.home = os.path.join(self._tmp.name, "brain")

    def tearDown(self):
        self._tmp.cleanup()

    def _cli(self, *argv):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = cli_main(["--home", self.home, *argv])
        return code, out.getvalue()

    def test_cli_tools_and_tool(self):
        code, out = self._cli("tools")
        self.assertEqual(code, 0)
        for name in ("read_file", "write_outbox", "http_get", "run_python"):
            self.assertIn(name, out)
        code, out = self._cli("tools", "--json")
        self.assertEqual(code, 0)
        self.assertEqual(len(json.loads(out)), 4)
        code, out = self._cli("tool", "run_python", '{"code": "print(2+2)"}')
        self.assertEqual(code, 0)
        result = json.loads(out)
        self.assertTrue(result["ok"])
        self.assertEqual(result["stdout"].strip(), "4")
        code, out = self._cli("tool", "nope", "{}")
        self.assertEqual(code, 1)
        self.assertFalse(json.loads(out)["ok"])
        code, _out = self._cli("tool", "run_python", "{not json")
        self.assertEqual(code, 2)


if __name__ == "__main__":
    unittest.main()
