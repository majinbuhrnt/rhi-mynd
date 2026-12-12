"""Sleep-time consolidation tests (canon review, rule refinement,
memory compression, determinism, restart continuity, daemon option)."""

import contextlib
import io
import os
import shutil
import tempfile
import unittest

from rhi_mynd import cli
from rhi_mynd.api import MyndSession
from rhi_mynd.memory import content_hash
from rhi_mynd.mynd import RhiMynd
from rhi_mynd.scheduler import Scheduler
from rhi_mynd.store import Store

BEACON = "beacon beacon beacon signal"


def _extract_beacon(mind):
    for _ in range(12):
        result = mind.ingest(BEACON)
        if "attend_beacon" in result.extracted_rules:
            return
    raise AssertionError("attend_beacon was not extracted")


class TestConsolidation(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.ledger_path = os.path.join(self.tmp.name, "ledger.jsonl")
        self.mind = RhiMynd(self.ledger_path, emissions_per_pulse=0)

    def tearDown(self):
        self.tmp.cleanup()

    def _events(self, name=None):
        entries = self.mind.ledger.entries()
        if name is None:
            return entries
        return [e for e in entries if e["event"] == name]

    def test_archives_weak_unretrieved_only(self):
        self.mind.ingest("patterns repeat in tides and seasons")  # retrieved at ingest
        weak = self.mind.memory.add("quixotic jambalaya telescope")  # zero retrievals
        strong = self.mind.memory.add("velvet compass orchards")
        strong.strength = 2.0  # above the 1.5 floor

        result = self.mind.consolidate()

        self.assertEqual(result["fragments_archived"], [weak.hash])
        self.assertTrue(self.mind.memory.get(weak.hash).archived)
        self.assertFalse(self.mind.memory.get(strong.hash).archived)
        # Patterns move to the archive, out of the spiral; nothing deleted.
        self.assertNotIn("quixotic jambalaya", self.mind.memory.pattern_counts())
        self.assertIn("quixotic jambalaya", self.mind.memory.archive_counts())
        self.assertIsNotNone(self.mind.memory.get(weak.hash))
        # Ledgered start/finish + per-fragment event; chain intact.
        self.assertEqual(len(self._events("consolidation_start")), 1)
        finish = self._events("consolidation_finish")
        self.assertEqual(len(finish), 1)
        self.assertEqual(finish[0]["data"]["fragments_archived"], 1)
        archived_events = self._events("fragment_archived")
        self.assertEqual([e["data"]["hash"] for e in archived_events], [weak.hash])
        ok, bad = self.mind.ledger.verify()
        self.assertTrue(ok, f"ledger failed at {bad}")

    def test_strength_floor_is_configurable(self):
        frag = self.mind.memory.add("amber telescope comet")
        frag.strength = 1.2
        self.assertEqual(self.mind.consolidate(1.1)["fragments_archived"], [])
        self.assertEqual(self.mind.consolidate(1.5)["fragments_archived"], [frag.hash])

    def test_canon_never_archived(self):
        frag = self.mind.memory.add("load bearing canon text")
        frag.canon = True  # strength 1.0, zero retrievals, huge floor
        result = self.mind.consolidate(99.0)
        self.assertEqual(result["fragments_archived"], [])
        self.assertFalse(self.mind.memory.get(frag.hash).archived)

    def test_canon_review_reports_missing_not_removed(self):
        real = self.mind.memory.add("durable canon fragment")
        real.canon = True
        real.rebirths_survived = 3
        self.mind.ledger.append("canon_ratified", {
            "hash": real.hash, "text": real.text, "survivals": 3})
        ghost = "ab" * 32  # ratified in ledger history, absent from memory
        self.mind.ledger.append("canon_ratified", {
            "hash": ghost, "text": "restored away canon", "survivals": 3})

        result = self.mind.consolidate()

        self.assertEqual(result["canons_reviewed"], 2)
        self.assertEqual(result["canons_present"], 1)
        self.assertEqual(result["canons_missing"], [ghost])
        reviews = {e["data"]["canon_hash"]: e["data"]["present"]
                   for e in self._events("canon_review")}
        self.assertEqual(reviews, {real.hash: True, ghost: False})
        finish = self._events("consolidation_finish")[0]["data"]
        self.assertEqual(finish["canons_missing"], 1)
        # Reported only: the real canon is untouched, nothing removed.
        self.assertTrue(self.mind.memory.get(real.hash).canon)

    def test_rule_retirement_stops_firing(self):
        _extract_beacon(self.mind)
        # Extraction happened after this pulse's SOAR cycles: zero firings.
        result = self.mind.consolidate()
        self.assertEqual(result["rules_retired"], ["attend_beacon"])
        self.assertEqual(len(self._events("rule_retired")), 1)
        # Record retained: production + extracted entry remain.
        self.assertTrue(any(p.name == "attend_beacon" for p in self.mind.soar.productions))
        self.assertIn("attend_beacon", self.mind.clarion.extracted)
        self.assertEqual(self.mind.status()["clarion"]["retired_rules"], ["attend_beacon"])

        retired_seq = self.mind.ledger.head()["seq"]
        pulse = self.mind.ingest(BEACON)
        self.assertNotIn("attend_beacon", pulse.fired_productions)
        later = [e for e in self.mind.ledger.entries() if e["seq"] > retired_seq]
        self.assertFalse(any(
            e["event"] == "goal_pushed" and e["data"].get("by") == "attend_beacon"
            for e in later))

    def test_rule_confidence_boost(self):
        _extract_beacon(self.mind)
        # Firing history is read from the ledger: record three allowed firings.
        for _ in range(3):
            self.mind.ledger.append("production_matched", {
                "production": "attend_beacon", "gate_allowed": True,
                "gate_reason": "test", "action": {"type": "push_goal"}})
        result = self.mind.consolidate()
        self.assertEqual(result["rules_retired"], [])
        self.assertEqual(result["rules_boosted"],
                         [{"rule": "attend_beacon", "firings": 3, "confidence": 0.75}])
        events = self._events("rule_confidence")
        self.assertEqual(len(events), 1)
        self.assertEqual(events[0]["data"]["confidence"], 0.75)
        self.assertEqual(
            self.mind.status()["clarion"]["rule_confidence"]["attend_beacon"], 0.75)
        # Unchanged history: a second pass records no new confidence.
        self.assertEqual(self.mind.consolidate()["rules_boosted"], [])
        self.assertEqual(len(self._events("rule_confidence")), 1)

    def test_archived_reachable_flagged_and_revivable(self):
        home = os.path.join(self.tmp.name, "brain")
        with MyndSession.open(home) as s:
            frag = s.mind.memory.add("quixotic jambalaya telescope")
            result = s.consolidate()
            self.assertIn(frag.hash, result["fragments_archived"])
            # v1.12.0 archive recall: archived fragment is cold
            # storage, reachable flagged as archived, never
            # silently promoted to active standing.
            hits = s.ask("quixotic jambalaya telescope")
            arch_hits = [h for h in hits if h["hash"] == frag.hash]
            self.assertTrue(arch_hits)
            self.assertTrue(arch_hits[0]["archived"])
            self.assertTrue(s.mind.memory.get(frag.hash).archived)
            self.assertTrue(s.verify()["ok"])
            # Never deleted: still held, patterns in the archive.
            self.assertIsNotNone(s.mind.memory.get(frag.hash))
            self.assertIn("quixotic jambalaya", s.mind.memory.archive_counts())
            # Re-ingesting the same content revives it.
            s.ingest("quixotic jambalaya telescope")
            self.assertFalse(s.mind.memory.get(frag.hash).archived)
            hits = s.ask("quixotic jambalaya telescope")
            self.assertIn(frag.hash, [h["hash"] for h in hits])

    def test_determinism_same_ledger_state(self):
        home_a = os.path.join(self.tmp.name, "a")
        with MyndSession.open(home_a) as s:
            s.ingest("patterns repeat in tides and seasons")
            s.ingest("memory is reconstruction not storage")
            _extract_beacon(s.mind)
            # Added after the pulses so no rebirth prune can drop it first.
            s.mind.memory.add("quixotic jambalaya telescope")
        home_b = os.path.join(self.tmp.name, "b")
        shutil.copytree(home_a, home_b)
        lock = os.path.join(home_b, ".lock")
        if os.path.exists(lock):
            os.remove(lock)

        results = []
        for home in (home_a, home_b):
            with MyndSession.open(home) as s:
                results.append(s.consolidate())
        self.assertEqual(results[0], results[1])
        self.assertTrue(results[0]["fragments_archived"])
        self.assertEqual(results[0]["rules_retired"], ["attend_beacon"])

    def test_restart_continuity(self):
        home = os.path.join(self.tmp.name, "brain")
        weak_hash = content_hash("quixotic jambalaya telescope")
        with MyndSession.open(home) as s:
            _extract_beacon(s.mind)
            # Added after the pulses so no rebirth prune can drop it first.
            s.mind.memory.add("quixotic jambalaya telescope")
            result = s.consolidate()
            self.assertIn(weak_hash, result["fragments_archived"])
            self.assertEqual(result["rules_retired"], ["attend_beacon"])

        with MyndSession.open(home) as s:
            self.assertTrue(s.mind.memory.get(weak_hash).archived)
            # Archive recall survives restart, flagged archived.
            hits = [h for h in s.ask("quixotic jambalaya")
                    if h["hash"] == weak_hash]
            self.assertTrue(hits and hits[0]["archived"])
            self.assertEqual(s.status()["clarion"]["retired_rules"], ["attend_beacon"])
            pulse = s.mind.ingest(BEACON)
            self.assertNotIn("attend_beacon", pulse.fired_productions)
            self.assertTrue(s.verify()["ok"])

    def test_daemon_consolidate_every(self):
        home = os.path.join(self.tmp.name, "daemon")
        store = Store(home)
        mind = store.open()
        scheduler = Scheduler(store, mind)
        scheduler.run_daemon(interval_s=0.0, max_pulses=4, consolidate_every=2)
        finishes = [e for e in mind.ledger.entries()
                    if e["event"] == "consolidation_finish"]
        self.assertEqual(len(finishes), 2)
        scheduler.close()

        home2 = os.path.join(self.tmp.name, "daemon-off")
        store2 = Store(home2)
        mind2 = store2.open()
        scheduler2 = Scheduler(store2, mind2)
        scheduler2.run_daemon(interval_s=0.0, max_pulses=3)  # default off
        self.assertFalse(any(e["event"] == "consolidation_start"
                             for e in mind2.ledger.entries()))
        scheduler2.close()

    def test_cli_consolidate(self):
        home = os.path.join(self.tmp.name, "cli-brain")
        with MyndSession.open(home) as s:
            s.ingest("patterns repeat in tides and seasons")
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            rc = cli.main(["--home", home, "consolidate"])
        self.assertEqual(rc, 0)
        self.assertIn("Consolidation pass 1 complete", out.getvalue())
        with MyndSession.open(home) as s:
            self.assertTrue(any(e["event"] == "consolidation_finish"
                                for e in s.mind.ledger.entries()))


if __name__ == "__main__":
    unittest.main()
