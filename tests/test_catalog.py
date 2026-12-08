"""Card catalog tests (v1.0): seed schema, routing, extraction,
gated fetching, corroboration through the research trust
pipeline, abstention, stats learning, and owner management
(add/remove/enable/disable/proposals).

Fully offline: an injected fetcher serves fixture responses, but
every URL still passes the real S4 gate (world allowlist), so
gate discipline is exercised exactly as with a live fetch.
"""

import contextlib
import io
import json
import os
import tempfile
import unittest
from unittest import mock

from rhi_mynd import cli
from rhi_mynd.api import MyndSession
from rhi_mynd.catalog import (
    CatalogOrgan,
    claim_relevant,
    extract_claims,
    load_seed_entries,
    result_tier_for_url,
    route,
    validate_entry,
)
from rhi_mynd.lattice import WorldPolicy
from rhi_mynd.mcp import handle_message
from rhi_mynd.research import ResearchOrgan
from rhi_mynd.store import Store
from rhi_mynd.world import WorldInterface

FRANCE_RC = json.dumps({"data": {"objects": [{
    "names": {"common": "France"},
    "capitals": [{"name": "Paris"}],
    "population": 68000000, "region": "Europe"}]}})
FRANCE_WB = json.dumps([{"page": 1}, [{
    "name": "France", "capitalCity": "Paris",
    "region": {"value": "Europe & Central Asia"},
    "incomeLevel": {"value": "High income"}}]])
FRANCE_WB_WRONG = json.dumps([{"page": 1}, [{
    "name": "France", "capitalCity": "Lyon",
    "region": {"value": "Europe & Central Asia"},
    "incomeLevel": {"value": "High income"}}]])
FRANCE_WIKI = json.dumps({"pages": [{
    "title": "France",
    "excerpt": "France is a country in Europe. Its capital is Paris."}]})

OWNER_ENTRY = {
    "id": "test_library", "name": "Test Library API",
    "homepage": "https://library.example",
    "category": "books_history", "domains": ["books", "library"],
    "keywords": ["book", "library", "catalog"],
    "url_template": "https://library.example/search?q={query}",
    "response_format": "json", "trust_tier": "reference",
    "publisher_type": "independent",
    "terms_note": "Test fixture source.",
    "rate_limit_s": 0.5, "enabled_default": True,
    "extraction": {
        "kind": "json", "items_path": "results",
        "fields": {"title": "title", "author": "author"},
        "claim_template": "{title} by {author}",
        "predicate": "author", "subject_field": "title",
        "value_field": "author", "required": ["title", "author"],
    },
}


def _fetcher(fixtures):
    def fetch(url, triggered_by):
        for host, text in fixtures.items():
            if host in url:
                return True, text, "fixture"
        return False, None, "no fixture for host"
    return fetch


class CatalogTestBase(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.home = os.path.join(self._tmp.name, "brain")
        self.store = Store(self.home)
        self.mind = self.store.open()
        self.clock = [1000.0]

    def tearDown(self):
        self.store.release_lock()
        self._tmp.cleanup()

    def make_organ(self, fixtures=None, allowlist=None, enabled=True,
                   research_config=None, catalog_config=None,
                   ai_fetcher=None, use_fetcher=True):
        policy = WorldPolicy(
            inbox_roots=[os.path.join(self.home, "inbox")],
            outbox_dir=os.path.join(self.home, "outbox"),
            http_enabled=True,
            http_allowlist=allowlist if allowlist is not None else [
                "api.restcountries.com", "api.worldbank.org",
                "api.wikimedia.org", "library.example",
                "raw.githubusercontent.com"],
        )
        world = WorldInterface(self.home, policy, self.mind.gate,
                               self.mind.ledger)
        world.ensure_dirs()
        research = ResearchOrgan(self.mind, world,
                                 config=research_config or {})
        config = {"enabled": enabled, "top_k": 3}
        config.update(catalog_config or {})
        organ = CatalogOrgan(self.mind, world, research, self.home,
                             config=config,
                             fetcher=_fetcher(fixtures or {}) if use_fetcher
                             else None,
                             now_fn=lambda: self.clock[0],
                             ai_fetcher=ai_fetcher)
        os.environ.setdefault("RESTCOUNTRIES_API_KEY", "test-key")
        organ.set_enabled("rest_countries", True)
        return organ

    def events(self, name):
        return [e for e in self.mind.ledger.entries() if e["event"] == name]


class SeedSchemaTest(unittest.TestCase):
    def test_seed_entries_all_valid(self):
        entries = load_seed_entries()
        self.assertGreaterEqual(len(entries), 40)
        for entry in entries:
            self.assertEqual(validate_entry(entry.to_dict()), [],
                             f"{entry.id} invalid")

    def test_seed_spread(self):
        entries = load_seed_entries()
        categories = {e.category for e in entries}
        self.assertEqual(categories, {
            "reference", "scholarly", "books_history", "news",
            "primary_government", "earth_space_life", "code_tech",
            "culture_practical", "search", "ai_services"})
        publishers = {e.publisher_type for e in entries}
        self.assertEqual(publishers, {
            "state", "corporate", "independent", "academic",
            "community", "primary"})
        news = [e for e in entries if e.category == "news"]
        self.assertGreaterEqual(len(news), 10)
        self.assertGreaterEqual(
            len({e.publisher_type for e in news}), 3)

    def test_url_templates_well_formed(self):
        for entry in load_seed_entries():
            self.assertTrue(entry.host, entry.id)
            self.assertTrue(entry.url_template.startswith("https://"),
                            entry.id)

    def test_validate_entry_rejects_bad(self):
        self.assertTrue(validate_entry({"id": "Bad ID"}))
        bad = dict(OWNER_ENTRY, trust_tier="gospel")
        self.assertTrue(any("trust_tier" in e for e in validate_entry(bad)))
        bad = dict(OWNER_ENTRY,
                   url_template="http://library.example/?q={query}")
        self.assertTrue(any("https" in e for e in validate_entry(bad)))
        bad = dict(OWNER_ENTRY,
                   url_template="https://library.example/?q={bogus}")
        self.assertTrue(any("placeholder" in e for e in validate_entry(bad)))
        self.assertEqual(validate_entry(OWNER_ENTRY), [])


class RoutingTest(unittest.TestCase):
    def setUp(self):
        self.entries = load_seed_entries()

    def top_ids(self, question):
        return [r["catalog_id"] for r in route(question, self.entries, {}, 3)]

    def test_routing_expectations(self):
        self.assertIn("world_bank",
                      self.top_ids("what is the capital of France?"))
        self.assertIn("cia_factbook",
                      self.top_ids("what is the capital of France?"))
        self.assertIn("pubchem", self.top_ids("chemical formula of water"))
        self.assertIn("open_meteo_forecast",
                      self.top_ids("weather in Dayton Ohio"))
        self.assertIn("usgs_earthquakes",
                      self.top_ids("latest earthquake magnitude"))
        self.assertIn("pypi", self.top_ids("python requests package version"))
        self.assertIn("gutendex",
                      self.top_ids("who wrote Pride and Prejudice?"))
        self.assertIn("wiktionary", self.top_ids("define serendipity"))
        self.assertIn("iss_position", self.top_ids("ISS position right now"))
        news_top = self.top_ids("latest news today")
        self.assertTrue(all(
            next(e for e in self.entries if e.id == i).category == "news"
            for i in news_top))

    def test_routing_deterministic_and_weighted(self):
        first = route("capital of France", self.entries, {}, 3)
        second = route("capital of France", self.entries, {}, 3)
        self.assertEqual(first, second)
        boosted = route("capital of France", self.entries,
                        {"cia_factbook": 1.5}, 3)
        # v1.5.4: the guaranteed reference slot fetches
        # first; weights order the remaining slots.
        self.assertTrue(boosted[0].get("guaranteed"))
        non_guaranteed = [r for r in boosted
                          if not r.get("guaranteed")]
        self.assertEqual(non_guaranteed[0]["catalog_id"],
                         "cia_factbook")

    def test_disabled_entries_do_not_route(self):
        for entry in self.entries:
            if entry.id == "world_bank":
                entry.enabled = False
        self.assertNotIn("world_bank",
                         self.top_ids("what is the capital of France?"))


class ExtractionTest(unittest.TestCase):
    def setUp(self):
        self.by_id = {e.id: e for e in load_seed_entries()}

    def test_json_extraction(self):
        result = extract_claims(self.by_id["rest_countries"], FRANCE_RC,
                                "capital of France",
                                "https://api.restcountries.com/countries/v5/name?q=France")
        self.assertEqual(len(result.claims), 1)
        claim = result.claims[0]
        self.assertEqual(claim["subject"], "France")
        self.assertEqual(claim["predicate"], "capital")
        self.assertEqual(claim["value"], "Paris")
        self.assertIn("Paris", claim["text"])

    def test_json_follow_ids(self):
        first = extract_claims(
            self.by_id["pubmed"],
            json.dumps({"esearchresult": {"idlist": ["123", "456"]}}),
            "cancer study", "https://eutils.ncbi.nlm.nih.gov/esearch")
        self.assertEqual(first.follow_ids, ["123", "456"])
        second = extract_claims(
            self.by_id["pubmed"],
            json.dumps({"result": {"uids": ["123"], "123": {
                "title": "A cancer study", "fulljournalname": "Nature",
                "pubdate": "2026"}}}),
            "cancer study", "https://eutils.ncbi.nlm.nih.gov/esummary")
        self.assertEqual(len(second.claims), 1)
        self.assertIn("A cancer study", second.claims[0]["text"])

    def test_rss_extraction(self):
        feed = ("<rss><channel><item><title>Storm hits coast</title>"
                "<description>A major storm made landfall today. "
                "Winds reached 120 km/h.</description>"
                "<link>https://news.example/1</link></item>"
                "<item><title>Markets steady</title>"
                "<description>Stocks were flat.</description>"
                "<link>https://news.example/2</link></item>"
                "</channel></rss>")
        result = extract_claims(self.by_id["bbc_news"], feed,
                                "storm news today",
                                "https://feeds.bbci.co.uk/news/rss.xml")
        self.assertTrue(result.claims)
        self.assertIn("Storm hits coast", result.claims[0]["text"])
        self.assertEqual(result.claims[0]["url"], "https://news.example/1")

    def test_text_and_csv_extraction(self):
        text_result = extract_claims(
            self.by_id["wikipedia_search"], "not json", "anything",
            "https://en.wikipedia.org/x")
        self.assertEqual(text_result.claims, [])
        csv_text = ("Entity,Code,Year,Life expectancy\n"
                    "France,FRA,2020,82.5\nFrance,FRA,2022,83.1\n"
                    "Japan,JPN,2022,84.9\n")
        csv_result = extract_claims(self.by_id["our_world_in_data"],
                                    csv_text, "life expectancy France",
                                    "https://ourworldindata.org/grapher/x.csv")
        self.assertTrue(csv_result.claims)
        self.assertIn("France", csv_result.claims[0]["text"])
        self.assertIn("83.1", csv_result.claims[0]["text"])

    def test_relevance_gate(self):
        self.assertTrue(claim_relevant(
            "France: capital Paris", "what is the capital of France?"))
        self.assertFalse(claim_relevant(
            "The 2026 World Cup final is in July",
            "who won the 2099 World Cup?"))
        self.assertFalse(claim_relevant(
            "Stocks were flat today", "capital of France"))
        # A stray numeric token (an ISBN fragment) without any
        # entity token is not relevance.
        self.assertFalse(claim_relevant(
            "Toronto Parkdale: ISBN 978-0-7710-2099-5",
            "who won the 2099 World Cup?"))
        # Generic frame words alone never make a claim relevant.
        self.assertFalse(claim_relevant(
            "MGM was listed on the New York Stock Exchange",
            "stock price of FakeCorpXYZ"))
        self.assertTrue(claim_relevant(
            "The 2099 World Cup host city is unknown",
            "who won the 2099 World Cup?"))


class OrganAskTest(CatalogTestBase):
    def test_disabled_catalog_fetches_nothing(self):
        organ = self.make_organ(
            {"api.restcountries.com": FRANCE_RC}, enabled=False)
        result = organ.ask_catalog("what is the capital of France?")
        self.assertTrue(result["abstained"])
        self.assertFalse(result["catalog_enabled"])
        self.assertEqual(self.events("catalog_fetch"), [])
        denials = self.events("catalog_fetch_denied")
        self.assertTrue(any(d["data"]["reason"] == "catalog_disabled"
                            for d in denials))

    def test_corroboration_promotes_through_research_pipeline(self):
        organ = self.make_organ({
            "api.restcountries.com": FRANCE_RC,
            "api.worldbank.org": FRANCE_WB,
            "api.wikimedia.org": FRANCE_WIKI,
        })
        result = organ.ask_catalog("what is the capital of France?")
        self.assertFalse(result["abstained"])
        self.assertIn("Paris", result["answer"])
        for claim in result["claims"]:
            self.assertTrue(claim["url"])
            self.assertTrue(claim["source"])
        corroborated = [c for c in result["claims"]
                        if c["corroboration"] == "corroborated"]
        self.assertTrue(corroborated)
        frag = self.mind.memory.get(corroborated[0]["hash"])
        self.assertEqual(frag.tier, "canon_eligible")
        self.assertTrue(self.events("claim_promoted"))
        self.assertTrue(self.events("catalog_route"))
        self.assertTrue(self.events("catalog_stat"))

    def test_disagreement_shown_not_resolved(self):
        organ = self.make_organ({
            "api.restcountries.com": FRANCE_RC,
            "api.worldbank.org": FRANCE_WB_WRONG,
        })
        result = organ.ask_catalog("what is the capital of France?")
        self.assertTrue(result["disagreements"])
        self.assertIn("Sources disagree", result["answer"])
        self.assertTrue(self.events("catalog_disagreement"))
        contested = [c for c in result["claims"]
                     if c["corroboration"] == "contested"]
        self.assertTrue(contested)

    def test_abstention_on_unanswerable(self):
        organ = self.make_organ({
            "api.restcountries.com": "[]",
            "api.worldbank.org": json.dumps([{"page": 1}, []]),
            "api.wikimedia.org": json.dumps({"pages": []}),
        })
        result = organ.ask_catalog("what is the capital of Zorblaxia?")
        self.assertTrue(result["abstained"])
        self.assertEqual(result["claims"], [])
        goals = [g for g in organ.research.goals()
                 if g["id"] == result["goal_id"]]
        self.assertEqual(goals[0]["status"], "open")

    def test_off_allowlist_denied(self):
        organ = self.make_organ(
            {"api.restcountries.com": FRANCE_RC},
            allowlist=["api.worldbank.org"])
        result = organ.ask_catalog("what is the capital of France?")
        rc_route = next(r for r in result["routes"]
                        if r["catalog_id"] == "rest_countries")
        self.assertEqual(rc_route["denial"], "gate")
        self.assertFalse(rc_route["fetched"])

    def test_rate_limit_enforced(self):
        organ = self.make_organ({
            "api.restcountries.com": FRANCE_RC,
            "api.worldbank.org": FRANCE_WB,
        })
        organ.ask_catalog("what is the capital of France?")
        result = organ.ask_catalog("what is the capital of France?")
        denials = [r for r in result["routes"]
                   if r.get("denial") == "rate_limit"]
        self.assertTrue(denials)
        self.clock[0] += 3600.0
        result = organ.ask_catalog("what is the capital of France?")
        self.assertFalse(result["abstained"])

    def test_daily_budget_not_denied(self):
        # v1.5.4 (B: "shouldnt be a budget"): the daily
        # fetch count is a statistic, never a denial. Even
        # with the old day limit at zero, interactive asks
        # fetch and answer.
        organ = self.make_organ(
            {"api.restcountries.com": FRANCE_RC},
            research_config={"max_fetches_per_day": 0})
        result = organ.ask_catalog("what is the capital of France?")
        self.assertFalse(result["abstained"])
        denials = [r for r in result["routes"]
                   if r.get("denial") == "budget_day"]
        self.assertEqual(denials, [])
        day_denials = [e for e in self.mind.ledger.entries()
                       if e["event"] == "catalog_fetch_denied"
                       and e["data"].get("reason") == "budget_day"]
        self.assertEqual(day_denials, [])

    def test_stats_learning_bounds(self):
        organ = self.make_organ({
            "api.restcountries.com": FRANCE_RC,
            "api.worldbank.org": FRANCE_WB,
        })
        organ.ask_catalog("what is the capital of France?")
        stats = organ.stats()
        self.assertIn("rest_countries", stats)
        for row in stats.values():
            self.assertGreaterEqual(row["weight"], 0.5)
            self.assertLessEqual(row["weight"], 1.5)
        self.assertGreater(stats["rest_countries"]["weight"], 1.0)
        self.assertGreaterEqual(stats["rest_countries"]["corroborations"], 1)

    def test_dependency_chain_weather(self):
        fixtures = {
            "geocoding-api.open-meteo.com": json.dumps({"results": [{
                "name": "Dayton", "country": "United States",
                "latitude": 39.7589, "longitude": -84.1916,
                "population": 137644}]}),
            "api.open-meteo.com": json.dumps({"current": {
                "temperature_2m": 21.5, "wind_speed_10m": 12.0,
                "time": "2026-12-03T00:00"}}),
            "api.weather.gov": json.dumps({"properties": {
                "forecast": "https://api.weather.gov/forecast/dayton"}}),
        }

        def fetcher(url, triggered_by):
            if "api.weather.gov/forecast" in url:
                return True, json.dumps({"properties": {"periods": [{
                    "name": "Today", "temperature": 70,
                    "temperatureUnit": "F", "shortForecast": "Sunny"}]}}), "fixture"
            for host, text in fixtures.items():
                if host in url:
                    return True, text, "fixture"
            return False, None, "no fixture"

        policy = WorldPolicy(
            inbox_roots=[os.path.join(self.home, "inbox")],
            outbox_dir=os.path.join(self.home, "outbox"),
            http_enabled=True,
            http_allowlist=["geocoding-api.open-meteo.com",
                            "api.open-meteo.com", "api.weather.gov"])
        world = WorldInterface(self.home, policy, self.mind.gate,
                               self.mind.ledger)
        world.ensure_dirs()
        research = ResearchOrgan(self.mind, world, config={})
        organ = CatalogOrgan(self.mind, world, research, self.home,
                             config={"enabled": True, "top_k": 3},
                             fetcher=fetcher, now_fn=lambda: self.clock[0])
        result = organ.ask_catalog("weather in Dayton Ohio")
        self.assertFalse(result["abstained"], result)
        self.assertIn("21.5", result["answer"])


class ManagementTest(CatalogTestBase):
    def test_add_remove_enable_disable_round_trip(self):
        organ = self.make_organ()
        result = organ.add_entry(OWNER_ENTRY)
        self.assertTrue(result["ok"], result)
        self.assertTrue(os.path.exists(
            os.path.join(self.home, "catalog", "test_library.json")))
        listed = {r["id"]: r for r in organ.list_entries()}
        self.assertEqual(listed["test_library"]["origin"], "owner")
        self.assertTrue(listed["test_library"]["enabled"])
        self.assertTrue(self.events("catalog_added"))

        result = organ.set_enabled("test_library", False)
        self.assertTrue(result["ok"])
        listed = {r["id"]: r for r in organ.list_entries()}
        self.assertFalse(listed["test_library"]["enabled"])
        result = organ.set_enabled("test_library", True)
        self.assertTrue(result["ok"])
        listed = {r["id"]: r for r in organ.list_entries()}
        self.assertTrue(listed["test_library"]["enabled"])
        self.assertTrue(self.events("catalog_enabled"))

        result = organ.remove_entry("test_library")
        self.assertTrue(result["ok"])
        self.assertFalse(os.path.exists(
            os.path.join(self.home, "catalog", "test_library.json")))
        listed = {r["id"]: r for r in organ.list_entries()}
        self.assertNotIn("test_library", listed)
        self.assertTrue(self.events("catalog_removed"))

    def test_add_invalid_reports_errors(self):
        organ = self.make_organ()
        result = organ.add_entry({"id": "x"})
        self.assertFalse(result["ok"])
        self.assertTrue(result["errors"])
        self.assertFalse(os.path.exists(
            os.path.join(self.home, "catalog", "x.json")))

    def test_seed_remove_and_restore(self):
        organ = self.make_organ()
        result = organ.remove_entry("wikipedia_search")
        self.assertTrue(result["ok"])
        self.assertEqual(result["origin"], "seed")
        listed = {r["id"]: r for r in organ.list_entries()}
        self.assertFalse(listed["wikipedia_search"]["enabled"])
        result = organ.set_enabled("wikipedia_search", True)
        self.assertTrue(result["ok"])
        listed = {r["id"]: r for r in organ.list_entries()}
        self.assertTrue(listed["wikipedia_search"]["enabled"])
        self.assertEqual(listed["wikipedia_search"]["origin"], "seed")

    def test_management_persists_across_rebuild(self):
        organ = self.make_organ()
        organ.add_entry(OWNER_ENTRY)
        organ.set_enabled("bbc_news", False)
        organ2 = self.make_organ()
        listed = {r["id"]: r for r in organ2.list_entries()}
        self.assertIn("test_library", listed)
        self.assertFalse(listed["bbc_news"]["enabled"])

    def test_proposal_lifecycle(self):
        organ = self.make_organ()
        result = organ.propose_entry(OWNER_ENTRY, reason="test proposal")
        self.assertTrue(result["ok"])
        listed = {r["id"] for r in organ.list_entries()}
        self.assertNotIn("test_library", listed)
        proposals = organ.proposals()
        self.assertEqual([p["id"] for p in proposals], ["test_library"])
        result = organ.approve_proposal("test_library")
        self.assertTrue(result["ok"])
        listed = {r["id"] for r in organ.list_entries()}
        self.assertIn("test_library", listed)
        self.assertEqual(organ.proposals(), [])
        self.assertTrue(self.events("catalog_proposal_approved"))

    def test_add_with_test_fetch(self):
        organ = self.make_organ({
            "library.example": json.dumps({"results": [{
                "title": "A Test Book", "author": "A. Writer"}]})})
        result = organ.add_entry(OWNER_ENTRY, test=True)
        self.assertTrue(result["ok"], result)
        self.assertTrue(result["test"]["ok"], result["test"])
        self.assertEqual(result["test"]["claims_extracted"], 1)
        # A test fetch ingests nothing.
        self.assertEqual(self.events("catalog_claim"), [])

    def test_unknown_id_errors(self):
        organ = self.make_organ()
        self.assertFalse(organ.remove_entry("nope")["ok"])
        self.assertFalse(organ.set_enabled("nope", True)["ok"])


class SessionAndCliTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.home = os.path.join(self._tmp.name, "brain")

    def tearDown(self):
        self._tmp.cleanup()

    def test_session_management_and_disabled_ask(self):
        with MyndSession.open(self.home) as session:
            result = session.catalog_add(OWNER_ENTRY)
            self.assertTrue(result["ok"], result)
            listed = {r["id"]: r for r in session.catalog_list()}
            self.assertEqual(listed["test_library"]["origin"], "owner")
            status = session.catalog_status()
            self.assertFalse(status["enabled"])
            self.assertGreaterEqual(status["entries"], 61)
            result = session.ask_catalog("what is the capital of France?")
            self.assertTrue(result["abstained"])
            self.assertFalse(result["catalog_enabled"])
            result = session.catalog_set_enabled("test_library", False)
            self.assertTrue(result["ok"])
            result = session.catalog_remove("test_library")
            self.assertTrue(result["ok"])

    def test_mcp_ask_catalog(self):
        with MyndSession.open(self.home) as session:
            init = handle_message(session, {
                "jsonrpc": "2.0", "id": 1, "method": "initialize",
                "params": {"protocolVersion": "2024-11-05",
                           "capabilities": {}, "clientInfo": {"name": "t"}}})
            self.assertIn("result", init)
            handle_message(session, {
                "jsonrpc": "2.0", "method": "notifications/initialized"})
            response = handle_message(session, {
                "jsonrpc": "2.0", "id": 2, "method": "tools/call",
                "params": {"name": "mynd_ask_catalog",
                           "arguments": {"question": "capital of France?"}}})
            self.assertIn("result", response, response)

    def _cli(self, *argv):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = cli.main(["--home", self.home, *argv])
        return code, out.getvalue()

    def test_cli_catalog_round_trip(self):
        code, out = self._cli("catalog", "list")
        self.assertEqual(code, 0)
        self.assertIn("wikipedia_search", out)
        entry_path = os.path.join(self._tmp.name, "entry.json")
        with open(entry_path, "w", encoding="utf-8") as fh:
            json.dump(OWNER_ENTRY, fh)
        code, out = self._cli("catalog", "add", entry_path)
        self.assertEqual(code, 0, out)
        self.assertIn("test_library", out)
        code, out = self._cli("catalog", "disable", "test_library")
        self.assertEqual(code, 0)
        code, out = self._cli("catalog", "list")
        self.assertIn("test_library", out)
        code, out = self._cli("catalog", "remove", "test_library")
        self.assertEqual(code, 0)
        code, out = self._cli("catalog", "status")
        self.assertEqual(code, 0)
        self.assertIn("Catalog:", out)

    def test_cli_catalog_add_invalid(self):
        entry_path = os.path.join(self._tmp.name, "bad.json")
        with open(entry_path, "w", encoding="utf-8") as fh:
            json.dump({"id": "x"}, fh)
        err = io.StringIO()
        with contextlib.redirect_stderr(err):
            code = cli.main(["--home", self.home, "catalog", "add", entry_path])
        self.assertEqual(code, 1)
        self.assertIn("Could not add", err.getvalue())

    def test_cli_catalog_add_interactive(self):
        answers = iter([
            "Prompt Library", "", "https://prompt.example",
            "https://prompt.example/search?q={query}",
            "books, library", "book, library",
            "reference", "independent", "books_history", "json",
            "results", "title=title, author=author",
            "{title} by {author}", "author",
        ])
        with mock.patch("builtins.input", lambda prompt="": next(answers)), \
                mock.patch("sys.stdin") as stdin:
            stdin.isatty.return_value = True
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                code = cli.main(["--home", self.home, "catalog", "add"])
        self.assertEqual(code, 0, out.getvalue())
        self.assertTrue(os.path.exists(
            os.path.join(self.home, "catalog", "prompt_library.json")))

    def test_cli_ask(self):
        code, out = self._cli("ask", "what is the capital of France?")
        self.assertEqual(code, 0)
        self.assertIn("disabled", out)


AI_ENTRY = {
    "id": "test_ai", "name": "Test AI",
    "homepage": "https://ai.example/",
    "category": "ai_services", "domains": ["ai"],
    "keywords": ["capital", "ai"],
    "url_template": "https://ai.example/v1/chat/completions",
    "response_format": "json", "trust_tier": "model",
    "publisher_type": "corporate",
    "terms_note": "Test fixture AI service.",
    "rate_limit_s": 0.0, "enabled_default": True, "general": True,
    "auth": "optional_key_env", "auth_env": "TEST_AI_KEY",
    "entry_type": "ai_service", "base_url": "https://ai.example/v1",
    "model": "test-1",
    "extraction": {"kind": "ai_chat", "max_sentences": 3},
}


def _ai_fetcher(answers, record=None):
    """answers: host-substring -> content, or callable(question, url)."""
    def fetch(url, payload, headers, triggered_by):
        if record is not None:
            record.append({"url": url, "payload": payload,
                           "headers": headers})
        question = payload["messages"][0]["content"]
        if callable(answers):
            content = answers(question, url)
        else:
            content = next((text for host, text in answers.items()
                            if host in url), "I do not know the answer.")
        return True, json.dumps({"choices": [{"message": {
            "content": content}}]}), "fixture"
    return fetch


class SearchEngineTest(CatalogTestBase):
    def test_search_entries_seed_state(self):
        by_id = {e.id: e for e in load_seed_entries()}
        for eid in ("brave_search", "mojeek_search", "bing_search",
                    "google_pse"):
            entry = by_id[eid]
            self.assertEqual(entry.category, "search")
            self.assertEqual(entry.auth, "optional_key_env")
            self.assertFalse(entry.enabled_default, eid)
            self.assertEqual(entry.extraction["kind"], "search_results")
        self.assertEqual(by_id["brave_search"].auth_header,
                         "X-Subscription-Token")
        self.assertEqual(by_id["google_pse"].env_params,
                         {"cx": "GOOGLE_PSE_CX"})
        # DuckDuckGo stays the no-key default.
        self.assertEqual(by_id["duckduckgo"].auth, "none")
        self.assertTrue(by_id["duckduckgo"].enabled_default)

    def test_unconfigured_search_engine_does_not_route(self):
        organ = self.make_organ()
        self.assertTrue(organ.set_enabled("brave_search", True)["ok"])
        with mock.patch.dict(os.environ, {}, clear=False):
            os.environ.pop("BRAVE_SEARCH_API_KEY", None)
            result = organ.ask_catalog("search the web for France")
            listed = {e["id"]: e for e in organ.list_entries()}
            self.assertFalse(listed["brave_search"]["key_configured"])
        routed = [r["catalog_id"] for r in result["routes"]]
        self.assertNotIn("brave_search", routed)

    def test_search_result_tiers_by_publisher(self):
        self.assertEqual(result_tier_for_url("https://www.bbc.com/news/x"),
                         ("news", "state"))
        self.assertEqual(
            result_tier_for_url("https://www.foxnews.com/politics/x"),
            ("news", "corporate"))
        self.assertEqual(result_tier_for_url("https://www.cdc.gov/x"),
                         ("primary_data", "primary"))
        self.assertEqual(result_tier_for_url("https://example.edu/paper"),
                         ("scholarly", "academic"))
        self.assertEqual(
            result_tier_for_url("https://random-blog.example/post"),
            ("community", "community"))
        # The owner's own catalog wins over the built-in map.
        self.assertEqual(
            result_tier_for_url("https://www.bbc.com/news/x",
                                {"bbc.com": ("reference", "primary")}),
            ("reference", "primary"))

    def test_search_extraction_and_same_page_no_double_count(self):
        brave = json.dumps({"web": {"results": [{
            "title": "France - BBC News",
            "description": "Paris is the capital of France, a country "
                           "in Western Europe with a long history.",
            "url": "https://www.bbc.com/news/france"}]}})
        mojeek = json.dumps({"response": {"results": [{
            "title": "France - BBC News",
            "desc": "Paris is the capital of France, a country "
                    "in Western Europe with a long history.",
            "url": "https://www.bbc.com/news/france"}]}})
        organ = self.make_organ(
            fixtures={"api.search.brave.com": brave,
                      "mojeek.com": mojeek},
            allowlist=["api.search.brave.com", "www.mojeek.com"],
            catalog_config={"top_k": 5, "max_fetches_per_ask": 8})
        self.assertTrue(organ.set_enabled("brave_search", True)["ok"])
        self.assertTrue(organ.set_enabled("mojeek_search", True)["ok"])
        env = {"BRAVE_SEARCH_API_KEY": "k1", "MOJEEK_API_KEY": "k2"}
        with mock.patch.dict(os.environ, env):
            result = organ.ask_catalog(
                "search the web: what is the capital of France?")
        claims = [c for c in result["claims"] if "Paris" in c["text"]]
        self.assertTrue(claims, result)
        # Tiered by the result's publisher (BBC), not the engine.
        self.assertTrue(all(c["tier"] == "news" for c in claims))
        # Both engines surfaced the SAME page: one registrable
        # domain, so no corroboration and no promotion — an
        # aggregator echo is not independent evidence.
        self.assertTrue(all(c["corroboration"] == "single_source"
                            for c in claims))
        for claim in claims:
            frag = self.mind.memory.get(claim["hash"])
            self.assertEqual(frag.tier, "claim")

    def test_google_pse_missing_cx_is_key_missing(self):
        organ = self.make_organ(
            fixtures={"googleapis.com": "{}"},
            allowlist=["www.googleapis.com"])
        self.assertTrue(organ.set_enabled("google_pse", True)["ok"])
        with mock.patch.dict(os.environ,
                             {"GOOGLE_PSE_API_KEY": "k"}, clear=False):
            os.environ.pop("GOOGLE_PSE_CX", None)
            result = organ.ask_catalog("search the web for France")
        self.assertNotIn("google_pse",
                         [r["catalog_id"] for r in result["routes"]])


class AiServiceTest(CatalogTestBase):
    def test_ai_validation(self):
        self.assertEqual(validate_entry(AI_ENTRY), [])
        bad = dict(AI_ENTRY, trust_tier="reference")
        self.assertTrue(any("model" in e for e in validate_entry(bad)))
        bad = dict(AI_ENTRY, base_url="http://ai.example/v1",
                   url_template="http://ai.example/v1/chat/completions")
        self.assertTrue(any("https" in e for e in validate_entry(bad)))
        local = dict(AI_ENTRY, base_url="http://localhost:11434/v1",
                     url_template="http://localhost:11434/v1/chat/completions")
        self.assertEqual(validate_entry(local), [])
        bad = dict(AI_ENTRY, url_template="https://ai.example/other")
        self.assertTrue(any("chat/completions" in e
                            for e in validate_entry(bad)))

    def test_prompt_contains_only_the_question(self):
        record = []
        organ = self.make_organ(
            allowlist=["ai.example"],
            catalog_config={"top_k": 6, "max_fetches_per_ask": 10},
            ai_fetcher=_ai_fetcher(
                {"ai.example": "Paris is the capital of France, a "
                               "country in Western Europe."},
                record=record))
        self.assertTrue(organ.add_entry(AI_ENTRY)["ok"])
        with mock.patch.dict(os.environ, {"TEST_AI_KEY": "secret"}):
            result = organ.ask_catalog("what is the capital of France?")
        self.assertEqual(len(record), 1)
        payload = record[0]["payload"]
        self.assertEqual(payload["messages"], [
            {"role": "user",
             "content": "what is the capital of France?"}])
        self.assertEqual(record[0]["headers"],
                         {"Authorization": "Bearer secret"})
        claims = [c for c in result["claims"] if c["tier"] == "model"]
        self.assertTrue(claims)
        self.assertTrue(all(c["corroboration"] == "single_source"
                            for c in claims))
        # The key never reaches the ledger.
        ledger_text = json.dumps(
            [e["data"] for e in self.mind.ledger.entries()])
        self.assertNotIn("secret", ledger_text)

    def test_two_ais_agreeing_never_promote(self):
        def answers(question, url):
            if "ai-one" in url:
                return ("Poseidonia is the capital of Atlantis, a "
                        "city beneath the waves.")
            return ("Poseidonia is the capital of Atlantis, a city "
                    "beneath the waves, indeed.")
        organ = self.make_organ(
            allowlist=["ai-one.example", "ai-two.example"],
            catalog_config={"top_k": 5},
            ai_fetcher=_ai_fetcher(answers))
        one = dict(AI_ENTRY, id="ai_one", name="AI One",
                   homepage="https://ai-one.example/",
                   base_url="https://ai-one.example/v1",
                   url_template="https://ai-one.example/v1/chat/completions")
        two = dict(AI_ENTRY, id="ai_two", name="AI Two",
                   homepage="https://ai-two.example/",
                   base_url="https://ai-two.example/v1",
                   url_template="https://ai-two.example/v1/chat/completions")
        self.assertTrue(organ.add_entry(one)["ok"])
        self.assertTrue(organ.add_entry(two)["ok"])
        with mock.patch.dict(os.environ, {"TEST_AI_KEY": "k"}):
            result = organ.ask_catalog("what is the capital of Atlantis?")
        claims = [c for c in result["claims"] if c["tier"] == "model"]
        self.assertEqual(len(claims), 2, result["claims"])
        for claim in claims:
            self.assertEqual(claim["corroboration"], "single_source")
            frag = self.mind.memory.get(claim["hash"])
            self.assertEqual(frag.tier, "claim",
                             "model claim promoted on AI agreement")
            self.assertEqual(frag.corroborated_by, [])

    def test_model_promotes_on_trusted_nonmodel_corroboration(self):
        organ = self.make_organ(
            fixtures={"api.wikimedia.org": FRANCE_WIKI},
            allowlist=["api.wikimedia.org", "ai.example"],
            research_config={"trusted_domains": ["wikimedia.org"]},
            catalog_config={"top_k": 10, "max_fetches_per_ask": 12},
            ai_fetcher=_ai_fetcher(
                {"ai.example": "France: France is a country in Europe, "
                               "its capital is Paris, indeed."}))
        self.assertTrue(organ.add_entry(AI_ENTRY)["ok"])
        with mock.patch.dict(os.environ, {"TEST_AI_KEY": "k"}):
            result = organ.ask_catalog("what is the capital of France?")
        claims = [c for c in result["claims"] if c["tier"] == "model"]
        self.assertTrue(claims, result["claims"])
        frag = self.mind.memory.get(claims[0]["hash"])
        self.assertEqual(frag.tier, "canon_eligible")
        promoted = [e for e in self.events("claim_promoted")
                    if e["data"]["hash"] == claims[0]["hash"]]
        self.assertTrue(promoted)
        self.assertEqual(promoted[0]["data"]["via"],
                         "trusted_corroboration")

    def test_model_one_untrusted_source_is_not_enough(self):
        organ = self.make_organ(
            fixtures={"api.wikimedia.org": FRANCE_WIKI},
            allowlist=["api.wikimedia.org", "ai.example"],
            catalog_config={"top_k": 10, "max_fetches_per_ask": 12},
            ai_fetcher=_ai_fetcher(
                {"ai.example": "France: France is a country in Europe, "
                               "its capital is Paris, indeed."}))
        self.assertTrue(organ.add_entry(AI_ENTRY)["ok"])
        with mock.patch.dict(os.environ, {"TEST_AI_KEY": "k"}):
            result = organ.ask_catalog("what is the capital of France?")
        claims = [c for c in result["claims"] if c["tier"] == "model"]
        self.assertTrue(claims, result["claims"])
        frag = self.mind.memory.get(claims[0]["hash"])
        self.assertEqual(frag.tier, "claim",
                         "one untrusted non-model source promoted a "
                         "model claim")

    def test_model_contradicted_by_canon_goes_contested(self):
        canon = self.mind.memory.add(
            "Paris is the capital of France and its largest city.")
        canon.canon = True
        organ = self.make_organ(
            allowlist=["ai.example"],
            catalog_config={"top_k": 6, "max_fetches_per_ask": 10},
            ai_fetcher=_ai_fetcher(
                {"ai.example": "The capital of France is not Paris "
                               "but Lyon, a city in the east."}))
        self.assertTrue(organ.add_entry(AI_ENTRY)["ok"])
        with mock.patch.dict(os.environ, {"TEST_AI_KEY": "k"}):
            result = organ.ask_catalog("what is the capital of France?")
        claims = [c for c in result["claims"] if c["tier"] == "model"]
        self.assertTrue(claims, result["claims"])
        frag = self.mind.memory.get(claims[0]["hash"])
        self.assertTrue(frag.contested)
        self.assertTrue(self.events("claim_contested"))

    def test_ai_without_key_is_denied_not_fetched(self):
        record = []
        organ = self.make_organ(
            allowlist=["ai.example"],
            ai_fetcher=_ai_fetcher({"ai.example": "Paris."},
                                   record=record))
        self.assertTrue(organ.add_entry(AI_ENTRY)["ok"])
        with mock.patch.dict(os.environ, {}, clear=False):
            os.environ.pop("TEST_AI_KEY", None)
            result = organ.ask_catalog("what is the capital of France?")
        self.assertEqual(record, [])
        self.assertNotIn("test_ai",
                         [r["catalog_id"] for r in result["routes"]])


class IaFullTextTest(CatalogTestBase):
    def test_full_text_follow_path(self):
        metadata = json.dumps({"response": {"docs": [{
            "identifier": "prideprejudice00aust",
            "title": "Pride and Prejudice"}]}})
        full_text = (
            "It is a truth universally acknowledged, that a single "
            "man in possession of a good fortune, must be in want "
            "of a wife. However little known the feelings or views "
            "of such a man may be on his first entering a "
            "neighbourhood, this truth is so well fixed in the "
            "minds of the surrounding families.")
        organ = self.make_organ(
            fixtures={"advancedsearch.php": metadata,
                      "download/": full_text},
            allowlist=["archive.org"],
            catalog_config={"top_k": 5, "max_fetches_per_ask": 8})
        result = organ.ask_catalog(
            "full text Pride and Prejudice truth universally acknowledged")
        claims = [c for c in result["claims"]
                  if c["source"] == "internet_archive_text"]
        self.assertTrue(claims, result)
        self.assertTrue(any("truth universally acknowledged"
                            in c["text"] for c in claims))
        self.assertTrue(all(c["subject"] == "Pride and Prejudice"
                            for c in claims))
        self.assertTrue(all(c["predicate"] == "full text"
                            for c in claims))
        fetches = [e["data"]["url"] for e in self.events("catalog_fetch")
                   if e["data"].get("ok")]
        self.assertTrue(any("_djvu.txt" in u for u in fetches))


class RobotsPostureTest(CatalogTestBase):
    def test_robots_validation_and_seed_posture(self):
        bad = dict(OWNER_ENTRY, robots="ignore")
        self.assertTrue(any("robots" in e for e in validate_entry(bad)))
        good = dict(OWNER_ENTRY, robots="api_terms")
        self.assertEqual(validate_entry(good), [])
        by_id = {e.id: e for e in load_seed_entries()}
        # Documented public APIs carry api_terms; feeds and
        # ordinary pages keep full robots respect.
        self.assertEqual(by_id["nws_weather"].robots, "api_terms")
        self.assertEqual(by_id["arxiv"].robots, "api_terms")
        self.assertEqual(by_id["bbc_news"].robots, "respect")
        self.assertEqual(by_id["internet_archive_text"].robots, "respect")

    def test_api_terms_skips_robots_but_ledgers(self):
        import urllib.robotparser
        organ = self.make_organ(
            allowlist=["library.example"], use_fetcher=False,
            catalog_config={"top_k": 6, "max_fetches_per_ask": 10})
        # Pre-seed a robots parser that disallows everything.
        parser = urllib.robotparser.RobotFileParser()
        parser.parse(["User-agent: *", "Disallow: /"])
        organ.world._robots["library.example"] = parser
        entry = dict(OWNER_ENTRY, robots="api_terms")
        self.assertTrue(organ.add_entry(entry)["ok"])
        result = organ.ask_catalog("book catalog test")
        route = next(r for r in result["routes"]
                     if r["catalog_id"] == "test_library")
        # Robots was skipped (ledgered), so the fetch proceeded
        # to the network and failed there — never a robots denial.
        self.assertNotEqual(route["denial"], "robots")
        skips = [e for e in self.events("robots_check")
                 if "not consulted" in e["data"]["reason"]]
        self.assertTrue(skips)
        # Same setup with respect posture: robots denies.
        self.assertTrue(organ.set_enabled("test_library", False)["ok"])
        entry2 = dict(OWNER_ENTRY, id="test_library2", robots="respect")
        self.assertTrue(organ.add_entry(entry2)["ok"])
        result2 = organ.ask_catalog("book catalog test")
        route2 = next(r for r in result2["routes"]
                      if r["catalog_id"] == "test_library2")
        self.assertEqual(route2["denial"], "robots")


class GateAndDependencyFixTest(CatalogTestBase):
    def test_subdomain_wildcard_gate(self):
        from rhi_mynd.lattice import Gate, WorldPolicy
        gate = Gate()
        policy = WorldPolicy(http_enabled=True,
                             http_allowlist=["*.restcountries.com"])
        ok, _ = gate.decide_world(
            "fetch_url", "https://files-03.restcountries.com/v3.1/x",
            1, policy)
        self.assertTrue(ok)
        ok, _ = gate.decide_world(
            "fetch_url", "https://restcountries.com.evil.example/x",
            1, policy)
        self.assertFalse(ok)
        ok, _ = gate.decide_world(
            "fetch_url", "https://evilrestcountries.com/x", 1, policy)
        self.assertFalse(ok)

    def test_catalog_domains_include_wildcard(self):
        organ = self.make_organ()
        entry = dict(OWNER_ENTRY, allow_subdomains=True)
        self.assertTrue(organ.add_entry(entry)["ok"])
        self.assertIn("*.library.example", organ.catalog.domains())
        self.assertIn("library.example", organ.catalog.domains())

    def test_dependency_retry_with_bare_place_name(self):
        geocode_empty = json.dumps({"generationtime_ms": 0.1})
        geocode_dayton = json.dumps({"results": [{
            "name": "Dayton", "country": "United States",
            "latitude": 39.7589, "longitude": -84.1916,
            "population": 137644}]})
        forecast = json.dumps({"current": {
            "temperature_2m": 11.2, "wind_speed_10m": 14.0,
            "time": "2026-12-03T05:00"}})

        def fetch(url, triggered_by):
            if "name=Dayton&" in url or "name=Dayton%20" in url \
                    and "Ohio" not in url:
                return True, geocode_dayton, "fixture"
            if "geocoding-api" in url:
                return True, geocode_empty, "fixture"
            if "api.open-meteo.com" in url:
                return True, forecast, "fixture"
            return False, None, "no fixture"

        from rhi_mynd.catalog import CatalogOrgan as CO
        policy = WorldPolicy(
            inbox_roots=[os.path.join(self.home, "inbox")],
            outbox_dir=os.path.join(self.home, "outbox"),
            http_enabled=True,
            http_allowlist=["geocoding-api.open-meteo.com",
                            "api.open-meteo.com", "api.weather.gov"])
        world = WorldInterface(self.home, policy, self.mind.gate,
                               self.mind.ledger)
        world.ensure_dirs()
        research = ResearchOrgan(self.mind, world, config={})
        organ = CO(self.mind, world, research, self.home,
                   config={"enabled": True, "top_k": 3,
                           "max_fetches_per_ask": 10},
                   fetcher=fetch, now_fn=lambda: self.clock[0])
        result = organ.ask_catalog("weather in Dayton Ohio")
        self.assertFalse(result["abstained"], result)
        self.assertIn("11.2", result["answer"])
        self.assertIn("Dayton", result["answer"])


if __name__ == "__main__":
    unittest.main()
