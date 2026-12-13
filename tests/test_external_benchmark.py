"""External benchmark harness tests — synthetic data only.

Pre-registration: evidence/external_benchmark_bars.json. No headline
dataset is touched by these tests, ever.
"""
import json
import os
import unittest

from benchmarks import external_benchmark as eb

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


class TestBarsFrozen(unittest.TestCase):
    def test_bars_file_shape(self):
        with open(os.path.join(ROOT, "evidence",
                               "external_benchmark_bars.json"),
                  encoding="utf-8") as fh:
            bars = json.load(fh)
        self.assertIn("LongMemEval-S", bars["headline_dataset"]["name"])
        self.assertIn("- 0.02", bars["bar"]["pass"])
        self.assertIn("+ 0.03", bars["bar"]["strong_pass"])
        self.assertIn("100%", bars["bar"]["pass"])
        self.assertIsNone(bars["results"])


class TestChunksAndBaseline(unittest.TestCase):
    def test_chunk_text_verbatim_with_date(self):
        chunk = eb.session_chunk("2023/05/20", [
            {"role": "user", "content": "hello there"},
            {"role": "assistant", "content": "hi"}])
        self.assertEqual(
            chunk,
            "Session date: 2023/05/20\nUser: hello there\nAssistant: hi")

    def test_no_label_leakage_in_chunks(self):
        inst = eb.synthetic_instances(n=2)[0]
        for chunk in eb.instance_chunks(inst):
            self.assertNotIn(inst["question"], chunk["text"])
            self.assertNotIn("answer_session_ids", chunk["text"])

    def test_baseline_finds_needle(self):
        inst = eb.synthetic_instances(n=2)[0]
        chunks = eb.instance_chunks(inst)
        result = eb.run_baseline_instance(inst, chunks)
        self.assertEqual(result["ranked"][0],
                         inst["answer_session_ids"][0])

    def test_fts5_query_syntax_safety(self):
        self.assertEqual(eb.fts5_query('what "is" (this)?'),
                         '"what" OR "is" OR "this"')
        self.assertEqual(eb.fts5_query("???"), "")


class TestMetrics(unittest.TestCase):
    def test_hit_recall_mrr(self):
        ranked = ["a", None, "gold1", "gold2"]
        gold = {"gold1", "gold2"}
        self.assertEqual(eb.hit_at(ranked, gold, 1), 0.0)
        self.assertEqual(eb.hit_at(ranked, gold, 5), 1.0)
        self.assertEqual(eb.recall_at(ranked, gold, 3), 0.5)
        self.assertAlmostEqual(eb.reciprocal_rank(ranked, gold), 1 / 3)

    def test_bootstrap_deterministic(self):
        rows = [{"abstention": False, "gold": {"g"},
                 "mynd": {"ranked": ["g"]},
                 "baseline": {"ranked": ["x"]}} for _ in range(10)]
        first = eb.paired_bootstrap_ci(rows, "mynd", "baseline",
                                       resamples=200)
        second = eb.paired_bootstrap_ci(rows, "mynd", "baseline",
                                        resamples=200)
        self.assertEqual(first, second)
        self.assertEqual(first["delta"], 1.0)


class TestSyntheticEndToEnd(unittest.TestCase):
    def test_synthetic_run(self):
        instances = eb.synthetic_instances(n=4, sessions=10)
        rows = eb.run_instances(instances)
        packet = eb.evidence_packet(rows, {"kind": "synthetic"})
        # Baseline must find every synthetic needle (unique terms).
        self.assertEqual(packet["baseline"]["hit@5"], 1.0)
        # Mynd receipts: every resolved hit carries a ledger seq;
        # ledger verifies on every eval home.
        prov = packet["judgement"]["provenance"]
        self.assertTrue(prov["ledger_verify_all_ok"])
        self.assertEqual(prov["hits_resolved_with_receipt"],
                         sum(1 for r in rows
                             for rec in r["mynd"]["receipts"]
                             if rec["resolved"]))
        # Abstention instance excluded from denominators.
        self.assertEqual(packet["baseline"]["n_scored"], 3)
        self.assertEqual(packet["abstention"]["n_abstention"], 1)
        # Primary arm config is shipped defaults.
        cfg = rows[0]["mynd"]["config"]
        self.assertTrue(cfg["hybrid_retrieval"])
        self.assertTrue(cfg["sr_enabled"])
        self.assertFalse(cfg["rerank_enabled"])
        self.assertFalse(cfg["catalog_enabled"])
        # Ablation arm actually differs.
        self.assertFalse(rows[0]["ablation"]["ranked"] is None)


if __name__ == "__main__":
    unittest.main()
