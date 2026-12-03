"""Sleep-time canon re-verification tests (v1.3, Change 1).

Gates under test:
- planted-stale: a canon whose catalog answer changed is
  flagged contested + stale during consolidation, with the
  full ledger trail (canon_reverify_conflict + canon_contested
  trigger sleep_reverification), never deleted.
- planted-true: an unchanged canon's verified_at refreshes,
  with no false contest.
- budget: 10 due canons, budget 3 -> exactly 3 attempts per
  sleep, deterministic oldest-first order; unresolved
  attempts back off instead of retrying every sleep.
- owner ratification wins: ratify() reaffirms a contested
  canon (canon_reaffirmed), clearing contested/stale.
- catalog disabled: the pass is skipped and reported; no
  re-verification events are ledgered.
- a single-source contradiction does not contest a canon
  (unresolved: unconfirmed_contradiction).
"""

from __future__ import annotations

import json
import os
import tempfile
import unittest
from datetime import datetime, timedelta, timezone

from rhi_mynd.api import MyndSession
from rhi_mynd.consolidation import canon_verification_query


def _j(obj) -> str:
    return json.dumps(obj)


def _wiki(title, extract):
    return _j({"pages": [{"title": title, "excerpt": extract}]})


def _wb(name, capital):
    return _j([{"page": 1}, [{"name": name, "capitalCity": capital,
                              "region": {"value": "Europe"},
                              "incomeLevel": {"value": "High income"}}]])


def _cia(capital):
    return _j({
        "Government": {
            "Country name": {"conventional short form": {"text": "France"}},
            "Capital": {"name": {"text": capital}}},
        "Geography": {"Location": {"text": "Western Europe"}},
        "People and Society": {"Population": {"text": "68,000,000 (2024 est.)"}}})


PARIS = {
    "api.worldbank.org": _wb("France", "Paris"),
    "raw.githubusercontent.com": _cia("Paris"),
    "api.wikimedia.org": _wiki(
        "France", "Paris is the capital and largest city of France."),
}
LYON = {
    "api.worldbank.org": _wb("France", "Lyon"),
    "raw.githubusercontent.com": _cia("Lyon"),
    "api.wikimedia.org": _wiki(
        "France", "Lyon is the capital and largest city of France."),
}

OLD = "2026-01-01T00:00:00+00:00"
NOW = datetime(2026, 3, 1, tzinfo=timezone.utc)  # 59 days after OLD


class ReverifyBase(unittest.TestCase):
    catalog_enabled = True

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.home = os.path.join(self._tmp.name, "brain")
        os.makedirs(self.home, exist_ok=True)
        with open(os.path.join(self.home, "config.json"), "w",
                  encoding="utf-8") as fh:
            json.dump({
                "catalog": {"enabled": self.catalog_enabled,
                            "top_k": 5, "max_fetches_per_ask": 10},
                "research": {"max_fetches_per_day": 1000},
            }, fh)
        self.session = MyndSession.open(self.home)
        self.fetch_count = [0]
        import time as _time
        self.clock = [_time.time()]

    def tearDown(self):
        self.session.close()
        self._tmp.cleanup()

    def inject(self, fixtures):
        def fetch(url, triggered_by):
            for key in sorted(fixtures, key=len, reverse=True):
                if key in url:
                    self.fetch_count[0] += 1
                    return True, fixtures[key], "fixture"
            return False, None, "no fixture for host"
        organ = self.session._catalog_organ()
        organ.fetcher = fetch
        organ._now = lambda: self.clock[0]
        return organ

    def advance_clock(self, seconds=3600.0):
        self.clock[0] += seconds

    def events(self, name):
        return [e for e in self.session.mind.ledger.entries()
                if e["event"] == name]

    def make_paris_canon(self):
        """Learn France=Paris from the fixture catalog and
        canonize it with an old verification clock."""
        self.inject(PARIS)
        result = self.session.ask_catalog(
            "what is the capital of France?")
        self.assertFalse(result["abstained"])
        promoted = self.events("claim_promoted")
        self.assertTrue(promoted)
        canon_hash = promoted[-1]["data"]["hash"]
        canon = self.session.mind.memory.get(canon_hash)
        canon.canon = True
        canon.canon_provisional = False
        if canon.provenance is None:
            canon.provenance = {}
        canon.provenance["verified_at"] = OLD
        return canon


class PlantedTrueTest(ReverifyBase):
    def test_unchanged_fact_refreshes_verified_at(self):
        canon = self.make_paris_canon()
        self.advance_clock()
        result = self.session.consolidate(now=NOW)
        self.assertEqual(result["reverify_attempted"], 1)
        self.assertIn(canon.hash, result["reverified"])
        canon = self.session.mind.memory.get(canon.hash)
        self.assertFalse(canon.contested)
        self.assertFalse(canon.stale)
        self.assertEqual(canon.provenance["verified_at"],
                         NOW.isoformat())
        self.assertEqual(canon.provenance["verified_by"],
                         "sleep_reverification")
        events = self.events("canon_reverified")
        self.assertEqual(len(events), 1)
        self.assertEqual(events[0]["data"]["hash"], canon.hash)
        self.assertEqual(self.events("canon_reverify_conflict"), [])

    def test_fresh_canon_not_due(self):
        canon = self.make_paris_canon()
        canon.provenance["verified_at"] = (
            NOW - timedelta(days=5)).isoformat()
        result = self.session.consolidate(now=NOW)
        self.assertEqual(result["reverify_attempted"], 0)
        self.assertEqual(self.events("canon_reverified"), [])


class PlantedStaleTest(ReverifyBase):
    def test_changed_answer_flags_contested_with_trail(self):
        canon = self.make_paris_canon()
        self.inject(LYON)
        self.advance_clock()
        result = self.session.consolidate(now=NOW)
        self.assertEqual(result["reverify_attempted"], 1)
        self.assertIn(canon.hash, result["reverify_conflicts"])
        canon = self.session.mind.memory.get(canon.hash)
        self.assertTrue(canon.contested)
        self.assertTrue(canon.stale)
        self.assertTrue(canon.canon)  # flagged, never deleted
        conflicts = self.events("canon_reverify_conflict")
        self.assertEqual(len(conflicts), 1)
        self.assertEqual(conflicts[0]["data"]["hash"], canon.hash)
        contested = [e for e in self.events("canon_contested")
                     if e["data"].get("trigger")
                     == "sleep_reverification"]
        self.assertEqual(len(contested), 1)
        self.assertEqual(contested[0]["data"]["canon_hash"],
                         canon.hash)

    def test_owner_ratification_wins_over_contest(self):
        canon = self.make_paris_canon()
        self.inject(LYON)
        self.advance_clock()
        self.session.consolidate(now=NOW)
        canon = self.session.mind.memory.get(canon.hash)
        self.assertTrue(canon.contested)
        result = self.session.ratify(canon.hash[:12])
        self.assertEqual(result["effect"], "canon_reaffirmed")
        canon = self.session.mind.memory.get(canon.hash)
        self.assertFalse(canon.contested)
        self.assertFalse(canon.stale)
        self.assertEqual(canon.provenance["verified_by"],
                         "owner_ratification")
        self.assertTrue(canon.canon)


class BudgetTest(ReverifyBase):
    def _make_canons(self, count=10):
        mind = self.session.mind
        canons = []
        for i in range(count):
            text = f"The capital of Land{i} is City{i}."
            frag = mind.memory.add(text, kind="catalog_claim")
            frag.canon = True
            frag.canon_provisional = False
            frag.provenance = {
                "catalog_subject": f"Land{i}",
                "catalog_predicate": "capital",
                "catalog_value": f"City{i}",
                # oldest first: Land0 verified longest ago
                "verified_at": (NOW - timedelta(days=60 + i)).isoformat(),
            }
            canons.append(frag)
        return canons

    def test_budget_three_of_ten_deterministic_and_backoff(self):
        canons = self._make_canons(10)
        calls = []

        def fake_ask(question):
            calls.append(question)
            return {"abstained": True, "claims": []}

        mind = self.session.mind
        result = mind.consolidate(now=NOW, catalog_ask=fake_ask)
        self.assertEqual(result["reverify_attempted"], 3)
        # oldest verification first: Land9 (69d), Land8, Land7
        self.assertEqual(calls, ["what is the capital of Land9?",
                                 "what is the capital of Land8?",
                                 "what is the capital of Land7?"])
        self.assertEqual(len(result["reverify_unresolved"]), 3)
        # backoff: the next sleep checks the NEXT three, not
        # the backed-off ones again
        calls.clear()
        result2 = mind.consolidate(now=NOW, catalog_ask=fake_ask)
        self.assertEqual(result2["reverify_attempted"], 3)
        self.assertEqual(calls, ["what is the capital of Land6?",
                                 "what is the capital of Land5?",
                                 "what is the capital of Land4?"])
        # after the backoff window the oldest are due again
        calls.clear()
        later = NOW + timedelta(days=8)
        result3 = mind.consolidate(now=later, catalog_ask=fake_ask)
        self.assertEqual(result3["reverify_attempted"], 3)
        self.assertEqual(calls[0], "what is the capital of Land9?")
        # attempts ledgered with the backoff recorded
        unresolved = self.events("canon_reverify_unresolved")
        self.assertEqual(len(unresolved), 9)
        self.assertTrue(all(e["data"]["reason"] == "catalog_abstained"
                            for e in unresolved))
        self.assertTrue(all(e["data"]["backoff_days"] == 7.0
                            for e in unresolved))


class UnconfirmedContradictionTest(ReverifyBase):
    def test_single_source_contradiction_does_not_contest(self):
        mind = self.session.mind
        frag = mind.memory.add(
            "The capital of France is Paris.", kind="catalog_claim")
        frag.canon = True
        frag.canon_provisional = False
        frag.provenance = {
            "catalog_subject": "France", "catalog_predicate": "capital",
            "catalog_value": "Paris", "verified_at": OLD,
        }

        def fake_ask(question):
            return {"abstained": False, "claims": [{
                "text": "France: capital Lyon", "subject": "France",
                "predicate": "capital", "value": "Lyon",
                "hash": "0" * 64, "corroboration": "single_source",
                "url": "https://example.org/france",
                "source": "example_source",
            }]}

        result = mind.consolidate(now=NOW, catalog_ask=fake_ask)
        self.assertEqual(result["reverify_attempted"], 1)
        self.assertEqual(result["reverify_conflicts"], [])
        self.assertEqual(result["reverify_unresolved"], [frag.hash])
        frag = mind.memory.get(frag.hash)
        self.assertFalse(frag.contested)
        unresolved = self.events("canon_reverify_unresolved")
        self.assertEqual(unresolved[0]["data"]["reason"],
                         "unconfirmed_contradiction")

    def test_owner_taught_canon_conflict_only_flags(self):
        mind = self.session.mind
        frag = mind.memory.add(
            "The capital of France is Paris.", kind="user")
        frag.canon = True
        frag.canon_provisional = False
        frag.provenance = None  # never verified: due immediately

        def fake_ask(question):
            return {"abstained": False, "claims": [{
                "text": "Lyon is the capital of France.",
                "subject": "France", "predicate": "capital",
                "value": "Lyon", "hash": "1" * 64,
                "corroboration": "corroborated",
                "url": "https://example.org/france",
                "source": "example_source",
            }]}

        result = mind.consolidate(now=NOW, catalog_ask=fake_ask)
        self.assertIn(frag.hash, result["reverify_conflicts"])
        frag = mind.memory.get(frag.hash)
        self.assertTrue(frag.contested)
        self.assertTrue(frag.canon)
        conflicts = self.events("canon_reverify_conflict")
        self.assertTrue(conflicts[0]["data"]["owner_taught"])
        # owner ratification still wins
        out = self.session.ratify(frag.hash[:12])
        self.assertEqual(out["effect"], "canon_reaffirmed")
        frag = mind.memory.get(frag.hash)
        self.assertFalse(frag.contested)


class CatalogDisabledTest(ReverifyBase):
    catalog_enabled = False

    def test_pass_skipped_and_reported(self):
        mind = self.session.mind
        frag = mind.memory.add(
            "The capital of France is Paris.", kind="user")
        frag.canon = True
        frag.canon_provisional = False
        result = self.session.consolidate(now=NOW)
        self.assertEqual(result["reverify_attempted"], 0)
        self.assertEqual(result["reverify_skipped"],
                         "catalog_unavailable")
        self.assertEqual(self.events("canon_reverified"), [])
        self.assertEqual(self.events("canon_reverify_conflict"), [])
        self.assertEqual(self.events("canon_reverify_unresolved"), [])


class VerificationQueryTest(unittest.TestCase):
    def test_structured_predicate_templates(self):
        class F:
            text = "anything"
            provenance = {"catalog_subject": "France",
                          "catalog_predicate": "capital",
                          "catalog_value": "Paris"}
        self.assertEqual(canon_verification_query(F()),
                         "what is the capital of France?")

    def test_text_fallback(self):
        class F:
            text = "The Cincinnati Bengals were formed in 1968."
            provenance = None
        self.assertEqual(canon_verification_query(F()),
                         "when was Cincinnati Bengals formed?")

    def test_text_capital_form(self):
        class F:
            text = "The capital of France is Paris."
            provenance = None
        self.assertEqual(canon_verification_query(F()),
                         "what is the capital of France?")


if __name__ == "__main__":
    unittest.main()
