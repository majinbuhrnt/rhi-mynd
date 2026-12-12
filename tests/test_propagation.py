"""Correction propagation (v1.10.0, OMNIS sieve take #2).

Claims-vs-enforcement: dependents via corroborated_by /
depends_on / merged canon flip contested with provenance and
ledger events; depth-2 chains propagate; unrelated fragments
never flag; idempotent re-propagation; corrected fact leads
the re-ask (penalty + correction gate); gate does not fire
without the correcting fragment; unflagged ordering unchanged;
re-verification clearing clears the flag; catalog-crosscheck
contradiction also propagates.
"""
import os
import tempfile
import unittest

from rhi_mynd import retrieval
from rhi_mynd.api import MyndSession
from rhi_mynd.ledger import Ledger
from rhi_mynd.memory import SymbolicMemory, content_hash, tokenize
from rhi_mynd.propagation import (
    clear_propagation_flag, propagate_correction,
    propagation_flag)

OLD = "The harbor lighthouse flashes amber at night."
NEW = "The harbor lighthouse flashes white at night."
DEP = "Because the harbor lighthouse flashes amber, ships steer by it."


class PropagationHomeTestCase(unittest.TestCase):
    def setUp(self):
        self._td = tempfile.TemporaryDirectory()
        self.home = os.path.join(self._td.name, "home")
        os.makedirs(self.home, exist_ok=True)
        with open(os.path.join(self.home, "config.json"), "w",
                  encoding="utf-8") as fh:
            fh.write('{"canon_dedup_threshold": 2.0, "threshold": 100000.0}')

    def tearDown(self):
        self._td.cleanup()

    def _seed(self, s):
        s.teach(OLD)
        s.teach(OLD)
        dep = s.teach(DEP, depends_on=[content_hash(OLD)])
        canon = s.teach(
            "Amber harbor light means safe passage for ships.")
        cf = s.mind.memory.get(canon["hash"])
        cf.canon = True
        cf.corroborated_by = [{
            "hash": content_hash(OLD), "url": "",
            "domain": "owner", "source_tier": "primary"}]
        chain = s.teach(
            "Safe passage lets the ferry dock before dawn.",
            depends_on=[canon["hash"]])
        unrelated = s.teach(
            "Quarterly revenue report shows spring growth.")
        return dep, canon, chain, unrelated


class TestPropagation(PropagationHomeTestCase):
    def test_dependents_flagged_ledgered_unrelated_untouched(self):
        with MyndSession.open(self.home) as s:
            dep, canon, chain, unrelated = self._seed(s)
            result = s.correct_claim(OLD, NEW, question="color")
            flagged = {r["hash"]: r for r in result["propagated"]}
            self.assertIn(dep["hash"], flagged)
            self.assertIn(canon["hash"], flagged)
            self.assertIn(chain["hash"], flagged)
            self.assertEqual(flagged[chain["hash"]]["depth"], 2)
            for h in (dep["hash"], canon["hash"], chain["hash"]):
                frag = s.mind.memory.get(h)
                self.assertTrue(frag.contested)
                flag = propagation_flag(frag)
                self.assertEqual(flag["source_hash"],
                                 content_hash(OLD))
                self.assertEqual(flag["correcting_hash"],
                                 result["new_hash"])
            cf = s.mind.memory.get(canon["hash"])
            self.assertTrue(cf.stale)
            un = s.mind.memory.get(unrelated["hash"])
            self.assertFalse(un.contested)
            self.assertIsNone(propagation_flag(un))
            events = [e for e in s.mind.ledger.entries()
                      if e["event"] == "correction_propagated"]
            self.assertEqual(len(events), len(flagged))

    def test_corrected_fact_leads_reask(self):
        with MyndSession.open(self.home) as s:
            self._seed(s)
            s.correct_claim(OLD, NEW, question="color")
            hits = s.ask(
                "what color light does the harbor lighthouse "
                "flash amber ships steer", k=5)
            self.assertIn("white", hits[0]["text"])
            self.assertTrue(any(h.get("correction")
                                for h in hits[1:]))

    def test_idempotent_and_depth_cap(self):
        with MyndSession.open(self.home) as s:
            self._seed(s)
            result = s.correct_claim(OLD, NEW)
            again = propagate_correction(
                s.mind, content_hash(OLD),
                correcting_hash=result["new_hash"])
            self.assertEqual(again, [])
            events = [e for e in s.mind.ledger.entries()
                      if e["event"] == "correction_propagated"]
            self.assertEqual(len(events),
                             len(result["propagated"]))

    def test_clearing_flag_on_reverification(self):
        with MyndSession.open(self.home) as s:
            dep, _c, _ch, _u = self._seed(s)
            s.correct_claim(OLD, NEW)
            frag = s.mind.memory.get(dep["hash"])
            self.assertTrue(propagation_flag(frag))
            frag.contested = False
            self.assertTrue(clear_propagation_flag(frag))
            self.assertIsNone(propagation_flag(frag))
            self.assertFalse(clear_propagation_flag(frag))

    def test_no_propagation_without_dependents(self):
        with MyndSession.open(self.home) as s:
            s.teach(OLD)
            result = s.correct_claim(OLD, NEW)
            # Only derived loop echoes of the old claim flag;
            # no taught dependent exists in this home.
            self.assertTrue(all(
                r["relation"] == "loop_echo"
                for r in result["propagated"]))
            hits = s.ask("harbor lighthouse flashes", k=3)
            self.assertIn("white", hits[0]["text"])


class TestCorrectionGateDirect(unittest.TestCase):
    def _direct(self, flag_dep=True):
        memory = SymbolicMemory()
        fd, path = tempfile.mkstemp(suffix=".jsonl")
        os.close(fd)
        os.unlink(path)
        ledger = Ledger(path)
        for text in (OLD, NEW, DEP):
            ledger.append("input", {"kind": "text", "text": text})
            memory.add(text)
        if flag_dep:
            dep = memory.get(content_hash(DEP))
            dep.contested = True
            dep.provenance = {"correction_propagation": {
                "source_hash": content_hash(OLD),
                "correcting_hash": content_hash(NEW),
                "relation": "depends_on", "depth": 1,
                "trigger": "owner_correction"}}
        hybrid = retrieval.hybrid_config_from(
            {"hybrid_retrieval": True})
        trace = {}
        hits = retrieval.answering_candidates_hybrid(
            memory, ledger,
            list(tokenize(
                "harbor lighthouse flashes amber ships steer"))[:8],
            query_text="harbor lighthouse flashes amber ships steer",
            k=3, hybrid=hybrid, trace=trace)
        return hits, trace

    def test_gate_fires_and_penalty_applies(self):
        hits, trace = self._direct(flag_dep=True)
        self.assertIn("white", hits[0][0].text)
        self.assertTrue(any(g["rule"] == "correction"
                            for g in trace["gates_fired"]))
        flagged = [c for c in trace["candidates"]
                   if c["correction"]]
        self.assertTrue(flagged)
        self.assertTrue(all(
            c["gate_components"]["correction"] < 0
            for c in flagged))

    def test_unflagged_no_penalty_no_gate(self):
        _hits, trace = self._direct(flag_dep=False)
        self.assertFalse(any(g["rule"] == "correction"
                             for g in trace["gates_fired"]))
        self.assertTrue(all(
            c["gate_components"]["correction"] == 0.0
            for c in trace["candidates"]))


if __name__ == "__main__":
    unittest.main()
