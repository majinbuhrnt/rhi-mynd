"""v0.8.1 hardening tests: Fix 2b (corroboration priority) and
Fix 3a (weak-hit gap detection).

Fix 3a target: a query a hyper-rehearsed fragment answers only
weakly (best hit above the activation threshold, cue-match
quality below `research.weak_hit_margin`) ledgers `weak_hit`
and becomes a research goal; strong-hit queries produce none.
The match-quality measure is rehearsal-independent by design
(actr.match_quality): activation margin would hide exactly
this case, because rehearsal inflates activation.

Fix 2b target: with a 1-fetch pulse budget, an existing
unpromoted claim's corroboration fetch happens before a
new-topic goal's fetch.

Fully offline: fake provider + real S4 gate, as in
test_research.py.
"""

import json
import os
import tempfile
import unittest

from rhi_mynd import actr
from rhi_mynd.api import MyndSession
from rhi_mynd.memory import content_hash, tokenize

HARBOR = "harbor lights guide ships safely through fog"
WEAK_QUERY = "harbor quantum telescope"      # quality ~0.37
STRONG_QUERY = "harbor lights guide ships"   # quality 1.0

CLAIM_A = "harbor light guides ships through fog"
CLAIM_B = "harbor light guides ships through fog tonight"
VOLCANO = "volcano basalt cools into dark stone"


def _write_config(home, corpus, allowlist, research_over=None):
    os.makedirs(home, exist_ok=True)
    research = {"search_provider": "fake", "fake_corpus": corpus}
    research.update(research_over or {})
    cfg = {
        "world": {"http_enabled": True, "http_allowlist": allowlist},
        "research": research,
    }
    with open(os.path.join(home, "config.json"), "w", encoding="utf-8") as fh:
        json.dump(cfg, fh)


class V081SessionTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.home = os.path.join(self._tmp.name, "brain")
        self.session = None

    def tearDown(self):
        if self.session is not None:
            self.session.close()
        self._tmp.cleanup()

    def open_session(self, corpus=None, allowlist=None, **kwargs):
        _write_config(self.home, corpus or {}, allowlist or [], **kwargs)
        self.session = MyndSession.open(self.home)
        return self.session

    def _events(self, name):
        return [e for e in self.session.mind.ledger.entries()
                if e["event"] == name]

    def _frag(self, text):
        return self.session.mind.memory.get(content_hash(text))

    def _rehearse_harbor(self, times=12):
        # Hyper-rehearsal: the fragment's base level rises until
        # it clears the retrieval threshold even for queries it
        # only partially matches — the v0.8.0 blind spot.
        for _ in range(times):
            self.session.ingest(HARBOR)


class TestMatchQuality(unittest.TestCase):
    def test_exact_match_scores_one(self):
        session_home = tempfile.TemporaryDirectory()
        self.addCleanup(session_home.cleanup)
        with MyndSession.open(os.path.join(session_home.name, "b")) as s:
            s.ingest(HARBOR)
            frag = s.mind.memory.get(content_hash(HARBOR))
            self.assertEqual(
                actr.match_quality(frag, list(tokenize(STRONG_QUERY))), 1.0)
            self.assertLess(
                actr.match_quality(frag, list(tokenize(WEAK_QUERY))), 0.5)
            self.assertEqual(actr.match_quality(frag, []), 1.0)
            self.assertAlmostEqual(actr.activation_margin(0.25, -1.0), 1.25)


class TestWeakHitGap(V081SessionTest):
    def test_weak_hit_produces_research_goal(self):
        session = self.open_session(
            research_over={"search_provider": "none"})
        self._rehearse_harbor()
        hits = session.ask(WEAK_QUERY)
        self.assertTrue(hits)  # a hit occurred — v0.8.0 stopped here
        weak = self._events("weak_hit")
        self.assertEqual(len(weak), 1)
        self.assertEqual(weak[0]["data"]["query"], WEAK_QUERY)
        self.assertLess(weak[0]["data"]["match_quality"], 0.5)
        self.assertEqual(weak[0]["data"]["weak_hit_margin"], 0.5)
        # The margin is recorded for audit even though quality
        # is the criterion.
        self.assertIn("activation_margin", weak[0]["data"])

        pulse = session.research_pulse()
        goals = session.research_status()["goals"]
        weak_goals = [g for g in goals if g["trigger"] == "weak_hit"]
        self.assertEqual(len(weak_goals), 1)
        self.assertEqual(weak_goals[0]["topic"], WEAK_QUERY)
        self.assertEqual(weak_goals[0]["status"], "open")  # provider none
        self.assertIn(weak_goals[0]["id"], pulse["goals_created"])

    def test_strong_hit_produces_no_gap(self):
        session = self.open_session(
            research_over={"search_provider": "none"})
        self._rehearse_harbor()
        hits = session.ask(STRONG_QUERY)
        self.assertTrue(hits)
        self.assertEqual(self._events("weak_hit"), [])
        session.research_pulse()
        # Other gap triggers (soar_impasse from the rehearsal
        # ingests) may exist; the strong hit itself opens none.
        weak_goals = [g for g in session.research_status()["goals"]
                      if g["trigger"] == "weak_hit"]
        self.assertEqual(weak_goals, [])

    def test_weak_hit_goal_dedupes_on_repeat(self):
        session = self.open_session(
            research_over={"search_provider": "none"})
        self._rehearse_harbor()
        session.ask(WEAK_QUERY)
        session.ask(WEAK_QUERY)
        # Each ask ledgers its own weak_hit record...
        self.assertEqual(len(self._events("weak_hit")), 2)
        session.research_pulse()
        session.research_pulse()
        # ...but they dedupe into a single goal.
        goals = [g for g in session.research_status()["goals"]
                 if g["trigger"] == "weak_hit"]
        self.assertEqual(len(goals), 1)

    def test_weak_hit_margin_zero_disables(self):
        session = self.open_session(
            research_over={"search_provider": "none",
                           "weak_hit_margin": 0})
        self._rehearse_harbor()
        self.assertTrue(session.ask(WEAK_QUERY))
        self.assertEqual(self._events("weak_hit"), [])
        session.research_pulse()
        weak_goals = [g for g in session.research_status()["goals"]
                      if g["trigger"] == "weak_hit"]
        self.assertEqual(weak_goals, [])

    def test_weak_hit_goal_fetches_and_answers(self):
        # End to end: the weak-hit goal fetches corroborating
        # content through the gate and the re-ask is strong.
        corpus = {"https://good.example/harbor":
                  "harbor quantum telescope array tracks harbor lights"}
        session = self.open_session(corpus, ["good.example"])
        self._rehearse_harbor()
        self.assertTrue(session.ask(WEAK_QUERY))
        pulse = session.research_pulse()
        weak_goals = [g for g in session.research_status()["goals"]
                      if g["trigger"] == "weak_hit"]
        self.assertEqual(len(weak_goals), 1)
        self.assertEqual(weak_goals[0]["status"], "done")
        self.assertGreaterEqual(pulse["fetches"], 1)
        hits = session.ask(WEAK_QUERY)
        self.assertTrue(any("quantum telescope array" in h["text"]
                            for h in hits))


class TestCorroborationPriority(V081SessionTest):
    def test_corroboration_fetched_before_new_topic_under_budget(self):
        corpus = {
            "https://a.example/harbor": CLAIM_A,
            "https://b.example/harbor": CLAIM_B,
            "https://c.example/volcano": VOLCANO,
        }
        session = self.open_session(
            corpus, ["a.example", "b.example", "c.example"],
            research_over={"max_fetches_per_pulse": 1,
                           "max_fetches_per_day": 50})
        # Pulse 1: budget 1 fetches source A only; the claim is
        # unpromoted and its goal stays open.
        session.learn("harbor light guides")
        claim = self._frag(CLAIM_A)
        self.assertIsNotNone(claim)
        self.assertEqual(claim.tier, "claim")
        fetched = [e["data"]["url"] for e in self._events("research_fetch")
                   if e["data"]["ok"]]
        self.assertEqual(fetched, ["https://a.example/harbor"])

        # Pulse 2 (owner queues a new topic): the corroboration
        # fetch for the existing claim must win the single
        # budget slot over the new-topic goal.
        session.learn("volcano basalt")
        fetched = [e["data"]["url"] for e in self._events("research_fetch")
                   if e["data"]["ok"]]
        self.assertEqual(fetched, ["https://a.example/harbor",
                                   "https://b.example/harbor"])
        self.assertIsNone(self._frag(VOLCANO))
        self.assertEqual(self._frag(CLAIM_A).tier, "canon_eligible")

        goals = session.research_status()["goals"]
        corroboration = [g for g in goals if g["trigger"] == "corroboration"]
        self.assertEqual(len(corroboration), 1)
        self.assertEqual(corroboration[0]["claim_hash"], claim.hash)
        self.assertEqual(corroboration[0]["status"], "done")
        owner = [g for g in goals if g["topic"] == "volcano basalt"]
        self.assertEqual(owner[0]["status"], "open")  # budget spent

    def test_corroboration_goal_without_source_fails_once(self):
        corpus = {"https://a.example/harbor": CLAIM_A}
        session = self.open_session(
            corpus, ["a.example"],
            research_over={"max_fetches_per_pulse": 5})
        session.learn("harbor light guides")
        self.assertEqual(self._frag(CLAIM_A).tier, "claim")
        session.research_pulse()
        session.research_pulse()
        corroboration = [g for g in session.research_status()["goals"]
                         if g["trigger"] == "corroboration"]
        # One attempt: no independent source exists, and the
        # failed attempt does not re-open on later pulses.
        self.assertEqual(len(corroboration), 1)
        self.assertEqual(corroboration[0]["status"], "failed")
        self.assertEqual(self._frag(CLAIM_A).tier, "claim")


if __name__ == "__main__":
    unittest.main()
