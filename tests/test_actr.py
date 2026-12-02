import os
import tempfile
import unittest

from rhi_mind import actr
from rhi_mind.ledger import Ledger
from rhi_mind.memory import SymbolicMemory


class TestActr(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.ledger = Ledger(os.path.join(self.tmp.name, "l.jsonl"))
        self.mem = SymbolicMemory()

    def tearDown(self):
        self.tmp.cleanup()

    def _ingest(self, text):
        self.ledger.append("input", {"kind": "text", "text": text})
        self.mem.add(text)

    def test_recency_and_frequency(self):
        self._ingest("old fragment about harbors")
        for i in range(5):
            self._ingest(f"filler number {i} here")
        self._ingest("recent fragment about harbors")
        self._ingest("recent fragment about harbors")
        hits = actr.retrieve(self.mem, self.ledger, ["harbors"], threshold=-10.0)
        self.assertEqual(hits[0][0].text, "recent fragment about harbors")

    def test_threshold_filters(self):
        self._ingest("lonely fragment")
        for i in range(30):
            self._ingest(f"other material {i} entirely")
        hits = actr.retrieve(self.mem, self.ledger, ["zzz_no_match"], threshold=5.0)
        self.assertEqual(hits, [])

    def test_activation_variance_positive_with_varied_history(self):
        self._ingest("alpha one")
        self._ingest("alpha one")
        self._ingest("alpha one")
        for i in range(6):
            self._ingest(f"beta filler {i}")
        self._ingest("gamma last")
        var = actr.activation_variance(self.mem, self.ledger)
        self.assertGreater(var, 0.0)

    def test_base_level_math(self):
        recent = actr.base_level([99], now=100)
        old = actr.base_level([1], now=100)
        frequent = actr.base_level([90, 95, 99], now=100)
        self.assertGreater(recent, old)
        self.assertGreater(frequent, recent)


if __name__ == "__main__":
    unittest.main()
