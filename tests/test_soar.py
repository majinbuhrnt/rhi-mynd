import os
import tempfile
import unittest

from rhi_mynd.lattice import Gate
from rhi_mynd.ledger import Ledger
from rhi_mynd.memory import SymbolicMemory
from rhi_mynd.oct1 import compute
from rhi_mynd.soar import Soar

COMMON = "the system holds the pattern and the pattern holds the system"


class TestSoar(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.ledger = Ledger(os.path.join(self.tmp.name, "l.jsonl"))
        self.gate = Gate()
        self.soar = Soar()
        self.mem = SymbolicMemory()

    def tearDown(self):
        self.tmp.cleanup()

    def _state(self):
        return compute(self.mem.pattern_counts())

    def test_overcoherence_pushes_reduce_goal(self):
        for _ in range(10):
            self.mem.add(COMMON)
        state = self._state()
        self.assertLess(state.drag, 0.3)
        fired = self.soar.run_cycles(self.mem, state, self.gate, self.ledger, triggered_by=1)
        self.assertIn("overcoherence_watch", fired)
        goals = self.soar.active_goals()
        self.assertTrue(any(g.kind == "reduce_pattern" for g in goals))
        self.assertGreater(self.soar.goal_strength(), 0.0)

    def test_gate_denies_untriggered_write(self):
        for _ in range(10):
            self.mem.add(COMMON)
        fired = self.soar.run_cycles(self.mem, self._state(), self.gate, self.ledger, triggered_by=None)
        self.assertIn("overcoherence_watch", fired)  # matched...
        self.assertEqual(self.soar.active_goals(), [])  # ...but not applied
        events = [e for e in self.ledger.entries() if e["event"] == "production_matched"]
        self.assertFalse(events[0]["data"]["gate_allowed"])

    def test_reduce_goal_completes_when_satisfied(self):
        for _ in range(10):
            self.mem.add(COMMON)
        self.soar.run_cycles(self.mem, self._state(), self.gate, self.ledger, triggered_by=1)
        goal = self.soar.active_goals()[0]
        # Satisfy: prune the common fragment away.
        self.mem.prune(set())
        self.mem.add("fresh quiet material")
        fired = self.soar.run_cycles(self.mem, self._state(), self.gate, self.ledger, triggered_by=2)
        self.assertIn("reduce_complete", fired)
        self.assertEqual(goal.status, "complete")

    def test_opposing_goals_resolved(self):
        self.soar._push_goal("maintain_pattern", "pattern", 1.0)
        self.soar._push_goal("reduce_pattern", "pattern", 2.0)
        findings = self.soar.check_contradictions(self.mem, self.ledger)
        self.assertTrue(any(f["type"] == "opposing_goals" for f in findings))
        active = {(g.kind, g.target) for g in self.soar.active_goals()}
        self.assertIn(("reduce_pattern", "pattern"), active)
        self.assertNotIn(("maintain_pattern", "pattern"), active)

    def test_negation_vs_canon_detected(self):
        frag = self.mem.add("quartz lantern flickers")
        frag.canon = True
        self.mem.add("this is not quartz at all")
        findings = self.soar.check_contradictions(self.mem, self.ledger)
        self.assertTrue(any(f["type"] == "negation_vs_canon" for f in findings))


if __name__ == "__main__":
    unittest.main()
