# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
"""Hybrid retrieval phase 3 — selective rerank (spec section 6).

Claims-vs-enforcement: every trigger has a firing and a
non-firing test; no trigger means no organ call; absent/down/
deadline-exceeded organ reproduces phase-2 gate ordering exactly
with the fallback ledgered once per session per reason; cache
hits are counted, not per-pair ledgered; blend clamps at 0.5;
rerank reorders within the pool only and never admits non-union
candidates; protection floor + truth gates outrank the reranker
(with a gates-off control showing the gate does the work); SR
weight stays forced 0.
"""
import json
import os
import tempfile
import time
import unittest
import urllib.request
from unittest import mock

from rhi_mynd import retrieval
from rhi_mynd.api import MyndSession
from rhi_mynd.embed import EmbedError, OrganUnavailable
from rhi_mynd.ledger import Ledger
from rhi_mynd.memory import SymbolicMemory, tokenize
from rhi_mynd.rerank import (HttpReranker, NullReranker,
                             RerankService, make_rerank_service,
                             normalize_score, reranker_status)

FRAGMENTS = [
    "the harbor lighthouse guides ships through the fog",
    "the harbor beacon guides vessels through the mist",
    "quarterly revenue report shows growth in the spring quarter",
    "confidence rises when evidence is checked twice",
    "exception: confidence stays low when the checker shares "
    "the same source",
]


class KeywordReranker:
    """Scores by keyword presence; counts calls."""

    def __init__(self, boosts, rid="fake:kw@r1"):
        self.boosts = boosts
        self._id = rid
        self.calls = 0

    @property
    def id(self):
        return self._id

    def score(self, query, texts):
        self.calls += 1
        return [sum(v for word, v in self.boosts.items()
                    if word in text) for text in texts]


class DownReranker:
    id = "fake:down@r1"

    def score(self, query, texts):
        raise EmbedError("unreachable", "down (test)")


class SlowReranker:
    id = "fake:slow@r1"

    def score(self, query, texts):
        time.sleep(0.05)
        return [1.0] * len(texts)


def _direct(fragments=FRAGMENTS, config=None, service=None):
    memory = SymbolicMemory()
    fd, path = tempfile.mkstemp(suffix=".jsonl")
    os.close(fd)
    os.unlink(path)
    ledger = Ledger(path)
    for text in fragments:
        ledger.append("input", {"kind": "text", "text": text})
        memory.add(text)
    cfg = {"hybrid_retrieval": True, "rerank_enabled": True}
    cfg.update(config or {})
    hybrid = retrieval.hybrid_config_from(cfg)
    svc = service if service is not None else RerankService(
        KeywordReranker({"beacon": 10.0}))
    svc._ledger_getter = lambda: ledger

    def ask(query, k=5, with_rerank=True):
        trace = {}
        rerank = ({"service": svc, "query_text": query}
                  if with_rerank else None)
        hits = retrieval.answering_candidates_hybrid(
            memory, ledger, list(tokenize(query))[:8],
            query_text=query, k=k, hybrid=hybrid, trace=trace,
            rerank=rerank)
        return [f.text for f, _a in hits], trace

    return ask, ledger, svc


def _entry(memory, text, gate, channels=("lexical",), lq=0.9):
    frag = memory.add(text)
    return {"fragment": frag, "gate_score": gate,
            "channels": list(channels), "lexical_quality": lq}


class TestTriggers(unittest.TestCase):
    def setUp(self):
        self.memory = SymbolicMemory()

    def test_low_margin_fires_and_not(self):
        a = _entry(self.memory, "alpha harbor one", 1.00)
        b = _entry(self.memory, "beta harbor two", 0.95)
        self.assertIn("low_margin",
                      retrieval.rerank_triggers([a, b], {}))
        b["gate_score"] = 0.80
        self.assertNotIn("low_margin",
                         retrieval.rerank_triggers([a, b], {}))

    def test_low_confidence_fires_and_not(self):
        a = _entry(self.memory, "alpha harbor one", 0.50)
        self.assertIn("low_confidence",
                      retrieval.rerank_triggers([a], {}))
        a["gate_score"] = 0.90
        self.assertNotIn("low_confidence",
                         retrieval.rerank_triggers([a], {}))

    def test_channel_disagreement_fires_and_not(self):
        a = _entry(self.memory, "alpha harbor one", 1.0)
        b = _entry(self.memory, "beta harbor two", 0.7)
        channels = {"lexical": [(a["fragment"], 1.0)],
                    "dense": [(b["fragment"], 0.9)]}
        self.assertIn("channel_disagreement",
                      retrieval.rerank_triggers([a, b], channels))
        # Same top1 in both channels: no disagreement.
        channels["dense"] = [(a["fragment"], 0.9)]
        self.assertNotIn("channel_disagreement",
                         retrieval.rerank_triggers([a, b], channels))
        # Disagreement outside the shortlist pool: no fire.
        channels["dense"] = [(b["fragment"], 0.9)]
        self.assertNotIn("channel_disagreement",
                         retrieval.rerank_triggers([a], channels))

    def test_false_gist_risk_fires_and_not(self):
        gen = _entry(self.memory,
                     "confidence rises when evidence checked", 1.0)
        exc = _entry(self.memory,
                     "confidence stays low except when checker "
                     "shares source", 0.7)
        self.assertIn("false_gist_risk",
                      retrieval.rerank_triggers([gen, exc], {}))
        other = _entry(self.memory,
                       "revenue never falls in spring quarter", 0.7)
        self.assertNotIn("false_gist_risk",
                         retrieval.rerank_triggers([gen, other], {}))

    def test_paraphrase_only_win_fires_and_not(self):
        a = _entry(self.memory, "alpha harbor one", 1.0,
                   channels=("dense",), lq=0.2)
        self.assertIn("paraphrase_only_win",
                      retrieval.rerank_triggers([a], {}))
        a["lexical_quality"] = 0.5
        self.assertNotIn("paraphrase_only_win",
                         retrieval.rerank_triggers([a], {}))
        a["lexical_quality"] = 0.2
        a["channels"] = ["lexical"]
        self.assertNotIn("paraphrase_only_win",
                         retrieval.rerank_triggers([a], {}))


class TestPipeline(unittest.TestCase):
    def test_trigger_fires_and_rerank_reorders_pool(self):
        ask, _ledger, svc = _direct()
        plain, _ = ask("harbor guides", with_rerank=False)
        hits, trace = ask("harbor guides")
        self.assertTrue(trace["rerank"]["triggered"])
        self.assertTrue(trace["rerank"]["fired"])
        self.assertEqual(trace["rerank"]["status"], "ok")
        self.assertEqual(trace["rerank"]["deadline_outcome"], "met")
        self.assertIn("beacon", hits[0])
        self.assertNotEqual(hits, plain)
        self.assertEqual(svc.reranker.calls, 1)

    def test_no_trigger_no_organ_call(self):
        ask, _ledger, svc = _direct()
        hits, trace = ask("lighthouse guides ships fog", k=3)
        self.assertIn("lighthouse", hits[0])
        self.assertFalse(trace["rerank"]["triggered"])
        self.assertFalse(trace["rerank"]["fired"])
        self.assertEqual(trace["rerank"]["status"], "not_triggered")
        self.assertEqual(svc.reranker.calls, 0)

    def test_blend_zero_ablation_keeps_gate_order(self):
        ask, _l, _s = _direct(config={"rerank_blend": 0.0})
        plain, _ = ask("harbor guides", with_rerank=False)
        hits, trace = ask("harbor guides")
        self.assertTrue(trace["rerank"]["fired"])
        self.assertEqual(hits, plain)

    def test_absent_organ_phase2_exact_fallback_once(self):
        ask, ledger, _s = _direct(
            service=RerankService(NullReranker()))
        plain, _ = ask("harbor guides", with_rerank=False)
        hits, trace = ask("harbor guides")
        hits2, _t2 = ask("harbor guides")
        self.assertEqual(hits, plain)
        self.assertEqual(hits2, plain)
        self.assertEqual(trace["rerank"]["status"], "fallback")
        self.assertEqual(trace["rerank"]["reason_class"], "no_organ")
        fallbacks = [e for e in ledger.entries()
                     if e["event"] == "rerank_fallback"]
        self.assertEqual(len(fallbacks), 1)
        self.assertEqual(fallbacks[0]["data"]["actor"], "host")
        self.assertEqual(fallbacks[0]["data"]["fallback"],
                         "gate_ranking")

    def test_down_organ_phase2_exact_fallback_once(self):
        ask, ledger, _s = _direct(
            service=RerankService(DownReranker()))
        plain, _ = ask("harbor guides", with_rerank=False)
        hits, trace = ask("harbor guides")
        ask("harbor guides")
        self.assertEqual(hits, plain)
        self.assertEqual(trace["rerank"]["status"], "fallback")
        self.assertEqual(trace["rerank"]["reason_class"],
                         "unreachable")
        fallbacks = [e for e in ledger.entries()
                     if e["event"] == "rerank_fallback"]
        self.assertEqual(len(fallbacks), 1)

    def test_deadline_expiry_fallback_ledgered(self):
        ask, ledger, _s = _direct(
            config={"rerank_deadline_ms": 10},
            service=RerankService(SlowReranker()))
        plain, _ = ask("harbor guides", with_rerank=False)
        hits, trace = ask("harbor guides")
        ask("harbor guides")
        self.assertEqual(hits, plain)
        self.assertEqual(trace["rerank"]["deadline_outcome"],
                         "exceeded")
        self.assertEqual(trace["rerank"]["reason_class"], "timeout")
        fallbacks = [e for e in ledger.entries()
                     if e["event"] == "rerank_fallback"]
        self.assertEqual(len(fallbacks), 1)
        self.assertEqual(fallbacks[0]["data"]["reason_class"],
                         "timeout")

    def test_cache_hits_counted_not_per_pair(self):
        ask, ledger, svc = _direct()
        _h1, trace1 = ask("harbor guides")
        _h2, trace2 = ask("harbor guides")
        self.assertEqual(svc.reranker.calls, 1)
        self.assertEqual(trace1["rerank"]["cache_hits"], 0)
        self.assertEqual(trace2["rerank"]["cache_hits"],
                         trace2["rerank"]["pool_size"])
        events = [e["data"] for e in ledger.entries()
                  if e["event"] == "rerank_cache_hit"]
        self.assertEqual(len(events), 1)
        self.assertEqual(events[0]["cache_hits"],
                         trace2["rerank"]["pool_size"])
        self.assertEqual(events[0]["actor"], "host")

    def test_pool_only_reorder_never_admits(self):
        fragments = [
            "harbor lighthouse guides ships fog",
            "harbor beacon guides vessels mist",
            "harbor lantern guides boats rain under cloudy skies near rocky shoreline cliffs",
            "zebra xylophone quantum jamboree waltz",
        ]
        svc = RerankService(KeywordReranker(
            {"lantern": 100.0, "zebra": 100.0}))
        ask, _l, _s = _direct(fragments=fragments,
                              config={"rerank_pool": 2},
                              service=svc)
        hits, trace = ask("harbor guides", k=10)
        self.assertTrue(trace["rerank"]["fired"])
        # Lantern is gate-ranked outside the pool of 2: rerank
        # cannot lift it into the pool positions.
        self.assertNotIn("lantern", hits[0])
        self.assertNotIn("lantern", hits[1])
        # Zebra never enters the union at all.
        self.assertFalse(any("zebra" in h for h in hits))

    def test_truth_gate_outranks_rerank_gates_off_control(self):
        # Reranker loves the general lure; the exception gate
        # must still lead on an exception query. Gates-off
        # control: the lure wins, proving the gate does the work.
        svc = RerankService(KeywordReranker(
            {"rises": 100.0, "exception": -100.0}))
        ask, _l, _s = _direct(config={"rerank_blend": 0.5},
                              service=svc)
        hits, trace = ask("when does confidence not rise", k=3)
        self.assertTrue(trace["rerank"]["fired"])
        self.assertIn("exception", hits[0])
        svc2 = RerankService(KeywordReranker(
            {"rises": 100.0, "exception": -100.0}))
        ask_off, _l2, _s2 = _direct(
            config={"rerank_blend": 0.5,
                    "retrieval_truth_gates": False},
            service=svc2)
        hits_off, _t = ask_off("when does confidence not rise",
                               k=3)
        self.assertIn("rises", hits_off[0])

    def test_disabled_rerank_never_calls_organ(self):
        ask, _l, svc = _direct(config={"rerank_enabled": False})
        plain, _ = ask("harbor guides", with_rerank=False)
        hits, trace = ask("harbor guides")
        self.assertEqual(hits, plain)
        self.assertEqual(trace["rerank"]["status"], "disabled")
        self.assertEqual(svc.reranker.calls, 0)

    def test_deterministic_replay_with_firing_reranker(self):
        orders = []
        for _ in range(2):
            ask, _l, _s = _direct()
            orders.append([ask(q, k=5)[0] for q in (
                "harbor guides", "when does confidence not rise",
                "backup code ZX-9917")])
        self.assertEqual(orders[0], orders[1])

    def test_trace_explains_rerank(self):
        ask, _l, _s = _direct()
        _hits, trace = ask("harbor guides")
        rr = trace["rerank"]
        self.assertEqual(trace["pipeline"], "hybrid_phase4")
        self.assertTrue(rr["trigger"])
        self.assertEqual(rr["reranker_id"], "fake:kw@r1")
        self.assertEqual(rr["actor"], "host")
        self.assertEqual(len(rr["scores"]), rr["pool_size"])
        cand = [c for c in trace["candidates"]
                if c["rerank_score"] is not None]
        self.assertEqual(len(cand), rr["pool_size"])


class TestConfigAndService(unittest.TestCase):
    def test_blend_clamp_and_pool_config(self):
        cfg = retrieval.hybrid_config_from({
            "hybrid_retrieval": True, "rerank_blend": 99,
            "rerank_pool": 99, "hybrid_sr_weight": 0.3})
        self.assertEqual(cfg["weights"]["rerank_blend"], 0.5)
        self.assertEqual(cfg["rerank_pool"], 20)
        self.assertEqual(cfg["weights"]["sr_weight"], 0.3)
        deep = retrieval.hybrid_config_from({
            "hybrid_retrieval": True, "rerank_deep": True})
        self.assertEqual(deep["rerank_pool"], 20)
        default = retrieval.hybrid_config_from(
            {"hybrid_retrieval": True})
        self.assertEqual(default["weights"]["rerank_blend"], 0.35)
        self.assertEqual(default["rerank_pool"], 8)
        self.assertEqual(default["rerank_margin"], 0.08)
        self.assertEqual(default["rerank_confidence_floor"], 0.55)
        self.assertEqual(default["rerank_deadline_ms"], 3000.0)

    def test_rerank_default_off_shadow(self):
        # Phase-3 bar missed 2026-12-12: shadow/off default.
        cfg = retrieval.hybrid_config_from(
            {"hybrid_retrieval": True})
        self.assertFalse(cfg["rerank_enabled"])
        from rhi_mynd.store import DEFAULT_CONFIG
        self.assertFalse(DEFAULT_CONFIG["rerank_enabled"])

    def test_actor_forgery_refused(self):
        with self.assertRaises(EmbedError):
            RerankService(NullReranker(), actor="owner,loop")

    def test_null_domain_error_down_throws(self):
        env = RerankService(NullReranker()).score_pool(
            "q", [("h1", "text")])
        self.assertEqual(env.status, "domain_error")
        self.assertEqual(env.reason_class, "no_organ")
        with self.assertRaises(OrganUnavailable):
            RerankService(DownReranker()).score_pool(
                "q", [("h1", "text")])

    def test_normalize_monotonic_bounded(self):
        self.assertAlmostEqual(normalize_score(0.0), 0.5)
        self.assertGreater(normalize_score(10.0), 0.999)
        self.assertLess(normalize_score(-10.0), 0.001)

    def test_http_adapter_gate_and_parse(self):
        organ = HttpReranker("qwen3-reranker",
                             "http://example.com:9999")
        with self.assertRaises(EmbedError) as ctx:
            organ.score("q", ["a"])
        self.assertEqual(ctx.exception.reason_class, "gate_denied")
        organ = HttpReranker("qwen3-reranker",
                             "http://127.0.0.1:9999",
                             revision="r7")
        self.assertEqual(organ.id, "http:qwen3-reranker@r7")
        body = json.dumps({"scores": [2.5, -1.0]}).encode()
        fake = mock.MagicMock()
        fake.read.return_value = body
        fake.__enter__.return_value = fake
        with mock.patch.object(urllib.request, "urlopen",
                               return_value=fake) as urlopen:
            scores = organ.score("q", ["a", "b"], timeout_s=1.5)
        self.assertEqual(scores, [2.5, -1.0])
        self.assertEqual(urlopen.call_args.kwargs["timeout"], 1.5)
        bad = mock.MagicMock()
        bad.read.return_value = b'{"scores": [1.0]}'
        bad.__enter__.return_value = bad
        with mock.patch.object(urllib.request, "urlopen",
                               return_value=bad):
            with self.assertRaises(EmbedError) as ctx:
                organ.score("q", ["a", "b"])
        self.assertEqual(ctx.exception.reason_class, "bad_response")

    def test_make_service_and_status(self):
        self.assertTrue(make_rerank_service({}).is_null)
        self.assertEqual(reranker_status({})["reranker"], "null")
        svc = make_rerank_service({
            "reranker": "http", "rerank_model": "m",
            "rerank_base_url": "http://localhost:9999"})
        self.assertFalse(svc.is_null)
        status = reranker_status({
            "reranker": "http", "rerank_model": "m",
            "rerank_base_url": "http://localhost:9999"})
        self.assertTrue(status["host_allowed"])


class TestSessionIntegration(unittest.TestCase):
    def _session(self, tmp, config=None):
        home = os.path.join(tmp, "home")
        os.makedirs(home, exist_ok=True)
        cfg = {"hybrid_retrieval": True, "rerank_enabled": True,
               "canon_dedup_threshold": 2.0}
        cfg.update(config or {})
        with open(os.path.join(home, "config.json"), "w",
                  encoding="utf-8") as fh:
            json.dump(cfg, fh)
        session = MyndSession.open(home)
        for text in ("alpha beta harbor lighthouse ships fog",
                     "alpha gamma beacon vessel mist signal",
                     "delta epsilon revenue quarterly report"):
            session.ingest(text)
        return session

    def test_session_rerank_fires_and_traces(self):
        with tempfile.TemporaryDirectory() as tmp:
            session = self._session(tmp)
            svc = RerankService(KeywordReranker({"beacon": 10.0}))
            svc._ledger_getter = lambda: session.mind.ledger
            session.set_rerank_service(svc)
            hits = session.ask("alpha", k=3)
            self.assertIn("beacon", hits[0]["text"])
            traces = [e["data"] for e in session.mind.ledger.entries()
                      if e["event"] == "retrieval_trace"]
            self.assertTrue(traces[-1]["rerank"]["fired"])
            self.assertEqual(traces[-1]["pipeline"],
                             "hybrid_phase4")
            session.close()

    def test_session_default_absent_organ(self):
        with tempfile.TemporaryDirectory() as tmp:
            session = self._session(tmp)
            hits = session.ask("alpha", k=3)
            self.assertTrue(hits)
            traces = [e["data"] for e in session.mind.ledger.entries()
                      if e["event"] == "retrieval_trace"]
            rr = traces[-1]["rerank"]
            if rr["triggered"]:
                self.assertEqual(rr["status"], "fallback")
                self.assertEqual(rr["reason_class"], "no_organ")
            self.assertEqual(
                session.language_config()["reranker"]["reranker"],
                "null")
            session.close()


if __name__ == "__main__":
    unittest.main()
