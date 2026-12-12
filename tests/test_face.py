"""Face tests (v1.0.0 section 3): endpoints, grounding, tokens,
offline page, size caps, catalog management round-trip.

The catalog module is built in parallel with the face, so the
catalog round-trip runs two ways: against a stub session that
implements the session catalog interface (always runs — this
pins the face's contract), and against a real MyndSession when
the catalog methods are present (skipped gracefully otherwise,
while still asserting the endpoints exist and refuse cleanly).
"""

import json
import os
import tempfile
import unittest
import urllib.error
import urllib.request
from unittest import mock

from rhi_mynd.api import MyndSession
from rhi_mynd.face import (DENIAL_LEDGER_GLOBAL_CAP,
                           DENIAL_LEDGER_MAX_KEYS,
                           DENIAL_LEDGER_PER_KEY_CAP,
                           DENIAL_LEDGER_WINDOW_S, MAX_BODY_BYTES,
                           FaceServer, authorized, host_allowed,
                           render_page)


# v1.5.4: mutating routes require the face token on loopback
# too. The harness attaches the current server's token like
# the page's JS does; auth=False exercises the unauthenticated
# path explicitly.
_FACE_TOKEN = None


def _request(url, method="GET", payload=None, headers=None, raw=None,
             auth=True):
    data = raw
    if payload is not None:
        data = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(url, data=data, method=method)
    if data is not None:
        req.add_header("Content-Type", "application/json")
    hdrs = dict(headers or {})
    if auth and _FACE_TOKEN and "X-Mynd-Token" not in hdrs:
        hdrs["X-Mynd-Token"] = _FACE_TOKEN
    for key, value in hdrs.items():
        req.add_header(key, value)
    try:
        with urllib.request.urlopen(req, timeout=10) as resp:
            body = resp.read()
            return resp.status, body
    except urllib.error.HTTPError as exc:
        return exc.code, exc.read()


def _json(url, **kwargs):
    status, body = _request(url, **kwargs)
    return status, json.loads(body.decode("utf-8"))


class FaceTestBase(unittest.TestCase):
    def setUp(self):
        global _FACE_TOKEN
        self._tmp = tempfile.TemporaryDirectory()
        self.home = os.path.join(self._tmp.name, "brain")
        self.session = MyndSession.open(self.home)
        self.server = self.session.face_server(port=0)
        _FACE_TOKEN = self.server.token
        self.base = self.server.url.rstrip("/")

    def tearDown(self):
        global _FACE_TOKEN
        _FACE_TOKEN = None
        self.server.shutdown()
        self.session.close()
        self._tmp.cleanup()


class TestEndpoints(FaceTestBase):
    def test_status_shape(self):
        status, data = _json(self.base + "/api/status")
        self.assertEqual(status, 200)
        for key in ("fragments", "canons", "pulses", "rebirths",
                    "ledger_head", "ledger_entries", "evidence",
                    "catalog", "face"):
            self.assertIn(key, data)
        self.assertFalse(data["face"]["lan"])
        # v1.5.4: a token is always generated (mutations need it
        # on loopback too).
        self.assertTrue(data["face"]["token_required"])

    def test_whoami_grounded_in_records(self):
        self.session.ingest("Patterns repeat in tides and seasons.")
        status, data = _json(self.base + "/api/whoami")
        self.assertEqual(status, 200)
        self.assertTrue(data["name"])
        self.assertIn("line", data)
        self.assertIn("avatar", data)
        self.assertIn("glyph", data["avatar"])
        # Grounded: reported counts match the ledger/memory record.
        # Pulses use the soul definition: non-loop inputs + ticks.
        entries = self.session.mind.ledger.entries()
        expected_pulses = sum(
            1 for e in entries
            if e["event"] == "tick"
            or (e["event"] == "input"
                and not str(e["data"].get("kind", "")).startswith("loop:")))
        self.assertEqual(data["pulses"], expected_pulses)
        self.assertEqual(data["ledger_entries"], len(entries))
        self.assertEqual(data["canons"], len(self.session.mind.canons()))
        self.assertEqual(data["instance_id"],
                         self.session.lineage()["instance_id"])
        self.assertEqual(data["avatar_image"], "/avatar.png")
        self.assertEqual(
            data["avatar_alt"],
            "RHI Mynd — a brain built link by link from a chain")

    def test_canons_goals_ledger_head(self):
        self.session.ingest("A system that cannot reset will jam.")
        status, data = _json(self.base + "/api/canons")
        self.assertEqual(status, 200)
        self.assertIsInstance(data["canons"], list)
        status, data = _json(self.base + "/api/goals")
        self.assertEqual(status, 200)
        self.assertIn("soar_goals", data)
        self.assertIn("research_goals", data)
        status, data = _json(self.base + "/api/ledger/head")
        self.assertEqual(status, 200)
        self.assertEqual(data["head"]["seq"] + 1, data["entries"])
        self.assertEqual(data["head"]["hash"],
                         self.session.mind.ledger.head()["hash"])

    def test_page_and_pwa_assets(self):
        status, body = _request(self.base + "/")
        self.assertEqual(status, 200)
        text = body.decode("utf-8")
        self.assertIn("Talk to Mynd", text)
        self.assertIn("Card catalog", text)
        status, data = _json(self.base + "/manifest.webmanifest")
        self.assertEqual(status, 200)
        self.assertEqual(data["short_name"], "Mynd")
        status, body = _request(self.base + "/sw.js")
        self.assertEqual(status, 200)
        self.assertIn("mynd-face-shell", body.decode("utf-8"))
        status, body = _request(self.base + "/icon.svg")
        self.assertEqual(status, 200)
        self.assertIn("<svg", body.decode("utf-8"))

    def test_avatar_png_served_and_wired(self):
        from rhi_mynd.face import avatar_png_bytes

        status, body = _request(self.base + "/avatar.png")
        self.assertEqual(status, 200)
        self.assertTrue(body.startswith(b"\x89PNG\r\n\x1a\n"))
        self.assertEqual(body, avatar_png_bytes())
        # Matches B's chosen asset byte-for-byte when present.
        asset = os.path.join(os.path.dirname(__file__), "..",
                             "assets", "avatar-256.png")
        if os.path.isfile(asset):
            with open(asset, "rb") as fh:
                self.assertEqual(body, fh.read())
        # Header image + alt text + glyph badge on the page.
        page = render_page()
        self.assertIn('src="/avatar.png"', page)
        self.assertIn(
            'alt="RHI Mynd — a brain built link by link from a chain"',
            page)
        self.assertIn('id="avatar-glyph"', page)
        # PWA manifest icon is the chain brain.
        status, data = _json(self.base + "/manifest.webmanifest")
        self.assertEqual(status, 200)
        icons = {(i["src"], i["type"]) for i in data["icons"]}
        self.assertIn(("/avatar.png", "image/png"), icons)

    def test_page_has_no_external_references(self):
        page = render_page()
        self.assertNotIn("http://", page)
        self.assertNotIn("https://", page)
        status, body = _request(self.base + "/")
        self.assertEqual(status, 200)
        self.assertNotIn(b"http://", body)
        self.assertNotIn(b"https://", body)

    def test_unknown_endpoint_404(self):
        status, data = _json(self.base + "/api/nope")
        self.assertEqual(status, 404)
        self.assertFalse(data["ok"])


class TestChatGrounding(FaceTestBase):
    def test_known_fact_answers_with_citation(self):
        self.session.ingest(
            "The deploy is scheduled for Friday morning at nine.")
        status, data = _json(self.base + "/api/chat", method="POST",
                             payload={"question": "when is the deploy?"})
        self.assertEqual(status, 200)
        self.assertFalse(data["abstained"])
        self.assertIn("Friday", data["answer"])
        self.assertTrue(data["claims"])
        claim = data["claims"][0]
        self.assertIn("Friday", claim["text"])
        self.assertTrue(claim["source"])
        self.assertEqual(claim["tier"], "memory")
        self.assertIn("count", claim["corroboration"])
        self.assertTrue(data["uncertainty"])
        # The question is part of the record.
        events = [e for e in self.session.mind.ledger.entries()
                  if e["event"] == "host_query"]
        self.assertTrue(any(
            e["data"]["query"] == "when is the deploy?" for e in events))

    def test_unknown_abstains_and_queues_research(self):
        self.session.ingest("Patterns repeat in tides and seasons.")
        status, data = _json(
            self.base + "/api/chat", method="POST",
            payload={"question": "what is the capital of Zorblaxia?"})
        self.assertEqual(status, 200)
        self.assertTrue(data["abstained"])
        self.assertEqual(data["claims"], [])
        self.assertIsNotNone(data["research_goal_id"])
        goals = [e for e in self.session.mind.ledger.entries()
                 if e["event"] == "research_goal"]
        self.assertTrue(goals)

    def test_no_fabrication_on_control_set(self):
        self.session.ingest("Water is made of hydrogen and oxygen.")
        controls = [
            "who won the Zorblaxian chess championship in 1974?",
            "what is the melting point of unobtainium?",
            "how many moons does planet Xylophone have?",
        ]
        fabricated = 0
        for question in controls:
            status, data = _json(self.base + "/api/chat", method="POST",
                                 payload={"question": question})
            self.assertEqual(status, 200)
            if not data["abstained"]:
                # A non-abstention must be fully cited.
                if not data["claims"] or not all(
                        c["source"] for c in data["claims"]):
                    fabricated += 1
        self.assertEqual(fabricated, 0)

    def test_chat_validation(self):
        status, data = _json(self.base + "/api/chat", method="POST",
                             payload={"question": "  "})
        self.assertEqual(status, 400)
        status, data = _json(self.base + "/api/chat", method="POST",
                             payload={"question": "x" * 5000})
        self.assertEqual(status, 400)
        status, body = _request(self.base + "/api/chat", method="POST",
                                raw=b"not json")
        self.assertEqual(status, 400)


class TestTokenAndCaps(FaceTestBase):
    def test_loopback_get_needs_no_token_but_post_does(self):
        # v1.5.4: reads stay loopback-readable; mutations
        # require the token everywhere.
        status, _ = _json(self.base + "/api/status", auth=False)
        self.assertEqual(status, 200)
        status, _ = _json(self.base + "/api/chat", method="POST",
                          payload={"question": "hello?"}, auth=False)
        self.assertEqual(status, 401)

    def test_authorized_predicate(self):
        class Headers(dict):
            def get(self, key, default=None):
                return super().get(key, default)

        # No token configured: open (library/direct use only;
        # FaceServer always configures one).
        self.assertTrue(authorized(None, "192.168.1.50", Headers(), {}))
        # GET from loopback: readable without the token.
        self.assertTrue(authorized("sekrit", "127.0.0.1", Headers(), {}))
        self.assertTrue(authorized("sekrit", "::1", Headers(), {}))
        # POST from loopback without the token: refused.
        self.assertFalse(authorized("sekrit", "127.0.0.1", Headers(), {},
                                    method="POST"))
        # POST from loopback with header token: allowed.
        self.assertTrue(authorized(
            "sekrit", "127.0.0.1",
            Headers({"X-Mynd-Token": "sekrit"}), {}, method="POST"))
        # Cookie token authorizes POSTs too.
        self.assertTrue(authorized(
            "sekrit", "192.168.1.50",
            Headers({"Cookie": "mynd_token=sekrit"}), {},
            method="POST"))
        # Non-loopback GET without token: refused.
        self.assertFalse(authorized("sekrit", "192.168.1.50", Headers(), {}))
        # Non-loopback with header token: allowed.
        self.assertTrue(authorized(
            "sekrit", "192.168.1.50",
            Headers({"X-Mynd-Token": "sekrit"}), {}))
        # Non-loopback with wrong token: refused.
        self.assertFalse(authorized(
            "sekrit", "192.168.1.50",
            Headers({"X-Mynd-Token": "wrong"}), {}))
        # Query-string tokens never authorize API calls.
        self.assertFalse(authorized(
            "sekrit", "192.168.1.50", Headers(), {"token": ["sekrit"]}))
        self.assertFalse(authorized(
            "sekrit", "127.0.0.1", Headers(), {"token": ["sekrit"]},
            method="POST"))

    def test_lan_mode_generates_token_and_loopback_still_works(self):
        server = FaceServer(self.session, port=0, lan=True)
        server.start()
        try:
            self.assertTrue(server.token)
            base = server.url.rstrip("/")
            status, data = _json(base + "/api/status", auth=False)
            self.assertEqual(status, 200)  # loopback read
            self.assertTrue(data["face"]["token_required"])
            status, _ = _json(base + "/api/status",
                              headers={"X-Mynd-Token": server.token})
            self.assertEqual(status, 200)
            # LAN mutations require the token even from loopback.
            status, _ = _json(base + "/api/chat", method="POST",
                              payload={"question": "hello?"},
                              auth=False)
            self.assertEqual(status, 401)
            status, _ = _json(base + "/api/chat", method="POST",
                              payload={"question": "hello?"},
                              headers={"X-Mynd-Token": server.token})
            self.assertEqual(status, 200)
        finally:
            server.shutdown()

    def test_lan_urls_use_lan_host_not_loopback(self):
        # Firing: detected LAN address is what other devices
        # are told to open, and that Host passes the allowlist.
        with mock.patch("rhi_mynd.face._lan_addresses",
                        return_value=["192.168.1.50"]):
            server = FaceServer(self.session, port=0, lan=True)
            server.start()
            try:
                self.assertEqual(
                    server.lan_urls,
                    [f"http://192.168.1.50:{server.bound_port}/"])
                self.assertTrue(host_allowed(
                    server, f"192.168.1.50:{server.bound_port}"))
                # Loopback url (local auto-open) unchanged.
                self.assertTrue(
                    server.url.startswith("http://127.0.0.1:"))
            finally:
                server.shutdown()

    def test_lan_urls_empty_when_undetected_or_not_lan(self):
        # Non-firing: no detected address -> no LAN URL is
        # invented (CLI falls back honestly); loopback mode
        # never advertises LAN URLs.
        with mock.patch("rhi_mynd.face._lan_addresses",
                        return_value=[]):
            server = FaceServer(self.session, port=0, lan=True)
            try:
                self.assertEqual(server.lan_urls, [])
            finally:
                server.shutdown()
        self.assertEqual(self.server.lan_urls, [])
        self.assertTrue(
            self.server.url.startswith("http://127.0.0.1:"))

    def test_size_cap_rejected(self):
        big = b'{"question": "' + b"x" * MAX_BODY_BYTES + b'"}'
        status, body = _request(self.base + "/api/chat", method="POST",
                                raw=big)
        self.assertEqual(status, 413)


class StubCatalogSession:
    """A session stand-in implementing the catalog interface the
    face feature-detects, over a real MyndSession for everything
    else. Pins the face<->catalog contract while catalog.py is
    built in parallel."""

    def __init__(self, real):
        self._real = real
        self.sources = [
            {"id": "wikipedia", "name": "Wikipedia", "seed": True,
             "domains": ["reference"], "trust_tier": "reference",
             "publisher_type": "community", "enabled": True},
        ]
        self._enabled = True

    def __getattr__(self, name):
        return getattr(self._real, name)

    def catalog_status(self):
        return {"enabled": self._enabled,
                "entries": len(self.sources),
                "enabled_entries": sum(1 for s in self.sources if s["enabled"]),
                "sources": [dict(s) for s in self.sources]}

    def catalog_list(self):
        return [{"id": s["id"], "name": s["name"], "tier": s["trust_tier"],
                 "enabled": s["enabled"],
                 "origin": "seed" if s.get("seed") else "owner",
                 "publisher_type": s["publisher_type"],
                 "category": s.get("category", "reference"),
                 "host": "example.org"}
                for s in self.sources]

    def catalog_add(self, entry):
        # Pin the face<->catalog contract: the face must send a
        # schema-complete entry, not just the form's plain fields.
        for key in ("id", "name", "homepage", "url_template", "terms_note",
                    "category", "trust_tier", "publisher_type",
                    "response_format", "domains", "keywords", "extraction"):
            if key not in entry:
                return {"ok": False, "errors": [f"{key}: required"]}
        entry = dict(entry)
        entry["enabled"] = True
        entry["seed"] = False
        self.sources.append(entry)
        return {"ok": True, "id": entry["id"]}

    def catalog_remove(self, source_id):
        for source in self.sources:
            if source["id"] == source_id:
                if source.get("seed"):
                    source["enabled"] = False  # seed: disable override
                    return {"ok": True, "effect": "disabled_override"}
                self.sources.remove(source)
                return {"ok": True, "effect": "removed"}
        return {"ok": False, "error": f"unknown source: {source_id}"}

    def catalog_set_enabled(self, source_id, enabled):
        for source in self.sources:
            if source["id"] == source_id:
                source["enabled"] = bool(enabled)
                return {"ok": True}
        return {"ok": False, "error": f"unknown source: {source_id}"}


class TestCatalogManagement(unittest.TestCase):
    def setUp(self):
        global _FACE_TOKEN
        self._tmp = tempfile.TemporaryDirectory()
        self.home = os.path.join(self._tmp.name, "brain")
        self.real = MyndSession.open(self.home)
        self.stub = StubCatalogSession(self.real)
        self.server = FaceServer(self.stub, port=0).start()
        _FACE_TOKEN = self.server.token
        self.base = self.server.url.rstrip("/")

    def tearDown(self):
        global _FACE_TOKEN
        _FACE_TOKEN = None
        self.server.shutdown()
        self.real.close()
        self._tmp.cleanup()

    def test_add_enable_remove_round_trip(self):
        status, data = _json(self.base + "/api/catalog")
        self.assertEqual(status, 200)
        self.assertTrue(data["available"])
        self.assertEqual([s["id"] for s in data["sources"]], ["wikipedia"])

        status, data = _json(self.base + "/api/catalog/add", method="POST",
                             payload={
                                 "name": "Example Archive",
                                 "url_template": "https://example.org/search?q={query}",
                                 "domains": "history, science",
                                 "trust_tier": "scholarly",
                                 "publisher_type": "independent",
                             })
        self.assertEqual(status, 200)
        self.assertTrue(data["ok"])
        # The face built a schema-complete entry from plain fields.
        self.assertEqual(data["added"]["id"], "example-archive")
        self.assertEqual(data["added"]["domains"], ["history", "science"])
        self.assertIn("extraction", data["added"])

        status, data = _json(self.base + "/api/catalog")
        ids = [s["id"] for s in data["sources"]]
        self.assertIn("example-archive", ids)
        added = next(s for s in data["sources"] if s["id"] == "example-archive")
        self.assertEqual(added["trust_tier"], "scholarly")
        self.assertTrue(added["enabled"])

        status, data = _json(self.base + "/api/catalog/enabled",
                             method="POST",
                             payload={"id": "example-archive",
                                      "enabled": False})
        self.assertEqual(status, 200)
        status, data = _json(self.base + "/api/catalog")
        added = next(s for s in data["sources"] if s["id"] == "example-archive")
        self.assertFalse(added["enabled"])

        status, data = _json(self.base + "/api/catalog/remove",
                             method="POST",
                             payload={"id": "example-archive"})
        self.assertEqual(status, 200)
        status, data = _json(self.base + "/api/catalog")
        self.assertNotIn("example-archive",
                         [s["id"] for s in data["sources"]])

    def test_seed_remove_is_disable_override_and_restorable(self):
        status, data = _json(self.base + "/api/catalog/remove",
                             method="POST", payload={"id": "wikipedia"})
        self.assertEqual(status, 200)
        status, data = _json(self.base + "/api/catalog")
        wiki = next(s for s in data["sources"] if s["id"] == "wikipedia")
        self.assertFalse(wiki["enabled"])  # still listed, disabled
        status, data = _json(self.base + "/api/catalog/enabled",
                             method="POST",
                             payload={"id": "wikipedia", "enabled": True})
        self.assertEqual(status, 200)
        status, data = _json(self.base + "/api/catalog")
        wiki = next(s for s in data["sources"] if s["id"] == "wikipedia")
        self.assertTrue(wiki["enabled"])

    def test_add_validation_errors_surface(self):
        status, data = _json(self.base + "/api/catalog/add", method="POST",
                             payload={"name": "", "trust_tier": "bogus"})
        self.assertEqual(status, 400)
        self.assertIn("name is required", data["error"])
        self.assertIn("trust_tier", data["error"])
        status, data = _json(self.base + "/api/catalog/remove",
                             method="POST", payload={})
        self.assertEqual(status, 400)
        status, data = _json(self.base + "/api/catalog/remove",
                             method="POST", payload={"id": "nope"})
        self.assertEqual(status, 400)
        self.assertIn("unknown source", data["error"])


class TestCatalogAbsent(FaceTestBase):
    """With a real session: endpoints exist and behave — either
    the catalog is present (full round-trip) or they refuse
    cleanly with catalog_unavailable."""

    def test_catalog_endpoints_exist(self):
        status, data = _json(self.base + "/api/catalog")
        self.assertEqual(status, 200)
        self.assertIn("available", data)
        self.assertIn("sources", data)
        self.assertIn("activity", data)
        if not data["available"]:
            status, data = _json(self.base + "/api/catalog/add",
                                 method="POST",
                                 payload={
                                     "name": "X",
                                     "url_template": "https://x.example/{query}",
                                     "domains": ["science"],
                                     "trust_tier": "reference",
                                     "publisher_type": "independent",
                                 })
            self.assertEqual(status, 501)
            self.assertIn("not present", data["error"])
            self.skipTest("catalog module not in this tree yet; "
                          "round-trip covered by stub-session tests")

    def test_real_catalog_round_trip(self):
        if not callable(getattr(self.session, "catalog_add", None)):
            self.skipTest("catalog module not in this tree yet")
        status, data = _json(self.base + "/api/catalog/add", method="POST",
                             payload={
                                 "name": "Face Test Source",
                                 "url_template": "https://example.org/{query}",
                                 "domains": ["science"],
                                 "trust_tier": "reference",
                                 "publisher_type": "independent",
                             })
        self.assertEqual(status, 200)
        status, data = _json(self.base + "/api/catalog")
        self.assertTrue(any(
            s.get("name") == "Face Test Source" for s in data["sources"]))


class TestSoulEditing(FaceTestBase):
    """Soul panel endpoints: owner edits the self-model through
    the session's ledgered soul paths; validation refusals come
    back as {ok: false, error}."""

    def _ledger_events(self, event):
        return [e for e in self.session.mind.ledger.entries()
                if e["event"] == event]

    def test_soul_shape(self):
        status, data = _json(self.base + "/api/soul")
        self.assertEqual(status, 200)
        self.assertTrue(data["available"])
        self.assertTrue(data["name"])
        self.assertIn("name_basis", data)
        self.assertEqual(data["origin"]["instance_id"],
                         self.session.lineage()["instance_id"])
        self.assertIn("glyph", data["avatar"])
        self.assertTrue(data["commitments"])
        for commitment in data["commitments"]:
            self.assertIn("id", commitment)
            self.assertIn("text", commitment)
            self.assertIn("mechanical", commitment)
            self.assertIn("enforcement", commitment)
            if commitment["mechanical"]:
                self.assertTrue(commitment["enforcement"])
        self.assertIsInstance(data["relationships"], list)
        self.assertIn("top_topics", data["preferences"])

    def test_set_name_round_trip_and_ledgered(self):
        status, data = _json(self.base + "/api/soul/name", method="POST",
                             payload={"name": "Ember"})
        self.assertEqual(status, 200)
        self.assertTrue(data["ok"])
        self.assertEqual(data["result"]["name"], "Ember")
        self.assertEqual(data["soul"]["name"], "Ember")
        self.assertEqual(data["soul"]["name_basis"], "owner")
        named = self._ledger_events("soul_named")
        self.assertTrue(any(
            e["data"]["name"] == "Ember" and e["data"]["basis"] == "owner"
            for e in named))
        status, data = _json(self.base + "/api/soul")
        self.assertEqual(data["name"], "Ember")
        status, data = _json(self.base + "/api/whoami")
        self.assertEqual(data["name"], "Ember")

    def test_set_name_validation(self):
        for payload in ({"name": ""}, {"name": "   "}, {},
                        {"name": "x" * 65}, {"name": 42}):
            status, data = _json(self.base + "/api/soul/name",
                                 method="POST", payload=payload)
            self.assertEqual(status, 400, payload)
            self.assertFalse(data["ok"])
            self.assertIn("error", data)

    def test_choose_name_ritual(self):
        from rhi_mynd.soul import NAME_POOL

        status, data = _json(self.base + "/api/soul/choose-name",
                             method="POST", payload={})
        self.assertEqual(status, 200)
        self.assertIn(data["result"]["name"], NAME_POOL)
        self.assertEqual(data["result"]["basis"], "self_chosen")
        self.assertEqual(data["soul"]["name_basis"], "self_chosen")
        named = self._ledger_events("soul_named")
        self.assertTrue(any(
            e["data"]["basis"] == "self_chosen"
            and e["data"]["name"] == data["result"]["name"]
            for e in named))

    def test_commitments_replace_and_ledgered(self):
        status, before = _json(self.base + "/api/soul")
        new_register = [
            {"id": "cite_or_abstain",
             "text": "Cite or abstain, always.",
             "mechanical": True,
             "enforcement": "soul.ground_claims"},
            {"text": "Prefer the checkable claim.",
             "mechanical": False},
        ]
        status, data = _json(self.base + "/api/soul/commitments",
                             method="POST",
                             payload={"commitments": new_register})
        self.assertEqual(status, 200)
        self.assertEqual(len(data["soul"]["commitments"]), 2)
        self.assertNotEqual(data["soul"]["commitments_sha256"],
                            before["commitments_sha256"])
        # The id-less commitment got a stable generated id.
        self.assertTrue(data["soul"]["commitments"][1]["id"])
        events = self._ledger_events("soul_commitment")
        self.assertTrue(events)
        self.assertEqual(events[-1]["data"]["commitments_sha256"],
                         data["soul"]["commitments_sha256"])
        self.assertEqual(self.session.soul()["commitments"],
                         data["soul"]["commitments"])

    def test_commitments_validation_refusals(self):
        # Mechanical without an enforcement point: refused plainly.
        status, data = _json(
            self.base + "/api/soul/commitments", method="POST",
            payload={"commitments": [
                {"text": "Be enforced somehow.", "mechanical": True}]})
        self.assertEqual(status, 400)
        self.assertFalse(data["ok"])
        self.assertIn("enforcement", data["error"])
        # Empty register, missing field, non-bool mechanical.
        for payload in ({"commitments": []}, {},
                        {"commitments": [{"text": "x",
                                          "mechanical": "yes"}]},
                        {"commitments": [{"mechanical": False}]}):
            status, data = _json(self.base + "/api/soul/commitments",
                                 method="POST", payload=payload)
            self.assertEqual(status, 400, payload)
            self.assertFalse(data["ok"])
        # Refusals changed nothing.
        status, data = _json(self.base + "/api/soul")
        self.assertTrue(data["commitments"])
        self.assertEqual(data["commitments"][0]["id"], "cite_or_abstain")

    def test_relationship_note_round_trip(self):
        status, data = _json(self.base + "/api/soul/relationship-note",
                             method="POST",
                             payload={"handle": "bryan",
                                      "note": "the maker"})
        self.assertEqual(status, 200)
        self.assertTrue(data["ok"])
        rels = {r["handle"]: r for r in data["soul"]["relationships"]}
        self.assertIn("bryan", rels)
        self.assertTrue(any(n["note"] == "the maker"
                            for n in rels["bryan"]["notes"]))
        self.assertTrue(self._ledger_events("relationship_note"))
        for payload in ({"handle": "", "note": "x"},
                        {"handle": "bryan", "note": "  "}, {}):
            status, data = _json(self.base + "/api/soul/relationship-note",
                                 method="POST", payload=payload)
            self.assertEqual(status, 400, payload)


class TestMemoryEditing(FaceTestBase):
    """Memory panel endpoints: teach (owner ingest), browse,
    ratify/reject through the research paths. Reject archives —
    the fragment stays in the store, never deleted."""

    def _make_claim(self, text, url="https://one.example/claim"):
        from rhi_mynd.memory import content_hash

        self.session.ingest(text)
        frag = self.session.mind.memory.get(content_hash(text))
        frag.tier = "claim"
        frag.provenance = {"url": url, "domain": "one.example",
                           "source_tier": "community"}
        return frag

    def test_memory_list_shape(self):
        self.session.ingest("Patterns repeat in tides and seasons.")
        status, data = _json(self.base + "/api/memory")
        self.assertEqual(status, 200)
        self.assertTrue(data["ok"])
        self.assertGreaterEqual(data["total"], 1)
        self.assertEqual(data["returned"], len(data["fragments"]))
        self.assertLessEqual(data["returned"], data["limit"])
        frag = data["fragments"][0]
        for key in ("hash", "short_id", "text", "tier", "contested",
                    "stale", "canon", "canon_provisional", "archived",
                    "used_survivals", "count", "domain"):
            self.assertIn(key, frag)
        self.assertEqual(frag["short_id"], frag["hash"][:12])

    def test_memory_filter(self):
        self.session.ingest("The harbor light blinks twice at dusk.")
        self.session.ingest("Granite weathers slower than sandstone.")
        status, data = _json(self.base + "/api/memory?q=granite")
        self.assertEqual(status, 200)
        self.assertGreaterEqual(data["matched"], 1)
        self.assertTrue(all("granite" in f["text"].lower()
                            for f in data["fragments"]))
        status, data = _json(self.base + "/api/memory?q=zzzznothing")
        self.assertEqual(data["matched"], 0)
        self.assertEqual(data["fragments"], [])

    def test_teach_ingests_as_user(self):
        status, data = _json(
            self.base + "/api/memory/teach", method="POST",
            payload={"text": "The deploy is scheduled for Friday."})
        self.assertEqual(status, 200)
        self.assertTrue(data["ok"])
        self.assertIsNotNone(data["fragment"])
        self.assertEqual(data["fragment"]["tier"], "memory")
        # Ledgered as an owner ("user") input.
        inputs = [e for e in self.session.mind.ledger.entries()
                  if e["event"] == "input"
                  and "deploy" in str(e["data"].get("text", ""))]
        self.assertTrue(inputs)
        self.assertEqual(inputs[0]["data"]["kind"], "user")
        # Visible in the browser and retrievable by chat.
        status, data = _json(self.base + "/api/memory?q=deploy")
        self.assertTrue(data["fragments"])
        status, data = _json(self.base + "/api/chat", method="POST",
                             payload={"question": "when is the deploy?"})
        self.assertFalse(data["abstained"])
        self.assertIn("Friday", data["answer"])

    def test_teach_validation(self):
        for payload in ({"text": ""}, {"text": "   "}, {},
                        {"text": "x" * 20001}):
            status, data = _json(self.base + "/api/memory/teach",
                                 method="POST", payload=payload)
            self.assertEqual(status, 400, str(payload)[:40])
            self.assertFalse(data["ok"])

    def test_ratify_promotes_claim(self):
        frag = self._make_claim("Rivers carry sediment to the sea.")
        status, data = _json(self.base + "/api/memory/ratify",
                             method="POST",
                             payload={"fragment_id": frag.hash[:12]})
        self.assertEqual(status, 200)
        self.assertTrue(data["ok"])
        self.assertEqual(data["result"]["effect"], "promoted")
        self.assertEqual(data["fragment"]["tier"], "canon_eligible")
        self.assertFalse(data["fragment"]["contested"])
        promoted = [e for e in self.session.mind.ledger.entries()
                    if e["event"] == "claim_promoted"
                    and e["data"].get("hash") == frag.hash]
        self.assertTrue(promoted)
        self.assertEqual(promoted[0]["data"]["via"], "owner_ratification")

    def test_reject_archives_never_deletes(self):
        frag = self._make_claim("Mountains rise where plates collide.")
        status, data = _json(self.base + "/api/memory/reject",
                             method="POST", payload={"hash": frag.hash})
        self.assertEqual(status, 200)
        self.assertTrue(data["ok"])
        self.assertEqual(data["fragment"]["tier"], "rejected")
        self.assertTrue(data["fragment"]["archived"])
        # Still in the store (archived), still listed by the browser.
        stored = self.session.mind.memory.get(frag.hash)
        self.assertIsNotNone(stored)
        self.assertTrue(stored.archived)
        status, data = _json(self.base + "/api/memory?q=mountains")
        listed = [f for f in data["fragments"] if f["hash"] == frag.hash]
        self.assertTrue(listed)
        self.assertTrue(listed[0]["archived"])
        rejected = [e for e in self.session.mind.ledger.entries()
                    if e["event"] == "claim_rejected"
                    and e["data"].get("hash") == frag.hash]
        self.assertTrue(rejected)

    def test_ratify_reject_refusals(self):
        status, data = _json(self.base + "/api/memory/ratify",
                             method="POST", payload={"fragment_id": "zzzz"})
        self.assertEqual(status, 400)
        self.assertIn("no fragment matches", data["error"])
        status, data = _json(self.base + "/api/memory/reject",
                             method="POST", payload={})
        self.assertEqual(status, 400)
        # Canons cannot be rejected; the refusal carries the reason.
        frag = self._make_claim("A system that cannot reset will jam.")
        frag.canon = True
        status, data = _json(self.base + "/api/memory/reject",
                             method="POST",
                             payload={"fragment_id": frag.hash})
        self.assertEqual(status, 400)
        self.assertIn("canon", data["error"])
        self.assertFalse(self.session.mind.memory.get(frag.hash).archived)

    def test_new_posts_share_auth_and_caps(self):
        # LAN server: mutations require the token even from
        # loopback (v1.5.4); with it, routes exist (200, not 404).
        server = FaceServer(self.session, port=0, lan=True)
        server.start()
        try:
            base = server.url.rstrip("/")
            status, data = _json(base + "/api/soul/name", method="POST",
                                 payload={"name": "Lantern"},
                                 auth=False)
            self.assertEqual(status, 401)
            status, data = _json(base + "/api/soul/name", method="POST",
                                 payload={"name": "Lantern"},
                                 headers={"X-Mynd-Token": server.token})
            self.assertEqual(status, 200)
            status, data = _json(base + "/api/memory/teach", method="POST",
                                 payload={"text": "LAN teaching works."},
                                 headers={"X-Mynd-Token": server.token})
            self.assertEqual(status, 200)
        finally:
            server.shutdown()
        # The 64 KiB cap covers the new POSTs too.
        big = b'{"text": "' + b"x" * MAX_BODY_BYTES + b'"}'
        status, body = _request(self.base + "/api/memory/teach",
                                method="POST", raw=big)
        self.assertEqual(status, 413)

    def test_page_has_soul_and_memory_panels(self):
        page = render_page()
        for marker in ('id="soul-panel"', 'id="memory-panel"',
                       'id="commitments-editor"', 'id="teach-text"',
                       'id="memory-filter"', 'id="soul-name-choose"',
                       'id="commitments-save"', 'id="rel-add"',
                       "/api/soul", "/api/memory",
                       "/api/memory/teach", "/api/soul/commitments",
                       "commitmentsDirty"):
            self.assertIn(marker, page)




class TestV200Face(FaceTestBase):
    """2.0: digest hero, self-diff panel, elicitation card."""

    def test_page_markers(self):
        page = render_page()
        for marker in ("digest-hero", "selfdiff-panel",
                       "elicitation-card", "How I\'ve changed",
                       "Since we last spoke"):
            self.assertIn(marker, page)

    def test_digest_and_self_diff_endpoints(self):
        status, body = _json(self.base + "/api/digest")
        self.assertEqual(status, 200)
        self.assertIn("learning", body)
        status, body = _json(self.base + "/api/self-diff")
        self.assertEqual(status, 200)
        self.assertIn("lines", body)

    def test_elicitation_dismiss_and_answer_auth(self):
        status, body = _json(
            self.base + "/api/elicitation/dismiss",
            method="POST", payload={})
        self.assertEqual(status, 200)
        self.assertTrue(body["dismissed"])
        # Mutating route without token is refused like the rest.
        status, _ = _request(
            self.base + "/api/elicitation/answer",
            method="POST", payload={"answer": "x"}, auth=False)
        self.assertIn(status, (401, 403))

class TestDenialLedgerCap(FaceTestBase):
    """face_denied flooding (full-audit fix): refusals are
    unauthenticated, so denial ledgering is rate-capped with a
    suppressed-count summary — custody preserved, growth
    bounded. Normal low-rate denials ledger exactly as before."""

    def _denied(self):
        return [e for e in self.session.mind.ledger.entries()
                if e["event"] == "face_denied"]

    def _summaries(self):
        return [e for e in self.session.mind.ledger.entries()
                if e["event"] == "face_denied_summary"]

    def test_normal_denial_ledgered_exactly(self):
        before = len(self._denied())
        self.server.ledger_denial("POST", "/api/chat", 401,
                                  "token_required")
        denied = self._denied()
        self.assertEqual(len(denied), before + 1)
        self.assertEqual(denied[-1]["data"], {
            "method": "POST", "route": "/api/chat", "status": 401,
            "reason": "token_required"})
        self.assertEqual(self._summaries(), [])

    def test_same_key_flood_bounded_with_summary(self):
        for _ in range(200):
            self.server.ledger_denial("POST", "/api/chat", 401,
                                      "token_required")
        self.assertEqual(len(self._denied()),
                         DENIAL_LEDGER_PER_KEY_CAP)
        self.assertEqual(self._summaries(), [])
        self.server.flush_denial_summary()
        summaries = self._summaries()
        self.assertEqual(len(summaries), 1)
        data = summaries[0]["data"]
        self.assertEqual(data["suppressed_total"],
                         200 - DENIAL_LEDGER_PER_KEY_CAP)
        self.assertEqual(data["suppressed"], [{
            "method": "POST", "route": "/api/chat", "status": 401,
            "reason": "token_required",
            "count": 200 - DENIAL_LEDGER_PER_KEY_CAP}])
        # Second flush with nothing suppressed writes nothing.
        self.server.flush_denial_summary()
        self.assertEqual(len(self._summaries()), 1)

    def test_distinct_route_flood_globally_bounded(self):
        for i in range(200):
            self.server.ledger_denial("GET", f"/probe/{i}", 403,
                                      "host_not_allowed")
        self.assertEqual(len(self._denied()),
                         DENIAL_LEDGER_GLOBAL_CAP)
        self.server.flush_denial_summary()
        summaries = self._summaries()
        self.assertEqual(len(summaries), 1)
        data = summaries[0]["data"]
        self.assertEqual(data["suppressed_total"],
                         200 - DENIAL_LEDGER_GLOBAL_CAP)
        # Suppressed-key tracking is itself bounded (+overflow).
        self.assertLessEqual(len(data["suppressed"]),
                             DENIAL_LEDGER_MAX_KEYS + 1)
        self.assertEqual(
            sum(s["count"] for s in data["suppressed"]),
            data["suppressed_total"])

    def test_window_roll_flushes_summary_then_ledgers(self):
        for _ in range(DENIAL_LEDGER_PER_KEY_CAP + 3):
            self.server.ledger_denial("POST", "/api/chat", 401,
                                      "token_required")
        self.assertEqual(self._summaries(), [])
        # Age the window past its cap; next denial rolls it.
        self.server._denial_window_start -= \
            DENIAL_LEDGER_WINDOW_S + 1
        self.server.ledger_denial("POST", "/api/chat", 401,
                                  "token_required")
        summaries = self._summaries()
        self.assertEqual(len(summaries), 1)
        self.assertEqual(summaries[0]["data"]["suppressed_total"], 3)
        # The rolling denial itself ledgers in the new window.
        self.assertEqual(len(self._denied()),
                         DENIAL_LEDGER_PER_KEY_CAP + 1)



class TestClientGoneQuiet(FaceTestBase):
    """v2.0.1 field bug (B, Windows 2026-12-12): browser abort
    mid-response printed ConnectionAbortedError tracebacks per
    poll. Client-gone is quiet; real errors still surface."""

    def _handler(self, writer):
        from rhi_mynd.face import _make_handler
        handler_cls = _make_handler(self.server)
        handler = object.__new__(handler_cls)
        handler.wfile = writer
        handler.close_connection = False
        handler.send_response = lambda status: None
        handler.send_header = lambda k, v: None
        handler.end_headers = lambda: None
        return handler

    def test_abort_mid_send_is_quiet(self):
        class Exploding:
            def __init__(self, exc):
                self.exc = exc
            def write(self, data):
                raise self.exc
        for exc in (ConnectionAbortedError(10053, "aborted"),
                    BrokenPipeError(32, "pipe"),
                    ConnectionResetError(10054, "reset")):
            handler = self._handler(Exploding(exc))
            handler._send(200, b"{}", "application/json")
            handler._fail(500, "nobody listening")
            self.assertTrue(handler.close_connection)

    def test_normal_send_unchanged_and_real_errors_surface(self):
        class Collecting:
            def __init__(self):
                self.data = b""
            def write(self, data):
                self.data += data
        writer = Collecting()
        handler = self._handler(writer)
        handler._send_json(200, {"ok": True})
        self.assertEqual(json.loads(writer.data), {"ok": True})
        self.assertFalse(handler.close_connection)

        class Buggy:
            def write(self, data):
                raise ValueError("real bug")
        with self.assertRaises(ValueError):
            self._handler(Buggy())._send(200, b"{}", "text/plain")

    def test_handle_error_quiet_only_for_client_gone(self):
        import contextlib
        import io
        from rhi_mynd.face import _FaceHTTPServer
        server = object.__new__(_FaceHTTPServer)
        for exc, quiet in ((ConnectionAbortedError("gone"), True),
                           (BrokenPipeError("gone"), True),
                           (ValueError("real bug"), False)):
            err = io.StringIO()
            try:
                raise exc
            except type(exc):
                with contextlib.redirect_stderr(err):
                    server.handle_error(None, ("127.0.0.1", 1))
            if quiet:
                self.assertEqual(err.getvalue(), "")
            else:
                self.assertIn("ValueError", err.getvalue())

    def test_server_keeps_serving_after_abrupt_disconnect(self):
        import socket
        import struct
        port = self.server.bound_port
        for _ in range(5):
            sock = socket.create_connection(("127.0.0.1", port),
                                            timeout=5)
            sock.sendall(b"GET /api/status HTTP/1.1\r\n"
                         b"Host: 127.0.0.1\r\n\r\n")
            # RST on close: the Windows tab-close shape.
            sock.setsockopt(socket.SOL_SOCKET, socket.SO_LINGER,
                            struct.pack("ii", 1, 0))
            sock.close()
        status, payload = _json(self.base + "/api/status")
        self.assertEqual(status, 200)
        self.assertTrue(payload.get("ok", True))


class TestAutoOpenTokenUrl(FaceTestBase):
    """v2.0.1 (B): launch lands working — auto-open carries
    the per-start token; no copy/paste token trick."""

    def test_open_url_carries_token_and_exchanges_cookie(self):
        self.assertTrue(self.server.open_url.startswith(
            self.server.url + "?token="))
        self.assertIn(self.server.token, self.server.open_url)
        # The exchange the browser performs on auto-open:
        req = urllib.request.Request(self.server.open_url)
        with urllib.request.urlopen(req, timeout=10) as resp:
            self.assertEqual(resp.status, 200)
            cookie = resp.headers.get("Set-Cookie") or ""
        self.assertIn("mynd_token=" + self.server.token, cookie)
        # Cookie alone authorizes a POST (no header trick).
        status, payload = _json(
            self.base + "/api/chat", method="POST",
            payload={"question": "hi"}, auth=False,
            headers={"Cookie": cookie.split(";")[0]})
        self.assertEqual(status, 200)

    def test_open_face_browser_opens_token_url(self):
        from rhi_mynd.face import open_face_browser
        with mock.patch("webbrowser.open", return_value=True) as opener:
            self.assertTrue(open_face_browser(self.server))
        opener.assert_called_once_with(self.server.open_url)

    def test_open_face_browser_failure_is_false_not_raise(self):
        from rhi_mynd.face import open_face_browser
        with mock.patch("webbrowser.open", return_value=False):
            self.assertFalse(open_face_browser(self.server))
        with mock.patch("webbrowser.open",
                        side_effect=OSError("no browser")):
            self.assertFalse(open_face_browser(self.server))

class TestLargeLedgerFaceBudget(unittest.TestCase):
    """v2.0.2 field fix: B's 25k-entry/1024-rebirth home left
    every face panel on "Loading…" (silent hang, no console
    errors). Root causes: soul.rebirth_narrative rescanned all
    entries twice per rebirth (O(rebirths x entries), ~19s),
    ledger.entries() re-parsed the whole file per call (~10x
    per refresh), all serialized under one lock with a 5s
    poll piling up behind it. Budget: every panel endpoint
    < 5s and a full refresh cycle < 10s on a 25k-entry home
    (measured ~0.9s total after the fix; old code ~78s)."""

    @classmethod
    def setUpClass(cls):
        cls.home = tempfile.mkdtemp(prefix="mynd-big-test-")
        cls.session = MyndSession.open(cls.home)
        led = cls.session.mind.ledger
        events = ["input", "pulse", "loop_tick", "research_claim"]
        for i in range(25018):
            ev = "rebirth_complete" if i % 24 == 0 else events[i % 4]
            led.append(ev, {"i": i, "text": "synthetic entry " * 4})
        cls.server = FaceServer(cls.session, host="127.0.0.1", port=0)

    def test_panel_endpoints_within_budget(self):
        import time
        total = 0.0
        for path in ("/api/whoami", "/api/status", "/api/canons",
                     "/api/goals", "/api/catalog", "/api/soul",
                     "/api/memory", "/api/digest", "/api/self-diff"):
            start = time.time()
            code, _payload = self.server.handle_api(
                "GET", path, {}, None)
            elapsed = time.time() - start
            total += elapsed
            self.assertEqual(code, 200, path)
            self.assertLess(elapsed, 5.0,
                            f"{path} took {elapsed:.2f}s")
        self.assertLess(total, 10.0, f"cycle took {total:.2f}s")

    def test_rebirth_narrative_counts(self):
        narrative = self.session._soul().rebirth_narrative()
        self.assertGreaterEqual(narrative["rebirths"], 1000)
        self.assertEqual(len(narrative["sentences"]),
                         narrative["rebirths"] + 1)

    def test_ledger_cache_append_and_external_edit_visible(self):
        led = self.session.mind.ledger
        before = len(led.entries())
        led.append("input", {"cache": "probe"})
        self.assertEqual(len(led.entries()), before + 1)
        # External append (another process) changes size/mtime.
        with open(led.path, "a", encoding="utf-8") as fh:
            fh.write(json.dumps(
                {"seq": 999999, "event": "external", "data": {},
                 "prev": "x", "hash": "y", "ts": "t"}) + "\n")
        self.assertEqual(len(led.entries()), before + 2)
        # verify() reads fresh and catches the forged tail.
        ok, _idx = led.verify()
        self.assertFalse(ok)

    def test_page_loading_states_always_resolve(self):
        page = render_page()
        self.assertIn("AbortController", page)
        self.assertIn("panelError", page)
        self.assertIn("allSettled", page)
        # Identity no longer gates the panels.
        self.assertNotIn("loadWhoami().then(refresh)", page)
        # Self-diff failure surfaces instead of staying quiet.
        self.assertNotIn("panel stays quiet on failure", page)


class TestFieldHang203(unittest.TestCase):
    """v2.0.3: B on 2.0.2 still hanging. Two root causes the
    synthetic home missed: (1) service worker cache-first on
    "/" with never-bumped cache name served stale shell
    forever; (2) background tick held the face lock during
    catalog network research (3 goals x 6 fetches x timeouts
    + retry sleeps = minutes), starving every panel."""

    def test_service_worker_network_first_versioned(self):
        from rhi_mynd.face import service_worker_js
        from rhi_mynd.version import __version__
        sw = service_worker_js()
        self.assertIn("mynd-face-shell-v" + __version__, sw)
        self.assertIn("skipWaiting", sw)
        self.assertIn("caches.delete", sw)
        self.assertIn("clients.claim", sw)
        # Network first: fetch before cache match.
        self.assertLess(sw.index("fetch(event.request)"),
                        sw.index("caches.match"))
        page = render_page()
        self.assertIn("controllerchange", page)

    def test_tick_deadline_bounds_lock_hold(self):
        import threading, time
        home = tempfile.mkdtemp(prefix="mynd-tick-")
        session = MyndSession.open(home)
        server = FaceServer(session, host="127.0.0.1", port=0,
                            pulse_interval_s=0)
        # Slow research: app_tick honoring deadline_s.
        def slow_tick(deadline_s=None):
            time.sleep(deadline_s or 30)
            return {"tick": 1, "deadline_s": deadline_s}
        session.app_tick = slow_tick
        # tick_now must pass a bounded deadline (<=10s).
        seen = {}
        orig = session.app_tick
        def spy(deadline_s=None):
            seen["deadline_s"] = deadline_s
            return {"tick": 1}
        session.app_tick = spy
        server.tick_now()
        self.assertIsNotNone(seen["deadline_s"])
        self.assertLessEqual(seen["deadline_s"], 10.0)

    def test_catalog_deadline_defers_fetch(self):
        import time
        home = tempfile.mkdtemp(prefix="mynd-deadline-")
        session = MyndSession.open(home)
        organ = session._catalog_organ()
        organ.deadline = time.monotonic() - 1  # already past
        entry = next(iter(organ.catalog.entries.values()))
        denial = organ._admit_fetch(entry, "https://example.com/",
                                    None, {"fetches": 0})
        self.assertEqual(denial, "tick_deadline")
        organ.deadline = None
        denial = organ._admit_fetch(entry, "https://example.com/",
                                    None, {"fetches": 0})
        self.assertNotEqual(denial, "tick_deadline")

class TestFieldHang204(unittest.TestCase):
    """v2.0.4: B on 2.0.3, console awake, panels load
    nothing, no errors. Root cause: JS syntax error in the
    page script — 'Searched for: "" + ...' (Python \" inside
    the triple-quoted page rendered as a bare quote) killed
    the whole script; no fetch ever fired. Server endpoints
    were all healthy. Pins: page+SW script syntax, the
    searched-for line, CSS minus escape, startup self-test."""

    def _script(self, page):
        import re
        m = re.search(r"<script>(.*)</script>", page, re.S)
        self.assertIsNotNone(m)
        return m.group(1)

    def test_page_script_syntax_valid(self):
        import shutil, subprocess
        page = render_page("tok")
        script = self._script(page)
        self.assertNotIn('"Searched for: ""', script)
        self.assertIn("'Searched for: \"'", script)
        self.assertIn('content:" \\2212"', page)
        node = shutil.which("node")
        if node:
            from rhi_mynd.face import service_worker_js
            for label, code in (("page", script),
                                ("sw", service_worker_js())):
                with tempfile.NamedTemporaryFile(
                        "w", suffix=".js", delete=False) as fh:
                    fh.write(code)
                    fname = fh.name
                try:
                    proc = subprocess.run(
                        [node, "--check", fname],
                        capture_output=True)
                finally:
                    os.unlink(fname)
                self.assertEqual(proc.returncode, 0,
                                 label + ": " +
                                 proc.stderr.decode()[:400])

    def test_face_self_test_reports_endpoints(self):
        from rhi_mynd.face import face_self_test
        home = tempfile.mkdtemp(prefix="mynd-selftest-")
        session = MyndSession.open(home)
        server = FaceServer(session, host="127.0.0.1", port=0,
                            pulse_interval_s=0).start()
        try:
            lines = face_self_test(server)
        finally:
            server.shutdown()
            session.close()
        joined = "\n".join(lines)
        for path in ("/api/whoami", "/api/status", "/api/soul",
                     "/api/digest", "/api/self-diff", "/sw.js"):
            self.assertIn(path, joined)
        self.assertNotIn("FAILED", joined)
        self.assertNotIn("PAGE BOOT MISSING", joined)
        self.assertIn("200", joined)

    def test_face_self_test_failure_is_visible_not_raised(self):
        from rhi_mynd.face import face_self_test
        home = tempfile.mkdtemp(prefix="mynd-selftest-")
        session = MyndSession.open(home)
        server = FaceServer(session, host="127.0.0.1", port=0,
                            pulse_interval_s=0)
        # Never started: bound_port is 0, connections fail.
        lines = face_self_test(server, timeout=1.0)
        session.close()
        self.assertTrue(any("FAILED" in l for l in lines))


class TestFieldDigest205(unittest.TestCase):
    """v2.0.5: digest wall dedupe/cap + named fetch errors."""

    def _entries(self, topics):
        entries = []
        seq = 0
        for t in topics:
            entries.append({"seq": seq, "event": "research_goal",
                            "data": {"topic": t}})
            gid = seq
            seq += 1
            entries.append({"seq": seq,
                            "event": "research_goal_done",
                            "data": {"goal_id": gid}})
            seq += 1
        return entries

    def test_digest_dedupes_and_caps(self):
        from rhi_mynd.presence import build_digest
        topics = (["APG III system"] * 30
                  + ["Christenhusz botanist"] * 30
                  + [f"Unique {i}" for i in range(20)])
        d = build_digest(self._entries(topics), -1)
        self.assertEqual(d["text"].count("APG III"), 1)
        shown = [x for x in d["sentences"]
                 if x["kind"] == "abstention_answered"]
        self.assertEqual(len(shown), 8)
        self.assertTrue(any("more answered" in x["text"]
                            for x in d["sentences"]))
        self.assertEqual(d["counts"]["abstentions_answered"], 80)
        self.assertEqual(
            d["counts"]["abstentions_answered_unique"], 22)

    def test_digest_small_unchanged(self):
        from rhi_mynd.presence import build_digest
        d = build_digest(self._entries(["Alpha", "Beta"]), -1)
        self.assertEqual(len(d["sentences"]), 2)
        self.assertNotIn("more answered", d["text"])

    def test_face_names_fetch_failure_and_caps_digest(self):
        page = render_page("tok")
        self.assertIn("could not be reached", page)
        self.assertIn("PANEL_NAMES", page)
        self.assertIn("could not load", page)
        self.assertIn("sentences.slice(0, 8)", page)
        self.assertIn('"Show "', page)


if __name__ == "__main__":
    unittest.main()
