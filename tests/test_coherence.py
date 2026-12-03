"""Coherence Δ tests: MVS-1 properties P1–P5 over Mynd artifacts.

P6 (band calibration against a hand-labeled corpus) is NOT claimed
and not tested here — no labeled corpus exists. Bands are declared
but uncalibrated.
"""

import json
import math
import os
import struct
import unittest

from rhi_mynd.coherence import (
    ALLOW_FLOOR,
    AMBER_FLOOR,
    CLAIM_FRAGMENT_SURFACE,
    FieldSpec,
    Surface,
    SurfaceError,
    band,
    declare_surface,
    delta,
    delta_detail,
    distance,
    fragment_record,
    normalize_prose,
    run_separation_measurement,
)
from rhi_mynd.memory import Fragment, content_hash, tokenize

# A test surface exercising every field kind.
TEST_SURFACE = declare_surface(
    Surface(
        name="test-coherence",
        version="1",
        description="Test surface covering all field kinds.",
        fields=(
            FieldSpec("status", "enum", 0.20, enum_values=("ready", "held", "withdrawn")),
            FieldSpec("flag", "bool", 0.10),
            FieldSpec("value", "numeric", 0.20, numeric_range=100.0),
            FieldSpec("ref", "identifier", 0.15),
            FieldSpec("tags", "set", 0.15),
            FieldSpec("order", "ordered_list", 0.10),
            FieldSpec("note", "prose", 0.10),
        ),
    )
)


def bits(x: float) -> bytes:
    return struct.pack(">d", x)


def complete_record(**overrides) -> dict:
    record = {
        "status": "ready",
        "flag": True,
        "value": 40.0,
        "ref": "sha256:aaaa",
        "tags": {"alpha", "beta", "gamma"},
        "order": ["one", "two", "three"],
        "note": "The harbor lighthouse flashes twelve times",
    }
    record.update(overrides)
    return record


CORPUS = [
    complete_record(),
    complete_record(status="held", flag=False, value=90.0, ref="sha256:bbbb",
                    tags={"delta"}, order=["three", "two", "one"],
                    note="Completely different note about a quarry"),
    complete_record(value=0.0, tags=set(), order=[], note=""),
    complete_record(value=100.0, tags={"alpha"}, order=["one"], note="x"),
    complete_record(status="withdrawn", value=55.5, ref="",
                    tags={"a", "b", "c", "d"}, order=["d", "c", "b", "a"],
                    note="Ünïcode téxt with  spacing\tand\nlines"),
]


class TestSurfaceDeclaration(unittest.TestCase):
    def test_delta_without_surface_raises(self):
        with self.assertRaises(SurfaceError):
            delta(None, complete_record(), complete_record())

    def test_unknown_surface_name_raises(self):
        with self.assertRaises(SurfaceError):
            delta("no-such-surface", complete_record(), complete_record())
        with self.assertRaises(SurfaceError):
            delta(("test-coherence", "99"), complete_record(), complete_record())

    def test_unregistered_surface_instance_raises(self):
        ad_hoc = Surface(
            name="ad-hoc", version="1",
            fields=(FieldSpec("x", "bool", 1.0),),
        )
        with self.assertRaises(SurfaceError):
            delta(ad_hoc, {"x": True}, {"x": True})

    def test_weights_must_sum_to_one(self):
        with self.assertRaises(SurfaceError):
            Surface(name="bad", version="1",
                    fields=(FieldSpec("x", "bool", 0.5),))

    def test_unversioned_surface_raises(self):
        with self.assertRaises(SurfaceError):
            Surface(name="bad", version="",
                    fields=(FieldSpec("x", "bool", 1.0),))

    def test_redeclare_same_id_different_fields_raises(self):
        other = Surface(
            name="test-coherence", version="1",
            fields=(FieldSpec("x", "bool", 1.0),),
        )
        with self.assertRaises(SurfaceError):
            declare_surface(other)

    def test_surface_resolution_by_name_and_tuple(self):
        a, b = complete_record(), complete_record(value=50.0)
        self.assertEqual(delta("test-coherence", a, b), delta(TEST_SURFACE, a, b))
        self.assertEqual(delta(("test-coherence", "1"), a, b), delta(TEST_SURFACE, a, b))


class TestP1Totality(unittest.TestCase):
    def test_all_corpus_pairs_return_defined_scalar(self):
        records = list(CORPUS)
        # Absent-required and absent-optional records are still total:
        # a defined scalar in [0, 1], never NaN/None/raise.
        missing = complete_record()
        del missing["status"]
        records.append(missing)
        records.append({})
        for a in records:
            for b in records:
                value = delta(TEST_SURFACE, a, b)
                self.assertIsInstance(value, float)
                self.assertFalse(math.isnan(value))
                self.assertGreaterEqual(value, 0.0)
                self.assertLessEqual(value, 1.0)

    def test_distance_plus_delta_is_one(self):
        a, b = CORPUS[0], CORPUS[1]
        self.assertAlmostEqual(distance(TEST_SURFACE, a, b) + delta(TEST_SURFACE, a, b), 1.0)

    def test_out_of_type_values_raise_not_silently_default(self):
        with self.assertRaises((TypeError, ValueError)):
            delta(TEST_SURFACE, complete_record(value="forty"), complete_record())
        with self.assertRaises(ValueError):
            delta(TEST_SURFACE, complete_record(status="bogus"), complete_record())
        with self.assertRaises(ValueError):
            delta(TEST_SURFACE, complete_record(value=float("nan")), complete_record())


class TestP2Reflexivity(unittest.TestCase):
    def test_exact_reflexivity_bit_identical(self):
        for record in CORPUS:
            value = delta(TEST_SURFACE, record, record)
            self.assertEqual(value, 1.0)
            self.assertEqual(bits(value), bits(1.0))

    def test_reflexivity_on_claim_surface(self):
        record = {
            "tier": "claim", "contested": True,
            "source_domain": "alpha.example",
            "patterns": ["the harbor", "harbor lighthouse"],
            "text": "The harbor lighthouse flashes twelve times",
        }
        self.assertEqual(bits(delta(CLAIM_FRAGMENT_SURFACE, record, record)), bits(1.0))

    def test_incomplete_record_scores_below_one_against_itself(self):
        # Documented semantics: agreement on a required field cannot
        # be shown from absence, so an incomplete record is < 1.0
        # even against itself. P2 is stated over complete records.
        record = complete_record()
        del record["status"]
        self.assertLess(delta(TEST_SURFACE, record, record), 1.0)


class TestP3Symmetry(unittest.TestCase):
    def test_symmetry_bit_identical(self):
        for a in CORPUS:
            for b in CORPUS:
                self.assertEqual(
                    bits(delta(TEST_SURFACE, a, b)),
                    bits(delta(TEST_SURFACE, b, a)),
                )

    def test_symmetry_on_claim_surface(self):
        a = {"tier": "claim", "contested": False, "source_domain": "alpha.example",
             "patterns": ["x y", "y z"], "text": "alpha beta gamma"}
        b = {"tier": "canon_eligible", "contested": True, "source_domain": "beta.example",
             "patterns": ["y z", "z w"], "text": "alpha beta delta"}
        self.assertEqual(
            bits(delta(CLAIM_FRAGMENT_SURFACE, a, b)),
            bits(delta(CLAIM_FRAGMENT_SURFACE, b, a)),
        )


class TestP4OffSurfaceLocality(unittest.TestCase):
    def test_off_surface_fields_do_not_move_delta(self):
        a = complete_record()
        b = complete_record(value=46.0)
        base = delta(TEST_SURFACE, a, b)
        perturbed_a = dict(a, receipt_hash="sha256:deadbeef", agent_id="agent_999",
                           metadata={"anything": [1, 2, 3]}, ts=123456789)
        perturbed_b = dict(b, receipt_hash="sha256:0000", agent_id="agent_001",
                           metadata=None, extra_field="noise")
        self.assertEqual(bits(delta(TEST_SURFACE, perturbed_a, perturbed_b)), bits(base))

    def test_key_ordering_does_not_move_delta(self):
        a = complete_record()
        b = complete_record(value=46.0)
        reordered_a = dict(reversed(list(a.items())))
        reordered_b = dict(reversed(list(b.items())))
        self.assertEqual(
            bits(delta(TEST_SURFACE, reordered_a, reordered_b)),
            bits(delta(TEST_SURFACE, a, b)),
        )

    def test_prose_whitespace_case_punctuation_do_not_move_delta(self):
        a = complete_record()
        b = complete_record(note="  THE harbor   lighthouse flashes twelve times!! ")
        self.assertEqual(delta(TEST_SURFACE, a, b), 1.0)

    def test_fragment_off_surface_state_does_not_move_delta(self):
        text = "the harbor lighthouse flashes twelve times"
        frag1 = Fragment(hash=content_hash(text), kind="text", text=text,
                         tokens=tokenize(text), count=1, strength=1.0,
                         tier="claim", contested=False)
        frag2 = Fragment(hash=content_hash(text), kind="text", text=text,
                         tokens=tokenize(text), count=99, strength=7.5,
                         first_seen_seq=500, protection=3.0,
                         tier="claim", contested=False)
        self.assertEqual(
            delta(CLAIM_FRAGMENT_SURFACE, fragment_record(frag1), fragment_record(frag2)),
            1.0,
        )


class TestP5MonotoneResponse(unittest.TestCase):
    def test_ordered_perturbations_monotone_with_strict_step(self):
        base = complete_record()
        steps = [
            complete_record(),                                   # p0: identical
            complete_record(flag=False),                         # p1: +bool
            complete_record(flag=False, status="held"),          # p2: +enum
            complete_record(flag=False, status="held", ref="sha256:bbbb"),  # p3: +id
            complete_record(flag=False, status="held", ref="sha256:bbbb",
                            value=100.0, tags={"zzz"},
                            note="unrelated words entirely"),    # p4: +more
        ]
        values = [delta(TEST_SURFACE, base, step) for step in steps]
        for earlier, later in zip(values, values[1:]):
            self.assertGreaterEqual(earlier, later)
        self.assertTrue(any(earlier > later for earlier, later in zip(values, values[1:])))
        self.assertEqual(values[0], 1.0)
        self.assertLess(values[-1], values[0])

    def test_numeric_monotone(self):
        base = complete_record(value=0.0)
        values = [
            delta(TEST_SURFACE, base, complete_record(value=v))
            for v in (0.0, 10.0, 25.0, 50.0, 100.0, 250.0)
        ]
        for earlier, later in zip(values, values[1:]):
            self.assertGreaterEqual(earlier, later)
        self.assertGreater(values[0], values[1])
        # Clamp: beyond-range distance saturates, never exceeds 1.
        self.assertEqual(values[-1], values[-2])

    def test_prose_monotone(self):
        base = complete_record(note="alpha beta gamma delta")
        values = [
            delta(TEST_SURFACE, base, complete_record(note=t))
            for t in (
                "alpha beta gamma delta",
                "alpha beta gamma deltx",
                "alpha beta gamma",
                "alpha beta",
                "omega sigma theta kappa",
            )
        ]
        for earlier, later in zip(values, values[1:]):
            self.assertGreaterEqual(earlier, later)
        self.assertTrue(any(earlier > later for earlier, later in zip(values, values[1:])))


class TestFieldDistances(unittest.TestCase):
    def detail(self, a, b):
        return delta_detail(TEST_SURFACE, a, b)["fields"]

    def test_identifier_is_byte_equal_or_one_no_fuzzy(self):
        fields = self.detail(complete_record(), complete_record(ref="sha256:aaab"))
        self.assertEqual(fields["ref"]["distance"], 1.0)

    def test_set_jaccard_known_value(self):
        fields = self.detail(
            complete_record(tags={"a", "b", "c"}),
            complete_record(tags={"b", "c", "d"}),
        )
        self.assertAlmostEqual(fields["tags"]["distance"], 0.5)
        both_empty = self.detail(complete_record(tags=set()), complete_record(tags=set()))
        self.assertEqual(both_empty["tags"]["distance"], 0.0)
        one_empty = self.detail(complete_record(tags=set()), complete_record(tags={"a"}))
        self.assertEqual(one_empty["tags"]["distance"], 1.0)

    def test_absent_required_field_contributes_full_weight(self):
        a = complete_record()
        del a["status"]
        fields = self.detail(a, complete_record())
        self.assertEqual(fields["status"]["distance"], 1.0)
        self.assertFalse(fields["status"]["present_a"])

    def test_absent_optional_field_semantics(self):
        both_absent = delta_detail(
            CLAIM_FRAGMENT_SURFACE,
            {"tier": "memory", "contested": False, "patterns": ["x"], "text": "x"},
            {"tier": "memory", "contested": False, "patterns": ["x"], "text": "x"},
        )
        self.assertEqual(both_absent["fields"]["source_domain"]["distance"], 0.0)
        one_absent = delta_detail(
            CLAIM_FRAGMENT_SURFACE,
            {"tier": "memory", "contested": False, "patterns": ["x"], "text": "x"},
            {"tier": "memory", "contested": False, "source_domain": "alpha.example",
             "patterns": ["x"], "text": "x"},
        )
        self.assertEqual(one_absent["fields"]["source_domain"]["distance"], 1.0)

    def test_normalize_prose_declared_form(self):
        self.assertEqual(normalize_prose("  Héllo,  WORLD!! "), "héllo world")


class TestBands(unittest.TestCase):
    def test_band_boundaries(self):
        self.assertEqual(band(1.0), "ALLOW")
        self.assertEqual(band(ALLOW_FLOOR), "ALLOW")       # exactly 0.70 -> ALLOW
        self.assertEqual(band(0.6999), "AMBER")
        self.assertEqual(band(AMBER_FLOOR), "AMBER")       # exactly 0.25 -> AMBER
        self.assertEqual(band(0.2499), "VETO")
        self.assertEqual(band(0.0), "VETO")

    def test_bands_reported_uncalibrated(self):
        detail = delta_detail(TEST_SURFACE, complete_record(), complete_record())
        self.assertFalse(detail["bands_calibrated"])


class TestClaimFragmentSurface(unittest.TestCase):
    def test_surface_weights_sum_to_one(self):
        total = sum(f.weight for f in CLAIM_FRAGMENT_SURFACE.fields)
        self.assertAlmostEqual(total, 1.0, places=12)
        self.assertEqual(CLAIM_FRAGMENT_SURFACE.surface_id, "mynd-claim-fragment@1")

    def test_fragment_record_projection(self):
        text = "the harbor lighthouse flashes twelve times"
        frag = Fragment(
            hash=content_hash(text), kind="text", text=text,
            tokens=tokenize(text), tier="claim", contested=True,
            provenance={"url": "https://alpha.example/lighthouse"},
        )
        record = fragment_record(frag)
        self.assertEqual(record["tier"], "claim")
        self.assertTrue(record["contested"])
        self.assertEqual(record["source_domain"], "alpha.example")
        self.assertEqual(record["text"], text)
        self.assertTrue(record["patterns"])

    def test_fragment_record_without_provenance_omits_domain(self):
        text = "ordinary memory fragment"
        frag = Fragment(hash=content_hash(text), kind="text", text=text,
                        tokens=tokenize(text))
        self.assertNotIn("source_domain", fragment_record(frag))


class TestSeparationMeasurement(unittest.TestCase):
    def test_measurement_structure_and_consistency(self):
        report = run_separation_measurement()
        self.assertEqual(report["surface"], "mynd-claim-fragment@1")
        self.assertFalse(report["bands"]["calibrated"])
        agreeing = report["agreeing"]["pairs"]
        disagreeing = report["disagreeing"]["pairs"]
        self.assertEqual(len(agreeing), 24)
        self.assertEqual(len(disagreeing), 12)
        sep = report["separation"]
        a_vals = [p["delta"] for p in agreeing]
        d_vals = [p["delta"] for p in disagreeing]
        self.assertAlmostEqual(
            sep["agreeing_at_or_above_allow_floor"],
            sum(1 for v in a_vals if v >= ALLOW_FLOOR) / len(a_vals),
        )
        self.assertAlmostEqual(
            sep["disagreeing_below_amber_floor"],
            sum(1 for v in d_vals if v < AMBER_FLOOR) / len(d_vals),
        )
        self.assertAlmostEqual(
            sep["margin_min_agreeing_minus_max_disagreeing"], min(a_vals) - max(d_vals)
        )
        # Measured on the fixed synthetic set (regression guard, not
        # a calibrated claim): classes do not overlap.
        self.assertGreater(sep["margin_min_agreeing_minus_max_disagreeing"], 0.0)
        for pair in agreeing + disagreeing:
            self.assertEqual(pair["band"], band(pair["delta"]))

    def test_measurement_deterministic(self):
        first = run_separation_measurement()
        second = run_separation_measurement()
        self.assertEqual(first, second)

    def test_evidence_file_matches_recomputation(self):
        path = os.path.join("evidence", "coherence_separation_v090.json")
        self.assertTrue(os.path.exists(path), "evidence file missing")
        with open(path, encoding="utf-8") as fh:
            evidence = json.load(fh)
        recomputed = run_separation_measurement()
        self.assertEqual(evidence["separation"], recomputed["separation"])
        self.assertEqual(evidence["agreeing"]["summary"], recomputed["agreeing"]["summary"])
        self.assertEqual(
            evidence["disagreeing"]["summary"], recomputed["disagreeing"]["summary"]
        )


if __name__ == "__main__":
    unittest.main()
