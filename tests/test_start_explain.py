"""Guided start + plain-language explain tests."""

import io
import tempfile
import unittest
from contextlib import redirect_stdout

from rhi_mynd.cli import main


class TestStartExplain(unittest.TestCase):
    def test_start_then_explain(self):
        with tempfile.TemporaryDirectory() as home:
            out = io.StringIO()
            with redirect_stdout(out):
                rc = main(["--home", home, "start", "--text",
                           "Patterns repeat in tides and seasons and heartbeats."])
            self.assertEqual(rc, 0)
            text = out.getvalue()
            self.assertIn("Welcome to RHI Mynd", text)
            self.assertIn("tamper-evident ledger", text)
            out2 = io.StringIO()
            with redirect_stdout(out2):
                rc2 = main(["--home", home, "explain"])
            self.assertEqual(rc2, 0)
            self.assertIn("Your Mynd has read", out2.getvalue())
            self.assertNotIn("{'hash'", out2.getvalue())


if __name__ == "__main__":
    unittest.main()
