"""C11 save-point store hardening tests."""

import json
import os
import tempfile
import unittest

from rhi_mynd.mynd import RhiMynd, _snapshot_checksum
from rhi_mynd.savepoints import SavepointError, SavepointStore, render_save_point_text, slugify
from rhi_mynd.store import Store


class TestSavepoints(unittest.TestCase):
    def setUp(self):
        self.td = tempfile.TemporaryDirectory()
        self.home = os.path.join(self.td.name, "home")
        self.store = Store(self.home)
        self.mind = self.store.open()
        self.mind.ingest("the ledger remembers what the instance forgets")
        self.sps = SavepointStore(self.home)

    def tearDown(self):
        self.store.release_lock()
        self.td.cleanup()

    def test_savepoint_carries_schema_and_checksum(self):
        path = os.path.join(self.td.name, "snap.json")
        snap = self.mind.save_point(path)
        self.assertEqual(snap["schema"], "rhi-mynd/savepoint@2")
        self.assertEqual(snap["checksum"], _snapshot_checksum(snap))

    def test_tampered_savepoint_refused(self):
        path = os.path.join(self.td.name, "snap.json")
        self.mind.save_point(path)
        with open(path, "r", encoding="utf-8") as fh:
            snap = json.load(fh)
        snap["threshold"] = 999.0
        with open(path, "w", encoding="utf-8") as fh:
            json.dump(snap, fh)
        with self.assertRaises(ValueError):
            RhiMynd.load(path, self.store.ledger_path)

    def test_legacy_v1_savepoint_still_loads(self):
        path = os.path.join(self.td.name, "snap.json")
        snap = self.mind.save_point(path)
        legacy = {k: v for k, v in snap.items() if k not in ("checksum", "schema")}
        with open(path, "w", encoding="utf-8") as fh:
            json.dump(legacy, fh)
        mind2 = RhiMynd.load(path, self.store.ledger_path)
        self.assertEqual(len(mind2.memory), len(self.mind.memory))

    def test_named_savepoint_round_trip(self):
        record = self.sps.save_named(self.mind, "Before The Break!", reason="decision point")
        self.assertEqual(record["slug"], "before-the-break")
        named = self.sps.list_named()
        self.assertEqual([r["slug"] for r in named], ["before-the-break"])
        self.mind.ingest("a later fragment that should not be in the checkpoint")
        restored = self.sps.restore_named("before-the-break")
        events = [e["event"] for e in restored.ledger.entries()]
        self.assertIn("savepoint_named", events)
        self.assertIn("savepoint_restore", events)
        audit = self.sps.audit()
        self.assertTrue(audit["ok"], audit)

    def test_missing_named_savepoint_is_plain_error(self):
        with self.assertRaises(SavepointError):
            self.sps.restore_named("nope")

    def test_slugify_rejects_empty(self):
        with self.assertRaises(SavepointError):
            slugify("!!!")

    def test_audit_reports_corruption(self):
        self.store.save(self.mind)
        with open(self.store.savepoint_path, "w", encoding="utf-8") as fh:
            fh.write("{ broken")
        audit = self.sps.audit()
        self.assertFalse(audit["ok"])
        self.assertGreaterEqual(audit["corrupt_count"], 1)

    def test_save_point_text_uses_real_state(self):
        text = render_save_point_text(self.mind, self.home)
        self.assertIn("## LIST", text)
        self.assertIn("## WORK", text)
        self.assertIn("## SAVE", text)
        self.assertIn("## SHRINK", text)
        self.assertIn("Ledger:", text)


if __name__ == "__main__":
    unittest.main()
