"""v2.0.6 recall/answer separation (LongMemEval-S attempt-1
follow-up, developed on synthetic dev data only).

Firing: long natural question whose content terms fall after
the first 8 raw tokens recalls an assistant-stated fact from
cold storage. Non-firing: short direct question still works;
owner-rejected archived fragment stays hidden; query_cues
keeps stopword-only fallback.
"""
import os
import tempfile
import unittest

from rhi_mynd import actr
from rhi_mynd.api import MyndSession
from benchmarks.dev_conversation_retrieval import dev_instances
from benchmarks.external_benchmark import instance_chunks, run_mynd_instance


class QueryCuesTest(unittest.TestCase):
    def test_content_terms_past_eight_tokens_kept(self):
        cues = actr.query_cues(
            "I was thinking back over our earlier conversations "
            "together and trying to remember, which kayak model "
            "did you recommend?")
        self.assertIn("kayak", cues)
        self.assertIn("model", cues)
        self.assertNotIn("the", cues)
        self.assertEqual(len(cues), len(set(cues)))

    def test_stopword_only_fallback(self):
        self.assertTrue(actr.query_cues("what is it"))


class DevCorpusRecallTest(unittest.TestCase):
    def test_assistant_fact_long_question_recalled(self):
        inst = dev_instances(n=4)[0]
        self.assertEqual(inst["question_type"], "assistant_fact")
        result = run_mynd_instance(inst, instance_chunks(inst))
        self.assertIn(inst["answer_session_ids"][0],
                      result["ranked"][:5])
        self.assertTrue(all(r["resolved"] for r in result["receipts"]))


class RejectedStaysHiddenTest(unittest.TestCase):
    def test_rejected_archived_not_recalled(self):
        with tempfile.TemporaryDirectory() as td:
            home = os.path.join(td, "home")
            session = MyndSession.open(home)
            try:
                for i in range(50):
                    session.ingest(
                        f"fact {i} the marker{i} value is token{i}",
                        source="benchmark")
                archived = [f for f in
                            session.mind.memory.archived_fragments()
                            if not f.kind.startswith("loop:")]
                self.assertTrue(archived)
                target = archived[0]
                target.tier = "rejected"
                hits = session.ask(target.text, k=10)
                self.assertNotIn(target.hash,
                                 [h["hash"] for h in hits])
            finally:
                session.close()


if __name__ == "__main__":
    unittest.main()
