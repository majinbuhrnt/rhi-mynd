"""Catalog relevance regression tests (v1.0.3 audit fix, cluster 2).

The 2026-12-03 functional audit found two sourced-but-wrong
catalog answers:

2a. "What is the current weather in Dayton, Ohio?" answered
    weather for "Current" (Bahamas): the geocoding query carried
    the word "current" and dependency fills blindly took
    results[0]. Place dependencies now query by place-bearing
    tokens and validate the chosen geocode result against them.

2b. "Who wrote the paper Attention Is All You Need?" answered
    with near-title decoy papers and no authors: scholarly
    extraction carried no author names and no title matching.
    Scholarly entries now extract authors, prefer exact title
    matches, and abstain on title queries only decoys match.
"""

from __future__ import annotations

import json
import os
import tempfile
import unittest

from rhi_mynd.catalog import (
    CatalogOrgan,
    _person_names,
    _place_query,
    _title_coverage,
    _title_filter,
    extract_claims,
    load_seed_entries,
)
from rhi_mynd.lattice import WorldPolicy
from rhi_mynd.research import ResearchOrgan
from rhi_mynd.store import Store
from rhi_mynd.world import WorldInterface

GEOCODE_DECOY_FIRST = json.dumps({"results": [
    {"name": "Current", "country": "Bahamas", "admin1": "North Eleuthera",
     "latitude": 25.408, "longitude": -76.78397, "population": 100},
    {"name": "Dayton", "country": "United States", "admin1": "Ohio",
     "latitude": 39.7589, "longitude": -84.1916, "population": 137644},
]})
GEOCODE_NO_MATCH = json.dumps({"results": [
    {"name": "Current", "country": "Bahamas", "admin1": "North Eleuthera",
     "latitude": 25.408, "longitude": -76.78397, "population": 100},
    {"name": "Springfield", "country": "United States",
     "admin1": "Missouri", "latitude": 37.209, "longitude": -93.2923,
     "population": 169176},
]})
FORECAST = json.dumps({"current": {
    "temperature_2m": 21.5, "wind_speed_10m": 12.0,
    "time": "2026-12-03T00:00"}})

CROSSREF_EXACT_AND_DECOYS = json.dumps({"message": {"items": [
    {"title": ["'All You Need' is Not All You Need for a Paper Title"],
     "published": {"date-parts": [[2024]]}, "publisher": "Decoy Press",
     "author": [{"given": "Dan", "family": "Decoy"}]},
    {"title": ["Attention Is All You Need"],
     "published": {"date-parts": [[2017]]}, "publisher": "Curran",
     "author": [{"given": "Ashish", "family": "Vaswani"},
                {"given": "Noam", "family": "Shazeer"},
                {"given": "Niki", "family": "Parmar"}]},
    {"title": ["Is Attention All You Need?"],
     "published": {"date-parts": [[2025]]}, "publisher": "Decoy Press",
     "author": [{"given": "Dee", "family": "Coy"}]},
]}})
CROSSREF_DECOYS_ONLY = json.dumps({"message": {"items": [
    {"title": ["'All You Need' is Not All You Need for a Paper Title"],
     "published": {"date-parts": [[2024]]}, "publisher": "Decoy Press",
     "author": [{"given": "Dan", "family": "Decoy"}]},
    {"title": ["Is Attention All You Need?"],
     "published": {"date-parts": [[2025]]}, "publisher": "Decoy Press",
     "author": [{"given": "Dee", "family": "Coy"}]},
]}})
CROSSREF_TOPIC = json.dumps({"message": {"items": [
    {"title": ["Transformer Architectures for Sequence Modeling"],
     "published": {"date-parts": [[2023]]}, "publisher": "ACM",
     "author": [{"given": "Ada", "family": "Lovelace"}]},
    {"title": ["Attention Mechanisms in Neural Networks"],
     "published": {"date-parts": [[2022]]}, "publisher": "IEEE",
     "author": [{"given": "Alan", "family": "Turing"}]},
]}})

ARXIV_ATOM = (
    '<feed xmlns="http://www.w3.org/2005/Atom">'
    "<entry><title>Is Attention All You Need?</title>"
    "<summary>A critique of attention-only architectures.</summary>"
    "<author><name>Dee Coy</name></author>"
    '<link href="https://arxiv.org/abs/2501.00001"/></entry>'
    "<entry><title>Attention Is All You Need</title>"
    "<summary>We propose a new simple network architecture, the "
    "Transformer, based solely on attention mechanisms.</summary>"
    "<author><name>Ashish Vaswani</name></author>"
    "<author><name>Noam Shazeer</name></author>"
    '<link href="https://arxiv.org/abs/1706.03762"/></entry>'
    "</feed>")

DOAJ_EXACT = json.dumps({"results": [{"bibjson": {
    "title": "Attention Is All You Need", "year": "2017",
    "journal": {"title": "NeurIPS"},
    "author": [{"name": "Ashish Vaswani"}, {"name": "Noam Shazeer"}]}}]})


def _entry(entry_id):
    for entry in load_seed_entries():
        if entry.id == entry_id:
            return entry
    raise KeyError(entry_id)


class PlaceQueryTest(unittest.TestCase):
    def test_current_weather_dayton(self):
        self.assertEqual(
            _place_query("What is the current weather in Dayton, Ohio?"),
            "Dayton Ohio")

    def test_fixture_style(self):
        self.assertEqual(_place_query("weather in Dayton Ohio"),
                         "Dayton Ohio")

    def test_paris_today(self):
        self.assertEqual(
            _place_query("What is the weather like in Paris today?"),
            "Paris")

    def test_at_chicago(self):
        self.assertEqual(_place_query("temperature at Chicago"), "Chicago")

    def test_no_place(self):
        self.assertEqual(_place_query("how hot is it outside"), "")

    def test_capitalized_fallback(self):
        self.assertEqual(_place_query("Dayton weather"), "Dayton")


class PersonNamesTest(unittest.TestCase):
    def test_crossref_shape(self):
        self.assertEqual(
            _person_names([{"given": "Ashish", "family": "Vaswani"},
                           {"given": "Noam", "family": "Shazeer"}]),
            "Ashish Vaswani, Noam Shazeer")

    def test_openalex_shape(self):
        self.assertEqual(
            _person_names([{"author": {"display_name": "Jane Austen"}}]),
            "Jane Austen")

    def test_name_shape_and_et_al(self):
        many = [{"name": f"Author {i}"} for i in range(9)]
        self.assertEqual(
            _person_names(many),
            "Author 0, Author 1, Author 2, Author 3, Author 4, "
            "Author 5, et al.")

    def test_empty(self):
        self.assertEqual(_person_names([]), "")
        self.assertEqual(_person_names(None), "")


class TitleFilterTest(unittest.TestCase):
    Q = "Who wrote the paper Attention Is All You Need?"

    def test_coverage(self):
        self.assertEqual(
            _title_coverage("Attention Is All You Need", self.Q), 1.0)
        self.assertLess(
            _title_coverage(
                "'All You Need' is Not All You Need for a Paper Title",
                self.Q), 0.8)

    def test_exact_wins_over_decoys(self):
        items = ["decoy", "exact", "decoy2"]
        titles = ["'All You Need' is Not All You Need for a Paper Title",
                  "Attention Is All You Need",
                  "Is Attention All You Need?"]
        self.assertEqual(_title_filter(items, titles, self.Q), ["exact"])

    def test_decoys_only_title_query_abstains(self):
        items = ["decoy", "decoy2"]
        titles = ["'All You Need' is Not All You Need for a Paper Title",
                  "Is Attention All You Need?"]
        self.assertEqual(_title_filter(items, titles, self.Q), [])

    def test_topic_search_keeps_all(self):
        items = ["a", "b"]
        titles = ["Transformer Architectures for Sequence Modeling",
                  "Attention Mechanisms in Neural Networks"]
        self.assertEqual(
            _title_filter(items, titles,
                          "recent papers about transformer architectures"),
            ["a", "b"])


class ScholarlyExtractionTest(unittest.TestCase):
    def test_crossref_authors_and_decoy_filter(self):
        result = extract_claims(
            _entry("crossref"), CROSSREF_EXACT_AND_DECOYS,
            "Who wrote the paper Attention Is All You Need?",
            "https://api.crossref.org/works?query=x")
        self.assertEqual(len(result.claims), 1)
        text = result.claims[0]["text"]
        self.assertIn("Attention Is All You Need", text)
        self.assertIn("Ashish Vaswani", text)
        self.assertNotIn("Decoy", text)

    def test_crossref_decoys_only_abstains(self):
        result = extract_claims(
            _entry("crossref"), CROSSREF_DECOYS_ONLY,
            "Who wrote the paper Attention Is All You Need?",
            "https://api.crossref.org/works?query=x")
        self.assertEqual(result.claims, [])

    def test_crossref_topic_search_keeps_items(self):
        result = extract_claims(
            _entry("crossref"), CROSSREF_TOPIC,
            "recent papers about transformer architectures",
            "https://api.crossref.org/works?query=x")
        self.assertEqual(len(result.claims), 2)
        self.assertIn("Ada Lovelace", result.claims[0]["text"])

    def test_arxiv_authors_and_title_filter(self):
        result = extract_claims(
            _entry("arxiv"), ARXIV_ATOM,
            "Who wrote the paper Attention Is All You Need?",
            "https://export.arxiv.org/api/query?search_query=x")
        self.assertEqual(len(result.claims), 1)
        text = result.claims[0]["text"]
        self.assertIn("Attention Is All You Need", text)
        self.assertIn("Ashish Vaswani", text)
        self.assertNotIn("Coy", text)

    def test_missing_authors_leave_no_dangling_label(self):
        payload = json.dumps({"message": {"items": [
            {"title": ["Attention Is All You Need"],
             "published": {"date-parts": [[2017]]},
             "publisher": "Curran"}]}})
        result = extract_claims(
            _entry("crossref"), payload,
            "Who wrote the paper Attention Is All You Need?",
            "https://api.crossref.org/works?query=x")
        self.assertEqual(len(result.claims), 1)
        self.assertNotIn("authors:", result.claims[0]["text"])


class CatalogRelevanceOrganTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.home = os.path.join(self._tmp.name, "brain")
        self.store = Store(self.home)
        self.mind = self.store.open()
        self.clock = [1000.0]
        self.fetched_urls = []

    def tearDown(self):
        self.store.release_lock()
        self._tmp.cleanup()

    def make_organ(self, fixtures, allowlist):
        policy = WorldPolicy(
            inbox_roots=[os.path.join(self.home, "inbox")],
            outbox_dir=os.path.join(self.home, "outbox"),
            http_enabled=True, http_allowlist=allowlist)
        world = WorldInterface(self.home, policy, self.mind.gate,
                               self.mind.ledger)
        world.ensure_dirs()
        research = ResearchOrgan(self.mind, world, config={})

        def fetcher(url, triggered_by):
            self.fetched_urls.append(url)
            for host, text in fixtures.items():
                if host in url:
                    return True, text, "fixture"
            return False, None, "no fixture"

        return CatalogOrgan(self.mind, world, research, self.home,
                            config={"enabled": True, "top_k": 3},
                            fetcher=fetcher,
                            now_fn=lambda: self.clock[0])

    def test_weather_picks_dayton_over_current_decoy(self):
        organ = self.make_organ(
            {"geocoding-api.open-meteo.com": GEOCODE_DECOY_FIRST,
             "api.open-meteo.com": FORECAST,
             "api.weather.gov": json.dumps({"properties": {
                 "forecast": "https://api.weather.gov/forecast/dayton"}})},
            ["geocoding-api.open-meteo.com", "api.open-meteo.com",
             "api.weather.gov"])
        result = organ.ask_catalog(
            "What is the current weather in Dayton, Ohio?")
        self.assertFalse(result["abstained"], result)
        self.assertIn("Dayton", result["answer"])
        self.assertIn("21.5", result["answer"])
        self.assertNotIn("Bahamas", result["answer"])
        geocode_urls = [u for u in self.fetched_urls
                        if "geocoding-api" in u]
        self.assertTrue(geocode_urls)
        self.assertTrue(any("Dayton" in u for u in geocode_urls),
                        geocode_urls)
        forecast_urls = [u for u in self.fetched_urls
                         if "api.open-meteo.com/v1/forecast" in u]
        self.assertTrue(forecast_urls)
        self.assertTrue(any("39.7589" in u for u in forecast_urls),
                        forecast_urls)

    def test_weather_abstains_when_no_place_validates(self):
        organ = self.make_organ(
            {"geocoding-api.open-meteo.com": GEOCODE_NO_MATCH,
             "api.open-meteo.com": FORECAST},
            ["geocoding-api.open-meteo.com", "api.open-meteo.com",
             "api.weather.gov"])
        result = organ.ask_catalog(
            "What is the current weather in Dayton, Ohio?")
        self.assertTrue(result["abstained"], result)
        self.assertNotIn("Current weather in Current", result["answer"])
        self.assertNotIn("21.5", result["answer"])

    def test_who_wrote_names_authors_not_decoys(self):
        organ = self.make_organ(
            {"api.crossref.org": CROSSREF_EXACT_AND_DECOYS,
             "export.arxiv.org": ARXIV_ATOM,
             "doaj.org": DOAJ_EXACT},
            ["api.crossref.org", "export.arxiv.org", "doaj.org"])
        result = organ.ask_catalog(
            "Who wrote the paper Attention Is All You Need?")
        self.assertFalse(result["abstained"], result)
        self.assertIn("Vaswani", result["answer"])
        self.assertNotIn("Decoy", result["answer"])
        self.assertNotIn("Coy", result["answer"])

    def test_who_wrote_abstains_on_decoys_only(self):
        organ = self.make_organ(
            {"api.crossref.org": CROSSREF_DECOYS_ONLY,
             "export.arxiv.org": (
                 '<feed xmlns="http://www.w3.org/2005/Atom">'
                 "<entry><title>Is Attention All You Need?</title>"
                 "<summary>A critique.</summary>"
                 "<author><name>Dee Coy</name></author>"
                 '<link href="https://arxiv.org/abs/2501.00001"/>'
                 "</entry></feed>"),
             "doaj.org": json.dumps({"results": []})},
            ["api.crossref.org", "export.arxiv.org", "doaj.org"])
        result = organ.ask_catalog(
            "Who wrote the paper Attention Is All You Need?")
        self.assertTrue(result["abstained"], result)
        self.assertNotIn("Coy", result["answer"])


class ResearchJsonShapeTest(unittest.TestCase):
    """Cluster 3: --json stdout must be pure JSON."""

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.home = os.path.join(self._tmp.name, "brain")

    def tearDown(self):
        self._tmp.cleanup()

    def _cli(self, *argv):
        import contextlib
        import io

        from rhi_mynd import cli
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = cli.main(["--home", self.home, *argv])
        return code, out.getvalue()

    def test_research_run_json_is_pure_json(self):
        code, out = self._cli("research", "--run", "--json")
        self.assertEqual(code, 0, out)
        status = json.loads(out)  # must not raise
        self.assertIn("pulse", status)
        self.assertIn("fetches", status["pulse"])
        self.assertNotIn("Research pulse:", out)

    def test_research_run_human_line_without_json(self):
        code, out = self._cli("research", "--run")
        self.assertEqual(code, 0, out)
        self.assertIn("Research pulse:", out)

    def test_research_json_without_run(self):
        code, out = self._cli("research", "--json")
        self.assertEqual(code, 0, out)
        status = json.loads(out)
        self.assertNotIn("pulse", status)


if __name__ == "__main__":
    unittest.main()
