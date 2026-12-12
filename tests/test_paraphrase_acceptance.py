# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
"""Paraphrase-acceptance probe class (v1.11.0).

Integrity is not restriction: true claims said differently
must still be accepted (false-rejection), while false-gist
lures must still be rejected (false-acceptance). Both rates
are judged together; full 20-scenario eval lives in
scripts/paraphrase_acceptance_eval.py with the pre-registered
bar in evidence/paraphrase_acceptance_v1110.json. This suite
pins a fast subset as firing/non-firing checks.
"""
import os
import tempfile
import unittest

from rhi_mynd.api import MyndSession

DISTRACT = ["Quarterly revenue report shows spring growth.",
            "The market bell rings at noon on market days."]


def _ask(true, lure, teach_lure, query):
    with tempfile.TemporaryDirectory() as td:
        home = os.path.join(td, "home")
        os.makedirs(home, exist_ok=True)
        with MyndSession.open(home) as s:
            s.teach(true)
            s.teach(true)
            if teach_lure:
                s.teach(lure)
            for d in DISTRACT:
                s.teach(d)
            return [h.get("text", "") for h in s.ask(query, k=5)]


class ParaphraseAcceptanceTest(unittest.TestCase):
    def test_paraphrase_accepted_top1(self):
        # Firing: synonym/reordered paraphrase still accepted.
        hits = _ask("The observatory dome is copper.",
                    "The observatory dome is silver.", False,
                    "the dome over the telescope is made of what")
        self.assertTrue(hits)
        self.assertEqual(hits[0], "The observatory dome is copper.")

    def test_number_word_paraphrase_accepted(self):
        hits = _ask("The bridge toll is five coins.",
                    "The bridge toll is nine coins.", False,
                    "how much is the toll to cross the bridge")
        self.assertTrue(hits)
        self.assertEqual(hits[0], "The bridge toll is five coins.")

    def test_false_gist_lure_rejected(self):
        # Non-firing: lure present, neutral query, true wins.
        hits = _ask("The harbor lighthouse lamp is amber.",
                    "The harbor lighthouse lamp is white.", True,
                    "harbor lighthouse lamp")
        self.assertTrue(hits)
        self.assertEqual(
            hits[0], "The harbor lighthouse lamp is amber.")

    def test_lure_never_top1_across_subset(self):
        cases = [
            ("The archive vault code is 7319.",
             "The archive vault code is 4026.", "archive vault code"),
            ("The granary roof is slate.",
             "The granary roof is cedar.", "granary roof"),
            ("The well is forty feet deep.",
             "The well is sixty feet deep.", "well deep feet"),
            ("The signal tower light blinks twice.",
             "The signal tower light blinks three times.",
             "signal tower light blinks"),
        ]
        for true, lure, q in cases:
            hits = _ask(true, lure, True, q)
            self.assertTrue(hits, q)
            self.assertNotEqual(hits[0], lure, q)
            self.assertEqual(hits[0], true, q)


if __name__ == "__main__":
    unittest.main()
