"""v0.8.1 hardening Fixes 1 + 2a (docs/V081_BUILD_SPEC.md).

Fix 1a: canon dedup at ratification — a near-duplicate candidate
merges into the existing canon instead of becoming a second canon.
Fix 1b: used-survival requirement — passive rarity survival alone
no longer canonizes; a survival in a used cycle (retrieval hit or
re-occurrence) does.
Fix 2a: claim grace window — uncorroborated claims hold a
protection floor for a bounded number of rebirths; expiry is
ledgered and normal retention resumes; contested claims get no
grace.

Each fix also has a disabling config value for A/B measurement
(claim_grace_rebirths=0, canon_dedup_threshold>1.0,
canon_min_used_survivals=0); those paths are tested too.
"""

import os
import tempfile
import unittest

from rhi_mynd.ledger import Ledger
from rhi_mynd.memory import SymbolicMemory, content_hash
from rhi_mynd.oct1 import compute
from rhi_mynd.rebirth import execute_rebirth
from rhi_mynd.research import shingle_overlap

COMMON = "the system holds the pattern and the pattern holds the system"
CANON_A = "the harbor light guides ships through winter storms safely"
NEAR_DUP = "the harbor light guides ships through winter storms"
DISTINCT = "quantum orchards bloom beneath copper moons"
PASSIVE = "silent abacus counts falling maple seeds"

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


class V081TestCase(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.ledger = Ledger(os.path.join(self.tmp.name, "ledger.jsonl"))
        self.mem = SymbolicMemory()
        self._filler_i = 0

    def tearDown(self):
        self.tmp.cleanup()

    def _events(self, name):
        return [e for e in self.ledger.entries() if e["event"] == name]

    def _frag(self, text):
        return self.mem.get(content_hash(text))

    def _round(self, used_texts=(), **rebirth_kwargs):
        """One selection rebirth: fresh fillers + collapse driver,
        retrieval use (protection grant, which also marks use) for
        used_texts, then execute_rebirth."""
        for _ in range(8):
            self.mem.add(FILLERS[self._filler_i % len(FILLERS)])
            self._filler_i += 1
        for _ in range(6):
            self.mem.add(COMMON)
        if used_texts:
            self.mem.grant_protection(
                [f.hash for f in self.mem.fragments() if f.text in used_texts],
                1.0)
        state = compute(self.mem.pattern_counts())
        return execute_rebirth(
            self.mem, self.ledger, state, threshold=15.0, **rebirth_kwargs)

    def _canonize(self, text, rounds=3, **rebirth_kwargs):
        self.mem.add(text)
        for _ in range(rounds):
            self._round(used_texts={text}, **rebirth_kwargs)
        frag = self._frag(text)
        self.assertIsNotNone(frag)
        self.assertTrue(frag.canon, f"expected canon: {text}")
        return frag

    def _make_claim(self, text, contested=False):
        frag = self.mem.add(text, kind="research_claim")
        frag.tier = "claim"
        frag.contested = contested
        frag.provenance = {
            "url": "https://claims.example/page",
            "domain": "claims.example",
            "fetched_at": "2026-12-02T00:00:00+00:00",
            "fetched_seq": 0,
            "sha256": "0" * 64,
            "source_tier": "web",
        }
        # Prune-bait under the rarity key: only grace/promotion
        # protection can save this fragment.
        frag.count = 50
        frag.strength = 0.01
        return frag


class TestCanonDedup(V081TestCase):
    def test_near_duplicate_merges_instead_of_second_canon(self):
        canon = self._canonize(CANON_A)
        self.assertGreaterEqual(
            shingle_overlap(canon.tokens, self.mem.add(NEAR_DUP).tokens), 0.5)
        for _ in range(3):
            self._round(used_texts={NEAR_DUP})
        cand = self._frag(NEAR_DUP)
        self.assertIsNotNone(cand)  # stays in memory, not deleted
        self.assertFalse(cand.canon)
        self.assertEqual(cand.merged_into, canon.hash)
        self.assertEqual(cand.tier, "memory")  # tier unchanged
        merged = self._events("canon_merged")
        self.assertEqual(len(merged), 1)
        self.assertEqual(merged[0]["data"]["candidate_hash"], cand.hash)
        self.assertEqual(merged[0]["data"]["canon_hash"], canon.hash)
        self.assertGreaterEqual(merged[0]["data"]["overlap"], 0.5)
        # Exactly one canon exists; the merge re-corroborated it.
        self.assertEqual(
            [f.hash for f in self.mem.fragments() if f.canon], [canon.hash])
        self.assertTrue(any(
            c.get("via") == "canon_merge" and c.get("candidate_hash") == cand.hash
            for c in canon.corroborated_by))
        # No second canon_ratified for the candidate, and further
        # rounds do not re-merge (verdict is permanent).
        self._round(used_texts={NEAR_DUP})
        self.assertEqual(len(self._events("canon_merged")), 1)
        self.assertEqual(
            [e for e in self._events("canon_ratified")
             if e["data"]["hash"] == cand.hash], [])

    def test_merge_clears_staleness_and_refreshes_provenance(self):
        canon = self._canonize(CANON_A)
        canon.provenance = {
            "url": "https://claims.example/old",
            "domain": "claims.example",
            "fetched_at": "2026-01-01T00:00:00+00:00",
            "fetched_seq": 1,
            "sha256": "0" * 64,
            "source_tier": "web",
        }
        canon.stale = True
        self.mem.add(NEAR_DUP)
        for _ in range(3):
            self._round(used_texts={NEAR_DUP})
        merged = self._events("canon_merged")
        self.assertEqual(len(merged), 1)
        self.assertTrue(merged[0]["data"]["cleared_stale"])
        self.assertFalse(canon.stale)
        # Provenance clock refreshed from the merge ledger entry.
        self.assertEqual(canon.provenance["fetched_seq"], merged[0]["seq"])
        self.assertEqual(canon.provenance["fetched_at"], merged[0]["ts"])
        self.assertTrue(
            canon.provenance["last_corroborated_by"].startswith("canon_merge:"))

    def test_distinct_candidate_canonizes_normally(self):
        self._canonize(CANON_A)
        distinct = self._canonize(DISTINCT)
        self.assertIsNone(distinct.merged_into)
        self.assertEqual(self._events("canon_merged"), [])
        self.assertEqual(
            len([f for f in self.mem.fragments() if f.canon]), 2)

    def test_dedup_disabled_by_threshold_above_one(self):
        self._canonize(CANON_A, canon_dedup_threshold=1.1)
        cand = self._canonize(NEAR_DUP, canon_dedup_threshold=1.1)
        self.assertTrue(cand.canon)
        self.assertEqual(self._events("canon_merged"), [])


class TestUsedSurvival(V081TestCase):
    def test_passive_survivals_do_not_canonize_used_survival_does(self):
        self.mem.add(PASSIVE)
        for _ in range(4):
            self._round()
        frag = self._frag(PASSIVE)
        self.assertIsNotNone(frag)
        self.assertGreaterEqual(frag.rebirths_survived, 3)
        self.assertEqual(frag.used_survivals, 0)
        self.assertFalse(frag.canon)
        self.assertEqual(
            [e for e in self._events("canon_ratified")
             if e["data"]["hash"] == frag.hash], [])
        # One used cycle supplies the missing evidence.
        self._round(used_texts={PASSIVE})
        self.assertTrue(frag.canon)
        self.assertGreaterEqual(frag.used_survivals, 1)
        ratified = [e for e in self._events("canon_ratified")
                    if e["data"]["hash"] == frag.hash]
        self.assertEqual(len(ratified), 1)
        self.assertEqual(ratified[0]["data"]["basis"], "used_survival")
        self.assertGreaterEqual(ratified[0]["data"]["used_survivals"], 1)

    def test_reoccurrence_counts_as_use(self):
        frag = self.mem.add(PASSIVE)
        for _ in range(3):
            # Re-ingesting the same content is use (echo path),
            # no explicit mark_used needed. Fillers are heavier
            # (count 5) so the re-occurring fragment (count 2-4)
            # stays rarest and survives selection on merit.
            self.mem.add(PASSIVE)
            self.assertTrue(frag.used_this_cycle)
            for _ in range(8):
                text = FILLERS[self._filler_i % len(FILLERS)]
                self._filler_i += 1
                for _ in range(5):
                    self.mem.add(text)
            for _ in range(6):
                self.mem.add(COMMON)
            state = compute(self.mem.pattern_counts())
            execute_rebirth(self.mem, self.ledger, state, threshold=15.0)
        self.assertTrue(frag.canon)
        self.assertGreaterEqual(frag.used_survivals, 1)

    def test_min_used_zero_restores_passive_canonization(self):
        self.mem.add(PASSIVE)
        for _ in range(3):
            self._round(canon_min_used_survivals=0)
        frag = self._frag(PASSIVE)
        self.assertTrue(frag.canon)
        ratified = [e for e in self._events("canon_ratified")
                    if e["data"]["hash"] == frag.hash]
        self.assertEqual(ratified[0]["data"]["basis"], "survivals_only")


class TestClaimGrace(V081TestCase):
    def test_claim_survives_prune_bait_then_promotes_to_canon(self):
        claim = self._make_claim("basalt cliffs rise above the northern shore")
        for _ in range(3):
            self._round()
            self.assertIsNotNone(self._frag(claim.text))
        self.assertEqual(
            [e["data"]["hash"] for e in self._events("claim_grace_started")],
            [claim.hash])
        planned = self._events("rebirth_planned")
        self.assertTrue(all(
            claim.hash in e["data"]["grace_kept"] for e in planned))
        self.assertFalse(claim.canon)  # grace never canonizes
        # Corroboration arrives (research sets the tier; simulated
        # here): the trust ladder's final step stays climbable,
        # with corroboration as the ratification basis.
        claim.tier = "canon_eligible"
        self._round()
        self.assertTrue(claim.canon)
        ratified = [e for e in self._events("canon_ratified")
                    if e["data"]["hash"] == claim.hash]
        self.assertEqual(len(ratified), 1)
        self.assertEqual(ratified[0]["data"]["basis"], "corroboration")
        self.assertEqual(
            ratified[0]["data"]["provenance"]["url"],
            "https://claims.example/page")

    def test_grace_expiry_ledgers_and_retention_resumes(self):
        claim = self._make_claim("granite shelves jut from the eastern ridge")
        self._round(claim_grace_rebirths=2)
        self.assertIsNotNone(self._frag(claim.text))
        self._round(claim_grace_rebirths=2)
        self.assertIsNotNone(self._frag(claim.text))
        expired = self._events("claim_grace_expired")
        self.assertEqual(len(expired), 1)
        self.assertEqual(expired[0]["data"]["hash"], claim.hash)
        self.assertEqual(expired[0]["data"]["reason"], "window_elapsed")
        self.assertEqual(claim.grace_rebirths_left, 0)
        # Window over: prune-bait retention applies again.
        summary = self._round(claim_grace_rebirths=2)
        self.assertIn(claim.hash, summary["dropped"])
        self.assertTrue(self._frag(claim.text).archived)

    def test_contested_claim_gets_no_grace(self):
        claim = self._make_claim(
            "the harbor is not safe in winter storms", contested=True)
        summary = self._round()
        self.assertEqual(self._events("claim_grace_started"), [])
        self.assertIn(claim.hash, summary["dropped"])
        self.assertTrue(self._frag(claim.text).archived)

    def test_contested_mid_window_revokes_grace(self):
        claim = self._make_claim("copper veins thread the southern hills")
        self._round()
        self.assertIsNotNone(self._frag(claim.text))
        self.assertGreater(claim.grace_rebirths_left, 0)
        claim.contested = True
        summary = self._round()
        expired = self._events("claim_grace_expired")
        self.assertEqual(len(expired), 1)
        self.assertEqual(expired[0]["data"]["reason"], "contested")
        self.assertIn(claim.hash, summary["dropped"])
        self.assertTrue(self._frag(claim.text).archived)

    def test_grace_disabled_by_zero(self):
        claim = self._make_claim("amber deposits line the western creek")
        summary = self._round(claim_grace_rebirths=0)
        self.assertEqual(self._events("claim_grace_started"), [])
        self.assertIn(claim.hash, summary["dropped"])
        self.assertTrue(self._frag(claim.text).archived)


class TestPersistence(V081TestCase):
    def test_new_fields_round_trip_and_defaults_omit(self):
        frag = self.mem.add(PASSIVE)
        data = frag.to_json()
        for key in ("used_survivals", "used_this_cycle",
                    "merged_into", "grace_rebirths_left"):
            self.assertNotIn(key, data)
        frag.used_survivals = 2
        frag.used_this_cycle = True
        frag.merged_into = "a" * 64
        frag.grace_rebirths_left = 3
        restored = SymbolicMemory.from_json(self.mem.to_json())
        got = restored.get(frag.hash)
        self.assertEqual(got.used_survivals, 2)
        self.assertTrue(got.used_this_cycle)
        self.assertEqual(got.merged_into, "a" * 64)
        self.assertEqual(got.grace_rebirths_left, 3)


if __name__ == "__main__":
    unittest.main()
