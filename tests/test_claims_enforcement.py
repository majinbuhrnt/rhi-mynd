# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
"""Claims-versus-enforcement index (v1.5.4 release gate).

The Dec 4 Claude review's organizing finding: guarantees were
stated at label level and checked by token presence, not
mechanism. This suite is the index that keeps the fix honest:
every stated guarantee in SOUL.md / the face docstring / module
docstrings maps to an adversarial test that a label-level check
would accept and the mechanism must reject. If a mapped test is
renamed or deleted, this index fails — a guarantee without its
adversarial test is a label again.

Suites: test_claims_enforcement_security (face, ledger,
triggers, commitments registry, pruning invariant),
test_claims_enforcement_shape (shape-gate roles, news,
guarantee, corroboration chains, no-budget),
test_v154_field_fixes (classifier, capabilities gating, goal
hygiene), test_v154_catalog_fixes (incumbent binding,
definition summary).
"""

import importlib
import os
import unittest

# guarantee -> (suite module, test method name)
GUARANTEES = {
    # Face: only the owner convenes a write (CSRF / rebinding).
    "face_host_allowlist": (
        "tests.test_claims_enforcement_security",
        "test_evil_host_get_rejected"),
    "face_csrf_origin_and_content_type": (
        "tests.test_claims_enforcement_security",
        "test_csrf_text_plain_evil_origin_rejected"),
    "face_token_on_loopback_mutations": (
        "tests.test_claims_enforcement_security",
        "test_post_json_no_token_loopback_401"),
    "face_query_token_never_authorizes_api": (
        "tests.test_claims_enforcement_security",
        "test_query_token_api_auth_rejected"),
    "face_lan_token_url_reachable_host": (
        "tests.test_face",
        "test_lan_urls_use_lan_host_not_loopback"),
    "face_citation_scheme_allowlist": (
        "tests.test_claims_enforcement_security",
        "test_safe_source"),
    # Commitments: "enforced by code" means a tested hook.
    "commitment_enforcement_registry": (
        "tests.test_claims_enforcement_security",
        "test_validate_rejects_unknown_and_mentions"),
    "registry_hooks_exist": (
        "tests.test_claims_enforcement_security",
        "test_every_registry_hook_exists"),
    "soul_hand_edits_ledgered_at_load": (
        "tests.test_claims_enforcement_security",
        "test_hand_edit_detected_and_ledgered_at_load"),
    # Custody fixes (Chaum convening scoring 2026-12-08):
    # refusals are ledgered, demotions persist.
    "face_denials_ledgered": (
        "tests.test_claims_enforcement_security",
        "test_nine_denied_payloads_each_ledgered_once"),
    "mcp_preinit_denials_ledgered": (
        "tests.test_claims_enforcement_security",
        "test_preinit_and_protocol_denials_ledgered"),
    "soul_demotion_persisted": (
        "tests.test_claims_enforcement_security",
        "test_demoted_fake_enforcement_persisted_single_entry"),
    "capabilities_count_only_verified": (
        "tests.test_v154_field_fixes",
        "test_unverified_commitment_not_counted"),
    "capabilities_lines_state_gated": (
        "tests.test_v154_field_fixes",
        "test_disabled_commitment_removes_its_line"),
    # Ledger: truncation is detectable, appends fail closed.
    "ledger_truncation_detected": (
        "tests.test_claims_enforcement_security",
        "test_emptied_ledger_fails_and_refuses_append"),
    "ledger_deletion_detected": (
        "tests.test_claims_enforcement_security",
        "test_deleted_ledger_fails_and_refuses_append"),
    # Triggers: a reference is not an authorization.
    "trigger_fake_seq_denied": (
        "tests.test_claims_enforcement_security",
        "test_fake_seq_denied"),
    "trigger_wrong_kind_denied": (
        "tests.test_claims_enforcement_security",
        "test_wrong_kind_seq_denied"),
    "trigger_replay_denied": (
        "tests.test_claims_enforcement_security",
        "test_replayed_binding_trigger_denied"),
    # Pruning invariant (DREAMS sieve adoption).
    "pruning_preserves_surviving_evidence": (
        "tests.test_claims_enforcement_security",
        "test_pruning_never_removes_surviving_claim_evidence"),
    # Shape gate: roles, not presence.
    "shape_person_role_not_presence": (
        "tests.test_claims_enforcement_shape",
        "test_person_wrong_role"),
    "shape_quantity_attribute_bound": (
        "tests.test_claims_enforcement_shape",
        "test_quantity_wrong_role"),
    "shape_date_event_bound": (
        "tests.test_claims_enforcement_shape",
        "test_date_wrong_role"),
    "shape_place_role_bound": (
        "tests.test_claims_enforcement_shape",
        "test_place_wrong_role"),
    "shape_correct_answers_not_rejected": (
        "tests.test_claims_enforcement_shape",
        "test_quantity_correct_answers"),
    # Routing: news unlocks without revoking the guarantee;
    # domains match whole; entities survive derivation.
    "news_false_negatives_unlock": (
        "tests.test_claims_enforcement_shape",
        "test_false_negatives_unlock_news"),
    "news_false_positives_keep_guarantee": (
        "tests.test_claims_enforcement_shape",
        "test_false_positives_keep_guarantee"),
    "domain_full_subset_only": (
        "tests.test_claims_enforcement_shape",
        "test_domain_single_token_no_fire"),
    "search_terms_preserve_entities": (
        "tests.test_claims_enforcement_shape",
        "test_search_query_preserves_entities"),
    "guaranteed_slot_first_and_exempt": (
        "tests.test_claims_enforcement_shape",
        "test_guaranteed_exempt_from_ask_cap"),
    # Corroboration: one source chain is not two sources.
    "corroboration_source_chain": (
        "tests.test_claims_enforcement_shape",
        "test_encyclopedia_plus_cited_source_is_one_chain"),
    # No fetch budget (B's ruling): interactive never denied.
    "no_daily_budget_denials": (
        "tests.test_claims_enforcement_shape",
        "test_heavy_session_no_budget_day_denials"),
    "background_backoff_never_blocks_others": (
        "tests.test_claims_enforcement_shape",
        "test_backoff_delays_grow_and_skip"),
    # Field fixes: conversation is not research; goals dedupe.
    "conversational_never_queues_goals": (
        "tests.test_v154_field_fixes",
        "test_conversational_questions_queue_zero_goals"),
    "goal_backlog_dedupes_on_load": (
        "tests.test_v154_field_fixes",
        "test_backlog_migration_dedupes_and_ledgers"),
    "incumbent_binds_person_office_current": (
        "tests.test_v154_catalog_fixes",
        "test_president_question_binds_incumbent"),
    "definition_leads_with_summary": (
        "tests.test_v154_catalog_fixes",
        "test_definition_question_leads_with_summary"),
    "register_bundled_for_frozen_app": (
        "tests.test_v154_field_fixes",
        "test_loader_finds_bundled"),
    "consciousness_reply_grounded": (
        "tests.test_v154_field_fixes",
        "test_consciousness_grounded_mechanism_reply"),
    # Presence I (v1.6.0): memory depth with receipts.
    "memory_traces_to_ledger": (
        "tests.test_v160_presence",
        "test_digest_recomputes_from_ledger"),
    "cross_session_recall_provenance": (
        "tests.test_v160_presence",
        "test_cross_session_recall_with_provenance"),
    "error_memory_on_reask": (
        "tests.test_v160_presence",
        "test_error_memory_surfaces_on_reask"),
    "thread_ambiguity_asks_never_guesses": (
        "tests.test_v160_presence",
        "test_ambiguous_followup_asks_never_guesses"),
    "voicing_fail_closed": (
        "tests.test_v160_presence",
        "test_voicing_rejects_hallucination_and_ledgers"),
    "epistemic_verbs_bound_to_tiers": (
        "tests.test_v160_presence",
        "test_epistemic_lint_binds_verbs_to_tiers"),
    # Active learning (v1.6.2): method records are mechanical,
    # not discipline-by-instruction.
    "method_counter_integrity": (
        "tests.test_methods_active_learning",
        "test_hand_edited_count_fails_verification"),
    "method_validation_gate": (
        "tests.test_methods_active_learning",
        "test_candidate_apply_denied_and_ledgered"),
    "method_promotion_exactly_once": (
        "tests.test_methods_active_learning",
        "test_exactly_one_proposal_at_bar"),
    "method_refusal_suppresses_reproposal": (
        "tests.test_methods_active_learning",
        "test_refusal_suppresses_until_revisit"),
    "method_canon_index_line": (
        "tests.test_methods_active_learning",
        "test_approval_produces_canon_procedure_and_index_line"),
    "method_demotion_on_failure_rate": (
        "tests.test_methods_active_learning",
        "test_demotion_path_on_failure_rate"),
    "impasse_search_sanitized": (
        "tests.test_methods_active_learning",
        "test_seeded_private_strings_never_reach_search"),
    "impasse_resume_keeps_exclusions": (
        "tests.test_methods_active_learning",
        "test_resume_keeps_exclusions_and_sources"),
    "impasse_abstention_receipted": (
        "tests.test_methods_active_learning",
        "test_decline_all_abstains_with_receipts"),
    "completion_check_never_complete_with_gaps": (
        "tests.test_methods_active_learning",
        "test_gap_never_reports_complete"),
}

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _suite_test_names(module_name: str) -> set:
    module = importlib.import_module(module_name)
    names = set()
    for obj in vars(module).values():
        if isinstance(obj, type) and issubclass(
                obj, unittest.TestCase):
            for attr in dir(obj):
                if attr.startswith("test_"):
                    names.add(attr)
    return names


class ClaimsEnforcementIndexTest(unittest.TestCase):
    def test_every_guarantee_has_its_adversarial_test(self):
        missing = []
        for guarantee, (module_name, test_name) in \
                GUARANTEES.items():
            if test_name not in _suite_test_names(module_name):
                missing.append(
                    f"{guarantee}: {module_name}.{test_name}")
        self.assertEqual([], missing)

    def test_soul_guarantee_texts_are_stated(self):
        with open(os.path.join(ROOT, "docs", "SOUL.md"),
                  encoding="utf-8") as fh:
            soul = fh.read()
        # Pruning invariant is a stated guarantee.
        self.assertIn("never remove", soul)
        self.assertIn("ledger evidence", soul)
        # The "own initiative" overclaim is gone.
        self.assertNotIn("on its\nown initiative", soul)
        self.assertNotIn("learning from the world on its",
                         soul)
        # Load-time edit detection is stated (ledger
        # completeness made true by mechanism).
        self.assertIn("soul_commitment_external", soul)


class MplHeaderTest(unittest.TestCase):
    """MPL-2.0 Exhibit A headers (B, 2026-12-07): every
    first-party Python source in scope carries the notice."""

    def test_scoped_sources_carry_exhibit_a(self):
        import glob
        targets = sorted(
            glob.glob(os.path.join(ROOT, "rhi_mynd", "*.py"))
            + [os.path.join(ROOT, "mynd_app.py")]
            + glob.glob(os.path.join(ROOT, "scripts", "*.py")))
        self.assertGreater(len(targets), 30)
        missing = []
        for path in targets:
            with open(path, encoding="utf-8") as fh:
                head = fh.read(2000)
            if "Mozilla Public" not in head or \
                    "mozilla.org/MPL/2.0" not in head:
                missing.append(os.path.relpath(path, ROOT))
        self.assertEqual([], missing)


if __name__ == "__main__":
    unittest.main()
