"""Retention/consolidation v1.12.0: prune-to-archive + archive recall.

Firing and non-firing tests per rule (claims-vs-enforcement):
- rebirth prune archives, never deletes (invariant);
- archive channel admits flagged + penalized, active outranks
  archived at equal match;
- archive_recall off = active-only exactly;
- owner-rejected archived stays hidden;
- correction-flagged archived never leads over its correction;
- loop self-emission does not revive archive; owner re-ingest
  revives with canonization evidence reset.
"""

import json
import os
import tempfile
import unittest

from rhi_mynd import MyndSession
from rhi_mynd.memory import SymbolicMemory, content_hash


class TestPruneToArchive(unittest.TestCase):
    def test_prune_archives_never_deletes(self):
        mem = SymbolicMemory()
        keep = mem.add("the harbor light guides ships safely")
        drop = mem.add("quixotic jambalaya telescope recipes")
        dropped = mem.prune({keep.hash})
        self.assertEqual([f.hash for f in dropped], [drop.hash])
        held = mem.get(drop.hash)
        self.assertIsNotNone(held)
        self.assertTrue(held.archived)
        self.assertEqual(held.provenance["archived_by"],
                         "rebirth_prune")
        self.assertNotIn(drop.hash,
                         [f.hash for f in mem.fragments()])
        self.assertIn(drop.hash,
                      [f.hash for f in mem.archived_fragments()])

    def test_loop_emission_does_not_revive_owner_reingest_does(self):
        mem = SymbolicMemory()
        frag = mem.add("silent abacus counts falling maple seeds")
        frag.rebirths_survived = 3
        frag.used_survivals = 2
        mem.archive_fragment(frag.hash)
        mem.add(frag.text, kind="loop:spiral")
        self.assertTrue(mem.get(frag.hash).archived)
        mem.add(frag.text)
        revived = mem.get(frag.hash)
        self.assertFalse(revived.archived)
        # Canonization evidence resets across the archive boundary.
        self.assertEqual(revived.rebirths_survived, 0)
        self.assertEqual(revived.used_survivals, 0)


class TestArchiveRecall(unittest.TestCase):
    def _session(self, td):
        return MyndSession.open(os.path.join(td, "home"))

    def test_archived_reachable_flagged_active_outranks(self):
        with tempfile.TemporaryDirectory() as td:
            with self._session(td) as s:
                active = s.mind.memory.add(
                    "the lighthouse guides ships through storms")
                archived = s.mind.memory.add(
                    "the lighthouse guides ships through fog")
                s.mind.memory.archive_fragment(archived.hash)
                hits = s.ask("lighthouse guides ships", k=5)
                by_hash = {h["hash"]: h for h in hits}
                self.assertIn(archived.hash, by_hash)
                self.assertTrue(by_hash[archived.hash]["archived"])
                self.assertFalse(by_hash[active.hash]["archived"])
                self.assertEqual(hits[0]["hash"], active.hash)

    def test_archive_recall_off_is_active_only(self):
        with tempfile.TemporaryDirectory() as td:
            home = os.path.join(td, "home")
            os.makedirs(home)
            with open(os.path.join(home, "config.json"), "w",
                      encoding="utf-8") as fh:
                json.dump({"archive_recall": False}, fh)
            with MyndSession.open(home) as s:
                archived = s.mind.memory.add(
                    "quixotic jambalaya telescope recipes")
                s.mind.memory.archive_fragment(archived.hash)
                hits = s.ask("quixotic jambalaya telescope", k=5)
                self.assertNotIn(archived.hash,
                                 [h["hash"] for h in hits])

    def test_owner_rejected_archived_stays_hidden(self):
        with tempfile.TemporaryDirectory() as td:
            with self._session(td) as s:
                frag = s.mind.memory.add(
                    "quixotic jambalaya telescope recipes")
                frag.tier = "rejected"
                s.mind.memory.archive_fragment(frag.hash)
                hits = s.ask("quixotic jambalaya telescope", k=5)
                self.assertNotIn(frag.hash, [h["hash"] for h in hits])

    def test_archived_correction_flag_never_leads(self):
        with tempfile.TemporaryDirectory() as td:
            with self._session(td) as s:
                old = s.mind.memory.add(
                    "the harbor light is red at night")
                s.mind.memory.archive_fragment(old.hash)
                # Correction flags the archived original.
                s.correct_claim(
                    "the harbor light is red at night",
                    "the harbor light is green at night")
                hits = s.ask("harbor light night", k=5)
                self.assertTrue(hits)
                self.assertIn("green", hits[0]["text"])


if __name__ == "__main__":
    unittest.main()
