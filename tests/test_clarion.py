import os
import tempfile
import unittest

from rhi_mynd.clarion import Clarion
from rhi_mynd.lattice import Gate
from rhi_mynd.ledger import Ledger
from rhi_mynd.memory import SymbolicMemory
from rhi_mynd.oct1 import compute
from rhi_mynd.soar import Soar


class TestClarion(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.ledger = Ledger(os.path.join(self.tmp.name, "l.jsonl"))
        self.gate = Gate()
        self.soar = Soar()
        self.clarion = Clarion()
        self.mem = SymbolicMemory()

    def tearDown(self):
        self.tmp.cleanup()

    def test_implicit_diversity_bounds(self):
        self.assertEqual(self.clarion.implicit_diversity(self.mem), 0.0)
        for i in range(8):
            self.mem.add(f"unique fragment number {i} token{i}")
        d = self.clarion.implicit_diversity(self.mem)
        self.assertGreater(d, 0.0)
        self.assertLessEqual(d, 1.0)

    def test_uniform_beats_skewed_diversity(self):
        uniform = SymbolicMemory()
        for i in range(6):
            uniform.add(f"tok{i} word{i}")
        skewed = SymbolicMemory()
        for _ in range(12):
            skewed.add("same same same")
        skewed.add("other thing")
        self.assertGreater(
            self.clarion.implicit_diversity(uniform),
            self.clarion.implicit_diversity(skewed),
        )

    def test_bottom_up_extraction(self):
        # Extraction reads exposure history from the ledger (pruning-immune).
        extracted = []
        for pulse in range(5):
            self.ledger.append("input", {"kind": "text", "text": "beacon beacon beacon signal"})
            self.mem.add("beacon beacon beacon signal")
            state = compute(self.mem.pattern_counts())
            extracted = self.clarion.observe(
                self.mem, self.soar, self.gate, self.ledger,
                triggered_by=pulse + 1, oct_state=state)
            if extracted:
                break
        self.assertIn("attend_beacon", extracted)
        self.assertTrue(any(p.name == "attend_beacon" for p in self.soar.productions))
        coverage = self.clarion.explicit_coverage(self.mem, self.soar)
        self.assertGreater(coverage, 0.0)
        events = [e["event"] for e in self.ledger.entries()]
        self.assertIn("rule_extracted", events)


if __name__ == "__main__":
    unittest.main()
