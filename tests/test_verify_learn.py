"""Verify-and-learn tests (v1.1, Stage 2).

B's direction: Mynd should search its catalog to verify things
before answering, learning as it goes so it does not have to
reference back. Gates under test:

- Repeat question: the second answer comes from memory with
  zero fetches and learned-from provenance.
- Planted error: an owner-taught wrong fact is contradicted by
  the catalog, marked contested, and never presented as settled.
- Settled knowledge (canon / corroborated canon-eligible)
  skips the cross-check entirely.
- Catalog disabled: offline behavior unchanged.
"""

from __future__ import annotations

import json
import os
import tempfile
import unittest

from rhi_mynd.api import MyndSession
from rhi_mynd.catalog import load_seed_entries
from rhi_mynd.face import chat_payload

ALL_HOSTS = sorted({e.host for e in load_seed_entries() if e.host})


def _j(obj) -> str:
    return json.dumps(obj)


def _wiki(title, extract):
    return _j({"pages": [{"title": title, "excerpt": extract}]})


def _wb(name, capital, region, income):
    return _j([{"page": 1}, [{"name": name, "capitalCity": capital,
                              "region": {"value": region},
                              "incomeLevel": {"value": income}}]])


FRANCE_FIXTURES = {
    "api.worldbank.org": _wb("France", "Paris",
                             "Europe & Central Asia", "High income"),
    "raw.githubusercontent.com": _j({
        "Government": {
            "Country name": {"conventional short form": {"text": "France"}},
            "Capital": {"name": {"text": "Paris"}}},
        "Geography": {"Location": {"text": "Western Europe"}},
        "People and Society": {"Population": {"text": "68,000,000 (2024 est.)"}}}),
    "api.wikimedia.org": _wiki(
        "France", "Paris is the capital and largest city of France."),
}

BENGALS_FIXTURES = {
    "thesportsdb.com": _j({"teams": [{
        "strTeam": "Cincinnati Bengals", "strLeague": "NFL",
        "strCountry": "United States", "intFormedYear": "1968"}]}),
    "api.wikimedia.org": _wiki(
        "Cincinnati Bengals",
        "The Cincinnati Bengals are a professional American "
        "football team based in Cincinnati, Ohio, founded in 1968."),
}


class VerifyLearnBase(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.home = os.path.join(self._tmp.name, "brain")
        os.makedirs(self.home, exist_ok=True)
        with open(os.path.join(self.home, "config.json"), "w",
                  encoding="utf-8") as fh:
            json.dump({
                "catalog": {"enabled": True, "top_k": 5,
                            "max_fetches_per_ask": 10},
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
        # Controllable clock so successive asks are not swallowed
        # by per-source rate limits (real-time tests would be
        # flaky); advance_clock() moves past every rate window.
        # The organ binds its clock as _now at construction.
        organ._now = lambda: self.clock[0]
        return organ

    def advance_clock(self, seconds=3600.0):
        self.clock[0] += seconds

    def ledger_events(self, name):
        return [e for e in self.session.mind.ledger.entries()
                if e["event"] == name]


class RepeatQuestionTest(VerifyLearnBase):
    def test_second_answer_from_memory_zero_fetches(self):
        self.inject(FRANCE_FIXTURES)
        first = chat_payload(self.session, "what is the capital of France?")
        self.assertFalse(first["abstained"])
        self.assertIn("Paris", first["answer"])
        self.assertTrue(first["catalog_used"])
        fetches_after_first = self.fetch_count[0]
        self.assertGreater(fetches_after_first, 0)

        second = chat_payload(self.session, "what is the capital of France?")
        self.assertFalse(second["abstained"])
        self.assertIn("Paris", second["answer"])
        self.assertEqual(self.fetch_count[0], fetches_after_first,
                         "repeat question must not fetch")
        self.assertEqual(second["crosscheck"]["outcome"], "not_needed")
        learned = [c for c in second["claims"] if c.get("learned_from")]
        self.assertTrue(learned, "answer must carry learned provenance")
        self.assertTrue(any("worldbank" in u or "wikimedia" in u
                            or "githubusercontent" in u
                            for c in learned for u in c["learned_from"]))

    def test_learned_claim_promoted_with_protection(self):
        self.inject(FRANCE_FIXTURES)
        chat_payload(self.session, "what is the capital of France?")
        promoted = self.ledger_events("claim_promoted")
        self.assertTrue(promoted)
        self.assertTrue(promoted[-1]["data"].get("learned_from"))
        frag = self.session.mind.memory.get(promoted[-1]["data"]["hash"])
        self.assertEqual(frag.tier, "canon_eligible")
        self.assertGreater(frag.protection, 0.0)
        self.assertTrue(frag.provenance.get("learned_from"))


class PlantedErrorTest(VerifyLearnBase):
    def test_wrong_fact_contradicted_and_contested(self):
        self.session.ingest(
            "The Cincinnati Bengals were formed in 1950.",
            source="user")
        self.inject(BENGALS_FIXTURES)
        result = chat_payload(
            self.session, "sports team Cincinnati Bengals formed")
        self.assertEqual(result["crosscheck"]["outcome"], "contradicted")
        self.assertIn("disagree", result["answer"])
        self.assertIn("1968", result["answer"])
        contested_hash = result["crosscheck"]["memory_hash"]
        frag = self.session.mind.memory.get(contested_hash)
        self.assertTrue(frag.contested)
        # The wrong fact is never the settled lead.
        lead = result["claims"][0]
        self.assertNotEqual(lead["hash"], contested_hash)
        self.assertIn("1968", lead["text"])
        events = self.ledger_events("claim_contested")
        self.assertTrue(any(
            e["data"].get("trigger") == "catalog_crosscheck"
            for e in events))

    def test_correct_fact_corroborated(self):
        self.session.ingest(
            "The Cincinnati Bengals were formed in 1968.",
            source="user")
        self.inject(BENGALS_FIXTURES)
        result = chat_payload(
            self.session, "sports team Cincinnati Bengals formed")
        self.assertEqual(result["crosscheck"]["outcome"], "corroborated")
        self.assertIn("1968", result["answer"])
        self.assertIn("Cross-checked", result["uncertainty"])


class OfflineUnchangedTest(VerifyLearnBase):
    def test_catalog_disabled_no_fetches(self):
        with open(os.path.join(self.home, "config.json"), "w",
                  encoding="utf-8") as fh:
            json.dump({"catalog": {"enabled": False}}, fh)
        self.session.close()
        self.session = MyndSession.open(self.home)
        self.session.ingest("The face audit marker is violet.",
                            source="user")
        result = chat_payload(
            self.session, "What color is the face audit marker?")
        self.assertFalse(result["abstained"])
        self.assertIn("violet", result["answer"])
        self.assertEqual(result["crosscheck"]["outcome"],
                         "catalog_disabled")
        self.assertFalse(result["catalog_used"])


class CanonDemotionTest(VerifyLearnBase):
    def test_corroborated_claim_demotes_conflicting_canon(self):
        # Learn France=Paris, canonize it by hand (owner-style),
        # then a corroborated catalog claim for a different
        # capital must demote it. Simulated by re-pointing the
        # learned claim's structured value after canonization.
        self.inject(FRANCE_FIXTURES)
        chat_payload(self.session, "what is the capital of France?")
        promoted = self.ledger_events("claim_promoted")
        self.assertTrue(promoted)
        canon_hash = promoted[-1]["data"]["hash"]
        canon = self.session.mind.memory.get(canon_hash)
        canon.canon = True
        canon.canon_provisional = False
        # Corroborated contradicting claim: two independent
        # sources now say Lyon (fixture swap), same subject+
        # predicate, different value.
        lyon = {
            "api.worldbank.org": _wb("France", "Lyon",
                                     "Europe & Central Asia",
                                     "High income"),
            "raw.githubusercontent.com": _j({
                "Government": {
                    "Country name": {"conventional short form":
                                     {"text": "France"}},
                    "Capital": {"name": {"text": "Lyon"}}},
                "Geography": {"Location": {"text": "Western Europe"}},
                "People and Society": {"Population":
                                       {"text": "68,000,000 (2024 est.)"}}}),
            "api.wikimedia.org": _wiki(
                "France", "Lyon is the capital and largest city "
                          "of France."),
        }
        self.inject(lyon)
        self.advance_clock()
        # Fresh claim text differs (Lyon), so it ingests as a new
        # claim and evaluates against the canon.
        self.session.ask_catalog("what is the capital of France?")
        canon = self.session.mind.memory.get(canon_hash)
        self.assertTrue(canon.contested)
        self.assertTrue(canon.stale)
        events = self.ledger_events("canon_contested")
        self.assertTrue(events)
        self.assertIn(canon_hash,
                      {e["data"]["canon_hash"] for e in events})


if __name__ == "__main__":
    unittest.main()
