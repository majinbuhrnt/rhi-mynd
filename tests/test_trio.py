import contextlib
import io
import json
import os
import tempfile
import unittest

from rhi_mynd import cli
from rhi_mynd.ledger import Ledger
from rhi_mynd.scheduler import Scheduler
from rhi_mynd.store import Store
from rhi_mynd.trio import (
    FIFTEEN_D_DIMENSIONS,
    build_15d_evidence_map,
    build_rcap_packet,
    dumps_json,
    load_evidence,
)

INPUTS = [
    "quartz lantern flickers beside frozen harbors",
    "velvet compass points toward unmapped orchards",
    "the system holds the pattern and the pattern holds the system",
    "silent abacus counts falling maple seeds",
    "the system holds the pattern and the pattern holds the system",
    "copper kettle hums beneath winter windows",
    "the system holds the pattern and the pattern holds the system",
    "paper crane drifts over midnight reservoirs",
]


def _all_pointers(obj):
    if isinstance(obj, dict):
        if {"seq", "hash", "event"}.issubset(obj.keys()):
            yield obj
        for value in obj.values():
            yield from _all_pointers(value)
    elif isinstance(obj, list):
        for value in obj:
            yield from _all_pointers(value)


def _assert_no_numeric_scores(testcase, obj, path="root"):
    if isinstance(obj, dict):
        for key, value in obj.items():
            if key in {"composite_score", "dimension_scores", "dimension_score", "score"}:
                testcase.assertIsNone(value, f"{path}.{key} must stay null/gated")
            _assert_no_numeric_scores(testcase, value, f"{path}.{key}")
    elif isinstance(obj, list):
        for idx, value in enumerate(obj):
            _assert_no_numeric_scores(testcase, value, f"{path}[{idx}]")


class TestTrioBridge(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.home = os.path.join(self.tmp.name, "home")
        os.makedirs(self.home)
        # Low threshold/token mode makes collapse/rebirth/canon evidence
        # reachable in a small deterministic fixture.
        with open(os.path.join(self.home, "config.json"), "w", encoding="utf-8") as fh:
            json.dump({"threshold": 15.0, "pattern_mode": "token"}, fh)
        store = Store(self.home)
        mind = store.open()
        sched = Scheduler(store, mind)
        for text in INPUTS * 3:
            sched.pulse_input(text)
        sched.run_idle(2)
        sched.close()

    def tearDown(self):
        self.tmp.cleanup()

    def test_packet_builds_and_pointers_reference_real_ledger_entries(self):
        packet = build_rcap_packet(self.home)
        self.assertEqual(packet["packet_type"], "rcap_elicitation_packet")
        self.assertEqual([lens["lens"] for lens in packet["lenses"]],
                         ["IN", "BETWEEN", "DOWN", "THROUGH"])
        self.assertIsNone(packet["reviewer"]["reviewer_name"])
        self.assertEqual(packet["rcap"]["question_mapping"]["status"],
                         "not_mapped_examiner_review_required")
        for lens in packet["lenses"]:
            for slot in lens["slots"]:
                self.assertIsNone(slot["reviewer_response"])
                self.assertIsNone(slot["evidence_sufficient"])
                self.assertEqual(slot["rcap_question_ids"], [])
                self.assertEqual(slot["rcap_construct_ids"], [])
                self.assertEqual(slot["question_mapping_status"],
                                 "not_mapped_examiner_review_required")

        entries = Ledger(os.path.join(self.home, "ledger.jsonl")).entries()
        by_seq = {e["seq"]: e for e in entries}
        pointers = list(_all_pointers(packet))
        self.assertGreater(len(pointers), 0)
        for pointer in pointers:
            entry = by_seq[pointer["seq"]]
            self.assertEqual(pointer["hash"], entry["hash"])
            self.assertEqual(pointer["event"], entry["event"])

        summary = packet["evidence_summary"]
        self.assertEqual(summary["ledger_entries_evidence_count"], len(entries))
        self.assertIn("oct_update", summary["event_counts"])
        self.assertEqual(packet["source"]["ledger_head"]["hash"], entries[-1]["hash"])

    def test_15d_map_all_dimensions_gated_and_honest(self):
        packet = build_rcap_packet(self.home)
        evidence_map = build_15d_evidence_map(packet)
        self.assertIsNone(evidence_map["composite_score"])
        self.assertIsNone(evidence_map["scoring_gate"]["dimension_scores"])
        _assert_no_numeric_scores(self, evidence_map)

        dims = evidence_map["dimensions"]
        self.assertEqual(len(dims), 15)
        self.assertEqual([d["dimension_name"] for d in dims],
                         [name for _, name, _ in FIFTEEN_D_DIMENSIONS])
        by_name = {d["dimension_name"]: d for d in dims}
        self.assertEqual(by_name["OCT Stability"]["evidence_status"], "evidence_found")
        self.assertEqual(by_name["OCT Stability"]["operational_link_status"], "direct_ledger_source")
        self.assertEqual(by_name["Pattern Entropy"]["operational_link_status"], "candidate_operational_link")
        self.assertEqual(by_name["Memory Efficiency"]["evidence_status"], "evidence_found")
        self.assertEqual(by_name["Multimodal Integration"]["evidence_status"], "no_evidence")
        self.assertEqual(by_name["Multimodal Integration"]["evidence_pointers"], [])

        rebirth_count = packet["evidence_groups"]["rebirths"]["evidence_count"]
        expected = "evidence_found" if rebirth_count else "no_evidence"
        self.assertEqual(by_name["Rebirth Rate"]["evidence_status"], expected)
        for dim in dims:
            self.assertIn(dim["evidence_status"], {"evidence_found", "no_evidence"})
            if dim["evidence_status"] == "no_evidence":
                self.assertEqual(dim["evidence_count"], 0)
                self.assertEqual(dim["evidence_pointers"], [])
            else:
                self.assertGreater(dim["evidence_count"], 0)
                self.assertGreater(len(dim["evidence_pointers"]), 0)

    def test_deterministic_output_for_same_store(self):
        first = dumps_json(build_rcap_packet(self.home))
        second = dumps_json(build_rcap_packet(self.home))
        self.assertEqual(first, second)
        packet = build_rcap_packet(self.home)
        self.assertEqual(dumps_json(build_15d_evidence_map(packet)),
                         dumps_json(build_15d_evidence_map(packet)))

    def test_load_evidence_does_not_append_session_event(self):
        before = Ledger(os.path.join(self.home, "ledger.jsonl")).entries()
        evidence = load_evidence(self.home)
        after = Ledger(os.path.join(self.home, "ledger.jsonl")).entries()
        self.assertEqual(len(before), len(after))
        self.assertEqual(evidence["ledger_head"]["hash"], before[-1]["hash"])

    def test_cli_trio_commands(self):
        packet_path = os.path.join(self.tmp.name, "packet.json")
        map_path = os.path.join(self.tmp.name, "map.json")
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = cli.main(["--home", self.home, "trio", "rcap-export",
                             "--out", packet_path])
        self.assertEqual(code, 0)
        self.assertIn("The Sitting packet written", out.getvalue())

        # sitting-export is the current name; rcap-export stays as alias
        alias_path = os.path.join(self.tmp.name, "packet-alias.json")
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = cli.main(["--home", self.home, "trio", "sitting-export",
                             "--out", alias_path])
        self.assertEqual(code, 0)
        self.assertIn("The Sitting packet written", out.getvalue())

        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = cli.main(["--home", self.home, "trio", "15d-map",
                             "--packet", packet_path, "--out", map_path])
        self.assertEqual(code, 0)
        self.assertIn("Composite score: null", out.getvalue())
        with open(map_path, encoding="utf-8") as fh:
            payload = json.load(fh)
        self.assertIsNone(payload["composite_score"])
        self.assertEqual(len(payload["dimensions"]), 15)


if __name__ == "__main__":
    unittest.main()
