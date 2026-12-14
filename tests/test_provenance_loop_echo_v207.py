"""v2.0.7 provenance completeness (LongMemEval-S attempt-2
follow-up, synthetic only).

Attempt 2 passed the retrieval margin (Hit@5 0.954 vs 0.970)
but failed the 100% provenance bar at 99.90%: five hits were
archived loop-derived echo fragments (kind "loop:*", no source
provenance) admitted by the widened archive-recall channel.
Loop emissions are internal metabolism, not source record.

Firing: an archived (and an active) loop fragment whose text
is the query never surfaces as an answering hit; every hit
maps to an ingested source. Non-firing: source fragments
still recall, including from archive.
"""
import os
import tempfile
import unittest

from rhi_mynd.api import MyndSession
from rhi_mynd.memory import content_hash


class LoopEchoProvenanceTest(unittest.TestCase):
    def _session_with_loop_echoes(self, td):
        home = os.path.join(td, "home")
        session = MyndSession.open(home)
        chunks = [
            f"the garden club planted tomatoes and basil in rich "
            f"soil bed {i} with watering notes {i}"
            for i in range(30)]
        chunks += [
            f"the harbor crew checked boats tides anchors and "
            f"sails at dock {i} before dawn {i}"
            for i in range(30)]
        for c in chunks:
            session.ingest(c, source="benchmark:synthetic")
        # Guarantee loop echoes exist (active + archived), as
        # pulse emissions produce them in the field.
        active_echo = session.mind.memory.add(
            "garden tomatoes basil soil watering club planted rich",
            kind="loop:mirror")
        archived_echo = session.mind.memory.add(
            "harbor boats tides anchors sails dock crew checked",
            kind="loop:break")
        session.mind.memory.archive_fragment(archived_echo.hash)
        known = {content_hash(c) for c in chunks}
        return session, known, active_echo, archived_echo

    def test_loop_echoes_never_answer(self):
        with tempfile.TemporaryDirectory() as td:
            session, known, active_echo, archived_echo = \
                self._session_with_loop_echoes(td)
            try:
                for echo in (active_echo, archived_echo):
                    hits = session.ask(echo.text, k=10)
                    self.assertTrue(hits)
                    self.assertNotIn(
                        echo.hash, [h["hash"] for h in hits])
                    self.assertTrue(all(
                        h["hash"] in known for h in hits))
                    self.assertTrue(all(
                        not h["kind"].startswith("loop:")
                        for h in hits))
            finally:
                session.close()

    def test_source_recall_unchanged(self):
        with tempfile.TemporaryDirectory() as td:
            session, known, _a, _b = \
                self._session_with_loop_echoes(td)
            try:
                hits = session.ask(
                    "garden tomatoes basil soil watering", k=10)
                self.assertTrue(hits)
                self.assertTrue(all(
                    h["hash"] in known for h in hits))
            finally:
                session.close()


if __name__ == "__main__":
    unittest.main()
