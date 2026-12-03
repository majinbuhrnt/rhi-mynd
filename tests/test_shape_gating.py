"""Question-shape gating tests (v1.1, Stage 1).

The audit's remaining failure family: fallback claims pass token
relevance and answer adjacently (Atlantis myth text for a
population question, geocode-only claims for weather, authorless
decoys for "who wrote"). The shape gate requires the asked-for
attribute, bound to the asked-about entity, or abstains.
"""

from __future__ import annotations

import json
import os
import tempfile
import unittest

from rhi_mynd.catalog import CatalogOrgan, load_seed_entries
from rhi_mynd.lattice import WorldPolicy
from rhi_mynd.research import ResearchOrgan
from rhi_mynd.shape import (
    attribute_values,
    claim_answers_shape,
    classify,
    values_contradict,
)
from rhi_mynd.store import Store
from rhi_mynd.world import WorldInterface

ALL_HOSTS = sorted({e.host for e in load_seed_entries() if e.host})


def _j(obj) -> str:
    return json.dumps(obj)


def _wiki(title, extract):
    return _j({"pages": [{"title": title, "excerpt": extract}]})


def _wb(name, capital, region, income):
    return _j([{"page": 1}, [{"name": name, "capitalCity": capital,
                              "region": {"value": region},
                              "incomeLevel": {"value": income}}]])


class ClassifyTest(unittest.TestCase):
    def test_shapes(self):
        cases = {
            "what is the capital of France?": "place",
            "what is the population of Brazil?": "quantity",
            "who wrote Pride and Prejudice?": "person",
            "weather in Dayton Ohio": "weather",
            "sports team Cincinnati Bengals formed": "date",
            "chemical formula of water": "formula",
            "define serendipity": "definition",
            "What color is the face audit marker?": "color",
            "github repository machine learning": "none",
            "pubmed study cancer treatment": "none",
            "tell me about tides": "none",
        }
        for question, shape in cases.items():
            self.assertEqual(classify(question)["shape"], shape, question)

    def test_quantity_attribute_named(self):
        self.assertEqual(
            classify("what is the population of Brazil?")["attribute"],
            "population")
        self.assertEqual(
            classify("npm react package version")["attribute"], "version")


class AttributeGateTest(unittest.TestCase):
    def gate(self, question, claim, **kw):
        return claim_answers_shape(classify(question), claim, **kw)

    def test_atlantis_population_abstains(self):
        self.assertFalse(self.gate(
            "population of Atlantis City on Mars",
            "Atlantis is a fictional island mentioned in Plato's "
            "works Timaeus and Critias."))

    def test_population_with_figure_passes(self):
        self.assertTrue(self.gate(
            "what is the population of Brazil?",
            "Brazil population 216422446 (2024)"))

    def test_quantity_without_number_fails(self):
        self.assertFalse(self.gate(
            "what is the population of Brazil?",
            "Brazil is a large country in South America."))

    def test_geocode_only_weather_fails(self):
        self.assertFalse(self.gate(
            "weather in Dayton Ohio",
            "Dayton, United States (39.7589, -84.1916)"))

    def test_forecast_weather_passes(self):
        self.assertTrue(self.gate(
            "weather in Dayton Ohio",
            "Current weather in Dayton (39.7589, -84.1916): "
            "11.2°C, wind 14 km/h"))

    def test_who_without_person_fails(self):
        self.assertFalse(self.gate(
            "who wrote Pride and Prejudice?",
            "Pride and Prejudice is a novel of manners."))

    def test_who_with_author_passes(self):
        self.assertTrue(self.gate(
            "who wrote Pride and Prejudice?",
            "Pride and Prejudice is an 1813 novel by Jane Austen."))

    def test_entity_itself_is_not_a_person(self):
        # The book title is a capitalized span but not a person.
        self.assertFalse(self.gate(
            "who wrote Pride and Prejudice?",
            "Pride and Prejudice remains widely read today."))

    def test_capital_passes(self):
        self.assertTrue(self.gate(
            "what is the capital of France?",
            "France: capital Paris, region Europe & Central Asia"))

    def test_formed_year_passes_and_missing_year_fails(self):
        self.assertTrue(self.gate(
            "sports team Cincinnati Bengals formed",
            "Cincinnati Bengals (NFL, United States), formed 1968"))
        self.assertFalse(self.gate(
            "sports team Cincinnati Bengals formed",
            "The Cincinnati Bengals are a professional football team."))

    def test_color_gate(self):
        self.assertTrue(self.gate(
            "What color is the face audit marker?",
            "The face audit marker is violet."))
        self.assertFalse(self.gate(
            "What color is the face audit marker?",
            "the face audit marker is"))

    def test_formula_gate(self):
        self.assertTrue(self.gate(
            "chemical formula of water",
            "Water is an inorganic compound with the chemical "
            "formula H2O."))

    def test_entity_binding(self):
        # A population figure for a different entity does not
        # answer the Brazil question.
        self.assertFalse(self.gate(
            "what is the population of Brazil?",
            "Argentina population 46044703 (2024)"))

    def test_none_shape_never_gates(self):
        self.assertTrue(self.gate(
            "github repository machine learning",
            "tensorflow/tensorflow, 180000 stars"))

    def test_version_magnitude_is_not_a_version(self):
        # Live-measured failure (v1.1.0 first live run): a
        # fallback claim's "8.5 million weekly downloads" passed
        # the version pattern. A magnitude is not a version.
        info = classify("npm react package version")
        self.assertEqual(info["attribute"], "version")
        self.assertFalse(claim_answers_shape(
            info, "TypeScript: npm package starting in 2025, "
                  "which had accumulated more than 8.5 million "
                  "weekly downloads"))
        self.assertTrue(claim_answers_shape(
            info, "react latest version 19.1.0"))
        self.assertTrue(claim_answers_shape(
            info, "react: version 19.1.0"))
        # Structured version values pass by construction.
        self.assertTrue(claim_answers_shape(
            info, "react package", predicate="latest_version",
            value="19.1.0"))

    def test_founding_range_only_fails(self):
        # Live-measured failure: a defunct same-named team's
        # lifespan range (1937–1941) answered a "formed"
        # question. A founding question needs a founding year.
        info = classify("sports team Cincinnati Bengals formed")
        self.assertEqual(info["shape"], "date")
        self.assertEqual(info["attribute"], "founding")
        self.assertFalse(claim_answers_shape(
            info, "Cincinnati Bengals (1937–1941): Cincinnati "
                  "Bengals were a short-lived professional "
                  "football team that played in Cincinnati, "
                  "Ohio. It is unrelated to the current "
                  "Cincinnati Bengals."))
        self.assertTrue(claim_answers_shape(
            info, "Cincinnati Bengals (NFL, United States), "
                  "formed 1968"))
        self.assertTrue(claim_answers_shape(
            info, "The Cincinnati Bengals are a professional "
                  "football team established in 1968."))
        self.assertTrue(claim_answers_shape(
            info, "Cincinnati Bengals (1968–present) play in "
                  "Cincinnati."))
        # A bare year in a claim about a different subject (a
        # player's birth year) is not a founding assertion.
        self.assertFalse(claim_answers_shape(
            info, "Tee Higgins: 1999) is an American "
                  "professional football wide receiver for the "
                  "Cincinnati Bengals of the National Football "
                  "League (NFL)."))
        # Structured inception passes by construction.
        self.assertTrue(claim_answers_shape(
            info, "Cincinnati Bengals", predicate="inception",
            value="1968"))
        # General date questions keep the any-date rule.
        general = classify("when did the war end")
        self.assertEqual(general["attribute"], "date")
        self.assertTrue(claim_answers_shape(
            general, "The war lasted 1939–1945."))

    def test_attribute_values_and_contradiction(self):
        info = classify("sports team Cincinnati Bengals formed")
        self.assertEqual(
            attribute_values(info, "formed in 1968"), {"1968"})
        self.assertTrue(values_contradict(
            info, "The Cincinnati Bengals were formed in 1950.",
            "Cincinnati Bengals, formed 1968"))
        self.assertFalse(values_contradict(
            info, "formed in 1968", "formed 1968 in Cincinnati"))


class CatalogShapeGateOrganTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.home = os.path.join(self._tmp.name, "brain")
        self.store = Store(self.home)
        self.mind = self.store.open()

    def tearDown(self):
        self.store.release_lock()
        self._tmp.cleanup()

    def make_organ(self, fixtures):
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
            fetcher=fetch, now_fn=lambda: 1000.0)

    def test_atlantis_abstains_with_related_label(self):
        organ = self.make_organ({
            "api.wikimedia.org": _wiki(
                "Atlantis",
                "Atlantis is a fictional island mentioned in "
                "Plato's works Timaeus and Critias."),
            "api.worldbank.org": _j([{"page": 1}, None]),
        })
        result = organ.ask_catalog("population of Atlantis City on Mars")
        self.assertTrue(result["abstained"])
        self.assertIn("quantity asked for", result["answer"])
        self.assertTrue(result["related_claims"])
        self.assertEqual(result["shape_gate"]["shape"], "quantity")
        self.assertEqual(result["shape_gate"]["passed"], 0)
        events = [e for e in self.mind.ledger.entries()
                  if e["event"] == "catalog_shape_gate"]
        self.assertTrue(events)
        self.assertEqual(events[-1]["data"]["claims_failed"],
                         len(result["related_claims"]))

    def test_well_formed_answer_unaffected(self):
        organ = self.make_organ({
            "api.worldbank.org": _wb("France", "Paris",
                                     "Europe & Central Asia",
                                     "High income"),
            "api.wikimedia.org": _wiki(
                "France", "Paris is the capital and largest city "
                          "of France."),
        })
        result = organ.ask_catalog("what is the capital of France?")
        self.assertFalse(result["abstained"])
        self.assertIn("Paris", result["answer"])
        self.assertEqual(result["shape_gate"]["failed"], 0)

    def test_geocode_only_weather_abstains(self):
        organ = self.make_organ({
            "geocoding-api.open-meteo.com": _j({"results": [{
                "name": "Dayton", "country": "United States",
                "latitude": 39.7589, "longitude": -84.1916,
                "population": 137644}]}),
            # forecast host deliberately unfixtured: fetch fails,
            # leaving only geocode-derived claims.
        })
        result = organ.ask_catalog("weather in Dayton Ohio")
        self.assertTrue(result["abstained"])
        self.assertNotIn("°", result["answer"])


if __name__ == "__main__":
    unittest.main()
