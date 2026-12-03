"""Answering-rank regression tests (v1.0.3 audit fix, cluster 1).

The 2026-12-03 functional audit found that pure ACT-R activation
ranking led host answers with loop-derived echo fragments
("the face audit marker is") over the fragment carrying the
answer ("The face audit marker is violet."), because derived
fragments accumulate occurrence times through re-emission while
a single-presentation fact's base level decays. These tests pin
the answering rank: relevance first, echoes demoted, aged
strong matches still reachable.
"""

from __future__ import annotations

import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from rhi_mynd import actr
from rhi_mynd.api import MyndSession
from rhi_mynd.face import chat_payload
from rhi_mynd.memory import Fragment

FILLER = [
    "the deploy window opens on friday morning",
    "the harbor lighthouse flashes twice each night",
    "grandma keeps the recipe book in the blue drawer",
    "the orchard gate locks with a brass key",
    "winter wheat grows best in the north field",
    "the museum archive stores letters from the war",
    "the ferry crosses the river at dawn",
    "the workshop lathe needs a new belt",
    "the library reading room closes at nine",
    "the mountain trail switchbacks above the pine forest",
    "the copper kettle whistles on the kitchen stove",
    "a velvet curtain hangs across the theater balcony",
    "the granite quarry supplies stone for the bridge",
    "the sailor charts coastal currents on the voyage",
    "the baker kneads sourdough dough before sunrise",
    "the astronomer tracks the comet tail through the telescope",
    "the gardener prunes the rose bushes in spring",
    "the blacksmith hammers the iron horseshoe on the anvil",
    "the violinist rosins the bow before the concert",
    "the beekeeper inspects honey frames in the apiary",
]

QUESTION = "What color is the face audit marker?"


def _frag(text: str, kind: str = "user", canon: bool = False) -> Fragment:
    from rhi_mynd.memory import content_hash, tokenize
    return Fragment(hash=content_hash(text), kind=kind, text=text,
                    tokens=tokenize(text), canon=canon)


class TestAnswerScoreUnits(unittest.TestCase):
    CUES = ["what", "color", "is", "the", "face", "audit", "marker"]

    def test_echo_has_no_novel_content(self):
        echo = _frag("the face audit marker is", kind="loop:spiral")
        self.assertEqual(actr.novel_content_tokens(echo, self.CUES), set())

    def test_fact_has_novel_content(self):
        fact = _frag("The face audit marker is violet.")
        self.assertEqual(actr.novel_content_tokens(fact, self.CUES),
                         {"violet"})

    def test_fact_outranks_echo_despite_activation(self):
        fact = _frag("The face audit marker is violet.", canon=True)
        echo = _frag("the face audit marker is", kind="loop:spiral")
        # Echo carries far higher activation; relevance must win.
        ranked = actr.rank_for_answering(
            [(echo, 2.5), (fact, -0.3)], self.CUES, k=2)
        self.assertEqual(ranked[0][0].hash, fact.hash)

    def test_derived_canon_echo_still_demoted(self):
        fact = _frag("The face audit marker is violet.", canon=True)
        derived_canon = _frag("audit marker", kind="loop:spiral.long",
                              canon=True)
        ranked = actr.rank_for_answering(
            [(derived_canon, 1.0), (fact, -0.3)], self.CUES, k=2)
        self.assertEqual(ranked[0][0].hash, fact.hash)

    def test_exact_coverage(self):
        fact = _frag("The face audit marker is violet.")
        self.assertAlmostEqual(
            actr.exact_coverage(fact, self.CUES), 5 / 7)
        self.assertEqual(actr.exact_coverage(fact, []), 0.0)


class TestAuditScenario(unittest.TestCase):
    """The audit's face/speak scenario, end to end."""

    def _aged_session(self, td: str) -> MyndSession:
        session = MyndSession.open(os.path.join(td, "home"))
        session.ingest("The face audit marker is violet.", source="user")
        for _ in range(3):
            session.mind.pulse_idle()
        for text in FILLER:
            session.ingest(text, source="user")
        for _ in range(20):
            session.mind.pulse_idle()
        return session

    def test_ask_leads_with_answering_fact(self):
        with tempfile.TemporaryDirectory() as td:
            with self._aged_session(td) as session:
                hits = session.ask(QUESTION, k=5)
                self.assertTrue(hits)
                self.assertIn("violet", hits[0]["text"])

    def test_face_chat_leads_with_answering_fact(self):
        with tempfile.TemporaryDirectory() as td:
            with self._aged_session(td) as session:
                payload = chat_payload(session, QUESTION)
                self.assertFalse(payload["abstained"])
                self.assertIn("violet", payload["claims"][0]["text"])
                self.assertIn("violet", payload["answer"])

    def test_speak_context_leads_with_answering_fact(self):
        with tempfile.TemporaryDirectory() as td:
            with self._aged_session(td) as session:
                # Enable the fake language provider in config.
                cfg_path = os.path.join(td, "home", "config.json")
                import json
                with open(cfg_path) as fh:
                    cfg = json.load(fh)
                cfg.setdefault("language", {})["enabled"] = True
                cfg["language"]["provider"] = "fake"
                with open(cfg_path, "w") as fh:
                    json.dump(cfg, fh)
            with MyndSession.open(os.path.join(td, "home")) as session:
                out = session.speak(QUESTION, context="auto")
                self.assertTrue(out["context_used"])
                lead = session.mind.memory.get(out["context_used"][0])
                self.assertIsNotNone(lead)
                self.assertIn("violet", lead.text)
                self.assertIn("violet", out["text"])

    def test_aged_fact_below_threshold_still_reachable(self):
        """A fact whose base level decayed under the ACT-R
        threshold remains an answering candidate on exact cue
        coverage alone."""
        with tempfile.TemporaryDirectory() as td:
            with self._aged_session(td) as session:
                # Age much further: many pulses push single-
                # presentation facts far below threshold.
                for _ in range(60):
                    session.mind.pulse_idle()
                cues = ["what", "color", "is", "the", "face", "audit",
                        "marker"]
                raw = actr.retrieve(session.mind.memory,
                                    session.mind.ledger, cues, k=50)
                raw_hashes = {f.hash for f, _ in raw}
                hits = session.ask(QUESTION, k=5)
                self.assertTrue(hits)
                self.assertIn("violet", hits[0]["text"])
                # The widening path is what guarantees this when
                # the fact fell out of the ACT-R set; either way
                # the answer must lead with the fact.
                if hits[0]["hash"] not in raw_hashes:
                    self.assertLessEqual(hits[0]["activation"],
                                         actr.DEFAULT_THRESHOLD)


if __name__ == "__main__":
    unittest.main()
