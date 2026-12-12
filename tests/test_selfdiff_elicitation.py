# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
"""Self-diff + elicitation (2.0 pure-logic modules).

Self-diff: lines only from actual ledger events, seq-sourced,
honest empty/routine windows, propagation grouping, unknown and
malformed entries handled. Elicitation: fires only when genuinely
unsure (low margin, contested/contradicted leader, low confidence,
no-hit near-miss), never on a confident clear answer; session cap,
dedupe, and dismissal suppression; record_answer shape.
"""
import unittest

from rhi_mynd.elicitation import (
    decide_elicitation, dismiss, new_state, record_answer)
from rhi_mynd.selfdiff import build_self_diff


def entry(seq, event, data=None):
    return {"seq": seq, "ts": "2026-12-12T00:00:00+00:00",
            "event": event, "data": data or {},
            "prev": "0" * 64, "hash": "f" * 64}


def hit(text, hash_, score=None, **flags):
    base = {"text": text, "hash": hash_, "activation": 1.0,
            "canon": False, "tier": "claim", "contested": False,
            "stale": False, "correction": None,
            "subject": "", "predicate": "", "value": "",
            "learned_from": []}
    if score is not None:
        base["gate_score"] = score
    base.update(flags)
    return base


class SelfDiffTest(unittest.TestCase):
    def test_canon_correction_teaching_lines_are_sourced(self):
        entries = [
            entry(0, "session_start"),
            entry(1, "canon_ratified",
                  {"hash": "a" * 64, "text": "the sky is blue",
                   "survivals": 3}),
            entry(2, "owner_teaching",
                  {"handle": "owner", "text": "Roxy is the dog",
                   "hash": "b" * 64}),
            entry(3, "claim_correction",
                  {"old_hash": "c" * 64, "new_hash": "d" * 64,
                   "question": "what color is the lighthouse",
                   "handle": "owner"}),
        ]
        diff = build_self_diff(entries)
        self.assertEqual(diff["since_seq"], -1)
        self.assertEqual(diff["until_seq"], 3)
        self.assertEqual(diff["counts"]["new_canons"], 1)
        self.assertEqual(diff["counts"]["teachings"], 1)
        self.assertEqual(diff["counts"]["corrections"], 1)
        self.assertEqual(diff["counts"]["other_events"], 1)
        joined = "\n".join(diff["lines"])
        self.assertIn("the sky is blue", joined)
        self.assertIn("became canon", joined)
        self.assertIn("Roxy is the dog", joined)
        self.assertIn("correction replaced", joined)
        self.assertEqual([c["seq"] for c in diff["changes"]], [1, 2, 3])
        self.assertEqual([c["text"] for c in diff["changes"]],
                         diff["lines"])

    def test_empty_and_routine_windows_say_so_plainly(self):
        empty = build_self_diff([])
        self.assertEqual(len(empty["lines"]), 1)
        self.assertIn("empty", empty["lines"][0])
        self.assertEqual(empty["changes"], [])

        routine = build_self_diff(
            [entry(0, "session_start"), entry(1, "host_query"),
             entry(2, "oct_update")], since_seq=0)
        self.assertEqual(routine["since_seq"], 0)
        self.assertEqual(routine["until_seq"], 2)
        self.assertIn("No canon, correction, teaching, rebirth",
                      routine["lines"][0])
        self.assertIn("2 routine", routine["lines"][0])
        self.assertEqual(routine["changes"], [])

        past_head = build_self_diff([entry(0, "session_start")],
                                    since_seq=5)
        self.assertIn("Nothing changed", past_head["lines"][0])

    def test_since_seq_is_exclusive_and_order_independent(self):
        entries = [
            entry(2, "canon_ratified", {"hash": "a" * 64,
                                        "text": "later canon"}),
            entry(1, "canon_ratified", {"hash": "b" * 64,
                                        "text": "earlier canon"}),
        ]
        diff = build_self_diff(entries, since_seq=1)
        self.assertEqual(diff["counts"]["new_canons"], 1)
        self.assertIn("later canon", diff["lines"][0])
        self.assertEqual(build_self_diff(entries),
                         build_self_diff(list(reversed(entries))))

    def test_propagation_groups_by_source_with_all_seqs(self):
        entries = [
            entry(1, "claim_correction",
                  {"old_hash": "c" * 64, "new_hash": "d" * 64}),
            entry(2, "correction_propagated",
                  {"hash": "e" * 64, "source_hash": "c" * 64,
                   "correcting_hash": "d" * 64, "depth": 1}),
            entry(3, "correction_propagated",
                  {"hash": "f" * 64, "source_hash": "c" * 64,
                   "correcting_hash": "d" * 64, "depth": 2}),
        ]
        diff = build_self_diff(entries)
        self.assertEqual(diff["counts"]["correction_propagations"], 2)
        grouped = [c for c in diff["changes"]
                   if c["kind"] == "correction_propagation"]
        self.assertEqual(len(grouped), 1)
        self.assertEqual(grouped[0]["seqs"], [2, 3])
        self.assertIn("2 dependent", grouped[0]["text"])

    def test_settled_rebirth_method_and_unknown_events(self):
        entries = [
            entry(1, "claim_promoted",
                  {"hash": "a" * 64, "via": "corroboration"}),
            entry(2, "canon_confirmed", {"hash": "b" * 64,
                                         "text": "confirmed canon"}),
            entry(3, "rebirth_complete",
                  {"cycle": 2, "new_canons": ["a" * 64],
                   "dropped": ["x" * 64, "y" * 64]}),
            entry(4, "method_promoted",
                  {"method_id": "method-0001-abcd",
                   "canon_name": "check_first", "canon_version": 1}),
            entry(5, "some_future_event", {"hash": "z" * 64}),
            {"event": "canon_ratified"},  # malformed: no seq
            "not a dict",
        ]
        diff = build_self_diff(entries)
        self.assertEqual(diff["counts"]["settled_shifts"], 2)
        self.assertEqual(diff["counts"]["rebirths"], 1)
        self.assertEqual(diff["counts"]["methods_promoted"], 1)
        self.assertEqual(diff["counts"]["other_events"], 1)
        self.assertEqual(diff["counts"]["malformed_entries"], 2)
        joined = "\n".join(diff["lines"])
        self.assertIn("Rebirth 2 completed: 1 new canon(s), "
                      "2 fragment(s) dropped", joined)
        self.assertIn("check_first", joined)
        self.assertNotIn("some_future_event", joined)

    def test_memory_names_claims_and_reports_current(self):
        class Frag:
            def __init__(self, hash_, text, canon=False,
                         contested=False, archived=False):
                self.hash, self.text = hash_, text
                self.canon, self.contested = canon, contested
                self.archived = archived

        class Memory:
            def fragments(self, include_archived=False):
                return [Frag("a" * 64, "the harbor light is white",
                             canon=True, contested=True),
                        Frag("b" * 64, "archived note", archived=True)]

        diff = build_self_diff(
            [entry(1, "canon_contested", {"canon_hash": "a" * 64})],
            memory=Memory())
        self.assertIn("the harbor light is white", diff["lines"][0])
        self.assertEqual(diff["current"],
                         {"fragments": 1, "canons": 1, "contested": 1})


class ElicitationTest(unittest.TestCase):
    def test_confident_clear_answer_does_not_fire(self):
        settled = hit("The harbor light is white.", "a" * 64,
                      score=0.91, canon=True, tier="canon")
        runner = hit("The harbor light is amber.", "b" * 64,
                     score=0.89)
        # Settled leader over unsettled runner-up: clear standing
        # even inside the margin.
        self.assertIsNone(decide_elicitation(
            {"hits": [settled, runner], "question": "light color?"}))
        clear = hit("The harbor light is white.", "a" * 64, score=0.9)
        weak = hit("Boats use the harbor.", "b" * 64, score=0.4)
        self.assertIsNone(decide_elicitation({"hits": [clear, weak]}))
        # Bare ask() hit list, no scores: activation is not confidence.
        self.assertIsNone(decide_elicitation([clear, weak]))
        # No hits, no near misses: open unknown, not this module.
        self.assertIsNone(decide_elicitation(
            {"hits": [], "question": "anything?"}))
        # Conversational / already-eliciting results never fire.
        self.assertIsNone(decide_elicitation(
            {"hits": [], "conversation": {"intent": "greeting"}}))
        self.assertIsNone(decide_elicitation(
            {"hits": [hit("x", "a" * 64, score=0.1)],
             "elicitation": {"question": "already asked"}}))

    def test_low_margin_fires_and_names_both_claims(self):
        result = {"hits": [
            hit("The harbor light is white.", "a" * 64, score=0.62),
            hit("The harbor light is amber.", "b" * 64, score=0.60)],
            "question": "what color is the harbor light"}
        elicitation = decide_elicitation(result)
        self.assertIsNotNone(elicitation)
        self.assertEqual(elicitation["reason"], "low_margin")
        self.assertIn("white", elicitation["question"])
        self.assertIn("amber", elicitation["question"])
        self.assertEqual(
            [c["hash"] for c in elicitation["candidates"]],
            ["a" * 64, "b" * 64])
        self.assertTrue(elicitation["key"].startswith("elicit-"))
        # Same value restated is agreement, not competition.
        agreeing = {"hits": [
            hit("The light is white.", "a" * 64, score=0.62,
                subject="light", predicate="color", value="white"),
            hit("White is the light color.", "b" * 64, score=0.61,
                subject="light", predicate="color", value="white")]}
        self.assertIsNone(decide_elicitation(agreeing))

    def test_contested_and_contradicted_leaders_fire(self):
        contested = {"hits": [
            hit("The light is amber.", "a" * 64, score=0.8,
                contested=True)]}
        elicitation = decide_elicitation(contested)
        self.assertEqual(elicitation["reason"], "contested_leader")
        self.assertIn("contested", elicitation["question"])

        # A settled hit behind the contested leader answers instead.
        backed = {"hits": [
            hit("The light is amber.", "a" * 64, score=0.8,
                contested=True),
            hit("The light is white.", "b" * 64, score=0.7,
                canon=True, tier="canon")]}
        self.assertIsNone(decide_elicitation(backed))

        contradicted = {
            "hits": [hit("The light is amber.", "a" * 64, score=0.8,
                         contested=True, contradicted=True)],
            "crosscheck": {"outcome": "contradicted"},
            "catalog": {"claims": [
                {"text": "The light is white.", "hash": "c" * 64}]},
        }
        elicitation = decide_elicitation(contradicted)
        self.assertEqual(elicitation["reason"], "contradicted_leader")
        self.assertIn("amber", elicitation["question"])
        self.assertIn("white", elicitation["question"])

    def test_low_confidence_and_near_miss_fire(self):
        weak = {"hits": [hit("Maybe the light is green.", "a" * 64,
                             score=0.2)],
                "question": "light color?"}
        elicitation = decide_elicitation(weak)
        self.assertEqual(elicitation["reason"], "low_confidence")

        flagged = {"hits": [hit("The light is green.", "a" * 64,
                                low_confidence=True)]}
        self.assertEqual(decide_elicitation(flagged)["reason"],
                         "low_confidence")

        near = {"hits": [], "question": "light color?",
                "near_misses": [
                    hit("The light is white.", "a" * 64, score=0.3),
                    hit("The light is amber.", "b" * 64, score=0.28),
                    hit("Unrelated harbor note.", "c" * 64, score=0.05)]}
        elicitation = decide_elicitation(near)
        self.assertEqual(elicitation["reason"], "no_hit_near_miss")
        self.assertEqual(len(elicitation["candidates"]), 2)
        self.assertIn("white", elicitation["question"])

    def test_rate_limit_dedupe_and_dismissal(self):
        state = new_state()

        def unsure(n):
            return {"hits": [
                hit(f"Claim {n} says yes.", f"{n}" * 64, score=0.6),
                hit(f"Claim {n} says no.", f"{n + 5}" * 64,
                    score=0.59)]}

        first = decide_elicitation(unsure(1), state=state)
        self.assertIsNotNone(first)
        # Same key never twice.
        self.assertIsNone(decide_elicitation(unsure(1), state=state))
        self.assertIsNotNone(decide_elicitation(unsure(2), state=state))
        third = decide_elicitation(unsure(3), state=state)
        self.assertIsNotNone(third)
        # Session cap (default 3) reached.
        self.assertIsNone(decide_elicitation(unsure(4), state=state))
        self.assertEqual(state["count"], 3)

        # Dismissal suppresses even in a fresh session state.
        fresh = new_state()
        outcome = dismiss(fresh, first)
        self.assertEqual(outcome["dismissed_key"], first["key"])
        self.assertTrue(outcome["suppressed"])
        self.assertIsNone(decide_elicitation(unsure(1), state=fresh))

        # Config can tighten the cap.
        tight = new_state()
        self.assertIsNone(decide_elicitation(
            unsure(1), state=tight, config={"max_per_session": 0}))

    def test_record_answer_shape_and_suppression(self):
        state = new_state()
        elicitation = decide_elicitation({"hits": [
            hit("The light is white.", "a" * 64, score=0.62),
            hit("The light is amber.", "b" * 64, score=0.60)]},
            state=state)
        action = record_answer(
            state, elicitation, "  The harbor light is white.  ")
        self.assertEqual(action["teach_text"],
                         "The harbor light is white.")
        self.assertEqual(action["resolves_key"], elicitation["key"])
        self.assertEqual(action["ledger_event"], "elicitation_answered")
        self.assertEqual(action["data"]["answer"],
                         "The harbor light is white.")
        self.assertEqual(action["data"]["candidate_hashes"],
                         ["a" * 64, "b" * 64])
        self.assertIn(elicitation["key"], state["answered_keys"])
        # Answered keys are not re-asked.
        self.assertIsNone(decide_elicitation({"hits": [
            hit("The light is white.", "a" * 64, score=0.62),
            hit("The light is amber.", "b" * 64, score=0.60)]},
            state=state))
        # Empty answer teaches nothing, plainly.
        empty = record_answer(state, elicitation, "   ")
        self.assertIsNone(empty["teach_text"])
        self.assertIsNone(empty["ledger_event"])
        self.assertEqual(empty["error"], "empty_answer")


if __name__ == "__main__":
    unittest.main()
