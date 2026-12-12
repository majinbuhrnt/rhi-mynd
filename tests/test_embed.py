import json
import math
import os
import tempfile
import unittest
import urllib.error
from unittest import mock

from rhi_mynd import embed as E
from rhi_mynd.api import MyndSession
from rhi_mynd.memory import Fragment, content_hash, tokenize


class TestEmbed(unittest.TestCase):
    def test_deterministic(self):
        self.assertEqual(E.embed("quartz lantern"), E.embed("quartz lantern"))

    def test_self_similarity(self):
        self.assertAlmostEqual(E.similarity("quartz lantern flickers", "quartz lantern flickers"), 1.0, places=6)

    def test_similar_beats_dissimilar(self):
        near = E.similarity("quartz lantern flickers beside harbor", "quartz lantern glows beside harbor")
        far = E.similarity("quartz lantern flickers beside harbor", "velvet compass points toward orchards")
        self.assertGreater(near, far)

    def test_nearest_ranks(self):
        ranked = E.nearest("iron key unlocks door", ["iron key opens door", "paper crane drifts"], k=2)
        self.assertEqual(ranked[0][0], "iron key opens door")

    def test_farthest_pair(self):
        pair = E.farthest_pair(["alpha bravo", "alpha bravo charlie", "zulu yankee xray"])
        self.assertIn("zulu yankee xray", pair)


class FakeResponse:
    def __init__(self, payload: dict):
        self._body = json.dumps(payload).encode("utf-8")

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def read(self):
        return self._body


class FakeLedger:
    def __init__(self):
        self.events = []

    def append(self, event, data=None):
        self.events.append((event, data or {}))
        return {"event": event, "data": data or {}}


def make_fragment(text: str) -> Fragment:
    return Fragment(hash=content_hash(text), kind="text", text=text,
                    tokens=tokenize(text))


class TestHashEmbedder(unittest.TestCase):
    def test_id_and_module_parity(self):
        hasher = E.HashEmbedder()
        self.assertEqual(hasher.id, "hash-v1")
        self.assertEqual(hasher.embed("quartz lantern"), E.embed("quartz lantern"))
        self.assertEqual(E.HashEmbedder(32).id, "hash-v1:32")
        self.assertEqual(len(E.HashEmbedder(32).embed("x")), 32)

    def test_default_similarity_is_hash_cosine(self):
        a, b = "iron key unlocks the harbor door", "iron key opens the harbor gate"
        self.assertEqual(E.similarity(a, b), E.cosine(E.embed(a), E.embed(b)))


class TestHostGate(unittest.TestCase):
    def test_gate_rules(self):
        ok, _ = E.model_host_allowed("https://models.example.test", ["models.example.test"])
        self.assertTrue(ok)
        ok, _ = E.model_host_allowed("https://models.example.test", ["localhost"])
        self.assertFalse(ok)
        ok, _ = E.model_host_allowed("http://localhost:11434", ["localhost"])
        self.assertTrue(ok)
        ok, _ = E.model_host_allowed("http://127.0.0.1:11434", ["127.0.0.1"])
        self.assertTrue(ok)
        # Plain http off-loopback denied even when allowlisted.
        ok, _ = E.model_host_allowed("http://models.example.test", ["models.example.test"])
        self.assertFalse(ok)
        ok, _ = E.model_host_allowed("ftp://localhost/x", ["localhost"])
        self.assertFalse(ok)


class TestOllamaEmbedder(unittest.TestCase):
    def test_success_mocked_normalizes(self):
        captured = {}

        def fake_urlopen(request, timeout=None, **_kw):
            captured["url"] = request.full_url
            captured["payload"] = json.loads(request.data.decode("utf-8"))
            return FakeResponse({"embedding": [3.0, 4.0]})

        emb = E.OllamaEmbedder("mx")
        self.assertEqual(emb.id, "ollama:mx")
        with mock.patch("rhi_mynd.embed.gated_urlopen", fake_urlopen):
            vec = emb.embed("hello world")
        self.assertAlmostEqual(math.sqrt(sum(v * v for v in vec)), 1.0, places=9)
        self.assertAlmostEqual(vec[0], 0.6, places=9)
        self.assertTrue(captured["url"].endswith("/api/embeddings"))
        self.assertEqual(captured["payload"], {"model": "mx", "prompt": "hello world"})

    def test_gate_denied_before_network(self):
        emb = E.OllamaEmbedder("mx", base_url="http://example.com:11434")
        with mock.patch("rhi_mynd.embed.gated_urlopen") as urlopen:
            with self.assertRaises(E.EmbedError) as ctx:
                emb.embed("hello")
        self.assertEqual(ctx.exception.reason_class, "gate_denied")
        urlopen.assert_not_called()

    def test_bad_response(self):
        emb = E.OllamaEmbedder("mx")
        with mock.patch("rhi_mynd.embed.gated_urlopen",
                        return_value=FakeResponse({"nope": 1})):
            with self.assertRaises(E.EmbedError) as ctx:
                emb.embed("hello")
        self.assertEqual(ctx.exception.reason_class, "bad_response")


class TestEmbeddingService(unittest.TestCase):
    def ollama_service(self, ledger=None):
        return E.EmbeddingService(E.OllamaEmbedder("mx"),
                                  ledger_getter=(lambda: ledger) if ledger else None)

    def test_fallback_to_hash_ledgered_once_per_reason(self):
        ledger = FakeLedger()
        service = self.ollama_service(ledger)
        with mock.patch("rhi_mynd.embed.gated_urlopen",
                        side_effect=urllib.error.URLError("down")):
            vec, used = service.embed_text("hello world")
            vec2, used2 = service.embed_text("hello again")
        self.assertEqual(used, "hash-v1")
        self.assertEqual(vec, E.embed("hello world"))
        fallbacks = [d for ev, d in ledger.events if ev == "embed_fallback"]
        self.assertEqual(len(fallbacks), 1)  # once per session per reason
        self.assertEqual(fallbacks[0]["reason_class"], "unreachable")
        self.assertEqual(fallbacks[0]["fallback"], "hash-v1")
        # A different reason class ledgers again.
        err = urllib.error.HTTPError("http://localhost:11434/api/embeddings",
                                     500, "boom", hdrs=None, fp=None)
        with mock.patch("rhi_mynd.embed.gated_urlopen", side_effect=err):
            service.embed_text("third try")
        fallbacks = [d for ev, d in ledger.events if ev == "embed_fallback"]
        self.assertEqual(len(fallbacks), 2)
        self.assertEqual(fallbacks[1]["reason_class"], "http_error")

    def test_attach_hash_stores_nothing(self):
        service = E.EmbeddingService(E.HashEmbedder())
        frag = make_fragment("quartz lantern")
        self.assertFalse(service.attach(frag))
        self.assertIsNone(frag.embedding)
        self.assertEqual(frag.embedder_id, "hash-v1")

    def test_attach_ollama_stores_and_ledgers(self):
        ledger = FakeLedger()
        service = self.ollama_service(ledger)
        frag = make_fragment("quartz lantern")
        with mock.patch("rhi_mynd.embed.gated_urlopen",
                        return_value=FakeResponse({"embedding": [1.0, 0.0]})):
            self.assertTrue(service.attach(frag))
        self.assertEqual(frag.embedding, [1.0, 0.0])
        self.assertEqual(frag.embedder_id, "ollama:mx")
        attached = [d for ev, d in ledger.events if ev == "embedding_attached"]
        self.assertEqual(len(attached), 1)
        self.assertEqual(attached[0]["hash"], frag.hash)
        self.assertEqual(attached[0]["dim"], 2)
        self.assertNotIn("embedding", attached[0])  # vector itself never ledgered

    def test_attach_failure_stores_nothing(self):
        service = self.ollama_service(FakeLedger())
        frag = make_fragment("quartz lantern")
        with mock.patch("rhi_mynd.embed.gated_urlopen",
                        side_effect=urllib.error.URLError("down")):
            self.assertFalse(service.attach(frag))
        self.assertIsNone(frag.embedding)

    def test_mixed_embedder_retrieval(self):
        """Same-embedder vectors compare directly; others hash-fallback."""
        query = "iron key unlocks door"
        frag_match = make_fragment("zebra quantum waffle")
        frag_match.set_embedding([1.0, 0.0], "ollama:mx")
        frag_orth = make_fragment("velvet compass orchards")
        frag_orth.set_embedding([0.0, 1.0], "ollama:mx")
        frag_bare = make_fragment("iron key opens door")
        frag_other = make_fragment("iron key unlocks door")
        frag_other.set_embedding([1.0, 0.0], "ollama:other-model")

        service = self.ollama_service(FakeLedger())
        with mock.patch("rhi_mynd.embed.gated_urlopen",
                        return_value=FakeResponse({"embedding": [2.0, 0.0]})):
            ranked = service.rank(query, [frag_orth, frag_bare, frag_other, frag_match])
        scores = {f.hash: s for f, s in ranked}
        # Matching stored vector: direct cosine with query vector [1, 0].
        self.assertAlmostEqual(scores[frag_match.hash], 1.0, places=9)
        self.assertAlmostEqual(scores[frag_orth.hash], 0.0, places=9)
        # No stored vector: hash comparison.
        self.assertAlmostEqual(scores[frag_bare.hash],
                               E.similarity(query, frag_bare.text), places=9)
        # Different embedder's vector: NOT compared directly (would be
        # 1.0); hash comparison instead.
        self.assertAlmostEqual(scores[frag_other.hash],
                               E.similarity(query, frag_other.text), places=9)
        self.assertEqual(ranked[0][0].hash, frag_match.hash)

    def test_similarity_texts_pair_fallback(self):
        service = self.ollama_service(FakeLedger())
        effects = [FakeResponse({"embedding": [1.0, 0.0]}),
                   urllib.error.URLError("down")]
        with mock.patch("rhi_mynd.embed.gated_urlopen", side_effect=effects):
            sim = service.similarity_texts("iron key unlocks door",
                                           "iron key opens door")
        self.assertAlmostEqual(sim, E.similarity("iron key unlocks door",
                                                 "iron key opens door"), places=9)

    def test_module_functions_with_embedder(self):
        service = self.ollama_service(FakeLedger())
        with mock.patch("rhi_mynd.embed.gated_urlopen",
                        return_value=FakeResponse({"embedding": [1.0, 0.0]})):
            sim = E.similarity("a", "b", embedder=service)
        self.assertAlmostEqual(sim, 1.0, places=9)


class TestFragmentPersistence(unittest.TestCase):
    def test_embedding_omitted_when_absent(self):
        frag = make_fragment("quartz lantern")
        data = frag.to_json()
        self.assertNotIn("embedding", data)
        self.assertNotIn("embedder_id", data)

    def test_round_trip_with_vector(self):
        frag = make_fragment("quartz lantern")
        frag.set_embedding([0.25, 0.75], "ollama:mx")
        back = Fragment.from_json(frag.to_json())
        self.assertEqual(back.embedding, [0.25, 0.75])
        self.assertEqual(back.embedder_id, "ollama:mx")

    def test_old_savepoint_json_defaults(self):
        old = {
            "hash": "abc", "kind": "text", "text": "old text",
            "tokens": ["old", "text"], "count": 1, "strength": 1.0,
            "first_seen_seq": 1, "last_seen_seq": 1,
            "rebirths_survived": 0, "canon": False,
        }
        frag = Fragment.from_json(old)
        self.assertIsNone(frag.embedding)
        self.assertEqual(frag.embedder_id, "hash-v1")


class TestEmbedderConfig(unittest.TestCase):
    def test_defaults_hash(self):
        service = E.make_embedding_service({})
        self.assertEqual(service.active_id, "hash-v1")
        status = E.embedder_status({})
        self.assertEqual(status["embedder"], "hash")

    def test_ollama_config(self):
        cfg = {"embedder": "ollama", "embed_model": "mx"}
        service = E.make_embedding_service(cfg)
        self.assertEqual(service.active_id, "ollama:mx")
        status = E.embedder_status(cfg)
        self.assertTrue(status["host_allowed"])
        bad = E.embedder_status({"embedder": "ollama",
                                 "embed_base_url": "http://example.com:11434"})
        self.assertFalse(bad["host_allowed"])


class TestSessionIntegration(unittest.TestCase):
    def test_ingest_attaches_and_persists(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        home = os.path.join(tmp.name, "brain")
        os.makedirs(home)
        with open(os.path.join(home, "config.json"), "w", encoding="utf-8") as fh:
            json.dump({"embedder": "ollama", "embed_model": "mx",
                       "language": {"enabled": True, "provider": "fake"}}, fh)
        with mock.patch("rhi_mynd.embed.gated_urlopen",
                        return_value=FakeResponse({"embedding": [1.0, 0.0]})):
            with MyndSession.open(home) as s:
                s.ingest("The harbor lantern flickers at dusk.")
                frag = s.mind.memory.get(
                    content_hash("The harbor lantern flickers at dusk."))
                self.assertIsNotNone(frag)
                self.assertEqual(frag.embedding, [1.0, 0.0])
                self.assertEqual(frag.embedder_id, "ollama:mx")
                attached = [e for e in s.mind.ledger.entries()
                            if e["event"] == "embedding_attached"]
                self.assertTrue(attached)
                out = s.speak("what flickers at dusk?")
                self.assertIn(frag.hash, out["context_used"])
        # Vector survives save/reopen (savepoint round-trip).
        with MyndSession.open(home) as s:
            frag = s.mind.memory.get(
                content_hash("The harbor lantern flickers at dusk."))
            self.assertEqual(frag.embedding, [1.0, 0.0])
            self.assertEqual(s.language_config()["embedder"]["embedder_id"],
                             "ollama:mx")


if __name__ == "__main__":
    unittest.main()
