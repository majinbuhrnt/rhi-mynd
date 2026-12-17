# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
"""Sufficiency router tests (build plan 2026-12-15, section 2.3).

Deterministic monitor-control: ANSWER / CAVEAT / ABSTAIN / ASK /
REPAIR from evidence signals. Thresholds pinned here are the
uncalibrated v1 defaults in sufficiency.RouterConfig -- pinning
the routing table, not claiming calibration.
"""
import unittest

from rhi_mynd.sufficiency import (
    ABSTAIN, ANSWER, ASK, CAVEAT, REPAIR, Signals, route,
    signals_from_hits)

STRONG = dict(hit_count=3, top_match_quality=0.9, margin=0.4,
              provenance_fraction=1.0)


class RouteTest(unittest.TestCase):
    def test_strong_packet_answers(self):
        decision = route(Signals(**STRONG))
        self.assertEqual(decision.route, ANSWER)
        self.assertTrue(decision.reasons)

    def test_no_hits_abstains(self):
        self.assertEqual(route(Signals()).route, ABSTAIN)

    def test_derived_only_abstains_however_strong(self):
        decision = route(Signals(derived_only=True, **STRONG))
        self.assertEqual(decision.route, ABSTAIN)
        self.assertIn("derived-only", decision.reasons[0])

    def test_weak_match_abstains_boundary_caveats(self):
        weak = dict(STRONG, top_match_quality=0.34)
        self.assertEqual(route(Signals(**weak)).route, ABSTAIN)
        at_floor = dict(STRONG, top_match_quality=0.35)
        self.assertEqual(route(Signals(**at_floor)).route, CAVEAT)

    def test_mid_match_caveats_answer_floor_boundary_answers(self):
        mid = dict(STRONG, top_match_quality=0.59)
        self.assertEqual(route(Signals(**mid)).route, CAVEAT)
        at_floor = dict(STRONG, top_match_quality=0.60, margin=0.05)
        self.assertEqual(route(Signals(**at_floor)).route, ANSWER)

    def test_contradiction_contested_stale_near_tie_caveat(self):
        for override in (dict(contradiction_count=1),
                         dict(top_contested=True),
                         dict(top_stale=True),
                         dict(margin=0.01)):
            decision = route(Signals(**{**STRONG, **override}))
            self.assertEqual(decision.route, CAVEAT, override)

    def test_single_hit_no_margin_can_answer(self):
        decision = route(Signals(hit_count=1, top_match_quality=0.9,
                                 margin=None))
        self.assertEqual(decision.route, ANSWER)

    def test_ambiguous_query_asks(self):
        decision = route(Signals(query_ambiguous=True, **STRONG))
        self.assertEqual(decision.route, ASK)
        # Ambiguity beats abstention: clarify the question first.
        self.assertEqual(
            route(Signals(query_ambiguous=True)).route, ASK)

    def test_correction_flagged_top_repairs(self):
        decision = route(Signals(top_correction_flagged=True,
                                 **STRONG))
        self.assertEqual(decision.route, REPAIR)

    def test_incomplete_provenance_repairs(self):
        decision = route(Signals(
            **{**STRONG, "provenance_fraction": 0.67}))
        self.assertEqual(decision.route, REPAIR)
        self.assertIn("provenance incomplete", decision.reasons[0])

    def test_repair_beats_ask_and_abstain(self):
        # Store defect first: packet sufficiency is judged before
        # the question or the answer.
        decision = route(Signals(
            hit_count=1, top_match_quality=0.1,
            provenance_fraction=0.0, query_ambiguous=True))
        self.assertEqual(decision.route, REPAIR)

    def test_deterministic_same_signals_same_decision(self):
        signals = Signals(top_stale=True, contradiction_count=2,
                          **STRONG)
        self.assertEqual(route(signals), route(signals))

    def test_invalid_signals_rejected(self):
        for signals in (Signals(hit_count=-1),
                        Signals(top_match_quality=1.5),
                        Signals(provenance_fraction=-0.1),
                        Signals(margin=-0.1)):
            with self.assertRaises(ValueError):
                route(signals)


class SignalsFromHitsTest(unittest.TestCase):
    def _hit(self, **overrides):
        hit = {"hash": "a" * 64, "kind": "owner", "activation": 1.0,
               "contested": False, "stale": False, "correction": None}
        hit.update(overrides)
        return hit

    def test_empty_hits_abstain(self):
        signals = signals_from_hits([])
        self.assertEqual(route(signals).route, ABSTAIN)

    def test_strong_hits_answer(self):
        hits = [self._hit(activation=2.0),
                self._hit(hash="b" * 64, activation=1.0)]
        signals = signals_from_hits(hits, top_match_quality=0.9)
        self.assertEqual(signals.provenance_fraction, 1.0)
        self.assertEqual(signals.margin, 1.0)
        self.assertEqual(route(signals).route, ANSWER)

    def test_derived_hits_do_not_resolve_provenance(self):
        hits = [self._hit(kind="loop:mirror"),
                self._hit(hash="b" * 64, kind="voicing:paraphrase")]
        signals = signals_from_hits(hits, top_match_quality=0.9)
        self.assertTrue(signals.derived_only)
        self.assertEqual(signals.provenance_fraction, 0.0)
        # Incomplete provenance is a store defect: REPAIR surfaces
        # before the derived-only abstention.
        self.assertEqual(route(signals).route, REPAIR)

    def test_correction_flag_and_contested_counted(self):
        hits = [self._hit(correction={"relation": "superseded"},
                          contested=True)]
        signals = signals_from_hits(hits, top_match_quality=0.9)
        self.assertTrue(signals.top_correction_flagged)
        self.assertEqual(signals.contradiction_count, 1)
        self.assertEqual(route(signals).route, REPAIR)

    def test_weak_match_supplied_by_caller_abstains(self):
        hits = [self._hit()]
        signals = signals_from_hits(hits, top_match_quality=0.2)
        self.assertEqual(route(signals).route, ABSTAIN)


if __name__ == "__main__":
    unittest.main()
