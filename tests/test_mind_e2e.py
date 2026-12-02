import os
import tempfile
import unittest

from rhi_mind.mind import RhiMind

RARE = [
    "quartz lantern flickers beside the frozen harbor",
    "velvet compass points toward unmapped orchards",
    "silent abacus counts falling maple seeds",
    "copper kettle hums beneath winter windows",
    "paper crane drifts over midnight reservoirs",
    "amber telescope gathers distant comet light",
    "willow basket carries river polished stones",
    "iron key unlocks the garden archive door",
    "marble staircase winds toward quiet observatories",
    "cedar violin echoes through empty cathedrals",
    "saffron banner rises above harbor festivals",
    "obsidian mirror reflects candlelit corridors",
]
COMMON = "the system holds the pattern and the pattern holds the system"


class TestMindE2E(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.ledger_path = os.path.join(self.tmp.name, "ledger.jsonl")
        self.mind = RhiMind(self.ledger_path)

    def tearDown(self):
        self.tmp.cleanup()

    def _drive(self, pulses_cap=200):
        total_rebirths = 0
        for text in RARE:
            r = self.mind.ingest(text)
            total_rebirths += r.rebirths
            self.assertGreaterEqual(r.oct_state.C, r.oct_state.M)
        pulses = 0
        while not self.mind.canons() and pulses < pulses_cap:
            r = self.mind.ingest(COMMON)
            total_rebirths += r.rebirths
            pulses += 1
            self.assertGreaterEqual(r.oct_state.C, r.oct_state.M)
        return total_rebirths

    def test_collapse_rebirth_and_canon(self):
        rebirths = self._drive()
        self.assertGreaterEqual(rebirths, 1)
        self.assertTrue(self.mind.canons(), "expected at least one canon")
        ok, bad = self.mind.ledger.verify()
        self.assertTrue(ok, f"ledger failed verification at {bad}")
        events = [e["event"] for e in self.mind.ledger.entries()]
        self.assertIn("collapse_detected", events)
        self.assertIn("rebirth_complete", events)
        self.assertIn("canon_ratified", events)

    def test_no_stuck_collapse_after_canons(self):
        """Regression (2026-12-02 demo failure): once canons exist, further
        hammering must still resolve — collapse, rebirth, back under T.
        The pre-fix build sat in UNRESOLVED COLLAPSE forever because canon
        patterns loaded OCT-1 permanently."""
        self._drive()
        self.assertTrue(self.mind.canons())
        for _ in range(30):
            result = self.mind.ingest(COMMON)
            self.assertFalse(result.unresolved_collapse)
            self.assertFalse(result.oct_state.collapsed)
        ok, bad = self.mind.ledger.verify()
        self.assertTrue(ok, f"ledger failed verification at {bad}")

    def test_canon_input_still_registers(self):
        """Regression (2026-12-02): hammering a canonized text must still
        load the spiral and trigger metabolism — never permanent blindness."""
        self._drive()
        canons = self.mind.canons()
        self.assertTrue(canons)
        canon_text = canons[0]["text"]
        rebirths = 0
        for _ in range(10):
            result = self.mind.ingest(canon_text)
            rebirths += result.rebirths
            self.assertFalse(result.unresolved_collapse)
        self.assertGreaterEqual(rebirths, 1)
        self.assertIn(canon_text, {c["text"] for c in self.mind.canons()})

    def test_save_load_continuity(self):
        self._drive()
        before = self.mind.status()
        snap = os.path.join(self.tmp.name, "save.json")
        self.mind.save_point(snap)
        loaded = RhiMind.load(snap, self.ledger_path)
        after = loaded.status()
        self.assertEqual(after["fragments"], before["fragments"])
        self.assertEqual(after["patterns"], before["patterns"])
        self.assertEqual(
            {c["hash"] for c in after["canons"]},
            {c["hash"] for c in before["canons"]},
        )
        ok, bad = loaded.ledger.verify()
        self.assertTrue(ok, f"ledger failed verification at {bad}")
        events = [e["event"] for e in loaded.ledger.entries()]
        self.assertIn("session_resumed", events)

    def test_status_shape(self):
        # Shape only: emissions off so loop self-amplification (Stage C
        # dynamics, covered in test_stage_c_e2e) doesn't refuse the
        # fragment before we can read the status.
        mind = RhiMind(self.ledger_path, emissions_per_pulse=0)
        mind.ingest("a single quiet fragment")
        status = mind.status()
        self.assertEqual(status["stage"], "C")
        self.assertIn("C1", status["components"])
        self.assertIn("C10", status["components"])
        self.assertEqual(status["fragments"], 1)


if __name__ == "__main__":
    unittest.main()
