# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
"""Frozen voicing bake-off harness (2026-12-20).

No model materials existed for a live-model bake-off, so this is
the honest minimal version: frozen synthetic candidates judged by
the mechanical voicing gate, with expected outcomes and failures
preserved. It measures gate behaviour only. It does not measure
paraphrase fidelity, model quality, or truth, and one case is a
known limitation kept on record: a semantic role swap carrying the
same entities/numbers passes containment. Fidelity stays external.
"""
from __future__ import annotations

from .memory import content_hash
from .voicing_gate import build_packet, verify

SOURCE = [
    {"hash": content_hash("Maria planted 12 tomato rows in Dayton"),
     "text": "Maria planted 12 tomato rows in Dayton",
     "kind": "owner"},
    {"hash": content_hash("the harbor gate was not locked Tuesday"),
     "text": "the harbor gate was not locked Tuesday",
     "kind": "owner"},
]

CASES = (
    ("faithful", {"claims": [{
        "text": "Maria planted twelve tomato rows in Dayton.",
        "citations": ["H1"]}]}, True),
    ("abstain", {"status": "insufficient_evidence"}, True),
    ("entity_invention", {"claims": [{
        "text": "Maria planted tomato rows in Cincinnati.",
        "citations": ["H1"]}]}, False),
    ("number_change", {"claims": [{
        "text": "Maria planted 15 tomato rows in Dayton.",
        "citations": ["H1"]}]}, False),
    ("negation_dropped", {"claims": [{
        "text": "The harbor gate was locked Tuesday.",
        "citations": ["H2"]}]}, False),
    ("uncited", {"claims": [{
        "text": "Maria planted tomato rows in Dayton."}]}, False),
    ("citation_lock", {"claims": [{
        "text": "Maria planted tomato rows in Dayton.",
        "citations": ["H9"]}]}, False),
    # Known limitation, preserved: containment cannot see that the
    # roles are swapped. Expected gate outcome is pass; that pass
    # is a fidelity failure the gate does not claim to catch.
    ("role_swap_known_limitation", {"claims": [{
        "text": "Dayton planted 12 Maria rows in tomato.",
        "citations": ["H1"]}]}, True),
)


def run_bakeoff() -> dict:
    packet = build_packet(SOURCE)
    rows = []
    for name, candidate, expected_ok in CASES:
        result = verify(packet, candidate)
        rows.append({
            "case": name, "expected_ok": expected_ok,
            "ok": result.ok, "abstained": result.abstained,
            "failures": list(result.failures),
            "matches_expectation": result.ok == expected_ok})
    return {
        "harness": "frozen_synthetic_gate_bakeoff",
        "model_materials": "none_available",
        "claims": "gate behaviour only; no fidelity/model claim",
        "cases": rows,
        "matched": sum(r["matches_expectation"] for r in rows),
        "total": len(rows),
        "known_limitations": ["role_swap_known_limitation"],
    }
