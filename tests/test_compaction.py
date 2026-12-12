"""Compaction (2.0): checkpointing, summaries, decay tiers.

Claims-vs-enforcement: dry-run writes nothing; confirmed
checkpoint moves the span to cold storage, the full chain
verifies across cold+hot, the existing Ledger class opens and
appends without truncation fail-closed; reversal restores
byte-identical ledger bytes; a corrupt cold file fails
verification and blocks restore; canon is never compact_first;
summary provenance lists every source and sources stay archived;
clusters below min_cluster are not consolidated.
"""
import json
import os
import subprocess
import sys
import tempfile
import unittest

from rhi_mynd.compaction import (
    checkpoint_ledger, compaction_plan, consolidate_archived,
    reconstructed_entries, restore_ledger, verify_with_checkpoints)
from rhi_mynd.ledger import Ledger
from rhi_mynd.memory import SymbolicMemory, content_hash

CLUSTER_TEXTS = [
    "Harbor lighthouse keeper records amber light flashes over "
    "harbor water nightly.",
    "Harbor lighthouse keeper logs amber light flashes across "
    "harbor water nightly.",
    "Harbor lighthouse keeper notes amber light signals over "
    "harbor water nightly.",
    "Harbor lighthouse keeper watches amber light flashes above "
    "harbor water nightly.",
]


def _snapshot_tree(root):
    snap = {}
    for dirpath, _dirs, files in os.walk(root):
        for name in files:
            path = os.path.join(dirpath, name)
            with open(path, "rb") as fh:
                snap[os.path.relpath(path, root)] = fh.read()
    return snap


class CheckpointTestCase(unittest.TestCase):
    def setUp(self):
        self._td = tempfile.TemporaryDirectory()
        self.home = os.path.join(self._td.name, "home")
        os.makedirs(self.home)
        self.ledger_path = os.path.join(self.home, "ledger.jsonl")
        ledger = Ledger(self.ledger_path)
        for i in range(60):
            ledger.append("input", {"kind": "owner",
                                    "text": f"fact number {i} about "
                                            f"harbor topic {i % 5}"})
        with open(self.ledger_path, "rb") as fh:
            self.original_bytes = fh.read()
        with open(self.ledger_path + ".head", "rb") as fh:
            self.original_anchor = fh.read()

    def tearDown(self):
        self._td.cleanup()


class TestCheckpoint(CheckpointTestCase):
    def test_dry_run_writes_nothing(self):
        before = _snapshot_tree(self.home)
        report = checkpoint_ledger(self.home, keep_tail=10)
        self.assertTrue(report["ok"])
        self.assertTrue(report["dry_run"])
        self.assertFalse(report["checkpointed"])
        self.assertEqual(report["count"], 50)
        self.assertEqual(_snapshot_tree(self.home), before)
        self.assertFalse(os.path.exists(os.path.join(self.home, "cold")))

    def test_confirm_moves_span_and_chain_verifies(self):
        report = checkpoint_ledger(self.home, keep_tail=10, confirm=True)
        self.assertTrue(report["ok"], report)
        self.assertTrue(report["checkpointed"])
        self.assertLess(report["hot_bytes_after"],
                        report["hot_bytes_before"])
        cold = os.path.join(self.home, "cold", report["cold_file"])
        self.assertTrue(os.path.exists(cold))
        verify = verify_with_checkpoints(self.home)
        self.assertTrue(verify["ok"], verify)
        self.assertEqual(verify["entries"], 60)
        self.assertEqual(verify["hot_entries"], 10)
        self.assertEqual(verify["cold_entries"], 50)
        self.assertTrue(verify["manifest_agrees"])
        # Head anchor untouched by the move.
        with open(self.ledger_path + ".head", "rb") as fh:
            self.assertEqual(fh.read(), self.original_anchor)
        # Existing Ledger class opens (no truncation fail-closed)
        # and appends continue seq/prev correctly.
        ledger = Ledger(self.ledger_path)
        self.assertEqual(ledger.head()["seq"], 59)
        entries = ledger.entries()
        self.assertEqual(entries[0]["event"], "compaction_checkpoint")
        self.assertTrue(entries[0]["data"]["checkpoint_anchor"])
        self.assertEqual(len(entries), 11)
        appended = ledger.append("input", {"kind": "owner",
                                           "text": "after checkpoint"})
        self.assertEqual(appended["seq"], 60)
        self.assertTrue(verify_with_checkpoints(self.home)["ok"])
        self.assertEqual(len(reconstructed_entries(self.home)), 61)

    def test_reversal_restores_identical_bytes(self):
        checkpoint_ledger(self.home, keep_tail=10, confirm=True)
        report = restore_ledger(self.home, append_event=False)
        self.assertTrue(report["ok"], report)
        self.assertTrue(report["restored"])
        with open(self.ledger_path, "rb") as fh:
            self.assertEqual(fh.read(), self.original_bytes)
        with open(self.ledger_path + ".head", "rb") as fh:
            self.assertEqual(fh.read(), self.original_anchor)
        self.assertEqual(Ledger(self.ledger_path).verify(), (True, None))
        self.assertFalse(os.path.exists(os.path.join(self.home, "cold")))

    def test_reversal_default_ledgers_event_after_identical_prefix(self):
        checkpoint_ledger(self.home, keep_tail=10, confirm=True)
        report = restore_ledger(self.home)
        self.assertTrue(report["restored"], report)
        with open(self.ledger_path, "rb") as fh:
            restored = fh.read()
        self.assertTrue(restored.startswith(self.original_bytes))
        entries = Ledger(self.ledger_path).entries()
        self.assertEqual(entries[-1]["event"], "compaction_restored")
        self.assertEqual(Ledger(self.ledger_path).verify(), (True, None))

    def test_post_checkpoint_entries_survive_restore(self):
        checkpoint_ledger(self.home, keep_tail=10, confirm=True)
        Ledger(self.ledger_path).append(
            "input", {"kind": "owner", "text": "kept through restore"})
        report = restore_ledger(self.home, append_event=False)
        self.assertTrue(report["restored"], report)
        entries = Ledger(self.ledger_path).entries()
        self.assertEqual(len(entries), 61)
        self.assertEqual(entries[-1]["data"]["text"],
                         "kept through restore")
        self.assertEqual(Ledger(self.ledger_path).verify(), (True, None))

    def test_second_checkpoint_chains_and_restores(self):
        checkpoint_ledger(self.home, keep_tail=30, confirm=True)
        ledger = Ledger(self.ledger_path)
        for i in range(20):
            ledger.append("input", {"kind": "owner",
                                    "text": f"second wave {i}"})
        with open(self.ledger_path, "rb") as fh:
            pass  # hot bytes are checkpointed form, not original
        report = checkpoint_ledger(self.home, keep_tail=10, confirm=True)
        self.assertTrue(report["checkpointed"], report)
        verify = verify_with_checkpoints(self.home)
        self.assertTrue(verify["ok"], verify)
        self.assertEqual(len(verify["checkpoints"]), 2)
        self.assertEqual(verify["entries"], 80)
        restored = restore_ledger(self.home, append_event=False)
        self.assertTrue(restored["restored"], restored)
        entries = Ledger(self.ledger_path).entries()
        self.assertEqual(len(entries), 80)
        self.assertEqual([e["seq"] for e in entries], list(range(80)))
        self.assertEqual(Ledger(self.ledger_path).verify(), (True, None))
        # First 60 entries are byte-identical to the original span.
        with open(self.ledger_path, "rb") as fh:
            self.assertTrue(fh.read().startswith(self.original_bytes))

    def test_corrupt_cold_file_fails_verify_and_blocks_restore(self):
        report = checkpoint_ledger(self.home, keep_tail=10, confirm=True)
        cold = os.path.join(self.home, "cold", report["cold_file"])
        with open(cold, "r+b") as fh:
            fh.seek(20)
            fh.write(b"\xff\xff\xff")
        verify = verify_with_checkpoints(self.home)
        self.assertFalse(verify["ok"])
        self.assertTrue(any("digest" in e or "unreadable" in e
                            for e in verify["errors"]), verify)
        refused = restore_ledger(self.home)
        self.assertFalse(refused["ok"])
        self.assertTrue(refused["refused"])
        refused_cp = checkpoint_ledger(self.home, keep_tail=5,
                                       confirm=True)
        self.assertFalse(refused_cp["ok"])

    def test_tampered_ledger_refuses_checkpoint(self):
        lines = self.original_bytes.splitlines(keepends=True)
        entry = json.loads(lines[5])
        entry["data"]["text"] = "tampered"
        lines[5] = (json.dumps(entry, sort_keys=True) + "\n").encode()
        with open(self.ledger_path, "wb") as fh:
            fh.write(b"".join(lines))
        report = checkpoint_ledger(self.home, keep_tail=10, confirm=True)
        self.assertFalse(report["ok"])
        self.assertTrue(report["refused"])
        self.assertFalse(os.path.exists(os.path.join(self.home, "cold")))

    def test_tail_covering_ledger_is_noop(self):
        report = checkpoint_ledger(self.home, keep_tail=60, confirm=True)
        self.assertTrue(report["ok"])
        self.assertFalse(report["checkpointed"])
        self.assertEqual(report["reason"], "tail_covers_hot_ledger")
        with open(self.ledger_path, "rb") as fh:
            self.assertEqual(fh.read(), self.original_bytes)

    def test_keep_tail_zero_refused_loudly(self):
        with self.assertRaises(ValueError):
            checkpoint_ledger(self.home, keep_tail=0, confirm=True)

    def test_restore_without_checkpoint_is_noop(self):
        report = restore_ledger(self.home)
        self.assertTrue(report["ok"])
        self.assertFalse(report["restored"])
        with open(self.ledger_path, "rb") as fh:
            self.assertEqual(fh.read(), self.original_bytes)


class TestLiveLockRefusal(CheckpointTestCase):
    """Single-writer: checkpoint/restore under a live session
    would let that session append at a stale seq and duplicate
    seqs / break the chain, so both refuse while another live
    process holds home/.lock. Stale/absent/own-pid locks pass."""

    def _write_lock(self, pid):
        with open(os.path.join(self.home, ".lock"), "w",
                  encoding="utf-8") as fh:
            fh.write(str(pid))

    def test_live_lock_refuses_checkpoint_and_restore(self):
        # Checkpoint first (no lock), so restore has work to do.
        report = checkpoint_ledger(self.home, keep_tail=10,
                                   confirm=True)
        self.assertTrue(report["checkpointed"], report)
        with open(self.ledger_path, "rb") as fh:
            checkpointed_bytes = fh.read()
        sleeper = subprocess.Popen(
            [sys.executable, "-c", "import time; time.sleep(30)"])
        try:
            self._write_lock(sleeper.pid)
            for label, call in (
                    ("checkpoint dry-run",
                     lambda: checkpoint_ledger(self.home,
                                               keep_tail=5)),
                    ("checkpoint confirm",
                     lambda: checkpoint_ledger(self.home,
                                               keep_tail=5,
                                               confirm=True)),
                    ("restore dry-run",
                     lambda: restore_ledger(self.home,
                                            confirm=False)),
                    ("restore confirm",
                     lambda: restore_ledger(self.home))):
                with self.subTest(label=label):
                    refused = call()
                    self.assertFalse(refused["ok"], refused)
                    self.assertTrue(refused["refused"])
                    self.assertEqual(refused["reason"],
                                     "live_writer_lock")
                    self.assertEqual(refused["lock_pid"],
                                     sleeper.pid)
            # Nothing was rewritten under the live lock.
            with open(self.ledger_path, "rb") as fh:
                self.assertEqual(fh.read(), checkpointed_bytes)
            self.assertTrue(verify_with_checkpoints(self.home)["ok"])
        finally:
            sleeper.terminate()
            sleeper.wait(timeout=10)

    def test_stale_and_own_pid_locks_allowed(self):
        dead = subprocess.Popen([sys.executable, "-c", "pass"])
        dead.wait(timeout=10)
        self._write_lock(dead.pid)  # stale: pid no longer live
        report = checkpoint_ledger(self.home, keep_tail=10,
                                   confirm=True)
        self.assertTrue(report["checkpointed"], report)
        self._write_lock(os.getpid())  # own process: same writer
        restored = restore_ledger(self.home, append_event=False)
        self.assertTrue(restored["restored"], restored)
        with open(self.ledger_path, "rb") as fh:
            self.assertEqual(fh.read(), self.original_bytes)

    def test_absent_lock_allowed(self):
        self.assertFalse(os.path.exists(
            os.path.join(self.home, ".lock")))
        report = checkpoint_ledger(self.home, keep_tail=10,
                                   confirm=True)
        self.assertTrue(report["checkpointed"], report)
        restored = restore_ledger(self.home, append_event=False)
        self.assertTrue(restored["restored"], restored)


class ConsolidateTestCase(unittest.TestCase):
    def setUp(self):
        self._td = tempfile.TemporaryDirectory()
        self.ledger = Ledger(os.path.join(self._td.name, "ledger.jsonl"))
        self.memory = SymbolicMemory()
        self.cluster_hashes = []
        for text in CLUSTER_TEXTS:
            frag = self.memory.add(text, kind="owner")
            self.memory.archive_fragment(frag.hash)
            self.cluster_hashes.append(frag.hash)

    def tearDown(self):
        self._td.cleanup()


class TestConsolidateArchived(ConsolidateTestCase):
    def test_dry_run_creates_nothing(self):
        report = consolidate_archived(self.memory, ledger=self.ledger)
        self.assertTrue(report["dry_run"])
        self.assertEqual(len(report["clusters"]), 1)
        self.assertEqual(report["summaries_created"], 0)
        planned = report["clusters"][0]["summary_hash"]
        self.assertIsNone(self.memory.get(planned))
        self.assertEqual(self.ledger.entries(), [])

    def test_summary_provenance_lists_all_sources(self):
        report = consolidate_archived(self.memory, ledger=self.ledger,
                                      confirm=True)
        self.assertEqual(report["summaries_created"], 1)
        cluster = report["clusters"][0]
        self.assertEqual(sorted(cluster["source_hashes"]),
                         sorted(self.cluster_hashes))
        summary = self.memory.get(cluster["summary_hash"])
        self.assertIsNotNone(summary)
        self.assertEqual(summary.kind, "summary")
        self.assertFalse(summary.archived)
        self.assertEqual(sorted(summary.provenance["summary_of"]),
                         sorted(self.cluster_hashes))
        self.assertEqual(sorted(summary.provenance["depends_on"]),
                         sorted(self.cluster_hashes))
        # Sources stay archived and reachable, never erased.
        for hash_ in self.cluster_hashes:
            frag = self.memory.get(hash_)
            self.assertIsNotNone(frag)
            self.assertTrue(frag.archived)
        events = [e for e in self.ledger.entries()
                  if e["event"] == "consolidation_summary"]
        self.assertEqual(len(events), 1)
        self.assertEqual(sorted(events[0]["data"]["source_hashes"]),
                         sorted(self.cluster_hashes))

    def test_idempotent_second_run(self):
        consolidate_archived(self.memory, ledger=self.ledger,
                             confirm=True)
        again = consolidate_archived(self.memory, ledger=self.ledger,
                                     confirm=True)
        self.assertEqual(again["summaries_created"], 0)
        self.assertTrue(again["clusters"][0]["existing"])
        events = [e for e in self.ledger.entries()
                  if e["event"] == "consolidation_summary"]
        self.assertEqual(len(events), 1)

    def test_cluster_below_min_not_consolidated(self):
        memory = SymbolicMemory()
        for text in CLUSTER_TEXTS[:2]:
            frag = memory.add(text, kind="owner")
            memory.archive_fragment(frag.hash)
        report = consolidate_archived(memory, ledger=self.ledger,
                                      min_cluster=3, confirm=True)
        self.assertEqual(report["clusters"], [])
        self.assertEqual(report["summaries_created"], 0)
        self.assertEqual(len(report["unclustered_hashes"]), 2)

    def test_contested_and_canon_archived_excluded(self):
        contested = self.memory.add(
            "Harbor lighthouse keeper records amber light flashes "
            "over harbor water nightly indeed.", kind="owner")
        self.memory.archive_fragment(contested.hash)
        contested.contested = True
        canon = self.memory.add(
            "Harbor lighthouse amber light is the harbor signal.",
            kind="owner")
        self.memory.archive_fragment(canon.hash)
        canon.canon = True
        report = consolidate_archived(self.memory, ledger=self.ledger,
                                      confirm=True)
        self.assertEqual(report["excluded"]["contested"], 1)
        self.assertEqual(report["excluded"]["canon"], 1)
        sources = report["clusters"][0]["source_hashes"]
        self.assertNotIn(contested.hash, sources)
        self.assertNotIn(canon.hash, sources)


class TestCompactionPlan(unittest.TestCase):
    def setUp(self):
        self.memory = SymbolicMemory()

    def _add(self, text, kind="text", **flags):
        frag = self.memory.add(text, kind=kind)
        for key, value in flags.items():
            setattr(frag, key, value)
        return frag

    def test_canon_never_compact_first(self):
        # Canon + archived + contested + loop kind: still protected.
        canon = self._add("Canon fact stands here.", kind="loop:spiral",
                          canon=True, archived=True, contested=True)
        plan = compaction_plan(self.memory)
        self.assertIn(canon.hash, plan["tiers"]["protected"])
        self.assertNotIn(canon.hash, plan["tiers"]["compact_first"])
        # No policy override can demote a canon.
        plan2 = compaction_plan(self.memory, policy={
            "protect_owner_taught": False,
            "compact_kinds": ["loop:"]})
        self.assertIn(canon.hash, plan2["tiers"]["protected"])

    def test_tier_classification_and_reasons(self):
        owner = self._add("Owner taught standing fact.", kind="owner")
        owner.provenance = {"owner_stated": True}
        loop = self._add("loop echo restatement words", kind="loop:spiral")
        archived = self._add("Old archived fragment text.")
        archived.archived = True
        standard = self._add("Ordinary active fragment text.")
        superseded = self._add("Old superseded claim text.")
        superseded.contested = True
        correcting = self._add("New correcting claim text.")
        superseded.provenance = {"correction_propagation": {
            "source_hash": superseded.hash,
            "correcting_hash": correcting.hash,
            "relation": "superseded", "depth": 0}}
        plan = compaction_plan(self.memory)
        tiers, reasons = plan["tiers"], plan["reasons"]
        self.assertIn(owner.hash, tiers["protected"])
        self.assertEqual(reasons[owner.hash], "owner_taught_standing")
        self.assertIn(correcting.hash, tiers["protected"])
        self.assertEqual(reasons[correcting.hash], "correcting_fragment")
        self.assertIn(loop.hash, tiers["compact_first"])
        self.assertIn(archived.hash, tiers["compact_first"])
        self.assertIn(superseded.hash, tiers["compact_first"])
        self.assertEqual(reasons[superseded.hash], "superseded")
        self.assertIn(standard.hash, tiers["standard"])
        self.assertEqual(plan["total"], 6)
        self.assertEqual(sum(plan["counts"].values()), 6)

    def test_policy_overrides(self):
        archived = self._add("Archived but policy keeps standard.")
        archived.archived = True
        owner = self._add("Owner fact policy unprotects.", kind="owner")
        owner.provenance = {"owner_stated": True}
        plan = compaction_plan(self.memory, policy={
            "archived_compact_first": False,
            "protect_owner_taught": False})
        self.assertIn(archived.hash, plan["tiers"]["standard"])
        self.assertIn(owner.hash, plan["tiers"]["standard"])

    def test_plan_is_pure(self):
        frag = self._add("Purity check fragment.", kind="owner")
        before = [(f.hash, f.archived, f.contested, f.provenance)
                  for f in self.memory.fragments(include_archived=True)]
        compaction_plan(self.memory)
        after = [(f.hash, f.archived, f.contested, f.provenance)
                 for f in self.memory.fragments(include_archived=True)]
        self.assertEqual(before, after)
        self.assertEqual(content_hash("Purity check fragment."),
                         frag.hash)


if __name__ == "__main__":
    unittest.main()
