"""C12 conformance suite tests."""

import unittest

from rhi_mynd.conformance import CHECKS, run_conformance


class TestConformance(unittest.TestCase):
    def test_suite_shape(self):
        names = [name for name, _fn in CHECKS]
        self.assertEqual(len(names), len(set(names)))
        for expected in (
            "determinism",
            "restart_continuity",
            "ledger_tamper_evidence",
            "savepoint_corruption_recovery",
            "gate_discipline",
            "trio_gates",
            "offline_core",
            "stability_smoke",
        ):
            self.assertIn(expected, names)

    def test_full_suite_passes(self):
        report = run_conformance()
        failures = [c for c in report["checks"] if not c["ok"]]
        self.assertEqual(failures, [], failures)
        self.assertTrue(report["ok"])
        self.assertEqual(report["passed"], len(CHECKS))
        self.assertEqual(len(report["report_sha256"]), 64)


if __name__ == "__main__":
    unittest.main()
