# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
"""Active-learning gates (v1.6.2).

Every spec gate gets an adversarial test a label-level check
would accept and the mechanism must reject:

1. Counter integrity: uses/improvements recomputed from the
   ledger equal the stored counts; a hand-edited count fails.
2. Validation gate: a candidate-lane record is never applied
   (denial ledgered); after owner confirmation it applies.
3. Promotion: 5 uses + 2 improvements produce exactly one
   proposal; refusal suppresses re-proposal until revisit;
   approval produces a canon procedure + index line, both
   ledger-verifiable; the demotion path fires on failure rate.
4. Impasse flow: no method -> sanitized search -> proposal ->
   owner confirm -> application -> method recorded; decline
   path -> alternative proposed, or receipted abstention
   naming sources checked; resume keeps exclusions and does
   not re-check sources.
5. Sanitization: seeded private strings never appear in the
   query handed to the search function.
6. Completion check: a gap is never reported complete and
   the check is ledgered.
7. Persistence: save/load round-trip preserves method state;
   counters verify; a tampered snapshot cache is refused.
"""

import json
import os
import tempfile
import unittest

from rhi_mynd.ledger import Ledger
from rhi_mynd.methods import (
    DEMOTION_MIN_APPLICATIONS,
    PROMOTION_IMPROVEMENTS,
    PROMOTION_USES,
    MethodError,
    MethodStore,
    build_sanitized_query,
    make_problem_key,
)
from rhi_mynd.mynd import RhiMynd

KEY = make_problem_key("no_operator", "factoid")
PROBLEM = "no operator answers factoid questions about tides"


def _candidate(solution, source="catalog", qualified=True):
    return {
        "solution": solution,
        "usage": ["look up the tide table", "read the height"],
        "limits": {"license": "public domain", "cost": "free",
                   "rate": "1/s", "applicability": "coastal factoids"},
        "rationale": f"{solution} fits the stuck point",
        "source": source,
        "qualified": qualified,
    }


class MethodStoreTestBase(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.ledger_path = os.path.join(self._tmp.name, "ledger.jsonl")
        self.ledger = Ledger(self.ledger_path)
        self.store = MethodStore(self.ledger)

    def events(self, name=None):
        entries = self.ledger.entries()
        if name is None:
            return entries
        return [e for e in entries if e["event"] == name]

    def validated_method(self, solution="use the tide table"):
        record = self.store.add_candidate(
            KEY, PROBLEM, solution,
            usage=["look up the tide table", "read the height"],
            limits={"license": "public domain", "cost": "free"},
            rationale="direct fit", source="catalog")
        self.store.confirm_candidate(record.method_id)
        return self.store.get(record.method_id)

    def drive_to_promotion_bar(self, record):
        for _ in range(PROMOTION_USES):
            self.store.apply_method(record.method_id, success=True)
        for i in range(PROMOTION_IMPROVEMENTS):
            self.store.record_improvement(
                record.method_id, f"before-{i}", f"after-{i}")
        return self.store.get(record.method_id)


class CounterIntegrityTest(MethodStoreTestBase):
    def test_recomputed_counters_equal_stored(self):
        record = self.validated_method()
        for _ in range(3):
            self.store.apply_method(record.method_id, success=True)
        self.store.apply_method(record.method_id, success=False)
        self.store.record_improvement(record.method_id, "v1", "v2")
        stored = self.store.get(record.method_id)
        self.assertEqual((stored.uses, stored.failures,
                          stored.improvements), (3, 1, 1))
        self.assertEqual(self.store.verify_counters(), [])
        # Independent recomputation from the ledger file.
        fresh = MethodStore(Ledger(self.ledger_path))
        recomputed = fresh.get(record.method_id)
        self.assertEqual(recomputed.uses, stored.uses)
        self.assertEqual(recomputed.improvements, stored.improvements)
        self.assertEqual(recomputed.failures, stored.failures)
        self.assertEqual(recomputed.validated_by, stored.validated_by)
        self.assertEqual(recomputed.last_used_seq, stored.last_used_seq)
        self.assertEqual(recomputed.last_improved_seq,
                         stored.last_improved_seq)

    def test_hand_edited_count_fails_verification(self):
        record = self.validated_method()
        self.store.apply_method(record.method_id, success=True)
        self.assertEqual(self.store.verify_counters(), [])
        # Adversarial: inflate the stored count in memory.
        self.store.records[record.method_id].uses = 99
        mismatches = self.store.verify_counters()
        self.assertTrue(mismatches, "hand-edited count passed")
        uses_mismatch = [m for m in mismatches
                         if m["field"] == "uses"]
        self.assertEqual(len(uses_mismatch), 1)
        self.assertEqual(uses_mismatch[0]["stored"], 99)
        self.assertEqual(uses_mismatch[0]["recomputed"], 1)

    def test_improvement_requires_distinct_before_after(self):
        record = self.validated_method()
        with self.assertRaises(MethodError):
            self.store.record_improvement(record.method_id, "same", "same")
        with self.assertRaises(MethodError):
            self.store.record_improvement(record.method_id, "", "after")
        self.assertEqual(self.store.get(record.method_id).improvements, 0)
        self.assertEqual(self.events("method_improvement"), [])


class ValidationGateTest(MethodStoreTestBase):
    def test_string_shaped_candidate_normalized_not_crashed(self):
        # Shipped-binary receipt 2026-12-08: natural CLI input
        # with usage/limits as plain strings crashed add_candidate
        # with a ValueError traceback (and a usage string would
        # have char-split). Strings must normalize, never crash.
        record = self.store.add_candidate(
            KEY, PROBLEM, "string shaped candidate",
            usage="one step as a plain string",
            limits="only for ledger-backed facts", source="web")
        self.assertEqual(record.usage,
                         ["one step as a plain string"])
        self.assertEqual(record.limits,
                         {"note": "only for ledger-backed facts"})
        self.assertEqual(record.status, "candidate")

    def test_malformed_candidate_shapes_refused_cleanly(self):
        with self.assertRaises(MethodError):
            self.store.add_candidate(
                KEY, PROBLEM, "bad usage shape", usage=42)
        with self.assertRaises(MethodError):
            self.store.add_candidate(
                KEY, PROBLEM, "bad limits shape", limits=42)
        self.assertEqual(self.events("method_candidate"), [])

    def test_candidate_apply_denied_and_ledgered(self):
        record = self.store.add_candidate(
            KEY, PROBLEM, "unvalidated shortcut",
            usage=["do the shortcut"], source="web")
        result = self.store.apply_method(record.method_id)
        self.assertFalse(result["ok"])
        self.assertEqual(result["reason"],
                         "candidate_lane_no_owner_validation")
        denials = self.events("method_apply_denied")
        self.assertEqual(len(denials), 1)
        self.assertEqual(denials[0]["data"]["method_id"],
                         record.method_id)
        stored = self.store.get(record.method_id)
        self.assertEqual(stored.uses, 0)
        self.assertEqual(stored.status, "candidate")
        self.assertEqual(self.events("method_use"), [])

    def test_apply_succeeds_after_owner_confirmation(self):
        record = self.store.add_candidate(
            KEY, PROBLEM, "owner-approved route",
            usage=["follow the route"], source="web")
        confirm = self.store.confirm_candidate(record.method_id)
        self.assertTrue(confirm["ok"])
        validated = self.store.get(record.method_id)
        self.assertEqual(validated.status, "validated")
        self.assertEqual(validated.validated_by, confirm["validated_by"])
        # validated_by names the actual ledger event.
        entry = self.ledger.entries()[confirm["validated_by"]]
        self.assertEqual(entry["event"], "method_validated")
        result = self.store.apply_method(record.method_id)
        self.assertTrue(result["ok"])
        self.assertEqual(result["uses"], 1)

    def test_impasse_never_auto_applies_candidate(self):
        self.store.add_candidate(
            KEY, PROBLEM, "tempting candidate",
            usage=["apply silently"], source="web")
        result = self.store.handle_impasse(KEY, PROBLEM)
        self.assertNotEqual(result["kind"], "applied")
        self.assertEqual(self.events("method_use"), [])


class PromotionTest(MethodStoreTestBase):
    def test_exactly_one_proposal_at_bar(self):
        record = self.validated_method()
        # Below the bar: no proposal.
        for _ in range(PROMOTION_USES - 1):
            self.store.apply_method(record.method_id, success=True)
        self.store.record_improvement(record.method_id, "b0", "a0")
        self.store.record_improvement(record.method_id, "b1", "a1")
        self.assertEqual(
            [e for e in self.events("method_proposal")
             if e["data"]["kind"] == "promotion"], [])
        # Crossing the bar: exactly one proposal.
        self.store.apply_method(record.method_id, success=True)
        proposals = [e for e in self.events("method_proposal")
                     if e["data"]["kind"] == "promotion"]
        self.assertEqual(len(proposals), 1)
        self.assertEqual(proposals[0]["data"]["threshold_basis"],
                         "adopted_not_derived")
        # Further uses/improvements do not re-propose.
        self.store.apply_method(record.method_id, success=True)
        self.store.record_improvement(record.method_id, "b2", "a2")
        proposals = [e for e in self.events("method_proposal")
                     if e["data"]["kind"] == "promotion"]
        self.assertEqual(len(proposals), 1)

    def test_refusal_suppresses_until_revisit(self):
        record = self.drive_to_promotion_bar(self.validated_method())
        self.assertEqual(record.proposal_state, "proposed")
        self.store.answer_promotion(record.method_id, "refused")
        self.assertEqual(
            self.store.get(record.method_id).proposal_state, "refused")
        # More traffic does not re-propose after refusal.
        for _ in range(3):
            self.store.apply_method(record.method_id, success=True)
        self.store.record_improvement(record.method_id, "b9", "a9")
        proposals = [e for e in self.events("method_proposal")
                     if e["data"]["kind"] == "promotion"]
        self.assertEqual(len(proposals), 1)
        # Owner-raised revisit re-proposes exactly once more.
        revisit = self.store.raise_revisit(record.method_id)
        self.assertIn("promotion_proposal", revisit)
        proposals = [e for e in self.events("method_proposal")
                     if e["data"]["kind"] == "promotion"]
        self.assertEqual(len(proposals), 2)
        answers = self.events("method_proposal_answer")
        self.assertEqual(answers[0]["data"]["answer"], "refused")

    def test_approval_produces_canon_procedure_and_index_line(self):
        record = self.drive_to_promotion_bar(self.validated_method())
        result = self.store.answer_promotion(
            record.method_id, "approved", canon_name="tide_lookup")
        self.assertEqual(result["canon_name"], "tide_lookup")
        self.assertEqual(result["canon_version"], 1)
        promoted = self.store.get(record.method_id)
        self.assertEqual(promoted.status, "canon")
        self.assertEqual(promoted.canon_seq, result["promoted_seq"])
        # Index line replaces the record: name + version + seq.
        self.assertIn("tide_lookup v1", promoted.index_line)
        self.assertIn(f"ledger seq {result['promoted_seq']}",
                      promoted.index_line)
        self.assertIn(record.method_id, promoted.index_line)
        # Canon procedure is ledger-verifiable: recompute fresh.
        fresh = MethodStore(Ledger(self.ledger_path))
        fresh_record = fresh.get(record.method_id)
        self.assertEqual(fresh_record.status, "canon")
        self.assertEqual(fresh_record.index_line, promoted.index_line)
        procedure = fresh.canon_procedures["tide_lookup"]
        self.assertTrue(procedure["active"])
        self.assertEqual(procedure["promoted_seq"],
                         result["promoted_seq"])
        # Canon procedure is invocable by problem key.
        applied = fresh.handle_impasse(KEY, PROBLEM)
        self.assertEqual(applied["kind"], "applied")
        self.assertEqual(applied["method_id"], record.method_id)
        ok, bad = self.ledger.verify()
        self.assertTrue(ok, f"ledger verify failed at {bad}")

    def test_demotion_path_on_failure_rate(self):
        record = self.drive_to_promotion_bar(self.validated_method())
        self.store.answer_promotion(record.method_id, "approved")
        promoted = self.store.get(record.method_id)
        self.assertEqual(promoted.status, "canon")
        # Fail enough applications to cross the declared bar.
        result = None
        for _ in range(DEMOTION_MIN_APPLICATIONS + 2):
            result = self.store.apply_method(
                record.method_id, success=False)
            if result.get("demotion_proposal"):
                break
        self.assertIsNotNone(result.get("demotion_proposal"),
                             "demotion never proposed")
        proposals = [e for e in self.events("method_proposal")
                     if e["data"]["kind"] == "demotion"]
        self.assertEqual(len(proposals), 1)
        self.assertGreaterEqual(proposals[0]["data"]["failure_rate"], 0.5)
        # Refusal suppresses re-proposal.
        self.store.answer_demotion(record.method_id, "refused")
        self.store.apply_method(record.method_id, success=False)
        proposals = [e for e in self.events("method_proposal")
                     if e["data"]["kind"] == "demotion"]
        self.assertEqual(len(proposals), 1)
        # Revisit re-proposes; approval demotes with history intact.
        self.store.raise_revisit(record.method_id)
        proposals = [e for e in self.events("method_proposal")
                     if e["data"]["kind"] == "demotion"]
        self.assertEqual(len(proposals), 2)
        before = self.store.get(record.method_id)
        uses_before, failures_before = before.uses, before.failures
        improvements_before = before.improvements
        demoted_result = self.store.answer_demotion(
            record.method_id, "approved")
        demoted = self.store.get(record.method_id)
        self.assertEqual(demoted.status, "demoted")
        self.assertEqual(demoted.demotions, 1)
        self.assertEqual(demoted.uses, uses_before)
        self.assertEqual(demoted.failures, failures_before)
        self.assertEqual(demoted.improvements, improvements_before)
        self.assertIsNotNone(demoted.validated_by)
        self.assertFalse(
            self.store.canon_procedures[demoted.canon_name]["active"])
        # Still applicable as a validated method; no instant
        # re-promotion without a revisit.
        applied = self.store.apply_method(record.method_id,
                                          success=True)
        self.assertTrue(applied["ok"])
        self.assertNotIn("promotion_proposal", applied)
        self.assertEqual(len(self.events("method_demoted")), 1)
        self.assertEqual(demoted_result["status"], "demoted")


class ImpasseFlowTest(MethodStoreTestBase):
    def test_full_flow_search_propose_confirm_apply(self):
        seen_queries = []

        def search_fn(query):
            seen_queries.append(query)
            return {"candidates": [_candidate("use the tide table")],
                    "sources_checked": ["catalog", "web"]}

        result = self.store.handle_impasse(KEY, PROBLEM,
                                           search_fn=search_fn)
        self.assertEqual(result["kind"], "proposal")
        self.assertEqual(result["sources_checked"],
                         ["method_memory", "catalog", "web"])
        self.assertTrue(result["rationale"])
        self.assertEqual(result["limits"]["license"], "public domain")
        method_id = result["method_id"]
        # Not yet applicable: confirmation is required first.
        denied = self.store.apply_method(method_id)
        self.assertFalse(denied["ok"])
        # Owner confirms, then application records the method.
        self.store.confirm_candidate(method_id)
        applied = self.store.apply_method(method_id, success=True)
        self.assertTrue(applied["ok"])
        record = self.store.get(method_id)
        self.assertEqual(record.status, "validated")
        self.assertEqual(record.uses, 1)
        self.assertIsNotNone(record.validated_by)
        flow = self.store.flows[KEY]
        self.assertEqual(flow["status"], "resolved")
        # Next impasse applies the recorded method directly.
        again = self.store.handle_impasse(KEY, PROBLEM,
                                          search_fn=search_fn)
        self.assertEqual(again["kind"], "applied")
        self.assertEqual(len(seen_queries), 1,
                         "search re-ran despite a validated method")

    def test_decline_proposes_alternative(self):
        def search_fn(query):
            return [_candidate("first route", source="web"),
                    _candidate("second route", source="catalog")]

        result = self.store.handle_impasse(KEY, PROBLEM,
                                           search_fn=search_fn)
        self.assertEqual(result["kind"], "proposal")
        self.assertEqual(result["solution"], "first route")
        declined = self.store.decline_candidate(
            result["method_id"], reason="license unclear")
        self.assertEqual(declined["kind"], "proposal")
        self.assertEqual(declined["solution"], "second route")
        self.assertIn(result["method_id"], declined["excluded_ids"])
        proposals = [e for e in self.events("method_proposal")
                     if e["data"]["kind"] == "candidate_use"]
        self.assertEqual(len(proposals), 2)

    def test_decline_all_abstains_with_receipts(self):
        def search_fn(query):
            return {"candidates": [_candidate("only route")],
                    "sources_checked": ["catalog", "web"]}

        result = self.store.handle_impasse(KEY, PROBLEM,
                                           search_fn=search_fn)
        declined = self.store.decline_candidate(result["method_id"])
        self.assertEqual(declined["kind"], "abstention")
        self.assertEqual(declined["sources_checked"],
                         ["method_memory", "catalog", "web"])
        self.assertEqual(declined["stuck_point"], KEY)
        abstentions = self.events("method_search_abstained")
        self.assertEqual(len(abstentions), 1)
        self.assertEqual(abstentions[0]["data"]["sources_checked"],
                         ["method_memory", "catalog", "web"])
        self.assertEqual(self.events("method_use"), [])

    def test_no_qualified_candidate_abstains(self):
        def search_fn(query):
            return [_candidate("unqualified route", qualified=False)]

        result = self.store.handle_impasse(KEY, PROBLEM,
                                           search_fn=search_fn)
        self.assertEqual(result["kind"], "abstention")
        self.assertIn("method_memory", result["sources_checked"])

    def test_resume_keeps_exclusions_and_sources(self):
        calls = []

        def search_fn(query):
            calls.append(query)
            return {"candidates": [_candidate("route one"),
                                   _candidate("route two")],
                    "sources_checked": ["catalog"]}

        first = self.store.handle_impasse(KEY, PROBLEM,
                                          search_fn=search_fn)
        self.assertEqual(first["solution"], "route one")
        second = self.store.decline_candidate(first["method_id"])
        self.assertEqual(second["solution"], "route two")
        # Reopen the store from the ledger mid-flow (restart).
        reopened = MethodStore(Ledger(self.ledger_path))
        flow = reopened.flows[KEY]
        self.assertEqual(flow["excluded_ids"], [first["method_id"]])
        self.assertEqual(flow["sources_checked"],
                         ["method_memory", "catalog"])
        self.assertEqual(flow["current_candidate_id"],
                         second["method_id"])
        # Resume re-presents the pending proposal without
        # re-searching or re-checking sources.
        def forbidden_search(query):
            raise AssertionError("search re-ran on resume")

        resumed = reopened.handle_impasse(
            KEY, PROBLEM, search_fn=forbidden_search)
        self.assertEqual(resumed["kind"], "proposal")
        self.assertTrue(resumed["resumed"])
        self.assertEqual(resumed["method_id"], second["method_id"])
        self.assertEqual(resumed["sources_checked"],
                         ["method_memory", "catalog"])
        self.assertEqual(len(calls), 1)
        # Declining after resume abstains; route one stays out.
        final = reopened.decline_candidate(second["method_id"])
        self.assertEqual(final["kind"], "abstention")
        self.assertEqual(sorted(final["excluded_ids"]),
                         sorted([first["method_id"],
                                 second["method_id"]]))


class SanitizationTest(MethodStoreTestBase):
    PRIVATE = ["/home/bryan/secret-notes.txt", "bryan@example.com",
               "BryanSecretName", "hunter2token"]

    def test_seeded_private_strings_never_reach_search(self):
        problem = (
            "factoid lookup failed for BryanSecretName; file "
            "/home/bryan/secret-notes.txt and mail "
            "bryan@example.com with token=hunter2token and "
            "C:\\Users\\bryan\\private.txt plus hash "
            "0123456789abcdef0123456789abcdef and code "
            "internal_42 while answering tide questions")
        seen = []

        def search_fn(query):
            seen.append(query)
            return [_candidate("public route")]

        result = self.store.handle_impasse(
            KEY, problem, search_fn=search_fn,
            private_strings=self.PRIVATE)
        self.assertEqual(result["kind"], "proposal")
        self.assertEqual(len(seen), 1)
        query = seen[0]
        lowered = query.lower()
        for private in self.PRIVATE:
            self.assertNotIn(private.lower(), lowered,
                             f"private string leaked: {private}")
        self.assertNotIn("/home/", lowered)
        self.assertNotIn("@", query)
        self.assertNotIn("0123456789abcdef", lowered)
        self.assertNotIn("internal_42", lowered)
        self.assertIn("tide", lowered)

    def test_sanitizer_strips_paths_emails_and_codes(self):
        query = build_sanitized_query(
            "see ~/notes/day.txt and https://internal.example/x "
            "seq=1234 for the capital question",
            private_strings=["internal.example"])
        self.assertNotIn("notes", query)
        self.assertNotIn("internal", query)
        self.assertNotIn("seq", query.lower())
        self.assertIn("capital question", query)


class CompletionCheckTest(MethodStoreTestBase):
    def test_gap_never_reports_complete(self):
        result = self.store.check_completion(
            ["module", "tests", "register", "changelog"],
            ["module", "tests"], scope_id="v1.6.2")
        self.assertFalse(result["complete"])
        self.assertEqual(result["missing"], ["register", "changelog"])
        checks = self.events("completion_check")
        self.assertEqual(len(checks), 1)
        self.assertFalse(checks[0]["data"]["complete"])
        self.assertEqual(checks[0]["data"]["missing"],
                         ["register", "changelog"])

    def test_full_match_completes(self):
        result = self.store.check_completion(
            ["module", "tests"], ["tests", "module", "extra"])
        self.assertTrue(result["complete"])
        self.assertEqual(result["missing"], [])
        self.assertEqual(result["extra"], ["extra"])
        self.assertTrue(self.events("completion_check")[0]
                        ["data"]["complete"])


class PersistenceTest(unittest.TestCase):
    def test_save_load_round_trip_preserves_methods(self):
        with tempfile.TemporaryDirectory() as td:
            ledger_path = os.path.join(td, "ledger.jsonl")
            save_path = os.path.join(td, "savepoint.json")
            mind = RhiMynd(ledger_path)
            mind.ingest("patterns repeat in nature and in ledgers")
            record = mind.methods.add_candidate(
                KEY, PROBLEM, "use the tide table",
                usage=["look up the tide table"],
                limits={"license": "public domain"},
                rationale="direct fit", source="catalog")
            mind.methods.confirm_candidate(record.method_id)
            mind.methods.apply_method(record.method_id, success=True)
            mind.methods.record_improvement(
                record.method_id, "before", "after")
            proposal = mind.methods.handle_impasse(
                make_problem_key("tie", "quantity"),
                "tie between two quantity routes",
                search_fn=lambda q: [_candidate("route via catalog")])
            self.assertEqual(proposal["kind"], "proposal")
            status_before = mind.status()["methods"]
            mind.save_point(save_path)

            loaded = RhiMynd.load(save_path, ledger_path)
            restored = loaded.methods.get(record.method_id)
            self.assertIsNotNone(restored)
            self.assertEqual(restored.status, "validated")
            self.assertEqual(restored.uses, 1)
            self.assertEqual(restored.improvements, 1)
            self.assertIsNotNone(restored.validated_by)
            self.assertEqual(loaded.methods.verify_counters(), [])
            self.assertEqual(loaded.status()["methods"]["counts"],
                             status_before["counts"])
            # Open search survives the restart with its proposal.
            resumed = loaded.methods.handle_impasse(
                make_problem_key("tie", "quantity"),
                "tie between two quantity routes",
                search_fn=lambda q: (_ for _ in ()).throw(
                    AssertionError("search re-ran after load")))
            self.assertEqual(resumed["kind"], "proposal")
            self.assertTrue(resumed["resumed"])
            self.assertEqual(resumed["method_id"],
                             proposal["method_id"])
            ok, bad = loaded.ledger.verify()
            self.assertTrue(ok, f"ledger verify failed at {bad}")

    def test_tampered_snapshot_cache_refused_on_load(self):
        with tempfile.TemporaryDirectory() as td:
            ledger_path = os.path.join(td, "ledger.jsonl")
            save_path = os.path.join(td, "savepoint.json")
            mind = RhiMynd(ledger_path)
            record = mind.methods.add_candidate(
                KEY, PROBLEM, "use the tide table",
                usage=["look up the tide table"], source="catalog")
            mind.methods.confirm_candidate(record.method_id)
            mind.methods.apply_method(record.method_id, success=True)
            mind.save_point(save_path)
            # Hand-edit the cached count and repair the checksum
            # the way a tamperer with the algorithm could; the
            # ledger recomputation must still refuse it.
            with open(save_path, encoding="utf-8") as fh:
                snapshot = json.load(fh)
            snapshot["methods"]["records"][0]["uses"] = 500
            from rhi_mynd.mynd import _snapshot_checksum
            snapshot["checksum"] = _snapshot_checksum(snapshot)
            with open(save_path, "w", encoding="utf-8") as fh:
                json.dump(snapshot, fh, sort_keys=True)
            with self.assertRaises(ValueError):
                RhiMynd.load(save_path, ledger_path)


class CliMethodTest(unittest.TestCase):
    def test_method_cli_round_trip(self):
        from rhi_mynd.cli import main as cli_main

        with tempfile.TemporaryDirectory() as td:
            home = os.path.join(td, "home")
            candidate_file = os.path.join(td, "candidate.json")
            with open(candidate_file, "w", encoding="utf-8") as fh:
                json.dump(_candidate("use the tide table"), fh)
            self.assertEqual(cli_main(
                ["--home", home, "method", "propose", KEY, PROBLEM,
                 "--candidate-json", candidate_file]), 0)
            # Find the candidate id from the ledger-backed list.
            self.assertEqual(cli_main(
                ["--home", home, "method", "list"]), 0)
            from rhi_mynd.store import Store
            store = Store(home)
            mind = store.open()
            records = mind.methods.list_records()
            self.assertEqual(len(records), 1)
            method_id = records[0].method_id
            store.release_lock()
            # Use before confirm: denied (exit 1).
            self.assertEqual(cli_main(
                ["--home", home, "method", "use", method_id]), 1)
            self.assertEqual(cli_main(
                ["--home", home, "method", "confirm", method_id]), 0)
            self.assertEqual(cli_main(
                ["--home", home, "method", "use", method_id]), 0)
            self.assertEqual(cli_main(
                ["--home", home, "method", "check-completion",
                 "--scope", "a,b", "--deliverable", "a"]), 1)
            self.assertEqual(cli_main(
                ["--home", home, "method", "check-completion",
                 "--scope", "a,b", "--deliverable", "a,b"]), 0)

    def test_method_cli_string_candidate_no_traceback(self):
        # Shipped-binary receipt 2026-12-08 regression: the CLI
        # crashed with a ValueError traceback on a candidate
        # whose usage/limits were plain strings.
        from rhi_mynd.cli import main as cli_main

        with tempfile.TemporaryDirectory() as td:
            home = os.path.join(td, "home")
            candidate_file = os.path.join(td, "candidate.json")
            with open(candidate_file, "w", encoding="utf-8") as fh:
                json.dump({
                    "solution": "string shaped candidate",
                    "usage": "one step as a plain string",
                    "limits": "only for ledger-backed facts",
                    "rationale": "receipt regression",
                    "source": "test"}, fh)
            self.assertEqual(cli_main(
                ["--home", home, "method", "propose", KEY, PROBLEM,
                 "--candidate-json", candidate_file]), 0)
            from rhi_mynd.store import Store
            store = Store(home)
            mind = store.open()
            records = mind.methods.list_records()
            store.release_lock()
            self.assertEqual(len(records), 1)
            self.assertEqual(records[0].usage,
                             ["one step as a plain string"])
            self.assertEqual(records[0].limits,
                             {"note": "only for ledger-backed facts"})


if __name__ == "__main__":
    unittest.main()
