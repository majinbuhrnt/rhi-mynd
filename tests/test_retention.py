"""Retention fix tests (v0.8.0 spec section 6).

Covers: retrieval protection (grant, plan exemption, decay),
proportional relief (load-share scaling, protected exemption,
last-resort override), ACT-R retrieval practice + fan effect +
partial matching, and determinism with protection active.
"""

import os
import tempfile
import unittest

from rhi_mynd import actr
from rhi_mynd.ledger import Ledger
from rhi_mynd.memory import SymbolicMemory
from rhi_mynd.mynd import RhiMynd
from rhi_mynd.oct1 import compute
from rhi_mynd.rebirth import execute_rebirth, plan_rebirth

COMMON = "the system holds the pattern and the pattern holds the system"


def collapsed_memory(texts_counts):
    """Token-mode memory from [(text, count)] that OCT-1 collapses."""
    mem = SymbolicMemory()
    for text, n in texts_counts:
        for _ in range(n):
            mem.add(text)
    return mem


class TestRetrievalProtection(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.ledger = Ledger(os.path.join(self.tmp.name, "ledger.jsonl"))

    def tearDown(self):
        self.tmp.cleanup()

    def test_protected_survives_rebirth_that_prunes_unprotected_twin(self):
        # Ten count-1 fragments; keep quota = 2 rarest unprotected.
        # Two fragments are strength-boosted (rarity winners); the
        # twin pair sits below the quota by rarity alone.
        mem = SymbolicMemory()
        winners = [
            "quartz lantern flickers beside the frozen harbor",
            "velvet compass points toward unmapped orchards",
        ]
        fillers = [
            "silent abacus counts falling maple seeds",
            "copper kettle hums beneath winter windows",
            "paper crane drifts over midnight reservoirs",
            "amber telescope gathers distant comet light",
            "willow basket carries river polished stones",
            "iron key unlocks the garden archive door",
        ]
        twin_kept = "marble staircase winds toward quiet observatories"
        twin_dropped = "cedar violin echoes through empty cathedrals"
        for text in winners:
            frag = mem.add(text)
            frag.strength = 3.0
        for text in fillers:
            mem.add(text)
        mem.add(twin_dropped)
        kept_frag = mem.add(twin_kept)  # latest first_seen: worst rarity

        keep, drop = plan_rebirth(mem)
        self.assertIn(twin_dropped, {f.text for f in drop})
        self.assertIn(twin_kept, {f.text for f in drop})

        granted = mem.grant_protection([kept_frag.hash], 1.0)
        self.assertEqual(granted, [kept_frag.hash])
        keep, drop = plan_rebirth(mem)
        self.assertIn(twin_kept, {f.text for f in keep})
        self.assertIn(twin_dropped, {f.text for f in drop})

    def test_protection_decays_over_rebirth_cycles(self):
        mem = collapsed_memory([(COMMON, 6),
                                ("quartz lantern flickers beside the frozen harbor", 1)])
        frag = next(f for f in mem.fragments() if f.text != COMMON)
        mem.grant_protection([frag.hash], 1.0)
        self.assertEqual(frag.protection, 1.0)

        state = compute(mem.pattern_counts())
        self.assertTrue(state.collapsed)
        summary = execute_rebirth(mem, self.ledger, state, threshold=15.0)
        self.assertIn(frag.hash, summary["protected_kept"])
        # One decay: 1.0 -> 0.5, still at threshold for the next cycle.
        self.assertAlmostEqual(mem.get(frag.hash).protection, 0.5)
        keep, _ = plan_rebirth(mem)
        self.assertIn(frag.hash, {f.hash for f in keep})

        # Second decay: 0.5 -> 0.25, below threshold.
        mem.decay_protection(0.5)
        self.assertAlmostEqual(mem.get(frag.hash).protection, 0.25)
        self.assertNotIn(frag.hash, mem.protected_hashes(0.5))

    def test_zero_grant_disables_protection(self):
        mem = SymbolicMemory()
        frag = mem.add("quartz lantern flickers beside the frozen harbor")
        self.assertEqual(mem.grant_protection([frag.hash], 0.0), [])
        self.assertEqual(frag.protection, 0.0)
        self.assertEqual(mem.protected_hashes(0.5), [])

    def test_protection_serialization_roundtrip(self):
        mem = SymbolicMemory()
        frag = mem.add("quartz lantern flickers beside the frozen harbor")
        plain = mem.add("velvet compass points toward unmapped orchards")
        mem.grant_protection([frag.hash], 1.0)
        data = mem.to_json()
        by_hash = {f["hash"]: f for f in data["fragments"]}
        self.assertEqual(by_hash[frag.hash]["protection"], 1.0)
        # Unprotected fragments serialize exactly as pre-v0.8.
        self.assertNotIn("protection", by_hash[plain.hash])
        restored = SymbolicMemory.from_json(data)
        self.assertEqual(restored.get(frag.hash).protection, 1.0)
        self.assertEqual(restored.get(plain.hash).protection, 0.0)


class TestProportionalRelief(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.ledger = Ledger(os.path.join(self.tmp.name, "ledger.jsonl"))

    def tearDown(self):
        self.tmp.cleanup()

    def test_heavy_fragment_cut_deeper_than_light(self):
        # Both fragments survive the heredity prune only if the pool
        # is within quota; use a sole-survivor construction instead:
        # two fragments, keep_n=1 keeps the rarer (count 4); relief
        # then scales it. For the proportional comparison, drive
        # relief on a memory whose prune keeps both (canons exempt
        # trick not needed: protect both so both survive prune).
        mem = collapsed_memory([
            ("alpha bravo charlie delta", 20),
            ("echo foxtrot golf hotel", 4),
        ])
        for frag in mem.fragments():
            mem.grant_protection([frag.hash], 1.0)
        state = compute(mem.pattern_counts())
        self.assertTrue(state.collapsed)
        summary = execute_rebirth(mem, self.ledger, state, threshold=15.0)
        post = compute(mem.pattern_counts())
        self.assertFalse(post.collapsed)
        heavy = next(f for f in mem.fragments() if f.text.startswith("alpha"))
        light = next(f for f in mem.fragments() if f.text.startswith("echo"))
        heavy_ratio = heavy.count / 20
        light_ratio = light.count / 4
        # Proportional: the heavy contributor's count falls by a
        # larger fraction than the light one's.
        self.assertLess(heavy_ratio, light_ratio)
        self.assertGreaterEqual(summary["relief_passes"], 1)
        events = [e["event"] for e in self.ledger.entries()]
        self.assertIn("proportional_relief", events)

    def test_protected_exempt_from_relief_drop_until_last_resort(self):
        # Both fragments alone bust T even at count floor 1, so
        # relief must drop. The unprotected one drops first; the
        # protected one drops only as a ledgered last resort.
        mem = collapsed_memory([
            ("alpha bravo charlie delta echo foxtrot golf hotel", 3),
            ("india juliet kilo lima mike november oscar papa", 3),
        ])
        protected = next(f for f in mem.fragments() if f.text.startswith("alpha"))
        mem.grant_protection([protected.hash], 1.0)
        state = compute(mem.pattern_counts())
        self.assertTrue(state.collapsed)
        summary = execute_rebirth(mem, self.ledger, state, threshold=15.0)
        drops = [e["data"] for e in self.ledger.entries()
                 if e["event"] == "relief_drop"]
        self.assertTrue(drops)
        # First relief drop is never the protected fragment.
        self.assertNotEqual(drops[0]["hash"], protected.hash)
        self.assertFalse(drops[0]["protected_override"])
        # If the protected fragment was dropped at all, it was an
        # explicit last-resort override.
        for d in drops:
            if d["hash"] == protected.hash:
                self.assertTrue(d["protected_override"])
        post = compute(mem.pattern_counts())
        self.assertFalse(post.collapsed)

    def test_relief_terminates_stable_on_sole_heavy_fragment(self):
        mem = collapsed_memory([(COMMON, 7)])
        state = compute(mem.pattern_counts())
        summary = execute_rebirth(mem, self.ledger, state, threshold=15.0)
        post = compute(mem.pattern_counts())
        self.assertFalse(post.collapsed)
        self.assertEqual(len(summary["relief_dropped"]), 1)


class TestActrRetention(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.ledger = Ledger(os.path.join(self.tmp.name, "ledger.jsonl"))
        self.mem = SymbolicMemory(pattern_mode="bigram")

    def tearDown(self):
        self.tmp.cleanup()

    def _ingest(self, text):
        self.ledger.append("input", {"kind": "test", "text": text})
        return self.mem.add(text)

    def test_retrieval_practice_counts_as_occurrence(self):
        frag = self._ingest("the workshop lathe needs a new belt")
        self._ingest("the harbor lighthouse flashes twice each night")
        times_before = actr.occurrence_times(self.ledger)
        self.assertEqual(len(times_before[frag.hash]), 1)
        hits = actr.retrieve(self.mem, self.ledger,
                             ["workshop", "lathe", "belt"])
        self.assertTrue(hits)
        self.ledger.append("retrieval", {
            "cues": ["workshop", "lathe", "belt"],
            "hits": [{"hash": f.hash, "activation": round(a, 4)}
                     for f, a in hits],
        })
        times_after = actr.occurrence_times(self.ledger)
        self.assertEqual(len(times_after[frag.hash]), 2)
        now = self.ledger.head()["seq"]
        self.assertGreater(
            actr.base_level(times_after[frag.hash], now),
            actr.base_level(times_before[frag.hash], now))

    def test_fan_effect_specific_cue_spreads_stronger(self):
        target = self._ingest("the workshop lathe needs a new belt")
        for text in [
            "the harbor lighthouse flashes twice each night",
            "the ferry crosses the river at dawn",
            "the orchard gate locks with a brass key",
            "the museum archive stores letters from the war",
        ]:
            self._ingest(text)
        cues = ["lathe", "the"]
        fans = actr.cue_fans(self.mem, cues)
        self.assertEqual(fans["lathe"], 1)
        self.assertGreater(fans["the"], 1)
        s_specific = actr.spreading(target, ["lathe"], fans)
        s_generic = actr.spreading(target, ["the"], fans)
        self.assertGreater(s_specific, s_generic)

    def test_partial_matching_penalty_prefers_matching_chunk(self):
        target = self._ingest("the workshop lathe needs a new belt")
        generic = self._ingest("the deploy window opens on friday morning")
        # Generic chunk is rehearsed heavily: base level favors it.
        for _ in range(10):
            self._ingest("the deploy window opens on friday morning")
        hits = actr.retrieve(self.mem, self.ledger,
                             ["workshop", "lathe", "new", "belt"])
        self.assertTrue(hits)
        self.assertEqual(hits[0][0].hash, target.hash)
        # Without the penalty the generic chunk's spreading is
        # non-negative noise; with it, unmatched cues cost.
        fans = actr.cue_fans(self.mem, ["workshop", "lathe", "new", "belt"])
        self.assertLess(
            actr.spreading(generic, ["workshop", "lathe", "new", "belt"], fans),
            actr.spreading(target, ["workshop", "lathe", "new", "belt"], fans))


class TestRetentionIntegration(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()

    def tearDown(self):
        self.tmp.cleanup()

    def test_pulse_retrieval_grants_protection_ledgered(self):
        mind = RhiMynd(os.path.join(self.tmp.name, "ledger.jsonl"))
        mind.ingest("the workshop lathe needs a new belt")
        frag = next(f for f in mind.memory.fragments()
                    if "lathe" in f.text)
        self.assertGreaterEqual(
            frag.protection, mind.retention_protection_threshold)
        events = [e for e in mind.ledger.entries()
                  if e["event"] == "protection_granted"]
        self.assertTrue(events)
        self.assertIn(frag.hash, events[-1]["data"]["hashes"])

    def test_determinism_with_protection_active(self):
        texts = [
            "the deploy window opens on friday morning",
            "the harbor lighthouse flashes twice each night",
            "grandma keeps the recipe book in the blue drawer",
            "the orchard gate locks with a brass key",
            "winter wheat grows best in the north field",
        ] * 4
        runs = []
        for name in ("a", "b"):
            mind = RhiMynd(os.path.join(self.tmp.name, f"{name}.jsonl"))
            for text in texts:
                mind.ingest(text)
            sequence = [
                (e["event"], e["data"]) for e in mind.ledger.entries()
                if e["event"] not in ("session_start",)
            ]
            runs.append((sequence, mind.memory.to_json()))
        self.assertEqual(runs[0][0], runs[1][0])
        self.assertEqual(runs[0][1], runs[1][1])


class TestContinuousProtectionDecay(unittest.TestCase):
    """v1.4.0: protection(t) = grant * exp(-lambda * t), fractional
    contribution to prune selection and relief."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.ledger = Ledger(os.path.join(self.tmp.name, "ledger.jsonl"))

    def tearDown(self):
        self.tmp.cleanup()

    def test_lambda_ln2_reproduces_old_integer_cycle_values(self):
        import math

        mem = SymbolicMemory()
        frag = mem.add("quartz lantern flickers beside the frozen harbor")
        mem.grant_protection([frag.hash], 1.0)
        for expected in (0.5, 0.25, 0.125):
            mem.decay_protection_lambda(math.log(2.0))
            self.assertAlmostEqual(frag.protection, expected)
        self.assertEqual(frag.protection_age_cycles, 3)

    def test_arbitrary_lambda_follows_exponential(self):
        import math

        mem = SymbolicMemory()
        frag = mem.add("quartz lantern flickers beside the frozen harbor")
        mem.grant_protection([frag.hash], 1.0)
        mem.decay_protection_lambda(0.3)
        mem.decay_protection_lambda(0.3)
        self.assertAlmostEqual(frag.protection, math.exp(-0.6))

    def test_regrant_refreshes_decay_clock(self):
        import math

        mem = SymbolicMemory()
        frag = mem.add("quartz lantern flickers beside the frozen harbor")
        mem.grant_protection([frag.hash], 1.0)
        mem.decay_protection_lambda(math.log(2.0))
        self.assertAlmostEqual(frag.protection, 0.5)
        # Retrieval at the same grant value refreshes age to 0.
        mem.grant_protection([frag.hash], 1.0)
        self.assertEqual(frag.protection_age_cycles, 0)
        self.assertAlmostEqual(frag.protection, 1.0)

    def test_protection_fraction_mapping(self):
        from rhi_mynd.rebirth import protection_fraction

        mem = SymbolicMemory()
        frag = mem.add("quartz lantern flickers beside the frozen harbor")
        self.assertEqual(protection_fraction(frag, 0.5), 0.0)
        # Band mapping: half-threshold is spent, threshold is full.
        frag.protection = 0.25
        self.assertEqual(protection_fraction(frag, 0.5), 0.0)
        frag.protection = 0.375
        self.assertAlmostEqual(protection_fraction(frag, 0.5), 0.5)
        frag.protection = 0.5
        self.assertEqual(protection_fraction(frag, 0.5), 1.0)
        frag.protection = 2.0
        self.assertEqual(protection_fraction(frag, 0.5), 1.0)
        # Canon-eligible stays full regardless of retrieval value.
        frag.protection = 0.0
        frag.tier = "canon_eligible"
        self.assertEqual(protection_fraction(frag, 0.5), 1.0)

    def test_fractional_protection_boosts_selection_priority(self):
        # Two count-1 fragments with identical rarity except
        # first_seen; the later one would lose by rarity alone.
        # Fractional protection (0.25 vs threshold 0.5 -> p=0.5)
        # must move it ahead of an unprotected count-1 fragment.
        mem = SymbolicMemory()
        for i in range(8):
            mem.add(f"filler fragment number {i} holds distinct tokens {i}")
        plain = mem.add("cedar violin echoes through empty cathedrals")
        faded = mem.add("marble staircase winds toward quiet observatories")
        faded.protection = 0.375  # mid-band: p = 0.5 at threshold 0.5
        faded.protection_grant_value = 1.0
        faded.protection_age_cycles = 2
        keep, drop = plan_rebirth(mem)
        keep_texts = {f.text for f in keep}
        self.assertIn(faded.text, keep_texts)
        self.assertNotIn(plain.text, keep_texts)

    def test_fractional_quota_matches_binary_at_endpoints(self):
        # All p in {0,1}: quota = full + max(1, round(0.2*U)).
        mem = SymbolicMemory()
        frags = [mem.add(f"distinct fragment {i} with unique words {i}")
                 for i in range(10)]
        mem.grant_protection([frags[0].hash], 1.0)
        keep, drop = plan_rebirth(mem)
        self.assertEqual(len(keep), 1 + max(1, round(0.2 * 9)))
        self.assertIn(frags[0].hash, {f.hash for f in keep})

    def test_fractional_relief_drop_discounts_protection(self):
        # Relief must drop the unprotected heavy fragment before a
        # half-protected one of equal load, and the ledger records
        # the victim's protection fraction.
        mem = collapsed_memory([
            ("alpha bravo charlie delta echo foxtrot golf hotel", 3),
            ("india juliet kilo lima mike november oscar papa", 3),
        ])
        faded = next(f for f in mem.fragments() if f.text.startswith("alpha"))
        faded.protection = 0.375  # mid-band: p = 0.5 at threshold 0.5
        faded.protection_grant_value = 1.0
        faded.protection_age_cycles = 2
        state = compute(mem.pattern_counts())
        self.assertTrue(state.collapsed)
        # Drive relief directly: prune would (correctly) keep only
        # the faded fragment, so relief-drop discounting is
        # exercised at the relief layer itself.
        from rhi_mynd.rebirth import _proportional_relief

        _proportional_relief(mem, self.ledger, 15.0, False, 0.5, 8, 0.5)
        drops = [e["data"] for e in self.ledger.entries()
                 if e["event"] == "relief_drop"]
        self.assertTrue(drops)
        self.assertNotEqual(drops[0]["hash"], faded.hash)
        self.assertIn("protection_fraction", drops[0])
        post = compute(mem.pattern_counts())
        self.assertFalse(post.collapsed)

    def test_age_and_grant_serialization_roundtrip(self):
        mem = SymbolicMemory()
        frag = mem.add("quartz lantern flickers beside the frozen harbor")
        mem.grant_protection([frag.hash], 1.0)
        mem.decay_protection_lambda(0.6931471805599453)
        data = mem.to_json()
        restored = SymbolicMemory.from_json(data)
        got = restored.get(frag.hash)
        self.assertAlmostEqual(got.protection, 0.5)
        self.assertEqual(got.protection_age_cycles, 1)
        self.assertAlmostEqual(got.protection_grant_value, 1.0)

    def test_legacy_decay_config_maps_to_lambda(self):
        import math

        mind = RhiMynd(os.path.join(self.tmp.name, "legacy.jsonl"),
                       retention_protection_decay=0.8)
        self.assertAlmostEqual(mind.retention_protection_lambda,
                               -math.log(0.8))
        self.assertAlmostEqual(mind.retention_protection_decay, 0.8)
        mind2 = RhiMynd(os.path.join(self.tmp.name, "lambda.jsonl"),
                        retention_protection_lambda=0.3)
        self.assertAlmostEqual(mind2.retention_protection_lambda, 0.3)
        self.assertAlmostEqual(mind2.retention_protection_decay,
                               math.exp(-0.3))


if __name__ == "__main__":
    unittest.main()
