"""Search-when-asked hotfix tests (v1.5.1, B's re-test).

B's existing v1.4.0 home kept the old catalog-off default,
so the face abstained on "whats the oldest tree in the
world?" and on "so shouldnt you look for the answer?" —
queueing research goals that could never run.

Gates:
(a) migrated home: old-default home -> app open -> catalog
    on (ledgered, banner state), oldest tree answered in
    the same turn;
(b) owner-off home: owner toggle survives app reopen;
    abstention names catalog-off + offers enable; goals
    labeled waiting-on-catalog;
(c) meta-prompt: abstain -> "so shouldn't you look for
    the answer?" -> catalog search fires on the pending
    question (enabling the catalog at the owner's word);
(d) catalog-on consult fires in the same turn for a
    shape-classified factual question;
(e) library opens never migrate.
"""

from __future__ import annotations

import json
import os
import tempfile
import unittest

from rhi_mynd.api import MyndSession
from rhi_mynd.conversation import classify_intent, is_search_prompt
from rhi_mynd.face import chat_payload, status_payload

OLDEST_TREE = "whats the oldest tree in the world?"


def _inject_fixture_catalog(session):
    """Bind a fixture-fed catalog organ (benchmark harness
    pattern) so chat-level tests run offline/deterministic."""
    from benchmarks.catalog_qa import (ALL_HOSTS, QUESTIONS,
                                       _fixture_fetcher)
    from rhi_mynd.catalog import CatalogOrgan
    from rhi_mynd.lattice import WorldPolicy
    from rhi_mynd.research import ResearchOrgan
    from rhi_mynd.world import WorldInterface

    spec = next(s for s in QUESTIONS
                if s["q"] == "what is the oldest tree in the world")
    home = session.store.home
    policy = WorldPolicy(
        inbox_roots=[os.path.join(home, "inbox")],
        outbox_dir=os.path.join(home, "outbox"),
        http_enabled=True, http_allowlist=list(ALL_HOSTS))
    world = WorldInterface(home, policy, session.mind.gate,
                           session.mind.ledger)
    world.ensure_dirs()
    research = ResearchOrgan(session.mind, world,
                             config={"max_fetches_per_day": 1000})
    organ = CatalogOrgan(
        session.mind, world, research, home,
        config={"enabled": True, "top_k": 5,
                "max_fetches_per_ask": 10},
        fetcher=_fixture_fetcher(spec["fixtures"]),
        now_fn=lambda: 1000.0)
    session._catalog_cache = organ
    session._catalog_mind_id = id(session.mind)
    return organ


class SearchPromptClassifyTests(unittest.TestCase):
    def test_meta_prompts(self):
        for text in ("so shouldnt you look for the answer?",
                     "so shouldn't you look for the answer?",
                     "look it up", "search for it", "go look",
                     "find out", "check it", "why don't you check",
                     "can you search for the answer please"):
            self.assertTrue(is_search_prompt(text), text)
            self.assertEqual(classify_intent(text),
                             "search_prompt", text)

    def test_new_topics_not_swallowed(self):
        for text in ("check the weather in Dayton Ohio",
                     "search for the capital of France",
                     "look up the oldest tree",
                     "find out who wrote Hamlet",
                     "what is the oldest tree in the world"):
            self.assertFalse(is_search_prompt(text), text)


class MigratedHomeTests(unittest.TestCase):
    def setUp(self):
        self._td = tempfile.TemporaryDirectory()
        self.addCleanup(self._td.cleanup)
        self.home = os.path.join(self._td.name, "brain")

    def test_old_default_home_migrates_on(self):
        # Home created the pre-v1.5 way: catalog off, and no
        # owner ever toggled it.
        with MyndSession.open(self.home) as s:
            self.assertFalse(s.catalog_status()["enabled"])
            self.assertFalse(s.store.catalog_owner_set())
        with MyndSession.open(self.home, app_first_run=True) as s:
            self.assertTrue(s.catalog_status()["enabled"])
            self.assertTrue(s.catalog_migrated_on)
            events = [e["event"] for e in s.mind.ledger.entries()]
            self.assertIn("catalog_migrated_on", events)
            payload = status_payload(s)
            self.assertTrue(payload["catalog"]["migrated_on"])
            self.assertTrue(payload["catalog"]["enabled"])
        with open(os.path.join(self.home, "config.json")) as fh:
            cfg = json.load(fh)
        self.assertTrue(cfg["catalog"]["enabled"])
        self.assertFalse(cfg["catalog"].get("owner_set"))

    def test_migrated_home_answers_oldest_tree(self):
        with MyndSession.open(self.home) as s:
            pass
        with MyndSession.open(self.home, app_first_run=True) as s:
            _inject_fixture_catalog(s)
            payload = chat_payload(s, OLDEST_TREE)
            self.assertFalse(payload["abstained"], payload)
            self.assertTrue(payload["catalog_used"])
            self.assertIn("Methuselah", payload["answer"])

    def test_library_open_never_migrates(self):
        with MyndSession.open(self.home) as s:
            pass
        with MyndSession.open(self.home) as s:
            self.assertFalse(s.catalog_status()["enabled"])
            self.assertFalse(s.catalog_migrated_on)
            events = [e["event"] for e in s.mind.ledger.entries()]
            self.assertNotIn("catalog_migrated_on", events)


class OwnerOffTests(unittest.TestCase):
    def setUp(self):
        self._td = tempfile.TemporaryDirectory()
        self.addCleanup(self._td.cleanup)
        self.home = os.path.join(self._td.name, "brain")
        with MyndSession.open(self.home, app_first_run=True) as s:
            s.catalog_set_global(False)

    def test_owner_off_survives_app_reopen(self):
        with MyndSession.open(self.home, app_first_run=True) as s:
            self.assertFalse(s.catalog_status()["enabled"])
            self.assertFalse(s.catalog_migrated_on)
            self.assertTrue(s.store.catalog_owner_set())
            events = [e["event"] for e in s.mind.ledger.entries()]
            self.assertNotIn("catalog_migrated_on", events)

    def test_abstention_names_catalog_off(self):
        with MyndSession.open(self.home, app_first_run=True) as s:
            payload = chat_payload(s, OLDEST_TREE)
            self.assertTrue(payload["abstained"])
            self.assertTrue(payload["catalog_off"])
            self.assertIn("switched off", payload["answer"])
            self.assertNotIn("after I've had a chance to learn",
                             payload["answer"])
            action = payload["catalog_enable_action"]
            self.assertEqual(action["endpoint"],
                             "/api/catalog/global")
            self.assertEqual(action["body"], {"enabled": True})
            self.assertEqual(payload["research_goal_waiting_on"],
                             "catalog")
            goals = s.research_status()["goals"]
            open_goals = [g for g in goals
                          if g["status"] == "open"]
            self.assertTrue(open_goals)
            self.assertTrue(all(
                g.get("waiting_on") == "catalog"
                for g in open_goals))

    def test_api_catalog_off_fields(self):
        with MyndSession.open(self.home, app_first_run=True) as s:
            result = s.ask_verified(OLDEST_TREE)
            self.assertEqual(result["crosscheck"]["outcome"],
                             "catalog_disabled")
            self.assertTrue(result["catalog_off"])
            self.assertEqual(
                result["enable_action"]["method"],
                "catalog_set_global")


class SearchOnPromptTests(unittest.TestCase):
    def setUp(self):
        self._td = tempfile.TemporaryDirectory()
        self.addCleanup(self._td.cleanup)
        self.home = os.path.join(self._td.name, "brain")

    def test_meta_prompt_searches_pending_question(self):
        with MyndSession.open(self.home, app_first_run=True) as s:
            s.catalog_set_global(False)
            first = chat_payload(s, OLDEST_TREE)
            self.assertTrue(first["abstained"])
            organ = _inject_fixture_catalog(s)
            organ.config["enabled"] = False
            # Keep the fixture organ across the owner-word
            # enable (production rebuilds a live organ; the
            # enable semantics are what is under test).
            def enable(enabled, origin="owner"):
                s.store.set_catalog_enabled(bool(enabled),
                                            owner=True)
                organ.config["enabled"] = bool(enabled)
                s.mind.ledger.append("catalog_global_toggled", {
                    "enabled": bool(enabled), "origin": origin})
                return s.catalog_status()
            s.catalog_set_global = enable
            second = chat_payload(
                s, "so shouldnt you look for the answer?")
            self.assertFalse(second["abstained"], second)
            self.assertEqual(second["searched_for"], OLDEST_TREE)
            self.assertIn("Methuselah", second["answer"])
            self.assertTrue(s.catalog_status()["enabled"])

    def test_meta_prompt_nothing_pending(self):
        with MyndSession.open(self.home, app_first_run=True) as s:
            payload = chat_payload(s, "look it up")
            self.assertFalse(payload["abstained"])
            self.assertTrue(payload["conversational"])
            self.assertIn("Nothing is pending", payload["answer"])

    def test_catalog_on_consult_fires_same_turn(self):
        with MyndSession.open(self.home, app_first_run=True) as s:
            _inject_fixture_catalog(s)
            payload = chat_payload(s, OLDEST_TREE)
            self.assertFalse(payload["abstained"], payload)
            self.assertTrue(payload["catalog_used"])
            self.assertTrue(payload["crosscheck"]["performed"])
            self.assertIn("Methuselah", payload["answer"])


if __name__ == "__main__":
    unittest.main()
