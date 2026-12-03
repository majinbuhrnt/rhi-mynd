"""Swarm canon exchange tests (v1.5.0).

Gates: (a) agreeing peer canon canonizes via the normal trust
path with peer provenance visible; (b) contradicting peer
canon lands contested and the disagreement surfaces on ask;
(c) Δ VETO lands rejected-tier, ledgered, never dropped;
(d) swarm cap refuses a second peer at cap 1; (e) determinism
— same seed canon + same bundle, same decisions. Plus: bundle
tamper refusal, self-exchange refusal, and peer claims never
corroborate each other (exchange is not corroboration).
"""

from __future__ import annotations

import json
import os
import tempfile
import unittest

from rhi_mynd.api import MyndSession
from rhi_mynd.swarm import SwarmError

BASE_CANON = "the harbor lighthouse flashes 12 units each season"
AGREE_CANON = "the harbor lighthouse flashes 12 units each winter"
CONTRA_CANON = "the harbor lighthouse flashes 3 units each season"
VETO_CANON = ("harbor lighthouse keeper counts 900 gulls near "
              "the pier at dawn")
NEW_CANON = "the cedar observatory tracks 7 comets each autumn"


def _seed_canon(session, text, **frag_fields):
    """Ingest text and mark it canon by hand (test seeding,
    the same pattern the verify-and-learn tests use)."""
    session.ingest(text, source="test")
    frag = next(f for f in session.mind.memory.fragments()
                if f.text == text)
    frag.canon = True
    for key, value in frag_fields.items():
        setattr(frag, key, value)
    return frag


def _open(home, config=None):
    os.makedirs(home, exist_ok=True)
    if config:
        with open(os.path.join(home, "config.json"), "w") as fh:
            json.dump(config, fh)
    return MyndSession.open(home)


def _drive_canonization(session, question, text, rounds=14):
    from benchmarks.tasks import COLLAPSE_TEXT
    from rhi_mynd.oct1 import compute as oct_compute
    from rhi_mynd.rebirth import execute_rebirth
    for _ in range(rounds):
        for _ in range(8):
            session.mind.memory.add(COLLAPSE_TEXT)
        session.ask(question)
        state = oct_compute(session.mind.memory.pattern_counts(),
                            session.mind.threshold,
                            session.mind.require_drag)
        if state.collapsed:
            execute_rebirth(
                session.mind.memory, session.mind.ledger, state,
                session.mind.threshold, session.mind.require_drag,
                protection_threshold=(
                    session.mind.retention_protection_threshold),
                protection_lambda=session.mind.retention_protection_lambda,
                relief_max_passes=session.mind.relief_max_passes,
                relief_protected_exponent=(
                    session.mind.relief_protected_exponent))
        frag = next((f for f in session.mind.memory.fragments()
                     if f.text == text), None)
        if frag is not None and frag.canon:
            return frag
    return next((f for f in session.mind.memory.fragments()
                 if f.text == text), None)


class SwarmExchangeTests(unittest.TestCase):
    def setUp(self):
        self._td = tempfile.TemporaryDirectory()
        self.addCleanup(self._td.cleanup)
        self.root = self._td.name

    def _peer_bundle(self, name, canons):
        home = os.path.join(self.root, name)
        path = os.path.join(self.root, f"{name}-bundle.json")
        with _open(home) as peer:
            for text, fields in canons:
                _seed_canon(peer, text, **fields)
            peer.swarm_export(path)
        return path

    def _receiver(self, name="receiver", config=None, seed=True):
        home = os.path.join(self.root, name)
        session = _open(home, config)
        if seed:
            _seed_canon(session, BASE_CANON)
        return session

    def test_agreeing_peer_canon_canonizes_via_trust_path(self):
        # Structured corroboration (same subject/predicate/value)
        # promotes the peer claim through the trust path while
        # wording distance keeps it a distinct canon (no dedup
        # merge): Δ ALLOW, shingle overlap below the merge floor.
        structured = {"catalog_subject": "harbor lighthouse",
                      "catalog_predicate": "flashes",
                      "catalog_value": "12"}
        peer_text = ("the harbor lighthouse flashes 12 units "
                     "every winter season")
        bundle = self._peer_bundle("peer-a", [(peer_text, {
            "provenance": dict(structured)})])
        with self._receiver(seed=False) as receiver:
            _seed_canon(receiver, BASE_CANON,
                        provenance=dict(structured))
            report = receiver.swarm_import(bundle)
            self.assertEqual(report["counts"]["eligible"], 1)
            self.assertEqual(report["counts"]["promoted"], 1)
            decision = report["decisions"][0]
            self.assertEqual(decision["outcome"], "eligible")
            self.assertEqual(decision["band"], "ALLOW")
            self.assertGreaterEqual(decision["delta"], 0.70)
            frag = next(f for f in receiver.mind.memory.fragments()
                        if f.text == peer_text)
            self.assertEqual(frag.tier, "canon_eligible")
            self.assertIn("peer_instance", frag.provenance)
            learned = (frag.provenance or {}).get(
                "learned_from") or []
            self.assertTrue(any("swarm://" in u for u in learned))
            canon = _drive_canonization(
                receiver, "harbor lighthouse flashes", peer_text)
            self.assertIsNotNone(canon)
            self.assertTrue(canon.canon)
            self.assertIn("peer_instance", canon.provenance)
            events = [e["event"]
                      for e in receiver.mind.ledger.entries()]
            self.assertIn("swarm_canon_decision", events)
            self.assertIn("swarm_peer_accepted", events)
            self.assertIn("canon_ratified", events)

    def test_contradicting_peer_canon_contested_and_surfaced(self):
        bundle = self._peer_bundle("peer-b", [(CONTRA_CANON, {})])
        with self._receiver() as receiver:
            report = receiver.swarm_import(bundle)
            self.assertEqual(report["counts"]["contested"], 1)
            decision = report["decisions"][0]
            self.assertEqual(decision["basis"], "value_conflict")
            frag = next(f for f in receiver.mind.memory.fragments()
                        if f.text == CONTRA_CANON)
            self.assertTrue(frag.contested)
            self.assertEqual(frag.tier, "claim")
            self.assertFalse(frag.canon)
            hits = {h["text"]: h for h in receiver.ask(
                "harbor lighthouse flashes units", k=10)}
            self.assertIn(CONTRA_CANON, hits)
            self.assertTrue(hits[CONTRA_CANON]["contested"])
            self.assertIn(BASE_CANON, hits)
            self.assertTrue(hits[BASE_CANON]["canon"])

    def test_veto_canon_rejected_tier_ledgered(self):
        bundle = self._peer_bundle("peer-c", [(VETO_CANON, {
            "tier": "claim", "contested": True,
            "provenance": {"url": "https://other.example/gulls",
                           "domain": "other.example"}})])
        with self._receiver() as receiver:
            report = receiver.swarm_import(bundle)
            self.assertEqual(report["counts"]["rejected"], 1)
            decision = report["decisions"][0]
            self.assertEqual(decision["band"], "VETO")
            self.assertLess(decision["delta"], 0.25)
            frags = receiver.mind.memory.fragments(
                include_archived=True)
            frag = next(f for f in frags if f.text == VETO_CANON)
            self.assertEqual(frag.tier, "rejected")
            self.assertTrue(frag.archived)
            self.assertFalse(frag.canon)
            ledgered = [e for e in receiver.mind.ledger.entries()
                        if e["event"] == "swarm_canon_decision"]
            self.assertEqual(len(ledgered), 1)
            self.assertEqual(ledgered[0]["data"]["outcome"],
                             "rejected")
            self.assertEqual(
                ledgered[0]["data"]["surface"],
                "mynd-claim-fragment@1")

    def test_cap_refuses_second_peer(self):
        bundle_a = self._peer_bundle("peer-d", [(AGREE_CANON, {})])
        bundle_b = self._peer_bundle("peer-e", [(NEW_CANON, {})])
        with self._receiver() as receiver:
            receiver.swarm_import(bundle_a)
            with self.assertRaises(SwarmError):
                receiver.swarm_import(bundle_b)
            denied = [e for e in receiver.mind.ledger.entries()
                      if e["event"] == "swarm_import_denied"]
            self.assertEqual(len(denied), 1)
            self.assertIn("swarm_cap 1 reached",
                          denied[0]["data"]["reason"])
            status = receiver.swarm_status()
            self.assertEqual(status["swarm_cap"], 1)
            self.assertEqual(len(status["peers"]), 1)

    def test_determinism_same_bundle_same_decisions(self):
        bundle = self._peer_bundle("peer-f", [(AGREE_CANON, {}),
                                              (CONTRA_CANON, {})])
        outcomes = []
        for name in ("receiver-1", "receiver-2"):
            with self._receiver(name=name) as receiver:
                report = receiver.swarm_import(bundle)
                outcomes.append([
                    {k: d[k] for k in ("canon_hash", "outcome",
                                       "delta", "band", "basis",
                                       "promoted", "merged")}
                    for d in report["decisions"]])
        self.assertEqual(outcomes[0], outcomes[1])
        self.assertEqual(len(outcomes[0]), 2)

    def test_tampered_bundle_refused(self):
        bundle = self._peer_bundle("peer-g", [(AGREE_CANON, {})])
        with open(bundle, encoding="utf-8") as fh:
            data = json.load(fh)
        data["canons"][0]["text"] = "tampered text entirely"
        with open(bundle, "w", encoding="utf-8") as fh:
            json.dump(data, fh)
        with self._receiver() as receiver:
            with self.assertRaises(SwarmError):
                receiver.swarm_import(bundle)
            denied = [e for e in receiver.mind.ledger.entries()
                      if e["event"] == "swarm_import_denied"]
            self.assertIn("bundle_hash mismatch",
                          denied[0]["data"]["reason"])
            self.assertFalse(any(
                f.text == "tampered text entirely"
                for f in receiver.mind.memory.fragments()))

    def test_self_exchange_refused(self):
        with self._receiver() as receiver:
            path = os.path.join(self.root, "self-bundle.json")
            receiver.swarm_export(path)
            with self.assertRaises(SwarmError):
                receiver.swarm_import(path)

    def test_peer_claims_never_corroborate_each_other(self):
        bundle_a = self._peer_bundle("peer-h", [(NEW_CANON, {})])
        bundle_b = self._peer_bundle("peer-i", [(NEW_CANON, {})])
        with self._receiver(config={"swarm_cap": 2}) as receiver:
            first = receiver.swarm_import(bundle_a)
            self.assertEqual(first["counts"]["eligible"], 1)
            self.assertEqual(first["counts"]["promoted"], 0)
            second = receiver.swarm_import(bundle_b)
            self.assertEqual(second["counts"]["merged"], 1)
            self.assertEqual(second["counts"]["promoted"], 0)
            frag = next(f for f in receiver.mind.memory.fragments()
                        if f.text == NEW_CANON)
            self.assertEqual(frag.tier, "claim")
            self.assertFalse(frag.canon)

    def test_no_same_subject_canon_is_eligible_but_unpromoted(self):
        bundle = self._peer_bundle("peer-j", [(NEW_CANON, {})])
        with self._receiver() as receiver:
            report = receiver.swarm_import(bundle)
            decision = report["decisions"][0]
            self.assertEqual(decision["basis"],
                             "no_same_subject_canon")
            self.assertIsNone(decision["delta"])
            self.assertFalse(decision["promoted"])
            frag = next(f for f in receiver.mind.memory.fragments()
                        if f.text == NEW_CANON)
            self.assertEqual(frag.tier, "claim")

    def test_cli_swarm_roundtrip(self):
        from rhi_mynd.cli import main
        bundle = self._peer_bundle("peer-k", [(AGREE_CANON, {})])
        home = os.path.join(self.root, "cli-receiver")
        with self._receiver(name="cli-receiver"):
            pass
        self.assertEqual(
            main(["--home", home, "swarm", "import", bundle]), 0)
        self.assertEqual(
            main(["--home", home, "swarm", "status"]), 0)
        out = os.path.join(self.root, "cli-out.json")
        self.assertEqual(
            main(["--home", home, "swarm", "export", out]), 0)
        self.assertTrue(os.path.exists(out))


if __name__ == "__main__":
    unittest.main()
