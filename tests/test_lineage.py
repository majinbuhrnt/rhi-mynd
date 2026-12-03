"""Multi-instance lineage tests (identity, bundles, import, spawning)."""

import contextlib
import io
import json
import os
import tempfile
import unittest

from rhi_mynd import cli, lineage
from rhi_mynd.api import MyndSession
from rhi_mynd.lineage import LineageError
from rhi_mynd.memory import content_hash

CANON_TEXT = "what survives a reset is what was load bearing"


def _make_canon(session, text=CANON_TEXT, survivals=3):
    session.ingest(text)
    frag = session.mind.memory.get(content_hash(text))
    frag.canon = True
    frag.rebirths_survived = survivals
    return frag


class TestLineage(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.parent_home = os.path.join(self.tmp.name, "parent")
        self.child_home = os.path.join(self.tmp.name, "child")

    def tearDown(self):
        self.tmp.cleanup()

    def test_instance_created_once_and_stable(self):
        with MyndSession.open(self.parent_home) as s:
            first_id = s.lineage()["instance_id"]
            self.assertTrue(os.path.exists(os.path.join(self.parent_home, "instance.json")))
        with MyndSession.open(self.parent_home) as s:
            self.assertEqual(s.lineage()["instance_id"], first_id)
            created = [e for e in s.mind.ledger.entries()
                       if e["event"] == "instance_created"]
            self.assertEqual(len(created), 1)
            self.assertEqual(created[0]["data"]["instance_id"], first_id)
            self.assertIsNone(s.lineage()["parent"])

    def test_export_bundle_sealed(self):
        bundle_path = os.path.join(self.tmp.name, "bundle.json")
        with MyndSession.open(self.parent_home) as s:
            frag = _make_canon(s)
            summary = s.lineage_export(bundle_path)
            self.assertEqual(summary["canons"], 1)
            exports = [e for e in s.mind.ledger.entries()
                       if e["event"] == "lineage_export"]
            self.assertEqual(len(exports), 1)
        with open(bundle_path, encoding="utf-8") as fh:
            bundle = json.load(fh)
        self.assertEqual(bundle["schema"], "rhi-mynd/lineage@1")
        self.assertEqual(bundle["bundle_hash"], lineage._bundle_hash(bundle))
        self.assertEqual(bundle["canons"],
                         [{"hash": frag.hash, "text": CANON_TEXT, "survivals": 3}])
        self.assertIn("threshold", bundle["config_summary"])
        self.assertEqual(set(bundle["ledger_head"]), {"seq", "hash"})

    def test_import_roundtrip(self):
        bundle_path = os.path.join(self.tmp.name, "bundle.json")
        with MyndSession.open(self.parent_home) as s:
            frag = _make_canon(s)
            parent_id = s.lineage()["instance_id"]
            s.lineage_export(bundle_path)

        with MyndSession.open(self.child_home) as s:
            result = s.lineage_import(bundle_path)
            self.assertEqual(result["parent_instance_id"], parent_id)
            self.assertEqual(result["imported_canons"], [frag.hash])
            info = s.lineage()
            self.assertEqual(info["parent"]["instance_id"], parent_id)
            self.assertEqual(info["parent"]["canon_hashes"], [frag.hash])
            # Inherited canon is a canon in the child, via ingest machinery.
            self.assertIn(frag.hash, [c["hash"] for c in s.mind.canons()])
            inherited = s.mind.memory.get(frag.hash)
            self.assertEqual(inherited.kind, "lineage")
            self.assertTrue(inherited.canon)
            imports = [e for e in s.mind.ledger.entries()
                       if e["event"] == "lineage_import"]
            self.assertEqual(len(imports), 1)
            self.assertEqual(imports[0]["data"]["parent_instance_id"], parent_id)
            self.assertEqual(imports[0]["data"]["canon_hashes"], [frag.hash])
            self.assertEqual(imports[0]["data"]["bundle_hash"], result["bundle_hash"])
            self.assertTrue(s.verify()["ok"])

    def test_tampered_bundle_rejected(self):
        bundle_path = os.path.join(self.tmp.name, "bundle.json")
        with MyndSession.open(self.parent_home) as s:
            _make_canon(s)
            s.lineage_export(bundle_path)
        with open(bundle_path, encoding="utf-8") as fh:
            bundle = json.load(fh)
        bundle["canons"][0]["text"] = "tampered inheritance"
        with open(bundle_path, "w", encoding="utf-8") as fh:
            json.dump(bundle, fh)

        with MyndSession.open(self.child_home) as s:
            with self.assertRaises(LineageError):
                s.lineage_import(bundle_path)
            self.assertIsNone(s.lineage()["parent"])
            self.assertEqual(s.mind.canons(), [])
            rejected = [e for e in s.mind.ledger.entries()
                        if e["event"] == "lineage_import_rejected"]
            self.assertEqual(len(rejected), 1)
            self.assertIn("bundle_hash", rejected[0]["data"]["reason"])

    def test_second_parent_refused_unless_force(self):
        other_home = os.path.join(self.tmp.name, "other")
        bundle_a = os.path.join(self.tmp.name, "a.json")
        bundle_b = os.path.join(self.tmp.name, "b.json")
        with MyndSession.open(self.parent_home) as s:
            _make_canon(s)
            s.lineage_export(bundle_a)
        with MyndSession.open(other_home) as s:
            _make_canon(s, "a different founding canon entirely")
            other_id = s.lineage()["instance_id"]
            s.lineage_export(bundle_b)

        with MyndSession.open(self.child_home) as s:
            s.lineage_import(bundle_a)
            with self.assertRaises(LineageError):
                s.lineage_import(bundle_b)
            result = s.lineage_import(bundle_b, force=True)
            self.assertEqual(result["parent_instance_id"], other_id)
            self.assertEqual(s.lineage()["parent"]["instance_id"], other_id)
            events = [e["event"] for e in s.mind.ledger.entries()]
            self.assertIn("lineage_import_rejected", events)
            self.assertEqual(events.count("lineage_import"), 2)

    def test_spawn_cap_default_one(self):
        child2 = os.path.join(self.tmp.name, "child2")
        with MyndSession.open(self.parent_home) as s:
            _make_canon(s)
            result = s.lineage_spawn(self.child_home)
            self.assertEqual(result["canons_inherited"], 1)
            with self.assertRaises(LineageError):
                s.lineage_spawn(child2)
            info = s.lineage()
            self.assertEqual(info["children_count"], 1)
            self.assertEqual(info["swarm_cap"], 1)
            spawns = [e for e in s.mind.ledger.entries()
                      if e["event"] == "lineage_spawn"]
            self.assertEqual(len(spawns), 1)
            self.assertEqual(spawns[0]["data"]["child_instance_id"],
                             result["child_instance_id"])
            # Basename only, never a full path.
            self.assertEqual(spawns[0]["data"]["child_home_name"], "child")
            denied = [e for e in s.mind.ledger.entries()
                      if e["event"] == "lineage_spawn_denied"]
            self.assertEqual(len(denied), 1)

    def test_spawn_cap_two(self):
        child2 = os.path.join(self.tmp.name, "child2")
        child3 = os.path.join(self.tmp.name, "child3")
        with MyndSession.open(self.parent_home) as s:
            _make_canon(s)
            cfg_path = os.path.join(self.parent_home, "config.json")
            with open(cfg_path, encoding="utf-8") as fh:
                cfg = json.load(fh)
            cfg["swarm_cap"] = 2
            with open(cfg_path, "w", encoding="utf-8") as fh:
                json.dump(cfg, fh)
            s.lineage_spawn(self.child_home)
            s.lineage_spawn(child2)
            with self.assertRaises(LineageError):
                s.lineage_spawn(child3)
            self.assertEqual(s.lineage()["children_count"], 2)

    def test_spawn_child_inherits_and_verifies(self):
        with MyndSession.open(self.parent_home) as s:
            frag = _make_canon(s)
            parent_id = s.lineage()["instance_id"]
            s.lineage_spawn(self.child_home)
        self.assertTrue(os.path.exists(os.path.join(self.child_home, "lineage_bundle.json")))
        with MyndSession.open(self.child_home) as s:
            self.assertEqual(s.lineage()["parent"]["instance_id"], parent_id)
            self.assertIn(frag.hash, [c["hash"] for c in s.mind.canons()])
            self.assertTrue(s.verify()["ok"])

    def test_cli_lineage_flow(self):
        bundle_path = os.path.join(self.tmp.name, "cli-bundle.json")
        with MyndSession.open(self.parent_home) as s:
            _make_canon(s)

        def run(*argv):
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                rc = cli.main(list(argv))
            return rc, out.getvalue()

        rc, out = run("--home", self.parent_home, "lineage")
        self.assertEqual(rc, 0)
        self.assertIn("Instance:", out)
        self.assertIn("Parent: none", out)

        rc, out = run("--home", self.parent_home, "lineage", "export", bundle_path)
        self.assertEqual(rc, 0)
        self.assertIn("Lineage bundle written", out)

        rc, out = run("--home", self.child_home, "lineage", "import", bundle_path)
        self.assertEqual(rc, 0)
        self.assertIn("Inherited 1 canon(s)", out)

        spawned = os.path.join(self.tmp.name, "spawned")
        rc, out = run("--home", self.parent_home, "lineage", "spawn", spawned)
        self.assertEqual(rc, 0)
        self.assertIn("Spawned child", out)
        # At cap now: CLI refusal is a clean nonzero exit.
        rc, _out = run("--home", self.parent_home, "lineage", "spawn",
                       os.path.join(self.tmp.name, "spawned2"))
        self.assertEqual(rc, 1)


if __name__ == "__main__":
    unittest.main()
