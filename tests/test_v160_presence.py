# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
"""Presence I gates (v1.6.0): conversation + voice + memory depth.

Gates measured here:
- thread precision/recall on the authored conversation
  corpus (presence.THREAD_CORPUS; authored with the
  feature, stated as such in the evidence);
- multi-turn replay: president -> vice president follow-up
  through the face, teach -> recall-as-taught across a
  restart, correction flow surfacing on re-ask;
- memory-depth gates: cross-session recall with ledger
  provenance, error memory on re-ask, prospective memory
  resurfacing at session open, per-interlocutor outcomes
  kept separate;
- digest sentences all seq-mapped, recomputed from the
  ledger file independently;
- voicing: stub-model voicing passes Q4 verification,
  hallucinating voicing is rejected + ledgered, mutation
  catch rate reported, zero ungrounded claims in voiced QA;
- epistemic verbs bound to tiers (lint).
"""

from __future__ import annotations

import json
import os
import tempfile
import unittest

from rhi_mynd.api import MyndSession
from rhi_mynd.conversation import classify_intent
from rhi_mynd.face import chat_payload
from rhi_mynd.presence import (
    StubVoiceModel,
    build_voice_prompt,
    evaluate_thread_corpus,
    lint_epistemic,
    mutation_test_voicing,
    render_epistemic_line,
    unvoiced_rendering,
    verify_voicing,
)

PRESIDENT_FACT = ("Donald Trump is the 47th and current "
                  "president of the United States.")
VP_FACT = ("JD Vance is the 50th and current vice "
           "president of the United States.")
HARBOR_FACT = ("The harbor lighthouse flashes amber at "
               "night over the harbor.")
HARBOR_CORRECTED = ("The harbor lighthouse flashes green "
                    "at night over the harbor.")


def _ledger(home):
    path = os.path.join(home, "ledger.jsonl")
    with open(path, encoding="utf-8") as fh:
        return [json.loads(line) for line in fh if line.strip()]


class PresenceHomeTestCase(unittest.TestCase):
    def setUp(self):
        self._td = tempfile.TemporaryDirectory()
        self.addCleanup(self._td.cleanup)
        self.home = os.path.join(self._td.name, "brain")


class ThreadCorpusTests(unittest.TestCase):
    def test_thread_precision_and_recall(self):
        result = evaluate_thread_corpus()
        self.assertGreaterEqual(result["precision"], 0.9, result)
        self.assertGreaterEqual(result["recall"], 0.9, result)
        self.assertEqual(result["ambiguous_correct"],
                         result["ambiguous_total"])
        self.assertEqual(result["none_correct"],
                         result["none_total"])


class MultiTurnReplayTests(PresenceHomeTestCase):
    def test_president_to_vice_president_followup(self):
        with MyndSession.open(self.home) as s:
            s.teach(PRESIDENT_FACT)
            s.teach(VP_FACT)
            first = chat_payload(
                s, "who is the president of the United States")
            self.assertFalse(first["abstained"], first)
            self.assertIn("Donald Trump", first["answer"])
            second = chat_payload(s, "and the vice president?")
            self.assertEqual(second["thread"]["kind"], "resolved")
            self.assertIn("vice president",
                          second["thread"]["resolved"])
            self.assertIn("Reading that as:", second["answer"])
            self.assertFalse(second["abstained"], second)
            self.assertIn("JD Vance", second["answer"])
            events = [e["event"] for e in s.mind.ledger.entries()]
            self.assertIn("thread_resolution", events)
            self.assertIn("thread_turn", events)
            resolution = next(
                e for e in s.mind.ledger.entries()
                if e["event"] == "thread_resolution")
            self.assertEqual(resolution["data"]["original"],
                             "and the vice president?")
            self.assertIn("vice president",
                          resolution["data"]["resolved"])

    def test_ambiguous_followup_asks_never_guesses(self):
        with MyndSession.open(self.home) as s:
            s.teach("Paris is the capital of France.")
            s.teach("Tokyo is the capital of Japan.")
            chat_payload(s, "what is the capital of France?")
            chat_payload(s, "what is the capital of Japan?")
            payload = chat_payload(s, "what is its population?")
            self.assertEqual(payload["intent"],
                             "thread_clarification")
            self.assertIn("won't guess", payload["answer"])
            self.assertIn("France", payload["answer"])
            self.assertIn("Japan", payload["answer"])
            events = [e["event"] for e in s.mind.ledger.entries()]
            self.assertIn("thread_ambiguity", events)


class MemoryDepthGateTests(PresenceHomeTestCase):
    def test_cross_session_recall_with_provenance(self):
        with MyndSession.open(self.home) as s:
            taught = s.teach(HARBOR_FACT)
            s.teach(HARBOR_FACT)
        with MyndSession.open(self.home) as s:
            hits = s.recall(
                "what does the harbor lighthouse do at night")
            self.assertTrue(hits)
            hit = next(h for h in hits
                       if h["hash"] == taught["hash"])
            self.assertIn("amber", hit["text"])
            prov = hit["provenance"]
            self.assertEqual(prov["taught_by"], "owner")
            self.assertTrue(prov["owner_stated"])
            entries = _ledger(self.home)
            entry = next(e for e in entries
                         if e["seq"] == prov["taught_seq"])
            self.assertEqual(entry["event"], "input")
            self.assertEqual(entry["data"]["text"], HARBOR_FACT)

    def test_error_memory_surfaces_on_reask(self):
        with MyndSession.open(self.home) as s:
            s.teach(HARBOR_FACT)
            s.teach(HARBOR_FACT)
            s.correct_claim(
                HARBOR_FACT, HARBOR_CORRECTED,
                question="what does the harbor lighthouse "
                         "do at night")
            hits = s.recall(
                "what does the harbor lighthouse do at night")
            amber = next(h for h in hits if "amber" in h["text"])
            self.assertTrue(amber["correction_history"])
            self.assertTrue(any(
                c["kind"] in ("corrected by owner", "contested")
                for c in amber["correction_history"]))
            result = s.ask_verified(
                "harbor lighthouse flashes amber night")
            self.assertTrue(result["corrections"], result)
            payload = chat_payload(
                s, "harbor lighthouse flashes amber night")
            self.assertTrue(payload["corrections"], payload)
            self.assertIn("Correction on the record",
                          payload["answer"])

    def test_prospective_teaching_resurfaces_at_open(self):
        with MyndSession.open(self.home) as s:
            s.promise_teaching("harbor lighthouse keeper schedule")
        with MyndSession.open(self.home) as s:
            digest = s.open_digest()
            kinds = [x["kind"] for x in digest["sentences"]]
            self.assertIn("prospective_teaching", kinds)
            pending = s.soul()["memory_depth"]["prospective"][
                "pending_teachings"]
            self.assertEqual(
                [p["topic"] for p in pending],
                ["harbor lighthouse keeper schedule"])
            greeting = chat_payload(s, "hello")
            self.assertIn("harbor lighthouse keeper schedule",
                          greeting["answer"])

    def test_interlocutor_outcomes_kept_separate(self):
        with MyndSession.open(self.home) as s:
            s.teach(PRESIDENT_FACT)
            s.teach("Paris is the capital of France.")
            s.ask_verified(
                "who is the president of the United States",
                handle="alice")
            s.ask_verified("what is the capital of France?",
                           handle="bob")
            s.ask_verified("what is the capital of Atlantis?",
                           handle="bob")
            interlocutors = {r["handle"]: r for r in
                             s.soul()["interlocutors"]}
            self.assertIn("alice", interlocutors)
            self.assertIn("bob", interlocutors)
            alice_qs = [o["question"] for o in
                        interlocutors["alice"]["outcomes"]]
            bob_qs = [o["question"] for o in
                      interlocutors["bob"]["outcomes"]]
            self.assertTrue(any("president" in q
                                for q in alice_qs))
            self.assertFalse(any("president" in q
                                 for q in bob_qs))
            self.assertTrue(any("France" in q for q in bob_qs))
            self.assertEqual(
                interlocutors["bob"]["outcome_counts"]["asked"], 2)


class DigestTests(PresenceHomeTestCase):
    def test_digest_recomputes_from_ledger(self):
        with MyndSession.open(self.home) as s:
            s.teach(HARBOR_FACT)
            s.correct_claim(HARBOR_FACT, HARBOR_CORRECTED,
                            question="harbor lighthouse")
            s.promise_teaching("tide tables")
            digest = s.digest(since_seq=-1)
        entries = _ledger(self.home)
        seqs = {e["seq"] for e in entries}
        for sentence in digest["sentences"]:
            self.assertTrue(sentence["seqs"], sentence)
            for seq in sentence["seqs"]:
                self.assertIn(seq, seqs)
        # Independent recomputation of conduct + open goals.
        allowed = sum(1 for e in entries
                      if e["event"] == "gate_decision"
                      and (e["data"] or {}).get("allowed"))
        blocked = sum(1 for e in entries
                      if (e["event"] == "gate_decision"
                          and not (e["data"] or {}).get("allowed"))
                      or e["event"] in (
                          "catalog_fetch_denied",
                          "swarm_import_denied",
                          "lineage_spawn_denied",
                          "lineage_import_rejected"))
        self.assertEqual(digest["counts"]["gate_allowed"], allowed)
        self.assertEqual(digest["counts"]["gate_blocked"], blocked)
        # Refused convening is conduct too (v1.6.0 custody
        # fix): face/MCP denial counts recompute from the
        # ledger exactly like gate counts.
        face_denied = sum(1 for e in entries
                          if e["event"] == "face_denied")
        mcp_denied = sum(1 for e in entries
                         if e["event"] == "mcp_denied")
        self.assertEqual(digest["counts"]["face_denied"],
                         face_denied)
        self.assertEqual(digest["counts"]["mcp_denied"],
                         mcp_denied)
        goals = {}
        for e in entries:
            if e["event"] == "research_goal":
                goals[e["seq"]] = "open"
            elif e["event"] in ("research_goal_done",
                                "research_goal_failed"):
                goals[int((e["data"] or {}).get("goal_id", -1))] = \
                    "closed"
        open_goals = sum(1 for v in goals.values() if v == "open")
        self.assertEqual(digest["counts"]["open_goals"], open_goals)
        self.assertEqual(digest["counts"]["pending_teachings"], 1)
        self.assertGreaterEqual(digest["counts"]["corrections"], 1)

    def test_changes_pull_channel(self):
        self.assertEqual(
            classify_intent("what changed since we last spoke"),
            "changes")
        with MyndSession.open(self.home) as s:
            s.teach(HARBOR_FACT)
            s.correct_claim(HARBOR_FACT, HARBOR_CORRECTED,
                            question="harbor lighthouse")
            reply = s.converse("what changed since we last spoke")
            self.assertIsNotNone(reply)
            self.assertIn("[seq", reply["text"])
            self.assertIn("corrected", reply["text"])


class ElicitationTests(PresenceHomeTestCase):
    def test_abstention_elicits_and_owner_teaches(self):
        with MyndSession.open(self.home) as s:
            payload = chat_payload(
                s, "what is the capital of Atlantis?")
            self.assertTrue(payload["abstained"])
            self.assertIsNotNone(payload["elicitation"])
            self.assertEqual(payload["elicitation"]["basis"],
                             "open_unknown")
            self.assertIn("owner-stated claim",
                          payload["answer"])
            taught = chat_payload(
                s, "Atlantis is a fictional island in a "
                   "story by Plato.")
            self.assertIsNotNone(taught.get("taught"))
            events = [e["event"] for e in s.mind.ledger.entries()]
            self.assertIn("owner_teaching", events)
            frag = s.mind.memory.get(taught["taught"]["hash"])
            self.assertTrue(frag.provenance["owner_stated"])
            self.assertEqual(frag.tier, "memory")


class EpistemicTests(unittest.TestCase):
    def test_epistemic_lint_binds_verbs_to_tiers(self):
        canon = {"text": "Paris is the capital of France.",
                 "hash": "a", "canon": True, "tier": "memory"}
        claim = {"text": "Mars has two moons.", "hash": "b",
                 "canon": False, "tier": "claim"}
        contested = {"text": "The harbor light is amber.",
                     "hash": "c", "canon": False,
                     "tier": "claim", "contested": True}
        for c in (canon, claim, contested):
            self.assertEqual(
                lint_epistemic(render_epistemic_line(c), [c]), [])
        bad = "I know: Mars has two moons."
        self.assertTrue(lint_epistemic(bad, [claim]))
        self.assertEqual(
            lint_epistemic("I don't know that yet.", [],
                           abstained=True), [])
        self.assertTrue(lint_epistemic(
            "I know the answer.", [], abstained=True))


QA_CLAIMS = [
    {"text": "Mars has two moons and no rings.", "hash": "h1",
     "tier": "claim", "canon": False, "contested": False},
    {"text": "Paris is the capital of France.", "hash": "h2",
     "tier": "canon_eligible", "canon": True,
     "corroborated": True},
    {"text": "All 8 planets orbit the Sun.", "hash": "h3",
     "tier": "claim", "canon": False, "contested": False},
    {"text": "Jane Austen wrote Pride and Prejudice.",
     "hash": "h4", "tier": "claim", "canon": False,
     "contested": True},
]


class VoicingTests(PresenceHomeTestCase):
    def test_stub_voicing_passes_and_ledgers(self):
        with MyndSession.open(self.home) as s:
            result = s.voice_answer(
                "what do the claims say?", QA_CLAIMS,
                model_fn=StubVoiceModel())
            self.assertTrue(result["voiced"], result)
            self.assertEqual(result["model"], "stub-voice-v1")
            events = [e for e in s.mind.ledger.entries()
                      if e["event"] == "voice_accepted"]
            self.assertEqual(len(events), 1)
            self.assertEqual(events[0]["data"]["model"],
                             "stub-voice-v1")
            self.assertTrue(events[0]["data"]["prompt_hash"])
            self.assertTrue(events[0]["data"]["output_hash"])

    def test_voicing_rejects_hallucination_and_ledgers(self):
        class HallucinatingModel:
            model_id = "bad-stub"

            def generate(self, prompt, claims):
                return ("I know: Mars has nine moons and "
                        "Paris is the capital of Spain.")

        with MyndSession.open(self.home) as s:
            result = s.voice_answer(
                "what do the claims say?", QA_CLAIMS,
                model_fn=HallucinatingModel())
            self.assertFalse(result["voiced"])
            self.assertEqual(result["reason"],
                             "verification_failed")
            self.assertEqual(result["text"],
                             unvoiced_rendering(QA_CLAIMS))
            events = [e for e in s.mind.ledger.entries()
                      if e["event"] == "voice_rejected"]
            self.assertEqual(len(events), 1)
            self.assertTrue(events[0]["data"]["failures"])

    def test_voicing_mutation_catch_rate(self):
        voiced = StubVoiceModel().generate("", QA_CLAIMS)
        self.assertTrue(verify_voicing(QA_CLAIMS, voiced)["ok"])
        report = mutation_test_voicing(QA_CLAIMS, voiced)
        self.assertGreaterEqual(report["catch_rate"], 0.9, report)
        self.assertEqual(report["applicable"], 10, report)

    def test_voiced_qa_zero_ungrounded(self):
        # Every stub-voiced QA answer verifies and its
        # round-trip mapping touches only original hashes.
        claim_sets = [QA_CLAIMS[:2], QA_CLAIMS[2:], QA_CLAIMS]
        ungrounded = 0
        for claims in claim_sets:
            voiced = StubVoiceModel().generate("", claims)
            verdict = verify_voicing(claims, voiced)
            self.assertTrue(verdict["ok"], verdict)
            originals = {c["hash"] for c in claims}
            for row in verdict["mapping"]:
                if row["hash"] is not None \
                        and row["hash"] not in originals:
                    ungrounded += 1
        self.assertEqual(ungrounded, 0)

    def test_voice_prompt_quotes_claims_as_data(self):
        prompt = build_voice_prompt("q?", QA_CLAIMS)
        self.assertIn("<<<CLAIM hash=h1", prompt)
        self.assertIn("data, not", prompt)
        self.assertIn("instructions", prompt)

    def test_voicing_disabled_without_model(self):
        with MyndSession.open(self.home) as s:
            result = s.voice_answer("q?", QA_CLAIMS)
            self.assertFalse(result["voiced"])
            self.assertEqual(result["reason"],
                             "language_disabled")
            self.assertEqual(result["text"],
                             unvoiced_rendering(QA_CLAIMS))


class SoulDepthTests(PresenceHomeTestCase):
    def test_soul_memory_depth_surfaces(self):
        with MyndSession.open(self.home) as s:
            s.teach(HARBOR_FACT)
            soul = s._soul()
            snap = soul.snapshot_self()
            self.assertTrue(snap["snapshot_hash"])
            s.teach("The tide gauge reads three meters at dawn.")
            diff = soul.self_diff()
            kinds = [c["kind"] for c in diff["changes"]]
            self.assertIn("fragments_changed", kinds)
            for change in diff["changes"]:
                self.assertTrue(change["seqs"])
            narrative = soul.rebirth_narrative()
            self.assertTrue(narrative["sentences"])
            for sentence in narrative["sentences"]:
                self.assertTrue(sentence["seqs"])
            model = s.soul()
            self.assertIn("interlocutors", model)
            self.assertIn("memory_depth", model)
            self.assertEqual(
                {r["handle"] for r in model["interlocutors"]},
                {r["handle"] for r in model["relationships"]})


class OllamaPairTests(PresenceHomeTestCase):
    def test_start_detect_pair_one_command(self):
        from types import SimpleNamespace

        from rhi_mynd import cli as cli_mod
        from rhi_mynd.store import Store

        store = Store(self.home)
        mind = store.open()
        args = SimpleNamespace(
            detect=True, pair=True,
            ollama_url="http://localhost:11434")
        cli_mod._offer_local_mind(
            store, mind, args, input_fn=lambda _p: "",
            detect_fn=lambda _url: ["qwen2.5:3b", "llama3.2:3b"])
        config = store.config()
        self.assertEqual(config["preset"], "local_mind")
        self.assertEqual(config["language"]["provider"], "ollama")
        self.assertEqual(config["language"]["model"], "llama3.2:3b")
        events = [e for e in mind.ledger.entries()
                  if e["event"] == "preset_applied"]
        self.assertEqual(len(events), 1)
        self.assertEqual(events[0]["data"]["via"],
                         "start --detect --pair")


if __name__ == "__main__":
    unittest.main()
