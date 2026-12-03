"""Canon precision labeling prep tests (v1.5.0).

Gates: corpus frozen (manifest hash matches), generator
reproducible (two reduced-horizon builds hash identically;
the frozen corpus used the full horizon), scoring verified on
synthetic labels with hand-computed kappa and precision, the
stand-in labeler behaves as documented, dry run proves the
pipeline without claiming precision.
"""

from __future__ import annotations

import json
import os
import unittest
from unittest import mock

from benchmarks.corpora import canon_precision as cp


class CorpusFrozenTests(unittest.TestCase):
    def test_manifest_hash_matches_frozen_canons(self):
        canons = cp.load_canons()
        with open(os.path.join(cp.CORPUS_DIR, "manifest.json"),
                  encoding="utf-8") as fh:
            manifest = json.load(fh)
        self.assertEqual(manifest["corpus_sha256"],
                         cp.corpus_sha256(canons))
        self.assertEqual(manifest["canon_count"], len(canons))
        self.assertGreaterEqual(len(canons), 30)

    def test_every_canon_labelable(self):
        for canon in cp.load_canons():
            self.assertTrue(canon["evidence"], canon["canon_id"])
            self.assertTrue(canon["regimes"], canon["canon_id"])
            self.assertIsInstance(canon["provenance"], dict)
            self.assertIn("used_survivals", canon)

    def test_web_derived_canons_present(self):
        web = [c for c in cp.load_canons()
               if c["provenance"].get("url")]
        self.assertGreaterEqual(len(web), 5)
        for canon in web:
            self.assertTrue(
                any(e["source"].startswith("http")
                    for e in canon["evidence"]))

    def test_labeler_packet_complete(self):
        packet_dir = os.path.join(cp.CORPUS_DIR, "labeler_packet")
        with open(os.path.join(packet_dir, "canons_for_labelers.json"),
                  encoding="utf-8") as fh:
            packet = json.load(fh)
        self.assertEqual(len(packet), len(cp.load_canons()))
        with open(os.path.join(packet_dir, "response_template.csv"),
                  encoding="utf-8") as fh:
            rows = fh.read().strip().splitlines()
        self.assertEqual(len(rows), len(packet) + 1)

    def test_generator_reproducible(self):
        # Full-horizon generation takes minutes; reproducibility
        # of the generator is proven on a reduced horizon (two
        # independent builds, identical hashes). The frozen
        # corpus itself is integrity-checked above.
        with mock.patch("benchmarks.provisional_long_horizon.BLOCKS",
                        12):
            first = cp.build_corpus()
            second = cp.build_corpus()
        self.assertEqual(cp.corpus_sha256(first),
                         cp.corpus_sha256(second))
        self.assertGreater(len(first), 0)


class ScoringTests(unittest.TestCase):
    def test_precision_math(self):
        labels = {"C-1": "correct", "C-2": "correct",
                  "C-3": "correct", "C-4": "incorrect",
                  "C-5": "unverifiable"}
        canons = [{"canon_id": cid, "hash": cid,
                   "regimes": ["test"], "text": cid,
                   "evidence": [{"source": "t", "text": cid}]}
                  for cid in labels]
        result = cp.score_labels(
            canons, labels, labels)["precision_labeler_a"]
        self.assertEqual(result["precision"], 0.75)
        self.assertEqual(result["unverifiable"], 1)

    def test_kappa_known_value(self):
        # Hand-computed: observed 0.8, expected 0.4,
        # kappa = 0.4/0.6 = 0.6667.
        a = {f"C-{i}": v for i, v in enumerate(
            ["correct"] * 6 + ["incorrect"] * 2
            + ["unverifiable"] * 2)}
        b = {f"C-{i}": v for i, v in enumerate(
            ["correct"] * 5 + ["incorrect"] + ["incorrect"]
            + ["unverifiable"] + ["unverifiable"] * 2)}
        result = cp.cohens_kappa(a, b)
        self.assertEqual(result["observed_agreement"], 0.8)
        self.assertEqual(result["expected_agreement"], 0.4)
        self.assertEqual(result["kappa"], 0.6667)

    def test_score_labels_adjudication_list(self):
        canons = cp.load_canons()[:4]
        a = {c["canon_id"]: "correct" for c in canons}
        b = dict(a)
        b[canons[0]["canon_id"]] = "incorrect"
        report = cp.score_labels(canons, a, b)
        self.assertEqual(
            [x["canon_id"] for x in report["adjudication_list"]],
            [canons[0]["canon_id"]])
        self.assertEqual(report["consensus_canons"], 3)
        self.assertEqual(report["precision_consensus"]["precision"],
                         1.0)

    def test_score_labels_rejects_unknown_label(self):
        canons = cp.load_canons()[:1]
        with self.assertRaises(ValueError):
            cp.score_labels(canons,
                            {canons[0]["canon_id"]: "probably"},
                            {canons[0]["canon_id"]: "correct"})


class StandinTests(unittest.TestCase):
    def _canon(self, text, evidence_text):
        return {"canon_id": "C-000", "text": text,
                "evidence": [{"source": "fixture",
                              "text": evidence_text}]}

    def test_contained_is_correct(self):
        canon = self._canon("the harbor lighthouse flashes twice",
                            "notes: the harbor lighthouse flashes "
                            "twice each night")
        self.assertEqual(cp.standin_labeler(canon), "correct")

    def test_number_mismatch_is_incorrect(self):
        canon = self._canon("the harbor lighthouse flashes 12 times",
                            "the harbor lighthouse flashes 3 times "
                            "each night")
        self.assertEqual(cp.standin_labeler(canon), "incorrect")

    def test_uncontained_is_unverifiable(self):
        canon = self._canon("zebra quantum waffle syndrome",
                            "completely different material here")
        self.assertEqual(cp.standin_labeler(canon), "unverifiable")

    def test_dry_run_is_pipeline_proof(self):
        report = cp.dry_run(cp.load_canons())
        limits = " ".join(
            report["dry_run"]["honest_limits"]).lower()
        self.assertIn("pipeline proof", limits)
        self.assertIn("not a canon precision measurement", limits)
        self.assertEqual(len(report["canons"]),
                         len(cp.load_canons()))


if __name__ == "__main__":
    unittest.main()
