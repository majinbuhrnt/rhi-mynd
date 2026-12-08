"""v1.5.4 catalog fixes: person/incumbent binding and
definition summary follow (B's 2026-12-04 field failures).

B's field test: "who is the current president" answered
weakly — the lead claim did not bind person + office +
current. Definition questions need a one-sentence summary
lead. Fixtures only, no network.
"""

from __future__ import annotations

import json
import os
import tempfile
import unittest

from rhi_mynd.catalog import CatalogOrgan, _order_claims
from rhi_mynd.lattice import WorldPolicy
from rhi_mynd.research import ResearchOrgan
from rhi_mynd.shape import (
    claim_answers_shape,
    classify,
    incumbent_bound,
    is_definitional,
)
from rhi_mynd.store import Store
from rhi_mynd.world import WorldInterface
from rhi_mynd.catalog import load_seed_entries

ALL_HOSTS = sorted({e.host for e in load_seed_entries() if e.host})


def _claim(text, source="wikipedia_search", tier="reference",
           corroboration="single_source", predicate="summary",
           subject="", value="", hash_="h1"):
    return {"text": text, "source": source,
            "source_name": source, "tier": tier,
            "corroboration": corroboration,
            "url": f"https://example.org/{hash_}",
            "hash": hash_, "subject": subject,
            "predicate": predicate, "value": value or text,
            "_title_like": False}


PRESIDENT_Q = "who is the current president of the United States"
BOUND = ("Donald Trump is the 47th and current president "
         "of the United States.")
GENERIC = ("The president of the United States is the head "
           "of state and head of government.")


class IncumbentBindingTest(unittest.TestCase):
    def test_bound_claim_answers_shape(self):
        info = classify(PRESIDENT_Q)
        self.assertEqual(info["shape"], "person")
        self.assertTrue(claim_answers_shape(info, BOUND))
        self.assertTrue(incumbent_bound(info, BOUND))

    def test_generic_office_description_does_not_answer(self):
        info = classify(PRESIDENT_Q)
        self.assertFalse(claim_answers_shape(info, GENERIC))
        self.assertFalse(incumbent_bound(info, GENERIC))

    def test_passive_office_holding_binds(self):
        # "the presidency is held by X" / "X holds the office"
        # bind person+office; present tense is currency.
        info = classify(PRESIDENT_Q)
        for text in ("The presidency is held by Donald Trump.",
                     "Donald Trump holds the office of "
                     "president."):
            self.assertTrue(claim_answers_shape(info, text),
                            text)
            self.assertTrue(incumbent_bound(info, text), text)
        past = "The presidency was held by Joe Biden."
        self.assertFalse(incumbent_bound(info, past))
        meeting = "The president met Chancellor Scholz " \
                  "in Berlin."
        self.assertFalse(claim_answers_shape(info, meeting))

    def test_bound_claim_leads_ordering(self):
        info = classify(PRESIDENT_Q)
        bound = _claim(BOUND, corroboration="single_source",
                       hash_="bound")
        generic = _claim(GENERIC, corroboration="corroborated",
                         hash_="generic")
        ordered = _order_claims([generic, bound], PRESIDENT_Q,
                                shape_info=info)
        self.assertEqual(ordered[0]["hash"], "bound")

    def test_title_form_binds(self):
        info = classify(PRESIDENT_Q)
        self.assertTrue(claim_answers_shape(
            info, "President Donald Trump addressed the nation."))

    def test_past_holder_binds_without_currency(self):
        # A past holder answers a past question, and does
        # NOT answer a current-office question (v1.5.4
        # live gate: "held by Mao Zedong" is related
        # material for "current president").
        text = "Joe Biden was the 46th president of the United States."
        past = classify("who was the 46th president of "
                        "the United States")
        self.assertTrue(claim_answers_shape(past, text))
        info = classify(PRESIDENT_Q)
        self.assertFalse(claim_answers_shape(info, text))
        self.assertFalse(incumbent_bound(info, text))
        # The current holder outranks the past holder.
        current = _claim(BOUND, hash_="current")
        past = _claim(text, hash_="past")
        ordered = _order_claims([past, current], PRESIDENT_Q,
                                shape_info=info)
        self.assertEqual(ordered[0]["hash"], "current")


class DefinitionSummaryTest(unittest.TestCase):
    Q = "what is entropy"
    DEFINITIONAL = ("Entropy is a measure of disorder in a "
                    "thermodynamic system.")
    TOPICAL = "Entropy appears in thermodynamics textbooks."

    def test_definitional_detection(self):
        info = classify(self.Q)
        self.assertEqual(info["shape"], "definition")
        self.assertTrue(is_definitional(info, self.DEFINITIONAL))
        self.assertFalse(is_definitional(info, self.TOPICAL))

    def test_definition_leads_ordering(self):
        info = classify(self.Q)
        definitional = _claim(self.DEFINITIONAL,
                              corroboration="single_source",
                              hash_="def")
        topical = _claim(self.TOPICAL,
                         corroboration="corroborated",
                         hash_="topic")
        ordered = _order_claims([topical, definitional], self.Q,
                                shape_info=info)
        self.assertEqual(ordered[0]["hash"], "def")


class PresidentOrganTest(unittest.TestCase):
    """End to end with fixtures: the search snippet does
    not bind the incumbent, so the summary follow fetches
    the office page intro, and the bound claim leads."""

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.home = os.path.join(self._tmp.name, "brain")
        self.store = Store(self.home)
        self.mind = self.store.open()

    def tearDown(self):
        self.store.release_lock()
        self._tmp.cleanup()

    def test_president_question_binds_incumbent(self):
        search = json.dumps({"pages": [{
            "title": "President of the United States",
            "excerpt": GENERIC}]})
        intro = json.dumps({"query": {"pages": {"1": {
            "extract": GENERIC + " " + BOUND}}}})

        def fetch(url, triggered_by):
            if "w/api.php" in url:
                return True, intro, "fixture"
            if "api.wikimedia.org" in url:
                return True, search, "fixture"
            return False, None, "no fixture for host"

        policy = WorldPolicy(
            inbox_roots=[os.path.join(self.home, "inbox")],
            outbox_dir=os.path.join(self.home, "outbox"),
            http_enabled=True, http_allowlist=list(ALL_HOSTS))
        world = WorldInterface(self.home, policy, self.mind.gate,
                               self.mind.ledger)
        world.ensure_dirs()
        research = ResearchOrgan(self.mind, world, config={})
        organ = CatalogOrgan(
            self.mind, world, research, self.home,
            config={"enabled": True, "top_k": 5,
                    "max_fetches_per_ask": 10},
            fetcher=fetch, now_fn=lambda: 1000.0)
        result = organ.ask_catalog(PRESIDENT_Q)
        self.assertFalse(result["abstained"], result["answer"])
        self.assertIn("Donald Trump", result["claims"][0]["text"])

    def _two_office_organ(self):
        search = json.dumps({"pages": [
            {"title": "President of Ireland",
             "excerpt": "The President of Ireland is the "
                        "head of state of Ireland."},
            {"title": "President of the United States",
             "excerpt": GENERIC}]})
        intros = {
            "Ireland": (
                "The President of Ireland is the head of "
                "state of Ireland. The incumbent president "
                "is Catherine Connolly, who has served "
                "since 11 November 2025."),
            "United":
                GENERIC + " " + BOUND}

        def fetch(url, triggered_by):
            if "w/api.php" in url:
                for key, extract in intros.items():
                    if key in url:
                        return True, json.dumps(
                            {"query": {"pages": {"1": {
                                "extract": extract}}}}), \
                            "fixture"
                return False, None, "no intro fixture"
            if "api.wikimedia.org" in url:
                return True, search, "fixture"
            return False, None, "no fixture for host"

        policy = WorldPolicy(
            inbox_roots=[os.path.join(self.home, "inbox")],
            outbox_dir=os.path.join(self.home, "outbox"),
            http_enabled=True, http_allowlist=list(ALL_HOSTS))
        world = WorldInterface(self.home, policy, self.mind.gate,
                               self.mind.ledger)
        world.ensure_dirs()
        research = ResearchOrgan(self.mind, world, config={})
        return CatalogOrgan(
            self.mind, world, research, self.home,
            config={"enabled": True, "top_k": 5,
                    "max_fetches_per_ask": 10},
            fetcher=fetch, now_fn=lambda: 1000.0)

    def test_unnamed_country_surfaces_office_ambiguity(self):
        # v1.5.4 live-gate find: "who is the current
        # president" fetched Ireland first and led with
        # its incumbent — sourced-but-wrong for a US asker.
        # With no country named, every bound incumbent is
        # named and the ambiguity leads.
        organ = self._two_office_organ()
        result = organ.ask_catalog("who is the current president")
        self.assertFalse(result["abstained"], result["answer"])
        kinds = [a.get("kind") for a in result["ambiguities"]]
        self.assertIn("office_unspecified", kinds)
        self.assertIn("depends on the country",
                      result["answer"])
        self.assertIn("Donald Trump", result["answer"])
        self.assertIn("Catherine Connolly", result["answer"])
        self.assertEqual([], result["disagreements"])

    def test_named_country_prefers_that_office(self):
        organ = self._two_office_organ()
        result = organ.ask_catalog(PRESIDENT_Q)
        self.assertFalse(result["abstained"], result["answer"])
        self.assertIn("Donald Trump", result["claims"][0]["text"])
        self.assertNotIn("office_unspecified",
                         [a.get("kind")
                          for a in result["ambiguities"]])


class ClaimLostReaddTest(unittest.TestCase):
    """A claim pruned by its own ingest pulse is re-added
    with protection so it survives to evaluation (v1.5.4
    live gate: the Bengals founding claim pruned itself
    and the question abstained despite a fetched answer)."""

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.home = os.path.join(self._tmp.name, "brain")
        self.store = Store(self.home)
        self.mind = self.store.open()

    def tearDown(self):
        self.store.release_lock()
        self._tmp.cleanup()

    def test_pruned_claim_readded_with_protection(self):
        from rhi_mynd.memory import content_hash
        policy = WorldPolicy(
            inbox_roots=[os.path.join(self.home, "inbox")],
            outbox_dir=os.path.join(self.home, "outbox"),
            http_enabled=False, http_allowlist=[])
        world = WorldInterface(self.home, policy, self.mind.gate,
                               self.mind.ledger)
        world.ensure_dirs()
        research = ResearchOrgan(self.mind, world, config={})
        text = ("List of Cincinnati Bengals seasons: The "
                "Cincinnati Bengals franchise was founded "
                "in 1968.")
        real_ingest = self.mind.ingest

        def pruning_ingest(chunk, kind="text"):
            result = real_ingest(chunk, kind=kind)
            # Simulate the ingest pulse pruning the new
            # fragment before evaluation.
            self.mind.memory._fragments.pop(
                content_hash(chunk), None)
            return result

        self.mind.ingest = pruning_ingest
        try:
            rows = research.ingest_claim_text(
                text, "https://en.wikipedia.org/wiki/x", None)
        finally:
            self.mind.ingest = real_ingest
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["merged"],
                         "readded_after_prune")
        frag = self.mind.memory.get(rows[0]["hash"])
        self.assertIsNotNone(frag)
        self.assertEqual(frag.tier, "claim")
        self.assertGreater(frag.protection, 0.0)
        events = [e["event"] for e in self.mind.ledger.entries()]
        self.assertIn("claim_lost", events)


class RarestTermOrderingTest(unittest.TestCase):
    """The lead carries the query's rarest term (v1.5.4
    live gate: a Federal Register data-access rule led a
    climate-data answer because it overlapped the common
    terms government/data while missing climate)."""

    def _claim(self, text, tier="primary", source="fr"):
        return {"text": text, "corroboration": "single_source",
                "tier": tier, "source": source,
                "hash": text[:12], "predicate": "title",
                "subject": ""}

    def test_climate_claim_leads_over_common_term_overlap(self):
        from rhi_mynd.catalog import _order_claims
        off_topic = self._claim(
            "Provisions Pertaining to Preventing Access to "
            "U.S. Sensitive Personal Data and "
            "Government-Related Data by Countries of "
            "Concern (Proposed Rule, 2024-10-29)")
        climate = self._claim(
            "Request for Information To Identify Barriers "
            "to Planning for Climate Resilience in U.S. "
            "Ports (Notice, 2024-07-15)")
        ordered = _order_claims(
            [off_topic, climate],
            "government dataset climate data")
        self.assertIs(ordered[0], climate)


class DefinitionOrganTest(unittest.TestCase):
    """End to end: a topical snippet triggers the summary
    follow, and the definitional sentence leads."""

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.home = os.path.join(self._tmp.name, "brain")
        self.store = Store(self.home)
        self.mind = self.store.open()

    def tearDown(self):
        self.store.release_lock()
        self._tmp.cleanup()

    def test_definition_question_leads_with_summary(self):
        search = json.dumps({"pages": [{
            "title": "Entropy",
            "excerpt": "Entropy appears in thermodynamics "
                       "textbooks and lectures."}]})
        intro = json.dumps({"query": {"pages": {"1": {
            "extract": "Entropy is a scientific concept. "
                       "Entropy is a measure of disorder in a "
                       "thermodynamic system."}}}})

        def fetch(url, triggered_by):
            if "w/api.php" in url:
                return True, intro, "fixture"
            if "api.wikimedia.org" in url:
                return True, search, "fixture"
            return False, None, "no fixture for host"

        policy = WorldPolicy(
            inbox_roots=[os.path.join(self.home, "inbox")],
            outbox_dir=os.path.join(self.home, "outbox"),
            http_enabled=True, http_allowlist=list(ALL_HOSTS))
        world = WorldInterface(self.home, policy, self.mind.gate,
                               self.mind.ledger)
        world.ensure_dirs()
        research = ResearchOrgan(self.mind, world, config={})
        organ = CatalogOrgan(
            self.mind, world, research, self.home,
            config={"enabled": True, "top_k": 5,
                    "max_fetches_per_ask": 10},
            fetcher=fetch, now_fn=lambda: 1000.0)
        result = organ.ask_catalog("what is entropy")
        self.assertFalse(result["abstained"], result["answer"])
        self.assertIn("measure of disorder",
                      result["claims"][0]["text"])


if __name__ == "__main__":
    unittest.main()
