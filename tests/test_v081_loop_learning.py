"""Fix 4 tests (v0.8.1): causal penalty + use-based reward.

Regression intent: every test here fails on v0.8.0 behavior (presence
penalty / immediate survival reward) unless it explicitly exercises
the A/B switches that restore v0.8.0 rules.
"""

import os
import tempfile
import unittest

from rhi_mynd.ledger import Ledger
from rhi_mynd.loops import LEARN_STEP, WEIGHT_MAX, WEIGHT_MIN, Emission, LoopEngine
from rhi_mynd.memory import SymbolicMemory, content_hash
from rhi_mynd.mynd import RhiMynd


def _ledger(tmp):
    return Ledger(os.path.join(tmp, "ledger.jsonl"))


def _weight_events(ledger):
    return [e for e in ledger.entries() if e["event"] == "loop_weight"]


class TestCausalPenalty(unittest.TestCase):
    def test_no_load_bearing_pattern_pays_no_penalty(self):
        with tempfile.TemporaryDirectory() as tmp:
            ledger = _ledger(tmp)
            memory = SymbolicMemory(pattern_mode="bigram")
            memory.add("alpha beta gamma delta")
            engine = LoopEngine()
            # The emission's own fragment entered memory (count 1) but
            # shares no pattern with any other spiral fragment.
            memory.add("zulu yankee xray")
            engine.record_emissions(
                [Emission("mirror", "zulu yankee xray",
                          ("zulu", "yankee", "xray"))], memory)
            summary = engine.learn_on_rebirth(ledger, memory, set())
            self.assertEqual(summary["penalized"], [])
            self.assertEqual(engine.penalties, 0)
            self.assertEqual(engine.penalties_avoided, 1)
            self.assertAlmostEqual(engine.get("mirror").weight, 1.0)
            self.assertEqual(_weight_events(ledger), [])

    def test_load_bearing_emission_pays_with_basis(self):
        with tempfile.TemporaryDirectory() as tmp:
            ledger = _ledger(tmp)
            memory = SymbolicMemory(pattern_mode="bigram")
            memory.add("alpha beta gamma delta")
            engine = LoopEngine()
            # Emission reinforces patterns the spiral already carries.
            memory.add("alpha beta gamma")
            engine.record_emissions(
                [Emission("identity", "alpha beta gamma",
                          ("alpha", "beta", "gamma"))], memory)
            summary = engine.learn_on_rebirth(ledger, memory, set())
            self.assertEqual(summary["penalized"], ["identity"])
            self.assertAlmostEqual(engine.get("identity").weight, 1.0 - LEARN_STEP)
            events = _weight_events(ledger)
            self.assertEqual(len(events), 1)
            basis = events[0]["data"]["basis"]
            self.assertEqual(basis["rule"], "causal_penalty")
            self.assertIn("alpha beta", basis["matched_patterns"])
            self.assertGreaterEqual(basis["matched_other_tally"]["alpha beta"], 1)

    def test_self_repetition_pays(self):
        with tempfile.TemporaryDirectory() as tmp:
            ledger = _ledger(tmp)
            memory = SymbolicMemory(pattern_mode="bigram")
            memory.add("alpha beta gamma delta")
            engine = LoopEngine()
            # Same emission text twice: own fragment count 2, patterns
            # shared with no other fragment — repetition built load.
            memory.add("zulu yankee xray")
            memory.add("zulu yankee xray")
            engine.record_emissions(
                [Emission("mirror", "zulu yankee xray",
                          ("zulu", "yankee", "xray"))], memory)
            summary = engine.learn_on_rebirth(ledger, memory, set())
            self.assertEqual(summary["penalized"], ["mirror"])
            basis = _weight_events(ledger)[0]["data"]["basis"]
            self.assertEqual(basis["own_count"], 2)
            self.assertEqual(basis["matched_patterns"], [])

    def test_causal_penalty_disabled_restores_presence_penalty(self):
        with tempfile.TemporaryDirectory() as tmp:
            ledger = _ledger(tmp)
            memory = SymbolicMemory(pattern_mode="bigram")
            memory.add("alpha beta gamma delta")
            engine = LoopEngine(causal_penalty=False)
            memory.add("zulu yankee xray")
            engine.record_emissions(
                [Emission("mirror", "zulu yankee xray",
                          ("zulu", "yankee", "xray"))], memory)
            summary = engine.learn_on_rebirth(ledger, memory, set())
            self.assertEqual(summary["penalized"], ["mirror"])
            basis = _weight_events(ledger)[0]["data"]["basis"]
            self.assertEqual(basis["rule"], "presence_penalty")

    def test_earlier_pulse_emission_never_penalized(self):
        with tempfile.TemporaryDirectory() as tmp:
            ledger = _ledger(tmp)
            memory = SymbolicMemory(pattern_mode="bigram")
            memory.add("alpha beta gamma delta")
            engine = LoopEngine()
            memory.add("alpha beta gamma")
            engine.record_emissions(
                [Emission("identity", "alpha beta gamma",
                          ("alpha", "beta", "gamma"))], memory)
            # A later emission pulse (mirror, novel patterns): the
            # penalty window is the most recent *emission* pulse.
            engine.record_emissions(
                [Emission("mirror", "zulu yankee xray",
                          ("zulu", "yankee", "xray"))], memory)
            summary = engine.learn_on_rebirth(ledger, memory, set())
            self.assertEqual(summary["penalized"], [])
            self.assertEqual(engine.penalties_avoided, 1)


class TestUseReward(unittest.TestCase):
    def _survivor_setup(self, tmp, **engine_kw):
        ledger = _ledger(tmp)
        memory = SymbolicMemory(pattern_mode="bigram")
        survivor = memory.add("alpha beta gamma delta")
        other = memory.add("unrelated words here now")
        engine = LoopEngine(**engine_kw)
        engine.record_emissions(
            [Emission("identity", "alpha beta gamma",
                      ("alpha", "beta", "gamma"))], memory)
        # Last pulse before collapse: a mirror emission whose
        # patterns carry no spiral load (no penalty either).
        engine.record_emissions(
            [Emission("mirror", "zulu yankee xray",
                      ("zulu", "yankee", "xray"))], memory)
        summary = engine.learn_on_rebirth(ledger, memory, {survivor.hash})
        return ledger, memory, survivor, other, engine, summary

    def test_survived_but_unused_earns_no_reward(self):
        with tempfile.TemporaryDirectory() as tmp:
            ledger, memory, survivor, other, engine, summary = \
                self._survivor_setup(tmp)
            self.assertEqual(summary["awaiting_use"], ["identity"])
            # Next cycle retrieves something else entirely.
            rewarded = engine.note_retrieval([other.hash], memory, ledger)
            self.assertEqual(rewarded, [])
            # Cycle closes: the deferred reward expires, ledgered.
            engine.record_emissions([], memory, ledger)
            self.assertEqual(engine.rewards, 0)
            self.assertEqual(engine.rewards_expired, 1)
            self.assertAlmostEqual(engine.get("identity").weight, 1.0)
            expired = [e for e in ledger.entries()
                       if e["event"] == "loop_reward_expired"]
            self.assertEqual(len(expired), 1)
            self.assertEqual(expired[0]["data"]["loop"], "identity")
            # Retrieval after expiry pays nothing.
            rewarded = engine.note_retrieval([survivor.hash], memory, ledger)
            self.assertEqual(rewarded, [])
            self.assertAlmostEqual(engine.get("identity").weight, 1.0)

    def test_survived_and_retrieved_earns_reward(self):
        with tempfile.TemporaryDirectory() as tmp:
            ledger, memory, survivor, other, engine, summary = \
                self._survivor_setup(tmp)
            rewarded = engine.note_retrieval([survivor.hash], memory, ledger)
            self.assertEqual(rewarded, ["identity"])
            self.assertEqual(engine.rewards, 1)
            self.assertAlmostEqual(engine.get("identity").weight, 1.0 + LEARN_STEP)
            events = _weight_events(ledger)
            self.assertEqual(len(events), 1)
            self.assertEqual(events[0]["data"]["reason"],
                             "emission_survived_and_used")
            basis = events[0]["data"]["basis"]
            self.assertEqual(basis["rule"], "use_reward")
            self.assertIn("alpha beta", basis["matched_patterns"])
            self.assertIn(survivor.hash, basis["retrieved_hashes"])
            # Consumed: a second retrieval pays nothing more.
            self.assertEqual(
                engine.note_retrieval([survivor.hash], memory, ledger), [])

    def test_use_reward_disabled_restores_immediate_reward(self):
        with tempfile.TemporaryDirectory() as tmp:
            ledger, memory, survivor, other, engine, summary = \
                self._survivor_setup(tmp, use_reward=False)
            self.assertEqual(summary["rewarded"], ["identity"])
            self.assertEqual(summary["awaiting_use"], [])
            self.assertAlmostEqual(engine.get("identity").weight, 1.0 + LEARN_STEP)
            basis = _weight_events(ledger)[0]["data"]["basis"]
            self.assertEqual(basis["rule"], "survival_reward")

    def test_awaiting_use_survives_save_load(self):
        with tempfile.TemporaryDirectory() as tmp:
            ledger, memory, survivor, other, engine, summary = \
                self._survivor_setup(tmp)
            state = engine.learning_state()
            restored = LoopEngine()
            restored.restore_learning_state(state)
            self.assertEqual(restored.stats()["learning"]["awaiting_use"], 1)
            rewarded = restored.note_retrieval([survivor.hash], memory, ledger)
            self.assertEqual(rewarded, ["identity"])


def _run_crafted(ledger_path, **kw):
    mind = RhiMynd(ledger_path, threshold=30.0, pattern_mode="bigram", **kw)
    lines = [
        "patterns repeat in tides and seasons",
        "patterns repeat in heartbeats and breath",
        "memory reconstructs what patterns repeat",
        "patterns repeat in tides and seasons",
        "loops rehearse patterns until they hold",
        "patterns repeat in heartbeats and breath",
    ]
    rebirths = 0
    for i in range(48):
        rebirths += mind.ingest(lines[i % len(lines)]).rebirths
    return mind, rebirths


class TestFix4Integration(unittest.TestCase):
    def test_crafted_run_weights_bounded_and_learning_active(self):
        with tempfile.TemporaryDirectory() as tmp:
            mind, rebirths = _run_crafted(os.path.join(tmp, "ledger.jsonl"))
            self.assertGreater(rebirths, 0)
            learning = mind.loops.stats()["learning"]
            self.assertGreater(learning["weight_changes"], 0)
            self.assertGreater(learning["rewards"], 0)
            self.assertGreater(learning["penalties"], 0)
            for name, w in mind.loops.stats()["weights"].items():
                self.assertGreaterEqual(w, WEIGHT_MIN, name)
                self.assertLessEqual(w, WEIGHT_MAX, name)
            # Every loop_weight event carries a causal basis.
            for e in mind.ledger.entries():
                if e["event"] == "loop_weight":
                    self.assertIn("basis", e["data"])
                    self.assertIn(e["data"]["basis"]["rule"],
                                  ("causal_penalty", "use_reward"))

    def test_determinism_same_seed_same_weights(self):
        with tempfile.TemporaryDirectory() as tmp:
            a, _ = _run_crafted(os.path.join(tmp, "a.jsonl"))
            b, _ = _run_crafted(os.path.join(tmp, "b.jsonl"))
            self.assertEqual(a.loops.stats()["weights"], b.loops.stats()["weights"])
            ev_a = [e["data"] for e in a.ledger.entries()
                    if e["event"] in ("loop_weight", "loop_reward_expired")]
            ev_b = [e["data"] for e in b.ledger.entries()
                    if e["event"] in ("loop_weight", "loop_reward_expired")]
            self.assertEqual(ev_a, ev_b)

    def test_ab_switches_restore_v080_rules(self):
        # With both halves off, no penalty is ever avoided, no reward
        # ever expires, and every basis names a v0.8.0 rule — the
        # switches restore presence/survival semantics exactly.
        # (Absolute reward/penalty counts are measured in the
        # evidence run, not asserted here: sibling v0.8.1 fixes
        # legitimately shift trajectories.)
        with tempfile.TemporaryDirectory() as tmp:
            mind, _ = _run_crafted(
                os.path.join(tmp, "ledger.jsonl"),
                loop_learning_causal_penalty=False,
                loop_learning_use_reward=False)
            learning = mind.loops.stats()["learning"]
            self.assertEqual(learning["penalties_avoided"], 0)
            self.assertEqual(learning["rewards_expired"], 0)
            self.assertEqual(learning["awaiting_use"], 0)
            self.assertGreater(learning["rewards"], 0)
            self.assertGreater(learning["penalties"], 0)
            for e in mind.ledger.entries():
                if e["event"] == "loop_weight":
                    self.assertIn(e["data"]["basis"]["rule"],
                                  ("presence_penalty", "survival_reward"))
                self.assertNotEqual(e["event"], "loop_reward_expired")

    def test_config_flags_reach_engine_via_store(self):
        from rhi_mynd.store import DEFAULT_CONFIG
        self.assertIs(DEFAULT_CONFIG["loop_learning_causal_penalty"], True)
        self.assertIs(DEFAULT_CONFIG["loop_learning_use_reward"], True)
        with tempfile.TemporaryDirectory() as tmp:
            mind = RhiMynd(os.path.join(tmp, "ledger.jsonl"),
                           loop_learning_causal_penalty=False,
                           loop_learning_use_reward=False)
            self.assertFalse(mind.loops.causal_penalty)
            self.assertFalse(mind.loops.use_reward)
            start = mind.ledger.entries()[0]
            self.assertEqual(start["data"]["loop_learning"],
                             {"causal_penalty": False, "use_reward": False})


if __name__ == "__main__":
    unittest.main()
