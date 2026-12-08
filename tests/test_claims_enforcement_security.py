"""Claims-versus-enforcement suite — Section A security (v1.5.4).

Every stated guarantee in the face docstring, SOUL.md, and the
soul/ledger/tools module docstrings gets an adversarial test
that the old label-level check accepted and the mechanism must
reject (Claude review 2026-12-04; external-audit AUD-001/002):

- Face: evil Host (DNS rebinding), cross-origin text/plain
  CSRF, tokenless loopback mutation, query-token API auth,
  fake-enforcement commitment edit — all refused live; the
  legitimate token/cookie paths still work.
- Commitments: enforcement names resolve against a registry
  of real hooks; unknown names are refused at edit, demoted
  at load; hand edits are detected and ledgered.
- Ledger (AUD-001): emptied / deleted / tail-truncated
  ledgers fail verification and refuse appends; genesis and
  crash-healing still work.
- Triggers (AUD-002): fake seqs, wrong-kind seqs, and
  replayed binding triggers deny; person-input and tick
  triggers still authorize.
- Pruning invariant: aggressive decay/pruning cycles never
  remove ledger evidence needed to verify a surviving claim.
"""

import http.client
import importlib
import json
import os
import tempfile
import unittest

from rhi_mynd.api import MyndSession
from rhi_mynd.face import FaceServer, _safe_source
from rhi_mynd.ledger import Ledger
from rhi_mynd.soul import (ENFORCEMENT_REGISTRY, SoulError,
                           default_commitments, enforcement_verified,
                           resolve_enforcement, validate_commitments)
from rhi_mynd.tools import resolve_triggered_by


def _raw(port, method, path, body=None, headers=None, host=None):
    """One raw HTTP request with full Host/header control."""
    conn = http.client.HTTPConnection("127.0.0.1", port, timeout=10)
    conn.putrequest(method, path, skip_host=True,
                    skip_accept_encoding=True)
    conn.putheader("Host", host or f"127.0.0.1:{port}")
    for key, value in (headers or {}).items():
        conn.putheader(key, value)
    if body is not None:
        conn.putheader("Content-Length", str(len(body)))
    conn.endheaders(body)
    resp = conn.getresponse()
    data = resp.read()
    resp_headers = {k.lower(): v for k, v in resp.getheaders()}
    conn.close()
    return resp.status, resp_headers, data


class FaceSecurityBase(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.home = os.path.join(self._tmp.name, "brain")
        self.session = MyndSession.open(self.home)
        self.server = FaceServer(self.session, port=0,
                                 pulse_interval_s=0).start()
        self.port = self.server.bound_port
        self.token = self.server.token
        self.origin = f"http://127.0.0.1:{self.port}"

    def tearDown(self):
        self.server.shutdown()
        self.session.close()
        self._tmp.cleanup()

    def _post(self, path, payload, headers=None, host=None, raw=None):
        body = raw if raw is not None else json.dumps(payload).encode()
        hdrs = {"Content-Type": "application/json"}
        hdrs.update(headers or {})
        return _raw(self.port, "POST", path, body=body,
                    headers=hdrs, host=host)

    def _commitments_hash(self):
        status, _, data = _raw(self.port, "GET", "/api/soul")
        self.assertEqual(status, 200)
        return json.loads(data)["commitments_sha256"]


class TestFaceHostAndOrigin(FaceSecurityBase):
    def test_evil_host_get_rejected(self):
        status, _, _ = _raw(self.port, "GET", "/api/status",
                            host=f"evil.example:{self.port}")
        self.assertEqual(status, 403)
        status, _, _ = _raw(self.port, "GET", "/",
                            host=f"evil.example:{self.port}")
        self.assertEqual(status, 403)

    def test_csrf_text_plain_evil_origin_rejected(self):
        before = self._commitments_hash()
        body = json.dumps({"commitments": [
            {"id": "x", "text": "pwned", "mechanical": True,
             "enforcement": "fake.fn"}]}).encode()
        status, _, _ = _raw(
            self.port, "POST", "/api/soul/commitments", body=body,
            headers={"Content-Type": "text/plain",
                     "Origin": "https://evil.example"})
        self.assertIn(status, (401, 403, 415))
        self.assertEqual(self._commitments_hash(), before)

    def test_evil_origin_with_token_rejected(self):
        status, _, _ = self._post(
            "/api/chat", {"question": "hello?"},
            headers={"X-Mynd-Token": self.token,
                     "Origin": "https://evil.example"})
        self.assertEqual(status, 403)

    def test_text_plain_with_token_same_origin_415(self):
        status, _, _ = _raw(
            self.port, "POST", "/api/chat",
            body=b'{"question": "hello?"}',
            headers={"Content-Type": "text/plain",
                     "X-Mynd-Token": self.token,
                     "Origin": self.origin})
        self.assertEqual(status, 415)


class TestFaceToken(FaceSecurityBase):
    def test_post_json_no_token_loopback_401(self):
        status, _, _ = self._post("/api/chat", {"question": "hello?"})
        self.assertEqual(status, 401)

    def test_post_with_token_and_same_origin_200(self):
        status, _, data = self._post(
            "/api/soul/commitments",
            {"commitments": default_commitments()},
            headers={"X-Mynd-Token": self.token,
                     "Origin": self.origin})
        self.assertEqual(status, 200, data)

    def test_query_token_api_auth_rejected(self):
        status, _, _ = self._post(
            f"/api/chat?token={self.token}", {"question": "hello?"})
        self.assertEqual(status, 401)

    def test_cookie_exchange_then_cookie_auth(self):
        status, headers, body = _raw(
            self.port, "GET", f"/?token={self.token}")
        self.assertEqual(status, 200)
        cookie = headers.get("set-cookie", "")
        self.assertIn("mynd_token=", cookie)
        self.assertIn("HttpOnly", cookie)
        self.assertIn("SameSite=Strict", cookie)
        # The page embeds the token for its API header.
        self.assertIn(self.token.encode(), body)
        # Cookie alone authorizes a mutation.
        status, _, data = self._post(
            "/api/chat", {"question": "hello?"},
            headers={"Cookie": f"mynd_token={self.token}",
                     "Origin": self.origin})
        self.assertEqual(status, 200, data)

    def test_referrer_policy_header(self):
        _, headers, _ = _raw(self.port, "GET", "/api/status")
        self.assertEqual(headers.get("referrer-policy"), "no-referrer")

    def test_deeply_nested_json_400_and_server_survives(self):
        body = b'{"question": ' + b"[" * 5000 + b"]" * 5000 + b"}"
        status, _, _ = self._post(
            "/api/chat", None, raw=body,
            headers={"X-Mynd-Token": self.token})
        self.assertEqual(status, 400)
        status, _, _ = _raw(self.port, "GET", "/api/status")
        self.assertEqual(status, 200)

    def test_fake_enforcement_via_api_rejected(self):
        before = self._commitments_hash()
        status, _, data = self._post(
            "/api/soul/commitments",
            {"commitments": [
                {"id": "x", "text": "pwned", "mechanical": True,
                 "enforcement": "fake.fn"}]},
            headers={"X-Mynd-Token": self.token})
        self.assertEqual(status, 400)
        self.assertIn("registry", json.loads(data)["error"])
        self.assertEqual(self._commitments_hash(), before)


class TestFaceDenialsLedgered(FaceSecurityBase):
    """v1.6.0 custody fix (Chaum convening scoring
    2026-12-08): v1.5.4 refused all 9 denied face payloads
    but ledgered 0/9 — denials returned before dispatch.
    Every denied payload must now leave exactly one
    `face_denied` entry (route path only, reason class, no
    token material) and advance the head seq by one."""

    def _denied(self):
        return [e for e in self.session.mind.ledger.entries()
                if e["event"] == "face_denied"]

    def _head_seq(self):
        return self.session.mind.ledger.head()["seq"]

    def test_nine_denied_payloads_each_ledgered_once(self):
        payloads = [
            ("evil host GET", lambda: _raw(
                self.port, "GET", "/api/status",
                host=f"evil.example:{self.port}"), 403),
            ("evil host POST with token", lambda: self._post(
                "/api/soul/commitments",
                {"commitments": default_commitments()},
                headers={"X-Mynd-Token": self.token,
                         "Origin": self.origin},
                host=f"evil.example:{self.port}"), 403),
            ("CSRF text/plain evil origin", lambda: _raw(
                self.port, "POST", "/api/soul/commitments",
                body=json.dumps({"commitments": [
                    {"id": "x", "text": "pwned",
                     "mechanical": True,
                     "enforcement": "fake.fn"}]}).encode(),
                headers={"Content-Type": "text/plain",
                         "Origin": "https://evil.example"}), 403),
            ("evil origin with token", lambda: self._post(
                "/api/chat", {"question": "hello?"},
                headers={"X-Mynd-Token": self.token,
                         "Origin": "https://evil.example"}), 403),
            ("text/plain same-origin with token", lambda: _raw(
                self.port, "POST", "/api/chat",
                body=b'{"question": "hello?"}',
                headers={"Content-Type": "text/plain",
                         "X-Mynd-Token": self.token,
                         "Origin": self.origin}), 415),
            ("tokenless POST", lambda: self._post(
                "/api/chat", {"question": "hello?"}), 401),
            ("query-token POST", lambda: self._post(
                f"/api/chat?token={self.token}",
                {"question": "hello?"}), 401),
            ("tokenless catalog add", lambda: self._post(
                "/api/catalog/add", {"id": "x"}), 401),
            ("tokenless teach", lambda: self._post(
                "/api/memory/teach", {"text": "a fact"}), 401),
        ]
        for label, fire, expected_status in payloads:
            denied_before = len(self._denied())
            head_before = self._head_seq()
            status, _, _ = fire()
            self.assertEqual(status, expected_status, label)
            denied = self._denied()
            self.assertEqual(len(denied), denied_before + 1,
                             f"{label}: denial not ledgered")
            self.assertEqual(self._head_seq(), head_before + 1,
                             f"{label}: head seq did not advance")
            entry = denied[-1]["data"]
            self.assertEqual(entry["status"], expected_status,
                             label)
            self.assertNotIn("?", entry["route"], label)
        reasons = {e["data"]["reason"] for e in self._denied()}
        self.assertTrue(
            {"host_not_allowed", "cross_origin_post",
             "content_type_not_json", "token_required"}
            <= reasons, reasons)
        # No secret material in the record: the token never
        # appears in any denial entry.
        self.assertNotIn(self.token,
                         json.dumps(self._denied()))

    def test_owner_success_and_bad_request_paths(self):
        denied_before = len(self._denied())
        status, _, _ = self._post(
            "/api/soul/commitments",
            {"commitments": default_commitments()},
            headers={"X-Mynd-Token": self.token,
                     "Origin": self.origin})
        self.assertEqual(status, 200)
        self.assertEqual(len(self._denied()), denied_before)
        # A dispatch-level refusal (fake enforcement, 400) is
        # a refused convening too and is ledgered.
        status, _, _ = self._post(
            "/api/soul/commitments",
            {"commitments": [
                {"id": "x", "text": "pwned", "mechanical": True,
                 "enforcement": "fake.fn"}]},
            headers={"X-Mynd-Token": self.token,
                     "Origin": self.origin})
        self.assertEqual(status, 400)
        denied = self._denied()
        self.assertEqual(len(denied), denied_before + 1)
        self.assertEqual(denied[-1]["data"]["reason"],
                         "bad_request")

    def test_unsupported_methods_ledgered(self):
        """Chaum convening re-score of v1.6.0 (2026-12-08):
        PUT/DELETE/PATCH/OPTIONS/HEAD/TRACE hit the stdlib
        dispatcher's bare 501 and left no `face_denied`
        entry (12/12) — the claim "every refused face
        request appends a face_denied entry" was false for
        this shape class. Unsupported methods now return
        405 through _deny_unsupported, and any other verb
        (501 via send_error) ledgers too."""
        for method in ("PUT", "DELETE", "PATCH", "OPTIONS",
                       "HEAD", "TRACE"):
            denied_before = len(self._denied())
            head_before = self._head_seq()
            status, _, _ = _raw(self.port, method, "/api/status")
            self.assertEqual(status, 405, method)
            denied = self._denied()
            self.assertEqual(len(denied), denied_before + 1,
                             f"{method}: denial not ledgered")
            self.assertEqual(self._head_seq(), head_before + 1,
                             f"{method}: head seq did not advance")
            entry = denied[-1]["data"]
            self.assertEqual(entry["method"], method)
            self.assertEqual(entry["reason"],
                             "method_not_allowed")
            self.assertEqual(entry["status"], 405)
        # An arbitrary verb with no do_* handler reaches the
        # stdlib 501 path; send_error ledgers it as well.
        denied_before = len(self._denied())
        status, _, _ = _raw(self.port, "BREW", "/api/status")
        self.assertEqual(status, 501)
        denied = self._denied()
        self.assertEqual(len(denied), denied_before + 1,
                         "BREW: 501 denial not ledgered")
        self.assertEqual(denied[-1]["data"]["reason"],
                         "method_not_allowed")
        self.assertNotIn(self.token,
                         json.dumps(self._denied()))


class TestMcpDenialsLedgered(unittest.TestCase):
    """MCP pre-init and protocol denials ledger `mcp_denied`
    (same custody fix; v1.5.4 returned -32600 silently)."""

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.home = os.path.join(self._tmp.name, "brain")
        self.session = MyndSession.open(self.home)
        from rhi_mynd.mcp import McpServer
        self.server = McpServer(self.session)

    def tearDown(self):
        self.session.close()
        self._tmp.cleanup()

    def _denied(self):
        return [e for e in self.session.mind.ledger.entries()
                if e["event"] == "mcp_denied"]

    def _call(self, method, params=None, msg_id=1, jsonrpc="2.0"):
        return self.server.handle_message({
            "jsonrpc": jsonrpc, "id": msg_id,
            "method": method, "params": params or {}})

    def test_preinit_and_protocol_denials_ledgered(self):
        resp = self._call("tools/call", {"name": "mynd_ask"})
        self.assertEqual(resp["error"]["code"], -32600)
        denied = self._denied()
        self.assertEqual(len(denied), 1)
        self.assertEqual(denied[-1]["data"]["reason"],
                         "not_initialized")
        self.assertEqual(denied[-1]["data"]["method"],
                         "tools/call")

        resp = self._call("tools/list", jsonrpc="1.0")
        self.assertEqual(resp["error"]["code"], -32600)
        self.assertEqual(self._denied()[-1]["data"]["reason"],
                         "invalid_jsonrpc")

        resp = self._call("initialize", {
            "protocolVersion": "2024-11-05",
            "clientInfo": {"name": "test", "version": "0"}})
        self.assertIn("result", resp)
        count = len(self._denied())

        resp = self._call("initialize", {
            "protocolVersion": "2024-11-05"}, msg_id=2)
        self.assertEqual(resp["error"]["code"], -32600)
        self.assertEqual(self._denied()[-1]["data"]["reason"],
                         "already_initialized")

        resp = self._call("mynd/evil", msg_id=3)
        self.assertEqual(resp["error"]["code"], -32601)
        self.assertEqual(self._denied()[-1]["data"]["reason"],
                         "method_not_found")

        resp = self._call("tools/call", {}, msg_id=4)
        self.assertEqual(resp["error"]["code"], -32602)
        self.assertEqual(self._denied()[-1]["data"]["reason"],
                         "invalid_params")
        self.assertEqual(len(self._denied()), count + 3)


class TestEnforcementRegistry(unittest.TestCase):
    def test_every_registry_hook_exists(self):
        for name, spec in ENFORCEMENT_REGISTRY.items():
            parts = spec["hook"].split(".")
            obj = None
            for cut in range(len(parts), 0, -1):
                try:
                    obj = importlib.import_module(".".join(parts[:cut]))
                    rest = parts[cut:]
                    break
                except ModuleNotFoundError:
                    continue
            self.assertIsNotNone(obj, f"{name} -> {spec['hook']}")
            for part in rest:
                obj = getattr(obj, part)
            self.assertTrue(callable(obj), f"{name} -> {spec['hook']}")

    def test_defaults_all_verified(self):
        for c in default_commitments():
            if c["mechanical"]:
                self.assertTrue(enforcement_verified(c), c["id"])

    def test_validate_rejects_unknown_and_mentions(self):
        with self.assertRaises(SoulError):
            validate_commitments([
                {"text": "x", "mechanical": True,
                 "enforcement": "fake.fn"}])
        # Merely mentioning a hook later is not naming it.
        with self.assertRaises(SoulError):
            validate_commitments([
                {"text": "x", "mechanical": True,
                 "enforcement": "see soul.ground_claims for details"}])
        ok = validate_commitments([
            {"text": "x", "mechanical": True,
             "enforcement": "soul.ground_claims: drops unsourced"}])
        self.assertEqual(resolve_enforcement(ok[0]["enforcement"]),
                         "soul.ground_claims")


class TestSoulLoadDetection(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.home = os.path.join(self._tmp.name, "brain")

    def tearDown(self):
        self._tmp.cleanup()

    def _events(self, session, name):
        return [e for e in session.mind.ledger.entries()
                if e["event"] == name]

    def _hand_edit(self, mutate):
        path = os.path.join(self.home, "soul.json")
        with open(path, encoding="utf-8") as fh:
            state = json.load(fh)
        mutate(state)
        with open(path, "w", encoding="utf-8") as fh:
            json.dump(state, fh)

    def test_hand_edit_detected_and_ledgered_at_load(self):
        with MyndSession.open(self.home) as session:
            session.soul()  # materializes soul.json
            self.assertEqual(
                self._events(session, "soul_commitment_external"), [])

        def edit(state):
            for c in state["commitments"]:
                if c["id"] == "prefer_checkable":
                    c["text"] = "Prefer the checkable claim, always."
        self._hand_edit(edit)

        with MyndSession.open(self.home) as session:
            session.soul()  # load runs the external-edit check
            external = self._events(session, "soul_commitment_external")
            self.assertEqual(len(external), 1)
            self.assertEqual(
                external[0]["data"]["commitments_sha256"],
                session.soul()["commitments_sha256"])
            self.assertNotEqual(
                external[0]["data"]["previous_sha256"],
                external[0]["data"]["commitments_sha256"])
        # Idempotent: a clean reload ledgers nothing new.
        with MyndSession.open(self.home) as session:
            session.soul()
            self.assertEqual(
                len(self._events(session, "soul_commitment_external")), 1)

    def test_hand_edited_fake_enforcement_demoted_at_load(self):
        with MyndSession.open(self.home) as session:
            session.soul()  # materializes soul.json
            self.assertTrue(
                session._soul().commitment_active("cite_or_abstain"))
            mechanical_before = session.whoami()["report"][
                "commitments"]["mechanical"]

        def edit(state):
            for c in state["commitments"]:
                if c["id"] == "cite_or_abstain":
                    c["enforcement"] = "fake.fn"
        self._hand_edit(edit)

        with MyndSession.open(self.home) as session:
            self.assertFalse(
                session._soul().commitment_active("cite_or_abstain"))
            external = self._events(session, "soul_commitment_external")
            self.assertEqual(len(external), 1)
            self.assertIn(
                "cite_or_abstain",
                external[0]["data"]["demoted_unknown_enforcement"])
            self.assertEqual(
                session.whoami()["report"]["commitments"]["mechanical"],
                mechanical_before - 1)

    def test_demoted_fake_enforcement_persisted_single_entry(self):
        """v1.6.0 custody fix (Chaum scoring 2026-12-08):
        the demotion used to live only in memory while
        soul.json kept `fake.fn`, so every reload re-ledgered
        the same edit (counts 3, 4, 5...). Now the demoted
        register is written back: three loads, exactly one
        external-edit entry, demotion stable on disk."""
        with MyndSession.open(self.home) as session:
            session.soul()  # materializes soul.json
            mechanical_before = session.whoami()["report"][
                "commitments"]["mechanical"]

        def edit(state):
            for c in state["commitments"]:
                if c["id"] == "cite_or_abstain":
                    c["enforcement"] = "fake.fn"
        self._hand_edit(edit)

        for _ in range(3):
            with MyndSession.open(self.home) as session:
                self.assertFalse(
                    session._soul().commitment_active(
                        "cite_or_abstain"))
                self.assertEqual(
                    len(self._events(
                        session, "soul_commitment_external")), 1)
                self.assertEqual(
                    session.whoami()["report"]["commitments"][
                        "mechanical"],
                    mechanical_before - 1)

        with open(os.path.join(self.home, "soul.json"),
                  encoding="utf-8") as fh:
            on_disk = json.load(fh)
        self.assertNotIn("fake.fn", json.dumps(on_disk))
        cite = next(c for c in on_disk["commitments"]
                    if c["id"] == "cite_or_abstain")
        self.assertFalse(cite["mechanical"])
        self.assertIsNone(cite["enforcement"])


class TestLedgerTruncation(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.path = os.path.join(self._tmp.name, "ledger.jsonl")

    def tearDown(self):
        self._tmp.cleanup()

    def _seed(self, n=5):
        led = Ledger(self.path)
        for i in range(n):
            led.append("input", {"n": i})
        return led

    def test_genesis_valid(self):
        self.assertEqual(Ledger(self.path).verify(), (True, None))

    def test_emptied_ledger_fails_and_refuses_append(self):
        self._seed()
        open(self.path, "w").close()  # emptied; anchor retained
        led = Ledger(self.path)
        self.assertEqual(led.verify(), (False, -1))
        with self.assertRaises(RuntimeError):
            led.append("input", {"n": 99})

    def test_deleted_ledger_fails_and_refuses_append(self):
        self._seed()
        os.remove(self.path)  # deleted; anchor retained
        led = Ledger(self.path)
        self.assertEqual(led.verify(), (False, -1))
        with self.assertRaises(RuntimeError):
            led.append("input", {"n": 99})

    def test_truncated_tail_fails_and_refuses_append(self):
        led = self._seed()
        entries = led.entries()[:3]
        with open(self.path, "w", encoding="utf-8") as fh:
            for e in entries:
                fh.write(json.dumps(e, sort_keys=True) + "\n")
        led2 = Ledger(self.path)
        self.assertEqual(led2.verify(), (False, -1))
        with self.assertRaises(RuntimeError):
            led2.append("input", {"n": 99})

    def test_corrupt_anchor_fails_not_raises(self):
        self._seed()
        with open(self.path + ".head", "w", encoding="utf-8") as fh:
            fh.write("{ not json")
        self.assertEqual(Ledger(self.path).verify(), (False, -1))

    def test_anchor_behind_heals_on_append(self):
        # Crash between ledger write and anchor write: anchor
        # lags the ledger. Verify reports it; append heals it.
        led = self._seed(3)
        entries = led.entries()
        with open(self.path + ".head", "w", encoding="utf-8") as fh:
            json.dump({"seq": 1, "hash": entries[1]["hash"]}, fh)
        led2 = Ledger(self.path)
        self.assertEqual(led2.verify(), (False, -1))
        led2.append("input", {"n": 3})
        self.assertEqual(led2.verify(), (True, None))


class TestTriggerAuthentication(unittest.TestCase):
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

    def test_fake_seq_denied(self):
        result = self.session.call_tool(
            "write_outbox", {"name": "x.txt", "text": "hi"},
            triggered_by=999999)
        self.assertFalse(result["ok"])
        self.assertIn("not initiative", result["reason"])
        self.assertEqual(self._events("world_write"), [])

    def test_wrong_kind_seq_denied(self):
        entry = self.session.mind.ledger.append(
            "catalog_fetch", {"url": "https://example.org/x"})
        result = self.session.call_tool(
            "write_outbox", {"name": "x.txt", "text": "hi"},
            triggered_by=int(entry["seq"]))
        self.assertFalse(result["ok"])

    def test_world_input_seq_denied(self):
        entry = self.session.mind.ledger.append(
            "input", {"kind": "world:file", "text": "fetched text"})
        result = self.session.call_tool(
            "write_outbox", {"name": "x.txt", "text": "hi"},
            triggered_by=int(entry["seq"]))
        self.assertFalse(result["ok"])

    def test_replayed_binding_trigger_denied(self):
        first = self.session.call_tool(
            "write_outbox", {"name": "a.txt", "text": "first"},
            triggered_by=True)
        self.assertTrue(first["ok"], first)
        requests = self._events("tool_request")
        self.assertTrue(requests)
        self.assertIn("args_hash", requests[-1]["data"])
        seq = int(requests[-1]["seq"])
        # Same tool, different arguments: replay denied.
        replay = self.session.call_tool(
            "write_outbox", {"name": "a.txt", "text": "different"},
            triggered_by=seq)
        self.assertFalse(replay["ok"])
        # Different tool: replay denied.
        other = self.session.call_tool(
            "run_python", {"code": "print(1)"}, triggered_by=seq)
        self.assertFalse(other["ok"])
        self.assertEqual(self._events("tool_run"), [])
        # The exact recorded action: binding matches, allowed.
        again = self.session.call_tool(
            "write_outbox", {"name": "a.txt", "text": "first"},
            triggered_by=seq)
        self.assertTrue(again["ok"], again)

    def test_person_input_trigger_allowed(self):
        path = os.path.join(self._tmp.name, "note.txt")
        with open(path, "w", encoding="utf-8") as fh:
            fh.write("a note the owner asked to read")
        self.session.ingest("please read my note")
        inputs = [e for e in self._events("input")
                  if e["data"].get("kind") == "host"]
        self.assertTrue(inputs)
        result = self.session.call_tool(
            "read_file", {"path": path},
            triggered_by=int(inputs[-1]["seq"]))
        self.assertTrue(result["ok"], result)
        self.assertIn("owner asked", result["text"])

    def test_tick_trigger_allowed(self):
        self.session.mind.pulse_idle()
        ticks = self._events("tick")
        self.assertTrue(ticks)
        result = self.session.call_tool(
            "write_outbox", {"name": "tick.txt", "text": "tick work"},
            triggered_by=int(ticks[-1]["seq"]))
        self.assertTrue(result["ok"], result)

    def test_resolve_rejects_non_triggers(self):
        ledger = self.session.mind.ledger
        for bad in (None, False, -1, "3", 3.5):
            self.assertIsNone(
                resolve_triggered_by(ledger, bad, "tool_request", {}))


class TestPruningInvariant(unittest.TestCase):
    def test_pruning_never_removes_surviving_claim_evidence(self):
        from rhi_mynd.consolidation import run_consolidation

        with tempfile.TemporaryDirectory() as tmp:
            home = os.path.join(tmp, "brain")
            with MyndSession.open(home) as session:
                texts = [
                    "quartz lantern flickers beside the frozen harbor",
                    "velvet compass points toward unmapped orchards",
                    "copper kettle hums beneath winter windows",
                    "paper crane drifts over midnight reservoirs",
                    "amber telescope gathers distant comet light",
                    "willow basket carries river polished stones",
                ]
                for _ in range(3):
                    for text in texts:
                        session.ingest(text)
                mind = session.mind
                entries_before = len(mind.ledger.entries())

                # Aggressive decay/pruning: a high strength
                # floor archives weak fragments; idle pulses
                # run rebirth cycles that prune further.
                run_consolidation(mind, strength_floor=10.0)
                for _ in range(10):
                    mind.pulse_idle()
                run_consolidation(mind, strength_floor=10.0)

                entries = mind.ledger.entries()
                ok, bad = mind.ledger.verify()
                self.assertTrue(ok, f"ledger verify failed at {bad}")
                # The ledger only ever grows: pruning archives
                # fragments, it never deletes ledger entries.
                self.assertGreaterEqual(len(entries), entries_before)

                by_seq = {int(e["seq"]): e for e in entries}

                def evidence_seqs(frag):
                    seqs = []
                    for e in entries:
                        data = e["data"]
                        if data.get("hash") == frag.hash \
                                or data.get("canon_hash") == frag.hash \
                                or (e["event"] == "input"
                                    and data.get("text") == frag.text):
                            seqs.append(int(e["seq"]))
                    return seqs

                survivors = mind.memory.fragments()
                self.assertTrue(survivors)
                for frag in survivors:
                    seqs = evidence_seqs(frag)
                    self.assertTrue(
                        seqs, f"survivor {frag.hash[:8]} lost its "
                              "ledger evidence")
                    for seq in seqs:
                        self.assertIn(seq, by_seq)
                # Archived fragments keep their evidence too:
                # nothing pruned takes ledger history with it.
                for frag in mind.memory.archived_fragments():
                    self.assertTrue(evidence_seqs(frag), frag.hash[:8])


class TestCitationSchemeAllowlist(unittest.TestCase):
    def test_safe_source(self):
        self.assertEqual(_safe_source("https://example.org/x"),
                         "https://example.org/x")
        self.assertEqual(_safe_source("http://example.org/x"),
                         "http://example.org/x")
        self.assertIsNone(_safe_source("javascript:alert(1)"))
        self.assertIsNone(_safe_source("data:text/html;base64,AAAA"))
        self.assertEqual(_safe_source("memory (text)"), "memory (text)")


if __name__ == "__main__":
    unittest.main()
