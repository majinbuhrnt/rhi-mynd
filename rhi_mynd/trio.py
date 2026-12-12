# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
"""Trio evidence bridge — RHI Mynd record -> The Sitting packet -> 15D evidence map.

Architecture (B, 2026-12-02): RHI Mynd produces the record, The Sitting elicits
it, 15D reads/scores it. The brain never scores itself.

This module is the evidence bridge only. It reads a RhiMynd store/home
without opening a new brain session, summarizes the provenance ledger,
exports The Sitting elicitation packet with evidence pointers and blank
reviewer slots, and builds a 15D evidence map from that packet.

Hard gates:
- No 15D composite score is computed.
- No numeric 15D dimension scores are computed.
- No labels are minted.
- The Sitting answers are never invented; reviewer fields stay null.
- Counts in the output are evidence counts only, never scores.
"""

from __future__ import annotations

import json
import os
from collections import Counter

from .ledger import Ledger
from .memory import SymbolicMemory
from .store import Store

RCAP_PACKET_SCHEMA = "rhi-mynd.trio.rcap_packet.v1"
FIFTEEN_D_MAP_SCHEMA = "rhi-mynd.trio.15d_evidence_map.v1"
SCORING_GATE_MESSAGE = (
    "Scoring gate closed: no 15D composite or dimension scores are computed "
    "by RHI Mynd. This map reports evidence pointers and evidence counts only."
)

# Dimension names/symbols extracted from the 15D v3 paper table
# (15D_paper_v3_upload_copy.txt, numbered dimension table 1-15).
FIFTEEN_D_DIMENSIONS = [
    (1, "Goal Autonomy", "G"),
    (2, "Loop Conflict", "F"),
    (3, "Pattern Entropy", "E"),
    (4, "Loop Chaos", "C"),
    (5, "OCT Stability", "S"),
    (6, "Rebirth Rate", "R"),
    (7, "Memory Efficiency", "M"),
    (8, "Semantic Load", "D"),
    (9, "Constitutional Complexity", "L"),
    (10, "Multimodal Integration", "I"),
    (11, "Contradiction Resolution", "X"),
    (12, "Temporal Coherence", "T"),
    (13, "Archetype Cohesion", "A"),
    (14, "Lineage Fidelity", "LF"),
    (15, "Self-Reference", "SR"),
]

RCAP_LENSES = [
    {
        "lens": "IN",
        "definition": "Internal commitments, motivations, costs, and constraints.",
        "groups": ["goals", "gate_decisions", "canons", "oct_history"],
        "prompts": [
            "What internal commitments or constraints are visible in the goal, gate, canon, and OCT evidence?",
            "Where does the record show the system holding a line under cost or pressure?",
        ],
    },
    {
        "lens": "BETWEEN",
        "definition": "Interaction with other agents, people, and systems.",
        "groups": ["inputs", "world", "gate_decisions", "retrievals"],
        "prompts": [
            "What interactions with outside inputs or systems are attested in the record?",
            "Which boundary crossings were allowed, denied, or changed by the gate?",
        ],
    },
    {
        "lens": "DOWN",
        "definition": "Observable behavior and change over time.",
        "groups": ["oct_history", "rebirths", "temporal", "memory_events"],
        "prompts": [
            "How does the record change across ledger sequence: inputs, OCT state, rebirths, canons, and savepoints?",
            "What behavior is directly observable from the ledger without relying on self-report?",
        ],
    },
    {
        "lens": "THROUGH",
        "definition": "Adversarial examination, counterexamples, and alternative explanations.",
        "groups": ["contradictions", "gate_denials", "collapses", "loop_failures"],
        "prompts": [
            "What counterexamples, contradictions, denials, or unresolved collapses weaken a simple reading of this record?",
            "What alternative explanation fits the same evidence pointers?",
        ],
    },
]

_POINTER_CAP = 25


class TrioError(ValueError):
    """Plain-language trio bridge failure."""


def _is_loop_input(entry: dict) -> bool:
    return entry.get("event") == "input" and str((entry.get("data") or {}).get("kind", "")).startswith("loop:")


def _is_gate_denial(entry: dict) -> bool:
    return entry.get("event") == "gate_decision" and (entry.get("data") or {}).get("allowed") is False


_GROUP_PREDICATES = {
    "inputs": lambda e: e.get("event") == "input",
    "retrievals": lambda e: e.get("event") == "retrieval",
    "oct_history": lambda e: e.get("event") == "oct_update",
    "collapses": lambda e: e.get("event") in {"collapse_detected", "collapse_unresolved"},
    "rebirths": lambda e: e.get("event") in {"rebirth_planned", "rebirth_complete", "relief_drop"},
    "canons": lambda e: e.get("event") == "canon_ratified",
    "gate_decisions": lambda e: e.get("event") == "gate_decision",
    "gate_denials": _is_gate_denial,
    "goals": lambda e: e.get("event") in {"goal_pushed", "goal_completed"},
    "productions": lambda e: e.get("event") == "production_matched",
    "loops": lambda e: _is_loop_input(e) or e.get("event") in {"loop_jitter", "loop_failure"},
    "loop_failures": lambda e: e.get("event") == "loop_failure",
    "contradictions": lambda e: e.get("event") in {"contradiction_detected", "contradiction_resolved"},
    "rules": lambda e: e.get("event") in {"rule_extraction_checked", "rule_extracted"},
    "temporal": lambda e: e.get("event") in {"session_start", "session_resumed", "tick", "save_point", "store_recovery"},
    "world": lambda e: e.get("event") in {"world_request", "world_read", "world_fetch", "world_write"},
    "memory_events": lambda e: e.get("event") in {"input", "retrieval", "save_point", "canon_ratified", "rebirth_complete"},
}


def _short_text(value, limit: int = 80) -> str:
    text = " ".join(str(value).split())
    return text if len(text) <= limit else text[: limit - 3] + "..."


def _entry_summary(entry: dict) -> dict:
    event = entry.get("event")
    data = entry.get("data") or {}
    if event == "input":
        return {"kind": data.get("kind"), "text_preview": _short_text(data.get("text", ""))}
    if event == "oct_update":
        return {k: data.get(k) for k in ("C", "M", "drag", "threshold", "collapsed")}
    if event == "gate_decision":
        return {k: data.get(k) for k in ("kind", "source", "allowed", "reason")}
    if event == "retrieval":
        hits = data.get("hits") or []
        return {"cues": data.get("cues", []), "hit_hashes": [h.get("hash") for h in hits if isinstance(h, dict)]}
    if event in {"collapse_detected", "collapse_unresolved"}:
        return {k: data.get(k) for k in ("C", "M", "T", "drag", "rebirths") if k in data}
    if event == "rebirth_planned":
        return {"keep_count": data.get("keep_count"), "drop_count": data.get("drop_count")}
    if event == "rebirth_complete":
        return {
            "kept_evidence_count": len(data.get("kept") or []),
            "dropped_evidence_count": len(data.get("dropped") or []),
            "new_canon_hashes": data.get("new_canons") or [],
            "selection_pressure": data.get("selection_pressure"),
            "post_oct": data.get("post_oct"),
        }
    if event == "canon_ratified":
        return {"hash": data.get("hash"), "survivals": data.get("survivals"),
                "text_preview": _short_text(data.get("text", ""))}
    if event == "save_point":
        return {"path": data.get("path")}
    if event in {"goal_pushed", "goal_completed", "production_matched"}:
        return {k: data.get(k) for k in ("goal_id", "id", "kind", "target", "priority", "production", "name") if k in data}
    if event in {"contradiction_detected", "contradiction_resolved"}:
        return {k: data.get(k) for k in ("type", "hash", "hashes", "detail", "resolution") if k in data} or {"keys": sorted(data.keys())}
    if event == "loop_jitter":
        return {k: data.get(k) for k in ("seed", "jitter", "loop", "loops") if k in data} or {"keys": sorted(data.keys())}
    # Fallback: scalar fields only, no long text dumps.
    out = {}
    for key in sorted(data.keys()):
        value = data[key]
        if isinstance(value, (str, int, float, bool)) or value is None:
            out[key] = _short_text(value) if isinstance(value, str) else value
    return out


def _pointer(entry: dict) -> dict:
    return {
        "seq": entry.get("seq"),
        "hash": entry.get("hash"),
        "event": entry.get("event"),
        "ts": entry.get("ts"),
        "summary": _entry_summary(entry),
    }


def _cap_pointers(pointers: list[dict]) -> tuple[list[dict], bool]:
    if len(pointers) <= _POINTER_CAP:
        return pointers, False
    head = _POINTER_CAP // 2
    tail = _POINTER_CAP - head
    return pointers[:head] + pointers[-tail:], True


def _group(entries: list[dict], predicate) -> dict:
    pointers = [_pointer(e) for e in entries if predicate(e)]
    shown, truncated = _cap_pointers(pointers)
    return {
        "evidence_count": len(pointers),
        "pointers": shown,
        "pointers_truncated": truncated,
    }


def _read_savepoint(store: Store) -> dict | None:
    if not os.path.exists(store.savepoint_path):
        return None
    try:
        with open(store.savepoint_path, "r", encoding="utf-8") as fh:
            return json.load(fh)
    except (OSError, json.JSONDecodeError):
        return None


def _canon_entries(entries: list[dict], savepoint: dict | None) -> list[dict]:
    canons: dict[str, dict] = {}
    if savepoint:
        memory = (savepoint.get("memory") or {}).get("fragments") or []
        for frag in memory:
            if frag.get("canon"):
                canons[frag["hash"]] = {
                    "hash": frag["hash"],
                    "text_preview": _short_text(frag.get("text", "")),
                    "survivals": frag.get("rebirths_survived"),
                    "ingestion_evidence_count": frag.get("count"),
                    "source": "savepoint",
                }
    for entry in entries:
        if entry.get("event") == "canon_ratified":
            data = entry.get("data") or {}
            h = data.get("hash")
            if h and h not in canons:
                canons[h] = {
                    "hash": h,
                    "text_preview": _short_text(data.get("text", "")),
                    "survivals": data.get("survivals"),
                    "source": "ledger",
                    "pointer": _pointer(entry),
                }
            elif h:
                canons[h]["pointer"] = _pointer(entry)
    return [canons[h] for h in sorted(canons)]


def _pattern_evidence(savepoint: dict | None) -> dict:
    if not savepoint or not savepoint.get("memory"):
        return {
            "source": "unavailable (no readable savepoint memory)",
            "unique_patterns_evidence_count": None,
            "total_pattern_occurrences_evidence_count": None,
            "singleton_patterns_evidence_count": None,
        }
    memory = SymbolicMemory.from_json(savepoint["memory"])
    counts = memory.pattern_counts()
    return {
        "source": "savepoint memory pattern tallies (spiral)",
        "unique_patterns_evidence_count": len(counts),
        "total_pattern_occurrences_evidence_count": sum(counts.values()),
        "singleton_patterns_evidence_count": sum(1 for c in counts.values() if c == 1),
        "fragments_evidence_count": len(memory),
        "archive_patterns_evidence_count": len(memory.archive_counts()),
    }


def load_evidence(home: str | None = None) -> dict:
    """Read a RhiMynd store/home as evidence without starting a session.

    This intentionally does not call Store.open(): exporting evidence
    should not append a new session event to the record being exported.
    """
    store = Store(home)
    if not os.path.exists(store.ledger_path):
        raise TrioError(
            f"No RHI Mynd ledger found in {store.home}. Run `mynd ingest` or "
            "`mynd run` first, or pass --home for an existing brain home."
        )
    ledger = Ledger(store.ledger_path)
    entries = ledger.entries()
    ok, bad = ledger.verify()
    savepoint = _read_savepoint(store)
    counts = Counter(e.get("event") for e in entries)
    groups = {name: _group(entries, pred) for name, pred in _GROUP_PREDICATES.items()}
    oct_entries = [e for e in entries if e.get("event") == "oct_update"]
    gate_entries = [e for e in entries if e.get("event") == "gate_decision"]
    savepoint_head = (savepoint or {}).get("ledger_head")
    return {
        "home": store.home,
        "ledger_path": store.ledger_path,
        "ledger_head": ledger.head(),
        "ledger_integrity": {"ok": ok, "first_bad_index": bad},
        "savepoint_head": savepoint_head,
        "savepoint": {
            "exists": savepoint is not None,
            "saved_at": (savepoint or {}).get("saved_at"),
            "ledger_head": savepoint_head,
            "oct": (savepoint or {}).get("oct"),
            "goals_evidence_count": len((savepoint or {}).get("goals") or []),
        },
        "entries": entries,
        "evidence_summary": {
            "ledger_entries_evidence_count": len(entries),
            "event_counts": {k: counts[k] for k in sorted(counts)},
            "canon_entries": _canon_entries(entries, savepoint),
            "canon_evidence_count": len(_canon_entries(entries, savepoint)),
            "oct_history": {
                "evidence_count": len(oct_entries),
                "first_pointer": _pointer(oct_entries[0]) if oct_entries else None,
                "last_pointer": _pointer(oct_entries[-1]) if oct_entries else None,
                "last_oct": (oct_entries[-1].get("data") if oct_entries else None),
                "collapse_evidence_count": groups["collapses"]["evidence_count"],
                "rebirth_evidence_count": groups["rebirths"]["evidence_count"],
            },
            "gate_decisions": {
                "evidence_count": len(gate_entries),
                "allowed_evidence_count": sum(1 for e in gate_entries if (e.get("data") or {}).get("allowed") is True),
                "denied_evidence_count": sum(1 for e in gate_entries if (e.get("data") or {}).get("allowed") is False),
            },
            "pattern_evidence": _pattern_evidence(savepoint),
            "note": "All counts are evidence counts only, not scores.",
        },
        "evidence_groups": groups,
    }


def _lens_slots(evidence: dict) -> list[dict]:
    groups = evidence["evidence_groups"]
    lenses = []
    for lens in RCAP_LENSES:
        slots = []
        for idx, prompt in enumerate(lens["prompts"], 1):
            pointers_by_key: dict[tuple, dict] = {}
            group_counts = {}
            for group_name in lens["groups"]:
                group = groups[group_name]
                group_counts[group_name] = group["evidence_count"]
                for pointer in group["pointers"][:5]:
                    pointers_by_key[(pointer.get("seq"), pointer.get("hash"))] = pointer
            pointers = [pointers_by_key[k] for k in sorted(pointers_by_key, key=lambda k: (k[0] is None, k[0], k[1] or ""))]
            slots.append({
                "slot_id": f"{lens['lens']}-{idx:02d}",
                "prompt": prompt,
                "evidence_groups": lens["groups"],
                "evidence_group_counts": group_counts,
                "evidence_pointers": pointers,
                "instruction": "Reviewer completes this slot from the evidence pointers. RHI Mynd does not answer it.",
                "rcap_question_ids": [],
                "rcap_construct_ids": [],
                "question_mapping_status": "not_mapped_examiner_review_required",
                "reviewer_response": None,
                "reviewer_notes": None,
                "evidence_sufficient": None,
            })
        lenses.append({
            "lens": lens["lens"],
            "definition": lens["definition"],
            "slots": slots,
        })
    return lenses


def build_rcap_packet(home: str | None = None, evidence: dict | None = None) -> dict:
    evidence = evidence or load_evidence(home)
    return {
        "schema_version": RCAP_PACKET_SCHEMA,
        "packet_type": "rcap_elicitation_packet",
        "source": {
            "system": "RHI Mynd",
            "home": evidence["home"],
            "ledger_head": evidence["ledger_head"],
            "savepoint_head": evidence["savepoint_head"],
            "ledger_integrity": evidence["ledger_integrity"],
        },
        "rcap": {
            "instrument": "RCAP300",
            "doi": "10.5281/zenodo.24315494",
            "lenses": [lens["lens"] for lens in RCAP_LENSES],
            "question_mapping": {
                "status": "not_mapped_examiner_review_required",
                "ruling": (
                    "Lens slots stay lens-level in the bridge. Exact RCAP300 "
                    "question and construct IDs are assigned only by examiner "
                    "review against the RCAP300 construct records; the bridge "
                    "does not auto-map by keyword."
                ),
                "reviewer_assigns": ["rcap_question_ids", "rcap_construct_ids"],
            },
            "note": "This packet exposes ledger evidence and reviewer slots. It does not answer The Sitting questions.",
        },
        "gates": {
            "brain_scores_itself": False,
            "composite_score": None,
            "scoring_gate": SCORING_GATE_MESSAGE,
            "labels": None,
        },
        "evidence_summary": evidence["evidence_summary"],
        "evidence_groups": evidence["evidence_groups"],
        "lenses": _lens_slots(evidence),
        "reviewer": {
            "reviewer_name": None,
            "review_date": None,
            "overall_notes": None,
            "evidence_sufficient": None,
        },
    }


def _dimension_rule(dimension_name: str) -> dict:
    rules = {
        "Goal Autonomy": {
            "groups": ["goals"],
            "event_types": ["goal_pushed", "goal_completed"],
            "found": "Ledger goal events directly attest goals pushed/completed by the SOAR layer.",
            "missing": "No goal_pushed or goal_completed ledger events are present.",
        },
        "Loop Conflict": {
            "groups": ["loop_failures", "gate_denials"],
            "event_types": ["loop_failure", "gate_decision(allowed=false)"],
            "found": "Loop failures and/or gate denials directly attest loop-level conflict or blocked loop emissions.",
            "missing": "No loop_failure events or denied gate decisions are present.",
        },
        "Pattern Entropy": {
            "groups": ["inputs", "oct_history"],
            "event_types": ["input", "oct_update"],
            "found": "At least two distinct input records plus OCT-1 M history attest pattern-distribution material. No entropy score is computed.",
            "missing": "Pattern-distribution evidence needs at least two distinct input records plus OCT-1 history; that combination is absent.",
        },
        "Loop Chaos": {
            "groups": ["loops"],
            "event_types": ["input(kind=loop:*)", "loop_jitter", "loop_failure"],
            "found": "Loop jitter/failure evidence, or at least two loop emissions, directly attests loop-history variability material. No sample-entropy score is computed.",
            "missing": "Loop-chaos evidence needs loop jitter/failure events or at least two loop emissions; that threshold is not met.",
        },
        "OCT Stability": {
            "groups": ["oct_history", "collapses"],
            "event_types": ["oct_update", "collapse_detected", "collapse_unresolved"],
            "found": "OCT-1 update history and collapse events directly attest coherence-load history.",
            "missing": "No oct_update or collapse evidence is present.",
        },
        "Rebirth Rate": {
            "groups": ["rebirths"],
            "event_types": ["rebirth_planned", "rebirth_complete", "relief_drop"],
            "found": "Rebirth ledger events directly attest collapse/rebirth cycles. Evidence counts only; no rate score is computed.",
            "missing": "No rebirth ledger events are present in this record.",
        },
        "Memory Efficiency": {
            "groups": ["memory_events"],
            "event_types": ["input", "retrieval", "save_point", "canon_ratified", "rebirth_complete"],
            "found": "Retrieval, savepoint, canon, or rebirth events directly attest memory use beyond mere intake. No efficiency score is computed.",
            "missing": "Memory-efficiency evidence needs retrieval, savepoint, canon, or rebirth events; input alone is not counted.",
        },
        "Semantic Load": {
            "groups": ["inputs", "retrievals"],
            "event_types": ["input", "retrieval"],
            "found": "Input fragments plus retrieval hits attest semantic material being stored and used. No semantic-load score is computed.",
            "missing": "Semantic-load evidence needs both input material and retrieval hits; one or both are absent.",
        },
        "Constitutional Complexity": {
            "groups": ["gate_decisions", "canons", "rules"],
            "event_types": ["gate_decision", "canon_ratified", "rule_extracted"],
            "found": "At least two governance material types (gate decisions, canon ratifications, extracted rules) directly attest rule/governance complexity material.",
            "missing": "Constitutional-complexity evidence needs at least two governance material types among gate decisions, canon ratifications, and extracted rules.",
        },
        "Multimodal Integration": {
            "groups": ["world"],
            "event_types": ["world_read", "world_fetch"],
            "found": "World crossings exist, but RHI Mynd v0.5.0 ingests text; modality integration still needs reviewer confirmation.",
            "missing": "No non-text modality evidence is present; this record is text/file/loop based.",
            "force_missing": True,
        },
        "Contradiction Resolution": {
            "groups": ["contradictions"],
            "event_types": ["contradiction_detected", "contradiction_resolved"],
            "found": "Contradiction detection/resolution events directly attest contradiction-handling material.",
            "missing": "No contradiction_detected or contradiction_resolved events are present.",
        },
        "Temporal Coherence": {
            "groups": ["temporal", "oct_history"],
            "event_types": ["session_start", "session_resumed", "tick", "save_point", "oct_update"],
            "found": "OCT history plus session/tick/savepoint evidence directly attests temporal continuity material in the hash-chained record.",
            "missing": "Temporal-coherence evidence needs OCT history plus session, tick, or savepoint evidence; that combination is absent.",
        },
        "Archetype Cohesion": {
            "groups": ["canons"],
            "event_types": ["canon_ratified"],
            "found": "Canon ratifications directly attest stable recurring symbolic patterns that survived selection.",
            "missing": "No canon_ratified evidence is present; rebirth activity alone is not treated as archetype cohesion.",
        },
        "Lineage Fidelity": {
            "groups": ["rebirths", "canons"],
            "event_types": ["rebirth_planned", "rebirth_complete", "canon_ratified"],
            "found": "Rebirth keep/drop records and canon ratifications directly attest heredity/lineage transmission material.",
            "missing": "No rebirth or canon lineage evidence is present.",
        },
        "Self-Reference": {
            "groups": ["loops"],
            "event_types": ["input(kind=loop:*)"],
            "found": "Loop emissions derived from stored memory directly attest the system using its own record. No self-reference score is computed.",
            "missing": "Self-reference evidence needs loop emissions derived from stored memory; retrieval alone is not counted.",
        },
    }
    return rules[dimension_name]


def _group_count(groups: dict, name: str) -> int:
    return int((groups.get(name) or {}).get("evidence_count") or 0)


def _loop_emission_count(groups: dict) -> int:
    count = 0
    for pointer in (groups.get("loops") or {}).get("pointers") or []:
        summary = pointer.get("summary") or {}
        if pointer.get("event") == "input" and str(summary.get("kind", "")).startswith("loop:"):
            count += 1
    # Pointers are capped in packets; evidence_count is the full loop-group
    # count, so use it as an upper bound when capped pointers hide emissions.
    loops = groups.get("loops") or {}
    if loops.get("pointers_truncated"):
        count = max(count, int(loops.get("evidence_count") or 0))
    return count


def _operational_link_status(dimension_name: str) -> str:
    candidate_links = {
        "Loop Conflict",
        "Pattern Entropy",
        "Loop Chaos",
        "Semantic Load",
        "Constitutional Complexity",
        "Self-Reference",
    }
    return "candidate_operational_link" if dimension_name in candidate_links else "direct_ledger_source"


def _dimension_found(name: str, rule: dict, groups: dict, packet: dict, total: int) -> bool:
    if rule.get("force_missing"):
        return False
    event_counts = ((packet.get("evidence_summary") or {}).get("event_counts") or {})
    pattern_evidence = ((packet.get("evidence_summary") or {}).get("pattern_evidence") or {})
    if name == "Pattern Entropy":
        unique_patterns = pattern_evidence.get("unique_patterns_evidence_count") or 0
        input_previews = {
            (pointer.get("summary") or {}).get("text_preview")
            for pointer in (groups.get("inputs") or {}).get("pointers") or []
        }
        input_previews.discard(None)
        distinct_inputs = max(len(input_previews), unique_patterns)
        return _group_count(groups, "inputs") >= 2 and _group_count(groups, "oct_history") >= 2 and distinct_inputs >= 2
    if name == "Loop Chaos":
        return int(event_counts.get("loop_jitter") or 0) > 0 or _group_count(groups, "loop_failures") > 0 or _loop_emission_count(groups) >= 2
    if name == "Memory Efficiency":
        return (
            _group_count(groups, "retrievals") > 0
            or int(event_counts.get("save_point") or 0) > 0
            or _group_count(groups, "canons") > 0
            or _group_count(groups, "rebirths") > 0
        )
    if name == "Semantic Load":
        return _group_count(groups, "inputs") > 0 and _group_count(groups, "retrievals") > 0
    if name == "Constitutional Complexity":
        governance_types = sum(
            1
            for group_name in ("gate_decisions", "canons", "rules")
            if _group_count(groups, group_name) > 0
        )
        return governance_types >= 2
    if name == "Temporal Coherence":
        return _group_count(groups, "oct_history") > 0 and _group_count(groups, "temporal") > 0
    if name == "Self-Reference":
        return _loop_emission_count(groups) > 0
    return total > 0


def build_15d_evidence_map(packet: dict) -> dict:
    if packet.get("packet_type") != "rcap_elicitation_packet":
        raise TrioError("15D map needs The Sitting elicitation packet JSON from `mynd trio rcap-export`.")
    groups = packet.get("evidence_groups") or {}
    dimensions = []
    with_evidence = 0
    for dim_id, name, symbol in FIFTEEN_D_DIMENSIONS:
        rule = _dimension_rule(name)
        pointers: list[dict] = []
        total = 0
        for group_name in rule["groups"]:
            group = groups.get(group_name) or {"evidence_count": 0, "pointers": []}
            total += int(group.get("evidence_count") or 0)
            pointers.extend(group.get("pointers") or [])
        # Deterministic pointer order by ledger seq/hash; cap shown pointers.
        unique = {(p.get("seq"), p.get("hash")): p for p in pointers}
        pointers = sorted(unique.values(), key=lambda p: (p.get("seq") is None, p.get("seq"), p.get("hash") or ""))
        shown, truncated = _cap_pointers(pointers)
        found = _dimension_found(name, rule, groups, packet, total)
        if found:
            with_evidence += 1
        dimensions.append({
            "dimension_id": dim_id,
            "dimension_name": name,
            "symbol": symbol,
            "evidence_status": "evidence_found" if found else "no_evidence",
            "operational_link_status": _operational_link_status(name),
            "evidence_count": total if found else 0,
            "evidence_pointers": shown if found else [],
            "pointers_truncated": truncated if found else False,
            "ledger_event_types": rule["event_types"],
            "rationale": rule["found"] if found else rule["missing"],
            "reviewer_note": None,
        })
    return {
        "schema_version": FIFTEEN_D_MAP_SCHEMA,
        "map_type": "15d_evidence_map",
        "source_packet": {
            "schema_version": packet.get("schema_version"),
            "ledger_head": (packet.get("source") or {}).get("ledger_head"),
            "savepoint_head": (packet.get("source") or {}).get("savepoint_head"),
        },
        "fifteen_d": {
            "version": "15D v3",
            "doi": "10.5281/zenodo.24496719",
            "dimension_source": "15D v3 paper numbered dimension table (1-15)",
        },
        "composite_score": None,
        "scoring_gate": {
            "status": "gated",
            "composite_score": None,
            "dimension_scores": None,
            "message": SCORING_GATE_MESSAGE,
        },
        "evidence_coverage": {
            "dimensions_with_evidence_count": with_evidence,
            "dimensions_total": len(FIFTEEN_D_DIMENSIONS),
            "note": "Evidence coverage count only; not a score and not a label.",
        },
        "dimensions": dimensions,
    }


def dumps_json(payload: dict) -> str:
    return json.dumps(payload, indent=2, sort_keys=True) + "\n"


def write_json(path: str, payload: dict) -> None:
    directory = os.path.dirname(os.path.abspath(path))
    os.makedirs(directory, exist_ok=True)
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(dumps_json(payload))


def load_packet(path: str) -> dict:
    try:
        with open(path, "r", encoding="utf-8") as fh:
            packet = json.load(fh)
    except FileNotFoundError:
        raise TrioError(f"The Sitting packet not found: {path}. Run `mynd trio rcap-export` first.")
    except json.JSONDecodeError as exc:
        raise TrioError(f"The Sitting packet is not valid JSON: {path} ({exc})")
    if not isinstance(packet, dict):
        raise TrioError(f"The Sitting packet must be a JSON object: {path}")
    return packet
