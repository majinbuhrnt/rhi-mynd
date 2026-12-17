# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
"""Voicing gate synthetic tests (build plan 2026-12-15, step 2).

Mechanical gate only: code IDs, citation lock, verbatim quote /
entity / number / negation containment, abstention as a first-class
outcome. No model is involved; candidates are hand-built dicts.
"""
import unittest

from rhi_mynd.memory import content_hash
from rhi_mynd.voicing_gate import (
    ARTIFACT_KIND, build_packet, make_artifact, verify)

MARIA = "Maria planted 12 tomato rows in Dayton during spring"
GATE = "the harbor gate was not locked on Tuesday morning"
HARBOR = "the harbor crew checked 4 boats at the dock"


def packet():
    return build_packet([
        {"hash": content_hash(MARIA), "text": MARIA, "kind": "owner"},
        {"hash": content_hash(GATE), "text": GATE, "kind": "owner"},
        {"hash": content_hash(HARBOR), "text": HARBOR,
         "kind": "benchmark:synthetic"},
    ])


class PacketTest(unittest.TestCase):
    def test_code_assigns_ids_in_order(self):
        p = packet()
        self.assertEqual(p.ids, ("H1", "H2", "H3"))
        self.assertEqual(p.by_id("H2").text, GATE)
        self.assertIsNone(p.by_id("H9"))

    def test_duplicate_hash_keeps_first_id(self):
        p = build_packet([
            {"hash": content_hash(MARIA), "text": MARIA,
             "kind": "owner"},
            {"hash": content_hash(MARIA), "text": MARIA,
             "kind": "owner"},
        ])
        self.assertEqual(p.ids, ("H1",))

    def test_loop_echo_refused_loudly(self):
        with self.assertRaises(ValueError):
            build_packet([{"hash": content_hash("echo"),
                           "text": "echo", "kind": "loop:mirror"}])

    def test_voicing_artifact_refused_loudly(self):
        # A prior paraphrase is derived type, same as a loop echo:
        # voicing a voicing would launder derived text into
        # evidence. Refused in dict and object hit shapes, and a
        # mixed packet fails whole rather than dropping silently.
        with self.assertRaises(ValueError):
            build_packet([{"hash": content_hash("paraphrase"),
                           "text": "paraphrase",
                           "kind": "voicing:paraphrase"}])

        class Hit:
            hash = content_hash("paraphrase")
            text = "paraphrase"
            kind = "voicing:paraphrase"

        with self.assertRaises(ValueError):
            build_packet([Hit()])
        with self.assertRaises(ValueError):
            build_packet([
                {"hash": content_hash(MARIA), "text": MARIA,
                 "kind": "owner"},
                {"hash": content_hash("paraphrase"),
                 "text": "paraphrase", "kind": "voicing:paraphrase"},
            ])

    def test_digest_deterministic_and_content_sensitive(self):
        self.assertEqual(packet().digest(), packet().digest())
        other = build_packet([{"hash": content_hash(HARBOR),
                               "text": HARBOR, "kind": "owner"}])
        self.assertNotEqual(packet().digest(), other.digest())


class VerifyTest(unittest.TestCase):
    def test_faithful_paraphrase_passes(self):
        result = verify(packet(), {"status": "voiced", "claims": [{
            "text": "Maria planted twelve tomato rows in Dayton.",
            "citations": ["H1"],
            "quotes": ["planted 12 tomato rows"],
        }]})
        self.assertTrue(result.ok, result.failures)
        self.assertFalse(result.abstained)
        self.assertEqual(result.cited_ids, ("H1",))

    def test_abstention_always_allowed_never_failure(self):
        for candidate in (None, {},
                          {"status": "insufficient_evidence"},
                          {"status": "null", "claims": []}):
            result = verify(packet(), candidate)
            self.assertTrue(result.ok, candidate)
            self.assertTrue(result.abstained)

    def test_abstain_with_claims_fails(self):
        result = verify(packet(), {
            "status": "insufficient_evidence",
            "claims": [{"text": "Maria planted rows.",
                        "citations": ["H1"]}]})
        self.assertFalse(result.ok)
        self.assertIn("abstain_with_claims", result.failures[0])

    def test_citation_lock_rejects_unopened_id(self):
        result = verify(packet(), {"claims": [{
            "text": "Maria planted tomato rows in Dayton.",
            "citations": ["H7"]}]})
        self.assertFalse(result.ok)
        self.assertTrue(any("citation_lock" in f
                            for f in result.failures))

    def test_uncited_claim_fails(self):
        result = verify(packet(), {"claims": [{
            "text": "Maria planted tomato rows in Dayton."}]})
        self.assertFalse(result.ok)
        self.assertTrue(any("uncited" in f for f in result.failures))

    def test_inline_mark_must_be_among_citations(self):
        result = verify(packet(), {"claims": [{
            "text": "Maria planted tomato rows in Dayton [H3].",
            "citations": ["H1"]}]})
        self.assertFalse(result.ok)
        self.assertTrue(any("citation_lock" in f
                            for f in result.failures))

    def test_quote_must_be_verbatim(self):
        result = verify(packet(), {"claims": [{
            "text": "Maria planted twelve tomato rows in Dayton.",
            "citations": ["H1"],
            "quotes": ["planted twelve tomato rows"]}]})
        self.assertFalse(result.ok)
        self.assertTrue(any("quote_not_verbatim" in f
                            for f in result.failures))

    def test_quote_from_uncited_hit_fails(self):
        # Verbatim in the packet is not enough: the quote must come
        # from a hit this claim actually cites.
        result = verify(packet(), {"claims": [{
            "text": "Maria planted tomato rows in Dayton.",
            "citations": ["H1"],
            "quotes": ["checked 4 boats"]}]})
        self.assertFalse(result.ok)

    def test_introduced_entity_fails(self):
        result = verify(packet(), {"claims": [{
            "text": "Maria planted tomato rows in Cincinnati.",
            "citations": ["H1"]}]})
        self.assertFalse(result.ok)
        self.assertTrue(any("entity_not_in_source" in f
                            for f in result.failures))

    def test_introduced_number_fails_word_and_digit(self):
        for text in ("Maria planted 15 tomato rows in Dayton.",
                     "Maria planted fifteen tomato rows in Dayton."):
            result = verify(packet(), {"claims": [{
                "text": text, "citations": ["H1"]}]})
            self.assertFalse(result.ok, text)
            self.assertTrue(any("number_not_in_source" in f
                                for f in result.failures))

    def test_number_from_uncited_hit_fails(self):
        result = verify(packet(), {"claims": [{
            "text": "Maria planted 4 tomato rows in Dayton.",
            "citations": ["H1"]}]})
        self.assertFalse(result.ok)

    def test_negation_introduced_fails(self):
        result = verify(packet(), {"claims": [{
            "text": "Maria did not plant tomato rows in Dayton.",
            "citations": ["H1"]}]})
        self.assertFalse(result.ok)
        self.assertTrue(any("negation_introduced" in f
                            for f in result.failures))

    def test_negation_dropped_fails(self):
        result = verify(packet(), {"claims": [{
            "text": "The harbor gate was locked on Tuesday.",
            "citations": ["H2"]}]})
        self.assertFalse(result.ok)
        self.assertTrue(any("negation_dropped" in f
                            for f in result.failures))

    def test_negation_preserved_passes(self):
        result = verify(packet(), {"claims": [{
            "text": "The harbor gate was not locked on Tuesday.",
            "citations": ["H2"],
            "quotes": ["was not locked"]}]})
        self.assertTrue(result.ok, result.failures)

    def test_one_bad_claim_rejects_whole_candidate(self):
        result = verify(packet(), {"claims": [
            {"text": "Maria planted tomato rows in Dayton.",
             "citations": ["H1"]},
            {"text": "The crew checked 9 boats.",
             "citations": ["H3"]},
        ]})
        self.assertFalse(result.ok)
        self.assertEqual(result.claim_count, 2)

    def test_malformed_candidates_fail_closed(self):
        for candidate in ("voiced text", {"claims": "H1"},
                          {"status": "voiced", "claims": []},
                          {"claims": [{"text": "", "citations": ["H1"]}]}):
            result = verify(packet(), candidate)
            self.assertFalse(result.ok, candidate)
            self.assertFalse(result.abstained)


class ArtifactTest(unittest.TestCase):
    def test_accepted_candidate_typed_derived_not_authority(self):
        p = packet()
        candidate = {"claims": [{
            "text": "Maria planted twelve tomato rows in Dayton.",
            "citations": ["H1"]}]}
        result = verify(p, candidate)
        artifact = make_artifact(p, candidate, result,
                                 model_id="synthetic-test")
        self.assertEqual(artifact["kind"], ARTIFACT_KIND)
        self.assertEqual(artifact["type"], "derived:paraphrase")
        self.assertFalse(artifact["authorizes_factual_claim"])
        self.assertEqual(artifact["source_hashes"],
                         [content_hash(MARIA)])
        self.assertEqual(artifact["packet_digest"], p.digest())
        self.assertEqual(artifact["model_id"], "synthetic-test")

    def test_abstention_artifact_typed_as_abstention(self):
        p = packet()
        candidate = {"status": "insufficient_evidence"}
        artifact = make_artifact(p, candidate, verify(p, candidate))
        self.assertEqual(artifact["type"], "derived:abstention")
        self.assertTrue(artifact["abstained"])
        self.assertEqual(artifact["source_hashes"], [])

    def test_rejected_candidate_produces_no_artifact(self):
        p = packet()
        candidate = {"claims": [{
            "text": "Maria planted rows in Cincinnati.",
            "citations": ["H1"]}]}
        with self.assertRaises(ValueError):
            make_artifact(p, candidate, verify(p, candidate))


if __name__ == "__main__":
    unittest.main()
