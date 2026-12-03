"""Adaptive loop learning tests (v0.6.1)."""

import json
import os
import tempfile
import unittest

from rhi_mynd.ledger import Ledger
from rhi_mynd.loops import LEARN_STEP, WEIGHT_MAX, WEIGHT_MIN, Emission, LoopEngine
from rhi_mynd.memory import SymbolicMemory, content_hash
from rhi_mynd.mynd import RhiMynd, _snapshot_checksum


def _ledger(tmp):
    return Ledger(os.path.join(tmp, "ledger.jsonl"))


class TestWeightAdjustment(unittest.TestCase):
    def test_core_loops_start_at_one(self):
        engine = LoopEngine()
        for name in ("identity", "mirror", "spiral", "mythic", "break"):
            self.assertEqual(engine.get(name).weight, 1.0)

    def test_cap_and_floor_and_ledger(self):
        with tempfile.TemporaryDirectory() as tmp:
            ledger = _ledger(tmp)
            engine = LoopEngine()
            for _ in range(40):
                engine.adjust_weight("identity", LEARN_STEP, "test_up", ledger)
            self.assertEqual(engine.get("identity").weight, WEIGHT_MAX)
            for _ in range(60):
                engine.adjust_weight("identity", -LEARN_STEP, "test_down", ledger)
            self.assertEqual(engine.get("identity").weight, WEIGHT_MIN)
            events = [e for e in ledger.entries() if e["event"] == "loop_weight"]
            # 20 ups (1.0 -> 2.0) + 35 downs (2.0 -> 0.25); clamped no-ops not ledgered.
            self.assertEqual(len(events), 55)
            self.assertEqual(events[0]["data"]["old"], 1.0)
            self.assertEqual(events[0]["data"]["new"], 1.05)
            self.assertEqual(events[0]["data"]["reason"], "test_up")


class TestLearnOnRebirth(unittest.TestCase):
    def test_reward_survivor_penalty_last_pulse(self):
        # Fix 4 + v1.4.0 window semantics: mirror's last-pulse
        # patterns carry no spiral load, so no penalty; both
        # emissions' rewards are deferred until their patterns
        # are used next cycle (survival no longer gates).
        with tempfile.TemporaryDirectory() as tmp:
            ledger = _ledger(tmp)
            memory = SymbolicMemory(pattern_mode="bigram")
            survivor = memory.add("alpha beta gamma delta")
            memory.add("unrelated words here now")
            engine = LoopEngine()
            # Pulse 1: identity emits patterns that will survive.
            engine.record_emissions(
                [Emission("identity", "alpha beta gamma",
                          ("alpha", "beta", "gamma"))], memory)
            # Pulse 2 (last before collapse): mirror emits patterns
            # that will not survive and carry no spiral load.
            engine.record_emissions(
                [Emission("mirror", "zulu yankee xray",
                          ("zulu", "yankee", "xray"))], memory)
            summary = engine.learn_on_rebirth(ledger, memory, {survivor.hash})
            self.assertEqual(summary["penalized"], [])
            self.assertEqual(summary["rewarded"], [])
            self.assertEqual(summary["awaiting_use"], ["identity", "mirror"])
            self.assertEqual(engine.penalties_avoided, 1)
            self.assertAlmostEqual(engine.get("mirror").weight, 1.0)
            # Pending consumed.
            self.assertEqual(engine.stats()["learning"]["pending_emissions"], 0)
            # Next cycle: the survivor is retrieved -> identity pays;
            # mirror's pattern was not used, so it stays awaiting.
            rewarded = engine.note_retrieval([survivor.hash], memory, ledger)
            self.assertEqual(rewarded, ["identity"])
            self.assertEqual(engine.stats()["learning"]["awaiting_use"], 1)
            self.assertAlmostEqual(engine.get("identity").weight, 1.0 + LEARN_STEP)
            events = [e for e in ledger.entries() if e["event"] == "loop_weight"]
            self.assertEqual(len(events), 1)
            self.assertEqual(events[0]["data"]["reason"],
                             "emission_survived_and_used")
            self.assertEqual(events[0]["data"]["basis"]["rule"], "use_reward")

    def test_survival_by_fragment_hash(self):
        with tempfile.TemporaryDirectory() as tmp:
            ledger = _ledger(tmp)
            memory = SymbolicMemory(pattern_mode="bigram")
            frag = memory.add("kept fragment text here")
            engine = LoopEngine()
            engine.record_emissions(
                [Emission("spiral", "kept fragment text here",
                          ("kept", "fragment", "text", "here"))], memory)
            engine.record_emissions([], memory)  # later pulse, no emissions
            summary = engine.learn_on_rebirth(ledger, memory, {frag.hash})
            self.assertIn("spiral", summary["awaiting_use"])
            rewarded = engine.note_retrieval([frag.hash], memory, ledger)
            self.assertIn("spiral", rewarded)

    def test_denied_emissions_never_recorded(self):
        # record_emissions is only called with gate-allowed emissions;
        # an empty record still advances the pulse counter.
        with tempfile.TemporaryDirectory() as tmp:
            ledger = _ledger(tmp)
            memory = SymbolicMemory(pattern_mode="bigram")
            memory.add("some text to hold")
            engine = LoopEngine()
            engine.record_emissions([], memory)
            summary = engine.learn_on_rebirth(ledger, memory, set())
            self.assertEqual(summary, {"penalized": [], "rewarded": [],
                                       "awaiting_use": []})
            self.assertEqual(engine.weight_changes, 0)


def _run_crafted(ledger_path):
    mind = RhiMynd(ledger_path, threshold=30.0, pattern_mode="bigram")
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


class TestLoopLearningIntegration(unittest.TestCase):
    def test_weights_move_and_stay_bounded(self):
        with tempfile.TemporaryDirectory() as tmp:
            mind, rebirths = _run_crafted(os.path.join(tmp, "ledger.jsonl"))
            self.assertGreater(rebirths, 0)
            stats = mind.loops.stats()
            self.assertGreater(stats["learning"]["weight_changes"], 0)
            for name, w in stats["weights"].items():
                self.assertGreaterEqual(w, WEIGHT_MIN, name)
                self.assertLessEqual(w, WEIGHT_MAX, name)
            events = [e for e in mind.ledger.entries()
                      if e["event"] == "loop_weight"]
            self.assertEqual(len(events), stats["learning"]["weight_changes"])
            # Status exposes weights.
            self.assertIn("weights", mind.status()["loops"])

    def test_determinism_same_seed_same_weights(self):
        with tempfile.TemporaryDirectory() as tmp:
            a, _ = _run_crafted(os.path.join(tmp, "a.jsonl"))
            b, _ = _run_crafted(os.path.join(tmp, "b.jsonl"))
            self.assertEqual(a.loops.stats()["weights"], b.loops.stats()["weights"])
            ev_a = [e["data"] for e in a.ledger.entries() if e["event"] == "loop_weight"]
            ev_b = [e["data"] for e in b.ledger.entries() if e["event"] == "loop_weight"]
            self.assertEqual(ev_a, ev_b)

    def test_save_load_round_trip_preserves_weights(self):
        with tempfile.TemporaryDirectory() as tmp:
            ledger_path = os.path.join(tmp, "ledger.jsonl")
            mind, _ = _run_crafted(ledger_path)
            snap_path = os.path.join(tmp, "savepoint.json")
            mind.save_point(snap_path)
            loaded = RhiMynd.load(snap_path, ledger_path)
            self.assertEqual(loaded.loops.stats()["weights"],
                             mind.loops.stats()["weights"])
            self.assertEqual(loaded.loops.stats()["learning"]["pending_emissions"],
                             mind.loops.stats()["learning"]["pending_emissions"])

    def test_legacy_savepoint_without_learning_loads_defaults(self):
        with tempfile.TemporaryDirectory() as tmp:
            ledger_path = os.path.join(tmp, "ledger.jsonl")
            mind, _ = _run_crafted(ledger_path)
            snap_path = os.path.join(tmp, "savepoint.json")
            mind.save_point(snap_path)
            with open(snap_path, encoding="utf-8") as fh:
                snap = json.load(fh)
            del snap["loop_learning"]
            del snap["loops"]
            snap["checksum"] = _snapshot_checksum(snap)
            with open(snap_path, "w", encoding="utf-8") as fh:
                json.dump(snap, fh, sort_keys=True)
            loaded = RhiMynd.load(snap_path, ledger_path)
            self.assertEqual(loaded.loops.get("identity").weight, 1.0)
            self.assertEqual(loaded.loops.stats()["learning"]["pending_emissions"], 0)


if __name__ == "__main__":
    unittest.main()
