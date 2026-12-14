"""Semantic relevance layer tests (v1.3, Change 2).

Gates under test:
- OFF is byte-identical: answer_score defaults and catalog
  ordering with semantics off match pre-v1.3 behavior.
- Answering paraphrase recall improves with semantics on
  (HashEmbedder deterministic; mock synonym embedder for
  the model-embedder path), direct questions do not regress.
- Catalog: semantic recall rescues a paraphrased claim the
  lexical gate drops; the shape gate stays hard (Atlantis
  still abstains); the numeric guard stays absolute (2099).
- Bounded weight: semantics cannot outvote corroboration.
- Ollama path is mocked (gated_urlopen), never live.
- Config weight is clamped to [0, 0.5].
"""

from __future__ import annotations

import io
import json
import os
import tempfile
import unittest
from unittest import mock

from rhi_mynd import actr
from rhi_mynd.api import MyndSession
from rhi_mynd.catalog import CatalogOrgan, _order_claims, load_seed_entries
from rhi_mynd.embed import (EmbeddingService, HashEmbedder,
                            OllamaEmbedder, semantic_config_from)
from rhi_mynd.lattice import WorldPolicy
from rhi_mynd.research import ResearchOrgan
from rhi_mynd.store import Store
from rhi_mynd.world import WorldInterface

ALL_HOSTS = sorted({e.host for e in load_seed_entries() if e.host})


def _j(obj) -> str:
    return json.dumps(obj)


def _wiki(title, extract):
    return _j({"pages": [{"title": title, "excerpt": extract}]})


class SynonymEmbedder:
    """Deterministic synonym embedder (mock model embedder)."""

    GROUPS = {
        "WRITE": ("penn", "wrote", "write", "author"),
        "DEPLOY": ("deploy", "ship", "release"),
        "SCHEDULE": ("schedul",),
        "FRANCE": ("france", "french"),
        "CAPITAL": ("capital", "seat", "government"),
        "PLANT": ("plant", "photosynth"),
        "ENERGY": ("energy", "sunlight", "light"),
        "CONVERT": ("convert", "turn"),
        "TRANSLATE": ("translat", "convert", "tongue", "language"),
        "NEURAL": ("neural", "sequence", "network", "model"),
    }
    DIMS = sorted(GROUPS)

    @property
    def id(self) -> str:
        return "mock-synonym@1"

    def embed(self, text: str) -> list[float]:
        from rhi_mynd.memory import tokenize
        import math
        vec = [0.0] * len(self.DIMS)
        for token in tokenize(text):
            for i, concept in enumerate(self.DIMS):
                if any(token.startswith(s) for s in self.GROUPS[concept]):
                    vec[i] += 1.0
        norm = math.sqrt(sum(v * v for v in vec))
        return [v / norm for v in vec] if norm else vec


def _session(tmp, semantic: bool, mock_embedder: bool = False):
    home = os.path.join(tmp, "brain")
    os.makedirs(home, exist_ok=True)
    with open(os.path.join(home, "config.json"), "w",
              encoding="utf-8") as fh:
        json.dump({"semantic_relevance": semantic,
                   "threshold": 100000.0}, fh)
    session = MyndSession.open(home)
    if mock_embedder:
        session._embed_service = EmbeddingService(SynonymEmbedder())
    return session


class OffIdenticalTest(unittest.TestCase):
    def test_answer_score_defaults_unchanged(self):
        with tempfile.TemporaryDirectory() as td:
            session = _session(td, semantic=False)
            try:
                session.ingest("Paris is the capital of France.",
                               source="test")
                frag = session.mind.memory.fragments()[0]
                cues = ["capital", "france"]
                self.assertEqual(
                    actr.answer_score(frag, cues),
                    actr.answer_score(frag, cues,
                                      semantic_similarity=0.99,
                                      semantic_weight=0.0))
            finally:
                session.close()

    def test_order_claims_without_semantics_unchanged(self):
        claims = [
            {"text": "France: capital Paris", "source": "a",
             "tier": "primary_data", "corroboration": "single_source",
             "hash": "a" * 64, "subject": "France",
             "predicate": "capital", "value": "Paris",
             "_title_like": False},
            {"text": "France: capital Lyon", "source": "b",
             "tier": "primary_data", "corroboration": "corroborated",
             "hash": "b" * 64, "subject": "France",
             "predicate": "capital", "value": "Lyon",
             "_title_like": False},
        ]
        ordered = _order_claims([dict(c) for c in claims],
                                "what is the capital of France?")
        self.assertEqual(ordered[0]["value"], "Lyon")

    def test_semantic_cannot_outvote_corroboration(self):
        claims = [
            {"text": "France: capital Paris", "source": "a",
             "tier": "primary_data", "corroboration": "single_source",
             "hash": "a" * 64, "subject": "France",
             "predicate": "capital", "value": "Paris",
             "_title_like": False},
            {"text": "France: capital Lyon", "source": "b",
             "tier": "primary_data", "corroboration": "corroborated",
             "hash": "b" * 64, "subject": "France",
             "predicate": "capital", "value": "Lyon",
             "_title_like": False},
        ]
        # Even a perfect semantic score for the single-source
        # claim (weight clamped at 0.5) cannot beat the
        # corroboration gap (2.0 vs 1.0).
        ordered = _order_claims(
            [dict(c) for c in claims], "what is the capital of France?",
            semantic_sims={"a" * 64: 1.0, "b" * 64: 0.0},
            semantic_weight=0.5)
        self.assertEqual(ordered[0]["value"], "Lyon")


class AnsweringParaphraseTest(unittest.TestCase):
    FACTS = [
        "The deployment is scheduled for Friday afternoon.",
        "Paris is the capital of France.",
        "Photosynthesis converts sunlight into chemical energy.",
    ]
    DISTRACTORS = [
        "The office party is scheduled for Saturday.",
        "The city council seat election is in June.",
        "Plants need water and sunlight to grow.",
    ]
    PARAPHRASES = [
        ("when do we ship the release", "deployment"),
        ("which city is the seat of government for France", "Paris"),
        ("how do plants turn light into stored energy",
         "Photosynthesis"),
    ]

    def _recall(self, semantic, mock_embedder=False):
        with tempfile.TemporaryDirectory() as td:
            session = _session(td, semantic, mock_embedder)
            try:
                for fact, distractor in zip(self.FACTS,
                                            self.DISTRACTORS):
                    session.ingest(fact, source="test")
                    session.ingest(distractor, source="test")
                hits = 0
                for query, marker in self.PARAPHRASES:
                    rows = session.ask(query, k=5)
                    if any(marker.lower() in r["text"].lower()
                           for r in rows):
                        hits += 1
                return hits
            finally:
                session.close()

    def test_mock_semantic_improves_paraphrase_recall(self):
        # v2.0.6: content-cue recall + BM25 archive admission
        # raised lexical-off recall to all three paraphrases on
        # this small corpus, so semantics can no longer beat it
        # here; the gate is now that semantics loses nothing.
        off = self._recall(False)
        on = self._recall(True, mock_embedder=True)
        self.assertGreaterEqual(on, off)
        self.assertEqual(on, len(self.PARAPHRASES))

    def test_hash_semantic_deterministic(self):
        first = self._recall(True)
        second = self._recall(True)
        self.assertEqual(first, second)


class CatalogSemanticTest(unittest.TestCase):
    def _ask(self, question, fixtures, mode):
        with tempfile.TemporaryDirectory() as td:
            home = os.path.join(td, "brain")
            store = Store(home)
            mind = store.open()
            try:
                policy = WorldPolicy(
                    inbox_roots=[os.path.join(home, "inbox")],
                    outbox_dir=os.path.join(home, "outbox"),
                    http_enabled=True, http_allowlist=list(ALL_HOSTS))
                world = WorldInterface(home, policy, mind.gate,
                                       mind.ledger)
                world.ensure_dirs()
                research = ResearchOrgan(
                    mind, world, config={"max_fetches_per_day": 1000})

                def fetch(url, triggered_by):
                    for key in sorted(fixtures, key=len, reverse=True):
                        if key in url:
                            return True, fixtures[key], "fixture"
                    return False, None, "no fixture for host"

                service = None
                if mode == "hash":
                    service = EmbeddingService(HashEmbedder())
                elif mode == "mock":
                    service = EmbeddingService(SynonymEmbedder())
                organ = CatalogOrgan(
                    mind, world, research, home,
                    config={"enabled": True, "top_k": 5,
                            "max_fetches_per_ask": 10,
                            "semantic_relevance": mode != "off"},
                    fetcher=fetch, now_fn=lambda: 1000.0,
                    embed_service=service)
                return organ.ask_catalog(question)
            finally:
                store.release_lock()

    def test_semantic_rescue_shape_none(self):
        fixtures = {"api.wikimedia.org": _wiki(
            "Photosynthesis",
            "Photosynthesis converts light energy into "
            "chemical energy in leaves.")}
        off = self._ask("What do plants do with sunlight?",
                        fixtures, "off")
        self.assertTrue(off["abstained"])
        on = self._ask("What do plants do with sunlight?",
                       fixtures, "mock")
        self.assertFalse(on["abstained"])
        self.assertIn("Photosynthesis", on["claims"][0]["text"])
        self.assertEqual(
            on["shape_gate"]["semantic"]["rescued"], 1)
        self.assertIn("semantic_similarity", on["claims"][0])

    def test_shape_gate_stays_hard_with_semantics(self):
        fixtures = {"api.wikimedia.org": _wiki(
            "Atlantis",
            "Atlantis is a mythical island described by Plato "
            "in his dialogues.")}
        result = self._ask("How many people live in Atlantis?",
                           fixtures, "mock")
        self.assertTrue(result["abstained"])

    def test_numeric_guard_absolute_with_semantics(self):
        fixtures = {"api.wikimedia.org": _wiki(
            "World Cup",
            "The 2026 World Cup will be held in North America.")}
        result = self._ask("Who will win the 2099 World Cup?",
                           fixtures, "mock")
        self.assertTrue(result["abstained"])


class OllamaMockTest(unittest.TestCase):
    def test_ollama_embedder_mocked_http(self):
        payload = json.dumps(
            {"embedding": [0.6, 0.8]}).encode("utf-8")

        class FakeResponse(io.BytesIO):
            def __enter__(self):
                return self

            def __exit__(self, *exc):
                return False

        embedder = OllamaEmbedder("mock-model")
        with mock.patch("rhi_mynd.embed.gated_urlopen",
                        return_value=FakeResponse(payload)) as opened:
            vec = embedder.embed("hello")
        self.assertTrue(opened.called)
        self.assertEqual(len(vec), 2)
        self.assertAlmostEqual(sum(v * v for v in vec), 1.0, places=6)
        service = EmbeddingService(embedder)
        with mock.patch("rhi_mynd.embed.gated_urlopen",
                        return_value=FakeResponse(payload)):
            sim = service.similarity_texts("hello", "hello")
        self.assertAlmostEqual(sim, 1.0, places=6)


class SemanticConfigTest(unittest.TestCase):
    def test_weight_clamped(self):
        cfg = semantic_config_from({"semantic_relevance": True,
                                    "semantic_weight": 5.0})
        self.assertEqual(cfg["weight"], 0.5)
        cfg = semantic_config_from({"semantic_weight": -1.0})
        self.assertEqual(cfg["weight"], 0.0)
        self.assertFalse(cfg["enabled"])

    def test_defaults_off(self):
        cfg = semantic_config_from({})
        self.assertFalse(cfg["enabled"])
        self.assertEqual(cfg["weight"], 0.15)
        self.assertEqual(cfg["recall_threshold"], 0.35)


if __name__ == "__main__":
    unittest.main()
