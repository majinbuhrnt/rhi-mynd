import os
import tempfile
import unittest

from rhi_mind.ledger import Ledger
from rhi_mind.loops import Loop, LoopEngine
from rhi_mind.memory import SymbolicMemory


def seeded_memory():
    mem = SymbolicMemory()
    mem.add("quartz lantern flickers beside frozen harbors")
    mem.add("velvet compass points toward unmapped orchards")
    mem.add("silent abacus counts falling maple seeds")
    return mem


class TestLoops(unittest.TestCase):
    def test_pulse_emits(self):
        engine = LoopEngine(seed=1)
        emissions = engine.pulse(seeded_memory(), n_emissions=4)
        self.assertTrue(emissions)
        for e in emissions:
            self.assertTrue(e.text)

    def test_deterministic_with_seed(self):
        mem = seeded_memory()
        a = LoopEngine(seed=42)
        b = LoopEngine(seed=42)
        seq_a = [e.text for e in a.pulse(mem, 5)]
        seq_b = [e.text for e in b.pulse(mem, 5)]
        self.assertEqual(seq_a, seq_b)

    def test_divergence_bounds(self):
        engine = LoopEngine(seed=1)
        self.assertIsNone(engine.divergence())
        engine.pulse(seeded_memory(), 5)
        d = engine.divergence()
        self.assertGreater(d, 0.0)
        self.assertLessEqual(d, 1.0)

    def test_mythic_fallback_without_canons(self):
        engine = LoopEngine(seed=1)
        mem = seeded_memory()
        tokens, fallback = engine._strategy_tokens("mythic", mem)
        self.assertTrue(fallback)
        self.assertTrue(tokens)

    def test_jitter_ledgers_and_changes_weights(self):
        tmp = tempfile.TemporaryDirectory()
        ledger = Ledger(os.path.join(tmp.name, "l.jsonl"))
        engine = LoopEngine(seed=7)
        before = [l.weight for l in engine.loops]
        engine.jitter_on_rebirth(ledger)
        after = [l.weight for l in engine.loops]
        self.assertNotEqual(before, after)
        events = [e["event"] for e in ledger.entries()]
        self.assertIn("loop_jitter", events)
        tmp.cleanup()

    def test_loop_failure_degrades(self):
        engine = LoopEngine(seed=1)
        bad = Loop(name="bogus", strategy="no_such_strategy", weight=100.0)
        engine.loops.append(bad)
        engine.pulse(seeded_memory(), n_emissions=3)
        self.assertFalse(bad.enabled)
        self.assertTrue(engine.failures)

    def test_subloop_cap(self):
        engine = LoopEngine(seed=1)
        while len(engine.loops) < 125:
            engine.register_subloop(f"sub{len(engine.loops)}", "identity", "long_tokens")
        with self.assertRaises(ValueError):
            engine.register_subloop("one_too_many", "identity", "long_tokens")


if __name__ == "__main__":
    unittest.main()
