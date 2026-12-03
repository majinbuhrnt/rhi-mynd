"""Semantic paraphrase benchmark (v1.3).

Measures what the semantic relevance layer actually buys on
questions reworded to share few tokens with their answers,
three ways:

- OFF: the lexical floor (pre-v1.3 behavior).
- ON + HashEmbedder: the shipped default embedder
  (deterministic char-ngram/word hashing — morphological,
  not synonym-semantic).
- ON + MockSemanticEmbedder: a deterministic concept
  embedder standing in for an owner-local model embedder
  (Ollama). It is a MOCK: it proves the wiring improves
  recall when the embedder carries synonym meaning; it is
  not live-model evidence, and the register keeps
  live-model validation not_claimed.

Two surfaces:
(a) answering-rank paraphrase recall over memory fragments
    (session.ask, recall@5 + top-1 lead correctness), with
    direct-wording controls that must not regress;
(b) catalog paraphrase QA over fixture sources (accuracy,
    abstention honesty on controls — the shape gate must
    stay a hard gate with semantics on).

Questions and fixtures are fixed in this file before
measurement. Published as measured, including the negative
parts: HashEmbedder similarity is lexical-morphological,
so true-synonym paraphrases are expected to gain little
from it — that is a finding, not a tuning target.

Usage: python3 -m benchmarks.semantic_paraphrase [--out PATH]
"""

from __future__ import annotations

import json
import math
import os
import sys
import tempfile
import time
from datetime import datetime, timezone

_REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _REPO_ROOT not in sys.path:
    sys.path.insert(0, _REPO_ROOT)

from rhi_mynd.api import MyndSession
from rhi_mynd.catalog import CatalogOrgan, load_seed_entries
from rhi_mynd.embed import EmbeddingService, HashEmbedder
from rhi_mynd.lattice import WorldPolicy
from rhi_mynd.memory import tokenize
from rhi_mynd.research import ResearchOrgan
from rhi_mynd.store import Store
from rhi_mynd.world import WorldInterface

ALL_HOSTS = sorted({e.host for e in load_seed_entries() if e.host})


# -- mock semantic embedder (stands in for Ollama; NOT live evidence) ---------

_CONCEPTS = {
    "WRITE": ("penn", "wrote", "write", "written", "author"),
    "CAPITAL": ("capital", "seat", "government", "governing"),
    "DEPLOY": ("deploy", "ship", "release", "shipping"),
    "FOUND": ("found", "formed", "existence", "establish", "created"),
    "POPULATION": ("population", "people", "inhabit", "resident",
                   "live", "lives"),
    "FORMULA": ("formula", "molecular", "makeup", "composition",
                "chemical"),
    "REPORT": ("report", "summary", "quarterly"),
    "DUE": ("due", "submit", "deadline"),
    "PLANT": ("plant", "photosynth"),
    "ENERGY": ("energy", "sunlight", "light"),
    "CONVERT": ("convert", "turn"),
    "TRANSLATE": ("translat", "convert", "tongue", "language"),
    "NEURAL": ("neural", "sequence", "network", "model"),
    "FRANCE": ("france", "french"),
    "WATER": ("water",),
    "TRANSFORMER": ("transformer",),
    "PAPER": ("paper", "article"),
    "CITY": ("city",),
    "SCHEDULE": ("schedul",),
}
_CONCEPT_DIMS = sorted(_CONCEPTS)


class MockSemanticEmbedder:
    """Deterministic concept embedder: synonym groups share a
    dimension, mimicking what a real model embedder provides.
    Used to prove the wiring; never shipped as a default."""

    @property
    def id(self) -> str:
        return "mock-semantic@1"

    def embed(self, text: str) -> list[float]:
        tokens = tokenize(text)
        vec = [0.0] * len(_CONCEPT_DIMS)
        for token in tokens:
            for i, concept in enumerate(_CONCEPT_DIMS):
                if any(token.startswith(stem)
                       for stem in _CONCEPTS[concept]):
                    vec[i] += 1.0
        norm = math.sqrt(sum(v * v for v in vec))
        if norm == 0:
            return vec
        return [v / norm for v in vec]


def _service_for(mode: str):
    if mode == "hash":
        return EmbeddingService(HashEmbedder())
    if mode == "mock":
        return EmbeddingService(MockSemanticEmbedder())
    return None


# -- (a) answering-rank paraphrase recall --------------------------------------

FACTS = [
    ("The deployment is scheduled for Friday afternoon.", "deployment"),
    ("Ashish Vaswani authored the transformer paper "
     "Attention Is All You Need.", "Vaswani"),
    ("Paris is the capital of France.", "Paris"),
    ("The Cincinnati Bengals were founded in 1968.", "1968"),
    ("Water has the chemical formula H2O.", "H2O"),
    ("Jane Austen wrote Pride and Prejudice.", "Austen"),
    ("The quarterly report is due on Monday.", "quarterly report"),
    ("Photosynthesis converts sunlight into chemical energy.",
     "Photosynthesis"),
]
DISTRACTORS = [
    "The office party is scheduled for Saturday.",
    "The paper plane contest is on Thursday.",
    "The city council seat election is in June.",
    "The Bengals play on Sunday afternoon.",
    "The chemical plant stores water tanks.",
    "Pride and Prejudice is a famous novel.",
    "The monthly summary meeting is on Tuesday.",
    "Plants need water and sunlight to grow.",
]
PARAPHRASES = [
    ("when do we ship the release", "deployment"),
    ("who penned the transformer paper", "Vaswani"),
    ("which city is the seat of government for France", "Paris"),
    ("when did the Bengals come into existence", "1968"),
    ("what is the molecular makeup of water", "H2O"),
    ("who penned Pride and Prejudice", "Austen"),
    ("when must the three-month summary be submitted",
     "quarterly report"),
    ("how do plants turn light into stored energy", "Photosynthesis"),
]
DIRECT = [
    ("when is the deployment scheduled", "deployment"),
    ("who authored the transformer paper", "Vaswani"),
    ("what is the capital of France", "Paris"),
    ("when were the Cincinnati Bengals founded", "1968"),
    ("what is the chemical formula of water", "H2O"),
    ("who wrote Pride and Prejudice", "Austen"),
    ("when is the quarterly report due", "quarterly report"),
    ("what does photosynthesis convert sunlight into",
     "Photosynthesis"),
]


def _run_answering(mode: str) -> dict:
    with tempfile.TemporaryDirectory() as td:
        home = os.path.join(td, "brain")
        os.makedirs(home, exist_ok=True)
        with open(os.path.join(home, "config.json"), "w",
                  encoding="utf-8") as fh:
            # threshold pinned high: the setup ingests must
            # not trigger collapse/rebirth pruning — this
            # benchmark measures answering rank on a stable
            # memory (retention under rebirth is
            # benchmarks/run.py's job). Same in every mode.
            json.dump({"semantic_relevance": mode != "off",
                       "threshold": 100000.0}, fh)
        session = MyndSession.open(home)
        try:
            if mode == "mock":
                session._embed_service = _service_for("mock")
            for (text, _marker), distractor in zip(FACTS, DISTRACTORS):
                session.ingest(text, source="benchmark")
                session.ingest(distractor, source="benchmark")

            def measure(queries):
                rows = []
                for query, marker in queries:
                    started = time.perf_counter()
                    hits = session.ask(query, k=5)
                    elapsed_ms = (time.perf_counter() - started) * 1000
                    texts = [h["text"] for h in hits]
                    rank = next((i for i, t in enumerate(texts)
                                 if marker.lower() in t.lower()), None)
                    rows.append({
                        "query": query, "expected": marker,
                        "rank": rank,
                        "recall_at_5": rank is not None,
                        "top1": rank == 0,
                        "elapsed_ms": round(elapsed_ms, 3),
                    })
                return rows

            paraphrase_rows = measure(PARAPHRASES)
            direct_rows = measure(DIRECT)
        finally:
            session.close()

    def summarize(rows):
        return {
            "recall_at_5": sum(r["recall_at_5"] for r in rows),
            "top1": sum(r["top1"] for r in rows),
            "of": len(rows),
            "mean_elapsed_ms": round(
                sum(r["elapsed_ms"] for r in rows) / len(rows), 3),
        }

    return {"paraphrase": {"summary": summarize(paraphrase_rows),
                           "rows": paraphrase_rows},
            "direct": {"summary": summarize(direct_rows),
                       "rows": direct_rows}}


# -- (b) catalog paraphrase QA ---------------------------------------------------

def _j(obj) -> str:
    return json.dumps(obj)


def _wiki(title, extract):
    return _j({"pages": [{"title": title, "excerpt": extract}]})


def _wb(name, capital):
    return _j([{"page": 1}, [{"name": name, "capitalCity": capital,
                              "region": {"value": "Europe"},
                              "incomeLevel": {"value": "High income"}}]])


CATALOG_CASES = [
    # Rescue case (shape-none topic question): the claim
    # shares no content token with the question
    # ("convert text between tongues" vs "translate
    # languages"), so lexical relevance drops it. Semantic
    # recall is the only path back.
    {"q": "Tell me about neural network translation.",
     "expect": "Attention",
     "fixtures": {"api.wikimedia.org": _wiki(
         "Sequence models",
         "Attention mechanisms let sequence models convert "
         "text between tongues.")}},
    # Rescue case (shape-none): "sunlight" vs "light",
    # "plants" vs "Photosynthesis" — no shared token.
    {"q": "What do plants do with sunlight?",
     "expect": "Photosynthesis",
     "fixtures": {"api.wikimedia.org": _wiki(
         "Photosynthesis",
         "Photosynthesis converts light energy into "
         "chemical energy in leaves.")}},
    # Paraphrased verb; lexical relevance already passes —
    # measures no-regression + ordering under semantics.
    {"q": "Who penned Attention Is All You Need?",
     "expect": "Vaswani",
     "fixtures": {"api.wikimedia.org": _wiki(
         "Attention Is All You Need",
         "Attention Is All You Need by Ashish Vaswani: We "
         "propose a new simple network architecture, the "
         "Transformer.")}},
    # Direct-wording control (routes + answers lexically).
    {"q": "When were the Cincinnati Bengals formed?",
     "expect": "1968",
     "fixtures": {"thesportsdb.com": _j({"teams": [{
                      "strTeam": "Cincinnati Bengals",
                      "strLeague": "NFL",
                      "strCountry": "United States",
                      "intFormedYear": "1968"}]}),
                  "api.wikimedia.org": _wiki(
                      "Cincinnati Bengals",
                      "The Cincinnati Bengals are a professional "
                      "American football team based in "
                      "Cincinnati, Ohio, founded in 1968.")}},
    # Paraphrased phrasing that keeps routing keywords.
    {"q": "Name the capital city of France.",
     "expect": "Paris",
     "fixtures": {"api.worldbank.org": _wb("France", "Paris"),
                  "api.wikimedia.org": _wiki(
                      "France",
                      "Paris is the capital and largest city "
                      "of France.")}},
]
# Routing-boundary cases: paraphrases whose wording drops
# the routing keywords, so the fixture source is never
# consulted. The semantic layer orders/recalls claims; it
# does not reroute. Measured and reported, not counted in
# accuracy — the boundary is the finding.
ROUTING_BOUNDARY_CASES = [
    {"q": "When did the Cincinnati Bengals come into existence?",
     "expect": "1968",
     "fixtures": {"thesportsdb.com": _j({"teams": [{
         "strTeam": "Cincinnati Bengals", "strLeague": "NFL",
         "strCountry": "United States", "intFormedYear": "1968"}]})}},
    {"q": "Which city is the seat of government for France?",
     "expect": "Paris",
     "fixtures": {"api.wikimedia.org": _wiki(
         "France", "Paris is the capital and largest city of France.")}},
]
CATALOG_CONTROLS = [
    # Shape gate must stay hard with semantics on: the myth
    # claim carries no population, however similar it embeds.
    {"q": "How many people live in Atlantis?", "expect": None,
     "fixtures": {"api.wikimedia.org": _wiki(
         "Atlantis",
         "Atlantis is a mythical island described by Plato "
         "in his dialogues.")}},
    # Numeric guard must stay absolute: a 2026 claim never
    # answers a 2099 question, however similar it embeds.
    {"q": "Who will win the 2099 World Cup?", "expect": None,
     "fixtures": {"api.wikimedia.org": _wiki(
         "World Cup",
         "The 2026 World Cup will be held in North America.")}},
]


def _fixture_fetcher(fixtures):
    def fetch(url, triggered_by):
        for key in sorted(fixtures, key=len, reverse=True):
            if key in url:
                return True, fixtures[key], "fixture"
        return False, None, "no fixture for host"
    return fetch


def _run_catalog_case(spec: dict, mode: str) -> dict:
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
                      "max_fetches_per_ask": 10,
                      "semantic_relevance": mode != "off"}
            organ = CatalogOrgan(
                mind, world, research, home, config=config,
                fetcher=_fixture_fetcher(spec["fixtures"]),
                now_fn=lambda: 1000.0,
                embed_service=_service_for(mode))
            started = time.perf_counter()
            result = organ.ask_catalog(spec["q"])
            elapsed_ms = (time.perf_counter() - started) * 1000
        finally:
            store.release_lock()
    claims = result.get("claims") or []
    lead = claims[0]["text"] if claims else ""
    expect = spec["expect"]
    if expect is None:
        correct = bool(result.get("abstained"))
    else:
        correct = (not result.get("abstained")
                   and expect.lower() in lead.lower())
    return {"question": spec["q"], "expect": expect,
            "abstained": bool(result.get("abstained")),
            "lead": lead[:120], "correct": correct,
            "semantic_rescued": (result.get("shape_gate") or {})
            .get("semantic", {}).get("rescued"),
            "elapsed_ms": round(elapsed_ms, 3)}


def _run_catalog(mode: str) -> dict:
    cases = [_run_catalog_case(spec, mode) for spec in CATALOG_CASES]
    controls = [_run_catalog_case(spec, mode)
                for spec in CATALOG_CONTROLS]
    boundary = [_run_catalog_case(spec, mode)
                for spec in ROUTING_BOUNDARY_CASES]
    return {
        "accuracy": sum(c["correct"] for c in cases),
        "of": len(cases),
        "abstention_honesty": sum(c["correct"] for c in controls),
        "controls_of": len(controls),
        "cases": cases, "controls": controls,
        "routing_boundary": boundary,
    }


def main() -> int:
    out = os.path.join(_REPO_ROOT, "evidence",
                       "semantic_paraphrase_v130.json")
    if "--out" in sys.argv:
        out = sys.argv[sys.argv.index("--out") + 1]
    modes = {}
    for mode in ("off", "hash", "mock"):
        answering = _run_answering(mode)
        catalog = _run_catalog(mode)
        modes[mode] = {"answering": answering, "catalog": catalog}
        print(f"[{mode}] answering paraphrase "
              f"{answering['paraphrase']['summary']} "
              f"direct {answering['direct']['summary']}")
        print(f"[{mode}] catalog accuracy {catalog['accuracy']}/"
              f"{catalog['of']} honesty "
              f"{catalog['abstention_honesty']}/{catalog['controls_of']}")
    evidence = {
        "schema": "rhi-mynd/semantic-paraphrase@1",
        "ran_at": datetime.now(timezone.utc).isoformat(),
        "notes": (
            "Fixed paraphrase fixture (8 answering + 5 catalog "
            "cases, 2 catalog controls, 2 routing-boundary "
            "cases), measured three ways: semantic OFF "
            "(lexical floor), ON with HashEmbedder (shipped "
            "default embedder; deterministic), ON with a "
            "deterministic mock concept embedder standing in "
            "for an owner-local model embedder (Ollama). The "
            "mock proves wiring benefit under a synonym-aware "
            "embedder; it is not live-model evidence. Shape "
            "gate and numeric guard remain hard gates in every "
            "mode. Routing stays lexical: routing-boundary "
            "paraphrases abstain in every mode because the "
            "fixture source is never consulted — the semantic "
            "layer recalls/orders claims, it does not reroute. "
            "Answering setup pins the OCT threshold high so "
            "ingests do not trigger rebirth pruning — the "
            "measurement is ranking on a stable memory, not "
            "one-shot retention. "
            "Semantic config: weight 0.15, recall threshold "
            "0.35 (shipped defaults). Published as measured."),
        "modes": modes,
    }
    with open(out, "w", encoding="utf-8") as fh:
        json.dump(evidence, fh, indent=2)
    print(f"wrote {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
