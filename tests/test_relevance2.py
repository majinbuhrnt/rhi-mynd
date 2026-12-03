"""Relevance II tests (v1.2): disagreement surfacing, entity
disambiguation, answer composition, dated-artifact shape.

v1.1 gated whether a claim answers. v1.2 governs how passing
claims compose: competing attributions surface as
disagreements (Bell vs Reis), same-name different entities
are disambiguated or named ambiguous (Bengals 1937 vs 1968),
answers lead with substantive claims over title fragments,
and daily-item questions require a dated claim (the APOD
residual).
"""

from __future__ import annotations

import json
import os
import tempfile
import unittest

from rhi_mynd.catalog import (
    CatalogOrgan,
    _order_claims,
    _shape_disagreement,
    _title_like,
    load_seed_entries,
)
from rhi_mynd.lattice import WorldPolicy
from rhi_mynd.research import ResearchOrgan
from rhi_mynd.shape import (
    attribution_persons,
    claim_answers_shape,
    classify,
    founding_years,
    lifespan_kind,
    quantity_values,
)
from rhi_mynd.store import Store
from rhi_mynd.world import WorldInterface

ALL_HOSTS = sorted({e.host for e in load_seed_entries() if e.host})


def _j(obj) -> str:
    return json.dumps(obj)


def _wiki(title, extract):
    return _j({"pages": [{"title": title, "excerpt": extract}]})


def _ddg(heading, abstract):
    return _j({"Heading": heading, "AbstractText": abstract,
               "AbstractSource": "Wikipedia"})


class OrganCase(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.home = os.path.join(self._tmp.name, "brain")
        self.store = Store(self.home)
        self.mind = self.store.open()

    def tearDown(self):
        self.store.release_lock()
        self._tmp.cleanup()

    def make_organ(self, fixtures, now_fn=lambda: 1000.0):
        def fetch(url, triggered_by):
            for key in sorted(fixtures, key=len, reverse=True):
                if key in url:
                    return True, fixtures[key], "fixture"
            return False, None, "no fixture for host"
        policy = WorldPolicy(
            inbox_roots=[os.path.join(self.home, "inbox")],
            outbox_dir=os.path.join(self.home, "outbox"),
            http_enabled=True, http_allowlist=list(ALL_HOSTS))
        world = WorldInterface(self.home, policy, self.mind.gate,
                               self.mind.ledger)
        world.ensure_dirs()
        research = ResearchOrgan(self.mind, world,
                                 config={"max_fetches_per_day": 1000})
        return CatalogOrgan(
            self.mind, world, research, self.home,
            config={"enabled": True, "top_k": 5,
                    "max_fetches_per_ask": 10},
            fetcher=fetch, now_fn=now_fn)

    def events(self, name):
        return [e for e in self.mind.ledger.entries()
                if e["event"] == name]


class DatedArtifactTest(OrganCase):
    def test_classify_and_gate(self):
        info = classify("nasa astronomy picture of the day",
                        today="2026-12-03")
        self.assertEqual(info["shape"], "dated_artifact")
        self.assertTrue(claim_answers_shape(
            info,
            "The Orion Nebula in Gas and Dust (2026-12-03): "
            "Few cosmic vistas excite the imagination.",
            subject="The Orion Nebula in Gas and Dust",
            predicate="astronomy picture", value="2026-12-03"))
        self.assertFalse(claim_answers_shape(
            info,
            "Astronomy Picture of the Day is a website "
            "provided by NASA and Michigan Technological "
            "University."))
        # Stale: dated, but outside the asked window.
        self.assertFalse(claim_answers_shape(
            info, "The Orion Nebula (2026-11-20): a picture.",
            subject="The Orion Nebula",
            predicate="astronomy picture", value="2026-11-20"))
        # Yesterday still answers (publication lag).
        self.assertTrue(claim_answers_shape(
            info, "The Orion Nebula (2026-12-02): a picture.",
            subject="The Orion Nebula",
            predicate="astronomy picture", value="2026-12-02"))
        # Generic recency does not trigger the dated gate.
        self.assertNotEqual(
            classify("latest earthquake magnitude")["shape"],
            "dated_artifact")

    def test_apod_undated_fallback_abstains(self):
        organ = self.make_organ({
            "api.wikimedia.org": _wiki(
                "Astronomy Picture of the Day",
                "Astronomy Picture of the Day is a website "
                "provided by NASA and Michigan Technological "
                "University."),
            # api.nasa.gov deliberately unfixtured.
        })
        result = organ.ask_catalog("nasa astronomy picture of the day")
        self.assertTrue(result["abstained"])
        self.assertEqual(result["shape_gate"]["shape"],
                         "dated_artifact")
        self.assertIn("dated item asked for", result["answer"])

    def test_apod_dated_answer_passes(self):
        organ = self.make_organ({
            "api.nasa.gov": _j({
                "title": "The Orion Nebula in Gas and Dust",
                "date": "2026-12-03",
                "explanation": "Few cosmic vistas excite the "
                               "imagination like the Orion "
                               "Nebula, featured in today's "
                               "astronomy picture."}),
        }, now_fn=lambda: 1764720000.0)  # 2025-12-03 UTC-ish
        result = organ.ask_catalog("nasa astronomy picture of the day")
        self.assertFalse(result["abstained"])
        self.assertIn("2026-12-03", result["answer"])


class AttributionTest(unittest.TestCase):
    def test_role_binding(self):
        info = classify("who invented the telephone?")
        bell = attribution_persons(
            info, "Alexander Graham Bell invented the first "
                  "practical telephone in 1876.")
        self.assertEqual([r["surname"] for r in bell], ["bell"])
        # Mentioned-but-not-attributed: Watson built the
        # receiver; the invention is Bell's in this claim.
        mixed = attribution_persons(
            info, "Bell invented the telephone; his assistant "
                  "Thomas Watson built the first receiver.")
        self.assertEqual([r["surname"] for r in mixed], ["bell"])
        reis = attribution_persons(
            info, "Johann Philipp Reis is credited with "
                  "inventing the first telephone.")
        self.assertEqual([r["surname"] for r in reis], ["reis"])

    def test_founding_years_and_lifespan(self):
        self.assertEqual(
            founding_years("formed in 1937 and folded in 1941"),
            {"1937"})
        self.assertEqual(
            founding_years("founded by Paul Brown in 1968"),
            {"1968"})
        self.assertEqual(lifespan_kind("1937–1941 team"), "closed")
        self.assertEqual(lifespan_kind("1968–present"), "open")
        self.assertEqual(
            lifespan_kind("formed in 1937, folded in 1941"),
            "closed")

    def test_quantity_magnitudes(self):
        info = classify("what is the population of Brazil?")
        self.assertEqual(
            quantity_values(info, "Brazil has 190 million people"),
            [190000000.0])


class DisagreementTest(OrganCase):
    def test_telephone_competing_attribution(self):
        organ = self.make_organ({
            "api.wikimedia.org": _wiki(
                "Alexander Graham Bell",
                "Alexander Graham Bell invented the first "
                "practical telephone in 1876."),
            "api.duckduckgo.com": _ddg(
                "Johann Philipp Reis",
                "Johann Philipp Reis invented the first "
                "telephone in 1861."),
        })
        result = organ.ask_catalog("who invented the telephone?")
        self.assertFalse(result["abstained"])
        self.assertTrue(result["disagreements"],
                        "Bell vs Reis must surface")
        disagreement = result["disagreements"][0]
        self.assertEqual(disagreement["kind"], "attribution")
        values = {s["value"] for s in disagreement["sides"]}
        self.assertTrue(any("Bell" in v for v in values))
        self.assertTrue(any("Reis" in v for v in values))
        self.assertTrue(result["answer"].startswith(
            "Sources disagree"))
        contested = [c for c in result["claims"]
                     if c["corroboration"] == "contested"]
        self.assertTrue(contested)
        self.assertTrue(self.events("catalog_disagreement"))

    def test_agreeing_sources_no_disagreement(self):
        organ = self.make_organ({
            "gutendex.com": _j({"results": [{
                "title": "Pride and Prejudice",
                "authors": [{"name": "Austen, Jane"}],
                "download_count": 80000}]}),
            "openlibrary.org": _j({"docs": [{
                "title": "Pride and Prejudice",
                "author_name": ["Jane Austen"],
                "first_publish_year": 1813}]}),
            "api.wikimedia.org": _wiki(
                "Pride and Prejudice",
                "Pride and Prejudice is an 1813 novel by "
                "Jane Austen."),
        })
        result = organ.ask_catalog("who wrote Pride and Prejudice?")
        self.assertFalse(result["abstained"])
        self.assertEqual(result["disagreements"], [])
        self.assertIn("Austen", result["answer"])

    def test_additional_detail_is_not_disagreement(self):
        organ = self.make_organ({
            "api.wikimedia.org": _wiki(
                "Pride and Prejudice",
                "Pride and Prejudice was written by Jane "
                "Austen, with editorial help from her sister "
                "Cassandra Austen."),
            "api.duckduckgo.com": _ddg(
                "Pride and Prejudice",
                "Jane Austen wrote Pride and Prejudice, "
                "published in 1813."),
        })
        result = organ.ask_catalog("who wrote Pride and Prejudice?")
        self.assertFalse(result["abstained"])
        self.assertEqual(result["disagreements"], [])

    def test_quantity_conflict_and_tolerance(self):
        wb_population = _j([{"page": 1}, [{
            "country": {"value": "Brazil"}, "date": "2024",
            "value": 216422446}]])
        conflict = self.make_organ({
            "indicator/SP.POP.TOTL": wb_population,
            "api.wikimedia.org": _wiki(
                "Brazil",
                "Brazil has a population of 150 million people."),
        })
        result = conflict.ask_catalog("what is the population of Brazil?")
        kinds = [d["kind"] for d in result["disagreements"]]
        self.assertIn("value", kinds)
        # Within tolerance: no disagreement.
        agree = self.make_organ({
            "indicator/SP.POP.TOTL": wb_population,
            "api.wikimedia.org": _wiki(
                "Brazil",
                "Brazil has a population of 216 million people."),
        })
        result2 = agree.ask_catalog("what is the population of Brazil?")
        self.assertEqual(result2["disagreements"], [])


class EntityDisambiguationTest(OrganCase):
    def test_bengals_prefers_current_entity(self):
        # v1.5.3: thesportsdb is disabled (free key 403s), so
        # the current-entity claim arrives via DuckDuckGo and
        # the defunct namesake via Wikipedia.
        organ = self.make_organ({
            "api.duckduckgo.com": _ddg(
                "Cincinnati Bengals",
                "The Cincinnati Bengals are a professional "
                "American football team in the NFL, founded "
                "in 1968."),
            "api.wikimedia.org": _wiki(
                "Cincinnati Bengals (1937–1941)",
                "The Cincinnati Bengals were a professional "
                "American football team based in Cincinnati, "
                "Ohio. The team was formed in 1937 and folded "
                "in 1941."),
        })
        result = organ.ask_catalog(
            "sports team Cincinnati Bengals formed")
        self.assertFalse(result["abstained"])
        self.assertIn("1968", result["answer"])
        self.assertEqual(result["ambiguities"], [])
        self.assertTrue(result["entity_notes"])
        self.assertIn("defunct", result["entity_notes"][0])
        # The 1937 claim is related material, not an answer.
        self.assertTrue(any(
            "1937" in c["text"] for c in result["related_claims"]))
        self.assertFalse(any(
            "1937" in c["text"] for c in result["claims"]))
        self.assertTrue(
            self.events("catalog_entity_disambiguation"))

    def test_senators_ambiguity_surfaced(self):
        organ = self.make_organ({
            "api.wikimedia.org": _wiki(
                "Washington Senators",
                "The Washington Senators were formed in 1901 "
                "and folded in 1960, becoming the Minnesota "
                "Twins."),
            "api.duckduckgo.com": _ddg(
                "Washington Senators",
                "The Washington Senators were formed in 1961 "
                "and folded in 1971, becoming the Texas "
                "Rangers."),
        })
        result = organ.ask_catalog(
            "when were the Washington Senators formed?")
        self.assertFalse(result["abstained"])
        self.assertTrue(result["ambiguities"],
                        "two defunct Senators teams must surface")
        self.assertTrue(result["answer"].startswith(
            "Two different entities share this name"))
        self.assertIn("1901", result["answer"])
        self.assertIn("1961", result["answer"])
        # Ambiguity, not disagreement: the founding attribute
        # is claimed by disambiguation.
        self.assertEqual(result["disagreements"], [])
        self.assertTrue(self.events("catalog_ambiguity"))


class CompositionTest(OrganCase):
    def test_title_like_detection(self):
        self.assertTrue(_title_like({
            "text": "Attention Is All You Need",
            "subject": "Attention Is All You Need",
            "predicate": "headline", "value": "Attention Is All You Need"}))
        self.assertTrue(_title_like({
            "text": "Brazil Population Reaches 216 Million",
            "subject": "Brazil Population Reaches 216 Million",
            "predicate": "headline",
            "value": "Brazil Population Reaches 216 Million"}))
        self.assertFalse(_title_like({
            "text": "France: capital Paris, region Europe",
            "subject": "France", "predicate": "capital",
            "value": "Paris"}))
        self.assertFalse(_title_like({
            "text": "Paris is the capital and largest city of "
                    "France.",
            "subject": "France", "predicate": "summary",
            "value": "Paris is the capital and largest city of "
                     "France."}))
        self.assertFalse(_title_like({
            "text": "Attention Is All You Need: We propose a new "
                    "simple network architecture, the Transformer.",
            "subject": "Attention Is All You Need",
            "predicate": "headline",
            "value": "We propose a new simple network "
                     "architecture, the Transformer."}))

    def test_ordering_substantive_leads(self):
        composed = [
            {"text": "Brazil Population Reaches 216 Million",
             "source": "news_x", "tier": "news",
             "corroboration": "corroborated", "hash": "a",
             "_title_like": True},
            {"text": "Brazil population 216422446 (2024)",
             "source": "world_bank", "tier": "primary_data",
             "corroboration": "single_source", "hash": "b",
             "_title_like": False},
        ]
        ordered = _order_claims(composed, "population of Brazil")
        self.assertEqual(ordered[0]["source"], "world_bank")

    def test_ordering_primary_boost(self):
        composed = [
            {"text": "Brazil population 150000000 people",
             "source": "community_x", "tier": "community",
             "corroboration": "contested", "hash": "a",
             "_title_like": False},
            {"text": "Brazil population 216422446 people",
             "source": "world_bank", "tier": "primary_data",
             "corroboration": "contested", "hash": "b",
             "_title_like": False},
        ]
        ordered = _order_claims(composed, "population of Brazil")
        self.assertEqual(ordered[0]["source"], "world_bank")

    def test_organ_lead_is_substantive(self):
        organ = self.make_organ({
            "export.arxiv.org": (
                "<feed xmlns=\"http://www.w3.org/2005/Atom\">"
                "<entry><title>Attention Is All You Need</title>"
                "<summary></summary>"
                "<link href=\"https://arxiv.org/abs/1706.03762\"/>"
                "</entry></feed>"),
            "api.wikimedia.org": _wiki(
                "Attention Is All You Need",
                "Attention Is All You Need is a 2017 research "
                "paper on machine learning introducing the "
                "Transformer architecture based on attention "
                "mechanisms."),
        })
        result = organ.ask_catalog(
            "arxiv preprint transformer attention")
        self.assertFalse(result["abstained"])
        lead = result["claims"][0]
        self.assertFalse(lead["title_like"],
                         f"lead must be substantive: {lead}")
        title_claims = [c for c in result["claims"]
                        if c["title_like"]]
        self.assertTrue(title_claims,
                        "arXiv title-only claim should be flagged")
        self.assertNotEqual(result["claims"][0]["source"],
                            title_claims[0]["source"])


class LiveFalsePositiveTest(OrganCase):
    """Regression tests for false positives the first v1.2.0
    live run surfaced (2026-12-03): region names read as
    capitals, prose years read as populations, and unrelated
    articles read as same-name ambiguity."""

    def test_capital_region_is_not_a_competing_capital(self):
        organ = self.make_organ({
            "api.worldbank.org": _j([{"page": 1}, [{
                "name": "Brazil", "capitalCity": "Brasilia",
                "region": {"value": "Latin America & Caribbean"},
                "incomeLevel": {"value": "Upper middle income"}}]]),
            "api.wikimedia.org": _wiki(
                "Brazil",
                "Brasília is the federal capital of Brazil, "
                "located in the Federal District."),
        })
        result = organ.ask_catalog("what is the capital of Brazil?")
        self.assertFalse(result["abstained"])
        self.assertEqual(result["disagreements"], [])
        self.assertEqual(result["ambiguities"], [])

    def test_capital_true_disagreement_still_surfaces(self):
        organ = self.make_organ({
            "api.worldbank.org": _j([{"page": 1}, [{
                "name": "France", "capitalCity": "Paris",
                "region": {"value": "Europe & Central Asia"},
                "incomeLevel": {"value": "High income"}}]]),
            "api.wikimedia.org": _wiki(
                "France",
                "Lyon is the capital of France."),
        })
        result = organ.ask_catalog("what is the capital of France?")
        self.assertTrue(result["disagreements"])
        sides = {s["value"].lower()
                 for s in result["disagreements"][0]["sides"]}
        self.assertIn("paris", sides)
        self.assertIn("lyon", sides)

    def test_unrelated_articles_are_not_ambiguity(self):
        organ = self.make_organ({
            "api.worldbank.org": _j([{"page": 1}, [{
                "name": "Japan", "capitalCity": "Tokyo",
                "region": {"value": "East Asia & Pacific"},
                "incomeLevel": {"value": "High income"}}]]),
            "api.wikimedia.org": _j({"pages": [
                {"title": "Capital punishment in Japan",
                 "excerpt": "Capital punishment in Japan is a "
                            "legal penalty."},
                {"title": "Japan",
                 "excerpt": "Tokyo is the capital of Japan."}]}),
        })
        result = organ.ask_catalog("what is the capital of Japan?")
        self.assertFalse(result["abstained"])
        self.assertEqual(result["ambiguities"], [])

    def test_qualified_variant_demotes_behind_exact_entity(self):
        organ = self.make_organ({
            "api.wikimedia.org": _j({"pages": [
                {"title": "Pride and Prejudice",
                 "excerpt": "Pride and Prejudice is an 1813 "
                            "novel by Jane Austen."},
                {"title": "Pride & Prejudice (2005 film)",
                 "excerpt": "Pride & Prejudice is a 2005 film "
                            "directed by Joe Wright, based on "
                            "the novel by Jane Austen."}]}),
        })
        result = organ.ask_catalog("who wrote Pride and Prejudice?")
        self.assertFalse(result["abstained"])
        self.assertEqual(result["ambiguities"], [])
        self.assertTrue(any(
            "2005 film" in (c.get("note") or "")
            for c in result["related_claims"]))
        self.assertFalse(any(
            "Joe Wright" in c["text"] for c in result["claims"]))

    def test_exchange_rate_governing_label(self):
        # Live FX table: DKK's number must not borrow EUR's
        # label; "1 euro = 1.5465" unit count is not a rate.
        from rhi_mynd.shape import classify, quantity_values
        info = classify("USD exchange rate euro")
        table = ("USD exchange rates (2026-12-03): AUD 1.5113, "
                 "BRL 5.6228, CNY 6.9025, DKK 6.9, EUR 0.92362, "
                 "GBP 0.79")
        self.assertEqual(quantity_values(info, table), [0.92362])
        wiki = ("(EUR/ USD ) 1.5465 is the price of the Euro "
                "expressed in US dollars, meaning 1 euro = "
                "1.5465 dollars.")
        self.assertEqual(set(quantity_values(info, wiki)), {1.5465})

    def test_prose_years_are_not_populations(self):
        info = classify("what is the population of Brazil?")
        values = quantity_values(
            info,
            "Brazil is divided into 26 states. As of the 2022 "
            "census, Brazil has a population of 214 million "
            "people.",
            value="Brazil is divided into 26 states. As of "
                  "the 2022 census, Brazil has a population "
                  "of 214 million people.")
        self.assertEqual(values, [214000000.0])


class ShapeDisagreementUnitTest(unittest.TestCase):
    def _claim(self, text, url, tier="reference", cid="wiki",
               subject="", predicate="summary", value=""):
        return {"text": text, "url": url, "tier": tier,
                "catalog_id": cid, "source_name": cid,
                "subject": subject, "predicate": predicate,
                "value": value, "hash": text[:12]}

    def test_same_domain_never_disagrees(self):
        info = classify("who invented the telephone?")
        claims = [
            self._claim("Bell invented the telephone.",
                        "https://en.wikipedia.org/wiki/Bell"),
            self._claim("Reis invented the telephone.",
                        "https://en.wikipedia.org/wiki/Reis"),
        ]
        disagreement, _ = _shape_disagreement(
            info, claims, "who invented the telephone?")
        self.assertIsNone(disagreement)

    def test_model_side_never_disagrees_alone(self):
        info = classify("who invented the telephone?")
        claims = [
            self._claim("Bell invented the telephone.",
                        "https://en.wikipedia.org/wiki/Bell"),
            self._claim("Reis invented the telephone.",
                        "https://api.example-ai.com/v1",
                        tier="model", cid="ai"),
        ]
        disagreement, _ = _shape_disagreement(
            info, claims, "who invented the telephone?")
        self.assertIsNone(disagreement)


if __name__ == "__main__":
    unittest.main()
