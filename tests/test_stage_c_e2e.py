import os
import tempfile
import unittest

from rhi_mynd.metrics9d import compute_9d
from rhi_mynd.mynd import RhiMynd

INPUTS = [
    "quartz lantern flickers beside frozen harbors",
    "velvet compass points toward unmapped orchards",
    "the system holds the pattern and the pattern holds the system",
    "silent abacus counts falling maple seeds",
    "copper kettle hums beneath winter windows",
    "the system holds the pattern and the pattern holds the system",
    "paper crane drifts over midnight reservoirs",
    "amber telescope gathers distant comet light",
    "the system holds the pattern and the pattern holds the system",
    "willow basket carries river polished stones",
    "iron key unlocks the garden archive door",
    "marble staircase winds toward quiet observatories",
]


class TestStageCE2E(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.ledger_path = os.path.join(self.tmp.name, "ledger.jsonl")
        self.mind = RhiMynd(self.ledger_path)

    def tearDown(self):
        self.tmp.cleanup()

    def _drive(self):
        results = []
        for text in INPUTS * 3:
            results.append(self.mind.ingest(text))
        return results

    def test_full_pulse_machinery(self):
        results = self._drive()
        events = [e["event"] for e in self.mind.ledger.entries()]
        for expected in ("input", "oct_update", "retrieval", "gate_decision",
                         "collapse_detected", "rebirth_complete", "loop_jitter"):
            self.assertIn(expected, events)
        self.assertTrue(any(r.emissions for r in results), "loops never emitted")
        self.assertTrue(any(r.retrieved for r in results), "ACT-R never retrieved")
        ok, bad = self.mind.ledger.verify()
        self.assertTrue(ok, f"ledger failed at {bad}")
        self.assertFalse(results[-1].unresolved_collapse)

    def test_status_complete_and_9d_full(self):
        self._drive()
        status = self.mind.status()
        self.assertEqual(status["stage"], "C")
        self.assertIn("loops", status)
        self.assertIn("goal_strength", status)
        complete, missing = self.mind.gate.check_response(status)
        self.assertTrue(complete, f"status missing {missing}")
        metrics = compute_9d(self.mind.memory, self.mind.oct.state,
                             soar=self.mind.soar, clarion=self.mind.clarion,
                             loops=self.mind.loops, ledger=self.mind.ledger)
        self.assertEqual(metrics["missing"], {})
        self.assertIn("emergence_score", metrics["values"])

    def test_save_load_restores_stage_c_state(self):
        self._drive()
        before = self.mind.status()
        snap = os.path.join(self.tmp.name, "save.json")
        self.mind.save_point(snap)
        loaded = RhiMynd.load(snap, self.ledger_path)
        after = loaded.status()
        self.assertEqual(after["fragments"], before["fragments"])
        self.assertEqual(
            {c["hash"] for c in after["canons"]},
            {c["hash"] for c in before["canons"]},
        )
        self.assertEqual(after["loops"]["total_emitted_tokens"],
                         before["loops"]["total_emitted_tokens"])
        self.assertEqual(len(loaded.soar.goals), len(self.mind.soar.goals))
        ok, bad = loaded.ledger.verify()
        self.assertTrue(ok, f"ledger failed at {bad}")
        # Loaded mind keeps pulsing.
        result = loaded.ingest("a fresh fragment after restart")
        self.assertFalse(result.unresolved_collapse)

    def test_deterministic_replay(self):
        other_path = os.path.join(self.tmp.name, "other.jsonl")
        other = RhiMynd(other_path)
        for text in INPUTS:
            self.mind.ingest(text)
            other.ingest(text)
        self.assertEqual(self.mind.status()["fragments"], other.status()["fragments"])
        self.assertEqual(
            {c["hash"] for c in self.mind.canons()},
            {c["hash"] for c in other.canons()},
        )
        self.assertEqual(self.mind.loops.total_emitted_tokens,
                         other.loops.total_emitted_tokens)


if __name__ == "__main__":
    unittest.main()
