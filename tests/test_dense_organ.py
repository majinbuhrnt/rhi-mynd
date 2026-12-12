# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
"""Hybrid retrieval phase 2 — dense organ (spec 2026-12-11
sections 3, 4, 8, 10, 11) + Rome envelope/actor mechanisms.

Claims-vs-enforcement: the dense channel fires only with a model
organ, the dense gate term ablates, protections outrank dense
relevance, organ absence/failure degrades to phase 1 exactly with
the fallback ledgered and traced, envelope status is single and
honest, actor attribution is inherited and forgery is refused.
"""
import json
import math
import os
import tempfile
import unittest

from rhi_mynd import embed as embed_mod
from rhi_mynd import retrieval
from rhi_mynd.api import MyndSession
from rhi_mynd.ledger import Ledger
from rhi_mynd.memory import SymbolicMemory
from rhi_mynd.memory import tokenize
from rhi_mynd.embed import (EmbedError, EmbeddingService,
                            HashEmbedder, OrganEnvelope,
                            OrganUnavailable, validate_actor)

AXES = [
    {"harbor", "lighthouse", "ships", "ship", "fog", "beacon",
     "vessel", "mist", "guides"},
    {"backup", "code", "vault", "archive", "restores"},
    {"confidence", "evidence", "checked", "checker", "source"},
    {"revenue", "quarterly", "report", "growth", "expenses"},
]


class FakeModelEmbedder:
    """Deterministic concept-axis embedder: paraphrases sharing a
    concept axis get high cosine with zero token overlap."""

    def __init__(self, model="fake-emb", revision="r1"):
        self.model = model
        self.revision = revision
        self.calls = 0
        self.batch_calls = 0

    @property
    def id(self):
        return f"fake:{self.model}@{self.revision}"

    def embed(self, text):
        self.calls += 1
        toks = set(text.lower().replace(":", " ").split())
        vec = [float(len(toks & axis)) for axis in AXES]
        vec.append(0.1)
        norm = math.sqrt(sum(v * v for v in vec)) or 1.0
        return [v / norm for v in vec]

    def embed_batch(self, texts):
        self.batch_calls += 1
        return [self.embed(t) for t in texts]


class DownEmbedder(FakeModelEmbedder):
    def embed(self, text):
        raise EmbedError("unreachable", "organ down (test)")

    def embed_batch(self, texts):
        raise EmbedError("unreachable", "organ down (test)")


FRAGMENTS = [
    "the harbor lighthouse guides ships through the fog",
    "quarterly revenue report shows growth in the spring quarter",
    "confidence rises when evidence is checked twice",
    "rare backup code ZX-9917 restores the archive vault",
    "beacon vessel mist are three words in a list",
]


def _session(tmp, config=None, fragments=FRAGMENTS, service=None):
    home = os.path.join(tmp, "home")
    os.makedirs(home, exist_ok=True)
    cfg = {"hybrid_retrieval": True}
    cfg.update(config or {})
    with open(os.path.join(home, "config.json"), "w",
              encoding="utf-8") as fh:
        json.dump(cfg, fh)
    session = MyndSession.open(home)
    for text in fragments:
        session.ingest(text)
    if service is not None:
        service._ledger_getter = lambda: session.mind.ledger
        session.set_embedding_service(service)
    return session


def _trace(session):
    traces = [e for e in session.mind.ledger.entries()
              if e["event"] == "retrieval_trace"]
    return traces[-1]["data"]


def _service(embedder=None, actor="host"):
    return EmbeddingService(embedder or FakeModelEmbedder(),
                            actor=actor)


def _direct(fragments=FRAGMENTS, config=None, service=None):
    """Memory + ledger without ingest pulses; hybrid called
    directly so derived loop fragments cannot muddy ranking."""
    memory = SymbolicMemory()
    fd, path = tempfile.mkstemp(suffix=".jsonl")
    os.close(fd)
    os.unlink(path)
    ledger = Ledger(path)
    frags = {}
    for text in fragments:
        ledger.append("input", {"kind": "text", "text": text})
        frag = memory.add(text)
        frags[text] = frag
    cfg = {"hybrid_retrieval": True}
    cfg.update(config or {})
    hybrid = retrieval.hybrid_config_from(cfg)
    svc = service if service is not None else _service()
    svc._ledger_getter = lambda: ledger

    def ask(query, k=3, with_dense=True):
        trace = {}
        dense = ({"service": svc, "query_text": query}
                 if with_dense else None)
        hits = retrieval.answering_candidates_hybrid(
            memory, ledger, list(tokenize(query))[:8],
            query_text=query, k=k, hybrid=hybrid, trace=trace,
            dense=dense)
        return [f.text for f, _a in hits], trace

    return ask, frags, svc, ledger


class TestEnvelopeAndActor(unittest.TestCase):
    def test_ok_envelope_carries_value_no_reason(self):
        env = OrganEnvelope("ok", value={"a": 1}, actor="host",
                            organ_id="fake:x@r1")
        self.assertTrue(env.ok)
        self.assertEqual(env.ledger_dict()["status"], "ok")
        self.assertEqual(env.ledger_dict()["actor"], "host")

    def test_envelope_invariant_enforced(self):
        with self.assertRaises(ValueError):
            OrganEnvelope("ok", value=1, reason_class="nope")
        with self.assertRaises(ValueError):
            OrganEnvelope("domain_error")  # reason required
        with self.assertRaises(ValueError):
            OrganEnvelope("domain_error", value=1,
                          reason_class="gate_denied")
        with self.assertRaises(ValueError):
            OrganEnvelope("sometimes", value=1)

    def test_pending_statuses_are_first_class(self):
        for status in ("pending_approval", "pending_interaction"):
            env = OrganEnvelope(status, reason_class="needs_owner")
            self.assertFalse(env.ok)
            self.assertIsNone(env.value)

    def test_actor_forgery_refused(self):
        for claim in ("owner,loop", "owner loop", "admin", "",
                      None, "HOST", "host;owner"):
            with self.assertRaises(EmbedError) as ctx:
                validate_actor(claim)
            self.assertEqual(ctx.exception.reason_class,
                             "actor_forgery")
        for actor in embed_mod.ACTORS:
            self.assertEqual(validate_actor(actor), actor)

    def test_service_actor_inherited_not_asserted(self):
        with self.assertRaises(EmbedError):
            EmbeddingService(FakeModelEmbedder(), actor="owner,host")
        svc = _service(actor="loop")
        env = svc.dense_scores("beacon vessel", [])
        self.assertEqual(env.actor, "loop")


class TestBatchAndCache(unittest.TestCase):
    def test_batch_encode_and_cache(self):
        emb = FakeModelEmbedder()
        svc = _service(emb)
        vecs, used = svc.embed_batch(["harbor fog", "revenue report"])
        self.assertEqual(used, emb.id)
        self.assertEqual(len(vecs), 2)
        self.assertEqual(emb.batch_calls, 1)
        calls = emb.calls
        vecs2, _ = svc.embed_batch(["harbor fog", "revenue report"])
        self.assertEqual(vecs, vecs2)
        self.assertEqual(emb.calls, calls)  # all cache hits
        self.assertGreaterEqual(svc.cache_hits, 2)
        # Query encoded once, then cached.
        svc.embed_text("beacon mist")
        calls = emb.calls
        svc.embed_text("beacon mist")
        self.assertEqual(emb.calls, calls)

    def test_batch_failure_never_mixes_embedders(self):
        svc = _service(DownEmbedder())
        vecs, used = svc.embed_batch(["harbor fog", "revenue"])
        self.assertEqual(used, embed_mod.HASH_EMBEDDER_ID)
        self.assertEqual(len(vecs), 2)

    def test_attach_batch_backfill_ledgers_actor(self):
        with tempfile.TemporaryDirectory() as tmp:
            svc = _service(actor="routine")
            session = _session(tmp, service=svc)
            frags = list(session.mind.memory.fragments())
            attached = svc.attach_batch(frags)
            self.assertEqual(attached, len(frags))
            self.assertEqual(svc.attach_batch(frags), 0)  # idempotent
            events = [e["data"] for e in session.mind.ledger.entries()
                      if e["event"] == "embedding_attached"]
            self.assertTrue(events)
            self.assertTrue(all(e["actor"] == "routine"
                                for e in events))
            self.assertTrue(all(e["embedder_id"] == svc.active_id
                                for e in events))
            session.close()


class TestDenseChannel(unittest.TestCase):
    def test_dense_admits_paraphrase_and_scores(self):
        ask, _frags, _svc, _ledger = _direct()
        hits, trace = ask("beacon vessel mist", k=3)
        self.assertEqual(trace["dense"]["status"], "ok")
        self.assertEqual(trace["dense"]["actor"], "host")
        self.assertIn("dense", trace["channels"])
        dense_cands = [c for c in trace["candidates"]
                       if "dense" in c["channels"]]
        self.assertTrue(dense_cands)
        self.assertTrue(any(
            c["gate_components"]["dense"] > 0
            for c in trace["candidates"]))
        # The paraphrase target (zero query-token overlap) is
        # admitted by the dense channel and reaches the final k.
        self.assertTrue(any("lighthouse" in h for h in hits))

    def test_dense_weight_ablation_changes_ranking(self):
        frags = [
            "the harbor lighthouse guides ships through the fog",
            "beacon revenue quarterly report growth expenses",
            "vessel confidence evidence checked source",
            "beacon backup code vault archive restores",
            "vessel revenue quarterly expenses growth report",
            "beacon confidence checker source evidence checked",
            "vessel backup vault code archive manual",
        ]
        ask_on, _f, _s, _l = _direct(fragments=frags)
        hits_on, trace_on = ask_on("beacon vessel", k=7)
        ask_off, _f2, _s2, _l2 = _direct(
            fragments=frags, config={"hybrid_dense_weight": 0.0})
        hits_off, trace_off = ask_off("beacon vessel", k=7)
        self.assertTrue(all(
            c["gate_components"]["dense"] == 0.0
            for c in trace_off["candidates"]))
        self.assertTrue(any(
            c["gate_components"]["dense"] > 0
            for c in trace_on["candidates"]))
        # Zeroing the dense term measurably changes the ordering.
        self.assertNotEqual(hits_on, hits_off)

    def test_dense_disabled_by_config(self):
        ask, _f, _s, _l = _direct(config={"dense_retrieval": False})
        _hits, trace = ask("beacon vessel mist", k=3)
        self.assertEqual(trace["dense"]["status"], "absent")
        self.assertNotIn("dense", trace["channels"])

    def test_recall_floor_and_topn_honored(self):
        ask, _f, _s, _l = _direct(config={
            "dense_recall_floor": 0.99, "dense_recall_topn": 1})
        _hits, trace = ask("beacon vessel mist", k=3)
        self.assertLessEqual(
            len(trace["channels"].get("dense", [])), 1)

    def test_protection_floor_outranks_dense(self):
        ask, _f, _s, _l = _direct()
        hits, _trace = ask("what is backup code ZX-9917 for", k=3)
        self.assertIn("ZX-9917", hits[0])

    def test_same_embedder_rule(self):
        svc = _service()
        with tempfile.TemporaryDirectory() as tmp:
            session = _session(tmp, service=svc)
            frags = list(session.mind.memory.fragments())
            svc.attach_batch(frags)
            # Foreign-embedder vector: never compared, and with
            # backfill capped at 0 it stays unscored rather than
            # being silently trusted.
            frags[0].set_embedding([1.0, 0.0], "other:model@x")
            env = svc.dense_scores("beacon vessel mist", frags,
                                   backfill_cap=0)
            self.assertTrue(env.ok)
            self.assertNotIn(frags[0].hash, env.value)
            session.close()


class TestOrganAbsentAndDown(unittest.TestCase):
    def test_hash_default_is_phase1_exactly(self):
        with tempfile.TemporaryDirectory() as tmp:
            session = _session(tmp)  # hash default, no organ
            hits = session.ask("beacon vessel mist", k=3)
            trace = _trace(session)
            self.assertEqual(trace["dense"]["status"], "absent")
            self.assertNotIn("dense", trace["channels"])
            self.assertTrue(all(
                c["gate_components"]["dense"] == 0.0
                for c in trace["candidates"]))
            self.assertTrue(hits)
            session.close()

    def test_hash_service_dense_scores_domain_error(self):
        svc = EmbeddingService(HashEmbedder())
        env = svc.dense_scores("anything", [])
        self.assertEqual(env.status, "domain_error")
        self.assertEqual(env.reason_class, "no_organ")

    def test_organ_down_falls_back_ledgered_and_traced(self):
        with tempfile.TemporaryDirectory() as tmp:
            down = _session(tmp, service=_service(DownEmbedder()))
            hits_down = [h["text"] for h in down.ask(
                "lighthouse guides ships fog", k=3)]
            trace = _trace(down)
            self.assertEqual(trace["dense"]["status"], "fallback")
            self.assertEqual(trace["dense"]["reason_class"],
                             "unreachable")
            fallbacks = [e["data"] for e in
                         down.mind.ledger.entries()
                         if e["event"] == "embed_fallback"]
            self.assertTrue(fallbacks)
            self.assertEqual(fallbacks[0]["actor"], "host")
            down.close()
        with tempfile.TemporaryDirectory() as tmp:
            plain = _session(tmp)
            hits_plain = [h["text"] for h in plain.ask(
                "lighthouse guides ships fog", k=3)]
            plain.close()
        self.assertEqual(hits_down, hits_plain)

    def test_dense_scores_throws_on_infrastructure_failure(self):
        svc = _service(DownEmbedder())
        with self.assertRaises(OrganUnavailable):
            svc.dense_scores("beacon", [])


class TestDenseConfig(unittest.TestCase):
    def test_alias_keys_and_clamps(self):
        cfg = retrieval.hybrid_config_from({
            "hybrid_retrieval": True, "dense_weight": 0.3,
            "dense_recall_topn": 5, "dense_recall_floor": 0.4})
        self.assertEqual(cfg["weights"]["dense_weight"], 0.3)
        self.assertEqual(cfg["dense_recall_topn"], 5)
        self.assertEqual(cfg["dense_recall_floor"], 0.4)
        # hybrid_ key wins over the spec alias.
        cfg = retrieval.hybrid_config_from({
            "hybrid_retrieval": True, "dense_weight": 0.3,
            "hybrid_dense_weight": 0.9})
        self.assertEqual(cfg["weights"]["dense_weight"], 0.9)
        cfg = retrieval.hybrid_config_from({
            "hybrid_retrieval": True, "hybrid_dense_weight": 99})
        self.assertEqual(cfg["weights"]["dense_weight"], 1.0)


if __name__ == "__main__":
    unittest.main()
