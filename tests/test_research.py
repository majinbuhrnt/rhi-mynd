"""Research organ tests (v0.8 sections 1-3): gaps, gated fetch,
claim tiers, corroboration, contest, ratification, staleness.

Fully offline: the fake provider serves an in-memory corpus, but
every URL still passes the real S4 gate (allowlist configured in
the test home's config.json), so gate discipline is exercised
exactly as with a live fetch. No test touches the network.
"""

import json
import os
import tempfile
import unittest
from datetime import datetime, timezone

from rhi_mynd import actr
from rhi_mynd.api import MyndSession
from rhi_mynd.mcp import handle_message
from rhi_mynd.memory import content_hash
from rhi_mynd.rebirth import execute_rebirth
from rhi_mynd.research import (
    FakeSearchProvider,
    HttpSearchProvider,
    ResearchError,
    chunk_text,
    registrable_domain,
    shingle_overlap,
)
from rhi_mynd.world import WorldResult

SKY_GOOD = "the sky is blue over the harbor because air scatters light"
SKY_MIRROR = "the sky is blue over the harbor because air scatters light today"
SKY_CONTEST = "the sky is not blue over the harbor"
SKY_CONTEST_TRUSTED = "the sky is not blue over the harbor at all"
CANON_TEXT = "the sky is blue over the harbor"


def _write_config(home, corpus, allowlist, research_over=None, trusted=None):
    os.makedirs(home, exist_ok=True)
    research = {
        "search_provider": "fake",
        "fake_corpus": corpus,
        "trusted_domains": trusted or [],
    }
    research.update(research_over or {})
    cfg = {
        "world": {"http_enabled": True, "http_allowlist": allowlist},
        "research": research,
    }
    with open(os.path.join(home, "config.json"), "w", encoding="utf-8") as fh:
        json.dump(cfg, fh)


class ResearchSessionTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.home = os.path.join(self._tmp.name, "brain")
        self.session = None

    def tearDown(self):
        if self.session is not None:
            self.session.close()
        self._tmp.cleanup()

    def open_session(self, corpus, allowlist, **kwargs):
        _write_config(self.home, corpus, allowlist, **kwargs)
        self.session = MyndSession.open(self.home)
        return self.session

    def _events(self, name):
        return [e for e in self.session.mind.ledger.entries()
                if e["event"] == name]

    def _frag(self, text):
        return self.session.mind.memory.get(content_hash(text))

    def _seed_canon(self, text=CANON_TEXT):
        self.session.ingest(text)
        frag = self._frag(text)
        frag.canon = True
        self.session.mind.ledger.append("canon_ratified", {
            "hash": frag.hash, "text": frag.text, "survivals": 3})
        return frag


class TestGapToClaim(ResearchSessionTest):
    def test_unanswered_ask_becomes_goal_then_claim(self):
        session = self.open_session(
            {"https://good.example/sky": SKY_GOOD}, ["good.example"])
        self.assertEqual(session.ask("what color is the sky"), [])
        pulse = session.research_pulse()
        self.assertEqual(len(pulse["goals_created"]), 1)
        goals = session.research_status()["goals"]
        self.assertEqual(goals[0]["trigger"], "unanswered_ask")
        self.assertEqual(goals[0]["status"], "done")
        frag = self._frag(SKY_GOOD)
        self.assertIsNotNone(frag)
        self.assertEqual(frag.tier, "claim")
        self.assertEqual(frag.provenance["url"], "https://good.example/sky")
        self.assertEqual(frag.provenance["source_tier"], "unknown")
        self.assertIn("fetched_at", frag.provenance)
        self.assertIn("sha256", frag.provenance)
        # The claim is now retrievable and marked uncorroborated.
        hits = session.ask("what color is the sky")
        self.assertTrue(hits)
        self.assertEqual(hits[0]["tier"], "claim")
        self.assertEqual(hits[0]["source"], "https://good.example/sky")
        self.assertFalse(hits[0]["contested"])

    def test_owner_learn_creates_owner_goal(self):
        session = self.open_session(
            {"https://good.example/sky": SKY_GOOD}, ["good.example"])
        result = session.learn("sky color")
        self.assertEqual(result["goal_status"], "done")
        self.assertEqual(result["fetches"], 1)
        goal = session.research_status()["goals"][0]
        self.assertEqual(goal["trigger"], "owner")
        self.assertEqual(len(self._events("research_goal")), 1)
        self.assertEqual(len(self._events("research_fetch")), 1)
        self.assertEqual(len(self._events("research_claim")), 1)

    def test_gap_dedup_against_open_goals(self):
        session = self.open_session({}, ["good.example"],
                                    research_over={"search_provider": "none"})
        self.assertEqual(session.ask("what color is the sky"), [])
        session.research_pulse()
        session.research_pulse()
        goals = session.research_status()["goals"]
        self.assertEqual(len(goals), 1)
        self.assertEqual(goals[0]["status"], "open")

    def test_no_provider_queues_goal_without_fetching(self):
        self.session = MyndSession.open(self.home)  # defaults: provider none
        result = self.session.learn("anything at all")
        self.assertEqual(result["provider"], "none")
        self.assertEqual(result["goal_status"], "open")
        self.assertEqual(result["fetches"], 0)
        self.assertIn("no search provider", result["note"])
        self.assertEqual(self._events("research_fetch"), [])


class TestBudgetsAndGate(ResearchSessionTest):
    def test_per_pulse_budget_and_resume(self):
        corpus = {
            "https://a.example/sky": "sky alpha report one",
            "https://b.example/sky": "sky bravo report two",
            "https://c.example/sky": "sky charlie report three",
        }
        session = self.open_session(
            corpus, ["a.example", "b.example", "c.example"],
            research_over={"max_fetches_per_pulse": 1})
        result = session.learn("sky report")
        self.assertTrue(result["budget_exhausted"])
        self.assertEqual(result["goal_status"], "open")
        self.assertEqual(result["fetches"], 1)
        refusals = self._events("research_budget_refused")
        self.assertTrue(refusals)
        self.assertEqual(refusals[0]["data"]["scope"], "pulse")
        # Next pulse resumes: fetches the next URL, not the same one.
        session.research_pulse()
        fetched = [e["data"]["url"] for e in self._events("research_fetch")
                   if e["data"]["ok"]]
        self.assertEqual(len(fetched), 2)
        self.assertEqual(len(set(fetched)), 2)
        session.research_pulse()
        goal = session.research_status()["goals"][0]
        self.assertEqual(goal["status"], "done")

    def test_daily_budget_not_enforced(self):
        # v1.5.4: no daily fetch budget. The day count is
        # a ledgered statistic; only the per-pulse cap
        # paces background work.
        corpus = {
            "https://a.example/sky": "sky alpha report one",
            "https://b.example/sky": "sky bravo report two",
        }
        session = self.open_session(
            corpus, ["a.example", "b.example"],
            research_over={"max_fetches_per_pulse": 5,
                           "max_fetches_per_day": 1})
        result = session.learn("sky report")
        self.assertFalse(result["budget_exhausted"])
        refusals = [e for e in self._events("research_budget_refused")
                    if e["data"].get("scope") == "day"]
        self.assertEqual(refusals, [])
        self.assertEqual(
            session.research_status()["budgets"]["fetches_today"], 2)

    def test_off_allowlist_fetch_denied(self):
        session = self.open_session(
            {"https://evil.example/sky": SKY_GOOD}, ["good.example"])
        result = session.learn("sky color")
        self.assertEqual(result["goal_status"], "failed")
        fetches = self._events("research_fetch")
        self.assertEqual(len(fetches), 1)
        self.assertFalse(fetches[0]["data"]["ok"])
        self.assertIn("allowlist", fetches[0]["data"]["reason"])
        decisions = [e for e in self._events("gate_decision")
                     if e["data"]["kind"] == "world:fetch_url"]
        self.assertTrue(decisions and not decisions[0]["data"]["allowed"])
        self.assertIsNone(self._frag(SKY_GOOD))
        self.assertEqual(session.research_status()["claims"]["uncorroborated"], 0)


class TestCorroboration(ResearchSessionTest):
    def test_two_domains_promote(self):
        corpus = {
            "https://good.example/sky": SKY_GOOD,
            "https://mirror.example/sky": SKY_MIRROR,
        }
        session = self.open_session(corpus, ["good.example", "mirror.example"])
        result = session.learn("sky color harbor")
        self.assertEqual(result["goal_status"], "done")
        for text in (SKY_GOOD, SKY_MIRROR):
            frag = self._frag(text)
            self.assertEqual(frag.tier, "canon_eligible")
            self.assertTrue(frag.corroborated_by)
        promoted = self._events("claim_promoted")
        self.assertEqual(len(promoted), 2)
        self.assertTrue(all(e["data"]["via"] == "corroboration"
                            for e in promoted))
        domains = {c["domain"] for c in self._frag(SKY_GOOD).corroborated_by}
        self.assertEqual(domains, {"mirror.example"})

    def test_trusted_source_promotes_alone(self):
        session = self.open_session(
            {"https://good.example/sky": SKY_GOOD}, ["good.example"],
            trusted=["good.example"])
        session.learn("sky color")
        frag = self._frag(SKY_GOOD)
        self.assertEqual(frag.tier, "canon_eligible")
        self.assertEqual(frag.provenance["source_tier"], "trusted")
        promoted = self._events("claim_promoted")
        self.assertEqual(promoted[0]["data"]["via"], "trusted_source")

    def test_single_standard_source_stays_claim(self):
        session = self.open_session(
            {"https://good.example/sky": SKY_GOOD}, ["good.example"])
        session.learn("sky color")
        self.assertEqual(self._frag(SKY_GOOD).tier, "claim")
        self.assertEqual(self._events("claim_promoted"), [])

    def test_agreement_with_canon_promotes_and_recorroborates(self):
        session = self.open_session(
            {"https://good.example/sky": SKY_GOOD}, ["good.example"])
        canon = self._seed_canon()
        session.learn("sky color harbor")
        frag = self._frag(SKY_GOOD)
        self.assertEqual(frag.tier, "canon_eligible")
        recorroborated = self._events("canon_recorroborated")
        self.assertTrue(recorroborated)
        self.assertEqual(recorroborated[0]["data"]["hash"], canon.hash)


class TestContested(ResearchSessionTest):
    def test_contested_held_despite_standard_corroboration(self):
        corpus = {
            "https://good.example/contest": SKY_CONTEST,
            "https://mirror.example/contest": SKY_CONTEST_TRUSTED,
        }
        session = self.open_session(corpus, ["good.example", "mirror.example"])
        self._seed_canon()
        session.learn("sky harbor")
        for text in (SKY_CONTEST, SKY_CONTEST_TRUSTED):
            frag = self._frag(text)
            self.assertEqual(frag.tier, "claim")
            self.assertTrue(frag.contested)
        self.assertEqual(self._events("claim_promoted"), [])
        self.assertTrue(self._events("claim_contested"))

    def test_trusted_corroboration_promotes_contested_with_review(self):
        corpus = {
            "https://good.example/contest": SKY_CONTEST,
            "https://trusted.example/contest": SKY_CONTEST_TRUSTED,
        }
        session = self.open_session(
            corpus, ["good.example", "trusted.example"],
            trusted=["trusted.example"])
        canon = self._seed_canon()
        session.learn("sky harbor")
        for text in (SKY_CONTEST, SKY_CONTEST_TRUSTED):
            frag = self._frag(text)
            self.assertEqual(frag.tier, "canon_eligible")
            self.assertFalse(frag.contested)
        promoted = self._events("claim_promoted")
        self.assertTrue(all(e["data"]["was_contested"] for e in promoted))
        reviews = [e for e in self._events("canon_review")
                   if e["data"].get("trigger") == "trusted_corroboration"]
        self.assertTrue(reviews)
        self.assertEqual(reviews[0]["data"]["canon_hash"], canon.hash)
        self.assertTrue(canon.canon)  # canon itself untouched

    def test_contested_cannot_canonize_through_rebirth(self):
        corpus = {
            "https://good.example/sky": SKY_GOOD,
            "https://mirror.example/sky": SKY_MIRROR,
            "https://good.example/contest": SKY_CONTEST,
        }
        session = self.open_session(corpus, ["good.example", "mirror.example"])
        self._seed_canon()
        session.learn("sky harbor")
        good = self._frag(SKY_GOOD)
        contested = self._frag(SKY_CONTEST)
        self.assertEqual(good.tier, "canon_eligible")
        self.assertTrue(contested.contested)
        good.rebirths_survived = 2
        contested.rebirths_survived = 2
        good.strength = 10.0
        contested.strength = 10.0
        for i in range(12):
            session.mind.memory.add(f"filler fragment number {i}", kind="test")
        execute_rebirth(session.mind.memory, session.mind.ledger,
                        session.mind.oct.state, session.mind.threshold,
                        session.mind.require_drag)
        # v0.8.1 Fix 1a: `good` near-duplicates the seeded canon
        # (shingle overlap >= 0.5), so at ratification it merges
        # into that canon instead of becoming a second canon. The
        # contested claim still cannot canonize.
        seeded = self._frag(CANON_TEXT)
        self.assertFalse(good.canon)
        self.assertEqual(good.merged_into, seeded.hash)
        self.assertFalse(contested.canon)
        merged = [e for e in self._events("canon_merged")
                  if e["data"]["candidate_hash"] == good.hash]
        self.assertTrue(merged)
        self.assertEqual(merged[0]["data"]["canon_hash"], seeded.hash)
        self.assertTrue(seeded.canon)  # canon itself untouched
        self.assertTrue(any(
            c.get("via") == "canon_merge" for c in seeded.corroborated_by))

    def test_promoted_claim_survives_to_canonization(self):
        # Regression (v0.8.0 research benchmark): promoted claims were
        # pruned by later rebirths before accruing the survivals
        # canonization requires. Promotion must protect through prune.
        corpus = {
            "https://good.example/sky": SKY_GOOD,
            "https://mirror.example/sky": SKY_MIRROR,
            "https://good.example/contest": SKY_CONTEST,
        }
        session = self.open_session(corpus, ["good.example", "mirror.example"])
        self._seed_canon()
        session.learn("sky harbor")
        good = self._frag(SKY_GOOD)
        contested = self._frag(SKY_CONTEST)
        self.assertEqual(good.tier, "canon_eligible")
        # Make both fragments prune-bait under the rarity key: high
        # count, low strength. Only promotion should save `good`.
        for frag in (good, contested):
            frag.count = 50
            frag.strength = 0.01
            frag.rebirths_survived = 0
        for cycle in range(3):
            for i in range(12):
                session.mind.memory.add(
                    f"filler cycle {cycle} fragment {i}", kind="test")
            execute_rebirth(session.mind.memory, session.mind.ledger,
                            session.mind.oct.state, session.mind.threshold,
                            session.mind.require_drag)
        # The regression intent stands: promotion protected `good`
        # through every prune (it is still in memory). At the
        # third survival it merges into the seeded canon it
        # near-duplicates (v0.8.1 Fix 1a) instead of becoming a
        # second canon; the contested twin never canonizes.
        self.assertIsNotNone(self._frag(SKY_GOOD))
        seeded = self._frag(CANON_TEXT)
        self.assertEqual(good.merged_into, seeded.hash)
        self.assertFalse(contested.canon)


class TestRatifyReject(ResearchSessionTest):
    def test_ratify_promotes_contested(self):
        session = self.open_session(
            {"https://good.example/contest": SKY_CONTEST}, ["good.example"])
        self._seed_canon()
        session.learn("sky harbor")
        frag = self._frag(SKY_CONTEST)
        self.assertTrue(frag.contested)
        result = session.ratify(frag.hash[:12])
        self.assertTrue(result["ok"])
        self.assertTrue(result["was_contested"])
        self.assertEqual(frag.tier, "canon_eligible")
        promoted = self._events("claim_promoted")
        self.assertEqual(promoted[0]["data"]["via"], "owner_ratification")

    def test_reject_archives_and_hides_from_ask(self):
        session = self.open_session(
            {"https://good.example/sky": SKY_GOOD}, ["good.example"])
        session.learn("sky color")
        frag = self._frag(SKY_GOOD)
        result = session.reject(frag.hash)
        self.assertTrue(result["ok"])
        self.assertEqual(frag.tier, "rejected")
        self.assertTrue(frag.archived)
        self.assertIsNotNone(session.mind.memory.get(frag.hash))  # not deleted
        hits = session.ask("what color is the sky")
        self.assertNotIn(frag.hash, [h["hash"] for h in hits])
        self.assertTrue(self._events("claim_rejected"))

    def test_reject_canon_refused(self):
        session = self.open_session({}, ["good.example"])
        canon = self._seed_canon()
        result = session.reject(canon.hash)
        self.assertFalse(result["ok"])
        self.assertTrue(canon.canon)
        self.assertFalse(canon.archived)

    def test_unknown_id_raises(self):
        session = self.open_session({}, ["good.example"])
        with self.assertRaises(ResearchError):
            session.ratify("deadbeefdeadbeef")
        with self.assertRaises(ResearchError):
            session.reject("")


class TestStaleness(ResearchSessionTest):
    def _web_canon(self, session):
        session.learn("sky color")
        frag = self._frag(SKY_GOOD)
        frag.canon = True
        session.mind.ledger.append("canon_ratified", {
            "hash": frag.hash, "text": frag.text, "survivals": 3,
            "provenance": dict(frag.provenance)})
        return frag

    def test_stale_flag_downweight_and_clear(self):
        session = self.open_session(
            {"https://good.example/sky": SKY_GOOD}, ["good.example"],
            trusted=["good.example"])
        frag = self._web_canon(session)
        frag.provenance["fetched_at"] = "2025-01-01T00:00:00+00:00"
        result = session.consolidate(
            now=datetime(2026, 12, 2, tzinfo=timezone.utc))
        self.assertIn(frag.hash, result["stale_canons"])
        self.assertIn(frag.hash, result["newly_stale"])
        self.assertTrue(frag.stale)
        self.assertTrue(self._events("canon_stale"))
        # Retrieval down-weight: stale costs ln(0.5) activation.
        times = actr.occurrence_times(session.mind.ledger)
        now_seq = session.mind.ledger.head()["seq"]
        stale_a = actr.activation(frag, times, now_seq, ["sky"])
        frag.stale = False
        fresh_a = actr.activation(frag, times, now_seq, ["sky"])
        frag.stale = True
        self.assertAlmostEqual(fresh_a - stale_a, 0.6931, places=3)
        # Re-corroboration clears the flag and refreshes fetched_at.
        session.learn("sky color")
        self.assertFalse(frag.stale)
        self.assertNotEqual(frag.provenance["fetched_at"],
                            "2025-01-01T00:00:00+00:00")
        recorroborated = self._events("canon_recorroborated")
        self.assertTrue(recorroborated[-1]["data"]["cleared_stale"])
        # Consolidation now reports it fresh.
        result = session.consolidate(
            now=datetime(2026, 12, 2, tzinfo=timezone.utc))
        self.assertNotIn(frag.hash, result["stale_canons"])

    def test_fresh_web_canon_not_stale(self):
        session = self.open_session(
            {"https://good.example/sky": SKY_GOOD}, ["good.example"],
            trusted=["good.example"])
        frag = self._web_canon(session)
        result = session.consolidate()
        self.assertEqual(result["stale_canons"], [])
        self.assertFalse(frag.stale)

    def test_owner_canon_never_stale(self):
        session = self.open_session({}, ["good.example"])
        canon = self._seed_canon()
        result = session.consolidate(
            now=datetime(2030, 1, 1, tzinfo=timezone.utc))
        self.assertEqual(result["stale_canons"], [])
        self.assertFalse(canon.stale)


class TestProvidersAndHelpers(unittest.TestCase):
    def test_fake_provider_ranking_deterministic(self):
        provider = FakeSearchProvider({
            "https://b.example/x": "sky blue",
            "https://a.example/x": "sky blue harbor",
            "https://c.example/x": "unrelated words here",
        })
        results = provider.search("sky harbor")
        self.assertEqual([r.url for r in results],
                         ["https://a.example/x", "https://b.example/x"])
        self.assertEqual(results[0].content, "sky blue harbor")

    def test_http_provider_parses_and_gates(self):
        class StubWorld:
            def __init__(self, text):
                self.text = text
                self.calls = []

            def fetch_url(self, url, triggered_by):
                self.calls.append((url, triggered_by))
                return WorldResult(True, "fetched", text=self.text,
                                   sha256="x", nbytes=len(self.text),
                                   source=url)

        world = StubWorld(json.dumps({"results": [
            {"url": "https://a.example/1", "title": "One"},
            {"url": "https://b.example/2", "snippet": "two"},
            {"title": "no url"},
        ]}))
        provider = HttpSearchProvider("https://search.example/find?q={query}", world)
        results = provider.search("sky color", triggered_by=7)
        self.assertEqual([r.url for r in results],
                         ["https://a.example/1", "https://b.example/2"])
        self.assertEqual(world.calls[0][0],
                         "https://search.example/find?q=sky+color")
        self.assertEqual(world.calls[0][1], 7)

    def test_http_provider_failures_are_plain_errors(self):
        class DenyWorld:
            def fetch_url(self, url, triggered_by):
                return WorldResult(False, "host not allowlisted: x", source=url)

        provider = HttpSearchProvider("https://search.example/", DenyWorld())
        with self.assertRaises(ResearchError):
            provider.search("sky")
        with self.assertRaises(ResearchError):
            HttpSearchProvider(None, DenyWorld()).search("sky")

    def test_registrable_domain(self):
        self.assertEqual(registrable_domain("https://www.example.com/x"),
                         "example.com")
        self.assertEqual(registrable_domain("https://sub.deep.example.com"),
                         "example.com")
        self.assertEqual(registrable_domain("https://localhost:8080"),
                         "localhost")

    def test_shingle_overlap(self):
        a = ("the", "sky", "is", "blue", "over", "the", "harbor")
        b = ("the", "sky", "is", "blue", "over", "the", "harbor", "today")
        self.assertGreater(shingle_overlap(a, b), 0.5)
        self.assertEqual(shingle_overlap(a, ("completely", "different", "words")), 0.0)

    def test_chunk_text_bounds(self):
        text = ("Sentence one is here. Sentence two follows it. " * 40)
        chunks = chunk_text(text, max_chars=120, max_chunks=5)
        self.assertLessEqual(len(chunks), 5)
        self.assertTrue(all(len(c) <= 120 for c in chunks))
        self.assertEqual(chunk_text(""), [])


class TestPersistenceAndSurfaces(ResearchSessionTest):
    def test_claim_state_survives_restart(self):
        session = self.open_session(
            {"https://good.example/sky": SKY_GOOD}, ["good.example"])
        session.learn("sky color")
        frag_hash = self._frag(SKY_GOOD).hash
        session.close()
        self.session = MyndSession.open(self.home)
        frag = self.session.mind.memory.get(frag_hash)
        self.assertEqual(frag.tier, "claim")
        self.assertEqual(frag.provenance["url"], "https://good.example/sky")
        status = self.session.research_status()
        self.assertEqual(status["claims"]["uncorroborated"], 1)
        self.assertEqual(status["goals"][0]["status"], "done")

    def test_deterministic_outcomes(self):
        outcomes = []
        for name in ("one", "two"):
            home = os.path.join(self._tmp.name, name)
            _write_config(home, {
                "https://good.example/sky": SKY_GOOD,
                "https://mirror.example/sky": SKY_MIRROR,
            }, ["good.example", "mirror.example"])
            with MyndSession.open(home) as session:
                session.learn("sky color harbor")
                outcomes.append(sorted(
                    (f.hash, f.tier)
                    for f in session.mind.memory.fragments()
                    if f.provenance))
        self.assertEqual(outcomes[0], outcomes[1])
        self.assertEqual(len(outcomes[0]), 2)

    def test_mcp_mynd_learn_round_trip(self):
        session = self.open_session(
            {"https://good.example/sky": SKY_GOOD}, ["good.example"])
        init = handle_message(session, {
            "jsonrpc": "2.0", "id": 1, "method": "initialize",
            "params": {"protocolVersion": "2024-11-05", "capabilities": {},
                       "clientInfo": {"name": "test", "version": "1"}}})
        self.assertIn("result", init)
        call = handle_message(session, {
            "jsonrpc": "2.0", "id": 2, "method": "tools/call",
            "params": {"name": "mynd_learn",
                       "arguments": {"topic": "sky color"}}})
        self.assertFalse(call["result"]["isError"], call)
        payload = json.loads(call["result"]["content"][0]["text"])
        self.assertEqual(payload["goal_status"], "done")
        decisions = [e for e in self._events("gate_decision")
                     if e["data"]["kind"] == "mcp:mynd_learn"]
        self.assertTrue(decisions and decisions[0]["data"]["allowed"])


if __name__ == "__main__":
    unittest.main()
