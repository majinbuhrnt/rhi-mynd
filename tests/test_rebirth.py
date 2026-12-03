import os
import tempfile
import unittest

from rhi_mynd.ledger import Ledger
from rhi_mynd.memory import SymbolicMemory
from rhi_mynd.oct1 import compute
from rhi_mynd.rebirth import execute_rebirth, plan_rebirth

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
]
COMMON = "the system holds the pattern and the pattern holds the system"


def build_collapsed_memory():
    mem = SymbolicMemory()
    for text in RARE:
        mem.add(text)
    for _ in range(6):
        mem.add(COMMON)
    return mem


def drive_canonization(mem, ledger, rounds=3):
    """Rebirth rounds where rare fragments are used each cycle.

    Canonization requires a used survival since v0.8.1 Fix 1b
    (retrieval hit or re-occurrence); marking use preserves the
    original rarity-selection dynamics while meeting the new
    requirement, so these tests keep exercising canon mechanics.
    """
    for _ in range(rounds):
        mem.mark_used([f.hash for f in mem.fragments() if f.text in RARE])
        state = compute(mem.pattern_counts())
        execute_rebirth(mem, ledger, state, threshold=15.0)
        for _ in range(6):
            mem.add(COMMON)


class TestRebirth(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.ledger = Ledger(os.path.join(self.tmp.name, "ledger.jsonl"))

    def tearDown(self):
        self.tmp.cleanup()

    def test_memory_is_collapsed(self):
        mem = build_collapsed_memory()
        state = compute(mem.pattern_counts())
        self.assertTrue(state.collapsed)
        self.assertGreaterEqual(state.C, state.M)

    def test_rarest_survive_plan(self):
        mem = build_collapsed_memory()
        keep, drop = plan_rebirth(mem)
        kept_texts = {f.text for f in keep}
        # The hammered common fragment (count 6) must not survive.
        self.assertNotIn(COMMON, kept_texts)
        # Survivors are rare fragments (count 1).
        self.assertTrue(all(f.count == 1 for f in keep))
        self.assertTrue(len(drop) > 0)

    def test_execute_rebirth_ledger_order_and_relief(self):
        mem = build_collapsed_memory()
        pre = compute(mem.pattern_counts())
        summary = execute_rebirth(mem, self.ledger, pre, threshold=15.0)
        post = compute(mem.pattern_counts())
        self.assertLess(post.C, pre.C)
        events = [e["event"] for e in self.ledger.entries()]
        self.assertEqual(events[0], "collapse_detected")
        self.assertEqual(events[1], "rebirth_planned")
        self.assertEqual(events[-1], "rebirth_complete")
        ok, _ = self.ledger.verify()
        self.assertTrue(ok)
        accounted = (
            len(summary["kept"]) + len(summary["dropped"]) + len(summary["relief_dropped"])
        )
        self.assertEqual(accounted, len(RARE) + 1)

    def test_canon_after_three_survivals_and_dedup(self):
        mem = build_collapsed_memory()
        canon_events = []
        for _ in range(6):
            state = compute(mem.pattern_counts())
            if not state.collapsed:
                for _ in range(6):
                    mem.add(COMMON)
                state = compute(mem.pattern_counts())
            # Used each cycle (v0.8.1 Fix 1b): passive survival
            # alone no longer ratifies.
            mem.mark_used([f.hash for f in mem.fragments() if f.text in RARE])
            execute_rebirth(mem, self.ledger, state, threshold=15.0)
            canon_events = [
                e for e in self.ledger.entries() if e["event"] == "canon_ratified"
            ]
            if canon_events:
                break
        self.assertTrue(canon_events, "expected at least one canon ratification")
        # Dedup: each content hash ratifies at most once.
        hashes = [e["data"]["hash"] for e in canon_events]
        self.assertEqual(len(hashes), len(set(hashes)))
        canons = [f for f in mem.fragments() if f.canon]
        self.assertTrue(canons)
        self.assertTrue(all(f.rebirths_survived >= 3 for f in canons))

    def test_sole_heavy_fragment_relief_dropped(self):
        """Regression (2026-12-02): a sole spiral fragment whose own load
        busts T must be relief-dropped; rebirth always terminates stable."""
        mem = SymbolicMemory()
        for _ in range(7):
            mem.add(COMMON)
        state = compute(mem.pattern_counts())
        self.assertTrue(state.collapsed)
        summary = execute_rebirth(mem, self.ledger, state, threshold=15.0)
        post = compute(mem.pattern_counts())
        self.assertFalse(post.collapsed)
        self.assertEqual(len(summary["relief_dropped"]), 1)
        self.assertEqual(len(mem), 0)
        events = [e["event"] for e in self.ledger.entries()]
        self.assertIn("relief_drop", events)

    def test_coherence_cut_reduces_survivor_count(self):
        mem = SymbolicMemory()
        for _ in range(4):
            mem.add("alpha bravo")
        for _ in range(5):
            mem.add("charlie delta echo foxtrot")
        state = compute(mem.pattern_counts())
        self.assertTrue(state.collapsed)
        execute_rebirth(mem, self.ledger, state, threshold=15.0)
        survivors = mem.fragments()
        self.assertEqual(len(survivors), 1)
        # Rarest (count 4) survived selection, then cut 4 -> 2 (C=8 <= T).
        self.assertEqual(survivors[0].count, 2)
        self.assertEqual(survivors[0].rebirths_survived, 1)

    def test_sole_fragment_rebirths_do_not_canonize(self):
        """Regression (2026-12-02): heredity requires selection. A rebirth
        that drops nothing must not count survivals or ratify canons."""
        mem = SymbolicMemory()
        mem.add(COMMON)
        state = compute(mem.pattern_counts())
        self.assertTrue(state.collapsed)
        for _ in range(5):
            summary = execute_rebirth(mem, self.ledger, state, threshold=15.0)
            self.assertFalse(summary["selection_pressure"])
            self.assertEqual(summary["new_canons"], [])
            state = compute(mem.pattern_counts())
            if len(mem) == 0:
                mem.add(COMMON)
                state = compute(mem.pattern_counts())
        canon_events = [
            e for e in self.ledger.entries() if e["event"] == "canon_ratified"
        ]
        self.assertEqual(canon_events, [])

    def test_canon_reingest_loads_spiral_and_rebirth_clears_echoes(self):
        """Regression (2026-12-02): canon input must still register in the
        spiral (echoes), and rebirth clears echoes without touching the
        canon record."""
        mem = build_collapsed_memory()
        drive_canonization(mem, self.ledger)
        canons = [f for f in mem.fragments() if f.canon]
        self.assertTrue(canons)
        canon = canons[0]
        unique_tok = next(
            t for t in canon.tokens
            if all(t not in f.tokens for f in mem.fragments() if not f.canon)
        )
        self.assertNotIn(unique_tok, mem.pattern_counts())
        for _ in range(3):
            mem.add(canon.text)
        self.assertEqual(mem.pattern_counts()[unique_tok], 3)
        state = compute(mem.pattern_counts())
        summary = execute_rebirth(mem, self.ledger, state, threshold=15.0)
        self.assertGreaterEqual(summary["echoes_cleared"], 3)
        self.assertNotIn(unique_tok, mem.pattern_counts())
        self.assertTrue(mem.get(canon.hash).canon)

    def test_canon_patterns_leave_spiral_tallies(self):
        """Regression (2026-12-02 demo failure): canon mass must not load
        OCT-1. Archive patterns are governance, not spiral load."""
        mem = build_collapsed_memory()
        drive_canonization(mem, self.ledger)
        canons = [f for f in mem.fragments() if f.canon]
        self.assertTrue(canons)
        spiral = mem.pattern_counts()
        archive = mem.archive_counts()
        # A token unique to a canon fragment must be in the archive only.
        canon_tokens = set()
        for f in canons:
            canon_tokens.update(f.tokens)
        spiral_frag_tokens = set()
        for f in mem.fragments():
            if not f.canon:
                spiral_frag_tokens.update(f.tokens)
        unique_to_canon = canon_tokens - spiral_frag_tokens
        self.assertTrue(unique_to_canon)
        for tok in unique_to_canon:
            self.assertNotIn(tok, spiral)
            self.assertIn(tok, archive)

    def test_canons_exempt_from_prune(self):
        mem = build_collapsed_memory()
        # Ratify a canon by hand-driving survivals (with use, per
        # v0.8.1 Fix 1b).
        drive_canonization(mem, self.ledger)
        canons_before = {f.hash for f in mem.fragments() if f.canon}
        self.assertTrue(canons_before)
        for _ in range(3):
            state = compute(mem.pattern_counts())
            execute_rebirth(mem, self.ledger, state, threshold=15.0)
            for _ in range(6):
                mem.add(COMMON)
        canons_after = {f.hash for f in mem.fragments() if f.canon}
        self.assertTrue(canons_before.issubset(canons_after))


if __name__ == "__main__":
    unittest.main()
