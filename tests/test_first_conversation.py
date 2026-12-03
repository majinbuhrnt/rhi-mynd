"""First-conversation fix tests (v1.5.0, B's Windows test).

Gates: (i) fresh-home app simulation — greeting gets a
conversational reply (no abstention, no research goal),
"who are you" answers from the grounded whoami, the
oldest-tree fixture answers sourced; (ii) no regression
(suite-level); (iii) embedded/library default unchanged —
catalog still off unless enabled, and existing homes are
never flipped silently.
"""

from __future__ import annotations

import json
import os
import tempfile
import unittest

from rhi_mynd.api import MyndSession
from rhi_mynd.conversation import classify_intent
from rhi_mynd.face import chat_payload


class ClassifyIntentTests(unittest.TestCase):
    def test_greetings(self):
        for text in ("hello", "hello there friend", "hi",
                     "hey there", "good morning", "Hello!"):
            self.assertEqual(classify_intent(text), "greeting",
                             text)

    def test_identity_capabilities_status(self):
        self.assertEqual(classify_intent("who are you"),
                         "identity")
        self.assertEqual(classify_intent("what are you"),
                         "identity")
        self.assertEqual(classify_intent("what can you do"),
                         "capabilities")
        self.assertEqual(classify_intent("how are you"),
                         "status")
        self.assertEqual(classify_intent("thanks"), "thanks")
        self.assertEqual(classify_intent("thank you"),
                         "thanks")
        self.assertEqual(classify_intent("goodbye"), "goodbye")

    def test_factual_questions_never_swallowed(self):
        for text in (
                "what is the oldest tree in the world",
                "what is the capital of France?",
                "who wrote Pride and Prejudice?",
                "weather in Dayton Ohio",
                "define serendipity",
                "how many moons does Jupiter have",
                "hi what is the capital of France",
                "hello, what is the population of Brazil",
                "the harbor lighthouse flashes night",
                "winter wheat grows best in the north field"):
            self.assertIsNone(classify_intent(text), text)


class FreshHomeAppTests(unittest.TestCase):
    def setUp(self):
        self._td = tempfile.TemporaryDirectory()
        self.addCleanup(self._td.cleanup)
        self.home = os.path.join(self._td.name, "brain")

    def test_app_fresh_home_catalog_on(self):
        with MyndSession.open(self.home, app_first_run=True) as s:
            self.assertTrue(s.catalog_status()["enabled"])
            events = [e["event"] for e in s.mind.ledger.entries()]
            self.assertIn("first_run_defaults", events)
        with open(os.path.join(self.home, "config.json")) as fh:
            cfg = json.load(fh)
        self.assertTrue(cfg["catalog"]["enabled"])

    def test_library_fresh_home_catalog_off(self):
        with MyndSession.open(self.home) as s:
            self.assertFalse(s.catalog_status()["enabled"])

    def test_existing_home_not_flipped(self):
        # v1.5.1: an existing home whose catalog-off is the
        # old default (no owner toggle) migrates ON at app
        # startup; an owner-set off is never flipped (see
        # tests/test_search_when_asked.py).
        with MyndSession.open(self.home) as s:
            self.assertFalse(s.catalog_status()["enabled"])
        with MyndSession.open(self.home, app_first_run=True) as s:
            self.assertTrue(s.catalog_status()["enabled"])
            self.assertTrue(s.catalog_migrated_on)

    def test_global_toggle(self):
        with MyndSession.open(self.home) as s:
            status = s.catalog_set_global(True)
            self.assertTrue(status["enabled"])
            status = s.catalog_set_global(False)
            self.assertFalse(status["enabled"])
            events = [e["event"] for e in s.mind.ledger.entries()]
            self.assertIn("catalog_global_toggled", events)


class FirstConversationTests(unittest.TestCase):
    def setUp(self):
        self._td = tempfile.TemporaryDirectory()
        self.addCleanup(self._td.cleanup)
        self.home = os.path.join(self._td.name, "brain")
        self.session = MyndSession.open(self.home,
                                        app_first_run=True)
        self.addCleanup(self.session.close)

    def test_greeting_no_abstention_no_goal(self):
        payload = chat_payload(self.session, "hello there friend")
        self.assertFalse(payload["abstained"])
        self.assertTrue(payload["conversational"])
        self.assertEqual(payload["intent"], "greeting")
        self.assertIsNone(payload["research_goal_id"])
        self.assertEqual(payload["claims"], [])
        goals = self.session.research_status()["goals"]
        self.assertEqual(goals, [])
        marked = [e for e in self.session.mind.ledger.entries()
                  if e["event"] == "host_query"
                  and e["data"].get("conversational")]
        self.assertEqual(len(marked), 1)
        self.assertEqual(marked[0]["data"]["intent"], "greeting")

    def test_who_are_you_grounded(self):
        payload = chat_payload(self.session, "who are you")
        self.assertFalse(payload["abstained"])
        self.assertEqual(payload["intent"], "identity")
        who = self.session.whoami()
        self.assertIn(who["text"].strip()[:40], payload["answer"])

    def test_capabilities_from_live_state(self):
        payload = chat_payload(self.session, "what can you do")
        self.assertEqual(payload["intent"], "capabilities")
        status = self.session.catalog_status()
        self.assertIn(str(status["entries"]), payload["answer"])
        self.assertIn("fragment", payload["answer"])

    def test_how_are_you_statistics_not_feelings(self):
        payload = chat_payload(self.session, "how are you")
        self.assertEqual(payload["intent"], "status")
        self.assertIn("statistics, not moods", payload["answer"])
        self.assertIn("canon", payload["answer"])

    def test_ask_conversational_no_research_gap(self):
        self.assertEqual(self.session.ask("hello"), [])
        result = self.session.research_pulse()
        goals = self.session.research_status()["goals"]
        self.assertFalse(any("hello" in g["topic"]
                             for g in goals))

    def test_oldest_tree_fixture_sourced(self):
        from benchmarks.catalog_qa import (
            QUESTIONS, _run_fixture_question)
        spec = next(s for s in QUESTIONS
                    if s["q"] == "what is the oldest tree in the world")
        row = _run_fixture_question(spec)
        self.assertTrue(row["correct"])
        self.assertFalse(row["abstained"])
        self.assertIn("Methuselah", row["answer"])

    def test_converse_deterministic_greeting(self):
        first = self.session.converse("hello there friend")
        second = self.session.converse("hello there friend")
        self.assertEqual(first["text"], second["text"])
        self.assertIsNone(self.session.converse(
            "what is the capital of France?"))


if __name__ == "__main__":
    unittest.main()
