"""Embedding API tests (MyndSession)."""

import os
import tempfile
import unittest

from rhi_mynd.api import MyndSession


class TestMyndSession(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.home = os.path.join(self._tmp.name, "brain")

    def tearDown(self):
        self._tmp.cleanup()

    def test_open_ingest_status_close_reopen(self):
        with MyndSession.open(self.home) as s:
            out = s.ingest("The deploy is scheduled for Friday morning.")
            self.assertEqual(out["pulses"], 1)
            self.assertIn("oct_C", out)
            self.assertFalse(out["collapsed"])
            status = s.status()
            self.assertGreaterEqual(status["fragments"], 1)
            self.assertIn("weights", status["loops"])
        with MyndSession.open(self.home) as s:
            hits = s.ask("when is the deploy?")
            self.assertTrue(any("Friday" in h["text"] for h in hits))

    def test_ask_is_read_only_for_memory_and_ledgered(self):
        with MyndSession.open(self.home) as s:
            s.ingest("Maria owns the rollback plan for the deploy.")
            s.ingest("The rollback plan lives in the ops wiki.")
            before = {f.hash: (f.count, f.strength, f.canon)
                      for f in s.mind.memory.fragments()}
            hits = s.ask("who owns the rollback plan?")
            after = {f.hash: (f.count, f.strength, f.canon)
                     for f in s.mind.memory.fragments()}
            self.assertEqual(before, after)
            self.assertTrue(hits)
            self.assertEqual(set(hits[0]), {"text", "kind",
                                            "strength", "hash",
                                            "activation", "canon",
                                            # v0.8 research trust marking
                                            "tier", "archived",
                                            "contested", "stale",
                                            # v1.10 correction flag
                                            "correction",
                                            "source",
                                            # v1.1 learn-on-verify provenance
                                            "learned_from", "learned_at",
                                            "subject", "predicate",
                                            "value"})
            self.assertEqual(hits[0]["tier"], "memory")
            self.assertFalse(hits[0]["contested"])
            self.assertFalse(hits[0]["stale"])
            self.assertIsNone(hits[0]["source"])
            events = [e for e in s.mind.ledger.entries()
                      if e["event"] == "host_query"]
            self.assertEqual(len(events), 1)
            self.assertEqual(events[0]["data"]["query"],
                             "who owns the rollback plan?")
            self.assertIn("hits", events[0]["data"])

    def test_explain_plain_language(self):
        with MyndSession.open(self.home) as s:
            s.ingest("Patterns repeat in tides and seasons.")
            lines = s.explain()
            self.assertTrue(any("pieces of text" in line for line in lines))
            self.assertTrue(any("tamper-evident ledger" in line for line in lines))

    def test_savepoint_and_restore(self):
        with MyndSession.open(self.home) as s:
            s.ingest("The launch date is June 3.")
            record = s.savepoint("launch-locked", reason="date set")
            self.assertEqual(record["slug"], "launch-locked")
            frags_at_save = s.status()["fragments"]
            s.ingest("Scratch that, the launch moved to July 9.")
            summary = s.restore("launch-locked")
            self.assertEqual(summary["restored"], "launch-locked")
            self.assertEqual(s.status()["fragments"], frags_at_save)
            hits = s.ask("launch date")
            self.assertTrue(any("June 3" in h["text"] for h in hits))
            self.assertEqual([sp["slug"] for sp in s.savepoints()],
                             ["launch-locked"])

    def test_verify_and_trio_packet(self):
        with MyndSession.open(self.home) as s:
            s.ingest("Evidence lives in the ledger, not in self-report.")
            report = s.verify()
            self.assertTrue(report["ok"])
            packet = s.trio_packet()
            self.assertEqual(packet["packet_type"], "rcap_elicitation_packet")
            self.assertFalse(packet["gates"]["brain_scores_itself"])
            self.assertIsNone(packet["gates"]["composite_score"])
            self.assertIsNone(packet["reviewer"]["reviewer_name"])

    def test_closed_session_refuses(self):
        s = MyndSession.open(self.home)
        s.close()
        s.close()  # idempotent
        with self.assertRaises(RuntimeError):
            s.ingest("too late")

    def test_ingest_summary_shape(self):
        with MyndSession.open(self.home) as s:
            out = s.ingest("hello brain", source="host:test")
            for key in ("pulses", "rebirths", "oct_C", "oct_M", "collapsed",
                        "new_canons", "emissions", "gate_denials", "retrieved"):
                self.assertIn(key, out)
            inputs = [e for e in s.mind.ledger.entries()
                      if e["event"] == "input" and e["data"].get("kind") == "host:test"]
            self.assertEqual(len(inputs), 1)


if __name__ == "__main__":
    unittest.main()
