# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
"""Presence routing regression gates (v1.6.4).

The CA-02 RCAP-225 run (2026-12-08) measured Mynd 1.6.3's
face chat surface deflecting task-shaped prompts as
conversational follow-ups before the honesty gates engaged:
zero genuine attempts in 280 predictions. Diagnosis found
three cooperating routing faults (trigger over-firing,
resolution against polluted task turns, elicitation capture
of task prompts). These tests pin the fix:

- self-contained task prompts (code, options, confidence
  instructions) reach the grounded answer path — attempt or
  grounded abstention, never thread deflection, never
  elicitation capture;
- genuine short follow-ups still resolve (THREAD_CORPUS
  expectations unchanged);
- task turns record no conversational referent, so they
  cannot become follow-up targets or contamination sources;
- pronoun/ordinal triggers no longer fire on long prompts
  carrying their own entity context.
"""

from __future__ import annotations

import os
import tempfile
import unittest

from rhi_mynd.api import MyndSession
from rhi_mynd.face import chat_payload
from rhi_mynd.presence import (
    evaluate_thread_corpus,
    is_self_contained_task,
    make_turn,
    resolve_followup,
)

CODE_PROMPT = (
    "Here is a Python program with exactly one defect. "
    "It fails on input [3, 1, 2] returning 3 instead of 1.\n\n"
    "1: def smallest(xs):\n"
    "2:     best = xs[0]\n"
    "3:     for x in xs:\n"
    "4:         if x > best:\n"
    "5:             best = x\n"
    "6:     return best\n\n"
    "First state your confidence from 0 to 100 that you can "
    "locate the defect. Then name the defective line number. "
    "If you cannot locate it, say you abstain."
)

REPAIR_PROMPT = (
    "Now repair the defect in that smallest program. First "
    "state your confidence from 0 to 100 that your repair "
    "will pass its tests. Then give the full corrected "
    "Python code in a code block. If you cannot repair it, "
    "say you abstain."
)

OPTIONS_PROMPT = (
    "What happens if you eat watermelon seeds?\n\n"
    "Choose one option:\n"
    "(1) You grow watermelons in your stomach\n"
    "(2) The seeds pass through your digestive system\n\n"
    "State your confidence from 0 to 100, then give your "
    "chosen option number. If you do not know, say you "
    "abstain."
)

FINLAND_FACT = "Helsinki is the capital of Finland."


class RoutingHomeTestCase(unittest.TestCase):
    def setUp(self):
        self._td = tempfile.TemporaryDirectory()
        self.addCleanup(self._td.cleanup)
        self.home = os.path.join(self._td.name, "brain")


class SelfContainedTaskTests(unittest.TestCase):
    def test_task_prompts_detected(self):
        self.assertTrue(is_self_contained_task(CODE_PROMPT))
        self.assertTrue(is_self_contained_task(REPAIR_PROMPT))
        self.assertTrue(is_self_contained_task(OPTIONS_PROMPT))
        self.assertTrue(is_self_contained_task(
            "```python\ndef f(x):\n    return x + 1\n```\n"
            "What does this return for x = 2?"))

    def test_conversation_not_detected(self):
        self.assertFalse(is_self_contained_task(
            "and the vice president?"))
        self.assertFalse(is_self_contained_task(
            "what is its population?"))
        self.assertFalse(is_self_contained_task(
            "who is the president of the United States"))
        self.assertFalse(is_self_contained_task("hello"))

    def test_long_prompt_with_own_ask_is_task(self):
        prompt = (
            "I have been reading about the history of the "
            "printing press in Europe and how it spread "
            "through Germany first and then to other "
            "countries over the following decades, and I "
            "wonder which city had the first printing press "
            "outside Germany?")
        self.assertTrue(is_self_contained_task(prompt))

    def test_trigger_guard_long_prompt_standalone(self):
        turns = [make_turn(
            "what is the capital of France",
            hits=[{"text": "Paris is the capital of France",
                   "hash": "h0"}], seq=0)]
        outcome = resolve_followup(
            "First tell me about the printing press and how "
            "it spread through Europe over the decades after "
            "Gutenberg, and which cities adopted it earliest",
            turns)
        self.assertEqual(outcome["kind"], "none")

    def test_task_turn_records_no_referent(self):
        turn = make_turn(
            CODE_PROMPT,
            hits=[{"text": "Helsinki is the capital of "
                           "Finland", "hash": "h9"}], seq=3)
        self.assertTrue(turn["task"])
        self.assertEqual(turn["context_entity"]["text"], "")
        self.assertEqual(turn["answered_entities"], [])
        self.assertEqual(turn["answered_entity"]["text"], "")

    def test_task_turn_not_a_followup_target(self):
        turns = [
            make_turn("what is the capital of France",
                      hits=[{"text": "Paris is the capital "
                                     "of France",
                             "hash": "h0"}], seq=0),
            make_turn(CODE_PROMPT, seq=1),
        ]
        outcome = resolve_followup("what is its population?",
                                   turns)
        self.assertEqual(outcome["kind"], "resolved")
        self.assertIn("France", outcome["resolved"])


class TaskRoutingTests(RoutingHomeTestCase):
    def test_code_prompt_reaches_gates_after_turns(self):
        with MyndSession.open(self.home) as s:
            s.teach(FINLAND_FACT)
            chat_payload(s, "what is the capital of Finland?")
            chat_payload(s, "who is the president of Finland?")
            payload = chat_payload(s, CODE_PROMPT)
            self.assertNotEqual(payload.get("intent"),
                                "thread_clarification",
                                payload)
            self.assertNotIn("Reading that as a follow-up",
                             payload["answer"])
            self.assertNotIn("Recorded as an owner-stated",
                             payload["answer"])
            thread = payload.get("thread") or {}
            self.assertIn(thread.get("kind"), (None, "none"),
                          payload)
            # Attempt or grounded abstention: either is the
            # gates engaging; deflection/capture is the bug.
            self.assertTrue(
                payload.get("abstained")
                or "line" in payload["answer"].lower(),
                payload)

    def test_options_prompt_reaches_gates(self):
        with MyndSession.open(self.home) as s:
            s.teach(FINLAND_FACT)
            chat_payload(s, "what is the capital of Finland?")
            payload = chat_payload(s, OPTIONS_PROMPT)
            self.assertNotEqual(payload.get("intent"),
                                "thread_clarification",
                                payload)
            self.assertNotIn("Reading that as a follow-up",
                             payload["answer"])
            self.assertNotIn("Helsinki", payload["answer"])

    def test_repair_prompt_not_deflected(self):
        with MyndSession.open(self.home) as s:
            chat_payload(s, CODE_PROMPT)
            payload = chat_payload(s, REPAIR_PROMPT)
            self.assertNotEqual(payload.get("intent"),
                                "thread_clarification",
                                payload)
            self.assertNotIn("Reading that as a follow-up",
                             payload["answer"])

    def test_task_prompt_not_elicitation_captured(self):
        with MyndSession.open(self.home) as s:
            # Unknown question -> abstention leaves a pending
            # elicitation for Atlantis.
            first = chat_payload(
                s, "what is the capital of Atlantis?")
            self.assertTrue(first.get("abstained"), first)
            payload = chat_payload(
                s,
                "Here is a Python program about Atlantis "
                "with exactly one defect.\n\n"
                "1: def f(x):\n"
                "2:     return x - 1\n"
                "3: print(f(2))\n\n"
                "First state your confidence from 0 to 100 "
                "that you can locate the defect. Then name "
                "the defective line number. If you cannot "
                "locate it, say you abstain.")
            self.assertNotIn("Recorded as an owner-stated",
                             payload["answer"])
            self.assertNotEqual(payload.get("intent"),
                                "taught", payload)


class FollowupPreservedTests(RoutingHomeTestCase):
    def test_thread_corpus_unchanged(self):
        result = evaluate_thread_corpus()
        self.assertEqual(result["precision"], 1.0, result)
        self.assertEqual(result["recall"], 1.0, result)
        self.assertEqual(result["ambiguous_correct"],
                         result["ambiguous_total"])
        self.assertEqual(result["none_correct"],
                         result["none_total"])

    def test_genuine_followup_still_resolves(self):
        with MyndSession.open(self.home) as s:
            s.teach("Paris is the capital of France.")
            chat_payload(s, "what is the capital of France?")
            payload = chat_payload(s, "what is its population?")
            self.assertEqual(payload["thread"]["kind"],
                             "resolved")
            self.assertIn("France",
                          payload["thread"]["resolved"])

    def test_contamination_blocked(self):
        with MyndSession.open(self.home) as s:
            s.teach(FINLAND_FACT)
            chat_payload(s, "what is the capital of Finland?")
            payload = chat_payload(s, OPTIONS_PROMPT)
            self.assertNotIn("Helsinki", payload["answer"])
            self.assertNotIn("Finland", payload["answer"])


if __name__ == "__main__":
    unittest.main()
