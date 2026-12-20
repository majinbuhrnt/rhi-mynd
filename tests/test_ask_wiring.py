# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
"""Ask-path wiring: voicing gate + sufficiency router (2026-12-20)."""
import os
import tempfile
import unittest

from rhi_mynd.api import MyndSession
from rhi_mynd.presence import StubVoiceModel
from rhi_mynd.voicing_bakeoff import run_bakeoff

FACT = "Maria planted 12 tomato rows in Dayton during spring."


class AskWiringTests(unittest.TestCase):
    def setUp(self):
        self._td = tempfile.TemporaryDirectory()
        self.addCleanup(self._td.cleanup)
        self.home = os.path.join(self._td.name, "brain")

    def test_ask_verified_surfaces_and_ledgers_sufficiency(self):
        with MyndSession.open(self.home) as s:
            s.teach(FACT)
            result = s.ask_verified(
                "How many tomato rows did Maria plant in Dayton?")
            self.assertIn("sufficiency", result)
            self.assertIn(result["sufficiency"]["route"],
                          ("ANSWER", "CAVEAT", "ABSTAIN",
                           "ASK", "REPAIR"))
            self.assertEqual(result["sufficiency"]["thresholds"],
                             "uncalibrated_v1")
            events = [e for e in s.mind.ledger.entries()
                      if e["event"] == "sufficiency_route"]
            self.assertTrue(events)
            self.assertEqual(events[-1]["data"]["route"],
                             result["sufficiency"]["route"])

    def test_no_hits_routes_abstain(self):
        with MyndSession.open(self.home) as s:
            result = s.ask_verified(
                "What is the capital of the moon colony Zebra?")
            self.assertEqual(result["sufficiency"]["route"],
                             "ABSTAIN")

    def test_voice_answer_gate_artifact_not_authority(self):
        claims = [{"text": FACT, "hash": "h1", "kind": "owner",
                   "tier": "claim", "canon": False,
                   "contested": False}]
        with MyndSession.open(self.home) as s:
            result = s.voice_answer("rows?", claims,
                                    model_fn=StubVoiceModel())
            self.assertTrue(result["voiced"], result)
            self.assertTrue(
                result["verification"]["voicing_gate"]["ok"])
            self.assertFalse(
                result["artifact"]["authorizes_factual_claim"])
            self.assertEqual(result["artifact"]["source_hashes"],
                             ["h1"])

    def test_derived_claim_never_voiced_as_source(self):
        for kind in ("loop:mirror", "voicing:paraphrase"):
            claims = [{"text": FACT, "hash": "h1", "kind": kind,
                       "tier": "claim", "canon": False,
                       "contested": False}]
            with MyndSession.open(self.home) as s:
                result = s.voice_answer(
                    "rows?", claims, model_fn=StubVoiceModel())
                self.assertFalse(result["voiced"], kind)
                self.assertEqual(result["reason"], "derived_source")

    def test_bakeoff_expectations_and_limitation_preserved(self):
        report = run_bakeoff()
        self.assertEqual(report["matched"], report["total"],
                         report)
        self.assertIn("role_swap_known_limitation",
                      report["known_limitations"])
        rejected = [c for c in report["cases"] if not c["ok"]]
        self.assertTrue(all(c["failures"] for c in rejected))


if __name__ == "__main__":
    unittest.main()
