"""v0.8.2 provisional canon (docs/V082_BUILD_SPEC.md, Fix 1 completion).

Ratification grants provisional canon status — full canon behavior
(echoes, archive separation, prune exemption) so retention during
the fragile window is unchanged — and full canon is earned by use
(retrieval hit, re-occurrence, or corroboration re-event) in a
rebirth cycle strictly after the canonization cycle. A provisional
not confirmed within canon_provisional_window rebirths demotes
back to an ordinary fragment (survivals reset, merges released,
nothing deleted). canon_provisional_window=0 restores v0.8.1
immediate-full-canon behavior.

Tests drive execute_rebirth directly with explicit cycle indices,
mirroring tests/test_v081_fixes.py.
"""

import json
import os
import tempfile
import unittest

from rhi_mynd.ledger import Ledger
from rhi_mynd.memory import SymbolicMemory, content_hash
from rhi_mynd.mynd import RhiMynd, _snapshot_checksum
from rhi_mynd.oct1 import compute
from rhi_mynd.rebirth import execute_rebirth

COMMON = "the system holds the pattern and the pattern holds the system"
TARGET = "the harbor light guides ships through winter storms safely"
NEAR_DUP = "the harbor light guides ships through winter storms"

FILLERS = [
    "quartz lantern flickers beside the frozen harbor",
    "velvet compass points toward unmapped orchards",
    "copper kettle hums beneath winter windows",
    "paper crane drifts over midnight reservoirs",
    "amber telescope gathers distant comet light",
    "willow basket carries river polished stones",
    "iron key unlocks the garden archive door",
    "marble staircase winds toward quiet observatories",
    "cedar violin echoes through empty cathedrals",
    "basalt tower watches over silent tide pools",
    "ivory compass needle trembles near lodestones",
    "garnet river bends around ancient terraces",
]


class V082TestCase(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.ledger = Ledger(os.path.join(self.tmp.name, "ledger.jsonl"))
        self.mem = SymbolicMemory()
        self._filler_i = 0
        self._cycle = 0

    def tearDown(self):
        self.tmp.cleanup()

    def _events(self, name):
        return [e for e in self.ledger.entries() if e["event"] == name]

    def _frag(self, text):
        return self.mem.get(content_hash(text))

    def _round(self, used_texts=(), window=5, threshold=15.0, **rebirth_kwargs):
        """One selection rebirth at the next cycle index."""
        for _ in range(8):
            self.mem.add(FILLERS[self._filler_i % len(FILLERS)])
            self._filler_i += 1
        for _ in range(6):
            self.mem.add(COMMON)
        if used_texts:
            self.mem.grant_protection(
                [f.hash for f in self.mem.fragments() if f.text in used_texts],
                1.0)
        self._cycle += 1
        state = compute(self.mem.pattern_counts())
        return execute_rebirth(
            self.mem, self.ledger, state, threshold=threshold,
            canon_provisional_window=window, cycle=self._cycle,
            **rebirth_kwargs)

    def _canonize(self, text, window=5, rounds=3):
        self.mem.add(text)
        for _ in range(rounds):
            self._round(used_texts={text}, window=window)
        frag = self._frag(text)
        self.assertIsNotNone(frag)
        self.assertTrue(frag.canon, f"expected canon: {text}")
        return frag


class TestProvisionalRatification(V082TestCase):
    def test_ratification_grants_provisional_canon(self):
        frag = self._canonize(TARGET, window=5)
        self.assertTrue(frag.canon_provisional)
        self.assertEqual(frag.canon_cycle, self._cycle)
        events = self._events("canon_ratified")
        self.assertEqual(len(events), 1)
        self.assertTrue(events[0]["data"]["provisional"])
        self.assertEqual(events[0]["data"]["cycle"], self._cycle)

    def test_provisional_canon_has_full_canon_behavior(self):
        frag = self._canonize(TARGET, window=5)
        # Archive separation: canon patterns leave the spiral.
        spiral = self.mem.pattern_counts()
        self.assertNotIn("harbor", spiral)
        # Echo: re-occurring canon input still registers live.
        self.mem.add(TARGET)
        self.assertGreaterEqual(self.mem.echo_counts().get(frag.hash, 0), 1)
        # Prune exemption: an unused round keeps the canon.
        self._round(window=5)
        self.assertIsNotNone(self._frag(TARGET))
        self.assertTrue(self._frag(TARGET).canon)


class TestConfirmation(V082TestCase):
    def test_confirmation_on_later_cycle_retrieval(self):
        frag = self._canonize(TARGET, window=5)
        canon_cycle = frag.canon_cycle
        self._round(used_texts={TARGET}, window=5)
        frag = self._frag(TARGET)
        self.assertTrue(frag.canon)
        self.assertFalse(frag.canon_provisional)
        self.assertEqual(frag.canon_cycle, -1)
        events = self._events("canon_confirmed")
        self.assertEqual(len(events), 1)
        self.assertEqual(events[0]["data"]["basis"], "retrieval")
        self.assertEqual(events[0]["data"]["canon_cycle"], canon_cycle)
        self.assertGreater(events[0]["data"]["cycle"], canon_cycle)
        self.assertGreaterEqual(events[0]["data"]["age"], 1)

    def test_confirmation_on_later_cycle_reoccurrence(self):
        self._canonize(TARGET, window=5)
        self.mem.add(TARGET)  # canon echo: re-occurrence use
        self._round(window=5)
        frag = self._frag(TARGET)
        self.assertFalse(frag.canon_provisional)
        events = self._events("canon_confirmed")
        self.assertEqual(len(events), 1)
        self.assertEqual(events[0]["data"]["basis"], "reoccurrence")

    def test_no_confirmation_on_same_cycle_use(self):
        # Arrival-cycle use ratified it; that same use must not
        # confirm. An unused later round also must not confirm.
        frag = self._canonize(TARGET, window=5)
        self.assertTrue(frag.canon_provisional)
        self.assertEqual(self._events("canon_confirmed"), [])
        self._round(window=5)
        self.assertTrue(self._frag(TARGET).canon_provisional)
        self.assertEqual(self._events("canon_confirmed"), [])

    def test_confirmation_via_corroboration_merge(self):
        canon = self._canonize(TARGET, window=10)
        self.mem.add(NEAR_DUP)
        for _ in range(3):
            self._round(used_texts={NEAR_DUP}, window=10)
        cand = self._frag(NEAR_DUP)
        self.assertEqual(cand.merged_into, canon.hash)
        canon = self._frag(TARGET)
        self.assertTrue(canon.canon)
        self.assertFalse(canon.canon_provisional)
        events = self._events("canon_confirmed")
        self.assertEqual(len(events), 1)
        self.assertEqual(events[0]["data"]["basis"], "corroboration")
        self.assertGreater(events[0]["data"]["age"], 0)


class TestDemotion(V082TestCase):
    def test_demotion_after_window_with_ledger_and_reset(self):
        frag = self._canonize(TARGET, window=2)
        canon_cycle = frag.canon_cycle
        self.assertGreater(frag.rebirths_survived, 0)
        self._round(window=2)  # age 1 < 2: still provisional
        self.assertTrue(self._frag(TARGET).canon)
        self.assertEqual(self._events("canon_demoted"), [])
        self._round(window=2)  # age 2 >= 2: demote
        frag = self._frag(TARGET)
        self.assertIsNotNone(frag)  # demoted, not deleted
        self.assertFalse(frag.canon)
        self.assertFalse(frag.canon_provisional)
        self.assertEqual(frag.canon_cycle, -1)
        self.assertEqual(frag.rebirths_survived, 0)
        self.assertEqual(frag.used_survivals, 0)
        events = self._events("canon_demoted")
        self.assertEqual(len(events), 1)
        data = events[0]["data"]
        self.assertEqual(data["canon_cycle"], canon_cycle)
        self.assertEqual(data["age"], 2)
        self.assertEqual(data["window"], 2)
        self.assertGreater(data["survivals_reset"], 0)

    def test_demoted_fragment_can_recanonize(self):
        self._canonize(TARGET, window=2)
        self._round(window=2)
        self._round(window=2)
        self.assertFalse(self._frag(TARGET).canon)
        for _ in range(3):
            self._round(used_texts={TARGET}, window=2)
        frag = self._frag(TARGET)
        self.assertIsNotNone(frag)
        self.assertTrue(frag.canon)
        self.assertTrue(frag.canon_provisional)
        self.assertEqual(len(self._events("canon_ratified")), 2)

    def test_demotion_releases_merges(self):
        # Ratify TARGET and merge NEAR_DUP in the same rebirth:
        # the same-cycle merge must not confirm TARGET. A higher
        # threshold keeps proportional relief in scaling territory
        # (at T=15 the two near-identical protected fragments bust
        # the budget and relief's last-resort override drops one).
        self.mem.add(TARGET)
        self.mem.add(NEAR_DUP)
        for _ in range(3):
            self._round(used_texts={TARGET, NEAR_DUP}, window=2,
                        threshold=120.0)
        canon = self._frag(TARGET)
        cand = self._frag(NEAR_DUP)
        self.assertTrue(canon.canon)
        self.assertTrue(canon.canon_provisional)
        self.assertEqual(cand.merged_into, canon.hash)
        self.assertEqual(self._events("canon_confirmed"), [])
        # Let TARGET demote; the merge verdict releases.
        self._round(window=2, threshold=120.0)
        self._round(window=2, threshold=120.0)
        self.assertFalse(self._frag(TARGET).canon)
        self.assertIsNone(self._frag(NEAR_DUP).merged_into)
        demoted = self._events("canon_demoted")
        self.assertEqual(len(demoted), 1)
        self.assertIn(cand.hash, demoted[0]["data"]["released_merges"])
        # Released candidate can now canonize on its own evidence.
        for _ in range(3):
            self._round(used_texts={NEAR_DUP}, window=2, threshold=120.0)
        self.assertTrue(self._frag(NEAR_DUP).canon)


class TestWindowZero(V082TestCase):
    def test_window_zero_restores_v081_behavior(self):
        frag = self._canonize(TARGET, window=0)
        self.assertTrue(frag.canon)
        self.assertFalse(frag.canon_provisional)
        self.assertEqual(frag.canon_cycle, -1)
        events = self._events("canon_ratified")
        self.assertFalse(events[0]["data"]["provisional"])
        for _ in range(6):
            self._round(window=0)
        self.assertTrue(self._frag(TARGET).canon)
        self.assertEqual(self._events("canon_confirmed"), [])
        self.assertEqual(self._events("canon_demoted"), [])

    def test_full_canon_never_demoted(self):
        self._canonize(TARGET, window=0)  # immediate full canon
        for _ in range(6):
            self._round(window=2)  # mechanism on, canon is full
        frag = self._frag(TARGET)
        self.assertTrue(frag.canon)
        self.assertFalse(frag.canon_provisional)
        self.assertEqual(self._events("canon_demoted"), [])


class TestPersistence(V082TestCase):
    def test_memory_json_round_trip(self):
        frag = self._canonize(TARGET, window=5)
        data = self.mem.to_json()
        restored = SymbolicMemory.from_json(data)
        rfrag = restored.get(frag.hash)
        self.assertTrue(rfrag.canon)
        self.assertTrue(rfrag.canon_provisional)
        self.assertEqual(rfrag.canon_cycle, frag.canon_cycle)

    def test_old_savepoint_canons_load_as_full(self):
        frag = self._canonize(TARGET, window=5)
        data = self.mem.to_json()
        # Strip v0.8.2 fields: a pre-v0.8.2 savepoint body.
        for fdata in data["fragments"]:
            fdata.pop("canon_provisional", None)
            fdata.pop("canon_cycle", None)
            fdata.pop("used_basis", None)
        restored = SymbolicMemory.from_json(data)
        rfrag = restored.get(frag.hash)
        self.assertTrue(rfrag.canon)
        self.assertFalse(rfrag.canon_provisional)
        self.assertEqual(rfrag.canon_cycle, -1)

    def test_savepoint_round_trip_and_confirm_after_restart(self):
        ledger_path = os.path.join(self.tmp.name, "mind-ledger.jsonl")
        mind = RhiMynd(ledger_path, threshold=15.0, pattern_mode="token",
                       canon_provisional_window=3)
        frag = mind.memory.add(TARGET)
        frag.canon = True
        frag.canon_provisional = True
        frag.canon_cycle = 1
        mind._rebirth_cycle = 1
        snap_path = os.path.join(self.tmp.name, "snap.json")
        mind.save_point(snap_path)

        loaded = RhiMynd.load(snap_path, ledger_path)
        self.assertEqual(loaded._rebirth_cycle, 1)
        self.assertEqual(loaded.canon_provisional_window, 3)
        lfrag = loaded.memory.get(frag.hash)
        self.assertTrue(lfrag.canon_provisional)
        self.assertEqual(lfrag.canon_cycle, 1)

        # Use after restart confirms at the next rebirth.
        loaded.memory.mark_used([frag.hash], basis="retrieval")
        loaded._rebirth_cycle += 1
        for i in range(8):
            loaded.memory.add(FILLERS[i])
        for _ in range(6):
            loaded.memory.add(COMMON)
        state = compute(loaded.memory.pattern_counts())
        execute_rebirth(
            loaded.memory, loaded.ledger, state, threshold=15.0,
            canon_provisional_window=loaded.canon_provisional_window,
            cycle=loaded._rebirth_cycle)
        lfrag = loaded.memory.get(frag.hash)
        self.assertTrue(lfrag.canon)
        self.assertFalse(lfrag.canon_provisional)
        confirmed = [e for e in loaded.ledger.entries()
                     if e["event"] == "canon_confirmed"]
        self.assertEqual(len(confirmed), 1)

    def test_old_savepoint_loads_with_full_canons(self):
        ledger_path = os.path.join(self.tmp.name, "old-ledger.jsonl")
        mind = RhiMynd(ledger_path, threshold=15.0, pattern_mode="token",
                       canon_provisional_window=3)
        frag = mind.memory.add(TARGET)
        frag.canon = True
        frag.canon_provisional = True
        frag.canon_cycle = 2
        mind._rebirth_cycle = 2
        snap_path = os.path.join(self.tmp.name, "snap.json")
        mind.save_point(snap_path)
        with open(snap_path, encoding="utf-8") as fh:
            snap = json.load(fh)
        snap.pop("rebirth_cycle", None)
        snap.get("retention", {}).pop("canon_provisional_window", None)
        for fdata in snap["memory"]["fragments"]:
            fdata.pop("canon_provisional", None)
            fdata.pop("canon_cycle", None)
        snap["checksum"] = _snapshot_checksum(snap)
        with open(snap_path, "w", encoding="utf-8") as fh:
            json.dump(snap, fh, sort_keys=True)
        loaded = RhiMynd.load(snap_path, ledger_path)
        self.assertEqual(loaded._rebirth_cycle, 0)
        lfrag = loaded.memory.get(frag.hash)
        self.assertTrue(lfrag.canon)
        self.assertFalse(lfrag.canon_provisional)


class TestConsolidationDemotion(V082TestCase):
    def test_consolidation_demotes_expired_provisional(self):
        ledger_path = os.path.join(self.tmp.name, "cons-ledger.jsonl")
        mind = RhiMynd(ledger_path, threshold=15.0, pattern_mode="token",
                       canon_provisional_window=2)
        frag = mind.memory.add(TARGET)
        frag.canon = True
        frag.canon_provisional = True
        frag.canon_cycle = 0
        mind._rebirth_cycle = 3
        mind.ledger.append("canon_ratified", {
            "hash": frag.hash, "text": TARGET, "provisional": True,
            "cycle": 0,
        })
        result = mind.consolidate()
        self.assertIn(frag.hash, result["canons_demoted"])
        self.assertFalse(mind.memory.get(frag.hash).canon)
        # Second pass: the demoted hash is a deliberate
        # transition, not a missing canon.
        result2 = mind.consolidate()
        self.assertNotIn(frag.hash, result2["canons_missing"])
        self.assertEqual(result2["canons_demoted"], [])


class TestDeterminism(V082TestCase):
    def _run_scenario(self, tmpdir):
        ledger = Ledger(os.path.join(tmpdir, "ledger.jsonl"))
        mem = SymbolicMemory()
        cycle = 0
        filler_i = 0

        def round_(used=()):
            nonlocal cycle, filler_i
            for _ in range(8):
                mem.add(FILLERS[filler_i % len(FILLERS)])
                filler_i += 1
            for _ in range(6):
                mem.add(COMMON)
            if used:
                mem.grant_protection(
                    [f.hash for f in mem.fragments() if f.text in used], 1.0)
            cycle += 1
            return execute_rebirth(
                mem, ledger, compute(mem.pattern_counts()), threshold=15.0,
                canon_provisional_window=2, cycle=cycle)

        mem.add(TARGET)
        for _ in range(3):
            round_(used={TARGET})
        round_()
        round_()  # demotes here (age 2)
        events = [
            (e["event"], e["data"].get("hash"), e["data"].get("basis"),
             e["data"].get("age"))
            for e in ledger.entries()
            if e["event"] in ("canon_ratified", "canon_confirmed",
                              "canon_demoted")
        ]
        return events

    def test_identical_runs_identical_transitions(self):
        with tempfile.TemporaryDirectory() as d1, \
                tempfile.TemporaryDirectory() as d2:
            self.assertEqual(self._run_scenario(d1), self._run_scenario(d2))


if __name__ == "__main__":
    unittest.main()
