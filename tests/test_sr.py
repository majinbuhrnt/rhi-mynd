"""Hybrid retrieval phase 4 — successor representation (spec 5).

Claims-vs-enforcement: transition sources fire and don't fire
(use / co-retrieval / ingest-order / loop exclusion), lesions
separate from intact, lesion modes refused without
evaluation_mode, SR weight clamps at 0.3, shadow (weight 0)
admits and scores nothing, SR-off ordering equals phase-2
ordering, SR cannot cross a protection fragment or promote a
contested fragment over its canon, cross-ask seeds toggle,
trace explains the bias, sr_rebuilt ledgered once per
experience change.
"""
import json
import os
import tempfile
import unittest

from rhi_mynd import retrieval, sr as sr_mod
from rhi_mynd.api import MyndSession
from rhi_mynd.ledger import Ledger
from rhi_mynd.memory import SymbolicMemory, content_hash, tokenize

CHAIN = [
    "sequence alpha stage seed begins the run",
    "sequence alpha stage sprout grows upward",
    "sequence alpha stage stem rises tall",
    "sequence alpha stage bloom opens wide",
    "harbor lighthouse guides ships through fog",
]


def _direct(fragments=CHAIN, config=None):
    memory = SymbolicMemory()
    fd, path = tempfile.mkstemp(suffix=".jsonl")
    os.close(fd)
    os.unlink(path)
    ledger = Ledger(path)
    frags = {}
    for text in fragments:
        ledger.append("input", {"kind": "text", "text": text})
        frags[text] = memory.add(text)
    cfg = {"hybrid_retrieval": True, "sr_enabled": True}
    cfg.update(config or {})
    hybrid = retrieval.hybrid_config_from(cfg)
    return memory, ledger, frags, hybrid


def _ask(memory, ledger, hybrid, query, k=5):
    trace = {}
    hits = retrieval.answering_candidates_hybrid(
        memory, ledger, list(tokenize(query))[:8],
        query_text=query, k=k, hybrid=hybrid, trace=trace)
    return hits, trace


class TestTransitionExtraction(unittest.TestCase):
    def _entries(self, events):
        fd, path = tempfile.mkstemp(suffix=".jsonl")
        os.close(fd)
        os.unlink(path)
        ledger = Ledger(path)
        for event, data in events:
            ledger.append(event, data)
        return ledger.entries()

    def test_ingest_order_edges(self):
        entries = self._entries([
            ("input", {"kind": "text", "text": "alpha one"}),
            ("input", {"kind": "text", "text": "beta two"}),
            ("input", {"kind": "text", "text": "gamma three"}),
        ])
        counts, _range, edges = sr_mod.extract_counts(entries)
        a, b, c = (content_hash(t) for t in
                   ("alpha one", "beta two", "gamma three"))
        self.assertIn(b, counts[a])
        self.assertIn(c, counts[b])
        self.assertNotIn(a, counts.get(c, {}))
        self.assertEqual(edges, 2)

    def test_loop_echoes_excluded(self):
        entries = self._entries([
            ("input", {"kind": "text", "text": "alpha one"}),
            ("input", {"kind": "loop:echo", "text": "loop talk"}),
            ("input", {"kind": "text", "text": "beta two"}),
        ])
        counts, _r, _e = sr_mod.extract_counts(entries)
        loop_h = content_hash("loop talk")
        self.assertNotIn(loop_h, counts)
        for row in counts.values():
            self.assertNotIn(loop_h, row)
        # The loop input also breaks the ingest chain.
        self.assertNotIn(content_hash("beta two"),
                         counts.get(content_hash("alpha one"), {}))

    def test_use_and_co_retrieval_edges(self):
        a, b, c = "a" * 64, "b" * 64, "c" * 64
        entries = self._entries([
            ("host_query", {"query": "q1", "hits": [
                {"hash": a}, {"hash": b}]}),
            ("host_query", {"query": "q2", "hits": [
                {"hash": c}]}),
            ("host_query", {"query": "hi", "conversational": True,
                            "hits": []}),
        ])
        counts, _r, _e = sr_mod.extract_counts(entries)
        # Co-retrieval symmetric within first event.
        self.assertIn(b, counts[a])
        self.assertIn(a, counts[b])
        # Use transition a,b -> c.
        self.assertIn(c, counts[a])
        self.assertIn(c, counts[b])
        # Conversational query adds nothing and does not become
        # the previous use event (no c -> next edge exists).
        self.assertNotIn(a, counts.get(c, {}))

    def test_decay_older_edges_weaker(self):
        events = [("input", {"kind": "text", "text": "alpha one"}),
                  ("input", {"kind": "text", "text": "beta two"})]
        for i in range(50):
            events.append(("oct_update", {"i": i}))
        events += [("input", {"kind": "text", "text": "gamma three"}),
                   ("input", {"kind": "text", "text": "delta four"})]
        counts, _r, _e = sr_mod.extract_counts(
            self._entries(events))
        old = counts[content_hash("alpha one")][
            content_hash("beta two")]
        new = counts[content_hash("gamma three")][
            content_hash("delta four")]
        self.assertLess(old, new)


class TestOccupancyAndLesions(unittest.TestCase):
    def _model(self, mode="intact", gamma=0.85):
        _m, ledger, _f, _h = _direct()
        return sr_mod.build_sr_model(ledger.entries(),
                                     gamma=gamma, mode=mode)

    def test_occupancy_reaches_successors(self):
        model = self._model()
        seed = content_hash(CHAIN[0])
        sprout = content_hash(CHAIN[1])
        bloom = content_hash(CHAIN[3])
        occ = model.occupancy[seed]
        self.assertGreater(occ[sprout], occ[bloom])
        self.assertGreater(occ[bloom], 0)

    def test_lesions_differ_from_intact(self):
        fragments = CHAIN + [
            f"sequence beta stage {name} follows on"
            for name in ("egg", "larva", "pupa", "moth",
                         "wing", "flight", "dust", "night")]
        _m, ledger, _f, _h = _direct(fragments=fragments)
        seed = content_hash(CHAIN[0])
        sprout = content_hash(CHAIN[1])
        intact = sr_mod.build_sr_model(
            ledger.entries(), mode="intact").occupancy[seed][sprout]
        for mode in ("shifted", "random"):
            lesioned = sr_mod.build_sr_model(
                ledger.entries(), mode=mode).occupancy.get(
                seed, {}).get(sprout, 0.0)
            self.assertLess(lesioned, intact, mode)

    def test_bias_no_self_boost_and_normalized(self):
        model = self._model()
        seed = content_hash(CHAIN[0])
        bias, _raw = sr_mod.sr_bias(model, [(seed, 1.0)])
        self.assertNotIn(seed, bias)
        self.assertAlmostEqual(max(bias.values()), 1.0)
        self.assertEqual(
            max(bias, key=bias.get), content_hash(CHAIN[1]))


class TestConfigDiscipline(unittest.TestCase):
    def test_weight_clamps_at_cap(self):
        cfg = retrieval.hybrid_config_from({
            "hybrid_retrieval": True, "sr_enabled": True,
            "hybrid_sr_weight": 9})
        self.assertEqual(cfg["weights"]["sr_weight"], 0.3)
        self.assertTrue(cfg["sr_enabled"])

    def test_lesion_refused_without_evaluation_mode(self):
        for mode in ("shifted", "random"):
            cfg = retrieval.hybrid_config_from({
                "hybrid_retrieval": True, "sr_enabled": True,
                "sr_mode": mode})
            self.assertFalse(cfg["sr_enabled"], mode)
            self.assertTrue(cfg["sr_mode_refused"], mode)
            cfg_eval = retrieval.hybrid_config_from({
                "hybrid_retrieval": True, "sr_enabled": True,
                "sr_mode": mode, "evaluation_mode": True})
            self.assertTrue(cfg_eval["sr_enabled"], mode)
            self.assertFalse(cfg_eval["sr_mode_refused"], mode)

    def test_store_default_sr_live_rerank_shadow(self):
        # Phase 4 bar passed: SR ships live by default;
        # phase-3 rerank stays shadow/off (bar missed).
        from rhi_mynd.store import DEFAULT_CONFIG
        self.assertTrue(DEFAULT_CONFIG["sr_enabled"])
        self.assertFalse(DEFAULT_CONFIG["rerank_enabled"])

    def test_mode_off_disables(self):
        cfg = retrieval.hybrid_config_from({
            "hybrid_retrieval": True, "sr_enabled": True,
            "sr_mode": "off"})
        self.assertFalse(cfg["sr_enabled"])


class TestRetrievalIntegration(unittest.TestCase):
    def test_sr_channel_admits_and_scores(self):
        memory, ledger, _f, hybrid = _direct()
        _hits, trace = _ask(memory, ledger, hybrid,
                            "sequence alpha what follows seed")
        self.assertEqual(trace["pipeline"], "hybrid_phase4")
        self.assertEqual(trace["sr"]["status"], "live")
        self.assertIn("sr", trace["channels"])
        self.assertTrue(trace["sr"]["seeds"])
        self.assertTrue(any(
            c["gate_components"]["sr"] > 0
            for c in trace["candidates"]))
        self.assertTrue(any(c["sr_bias"] > 0
                            for c in trace["candidates"]))

    def test_sr_off_ordering_equals_phase2(self):
        memory, ledger, _f, hybrid_off = _direct(
            config={"sr_enabled": False})
        hits_off, trace_off = _ask(
            memory, ledger, hybrid_off,
            "sequence alpha what follows seed")
        self.assertEqual(trace_off["sr"]["status"], "disabled")
        self.assertNotIn("sr", trace_off["channels"])
        self.assertTrue(all(
            c["gate_components"]["sr"] == 0.0
            for c in trace_off["candidates"]))
        # Same ordering as a config that never heard of SR.
        memory2, ledger2, _f2, hybrid_plain = _direct(
            config={"sr_enabled": False, "sr_weight": 0.3})
        hits_plain, _t = _ask(memory2, ledger2, hybrid_plain,
                              "sequence alpha what follows seed")
        self.assertEqual([f.hash for f, _a in hits_off],
                         [f.hash for f, _a in hits_plain])

    def test_shadow_weight_zero_admits_nothing(self):
        memory, ledger, _f, hybrid = _direct(
            config={"sr_weight": 0.0})
        hits_shadow, trace = _ask(
            memory, ledger, hybrid,
            "sequence alpha what follows seed")
        self.assertEqual(trace["sr"]["status"], "shadow")
        self.assertNotIn("sr", trace["channels"])
        self.assertTrue(trace["sr"]["bias_top"])  # computed
        self.assertTrue(all(
            c["gate_components"]["sr"] == 0.0
            for c in trace["candidates"]))
        memory2, ledger2, _f2, hybrid_off = _direct(
            config={"sr_enabled": False})
        hits_off, _t = _ask(memory2, ledger2, hybrid_off,
                            "sequence alpha what follows seed")
        self.assertEqual([f.hash for f, _a in hits_shadow],
                         [f.hash for f, _a in hits_off])

    def test_refused_lesion_traced(self):
        memory, ledger, _f, hybrid = _direct(
            config={"sr_mode": "random"})
        _hits, trace = _ask(memory, ledger, hybrid,
                            "sequence alpha seed")
        self.assertEqual(
            trace["sr"]["status"],
            "refused_lesion_without_evaluation_mode")
        self.assertNotIn("sr", trace["channels"])

    def test_cross_ask_seed_toggle(self):
        memory, ledger, frags, hybrid = _direct()
        ledger.append("host_query", {
            "query": "earlier", "hits": [
                {"hash": frags[CHAIN[0]].hash}]})
        _h, trace = _ask(memory, ledger, hybrid,
                         "harbor lighthouse fog")
        sources = [s for seed in trace["sr"]["seeds"]
                   for s in seed["sources"]]
        self.assertIn("previous_use", sources)
        memory2, ledger2, frags2, hybrid2 = _direct(
            config={"sr_cross_ask": False})
        ledger2.append("host_query", {
            "query": "earlier", "hits": [
                {"hash": frags2[CHAIN[0]].hash}]})
        _h2, trace2 = _ask(memory2, ledger2, hybrid2,
                           "harbor lighthouse fog")
        sources2 = [s for seed in trace2["sr"]["seeds"]
                    for s in seed["sources"]]
        self.assertNotIn("previous_use", sources2)


class TestCrossingRepair(unittest.TestCase):
    def _entry(self, text, channels, gate, sr_component,
               contested=False, canon=False):
        memory = SymbolicMemory()
        frag = memory.add(text)
        frag.contested = contested
        frag.canon = canon
        return {"fragment": frag, "channels": channels,
                "activation": 0.0, "gate_score": gate,
                "pre_sr_score": gate - sr_component,
                "components": {"sr": sr_component}}

    def test_protection_crossing_repaired(self):
        protected = self._entry(
            "rare code ZX-9917 vault record", ["protection"],
            gate=1.0, sr_component=0.0)
        boosted = self._entry(
            "ordinary successor fragment text", ["sr"],
            gate=1.2, sr_component=0.3)  # pre-SR 0.9 < 1.0
        order, repairs = retrieval._sr_crossing_repair(
            [boosted, protected])
        self.assertIs(order[0], protected)
        self.assertEqual(len(repairs), 1)
        self.assertEqual(repairs[0]["held"],
                         boosted["fragment"].hash)

    def test_no_crossing_no_repair(self):
        protected = self._entry(
            "rare code ZX-9917 vault record", ["protection"],
            gate=1.0, sr_component=0.0)
        ahead = self._entry(
            "already ahead fragment text", ["lexical"],
            gate=1.2, sr_component=0.1)  # pre-SR 1.1 > 1.0
        order, repairs = retrieval._sr_crossing_repair(
            [ahead, protected])
        self.assertIs(order[0], ahead)
        self.assertEqual(repairs, [])

    def test_contested_cannot_cross_canon(self):
        canon = self._entry(
            "confidence rises when evidence checked", ["lexical"],
            gate=1.0, sr_component=0.0, canon=True)
        contested = self._entry(
            "confidence falls when evidence checked", ["sr"],
            gate=1.2, sr_component=0.3, contested=True)
        order, repairs = retrieval._sr_crossing_repair(
            [contested, canon])
        self.assertIs(order[0], canon)
        self.assertEqual(len(repairs), 1)

    def test_zero_sr_component_identity(self):
        a = self._entry("alpha fragment one", ["lexical"], 1.0, 0.0)
        b = self._entry("beta fragment two", ["protection"],
                        0.5, 0.0)
        order, repairs = retrieval._sr_crossing_repair([a, b])
        self.assertEqual(order, [a, b])
        self.assertEqual(repairs, [])


class TestSessionCache(unittest.TestCase):
    def test_sr_rebuilt_once_per_experience_change(self):
        with tempfile.TemporaryDirectory() as tmp:
            home = os.path.join(tmp, "home")
            os.makedirs(home)
            with open(os.path.join(home, "config.json"), "w") as fh:
                json.dump({"hybrid_retrieval": True,
                           "sr_enabled": True,
                           "canon_dedup_threshold": 2.0}, fh)
            session = MyndSession.open(home)
            for text in CHAIN:
                session.mind.ledger.append(
                    "input", {"kind": "text", "text": text})
                session.mind.memory.add(text)
            session.ask("sequence alpha seed", k=3)
            session.ask("sequence alpha sprout", k=3)
            rebuilt = [e for e in session.mind.ledger.entries()
                       if e["event"] == "sr_rebuilt"]
            self.assertEqual(len(rebuilt), 1)
            self.assertEqual(rebuilt[0]["data"]["mode"], "intact")
            # New material -> next ask rebuilds once more.
            session.mind.ledger.append(
                "input", {"kind": "text",
                          "text": "new material arrives here"})
            session.mind.memory.add("new material arrives here")
            session.ask("sequence alpha stem", k=3)
            rebuilt = [e for e in session.mind.ledger.entries()
                       if e["event"] == "sr_rebuilt"]
            self.assertEqual(len(rebuilt), 2)
            session.close()

    def test_deterministic_replay(self):
        results = []
        for _ in range(2):
            memory, ledger, _f, hybrid = _direct()
            hits, _t = _ask(memory, ledger, hybrid,
                            "sequence alpha what follows seed")
            results.append([f.hash for f, _a in hits])
        self.assertEqual(results[0], results[1])



class TestContinuationIntent(unittest.TestCase):
    def test_intent_fires_on_successor_queries(self):
        for q in ("In sequence 0, what stage follows seed?",
                  "After egg in sequence 1, what comes next?",
                  "Sequence 0 moves on from seed to which stage?",
                  "and then what happened next"):
            self.assertTrue(retrieval.continuation_intent(q), q)

    def test_intent_silent_on_factual_queries(self):
        for q in ("Which code reopens the vault after a lockout?",
                  "when does confidence not simply follows as usual",
                  "Which telescope follows icy wanderers overhead?",
                  "what usually happens with confidence"):
            self.assertFalse(retrieval.continuation_intent(q), q)

    def test_promotion_lifts_successor_over_premise(self):
        memory, ledger, frags, hybrid = _direct()
        hits, trace = _ask(
            memory, ledger, hybrid,
            "sequence alpha what stage follows seed")
        self.assertTrue(trace["sr"]["continuation_intent"])
        self.assertIsNotNone(trace["sr"]["promotion"])
        self.assertEqual(hits[0][0].hash, frags[CHAIN[1]].hash)
        # Premise remains inside the protection floor (top 3).
        self.assertIn(frags[CHAIN[0]].hash,
                      [f.hash for f, _a in hits[:3]])

    def test_no_promotion_or_component_without_intent(self):
        memory, ledger, _f, hybrid = _direct()
        _hits, trace = _ask(memory, ledger, hybrid,
                            "harbor lighthouse guides ships fog")
        self.assertFalse(trace["sr"]["continuation_intent"])
        self.assertIsNone(trace["sr"]["promotion"])
        self.assertTrue(all(
            c["gate_components"]["sr"] == 0.0
            for c in trace["candidates"]))
        # Channel admission (recall) stays live without intent.
        self.assertEqual(trace["sr"]["status"], "live")

    def test_lesion_promotion_misses_successor(self):
        memory, ledger, frags, hybrid = _direct(config={
            "sr_mode": "shifted", "evaluation_mode": True})
        hits, trace = _ask(
            memory, ledger, hybrid,
            "sequence alpha what stage follows seed")
        self.assertNotEqual(hits[0][0].hash, frags[CHAIN[1]].hash)


if __name__ == "__main__":
    unittest.main()
