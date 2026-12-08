"""v1.5.4 field fixes (Section B + classifier parts of C).

B's v1.5.3 field test (2026-12-04): goal spam (1000+ goals,
meta questions queueing research), budget_day denials
(catalog agent's section), weak person binding (catalog
agent's), register panel missing in the frozen app. Claude
Packet 3 items 2/4/5/7: capabilities counted from truthy
strings, unconditional canned claims, consciousness
questions dumped to whoami, classifier traces.

Gates here: classifier corpus (all Packet 3.7 traces +
meta questions), capabilities gated on verified state,
goal dedupe + backlog migration, conversational questions
queue zero goals, B's exact questions replayed against a
fixture catalog (routing + dedupe asserted at this layer;
final binding is the catalog layer's gate), register
bundling, budget wording.
"""

from __future__ import annotations

import json
import os
import tempfile
import unittest
from datetime import datetime, timezone

from rhi_mynd.api import MyndSession, load_evidence_register
from rhi_mynd.conversation import classify_intent
from rhi_mynd.soar import Soar, topic_key

REPO_ROOT = os.path.dirname(os.path.dirname(
    os.path.abspath(__file__)))


class ClassifierCorpusTests(unittest.TestCase):
    def test_packet3_traces(self):
        self.assertEqual(classify_intent("Hi, how are you?"),
                         "status")
        self.assertEqual(classify_intent("Hello Bryan"),
                         "greeting")
        self.assertEqual(classify_intent("hello Ember"),
                         "greeting")
        self.assertIsNone(classify_intent(
            "Goodnight Moon is a children's book"))
        self.assertEqual(classify_intent(
            "Thank you very much for the answer"), "thanks")
        self.assertEqual(classify_intent("¿cómo estás?"),
                         "status")

    def test_consciousness_intent(self):
        for text in ("are you conscious", "are you sentient",
                     "are you alive", "do you have feelings",
                     "are you self aware", "do you feel sad"):
            self.assertEqual(classify_intent(text),
                             "consciousness", text)

    def test_meta_questions_conversational(self):
        self.assertEqual(classify_intent("what do you know"),
                         "capabilities")
        self.assertEqual(classify_intent(
            "what search tools do you have"), "capabilities")
        self.assertEqual(classify_intent("how do you search"),
                         "capabilities")
        self.assertEqual(classify_intent(
            "how do you search the web"), "capabilities")
        self.assertEqual(classify_intent(
            "what do you know about me"), "status")
        self.assertEqual(classify_intent(
            "what do you know about yourself"), "identity")

    def test_factual_never_swallowed(self):
        for text in (
                "what is the national bird",
                "who is the current president",
                "what do you know about entropy",
                "how do you search for flights",
                "what tools do you use to fix a car",
                "hello is a greeting",
                "Goodnight Moon is a children's book about "
                "a bunny saying goodnight",
                "hi what is the capital of France",
                "thanks, what is the capital of France"):
            self.assertIsNone(classify_intent(text), text)

    def test_greetings_thanks_goodbyes(self):
        for text in ("hello", "hello there friend", "hola",
                     "good morning Bryan", "hey there"):
            self.assertEqual(classify_intent(text), "greeting",
                             text)
        for text in ("thanks a lot", "thank you so much",
                     "gracias"):
            self.assertEqual(classify_intent(text), "thanks",
                             text)
        for text in ("goodbye", "goodnight moon",
                     "see you later", "goodbye Ember",
                     "ok bye"):
            self.assertEqual(classify_intent(text), "goodbye",
                             text)


class SessionBase(unittest.TestCase):
    def setUp(self):
        self._td = tempfile.TemporaryDirectory()
        self.addCleanup(self._td.cleanup)
        self.home = os.path.join(self._td.name, "brain")
        self.session = MyndSession.open(self.home)
        self.addCleanup(self.session.close)

    def open_goals(self):
        return [g for g in self.session.research_status()["goals"]
                if g["status"] == "open"]


class ConsciousnessReplyTests(SessionBase):
    def test_consciousness_grounded_mechanism_reply(self):
        reply = self.session.converse("are you conscious")
        self.assertEqual(reply["intent"], "consciousness")
        self.assertTrue(reply["grounded"])
        self.assertIn("PRE-TRIAL", reply["text"])
        self.assertIn("deterministic local", reply["text"])
        self.assertIn("no body, no senses", reply["text"])
        self.assertNotIn("feelings to report", reply["text"])

    def test_status_mechanism_phrasing(self):
        reply = self.session.converse("how are you")
        self.assertEqual(reply["intent"], "status")
        self.assertIn("statistics, not moods", reply["text"])
        self.assertIn("biological sense", reply["text"])
        self.assertNotIn("feelings to report", reply["text"])


class CapabilitiesGatingTests(SessionBase):
    def capabilities_text(self):
        return self.session.converse("what can you do")["text"]

    def test_default_state_gated_lines(self):
        text = self.capabilities_text()
        # cite_or_abstain is a default mechanical commitment.
        self.assertIn("cite-or-abstain", text)
        self.assertIn("verified as enforced by code", text)
        # No peers recorded: no swarm claim.
        self.assertNotIn("mynd swarm", text)

    def test_disabled_commitment_removes_its_line(self):
        commitments = self.session.soul()["commitments"]
        for commitment in commitments:
            if commitment["id"] == "cite_or_abstain":
                commitment["mechanical"] = False
                commitment["enforcement"] = None
        self.session.set_commitments(commitments)
        text = self.capabilities_text()
        self.assertNotIn("cite-or-abstain", text)
        self.assertNotIn("with citations on every claim", text)
        self.assertIn("no canon without corroboration", text)

    def test_unverified_commitment_not_counted(self):
        commitments = self.session.soul()["commitments"]
        for commitment in commitments:
            commitment["mechanical"] = False
            commitment["enforcement"] = None
        self.session.set_commitments(commitments)
        text = self.capabilities_text()
        self.assertIn("none currently verified as enforced "
                      "by code", text)
        self.assertNotIn("cite-or-abstain", text)

    def test_swarm_line_only_when_configured(self):
        from rhi_mynd.swarm import _record_peer
        self.assertNotIn("mynd swarm",
                         self.capabilities_text())
        _record_peer(self.home, "peer-instance-1")
        self.assertIn("mynd swarm", self.capabilities_text())


class GoalHygieneTests(SessionBase):
    def test_conversational_questions_queue_zero_goals(self):
        for text in ("what do you know",
                     "what search tools do you have",
                     "Hi, how are you?", "¿cómo estás?",
                     "are you conscious", "hello there friend"):
            result = self.session.ask_verified(text)
            self.assertIn("conversation", result, text)
        self.session.research_pulse()
        for goal in self.session.research_status()["goals"]:
            self.assertIsNone(
                classify_intent(goal["topic"]),
                f"conversational topic queued: {goal}")

    def test_learn_dedupes_by_normalized_topic(self):
        first = self.session.learn("entropy basics")
        self.assertIsNotNone(first["goal_id"])
        second = self.session.learn("Entropy basics!")
        self.assertTrue(second.get("deduped"))
        self.assertEqual(second["goal_id"], first["goal_id"])
        matching = [g for g in self.open_goals()
                    if topic_key(g["topic"])
                    == topic_key("entropy basics")]
        self.assertEqual(len(matching), 1)

    def test_learn_conversational_topic_queues_nothing(self):
        result = self.session.learn("what do you know")
        self.assertIsNone(result["goal_id"])
        self.assertEqual(result["goal_status"],
                         "conversational")
        self.assertEqual(self.open_goals(), [])

    def test_ask_catalog_dedupes_open_goal(self):
        first = self.session.ask_catalog(
            "what is the national bird")
        second = self.session.ask_catalog(
            "What is the national bird?")
        self.assertEqual(second["goal_id"], first["goal_id"])
        matching = [g for g in self.open_goals()
                    if topic_key(g["topic"])
                    == topic_key("what is the national bird")]
        self.assertEqual(len(matching), 1)

    def test_ask_catalog_conversational_no_goal(self):
        result = self.session.ask_catalog("hello there friend")
        self.assertIsNone(result["goal_id"])
        self.assertIn("conversation", result)
        self.assertEqual(self.open_goals(), [])

    def test_backlog_migration_dedupes_and_ledgers(self):
        bases = ["entropy basics", "roman roads",
                 "ocean tides", "volcano types",
                 "bee communication"]
        variants = []
        for base in bases:
            variants += [
                base, base.upper(), base + "?",
                "what is " + base, base + " please",
                base + "!", "tell me " + base,
                base.replace(" ", "  "), base + ".",
                "what is " + base + "?",
            ]
        self.assertEqual(len(variants), 50)
        ledger = self.session.mind.ledger
        for topic in variants:
            ledger.append("research_goal", {
                "topic": topic, "trigger": "unanswered_ask",
                "trigger_seq": None})
        for topic in ("what do you know",
                      "hello there friend",
                      "what search tools do you have"):
            ledger.append("research_goal", {
                "topic": topic, "trigger": "unanswered_ask",
                "trigger_seq": None})
        ledger.append("research_goal", {
            "topic": "what do you know", "trigger": "owner",
            "trigger_seq": None})
        self.session.close()

        with MyndSession.open(self.home) as session:
            migrations = [e for e in session.mind.ledger.entries()
                          if e["event"]
                          == "goal_dedupe_migration"]
            self.assertEqual(len(migrations), 1)
            data = migrations[0]["data"]
            self.assertEqual(data["before_open"], 54)
            self.assertEqual(data["after_open"], 6)
            self.assertEqual(data["duplicates_closed"], 45)
            self.assertEqual(data["conversational_closed"], 3)
            open_goals = [g for g in
                          session.research_status()["goals"]
                          if g["status"] == "open"]
            self.assertEqual(len(open_goals), 6)
            keys = {(topic_key(g["topic"]),
                     g.get("claim_hash") or "")
                    for g in open_goals}
            self.assertEqual(len(keys), 6)
        # Second load: nothing left to close, no new event.
        with MyndSession.open(self.home) as session:
            migrations = [e for e in session.mind.ledger.entries()
                          if e["event"]
                          == "goal_dedupe_migration"]
            self.assertEqual(len(migrations), 1)


class SoarDedupeTests(unittest.TestCase):
    def test_topic_key_variants(self):
        self.assertEqual(topic_key("What is the National Bird?"),
                         topic_key("national bird"))
        self.assertEqual(topic_key("entropy basics"),
                         topic_key("basics of entropy"))
        self.assertNotEqual(topic_key("national bird"),
                            topic_key("national anthem"))

    def test_soar_dedupe_goals(self):
        soar = Soar()
        soar._push_goal("reduce_pattern", "Entropy", 1.0)
        soar._push_goal("reduce_pattern", "entropy!", 1.0)
        soar._push_goal("seek_novelty", None, 1.0)
        dropped = soar.dedupe_goals()
        self.assertEqual(len(dropped), 1)
        self.assertEqual(dropped[0]["kept_goal_id"], 1)
        self.assertEqual(len(soar.active_goals()), 2)


def _j(obj) -> str:
    return json.dumps(obj)


def _wiki(pages) -> str:
    return _j({"pages": [{"title": t, "excerpt": e}
                          for t, e in pages]})


class BQuestionsReplayTests(unittest.TestCase):
    """B's exact questions against a fixture catalog.

    This layer guarantees routing (grounded path, not
    conversation), honest outcomes, and no goal spam on
    repeats. Final person/definition binding is the catalog
    layer's gate; where binding already lands, it is
    asserted, and where it abstains, the abstention must be
    honest with exactly one open goal."""

    def setUp(self):
        from rhi_mynd.catalog import (CatalogOrgan,
                                      load_seed_entries)
        from rhi_mynd.lattice import WorldPolicy
        from rhi_mynd.world import WorldInterface

        self._td = tempfile.TemporaryDirectory()
        self.addCleanup(self._td.cleanup)
        self.home = os.path.join(self._td.name, "brain")
        self.session = MyndSession.open(self.home,
                                        app_first_run=True)
        self.addCleanup(self.session.close)

        president = _wiki([(
            "President of the United States",
            "Donald Trump is the 47th and current president "
            "of the United States, serving since January 20, "
            "2025.")])
        bird = _wiki([(
            "Bald eagle",
            "The bald eagle is the national bird of the "
            "United States of America.")])

        def fetch(url, triggered_by):
            lowered = url.lower()
            if "wikipedia" in lowered:
                if "president" in lowered:
                    return True, president, "fixture"
                if "bird" in lowered or "eagle" in lowered:
                    return True, bird, "fixture"
                return True, _wiki([(
                    "United States",
                    "The United States is a country in North "
                    "America.")]), "fixture"
            return False, None, "no fixture for host"

        hosts = sorted({e.host for e in load_seed_entries()
                        if e.host})
        policy = WorldPolicy(
            inbox_roots=[os.path.join(self.home, "inbox")],
            outbox_dir=os.path.join(self.home, "outbox"),
            http_enabled=True, http_allowlist=hosts)
        world = WorldInterface(self.home, policy,
                               self.session.mind.gate,
                               self.session.mind.ledger)
        world.ensure_dirs()
        # Advancing clock: per-host politeness windows must
        # expire between asks or later consults rate-limit.
        self.clock = [datetime(2026, 12, 3, 17, 0,
                               tzinfo=timezone.utc).timestamp()]
        organ = CatalogOrgan(
            self.session.mind, world,
            self.session._research_organ(), self.home,
            config={"enabled": True, "top_k": 5,
                    "max_fetches_per_ask": 10,
                    "fetch_retry_backoff_s": 0},
            fetcher=fetch, now_fn=lambda: self.clock[0],
            sleep_fn=lambda _s: None)
        self.session._catalog_cache = organ
        self.session._catalog_mind_id = id(self.session.mind)

    def goals(self):
        return self.session.research_status()["goals"]

    def topic_goals(self, question, status=None):
        return [g for g in self.goals()
                if topic_key(g["topic"]) == topic_key(question)
                and (status is None or g["status"] == status)]

    def ask(self, question):
        self.clock[0] += 3600.0
        return self.session.ask_verified(question)

    def test_president_bound_and_no_open_spam(self):
        from rhi_mynd.shape import classify as classify_shape
        question = "who is the current president"
        self.assertIsNone(classify_intent(question))
        self.assertEqual(classify_shape(question)["shape"],
                         "person")
        result = self.ask(question)
        catalog = result.get("catalog") or {}
        self.assertFalse(catalog.get("abstained"))
        self.assertIn("Trump", catalog.get("answer") or "")
        claims = catalog.get("claims") or []
        self.assertTrue(claims)
        self.assertIn("Trump", claims[0]["text"])
        self.assertEqual(
            self.topic_goals(question, status="open"), [])
        # Repeat: still answered, and no open goal accumulates
        # (a re-consult of an unsettled claim may mint a goal
        # that completes; open spam is the field failure).
        repeat = self.ask(question)
        self.assertTrue(repeat.get("hits"))
        self.assertEqual(
            self.topic_goals(question, status="open"), [])
        self.assertLessEqual(len(self.topic_goals(question)), 2)

    def test_national_bird_routed_honest_no_spam(self):
        from rhi_mynd.shape import classify as classify_shape
        question = "what is the national bird"
        self.assertIsNone(classify_intent(question))
        self.assertEqual(classify_shape(question)["shape"],
                         "definition")
        result = self.ask(question)
        catalog = result.get("catalog") or {}
        claims = catalog.get("claims") or []
        bird_goals = self.topic_goals(question)
        self.assertEqual(len(bird_goals), 1)
        if claims:
            self.assertIn("eagle", claims[0]["text"].lower())
            self.assertEqual(bird_goals[0]["status"], "done")
            repeat = self.ask(question)
            self.assertTrue(repeat.get("hits"))
            self.assertEqual(
                self.topic_goals(question, status="open"), [])
        else:
            # Honest abstention (catalog-layer binding): the
            # question stays open as exactly one goal, and a
            # repeat ask reuses it instead of minting spam.
            self.assertTrue(catalog.get("abstained"))
            self.assertEqual(bird_goals[0]["status"], "open")
            self.clock[0] += 3600.0
            repeat = self.session.ask_catalog(
                "What is the national bird?")
            self.assertEqual(repeat["goal_id"],
                             bird_goals[0]["id"])
            self.assertEqual(len(self.topic_goals(question)), 1)

    def test_meta_questions_no_goals_beside_factual(self):
        self.session.ask_verified("who is the current president")
        before = {g["id"] for g in self.goals()}
        for text in ("what do you know",
                     "what search tools do you have",
                     "Hi, how are you?"):
            result = self.session.ask_verified(text)
            self.assertIn("conversation", result, text)
        self.assertEqual({g["id"] for g in self.goals()}, before)


class RegisterBundlingTests(unittest.TestCase):
    def test_bundled_copy_matches_root(self):
        with open(os.path.join(REPO_ROOT,
                               "EVIDENCE_REGISTER.yaml"),
                  "rb") as fh:
            root = fh.read()
        with open(os.path.join(REPO_ROOT, "rhi_mynd",
                               "EVIDENCE_REGISTER.yaml"),
                  "rb") as fh:
            bundled = fh.read()
        self.assertEqual(root, bundled)

    def test_loader_finds_bundled(self):
        result = load_evidence_register()
        self.assertTrue(result["available"])
        self.assertEqual(result["source"], "bundled")
        self.assertGreater(result["total"], 0)

    def test_loader_temp_package_layout(self):
        with tempfile.TemporaryDirectory() as td:
            pkg = os.path.join(td, "pkg")
            os.makedirs(pkg)
            with open(os.path.join(pkg,
                                   "EVIDENCE_REGISTER.yaml"),
                      "w", encoding="utf-8") as fh:
                fh.write("last_reviewed: 2026-12-07\n"
                         "claims:\n  - id: x\n"
                         "    status: demonstrated\n")
            result = load_evidence_register(pkg_dir=pkg,
                                            environ={})
            self.assertTrue(result["available"])
            self.assertEqual(result["source"], "bundled")
            self.assertEqual(result["total"], 1)
            self.assertEqual(result["last_reviewed"],
                             "2026-12-07")

    def test_env_and_home_overrides_win(self):
        with tempfile.TemporaryDirectory() as td:
            home = os.path.join(td, "home")
            os.makedirs(home)
            with open(os.path.join(home,
                                   "EVIDENCE_REGISTER.yaml"),
                      "w", encoding="utf-8") as fh:
                fh.write("claims:\n  - id: h\n"
                         "    status: planned\n")
            result = load_evidence_register(home=home,
                                            environ={})
            self.assertEqual(result["source"], "home")
            env_path = os.path.join(td, "env.yaml")
            with open(env_path, "w", encoding="utf-8") as fh:
                fh.write("claims:\n  - id: e\n"
                         "    status: open_defect\n")
            result = load_evidence_register(
                home=home,
                environ={"MYND_EVIDENCE_REGISTER": env_path})
            self.assertEqual(result["source"], "env")
            self.assertEqual(
                result["by_status"]["open_defect"], 1)

    def test_session_and_packaging(self):
        with tempfile.TemporaryDirectory() as td:
            with MyndSession.open(
                    os.path.join(td, "brain")) as session:
                result = session.evidence_register()
                self.assertTrue(result["available"])
        with open(os.path.join(REPO_ROOT, "pyproject.toml"),
                  encoding="utf-8") as fh:
            self.assertIn('"EVIDENCE_REGISTER.yaml"', fh.read())
        workflow = os.path.join(REPO_ROOT, ".github",
                                "workflows", "build.yml")
        with open(workflow, encoding="utf-8") as fh:
            self.assertIn("rhi_mynd/EVIDENCE_REGISTER.yaml",
                          fh.read())


class BudgetWordingTests(unittest.TestCase):
    def test_no_daily_budget_wording_in_field_files(self):
        for rel in ("rhi_mynd/cli.py", "rhi_mynd/api.py",
                    "rhi_mynd/conversation.py",
                    "rhi_mynd/soar.py", "rhi_mynd/mynd.py",
                    "rhi_mynd/app.py", "mynd_app.py"):
            with open(os.path.join(REPO_ROOT, rel),
                      encoding="utf-8") as fh:
                text = fh.read()
            self.assertNotIn("shared daily budget", text, rel)
            self.assertNotIn("share the daily budget", text, rel)
            self.assertNotIn("Fetch budget exhausted", text, rel)
            self.assertNotIn("budget_day", text, rel)


if __name__ == "__main__":
    unittest.main()
