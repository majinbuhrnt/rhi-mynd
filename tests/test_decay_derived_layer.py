# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
"""Decay: ACT-R derived-layer behavior (build plan step 3 prep).

ACT-R already exists (actr.py: base-level decay d=0.5 from ledger
occurrence times, fan effect, partial matching, stale penalty,
archive demotion). Per task scope this adds pinning tests only --
no authority change, no FSRS stacking (plan: pick one). The pins:
decay demotes, it never deletes and never promotes derived text
into source record, however rehearsed the echo becomes.
"""
import math
import os
import tempfile
import unittest

from rhi_mynd import actr
from rhi_mynd.ledger import Ledger
from rhi_mynd.memory import SymbolicMemory


class BaseLevelDecayTest(unittest.TestCase):
    def test_decay_constant_is_actr_standard(self):
        self.assertEqual(actr.DECAY, 0.5)

    def test_base_level_exact_power_law(self):
        # B = ln(sum (now - t + 1)^-d), logical ledger time.
        self.assertAlmostEqual(actr.base_level([10], now=110),
                               -0.5 * math.log(101))
        self.assertAlmostEqual(
            actr.base_level([100, 110], now=110),
            math.log(11 ** -0.5 + 1 ** -0.5))

    def test_older_decays_frequency_restores(self):
        recent = actr.base_level([99], now=100)
        old = actr.base_level([1], now=100)
        frequent_old = actr.base_level([1, 2, 3, 4, 5], now=100)
        self.assertGreater(recent, old)
        self.assertGreater(frequent_old, old)
        self.assertEqual(actr.base_level([], now=100), float("-inf"))


class DerivedLayerDecayTest(unittest.TestCase):
    def _ledger_memory(self, td):
        ledger = Ledger(os.path.join(td, "l.jsonl"))
        return ledger, SymbolicMemory()

    def test_hyper_rehearsed_echo_never_outranks_source(self):
        # Retrieval practice rehearses whatever is retrieved; a
        # loop echo rehearsed 40x has far higher activation than a
        # once-presented source, and still cannot answer. Decay /
        # rehearsal operate on the derived layer; authority does
        # not move.
        with tempfile.TemporaryDirectory() as td:
            ledger, mem = self._ledger_memory(td)
            source = mem.add("harbor gate code alpha seven dock",
                             kind="text")
            ledger.append("input", {"kind": "text",
                                    "text": source.text})
            echo = mem.add("harbor gate code alpha", kind="loop:mirror")
            for i in range(60):
                text = f"filler material number {i} entirely other"
                ledger.append("input", {"kind": "text", "text": text})
                mem.add(text, kind="text")
            for _ in range(40):
                ledger.append("host_query", {
                    "query": "harbor gate", "cues": ["harbor", "gate"],
                    "hits": [{"hash": echo.hash, "activation": 1.0}]})
            cues = actr.query_cues("harbor gate code alpha seven")
            times = actr.occurrence_times(ledger)
            now = ledger.head()["seq"]
            self.assertGreater(
                actr.activation(echo, times, now, cues),
                actr.activation(source, times, now, cues))
            candidates = actr.answering_candidates(
                mem, ledger, cues, k=5)
            hashes = [f.hash for f, _a in candidates]
            self.assertIn(source.hash, hashes)
            self.assertNotIn(echo.hash, hashes)

    def test_occurrence_times_count_presentations_and_retrievals_only(self):
        with tempfile.TemporaryDirectory() as td:
            ledger, mem = self._ledger_memory(td)
            source = mem.add("harbor gate code alpha", kind="text")
            ledger.append("input", {"kind": "text",
                                    "text": source.text})
            ledger.append("host_query", {
                "query": "harbor", "cues": ["harbor"],
                "hits": [{"hash": source.hash, "activation": 0.5}]})
            # Traces describe ranking; they are not rehearsals.
            ledger.append("retrieval_trace",
                          {"candidates": [], "final": [source.hash]})
            times = actr.occurrence_times(ledger)
            self.assertEqual(len(times[source.hash]), 2)

    def test_stale_penalty_demotes_never_excludes(self):
        with tempfile.TemporaryDirectory() as td:
            ledger, mem = self._ledger_memory(td)
            frag = mem.add("stale canon harbor fact", kind="text")
            ledger.append("input", {"kind": "text", "text": frag.text})
            frag.stale = True
            times = actr.occurrence_times(ledger)
            now = ledger.head()["seq"]
            stale_a = actr.activation(frag, times, now, [],
                                      stale_factor=0.5)
            fresh_a = actr.activation(frag, times, now, [],
                                      stale_factor=1.0)
            self.assertAlmostEqual(stale_a - fresh_a, math.log(0.5))
            hits = actr.retrieve(mem, ledger, ["harbor"],
                                 threshold=-10.0)
            self.assertIn(frag.hash, [f.hash for f, _a in hits])

    def test_archive_demotes_by_fixed_penalty_never_deletes(self):
        mem = SymbolicMemory()
        frag = mem.add("archived harbor fact record", kind="text")
        active_score = actr.answer_score(frag, ["harbor"])
        mem.archive_fragment(frag.hash)
        self.assertAlmostEqual(
            actr.answer_score(frag, ["harbor"]) - active_score,
            -actr.ANSWER_ARCHIVE_PENALTY)
        self.assertIsNotNone(mem.get(frag.hash))
        self.assertIn(frag, mem.fragments(include_archived=True))

    def test_decayed_source_still_reachable_by_exact_coverage(self):
        # Candidate widening: base-level decay below threshold does
        # not make a matching source unreachable for answering.
        with tempfile.TemporaryDirectory() as td:
            ledger, mem = self._ledger_memory(td)
            source = mem.add("harbor gate code alpha seven dock",
                             kind="text")
            ledger.append("input", {"kind": "text",
                                    "text": source.text})
            for i in range(200):
                text = f"unrelated filler entry {i} about nothing"
                ledger.append("input", {"kind": "text", "text": text})
                mem.add(text, kind="text")
            cues = actr.query_cues("harbor gate code alpha seven")
            times = actr.occurrence_times(ledger)
            now = ledger.head()["seq"]
            self.assertLess(
                actr.base_level(times[source.hash], now),
                actr.DEFAULT_THRESHOLD)
            candidates = actr.answering_candidates(
                mem, ledger, cues, k=5)
            self.assertIn(source.hash,
                          [f.hash for f, _a in candidates])


if __name__ == "__main__":
    unittest.main()
