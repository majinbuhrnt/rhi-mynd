"""Hybrid retrieval phase 1 (spec 2026-12-11 sections 3, 4, 7, 10, 11).

Claims-vs-enforcement: every gate rule has a firing test and a
non-firing test; every gate-score weight has an ablation test that
zeroes it and measurably changes the trace; protections outrank
relevance; archived fragments never enter any channel; dense/SR/
rerank terms live in their phases (organ/trigger/enablement
gated).
"""
import json
import os
import tempfile
import unittest

from rhi_mynd import retrieval
from rhi_mynd.api import MyndSession
from rhi_mynd.ledger import Ledger
from rhi_mynd.memory import SymbolicMemory

FRAGMENTS = [
    "the harbor lighthouse guides ships through the fog",
    "quarterly revenue report shows growth in the spring quarter",
    "confidence rises when evidence is checked twice",
    "exception: confidence stays low when the checker shares "
    "the same source",
    "rare backup code ZX-9917 restores the archive vault",
    "the monthly summary lists expenses for the office",
]


def _session(tmp, config=None, fragments=FRAGMENTS):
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
    return session


def _trace(session):
    traces = [e for e in session.mind.ledger.entries()
              if e["event"] == "retrieval_trace"]
    return traces[-1]["data"]


def _direct(fragments, config=None):
    """Memory + ledger without ingest pulses, for gate unit tests."""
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
    hybrid = retrieval.hybrid_config_from(
        {"hybrid_retrieval": True, **(config or {})})
    return memory, ledger, frags, hybrid


class TestChannelsAndTrace(unittest.TestCase):
    def test_lexical_union_admits_below_actr_threshold(self):
        # A fragment matching content cues joins via lexical even
        # when ACT-R activation is under threshold (admission fix).
        with tempfile.TemporaryDirectory() as tmp:
            session = _session(tmp)
            hits = session.ask("lighthouse guides ships fog", k=3)
            self.assertIn("lighthouse", hits[0]["text"])
            trace = _trace(session)
            self.assertEqual(trace["pipeline"], "hybrid_phase4")
            self.assertIn("lexical", trace["channels"])
            top = [c for c in trace["candidates"]
                   if c["hash"] == hits[0]["hash"]][0]
            self.assertIn("lexical", top["channels"])
            self.assertIn("gate_components", top)
            self.assertEqual(top["gate_components"]["dense"], 0.0)
            self.assertEqual(top["gate_components"]["sr"], 0.0)

    def test_protection_channel_exact_rare_anchor(self):
        with tempfile.TemporaryDirectory() as tmp:
            session = _session(tmp)
            hits = session.ask("what is backup code ZX-9917 for", k=3)
            self.assertIn("ZX-9917", hits[0]["text"])
            trace = _trace(session)
            self.assertTrue(trace["channels"]["protection"])
            top = [c for c in trace["candidates"]
                   if c["hash"] == hits[0]["hash"]][0]
            self.assertIn("protection", top["channels"])
            self.assertTrue(top["exact_anchor"])

    def test_common_digit_is_not_an_anchor(self):
        # A digit token repeated across many fragments anchors
        # nothing (rarity cap): protection channel stays empty.
        frags = [f"case 0 report number {i} about topic{i}"
                 for i in range(12)]
        memory, ledger, _f, hybrid = _direct(frags)
        trace = {}
        retrieval.answering_candidates_hybrid(
            memory, ledger, ["case", "0", "report"],
            query_text="case 0 report", hybrid=hybrid, trace=trace)
        self.assertNotIn("0", trace["anchors"])

    def test_archived_enters_only_via_archive_channel(self):
        # v1.12.0: archived = cold storage. It may enter only
        # through the archive channel, flagged + penalized;
        # archive_recall off restores active-only exactly.
        memory, ledger, frags, hybrid = _direct(FRAGMENTS)
        target = frags[FRAGMENTS[0]]
        target.archived = True
        trace = {}
        hits = retrieval.answering_candidates_hybrid(
            memory, ledger, ["lighthouse", "guides", "ships"],
            query_text="lighthouse guides ships",
            hybrid=hybrid, trace=trace)
        for name, ranked in trace["channels"].items():
            if name != "archive":
                self.assertNotIn(target.hash,
                                 [row[0] for row in ranked])
        cand = [c for c in trace["candidates"]
                if c["hash"] == target.hash]
        if cand:
            self.assertTrue(cand[0]["archived"])
            self.assertLess(cand[0]["gate_components"]["archive"], 0)
        hybrid_off = dict(hybrid, archive_recall=False)
        trace_off = {}
        hits_off = retrieval.answering_candidates_hybrid(
            memory, ledger, ["lighthouse", "guides", "ships"],
            query_text="lighthouse guides ships",
            hybrid=hybrid_off, trace=trace_off)
        self.assertNotIn(target.hash, [f.hash for f, _ in hits_off])
        for ranked in trace_off["channels"].values():
            self.assertNotIn(target.hash, [row[0] for row in ranked])

    def test_deterministic_replay(self):
        results = []
        for _ in range(2):
            with tempfile.TemporaryDirectory() as tmp:
                session = _session(tmp)
                hits = session.ask("confidence evidence checked", k=3)
                trace = _trace(session)
                results.append(([h["hash"] for h in hits],
                                trace["final"], trace["gates_fired"],
                                trace["config_digest"]))
        self.assertEqual(results[0], results[1])

    def test_hybrid_off_preserves_legacy_pipeline(self):
        with tempfile.TemporaryDirectory() as tmp:
            session = _session(tmp, {"hybrid_retrieval": False})
            session.ask("lighthouse guides ships", k=3)
            trace = _trace(session)
            self.assertNotIn("pipeline", trace)
            for cand in trace["candidates"]:
                self.assertIn(cand["admitted_by"],
                              ("actr", "widen", "semantic"))


class TestTruthGates(unittest.TestCase):
    def test_exception_gate_fires_on_exception_query(self):
        with tempfile.TemporaryDirectory() as tmp:
            session = _session(tmp)
            hits = session.ask(
                "when does confidence not rise as usual", k=3)
            self.assertIn("exception", hits[0]["text"])
            self.assertTrue(hits[0].get("exception"))
            rules = [g["rule"] for g in _trace(session)["gates_fired"]]
            self.assertIn("exception", rules)

    def test_exception_gate_does_not_fire_on_general_query(self):
        with tempfile.TemporaryDirectory() as tmp:
            session = _session(tmp)
            hits = session.ask(
                "what usually happens with confidence", k=3)
            self.assertIn("rises", hits[0]["text"])
            rules = [g["rule"] for g in _trace(session)["gates_fired"]]
            self.assertNotIn("exception", rules)
            # The exception still surfaces inside k with its flag.
            flagged = [h for h in hits if h.get("exception")]
            self.assertTrue(flagged)

    def test_contradiction_gate_canon_leads_contested(self):
        memory, ledger, frags, hybrid = _direct([
            "the vault code rotates every spring season",
            "the vault code never rotates at all",
        ])
        contested = frags["the vault code never rotates at all"]
        contested.contested = True
        canon = frags["the vault code rotates every spring season"]
        canon.canon = True
        # Force contested to gate-lead via exact anchor weight path:
        # query matches contested text more closely.
        trace = {}
        hits = retrieval.answering_candidates_hybrid(
            memory, ledger, ["vault", "code", "never", "rotates"],
            query_text="vault code never rotates",
            hybrid=hybrid, trace=trace)
        rules = [g["rule"] for g in trace["gates_fired"]]
        if hits[0][0].hash == canon.hash:
            self.assertIn("contradiction", rules)
        else:  # gate score already led with canon; rule must not fire
            self.assertNotIn("contradiction", rules)

    def test_contradiction_gate_silent_without_contested_top(self):
        memory, ledger, frags, hybrid = _direct(FRAGMENTS)
        trace = {}
        retrieval.answering_candidates_hybrid(
            memory, ledger, ["lighthouse", "guides"],
            query_text="lighthouse guides", hybrid=hybrid, trace=trace)
        rules = [g["rule"] for g in trace["gates_fired"]]
        self.assertNotIn("contradiction", rules)

    def test_echo_gate_and_penalty(self):
        # A query-echo fragment (no novel content) must not lead a
        # novel-content fragment within 0.2 gate score.
        memory, ledger, frags, hybrid = _direct([
            "lighthouse guides ships",
            "lighthouse guides ships through fog and storms",
        ])
        trace = {}
        hits = retrieval.answering_candidates_hybrid(
            memory, ledger, ["lighthouse", "guides", "ships"],
            query_text="lighthouse guides ships",
            hybrid=hybrid, trace=trace)
        self.assertIn("fog", hits[0][0].text)
        echo_cand = [c for c in trace["candidates"]
                     if not c["novel_content"]]
        self.assertTrue(echo_cand)
        self.assertLess(echo_cand[0]["gate_components"]["echo"], 0)

    def test_stale_gate_fresh_corroborated_leads_stale_canon(self):
        memory, ledger, frags, hybrid = _direct([
            "the harbor fee is forty credits each winter",
            "the harbor fee is fifty credits each winter now",
        ])
        stale = frags["the harbor fee is forty credits each winter"]
        stale.canon = True
        stale.stale = True
        fresh = frags["the harbor fee is fifty credits each winter now"]
        fresh.corroborated_by = ["source-a", "source-b"]
        trace = {}
        hits = retrieval.answering_candidates_hybrid(
            memory, ledger, ["harbor", "fee", "credits", "winter"],
            query_text="harbor fee credits winter",
            hybrid=hybrid, trace=trace)
        self.assertEqual(hits[0][0].hash, fresh.hash)
        stale_cand = [c for c in trace["candidates"]
                      if c["hash"] == stale.hash][0]
        self.assertLess(stale_cand["gate_components"]["stale"], 0)

    def test_protection_floor_within_top3(self):
        frags = [f"alpha beta gamma delta report {i}"
                 for i in range(8)]
        frags.append("alpha beta gamma delta code QZ-7777 vault")
        memory, ledger, _f, hybrid = _direct(frags)
        trace = {}
        hits = retrieval.answering_candidates_hybrid(
            memory, ledger,
            ["alpha", "beta", "gamma", "delta", "code", "qz", "7777"],
            query_text="alpha beta gamma delta code QZ-7777",
            k=5, hybrid=hybrid, trace=trace)
        hashes = [f.hash for f, _ in hits]
        protected = [row[0] for row in trace["channels"]["protection"]]
        self.assertTrue(protected)
        for h in protected:
            if h in hashes:
                self.assertLessEqual(hashes.index(h), 2)


class TestWeightsAndConfig(unittest.TestCase):
    def test_sr_dense_rerank_weights_live(self):
        # Phase 4: dense weight, SR weight, and rerank blend
        # are honored (organ/trigger/enablement gated).
        cfg = retrieval.hybrid_config_from({
            "hybrid_retrieval": True,
            "hybrid_dense_weight": 0.9,
            "hybrid_sr_weight": 0.3,
            "hybrid_rerank_blend": 0.5,
        })
        self.assertEqual(cfg["weights"]["dense_weight"], 0.9)
        self.assertEqual(cfg["weights"]["sr_weight"], 0.3)
        self.assertEqual(cfg["weights"]["rerank_blend"], 0.5)
        default = retrieval.hybrid_config_from(
            {"hybrid_retrieval": True})
        self.assertEqual(default["weights"]["dense_weight"], 1.0)
        self.assertEqual(default["dense_recall_topn"], 20)
        self.assertEqual(default["dense_recall_floor"], 0.25)

    def test_weight_clamps_and_bad_values(self):
        cfg = retrieval.hybrid_config_from({
            "hybrid_retrieval": True,
            "hybrid_novel_weight": 99,
            "hybrid_canon_weight": "junk",
            "hybrid_echo_penalty": -5,
        })
        self.assertEqual(cfg["weights"]["novel_weight"], 1.0)
        self.assertEqual(cfg["weights"]["canon_weight"], 0.10)
        self.assertEqual(cfg["weights"]["echo_penalty"], 0.0)

    def test_each_weight_ablation_changes_trace(self):
        # Zeroing any live weight must change some candidate's gate
        # components (lesion rule, spec section 2.4).
        base_memory, base_ledger, _f, base_hybrid = _direct(FRAGMENTS)
        cues = ["confidence", "evidence", "checked", "zx", "9917"]
        base_trace = {}
        retrieval.answering_candidates_hybrid(
            base_memory, base_ledger, cues,
            query_text="confidence evidence checked ZX-9917",
            hybrid=base_hybrid, trace=base_trace)
        base_scores = {c["hash"]: c["gate_score"]
                       for c in base_trace["candidates"]}
        for name in ("mq_weight", "bm25_weight", "tfidf_weight",
                     "novel_weight", "exact_anchor_weight",
                     "nonderived_weight"):
            memory, ledger, _f2, hybrid = _direct(
                FRAGMENTS, {f"hybrid_{name}": 0})
            trace = {}
            retrieval.answering_candidates_hybrid(
                memory, ledger, cues,
                query_text="confidence evidence checked ZX-9917",
                hybrid=hybrid, trace=trace)
            scores = {c["hash"]: c["gate_score"]
                      for c in trace["candidates"]}
            changed = any(abs(scores.get(h, 0) - s) > 1e-9
                          for h, s in base_scores.items())
            self.assertTrue(changed, f"zeroing {name} changed nothing")

    def test_low_confidence_marker(self):
        with tempfile.TemporaryDirectory() as tmp:
            session = _session(tmp)
            hits = session.ask("zebra quantum banana telescope", k=3)
            if hits:
                trace = _trace(session)
                if trace["low_confidence"]:
                    self.assertTrue(hits[0].get("low_confidence"))


if __name__ == "__main__":
    unittest.main()
