"""MCP tests (item 2): in-process server, stdio serving, gated client."""

import io
import json
import os
import sys
import tempfile
import unittest

from rhi_mynd.api import MyndSession
from rhi_mynd.mcp import McpServer, handle_message, package_version, serve_stdio

EXPECTED_TOOLS = {
    "mynd_ingest", "mynd_ask", "mynd_status", "mynd_explain",
    "mynd_savepoint", "mynd_verify", "mynd_trio_packet", "mynd_reason",
    "mynd_learn", "mynd_ask_catalog", "mynd_whoami",
}


def _req(msg_id, method, params=None):
    msg = {"jsonrpc": "2.0", "id": msg_id, "method": method}
    if params is not None:
        msg["params"] = params
    return msg


def _initialize(session, version="2024-11-05", msg_id=1):
    return handle_message(session, _req(msg_id, "initialize", {
        "protocolVersion": version,
        "capabilities": {},
        "clientInfo": {"name": "test-client", "version": "1.0"},
    }))


def _tool_text(response):
    return response["result"]["content"][0]["text"]


def _tool_json(response):
    return json.loads(_tool_text(response))


class TestMcpServer(unittest.TestCase):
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

    def test_initialize_negotiation_and_server_info(self):
        response = _initialize(self.session)
        result = response["result"]
        self.assertEqual(result["protocolVersion"], "2024-11-05")
        self.assertEqual(result["serverInfo"]["name"], "rhi-mynd")
        self.assertEqual(result["serverInfo"]["version"], package_version())
        self.assertIn("tools", result["capabilities"])
        self.assertIn("resources", result["capabilities"])
        # notifications/initialized: no response.
        self.assertIsNone(handle_message(self.session, {
            "jsonrpc": "2.0", "method": "notifications/initialized"}))
        # Second initialize on one connection is an error.
        again = _initialize(self.session, msg_id=2)
        self.assertEqual(again["error"]["code"], -32600)

    def test_initialize_falls_back_for_unknown_version(self):
        response = _initialize(self.session, version="1999-01-01")
        self.assertEqual(response["result"]["protocolVersion"], "2024-11-05")

    def test_ping_and_pre_init_guard(self):
        pong = handle_message(self.session, _req(1, "ping"))
        self.assertEqual(pong["result"], {})
        early = handle_message(self.session, _req(2, "tools/list"))
        self.assertEqual(early["error"]["code"], -32600)
        self.assertIn("not initialized", early["error"]["message"])

    def test_tools_list_shape(self):
        _initialize(self.session)
        response = handle_message(self.session, _req(2, "tools/list"))
        tools = response["result"]["tools"]
        self.assertEqual({t["name"] for t in tools}, EXPECTED_TOOLS)
        for tool in tools:
            self.assertTrue(tool["description"])
            self.assertEqual(tool["inputSchema"]["type"], "object")
            self.assertNotIn("_effect", tool)

    def test_tools_call_round_trip(self):
        _initialize(self.session)
        ingest = handle_message(self.session, _req(2, "tools/call", {
            "name": "mynd_ingest",
            "arguments": {"text": "The deploy is scheduled for Friday."},
        }))
        self.assertFalse(ingest["result"]["isError"])
        self.assertEqual(_tool_json(ingest)["pulses"], 1)
        ask = handle_message(self.session, _req(3, "tools/call", {
            "name": "mynd_ask",
            "arguments": {"query": "when is the deploy?", "k": 3},
        }))
        hits = _tool_json(ask)["hits"]
        self.assertTrue(any("Friday" in h["text"] for h in hits))
        status = handle_message(self.session, _req(4, "tools/call", {
            "name": "mynd_status", "arguments": {}}))
        status_json = _tool_json(status)
        for field in ("oct", "ledger_head", "canons", "fragments", "patterns"):
            self.assertIn(field, status_json)
        explain = handle_message(self.session, _req(5, "tools/call", {
            "name": "mynd_explain", "arguments": {}}))
        self.assertIn("pieces of text", _tool_text(explain))
        savepoint = handle_message(self.session, _req(6, "tools/call", {
            "name": "mynd_savepoint",
            "arguments": {"name": "deploy-locked", "reason": "date set"},
        }))
        self.assertEqual(_tool_json(savepoint)["slug"], "deploy-locked")
        verify = handle_message(self.session, _req(7, "tools/call", {
            "name": "mynd_verify", "arguments": {}}))
        self.assertTrue(_tool_json(verify)["ok"])
        packet = handle_message(self.session, _req(8, "tools/call", {
            "name": "mynd_trio_packet", "arguments": {}}))
        self.assertEqual(_tool_json(packet)["packet_type"],
                         "rcap_elicitation_packet")
        # Gate + call attestation landed in the ledger.
        decisions = [e for e in self._events("gate_decision")
                     if e["data"]["kind"].startswith("mcp:")]
        self.assertEqual(len(decisions), 7)
        calls = self._events("mcp_serve_call")
        self.assertEqual(len(calls), 7)
        self.assertTrue(all(e["data"]["ok"] for e in calls))
        inputs = [e for e in self._events("input")
                  if e["data"]["kind"] == "mcp"]
        self.assertEqual(len(inputs), 1)
        ok, _ = self.session.mind.ledger.verify()
        self.assertTrue(ok)

    def test_tools_call_errors(self):
        _initialize(self.session)
        unknown_tool = handle_message(self.session, _req(2, "tools/call", {
            "name": "mynd_nope", "arguments": {}}))
        self.assertTrue(unknown_tool["result"]["isError"])
        self.assertIn("unknown tool", _tool_text(unknown_tool))
        bad_args = handle_message(self.session, _req(3, "tools/call", {
            "name": "mynd_ingest", "arguments": {"text": ""}}))
        self.assertTrue(bad_args["result"]["isError"])
        missing_name = handle_message(self.session, _req(4, "tools/call", {
            "arguments": {}}))
        self.assertEqual(missing_name["error"]["code"], -32602)
        unknown_method = handle_message(
            self.session, _req(5, "prompts/list"))
        self.assertEqual(unknown_method["error"]["code"], -32601)
        bad_version = handle_message(self.session, {
            "jsonrpc": "1.0", "id": 6, "method": "ping"})
        self.assertEqual(bad_version["error"]["code"], -32600)

    def test_resources(self):
        _initialize(self.session)
        listed = handle_message(self.session, _req(2, "resources/list"))
        uris = {r["uri"] for r in listed["result"]["resources"]}
        self.assertEqual(uris, {"mynd://status", "mynd://canons",
                                "mynd://ledger/head"})
        for uri in sorted(uris):
            read = handle_message(self.session, _req(3, "resources/read",
                                                     {"uri": uri}))
            contents = read["result"]["contents"][0]
            self.assertEqual(contents["uri"], uri)
            self.assertEqual(contents["mimeType"], "application/json")
            json.loads(contents["text"])  # parses
        head = handle_message(self.session, _req(4, "resources/read", {
            "uri": "mynd://ledger/head"}))
        head_json = json.loads(head["result"]["contents"][0]["text"])
        self.assertEqual(head_json["entries"], head_json["seq"] + 1)
        missing = handle_message(self.session, _req(5, "resources/read", {
            "uri": "mynd://nope"}))
        self.assertEqual(missing["error"]["code"], -32002)
        self.assertTrue(self._events("mcp_resource_read"))

    def test_serve_stdio_lines_and_parse_error(self):
        lines = "\n".join([
            json.dumps(_req(1, "initialize", {
                "protocolVersion": "2024-11-05", "capabilities": {},
                "clientInfo": {"name": "stdio-test", "version": "1"}})),
            json.dumps({"jsonrpc": "2.0",
                        "method": "notifications/initialized"}),
            "{ not json",
            json.dumps(_req(2, "tools/call", {
                "name": "mynd_status", "arguments": {}})),
            "",
        ]) + "\n"
        stdout = io.StringIO()
        stderr = io.StringIO()
        code = serve_stdio(self.session, stdin=io.StringIO(lines),
                           stdout=stdout, stderr=stderr)
        self.assertEqual(code, 0)
        responses = [json.loads(line) for line in stdout.getvalue().splitlines()
                     if line.strip()]
        self.assertEqual(len(responses), 3)  # init, parse error, status
        self.assertEqual(responses[0]["result"]["serverInfo"]["name"],
                         "rhi-mynd")
        self.assertEqual(responses[1]["error"]["code"], -32700)
        self.assertIsNone(responses[1]["id"])
        self.assertIn("fragments", _tool_json(responses[2]))
        self.assertTrue(self._events("mcp_serve_start"))
        self.assertTrue(self._events("mcp_serve_stop"))
        # Server object form works too.
        server = McpServer(self.session)
        self.assertIsNone(server.handle_message(
            {"jsonrpc": "2.0", "method": "notifications/initialized"}))


class TestMcpClient(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.client_home = os.path.join(self._tmp.name, "client")
        self.server_home = os.path.join(self._tmp.name, "server")
        self.session = MyndSession.open(self.client_home)

    def tearDown(self):
        self.session.close()
        self._tmp.cleanup()

    def _events(self, name):
        return [e for e in self.session.mind.ledger.entries()
                if e["event"] == name]

    def _allowlist_self(self):
        path = os.path.join(self.client_home, "config.json")
        with open(path, "r", encoding="utf-8") as fh:
            config = json.load(fh)
        config["mcp_servers"] = {"self": {"command": [
            sys.executable, "-m", "rhi_mynd",
            "--home", self.server_home, "mcp-serve"]}}
        with open(path, "w", encoding="utf-8") as fh:
            json.dump(config, fh)

    def test_gate_denies_without_triggered_by_and_never_spawns(self):
        self._allowlist_self()
        client = self.session.mcp_client("self")
        denied = client.call_tool("mynd_status", {})
        self.assertFalse(denied["ok"])
        self.assertIn("not initiative", denied["reason"])
        self.assertIsNone(client._proc)
        self.assertEqual(self._events("mcp_server_start"), [])
        calls = self._events("mcp_tool_call")
        self.assertTrue(calls and not calls[0]["data"]["ok"])
        self.assertEqual(calls[0]["data"]["server"], "self")
        self.assertEqual(calls[0]["data"]["tool"], "mynd_status")
        self.assertEqual(len(calls[0]["data"]["args_hash"]), 64)
        client.close()

    def test_non_allowlisted_server_denied(self):
        denied = self.session.mcp_call(
            "ghost", "mynd_status", {}, triggered_by=True)
        self.assertFalse(denied["ok"])
        self.assertIn("not allowlisted", denied["reason"])
        self.assertEqual(self.session.mcp_servers(), [])
        self.assertEqual(self._events("mcp_server_start"), [])

    def test_self_hosting_round_trip(self):
        self._allowlist_self()
        self.assertEqual(self.session.mcp_servers(), ["self"])
        with self.session.mcp_client("self", timeout=20) as client:
            init = client.initialize()
            self.assertEqual(init["serverInfo"]["name"], "rhi-mynd")
            listed = client.list_tools()
            self.assertTrue(listed["ok"], listed)
            self.assertEqual({t["name"] for t in listed["tools"]},
                             EXPECTED_TOOLS)
            status = client.call_tool("mynd_status", {}, triggered_by=True)
            self.assertTrue(status["ok"], status)
            self.assertEqual(status["result"]["fragments"], 0)
            ingest = client.call_tool(
                "mynd_ingest",
                {"text": "Self-hosted MCP fragment about harbors."},
                triggered_by=True)
            self.assertTrue(ingest["ok"], ingest)
            self.assertEqual(ingest["result"]["pulses"], 1)
            status2 = client.call_tool("mynd_status", {}, triggered_by=True)
            self.assertGreaterEqual(status2["result"]["fragments"], 1)
            # Tool-level error surfaces as ok=False, not a crash.
            bad = client.call_tool("mynd_nope", {}, triggered_by=True)
            self.assertFalse(bad["ok"])
            self.assertIn("unknown tool", bad["reason"])
        # Client ledger attests the calls.
        calls = [e for e in self._events("mcp_tool_call")
                 if e["data"]["ok"]]
        self.assertGreaterEqual(len(calls), 3)
        ok, _ = self.session.mind.ledger.verify()
        self.assertTrue(ok)
        # Server ledger grew and attests the serve side.
        with MyndSession.open(self.server_home) as server:
            self.assertGreaterEqual(server.status()["fragments"], 1)
            serve_calls = [e for e in server.mind.ledger.entries()
                           if e["event"] == "mcp_serve_call"]
            self.assertGreaterEqual(len(serve_calls), 3)
            inputs = [e for e in server.mind.ledger.entries()
                      if e["event"] == "input"
                      and e["data"]["kind"] == "mcp"]
            self.assertEqual(len(inputs), 1)

    def test_ingest_opt_in(self):
        self._allowlist_self()
        # Seed the server brain with one fragment.
        self.session.mcp_call(
            "self", "mynd_ingest",
            {"text": "A harbor bell rings over quiet water."},
            triggered_by=True)
        plain = self.session.mcp_call(
            "self", "mynd_status", {}, triggered_by=True)
        self.assertTrue(plain["ok"], plain)
        self.assertNotIn("ingested", plain)
        self.assertEqual(
            [e for e in self._events("input") if e["data"]["kind"] == "mcp"],
            [])
        ingested = self.session.mcp_call(
            "self", "mynd_explain", {}, triggered_by=True, ingest=True)
        self.assertTrue(ingested["ok"], ingested)
        self.assertEqual(ingested["ingested"]["pulses"], 1)
        inputs = [e for e in self._events("input")
                  if e["data"]["kind"] == "mcp"]
        self.assertEqual(len(inputs), 1)


if __name__ == "__main__":
    unittest.main()
