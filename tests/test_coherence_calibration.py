"""Coherence P6 calibration prep tests (v1.5.0).

Gates: corpus frozen (manifest hash stable, regeneration
reproduces it), labeler packet carries no construction labels,
scoring script reproduces a hand-computed kappa, band fitting
separates a synthetic consensus, dry run proves the pipeline
without claiming calibration.
"""

from __future__ import annotations

import json
import os
import unittest

from benchmarks.corpora import coherence_calibration as cc


class CorpusFrozenTests(unittest.TestCase):
    def test_manifest_hash_matches_frozen_pairs(self):
        pairs = cc.load_pairs()
        with open(os.path.join(cc.CORPUS_DIR, "manifest.json"),
                  encoding="utf-8") as fh:
            manifest = json.load(fh)
        self.assertEqual(manifest["pairs_sha256"],
                         cc.pairs_sha256(pairs))
        self.assertEqual(manifest["pair_count"], len(pairs))
        self.assertGreaterEqual(len(pairs), 200)

    def test_regeneration_reproduces_frozen_corpus(self):
        regenerated = cc.generate_pairs()
        self.assertEqual(cc.pairs_sha256(regenerated),
                         cc.pairs_sha256(cc.load_pairs()))

    def test_all_kinds_present(self):
        kinds = {p["kind"] for p in cc.load_pairs()}
        self.assertEqual(kinds, set(cc.KINDS))

    def test_labeler_packet_has_no_labels_or_kinds(self):
        with open(os.path.join(cc.CORPUS_DIR, "labeler_packet",
                               "pairs_for_labelers.json"),
                  encoding="utf-8") as fh:
            packet = json.load(fh)
        self.assertEqual(len(packet), len(cc.load_pairs()))
        for pair in packet:
            self.assertEqual(set(pair), {"pair_id", "a", "b"})
            for side in (pair["a"], pair["b"]):
                self.assertNotIn("patterns", side)
                self.assertNotIn("label", side)
        blob = json.dumps(packet)
        for kind in cc.KINDS:
            self.assertNotIn(kind, blob)

    def test_construction_labels_separate_and_complete(self):
        with open(os.path.join(cc.CORPUS_DIR,
                               "construction_labels.json"),
                  encoding="utf-8") as fh:
            stored = json.load(fh)
        self.assertIn("not ground truth", stored["note"])
        self.assertEqual(stored["labels"],
                         cc.construction_labels(cc.load_pairs()))


class ScoringTests(unittest.TestCase):
    def test_kappa_known_value(self):
        # Hand-computed: observed 0.8, expected 0.35,
        # kappa = 0.45/0.65 = 0.6923.
        a = {f"P-{i}": v for i, v in enumerate(
            ["agree"] * 5 + ["partial"] * 3 + ["disagree"] * 2)}
        b = {f"P-{i}": v for i, v in enumerate(
            ["agree"] * 4 + ["partial"] + ["partial"] * 2
            + ["disagree"] + ["disagree"] * 2)}
        result = cc.cohens_kappa(a, b)
        self.assertEqual(result["kappa"], 0.6923)
        self.assertEqual(result["observed_agreement"], 0.8)
        self.assertEqual(result["expected_agreement"], 0.35)
        self.assertEqual(result["n"], 10)

    def test_kappa_perfect_agreement(self):
        labels = {"P-1": "agree", "P-2": "partial",
                  "P-3": "disagree"}
        self.assertEqual(cc.cohens_kappa(labels, labels)["kappa"],
                         1.0)

    def test_kappa_rejects_unknown_label(self):
        with self.assertRaises(ValueError):
            cc.cohens_kappa({"P-1": "maybe"}, {"P-1": "agree"})

    def test_fit_bands_separates_synthetic_consensus(self):
        deltas = {"a1": 0.95, "a2": 0.9, "p1": 0.55, "p2": 0.5,
                  "d1": 0.2, "d2": 0.1}
        consensus = {"a1": "agree", "a2": "agree",
                     "p1": "partial", "p2": "partial",
                     "d1": "disagree", "d2": "disagree"}
        fitted = cc.fit_bands(deltas, consensus)
        self.assertEqual(fitted["accuracy"], 1.0)
        self.assertGreater(fitted["allow_floor"], 0.55)
        self.assertLessEqual(fitted["allow_floor"], 0.9)
        self.assertGreater(fitted["amber_floor"], 0.2)
        self.assertLessEqual(fitted["amber_floor"], 0.5)

    def test_score_labels_publishes_all_pairs(self):
        pairs = cc.load_pairs()[:6]
        labels = cc.construction_labels(pairs)
        report = cc.score_labels(pairs, labels, labels)
        self.assertTrue(report["publish_all_pairs"])
        self.assertEqual(len(report["pairs"]), 6)
        self.assertEqual(report["kappa"]["kappa"], 1.0)
        for row in report["pairs"]:
            self.assertIn("fitted_band", row)
            self.assertIn("declared_band", row)


class DryRunTests(unittest.TestCase):
    def test_dry_run_is_pipeline_proof_not_calibration(self):
        report = cc.dry_run(cc.load_pairs())
        self.assertIn("kappa", report)
        self.assertIn("fitted_bands", report)
        limits = " ".join(report["dry_run"]["honest_limits"])
        self.assertIn("not claimed", limits)
        self.assertIn("must not be adopted", limits)
        by_kind = report["dry_run"]["delta_by_kind"]
        self.assertEqual(by_kind["identical"]["min"], 1.0)
        # The corpus is honest about Δ's limits: numeric
        # near-misses sit in the ALLOW region, which is exactly
        # what human calibration must measure.
        self.assertGreater(by_kind["numeric_near_miss"]["mean"],
                           by_kind["unrelated"]["mean"])


if __name__ == "__main__":
    unittest.main()
