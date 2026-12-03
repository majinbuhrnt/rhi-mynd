"""Time-averaged 9D summary tests."""

import unittest

from rhi_mynd.metrics9d import summarize_series


class TestSummarizeSeries(unittest.TestCase):
    def test_mean_stdev_final(self):
        samples = [
            {"values": {"entropy": 0.5, "emergence_score": 0.1}},
            {"values": {"entropy": 0.7, "emergence_score": 0.3}},
            {"values": {"entropy": 0.6}},
        ]
        s = summarize_series(samples)
        self.assertEqual(s["samples"], 3)
        self.assertAlmostEqual(s["metrics"]["entropy"]["mean"], 0.6)
        self.assertEqual(s["metrics"]["entropy"]["final"], 0.6)
        self.assertEqual(s["metrics"]["emergence_score"]["n"], 2)
        self.assertAlmostEqual(s["metrics"]["emergence_score"]["mean"], 0.2)

    def test_empty(self):
        s = summarize_series([])
        self.assertEqual(s["samples"], 0)
        self.assertEqual(s["metrics"], {})


if __name__ == "__main__":
    unittest.main()
