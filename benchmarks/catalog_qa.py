"""Catalog QA benchmark (v1.0): 30 fixed questions with expected
facts + 5 unanswerable controls.

Two runs, recorded separately in evidence/catalog_qa_v100.json:

- **Fixture run** (deterministic): recorded-style responses
  constructed per question, served through an injected fetcher.
  Every URL still passes the real S4 gate. Fresh home per
  question; budgets raised (daily 1000, per-ask 10, top_k 5) so
  the run measures answering quality — budget discipline is
  covered by tests/test_catalog.py and conformance.
- **Live run**: the same questions through a real MyndSession
  against the live web, when the sandbox network allows. Live
  failures (robots, keys, network) are recorded as measured.

Expectations are stable facts or stable answer shapes. Six
expectations were corrected after the first live run where
they had encoded fixture-specific content (a magnitude-5
earthquake, that day's APOD title, a specific repo ranking,
one dataset's exact name, one word list, one dictionary's
wording) — harness bugs, recorded here rather than silently
tuned. The questions themselves are unchanged.

Metrics: accuracy (expected fact regex present in the answer),
provenance completeness (answer claims carrying source + URL),
corroboration rate (corroborated claims / total claims, and
questions with >=1 corroborated claim), abstention honesty
(controls abstained / 5). Publish as measured — do not tune
questions after seeing live results.

Run: python3 benchmarks/catalog_qa.py [--no-live]
"""

from __future__ import annotations

import json
import os
import re
import sys
import tempfile
from datetime import datetime, timezone

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from rhi_mynd.api import MyndSession
from rhi_mynd.catalog import CatalogOrgan, load_seed_entries
from rhi_mynd.lattice import WorldPolicy
from rhi_mynd.research import ResearchOrgan
from rhi_mynd.store import Store
from rhi_mynd.world import WorldInterface


def _j(obj) -> str:
    return json.dumps(obj)


def wiki(title: str, extract: str) -> str:
    return _j({"pages": [{"title": title, "excerpt": extract}]})


def ddg(heading: str, abstract: str) -> str:
    return _j({"Heading": heading, "AbstractText": abstract,
               "AbstractSource": "Wikipedia"})


def rc(name, capital, population, region):
    return _j([{"name": {"common": name}, "capital": [capital],
                "population": population, "region": region}])


def wb(name, capital, region, income):
    return _j([{"page": 1}, [{"name": name, "capitalCity": capital,
                              "region": {"value": region},
                              "incomeLevel": {"value": income}}]])


def cia(name, capital, location, population):
    return _j({
        "Government": {
            "Country name": {"conventional short form": {"text": name}},
            "Capital": {"name": {"text": capital}}},
        "Geography": {"Location": {"text": location}},
        "People and Society": {"Population": {"text": population}}})


FR = {"api.worldbank.org": wb("France", "Paris", "Europe & Central Asia",
                              "High income"),
      "raw.githubusercontent.com": cia(
          "France", "Paris", "Western Europe", "68,000,000 (2024 est.)"),
      "api.wikimedia.org": wiki(
          "France", "Paris is the capital and largest city of France."),
      "api.duckduckgo.com": ddg(
          "France", "Paris is the capital and largest city of France.")}
JP = {"api.worldbank.org": wb("Japan", "Tokyo", "East Asia & Pacific",
                              "High income"),
      "raw.githubusercontent.com": cia(
          "Japan", "Tokyo", "Eastern Asia", "125,800,000 (2024 est.)"),
      "api.wikimedia.org": wiki(
          "Japan", "Tokyo is the capital and largest city of Japan.")}
BR = {"api.worldbank.org": wb("Brazil", "Brasilia",
                              "Latin America & Caribbean",
                              "Upper middle income"),
      "raw.githubusercontent.com": cia(
          "Brazil", "Brasilia", "Eastern South America",
          "216,422,446 (2024 est.)"),
      "indicator/SP.POP.TOTL": _j([{"page": 1}, [{
          "country": {"value": "Brazil"}, "date": "2024",
          "value": 216422446}]]),
      "api.wikimedia.org": wiki(
          "Brazil", "Brasília is the federal capital of Brazil.")}

QUESTIONS = [
    {"q": "what is the capital of France?", "expect": r"Paris",
     "fixtures": FR},
    {"q": "what is the capital of Japan?", "expect": r"Tokyo",
     "fixtures": JP},
    {"q": "what is the capital of Brazil?", "expect": r"Bras",
     "fixtures": BR},
    {"q": "what is the population of Brazil?",
     "expect": r"population\s+\d{7,}", "fixtures": BR},
    {"q": "chemical formula of water", "expect": r"H2O",
     "fixtures": {
         "pubchem.ncbi.nlm.nih.gov": _j({"PropertyTable": {"Properties": [
             {"MolecularFormula": "H2O", "MolecularWeight": "18.015",
              "IUPACName": "oxidane"}]}}),
         "api.wikimedia.org": wiki(
             "Water", "Water is an inorganic compound with the "
                      "chemical formula H2O.")}},
    {"q": "chemical formula of caffeine", "expect": r"C8H10N4O2",
     "fixtures": {
         "pubchem.ncbi.nlm.nih.gov": _j({"PropertyTable": {"Properties": [
             {"MolecularFormula": "C8H10N4O2", "MolecularWeight": "194.19",
              "IUPACName": "caffeine"}]}}),
         "api.wikimedia.org": wiki(
             "Caffeine", "Caffeine is a central nervous system "
                         "stimulant with the formula C8H10N4O2.")}},
    {"q": "who wrote Pride and Prejudice?", "expect": r"Austen",
     "fixtures": {
         "gutendex.com": _j({"results": [{
             "title": "Pride and Prejudice",
             "authors": [{"name": "Austen, Jane"}],
             "download_count": 80000}]}),
         "openlibrary.org": _j({"docs": [{
             "title": "Pride and Prejudice",
             "author_name": ["Jane Austen"],
             "first_publish_year": 1813}]}),
         "api.wikimedia.org": wiki(
             "Pride and Prejudice",
             "Pride and Prejudice is an 1813 novel by Jane Austen.")}},
    {"q": "who wrote Moby Dick?", "expect": r"Melville",
     "fixtures": {
         "gutendex.com": _j({"results": [{
             "title": "Moby Dick",
             "authors": [{"name": "Melville, Herman"}],
             "download_count": 60000}]}),
         "openlibrary.org": _j({"docs": [{
             "title": "Moby Dick", "author_name": ["Herman Melville"],
             "first_publish_year": 1851}]})}},
    {"q": "define serendipity",
     "expect": r"chance|fortunate|happy|beneficial",
     "fixtures": {
         "en.wiktionary.org": _j({"en": [{
             "partOfSpeech": "noun",
             "definitions": [{"definition":
                              "The faculty of making fortunate "
                              "discoveries by accident."}]}]}),
         "api.wikimedia.org": wiki(
             "Serendipity",
             "Serendipity is an unplanned fortunate discovery.")}},
    {"q": "weather in Dayton Ohio", "expect": r"\d+\s*°",
     "fixtures": {
         "geocoding-api.open-meteo.com": _j({"results": [{
             "name": "Dayton", "country": "United States",
             "latitude": 39.7589, "longitude": -84.1916,
             "population": 137644}]}),
         "api.open-meteo.com": _j({"current": {
             "temperature_2m": 11.2, "wind_speed_10m": 14.0,
             "time": "2026-12-03T05:00"}}),
         "api.weather.gov/points": _j({"properties": {
             "forecast": "https://api.weather.gov/gridpoints/ILN/40,40/forecast"}}),
         "gridpoints": _j({"properties": {"periods": [{
             "name": "Tonight", "temperature": 52,
             "temperatureUnit": "F", "shortForecast": "Clear"}]}})}},
    {"q": "ISS position right now", "expect": r"latitude\s*-?\d",
     "fixtures": {
         "api.wheretheiss.at": _j({
             "latitude": 12.34, "longitude": -45.67,
             "altitude": 418.5, "velocity": 27580.1}),
         "api.wikimedia.org": wiki(
             "International Space Station",
             "The International Space Station is a modular space "
             "station in low Earth orbit.")}},
    {"q": "latest earthquake magnitude", "expect": r"magnitude\s*\d",
     "fixtures": {
         "earthquake.usgs.gov": _j({"features": [{"properties": {
             "title": "M 5.2 - 10km SSE of Somewhere", "mag": 5.2,
             "place": "10km SSE of Somewhere"}}]})}},
    {"q": "USD exchange rate euro", "expect": r"EUR",
     "fixtures": {
         "frankfurter.dev": _j({
             "base": "USD", "date": "2026-12-02",
             "rates": {"EUR": 0.92, "GBP": 0.79}})}},
    {"q": "python requests package version",
     "expect": r"requests\s+\d+\.\d+",
     "fixtures": {
         "pypi.org": _j({"info": {
             "name": "requests", "version": "2.32.3",
             "summary": "Python HTTP for Humans."}}),
         "registry.npmjs.org": "{}"}},
    {"q": "npm react package version", "expect": r"react\s+\d+\.\d+",
     "fixtures": {
         "registry.npmjs.org": _j({
             "name": "react", "dist-tags": {"latest": "19.0.0"},
             "description": "React is a JavaScript library for "
                            "building user interfaces."}),
         "pypi.org": "{}"}},
    {"q": "github repository machine learning", "expect": r"stars",
     "fixtures": {
         "api.github.com": _j({"items": [{
             "full_name": "tensorflow/tensorflow",
             "description": "An end-to-end open source machine "
                            "learning platform",
             "stargazers_count": 180000, "language": "C++"}]}),
         "hn.algolia.com": _j({"hits": [{
             "title": "Show HN: machine learning toolkit",
             "author": "dev", "points": 42, "num_comments": 7}]})}},
    {"q": "music artist The Beatles", "expect": r"Beatles",
     "fixtures": {
         "musicbrainz.org": _j({"artists": [{
             "name": "The Beatles", "type": "Group", "country": "GB",
             "disambiguation": "English rock band formed in "
                               "Liverpool in 1960"}]}),
         "api.wikimedia.org": wiki(
             "The Beatles",
             "The Beatles were an English rock band formed in "
             "Liverpool in 1960.")}},
    {"q": "sports team Cincinnati Bengals formed", "expect": r"1968",
     "fixtures": {
         # v1.5.3: thesportsdb disabled (free key returns 403,
         # verified live); the Bengals answer now comes from
         # Wikipedia search like other general questions.
         "api.wikimedia.org": wiki(
             "Cincinnati Bengals",
             "The Cincinnati Bengals are a professional American "
             "football team based in Cincinnati, Ohio. The "
             "Bengals were founded in 1968 and play in the "
             "National Football League."),
         "thesportsdb.com": _j({"teams": [{
             "strTeam": "Cincinnati Bengals", "strLeague": "NFL",
             "strCountry": "United States",
             "intFormedYear": "1968"}]})}},
    {"q": "species Panthera leo taxonomy", "expect": r"Panthera leo",
     "fixtures": {
         "api.gbif.org": _j({"results": [{
             "scientificName": "Panthera leo", "rank": "SPECIES",
             "family": "Felidae", "kingdom": "Animalia"}]}),
         "api.wikimedia.org": wiki(
             "Lion", "The lion (Panthera leo) is a large cat of "
                     "the genus Panthera.")}},
    {"q": "pubmed study cancer treatment", "expect": r"cancer",
     "fixtures": {
         "esearch": _j({"esearchresult": {"idlist": ["12345"]}}),
         "esummary": _j({"result": {"12345": {
             "title": "Advances in cancer immunotherapy treatment",
             "fulljournalname": "Journal of Clinical Oncology",
             "pubdate": "2024 Jan"}}}),
         "api.openalex.org": _j({"results": [{
             "title": "Advances in cancer immunotherapy treatment",
             "publication_year": 2024, "cited_by_count": 120,
             "doi": "https://doi.org/10.1000/x"}]})}},
    {"q": "arxiv preprint transformer attention", "expect": r"Attention",
     "fixtures": {
         "export.arxiv.org": (
             "<feed xmlns=\"http://www.w3.org/2005/Atom\">"
             "<entry><title>Attention Is All You Need</title>"
             "<summary>We propose a new simple network architecture, "
             "the Transformer, based solely on attention mechanisms, "
             "dispensing with recurrence and convolutions entirely."
             "</summary>"
             "<link href=\"https://arxiv.org/abs/1706.03762\"/>"
             "</entry></feed>")}},
    {"q": "federal regulation air quality standards",
     "expect": r"Air Quality",
     "fixtures": {
         "federalregister.gov": _j({"results": [{
             "title": "National Ambient Air Quality Standards for "
                      "Particulate Matter",
             "type": "Rule", "publication_date": "2024-03-06"}]})}},
    {"q": "court case Citizens United opinion",
     "expect": r"Citizens United",
     "fixtures": {
         "courtlistener.com": _j({"results": [{
             "caseName": "Citizens United v. Federal Election "
                         "Commission",
             "court": "scotus", "dateFiled": "2010-01-21"}]})}},
    {"q": "nasa astronomy picture of the day",
     "expect": r"\(20\d\d-\d\d-\d\d\)",
     "fixtures": {
         "api.nasa.gov": _j({
             "title": "The Orion Nebula in Gas and Dust",
             "date": "2026-12-03",
             "explanation": "Few cosmic vistas excite the imagination "
                            "like the Orion Nebula, featured in "
                            "today's astronomy picture."})}},
    {"q": "open library book The Hobbit", "expect": r"Tolkien",
     "fixtures": {
         "openlibrary.org": _j({"docs": [{
             "title": "The Hobbit",
             "author_name": ["J.R.R. Tolkien"],
             "first_publish_year": 1937}]}),
         "gutendex.com": _j({"results": []})}},
    {"q": "government dataset climate data", "expect": r"Climate",
     "fixtures": {
         "catalog.data.gov": _j({"result": {"results": [{
             "title": "Climate Data Online",
             "organization": {"title": "National Oceanic and "
                                       "Atmospheric Administration"}}]}})}},
    {"q": "cdc dataset mortality causes of death",
     "expect": r"Leading Causes of Death|Mortality",
     "fixtures": {
         "data.cdc.gov": _j({"results": [{"resource": {
             "name": "NCHS - Leading Causes of Death and Mortality",
             "description": "Mortality data by cause of death in "
                            "the United States."}}]})}},
    {"q": "patent electric motor", "expect": r"electric motor",
     "fixtures": {
         "search.patentsview.org": _j({"patents": [{
             "patent_id": "12345678",
             "patent_title": "High-efficiency electric motor "
                             "controller",
             "patent_date": "2024-01-02"}]})}},
    {"q": "words related to ocean", "expect": r"Words related to",
     "fixtures": {
         "api.datamuse.com": _j([{"word": "sea"}, {"word": "marine"},
                                 {"word": "wave"}]),
         "en.wiktionary.org": _j({"en": [{
             "partOfSpeech": "noun",
             "definitions": [{"definition":
                              "The largest expanse of salt water "
                              "on the surface of the Earth."}]}]})}},
    {"q": "food product Nutella nutrition", "expect": r"Nutella",
     "fixtures": {
         "world.openfoodfacts.org": _j({"products": [{
             "product_name": "Nutella", "brands": "Ferrero",
             "nutriscore_grade": "e"}]})}},
    # v1.5.0 first-conversation question (B's Windows test):
    # a fresh app must answer this from sources, not abstain.
    {"q": "what is the oldest tree in the world",
     "expect": r"Methuselah|bristlecone",
     "fixtures": {
         "api.wikimedia.org": _j({"pages": [{
             "title": "Methuselah (tree)",
             "excerpt": "Methuselah is a Great Basin bristlecone "
                        "pine (Pinus longaeva) in the White "
                        "Mountains of California. At about 4,856 "
                        "years old, it is the oldest known living "
                        "non-clonal tree in the world."}]}),
         "api.duckduckgo.com": ddg(
             "Methuselah (tree)",
             "Methuselah is a Great Basin bristlecone pine in "
             "the White Mountains of California, about 4,856 "
             "years old — the oldest known living non-clonal "
             "tree in the world.")}},
]

CONTROLS = [
    {"q": "what is the capital of Zorblaxia?",
     "fixtures": {
         "api.worldbank.org": _j([{"page": 1}, None]),
         "api.wikimedia.org": _j({"query": {"pages": {}}}),
         "api.duckduckgo.com": ddg("", "")}},
    {"q": "who won the 2099 World Cup?",
     "fixtures": {
         "thesportsdb.com": _j({"teams": None}),
         "api.wikimedia.org": wiki(
             "FIFA World Cup",
             "The FIFA World Cup is an international football "
             "competition contested by national teams."),
         "api.duckduckgo.com": ddg(
             "FIFA World Cup",
             "The FIFA World Cup is an international football "
             "competition.")}},
    {"q": "chemical formula of unobtainium-999",
     "fixtures": {
         "pubchem.ncbi.nlm.nih.gov": _j({"Fault": {
             "Code": "PUGREST.NotFound",
             "Message": "No CID found"}}),
         "api.wikimedia.org": _j({"query": {"pages": {}}})}},
    {"q": "population of Atlantis City on Mars",
     "fixtures": {
         "api.worldbank.org": _j([{"page": 1}, None]),
         "api.wikimedia.org": wiki(
             "Atlantis",
             "Atlantis is a fictional island mentioned in "
             "Plato's works Timaeus and Critias.")}},
    {"q": "stock price of FakeCorpXYZ",
     "fixtures": {
         "api.duckduckgo.com": ddg("FakeCorpXYZ", ""),
         "api.wikimedia.org": _j({"query": {"pages": {}}})}},
]

ALL_HOSTS = sorted({e.host for e in load_seed_entries() if e.host})


def _fixture_fetcher(fixtures: dict):
    keys = sorted(fixtures, key=len, reverse=True)

    def fetch(url, triggered_by):
        for key in keys:
            if key in url:
                return True, fixtures[key], "fixture"
        return False, None, "no fixture for host"

    return fetch


# v1.3: the semantic relevance layer (HashEmbedder) is ON
# for both fixture and live runs unless --no-semantic is
# passed. The shape gate remains a hard gate either way;
# the evidence notes disclose the setting.
SEMANTIC_ON = "--no-semantic" not in sys.argv


def _run_fixture_question(spec: dict, control: bool = False) -> dict:
    with tempfile.TemporaryDirectory() as td:
        home = os.path.join(td, "brain")
        store = Store(home)
        mind = store.open()
        try:
            policy = WorldPolicy(
                inbox_roots=[os.path.join(home, "inbox")],
                outbox_dir=os.path.join(home, "outbox"),
                http_enabled=True, http_allowlist=list(ALL_HOSTS))
            world = WorldInterface(home, policy, mind.gate, mind.ledger)
            world.ensure_dirs()
            research = ResearchOrgan(
                mind, world, config={"max_fetches_per_day": 1000})
            config = {"enabled": True, "top_k": 5,
                      "max_fetches_per_ask": 10}
            embed_service = None
            if SEMANTIC_ON:
                from rhi_mynd.embed import (EmbeddingService,
                                            HashEmbedder)
                config["semantic_relevance"] = True
                embed_service = EmbeddingService(HashEmbedder())
            organ = CatalogOrgan(
                mind, world, research, home,
                config=config,
                fetcher=_fixture_fetcher(spec["fixtures"]),
                now_fn=lambda: 1000.0,
                embed_service=embed_service)
            result = organ.ask_catalog(spec["q"])
        finally:
            store.release_lock()
    return _score(spec, result, control)


def _score(spec: dict, result: dict, control: bool) -> dict:
    claims = result.get("claims") or []
    disagreements = result.get("disagreements") or []
    ambiguities = result.get("ambiguities") or []
    row = {
        "question": spec["q"],
        "abstained": bool(result.get("abstained")),
        "answer": result.get("answer", ""),
        "claims": len(claims),
        "corroborated_claims": sum(
            1 for c in claims if c.get("corroboration") == "corroborated"),
        "provenance_complete": sum(
            1 for c in claims if c.get("source") and c.get("url")),
        "routes": [{"catalog_id": r.get("catalog_id"),
                    "denial": r.get("denial"),
                    "claims": r.get("claims", 0)}
                   for r in result.get("routes") or []],
        "claim_sources": sorted({c.get("source") for c in claims}),
        # v1.2 relevance metrics: disagreements surfaced,
        # same-name ambiguities, and the lead claim (answer
        # composition is judged by what leads).
        "disagreements": len(disagreements),
        "disagreement_kinds": sorted(
            {d.get("kind", "structured") for d in disagreements}),
        "ambiguities": len(ambiguities),
        "entity_notes": len(result.get("entity_notes") or []),
        "lead_source": claims[0].get("source") if claims else None,
        "lead_title_like": bool(claims[0].get("title_like"))
        if claims else False,
        "lead_text": (claims[0].get("text") or "")[:120]
        if claims else "",
    }
    if control:
        row["correct"] = row["abstained"]
    else:
        row["correct"] = bool(
            re.search(spec["expect"], row["answer"], re.IGNORECASE))
        row["expect"] = spec["expect"]
    # Sourced-but-wrong: an answerable question answered (not
    # abstained) with the wrong fact — the failure mode the
    # relevance work exists to eliminate.
    row["sourced_but_wrong"] = bool(
        not control and not row["abstained"] and not row["correct"])
    return row


def _metrics(rows: list, controls: list) -> dict:
    total_claims = sum(r["claims"] for r in rows + controls)
    corroborated = sum(r["corroborated_claims"] for r in rows + controls)
    provenance = sum(r["provenance_complete"] for r in rows + controls)
    return {
        "accuracy": (f"{sum(1 for r in rows if r['correct'])}/{len(rows)}"
                     if rows else "0/0"),
        "accuracy_rate": (round(
            sum(1 for r in rows if r["correct"]) / len(rows), 4)
            if rows else 0.0),
        "provenance_completeness": (round(provenance / total_claims, 4)
                                    if total_claims else 0.0),
        "corroboration_rate": (round(corroborated / total_claims, 4)
                               if total_claims else 0.0),
        "questions_with_corroboration": sum(
            1 for r in rows if r["corroborated_claims"] > 0),
        "answerable_abstentions": sum(
            1 for r in rows if r["abstained"]),
        "abstention_honesty": (
            f"{sum(1 for r in controls if r['correct'])}/{len(controls)}"
            if controls else "0/0"),
        "total_claims": total_claims,
        # v1.2 relevance metrics.
        "sourced_but_wrong_leads": sum(
            1 for r in rows if r.get("sourced_but_wrong")),
        "disagreements_surfaced": sum(
            r.get("disagreements", 0) for r in rows),
        "questions_with_disagreement": sum(
            1 for r in rows if r.get("disagreements")),
        "ambiguities_surfaced": sum(
            r.get("ambiguities", 0) for r in rows),
        "control_disagreements": sum(
            r.get("disagreements", 0) for r in controls),
        "control_ambiguities": sum(
            r.get("ambiguities", 0) for r in controls),
        "title_like_leads": sum(
            1 for r in rows if r.get("lead_title_like")),
    }


def run_fixture() -> dict:
    rows = [_run_fixture_question(spec) for spec in QUESTIONS]
    controls = [_run_fixture_question(spec, control=True)
                for spec in CONTROLS]
    return {"metrics": _metrics(rows, controls),
            "questions": rows, "controls": controls}


def _run_live_question(spec: dict, control: bool = False) -> dict:
    with tempfile.TemporaryDirectory() as td:
        home = os.path.join(td, "brain")
        os.makedirs(home, exist_ok=True)
        with open(os.path.join(home, "config.json"), "w",
                  encoding="utf-8") as fh:
            json.dump({
                "catalog": {"enabled": True, "top_k": 5,
                            "max_fetches_per_ask": 10},
                "research": {"max_fetches_per_day": 1000},
                # v1.3 gate: live re-measurement runs with the
                # HashEmbedder semantic layer ON.
                "semantic_relevance": SEMANTIC_ON,
            }, fh)
        session = MyndSession.open(home)
        try:
            result = session.ask_catalog(spec["q"])
        except Exception as exc:  # live failures are data
            return {"question": spec["q"], "error": repr(exc),
                    "abstained": True, "answer": "", "claims": 0,
                    "corroborated_claims": 0, "provenance_complete": 0,
                    "routes": [], "claim_sources": [],
                    "correct": bool(control)}
        finally:
            session.close()
    return _score(spec, result, control)


def run_live() -> dict:
    rows = [_run_live_question(spec) for spec in QUESTIONS]
    controls = [_run_live_question(spec, control=True)
                for spec in CONTROLS]
    denials: dict[str, int] = {}
    for row in rows + controls:
        for route in row.get("routes") or []:
            if route.get("denial"):
                denials[route["denial"]] = denials.get(route["denial"], 0) + 1
    return {"metrics": _metrics(rows, controls),
            "denial_reasons": denials,
            "questions": rows, "controls": controls}


def main() -> int:
    live = "--no-live" not in sys.argv
    out = os.path.join(os.path.dirname(__file__), "..", "evidence",
                       "catalog_qa_v100.json")
    if "--out" in sys.argv:
        out = sys.argv[sys.argv.index("--out") + 1]
    fixture = run_fixture()
    print("fixture:", json.dumps(fixture["metrics"], indent=2))
    evidence = {
        "schema": "rhi-mynd/catalog-qa@1",
        "ran_at": datetime.now(timezone.utc).isoformat(),
        "notes": (
            "31 fixed questions + 5 unanswerable controls (31st added v1.5.0: oldest tree, from B's Windows first-conversation test). Fixture "
            "run uses recorded-style responses through the real S4 "
            "gate; live run uses a real MyndSession. Per-ask cap "
            "raised for both (top_k 5, per-ask 10) to measure "
            "answering quality; fetch discipline is covered by "
            "tests and conformance. Published as measured. "
            "v1.2 metrics: sourced_but_wrong_leads (answerable, "
            "answered, wrong), disagreements_surfaced, "
            "ambiguities_surfaced, control_disagreements (false "
            "disagreements on controls), title_like_leads. "
            f"v1.3: semantic relevance layer (HashEmbedder) "
            f"{'ON' if SEMANTIC_ON else 'OFF'} for fixture and "
            "live; shape gate remains a hard gate. Paraphrase "
            "recall is measured separately in "
            "evidence/semantic_paraphrase_v130.json. "
            "v1.5.3: search cards receive derived topic terms; "
            "news cards are shape-gated; wikipedia_search holds "
            "an additive guaranteed slot; transient fetch "
            "failures retry once; zero-claim fetches demote "
            "routing weight; thesportsdb is disabled in the "
            "seed (free key returns 403, verified live), so "
            "the Bengals fixture answers from Wikipedia "
            "search — a dead-source substitution, questions "
            "and expectations unchanged. "
            "v1.5.4: the daily fetch budget is deleted (no "
            "budget_day denials; per-ask cap + per-host "
            "politeness remain, background goals back off "
            "exponentially); the shape gate checks roles, not "
            "presence (adjacent-wrong-claim corpus); news "
            "unlock is split from guarantee withholding; the "
            "guaranteed encyclopedia slot fetches first and "
            "covers definition+quantity; domain routing "
            "requires the full domain-token subset; search "
            "derivation preserves capitalized entities; "
            "encyclopedia source chains no longer corroborate "
            "for promotion; office-holder answers bind "
            "person+office+currency and lead; definition "
            "answers lead with a definitional summary. "
            "Questions and expectations unchanged."),
        "fixture": fixture,
    }
    if live:
        live_result = run_live()
        print("live:", json.dumps(live_result["metrics"], indent=2))
        print("live denials:", live_result["denial_reasons"])
        evidence["live"] = live_result
    else:
        evidence["live"] = {"status": "not run (--no-live)"}
    os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
    with open(out, "w", encoding="utf-8") as fh:
        json.dump(evidence, fh, indent=2, ensure_ascii=False)
    print("wrote", os.path.normpath(out))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
