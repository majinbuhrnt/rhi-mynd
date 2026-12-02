import math
import os
import tempfile
import unittest

from rhi_mind.memory import SymbolicMemory
from rhi_mind.metrics9d import compute_9d
from rhi_mind.mind import RhiMind
from rhi_mind.oct1 import compute


class TestMetrics9d(unittest.TestCase):
    def test_known_values_unwired(self):
        mem = SymbolicMemory()
        mem.add("a b c")
        mem.add("a b")
        mem.add("a")
        # counts: a=3, b=2, c=1; total=6; M=3; C=14
        result = compute_9d(mem, compute(mem.pattern_counts()))
        values = result["values"]
        expected_bits = -(
            0.5 * math.log2(0.5)
            + (1 / 3) * math.log2(1 / 3)
            + (1 / 6) * math.log2(1 / 6)
        )
        self.assertAlmostEqual(values["entropy_bits"], expected_bits)
        self.assertAlmostEqual(values["entropy"], expected_bits / math.log2(3))
        self.assertEqual(values["novelty"], 1)
        self.assertAlmostEqual(values["divergence"], 0.5)
        self.assertEqual(result["inputs"]["divergence_source"],
                         "pattern fallback (no loop outputs yet)")
        self.assertAlmostEqual(values["oct_coherence"], 14 / 3)
        # Unwired components: named missing, never faked.
        for field in ("goal_strength", "implicit_diversity",
                      "explicit_coverage", "activation_variance", "emergence_score"):
            self.assertIn(field, result["missing"])
            self.assertNotIn(field, values)

    def test_full_wiring_computes_emergence(self):
        tmp = tempfile.TemporaryDirectory()
        mind = RhiMind(os.path.join(tmp.name, "l.jsonl"))
        inputs = [
            "quartz lantern flickers beside frozen harbors",
            "velvet compass points toward unmapped orchards",
            "the system holds the pattern and the pattern holds the system",
            "silent abacus counts falling maple seeds",
            "the system holds the pattern and the pattern holds the system",
            "copper kettle hums beneath winter windows",
        ]
        for text in inputs:
            mind.ingest(text)
        result = compute_9d(mind.memory, mind.oct.state, soar=mind.soar,
                            clarion=mind.clarion, loops=mind.loops,
                            ledger=mind.ledger)
        values = result["values"]
        self.assertEqual(result["missing"], {})
        self.assertEqual(result["inputs"]["divergence_source"], "loop outputs (doc 18)")
        expected = (
            values["entropy"] * values["divergence"] * values["implicit_diversity"]
            * (1 + values["goal_strength"] / 10)
            * (1 + values["activation_variance"])
        )
        self.assertAlmostEqual(values["emergence_score"], expected)
        tmp.cleanup()

    def test_empty_memory(self):
        mem = SymbolicMemory()
        result = compute_9d(mem, compute(mem.pattern_counts()))
        self.assertEqual(result["values"]["entropy"], 0.0)
        self.assertIsNone(result["values"]["oct_coherence"])
        self.assertIn("emergence_score", result["missing"])


if __name__ == "__main__":
    unittest.main()
