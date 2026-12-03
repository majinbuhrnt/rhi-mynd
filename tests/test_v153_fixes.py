"""v1.5.3 fixes from B's v1.5.2 Windows ledger.

The machinery worked (routes, fetches, honest failures,
background ticks) but answers failed: search cards received
raw question sentences, GDELT displaced Wikipedia on the
keyword "world", transient DNS failures had no retry, the
dead DuckDuckGo source kept its routing weight, TheSportsDB's
free key 403s, and a team-record question classified as
person-shaped. Each fix is gated here.
"""

from __future__ import annotations

import json
import os
import socket
import tempfile
import unittest
from datetime import datetime, timezone

from rhi_mynd.catalog import (
    CatalogOrgan,
    _parse_standings_rows,
    extract_claims,
    load_seed_entries,
    route,
    route_exclusions,
    search_query,
)
from rhi_mynd.lattice import WorldPolicy
from rhi_mynd.research import ResearchOrgan
from rhi_mynd.shape import claim_answers_shape, classify
from rhi_mynd.store import Store
from rhi_mynd.world import WorldInterface

ALL_HOSTS = sorted({e.host for e in load_seed_entries() if e.host})
DEC_2026 = datetime(2026, 12, 3, 17, 0, tzinfo=timezone.utc).timestamp()


def _j(obj) -> str:
    return json.dumps(obj)


def _wiki_pages(pages) -> str:
    return _j({"pages": [{"title": t, "excerpt": e} for t, e in pages]})


TREE_WIKI = _wiki_pages([
    ("List of oldest trees",
     "Many of these trees may be even older than their listed "
     "ages, but the Methuselah bristlecone pine is the oldest "
     "known living non-clonal tree."),
    ("Methuselah (pine tree)",
     "Methuselah is a Great Basin bristlecone pine in the "
     "White Mountains of California, about 4,856 years old."),
    ("Prometheus (tree)",
     "Prometheus was the world's oldest known non-clonal "
     "organism, a Great Basin bristlecone pine tree."),
])

DDG_EMPTY = _j({"Abstract": "", "AbstractText": "", "Heading": "",
                "RelatedTopics": [], "Results": []})


class V153Base(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.home = os.path.join(self._tmp.name, "brain")
        self.store = Store(self.home)
        self.mind = self.store.open()
        self.clock = [DEC_2026]

    def tearDown(self):
        self.store.release_lock()
        self._tmp.cleanup()

    def make_organ(self, fetcher, catalog_config=None):
        policy = WorldPolicy(
            inbox_roots=[os.path.join(self.home, "inbox")],
            outbox_dir=os.path.join(self.home, "outbox"),
            http_enabled=True, http_allowlist=list(ALL_HOSTS))
        world = WorldInterface(self.home, policy, self.mind.gate,
                               self.mind.ledger)
        world.ensure_dirs()
        research = ResearchOrgan(
            self.mind, world, config={"max_fetches_per_day": 1000})
        config = {"enabled": True, "top_k": 5,
                  "max_fetches_per_ask": 10,
                  "fetch_retry_backoff_s": 0}
        config.update(catalog_config or {})
        return CatalogOrgan(self.mind, world, research, self.home,
                            config=config, fetcher=fetcher,
                            now_fn=lambda: self.clock[0],
                            sleep_fn=lambda _s: None)

    def events(self, name):
        return [e for e in self.mind.ledger.entries()
                if e["event"] == name]

    def advance_clock(self, seconds=3600.0):
        self.clock[0] += seconds


def _host_fetcher(fixtures):
    keys = sorted(fixtures, key=len, reverse=True)

    def fetch(url, triggered_by):
        for key in keys:
            if key in url:
                return True, fixtures[key], "fixture"
        return False, None, "no fixture for host"

    return fetch


class SearchQueryTest(unittest.TestCase):
    def test_oldest_tree_terms(self):
        terms = search_query("what is the oldest tree in the world")
        self.assertIn("oldest tree", terms.lower())
        self.assertNotIn("world", terms.lower())

    def test_nfl_terms(self):
        terms = search_query("who has the best record in the nfl")
        lowered = terms.lower()
        self.assertIn("best", lowered)
        self.assertIn("record", lowered)
        self.assertIn("nfl", lowered)
        self.assertNotIn("who", lowered)

    def test_whats_contraction_and_entities(self):
        terms = search_query("whats the capital of France?")
        self.assertIn("France", terms)
        self.assertNotIn("whats", terms.lower())

    def test_title_query_keeps_title_tokens(self):
        terms = search_query("who wrote Pride and Prejudice?")
        self.assertIn("Pride", terms)
        self.assertIn("Prejudice", terms)

    def test_build_url_uses_terms(self):
        by_id = {e.id: e for e in load_seed_entries()}
        for cid in ("wikipedia_search", "wikidata", "duckduckgo"):
            url = by_id[cid].build_url(
                "what is the oldest tree in the world")
            self.assertIn("oldest", url, cid)
            self.assertNotIn("what+is+the", url, cid)
            self.assertNotIn("what%20is", url, cid)

    def test_unique_topic_keywords_survive(self):
        # Card-unique keywords are topic terms, not routing
        # triggers: dropping "mortality" starved CDC dataset
        # search (live QA regression).
        by_id = {e.id: e for e in load_seed_entries()}
        terms = by_id["cdc_socrata"].search_query_for(
            "cdc dataset mortality causes of death")
        self.assertIn("mortality", terms.lower())
        self.assertIn("causes", terms.lower())
        # Shared triggers still drop: "paper" is a keyword
        # on 4+ scholarly cards.
        terms = by_id["crossref"].search_query_for(
            "paper about attention mechanisms")
        self.assertNotIn("paper", terms.lower())

    def test_search_query_ledgered(self):
        organ_case = V153Base(methodName="run")
        organ_case.setUp()
        try:
            organ = organ_case.make_organ(_host_fetcher(
                {"api.wikimedia.org": TREE_WIKI}))
            result = organ.ask_catalog(
                "what is the oldest tree in the world")
            self.assertFalse(result["abstained"])
            events = organ_case.events("catalog_search_query")
            self.assertTrue(events)
            wiki_events = [e for e in events
                           if e["data"]["catalog_id"]
                           == "wikipedia_search"]
            self.assertTrue(wiki_events)
            self.assertIn("oldest tree",
                          wiki_events[0]["data"]["search_query"].lower())
        finally:
            organ_case.tearDown()


class ShapeAwareRoutingTest(unittest.TestCase):
    def setUp(self):
        self.entries = load_seed_entries()

    def routed_ids(self, question, top_k=5):
        return [r["catalog_id"]
                for r in route(question, self.entries, {}, top_k)]

    def test_oldest_tree_routes_wiki_excludes_gdelt(self):
        ids = self.routed_ids("what is the oldest tree in the world")
        self.assertIn("wikipedia_search", ids)
        self.assertNotIn("gdelt", ids)
        # News gating is ledger-visible: a question matching
        # GDELT keywords without news terms excludes it with
        # the news_gated reason.
        exclusions = route_exclusions(
            "global events coverage", self.entries, {})
        self.assertTrue(any(
            e["catalog_id"] == "gdelt"
            and "news_gated" in e["reason"] for e in exclusions))

    def test_news_question_still_routes_news(self):
        ids = self.routed_ids("latest news about the election today")
        by_id = {e.id: e for e in self.entries}
        self.assertTrue(any(
            by_id[cid].category == "news" for cid in ids))
        exclusions = route_exclusions(
            "latest news about the election today",
            self.entries, {})
        self.assertFalse(any(
            e["catalog_id"] == "gdelt" for e in exclusions))

    def test_guaranteed_slot_at_top_k_3(self):
        ids = self.routed_ids("what is the oldest tree in the world",
                              top_k=3)
        self.assertIn("wikipedia_search", ids)

    def test_guaranteed_slot_is_additive(self):
        # The encyclopedia slot must not evict a
        # keyword-matched primary source.
        for entry in self.entries:
            if entry.id == "rest_countries":
                entry.enabled = True
        ids = self.routed_ids("what is the capital of France?",
                               top_k=3)
        self.assertIn("wikipedia_search", ids)
        self.assertIn("rest_countries", ids)
        self.assertEqual(len(ids), 4)

    def test_nfl_routes_wiki_not_thesportsdb(self):
        ids = self.routed_ids("who has the best record in the nfl")
        self.assertIn("wikipedia_search", ids)
        self.assertNotIn("thesportsdb", ids)

    def test_thesportsdb_disabled_in_seed(self):
        by_id = {e.id: e for e in self.entries}
        self.assertFalse(by_id["thesportsdb"].enabled_default)
        self.assertFalse(by_id["thesportsdb"].enabled)
        self.assertIn("403", by_id["thesportsdb"].terms_note)


class RetryTest(V153Base):
    def test_dns_failure_then_success(self):
        calls = {"wiki": 0}

        def fetch(url, triggered_by):
            if "api.wikimedia.org" in url:
                calls["wiki"] += 1
                if calls["wiki"] == 1:
                    raise socket.gaierror(
                        11001, "getaddrinfo failed")
                return True, TREE_WIKI, "fixture"
            return False, None, "no fixture for host"

        organ = self.make_organ(fetch)
        result = organ.ask_catalog("whats the oldest tree")
        self.assertFalse(result["abstained"])
        self.assertIn("Methuselah", result["answer"])
        self.assertEqual(calls["wiki"], 2)
        wiki_fetches = [e for e in self.events("catalog_fetch")
                        if e["data"]["catalog_id"] == "wikipedia_search"]
        self.assertEqual(len(wiki_fetches), 2)
        self.assertEqual(
            [e["data"]["attempt"] for e in wiki_fetches], [1, 2])
        retries = self.events("catalog_fetch_retry")
        self.assertTrue(any(
            e["data"]["catalog_id"] == "wikipedia_search"
            for e in retries))
        # The recovered source records no failure.
        self.assertFalse(any(
            e["data"].get("catalog_id") == "wikipedia_search"
            for e in self.events("catalog_fetch_error")))

    def test_403_never_retries(self):
        calls = {"wiki": 0}

        def fetch(url, triggered_by):
            if "api.wikimedia.org" in url:
                calls["wiki"] += 1
                return (False, None,
                        "fetch failed: HTTP Error 403: Forbidden")
            return False, None, "no fixture for host"

        organ = self.make_organ(fetch)
        result = organ.ask_catalog("whats the oldest tree")
        self.assertTrue(result["abstained"])
        self.assertEqual(calls["wiki"], 1)

    def test_429_retries(self):
        calls = {"wiki": 0}

        def fetch(url, triggered_by):
            if "api.wikimedia.org" in url:
                calls["wiki"] += 1
                if calls["wiki"] == 1:
                    return (False, None,
                            "fetch failed: HTTP Error 429: "
                            "Too Many Requests")
                return True, TREE_WIKI, "fixture"
            return False, None, "no fixture for host"

        organ = self.make_organ(fetch)
        result = organ.ask_catalog("whats the oldest tree")
        self.assertFalse(result["abstained"])
        self.assertEqual(calls["wiki"], 2)


class DeadSourceTest(V153Base):
    def test_ddg_empty_payload_yields_no_claims(self):
        by_id = {e.id: e for e in load_seed_entries()}
        extracted = extract_claims(
            by_id["duckduckgo"], DDG_EMPTY,
            "what is the oldest tree in the world",
            "https://api.duckduckgo.com/?q=oldest+tree")
        self.assertEqual(extracted.claims, [])

    def test_zero_claim_fetches_demote_weight(self):
        organ = self.make_organ(_host_fetcher({
            "api.duckduckgo.com": DDG_EMPTY,
            "api.wikimedia.org": TREE_WIKI,
        }))
        organ.ask_catalog("what is the oldest tree in the world")
        weight_after_one = organ.stats()["duckduckgo"]["weight"]
        for _ in range(3):
            self.advance_clock()
            organ.ask_catalog("what is the oldest tree in the world")
        stats = organ.stats()["duckduckgo"]
        self.assertEqual(stats["claims"], 0)
        self.assertGreaterEqual(stats["queries"], 4)
        self.assertLess(stats["weight"], weight_after_one)
        self.assertLess(stats["weight"], 1.0)
        self.assertGreaterEqual(stats["weight"], 0.5)


class TeamShapeTest(unittest.TestCase):
    def test_nfl_record_is_not_person_shaped(self):
        info = classify("who has the best record in the nfl")
        self.assertEqual(info["shape"], "none")

    def test_who_wrote_stays_person(self):
        info = classify("who wrote Pride and Prejudice?")
        self.assertEqual(info["shape"], "person")

    def test_team_claim_passes_record_question(self):
        info = classify("who has the best record in the nfl")
        self.assertTrue(claim_answers_shape(
            info,
            "Buffalo Bills has the best record in the NFL "
            "at 10-1 in the 2026 season standings.",
            subject="Buffalo Bills", predicate="standings",
            value="10-1"))

    def test_team_claim_fails_person_question(self):
        info = classify("who wrote Pride and Prejudice?")
        self.assertFalse(claim_answers_shape(
            info, "Pride and Prejudice: a novel about manners.",
            subject="Pride and Prejudice", predicate="summary",
            value="a novel about manners"))


STANDINGS_HTML = """
<table><tr><th>Team</th><th>W</th><th>L</th><th>T</th><th>PCT</th></tr>
<tr><td>Buffalo Bills</td><td>10</td><td>1</td><td>0</td><td>.909</td></tr>
<tr><td>New England Patriots</td><td>6</td><td>5</td><td>0</td><td>.545</td></tr>
</table>
<table><tr><th>Team</th><th>W</th><th>L</th><th>T</th><th>PCT</th></tr>
<tr><td>Cincinnati Bengals</td><td>8</td><td>3</td><td>0</td><td>.727</td></tr>
<tr><td>San Francisco 49ers</td><td>10</td><td>1</td><td>0</td><td>.909</td></tr>
<tr><td>Buffalo Bills</td><td>10</td><td>1</td><td>0</td><td>.909</td></tr>
</table>
"""


class PopulationGateTest(unittest.TestCase):
    def test_years_are_not_populations(self):
        # Live control failure: context word + year numbers
        # in prose passed the population gate.
        info = classify("population of Atlantis City on Mars")
        self.assertFalse(claim_answers_shape(
            info,
            "Mars in fiction: Mars has appeared as a setting "
            "in works of fiction since at least the mid-1600s. "
            "Stories about native inhabitants were replaced in "
            "the second half of the 1900s.",
            subject="Mars in fiction", predicate="summary",
            value="Mars in fiction"))

    def test_population_figure_passes(self):
        info = classify("what is the population of Brazil?")
        self.assertTrue(claim_answers_shape(
            info,
            "Brazil had an official resident population of "
            "203 million in 2022.",
            subject="Brazil", predicate="summary",
            value="population of 203 million"))

    def test_structured_population_passes(self):
        info = classify("what is the population of Brazil?")
        self.assertTrue(claim_answers_shape(
            info, "Brazil: population 216422446",
            subject="Brazil", predicate="population",
            value="216422446"))


class StandingsTest(V153Base):
    def test_parse_standings_rows(self):
        rows = _parse_standings_rows(STANDINGS_HTML)
        self.assertEqual(len(rows), 4)  # Bills deduped
        best = max(rows, key=lambda r: r["pct"])
        self.assertEqual(best["pct"], 0.909)
        self.assertEqual(best["wins"], 10)

    def test_nfl_question_answers_from_standings(self):
        fixtures = {
            "search/page": _wiki_pages([
                ("2026 NFL season",
                 "The 2026 NFL season is the 107th season of "
                 "the National Football League."),
                ("List of all-time NFL win-loss records",
                 "NFL game results have been recorded since "
                 "1920."),
            ]),
            "prop=sections": _j({"parse": {"sections": [
                {"index": "14", "line": "Regular season standings"},
            ]}}),
            "prop=text": _j({"parse": {"text": {"*": STANDINGS_HTML}}}),
        }
        organ = self.make_organ(_host_fetcher(fixtures))
        result = organ.ask_catalog("who has the best record in the nfl")
        self.assertFalse(result["abstained"])
        # Equal records are stated as a tie, never crowned.
        self.assertIn("tied for the best record", result["answer"])
        self.assertIn("Buffalo Bills", result["answer"])
        self.assertIn("San Francisco 49ers", result["answer"])
        self.assertIn("10-1", result["answer"])
        wiki_route = next(r for r in result["routes"]
                          if r["catalog_id"] == "wikipedia_search")
        self.assertEqual(wiki_route["standings"]["outcome"], "parsed")
        self.assertEqual(
            set(wiki_route["standings"]["tied_teams"]),
            {"Buffalo Bills", "San Francisco 49ers"})
        self.assertIn("2026 NFL season",
                      wiki_route["search_query"])

    def test_oldest_tree_answers_from_snippets(self):
        organ = self.make_organ(_host_fetcher(
            {"api.wikimedia.org": TREE_WIKI}))
        result = organ.ask_catalog("whats the oldest tree")
        self.assertFalse(result["abstained"])
        self.assertTrue(
            "Methuselah" in result["answer"]
            or "Prometheus" in result["answer"])


class SummaryFollowTest(V153Base):
    def test_founding_year_from_summary_follow(self):
        # The search snippet carries no founding year; the
        # page lead does. The follow hop must fetch it.
        fixtures = {
            "search/page": _wiki_pages([
                ("Cincinnati Bengals",
                 "The Cincinnati Bengals are a professional "
                 "American football team based in Cincinnati, "
                 "Ohio. The Bengals compete in the National "
                 "Football League (NFL)."),
            ]),
            "prop=extracts": _j({"query": {"pages": {"1": {
                "title": "Cincinnati Bengals",
                "extract":
                "The Cincinnati Bengals are a professional "
                "American football team based in Cincinnati. "
                "The Bengals were founded in 1968 by Paul "
                "Brown."}}}}),
        }
        organ = self.make_organ(_host_fetcher(fixtures))
        result = organ.ask_catalog(
            "sports team Cincinnati Bengals formed")
        self.assertFalse(result["abstained"])
        self.assertIn("1968", result["answer"])
        wiki_route = next(r for r in result["routes"]
                          if r["catalog_id"] == "wikipedia_search")
        self.assertEqual(
            wiki_route["summary_follow"]["outcome"], "parsed")

    def test_shape_none_never_fetches_summary(self):
        calls = []

        def fetch(url, triggered_by):
            calls.append(url)
            if "api.wikimedia.org" in url:
                return True, TREE_WIKI, "fixture"
            return False, None, "no fixture for host"

        organ = self.make_organ(fetch)
        result = organ.ask_catalog("whats the oldest tree")
        self.assertFalse(result["abstained"])
        self.assertFalse(any("prop=extracts" in u for u in calls))


if __name__ == "__main__":
    unittest.main()
