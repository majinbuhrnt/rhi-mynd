import unittest

from rhi_mind.lattice import Gate
from rhi_mind.oct1 import OctState


def state(collapsed=False):
    return OctState(C=20.0 if collapsed else 5.0, M=4, drag=0.2 if collapsed else 1.0,
                    threshold=15.0, collapsed=collapsed)


class TestGate(unittest.TestCase):
    def setUp(self):
        self.gate = Gate()

    def test_reads_always_allowed(self):
        allowed, _ = self.gate.decide("verify", "read", "test", None, state(True))
        self.assertTrue(allowed)

    def test_untriggered_write_denied(self):
        allowed, reason = self.gate.decide("emit", "write", "loop:x", None, state())
        self.assertFalse(allowed)
        self.assertIn("not initiative", reason)

    def test_emit_denied_while_collapsed(self):
        allowed, _ = self.gate.decide("emit", "write", "loop:x", 3, state(True))
        self.assertFalse(allowed)

    def test_triggered_write_allowed(self):
        allowed, _ = self.gate.decide("emit", "write", "loop:x", 3, state())
        self.assertTrue(allowed)
        allowed, _ = self.gate.decide("push_goal", "write", "soar:x", 3, state(True))
        self.assertTrue(allowed)  # only emissions are collapse-blocked

    def test_check_response(self):
        ok, missing = self.gate.check_response({"oct": {}, "canons": []})
        self.assertFalse(ok)
        self.assertIn("ledger_head", missing)
        full = {"oct": {}, "ledger_head": {}, "canons": [], "fragments": 0, "patterns": 0}
        ok, missing = self.gate.check_response(full)
        self.assertTrue(ok)
        self.assertEqual(missing, [])


if __name__ == "__main__":
    unittest.main()
