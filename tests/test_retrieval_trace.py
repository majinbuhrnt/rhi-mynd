"""Phase 0 (hybrid retrieval spec 2026-12-11): retrieval_trace.

The trace must describe the ranking without changing it:
- ask ledgers a retrieval_trace with candidates, score components,
  final ordering, and a config digest;
- two identical sessions produce identical hits and identical
  trace candidate scores (deterministic replay);
- disabling the trace (config retrieval_trace=false) removes the
  event and leaves hits unchanged;
- occurrence learning ignores retrieval_trace events.
"""
import os
import tempfile
import unittest

from rhi_mynd import actr
from rhi_mynd.api import MyndSession
from rhi_mynd.ledger import Ledger
from rhi_mynd.memory import SymbolicMemory

FRAGMENTS = [
    "the harbor lighthouse guides ships through the fog",
    "quarterly revenue report shows growth in the spring quarter",
    "the monthly summary lists expenses for the office",
    "rare backup code ZX-9917 restores the archive vault",
    "confidence rises when evidence is checked twice",
]


def _session(tmp, config=None):
    home = os.path.join(tmp, "home")
    os.makedirs(home, exist_ok=True)
    if config:
        import json
        with open(os.path.join(home, "config.json"), "w",
                  encoding="utf-8") as fh:
            json.dump(config, fh)
    session = MyndSession.open(home)
    for text in FRAGMENTS:
        session.ingest(text)
    return session


def _events(session, kind):
    return [e for e in session.mind.ledger.entries()
            if e["event"] == kind]


class TestRetrievalTrace(unittest.TestCase):
    def test_trace_event_contents(self):
        with tempfile.TemporaryDirectory() as tmp:
            session = _session(tmp)
            hits = session.ask("what guides ships through fog", k=3)
            traces = _events(session, "retrieval_trace")
            self.assertEqual(len(traces), 1)
            data = traces[0]["data"]
            self.assertEqual(data["final"],
                             [h["hash"] for h in hits])
            self.assertTrue(data["config_digest"])
            self.assertTrue(data["candidates"])
            for cand in data["candidates"]:
                # Hybrid union is the default
                # pipeline; admission channels are the union set.
                self.assertIn(cand["admitted_by"],
                              ("actr", "lexical", "settled",
                               "protection", "semantic",
                               "dense", "sr", "archive"))
                self.assertIn("answer_score", cand)
                self.assertIn("match_quality", cand)
                self.assertIn("exact_coverage", cand)
            # The top final hash must be a traced candidate.
            cand_hashes = {c["hash"] for c in data["candidates"]}
            self.assertIn(data["final"][0], cand_hashes)

    def test_deterministic_replay(self):
        results = []
        for _ in range(2):
            with tempfile.TemporaryDirectory() as tmp:
                session = _session(tmp)
                hits = session.ask("quarterly revenue growth", k=3)
                trace = _events(session, "retrieval_trace")[0]["data"]
                results.append((
                    [h["hash"] for h in hits],
                    trace["final"],
                    [(c["hash"], c["answer_score"], c["activation"])
                     for c in trace["candidates"]],
                    trace["config_digest"],
                ))
        self.assertEqual(results[0], results[1])

    def test_trace_disabled_same_hits(self):
        with tempfile.TemporaryDirectory() as tmp:
            on = _session(os.path.join(tmp, "on"))
            off = _session(os.path.join(tmp, "off"),
                           config={"retrieval_trace": False})
            hits_on = on.ask("rare backup code archive", k=3)
            hits_off = off.ask("rare backup code archive", k=3)
            self.assertEqual([h["hash"] for h in hits_on],
                             [h["hash"] for h in hits_off])
            self.assertEqual(len(_events(on, "retrieval_trace")), 1)
            self.assertEqual(len(_events(off, "retrieval_trace")), 0)

    def test_trace_does_not_feed_occurrence_learning(self):
        with tempfile.TemporaryDirectory() as tmp:
            ledger = Ledger(os.path.join(tmp, "l.jsonl"))
            mem = SymbolicMemory()
            ledger.append("input", {"kind": "text",
                                    "text": "alpha beta gamma"})
            mem.add("alpha beta gamma")
            before = actr.occurrence_times(ledger)
            ledger.append("retrieval_trace", {
                "query_hash": "x",
                "final": [mem.fragments()[0].hash],
            })
            after = actr.occurrence_times(ledger)
            self.assertEqual(before, after)

    def test_config_digest_changes_with_weights(self):
        base = actr.retrieval_config_digest(-2.0, 0.5, None)
        other_threshold = actr.retrieval_config_digest(-1.0, 0.5, None)
        with_semantic = actr.retrieval_config_digest(
            -2.0, 0.5, {"embedder_id": "hash-v1", "weight": 0.15,
                        "recall_threshold": 0.35})
        self.assertNotEqual(base, other_threshold)
        self.assertNotEqual(base, with_semantic)
        self.assertEqual(base,
                         actr.retrieval_config_digest(-2.0, 0.5, None))


if __name__ == "__main__":
    unittest.main()
