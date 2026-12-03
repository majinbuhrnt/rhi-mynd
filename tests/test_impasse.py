"""True C2 impasse emission tests (v1.4.0 Fix 3b).

Gate coverage: (a) each impasse type (no_operator / tie /
no_change / rejection) is emitted as a ledgered soar_impasse by
SOAR operator selection and by reasoning episodes, and routes
into research gap detection as a first-class goal; (b) ingesting
a resolving claim closes the impasse (impasse_resolved);
(c) impasses dedupe while open and persist across save/load.
"""

import os
import tempfile
import unittest

from rhi_mynd.api import MyndSession
from rhi_mynd.lattice import Gate
from rhi_mynd.ledger import Ledger
from rhi_mynd.memory import SymbolicMemory
from rhi_mynd.oct1 import compute
from rhi_mynd.soar import Production, Soar

COMMON = "the system holds the pattern and the pattern holds the system"


def _impasses(ledger, impasse_type=None):
    out = [e for e in ledger.entries() if e["event"] == "soar_impasse"]
    if impasse_type:
        out = [e for e in out if e["data"]["type"] == impasse_type]
    return out


class TestSoarImpasses(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.ledger = Ledger(os.path.join(self.tmp.name, "l.jsonl"))
        self.gate = Gate()
        self.soar = Soar()
        self.mem = SymbolicMemory()

    def tearDown(self):
        self.tmp.cleanup()

    def _state(self):
        return compute(self.mem.pattern_counts())

    def test_no_operator_when_goal_matches_nothing(self):
        # Novel material (no condition fires) + an active goal no
        # production serves.
        self.mem.add("quartz lantern flickers beside frozen harbors")
        self.mem.add("velvet compass points toward unmapped orchards")
        self.soar._push_goal("reasoning", "abc123", 2.0)
        fired = self.soar.fire_cycle(
            self.mem, self._state(), self.gate, self.ledger, triggered_by=1)
        self.assertIsNone(fired)
        events = _impasses(self.ledger, "no_operator")
        self.assertEqual(len(events), 1)
        self.assertEqual(events[0]["data"]["goal_kind"], "reasoning")
        self.assertTrue(events[0]["data"]["topic"])
        self.assertEqual(len(self.soar.open_impasses()), 1)

    def test_quiescence_without_goals_is_not_an_impasse(self):
        self.mem.add("quartz lantern flickers beside frozen harbors")
        fired = self.soar.fire_cycle(
            self.mem, self._state(), self.gate, self.ledger, triggered_by=1)
        self.assertIsNone(fired)
        self.assertEqual(_impasses(self.ledger), [])

    def test_tie_when_preferences_collide(self):
        self.mem.add("alpha beta")
        self.mem.add("alpha beta")  # novelty 0: novelty_zero matches
        self.soar.productions = [
            Production("tie_a", 5.0, "novelty_zero",
                       {"type": "push_goal", "kind": "seek_novelty",
                        "target": None, "priority": 1.0},
                       preference=10.0),
            Production("tie_b", 5.0, "novelty_zero",
                       {"type": "push_goal", "kind": "reduce_pattern",
                        "target": "alpha", "priority": 1.0},
                       preference=10.0),
        ]
        fired = self.soar.fire_cycle(
            self.mem, self._state(), self.gate, self.ledger, triggered_by=1)
        self.assertIsNone(fired)
        events = _impasses(self.ledger, "tie")
        self.assertEqual(len(events), 1)
        names = {c["name"] for c in events[0]["data"]["candidates"]}
        self.assertEqual(names, {"tie_a", "tie_b"})
        self.assertEqual(self.soar.active_goals(), [])

    def test_rejection_when_all_candidates_rejected(self):
        self.mem.add("alpha beta")
        self.mem.add("alpha beta")
        self.soar.productions = [
            Production("rej_a", 5.0, "novelty_zero",
                       {"type": "push_goal", "kind": "seek_novelty",
                        "target": None, "priority": 1.0},
                       rejected=True),
        ]
        fired = self.soar.fire_cycle(
            self.mem, self._state(), self.gate, self.ledger, triggered_by=1)
        self.assertIsNone(fired)
        events = _impasses(self.ledger, "rejection")
        self.assertEqual(len(events), 1)
        self.assertIn("rejected by preference", events[0]["data"]["reason"])

    def test_rejection_when_gate_denies_all(self):
        for _ in range(10):
            self.mem.add(COMMON)
        fired = self.soar.run_cycles(
            self.mem, self._state(), self.gate, self.ledger,
            triggered_by=None)
        self.assertIn("overcoherence_watch", fired)  # matched, denied
        events = _impasses(self.ledger, "rejection")
        self.assertEqual(len(events), 1)
        self.assertIn("gate-denied", events[0]["data"]["reason"])
        self.assertEqual(self.soar.active_goals(), [])

    def test_no_change_on_duplicate_subgoal(self):
        canon = self.mem.add("canon text holds steady")
        canon.canon = True
        for _ in range(5):
            self.mem.add("canon text holds steady")  # echoes
        # Cycles: overcoherence pushes a reduce goal, canon_echo
        # pushes protect_canon, then canon_echo fires again and
        # its subgoal already exists — no state change.
        fired = self.soar.run_cycles(
            self.mem, self._state(), self.gate, self.ledger, triggered_by=1)
        self.assertIn("canon_echo_watch", fired)
        protects = [g for g in self.soar.active_goals()
                    if g.kind == "protect_canon"]
        self.assertEqual(len(protects), 1)
        events = _impasses(self.ledger, "no_change")
        self.assertEqual(len(events), 1)
        self.assertEqual(events[0]["data"]["goal_kind"], "protect_canon")

    def test_impasse_dedupes_while_open(self):
        self.mem.add("quartz lantern flickers beside frozen harbors")
        self.soar._push_goal("reasoning", "abc123", 2.0)
        for trigger in (1, 2, 3):
            self.soar.fire_cycle(
                self.mem, self._state(), self.gate, self.ledger,
                triggered_by=trigger)
        self.assertEqual(len(_impasses(self.ledger, "no_operator")), 1)
        self.assertEqual(len(self.soar.open_impasses()), 1)


class TestImpasseResearchRouting(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.home = os.path.join(self._tmp.name, "brain")
        self.session = MyndSession.open(self.home)
        self.mind = self.session.mind

    def tearDown(self):
        self.session.close()
        self._tmp.cleanup()

    def _events(self, name):
        return [e for e in self.mind.ledger.entries() if e["event"] == name]

    def _emit_no_operator(self, topic="understand zanzibar tides",
                          needed=("zanzibar", "tides")):
        return self.mind.soar.emit_impasse(
            self.mind.ledger, "no_operator", goal=None, topic=topic,
            needed_patterns=list(needed),
            reason="test impasse", triggered_by=1)

    def test_impasse_becomes_research_goal(self):
        record = self._emit_no_operator()
        self.assertIsNotNone(record)
        organ = self.session._research_organ()
        gaps = organ.detect_gaps()
        impasse_gaps = [g for g in gaps if g["trigger"] == "soar_impasse"]
        self.assertEqual(len(impasse_gaps), 1)
        self.assertEqual(impasse_gaps[0]["topic"], "understand zanzibar tides")
        self.assertEqual(impasse_gaps[0]["trigger_seq"], record["seq"])
        summary = organ.run_pulse(1)
        goals = [g for g in organ.goals() if g["trigger"] == "soar_impasse"]
        self.assertEqual(len(goals), 1)
        self.assertEqual(goals[0]["status"], "open")
        self.assertIn("goals_created", summary)

    def test_resolving_claim_closes_impasse(self):
        record = self._emit_no_operator()
        organ = self.session._research_organ()
        organ.run_pulse(1)
        self.assertEqual(len(self.mind.soar.open_impasses()), 1)
        ingested = organ.ingest_claim_text(
            "Zanzibar tides follow a lunar rhythm of two daily highs",
            url="https://example.org/zanzibar-tides",
            goal_id=organ.goals()[0]["id"])
        self.assertTrue(ingested)
        claim_hash = ingested[0]["hash"]
        outcomes = organ.evaluate_claims()
        resolved = [o for o in outcomes if o.get("impasses_resolved")]
        self.assertEqual(len(resolved), 1)
        self.assertEqual(self.mind.soar.open_impasses(), [])
        events = self._events("impasse_resolved")
        self.assertEqual(len(events), 1)
        self.assertEqual(events[0]["data"]["impasse_seq"], record["seq"])
        self.assertEqual(events[0]["data"]["claim_hash"], claim_hash)
        self.assertEqual(events[0]["data"]["basis"], "claim_ingest")
        # The gap no longer re-opens.
        gaps = organ.detect_gaps()
        self.assertFalse([g for g in gaps
                          if g["trigger"] == "soar_impasse"
                          and g["trigger_seq"] == record["seq"]])

    def test_irrelevant_claim_does_not_resolve(self):
        self._emit_no_operator()
        organ = self.session._research_organ()
        organ.ingest_claim_text(
            "Mountain goats navigate steep alpine ridges with care",
            url="https://example.org/goats", goal_id=None)
        organ.evaluate_claims()
        self.assertEqual(len(self.mind.soar.open_impasses()), 1)
        self.assertEqual(self._events("impasse_resolved"), [])

    def test_impasse_persists_across_save_load(self):
        self._emit_no_operator()
        self.session.close()  # close saves the savepoint
        reopened = MyndSession.open(self.home)
        self.session = reopened
        self.mind = reopened.mind
        open_impasses = reopened.mind.soar.open_impasses()
        self.assertEqual(len(open_impasses), 1)
        self.assertEqual(open_impasses[0]["topic"],
                         "understand zanzibar tides")
        # Dedupe holds after restart: re-emitting the same
        # impasse is a no-op.
        again = reopened.mind.soar.emit_impasse(
            reopened.mind.ledger, "no_operator", goal=None,
            topic="understand zanzibar tides",
            needed_patterns=["zanzibar", "tides"],
            reason="test impasse", triggered_by=2)
        self.assertIsNone(again)


class TestReasonImpasses(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.home = os.path.join(self._tmp.name, "brain")
        self.session = MyndSession.open(self.home)

    def tearDown(self):
        self.session.close()
        self._tmp.cleanup()

    def _impasses(self, impasse_type):
        return [e for e in self.session.mind.ledger.entries()
                if e["event"] == "soar_impasse"
                and e["data"]["type"] == impasse_type]

    def test_reason_no_operator_creates_research_goal(self):
        outcome = self.session.reason(
            "what is the capital of the moon kingdom of zanzibar")
        self.assertEqual(outcome["status"], "complete", outcome)
        events = self._impasses("no_operator")
        self.assertEqual(len(events), 1)
        self.assertEqual(events[0]["data"]["via"], "reason")
        organ = self.session._research_organ()
        organ.run_pulse(1)
        goals = [g for g in organ.goals() if g["trigger"] == "soar_impasse"]
        self.assertEqual(len(goals), 1)
        self.assertIn("zanzibar", goals[0]["topic"])

    def test_reason_tie_impasse_with_safety_tiebreak(self):
        outcome = self.session.reason(
            "compute 2 + 3 with python or a calculator")
        self.assertEqual(outcome["status"], "complete", outcome)
        self.assertEqual(outcome["compute_result"], "5")
        events = self._impasses("tie")
        self.assertEqual(len(events), 1)
        self.assertIn("safety tie-break", events[0]["data"]["reason"])

    def test_reason_rejection_on_denied_essential_fetch(self):
        outcome = self.session.reason(
            "fetch https://example.com/notes.txt and summarize it")
        self.assertEqual(outcome["status"], "stopped", outcome)
        events = self._impasses("rejection")
        self.assertEqual(len(events), 1)
        self.assertIn("http_get", events[0]["data"]["reason"])

    def test_reason_no_change_on_failed_compute(self):
        outcome = self.session.reason("what is 1 / 0")
        self.assertEqual(outcome["status"], "complete_with_failures", outcome)
        events = self._impasses("no_change")
        self.assertEqual(len(events), 1)
        self.assertIn("compute", events[0]["data"]["reason"])


if __name__ == "__main__":
    unittest.main()
