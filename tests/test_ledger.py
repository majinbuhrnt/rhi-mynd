import json
import os
import tempfile
import unittest

from rhi_mynd.ledger import Ledger


class TestLedger(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.path = os.path.join(self.tmp.name, "ledger.jsonl")

    def tearDown(self):
        self.tmp.cleanup()

    def test_append_and_verify(self):
        led = Ledger(self.path)
        led.append("session_start", {"stage": "B"})
        led.append("input", {"text": "hello"})
        led.append("oct_update", {"C": 3.0, "M": 2})
        ok, bad = led.verify()
        self.assertTrue(ok)
        self.assertIsNone(bad)
        self.assertEqual(led.head()["seq"], 2)

    def test_tamper_middle_entry_detected(self):
        led = Ledger(self.path)
        for i in range(5):
            led.append("input", {"n": i})
        entries = led.entries()
        entries[2]["data"]["n"] = 999  # tamper
        with open(self.path, "w", encoding="utf-8") as fh:
            for e in entries:
                fh.write(json.dumps(e, sort_keys=True) + "\n")
        ok, bad = Ledger(self.path).verify()
        self.assertFalse(ok)
        self.assertEqual(bad, 2)

    def test_tail_truncation_detected_by_anchor(self):
        led = Ledger(self.path)
        for i in range(5):
            led.append("input", {"n": i})
        entries = led.entries()[:3]  # truncate the tail
        with open(self.path, "w", encoding="utf-8") as fh:
            for e in entries:
                fh.write(json.dumps(e, sort_keys=True) + "\n")
        ok, bad = Ledger(self.path).verify()
        self.assertFalse(ok)
        self.assertEqual(bad, -1)

    def test_reopen_continues_chain(self):
        led = Ledger(self.path)
        led.append("a", {})
        led.append("b", {})
        head_before = led.head()
        led2 = Ledger(self.path)
        entry = led2.append("c", {})
        self.assertEqual(entry["seq"], 2)
        self.assertEqual(entry["prev"], head_before["hash"])
        ok, _ = led2.verify()
        self.assertTrue(ok)


if __name__ == "__main__":
    unittest.main()
