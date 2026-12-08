# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
"""Swarm canon exchange (v1.5.0): two Mynd instances exchange
canons with coherence Δ as the inter-mind agreement check.

A swarm bundle (schema ``rhi-mynd/swarm@1``) carries one
instance's canons with provenance, its ledger head, and its
instance id, sealed by ``bundle_hash`` (SHA-256 over the
canonical bundle body, the lineage-bundle pattern). Import
verifies the seal — a tampered bundle is refused and the
refusal ledgered.

Each incoming canon is Δ-checked on the declared surface
``mynd-claim-fragment@1`` against the receiving mind's existing
canons on the same subject. Outcomes, all ledgered
(``swarm_canon_decision``):

- **eligible** (Δ ≥ ALLOW, no value conflict, or no
  same-subject canon): ingested as a claim with
  ``peer:<instance>`` provenance and evaluated through the
  normal research trust path. Exchange is not corroboration:
  peer claims never corroborate other claims (research.py
  excludes peer-provenance fragments from corroborators, the
  same exclusion model-tier claims get), so a peer canon
  canonizes only the way any claim does — agreement with
  existing canon, a trusted source, or independent non-peer
  corroboration, then the rebirth ladder.
- **contested** (AMBER band, or a value conflict with a
  same-subject canon): ingested as a contested claim. A value
  conflict (same subject, disjoint numeric values, or a
  structured subject/predicate value mismatch) contests even
  when Δ is high — Δ measures surface agreement, and a
  one-number contradiction agrees on most of the surface, so
  the value check is a separate, named guard.
- **rejected** (Δ < AMBER floor, VETO): ingested as a
  rejected-tier claim, archived out of retrieval, with the Δ
  recorded. Never silently dropped.

The swarm cap (config ``swarm_cap``, default 1) governs how
many distinct peers an instance accepts bundles from. Accepted
peers persist in ``<home>/swarm_peers.json``; a bundle from a
new peer beyond the cap is refused whole and ledgered
(``swarm_import_denied``). Re-imports from an accepted peer are
allowed; already-known canon hashes merge through the normal
ingest path (re-corroboration), never duplicate.

Same-subject matching: structured catalog subjects compare by
token set when both sides carry them; otherwise two canons
share a subject when their significant-token sets (length ≥ 3,
stopwords removed) intersect in at least two tokens. When
several same-subject canons exist, the minimum Δ governs —
the worst disagreement is the one that must be answered.

Determinism: canons are processed in hash order; decisions are
pure functions of bundle + memory state. Δ bands remain
uncalibrated (P6 not claimed — see
``docs/COHERENCE_CALIBRATION.md``); the bands route peer
knowledge into trust paths, they do not certify it.
"""

from __future__ import annotations

import hashlib
import json
import os
import tempfile
from datetime import datetime, timezone

from .coherence import (
    CLAIM_FRAGMENT_SURFACE,
    delta_detail,
    fragment_record,
)
from .lineage import ensure_instance, read_instance
from .memory import content_hash, tokenize

BUNDLE_SCHEMA = "rhi-mynd/swarm@1"
PEERS_FILE = "swarm_peers.json"
DEFAULT_SWARM_CAP = 1

_TIER_ENUM = ("memory", "claim", "canon_eligible", "rejected")
_STOPWORDS = {
    "the", "a", "an", "of", "in", "on", "at", "to", "for", "and",
    "or", "is", "are", "was", "were", "each", "every", "during",
    "before", "after", "with", "from", "by", "its", "it", "this",
    "that",
}


class SwarmError(Exception):
    """Plain-language swarm refusal (shown to the user as-is)."""


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _atomic_write(path: str, text: str) -> None:
    directory = os.path.dirname(path) or "."
    fd, tmp = tempfile.mkstemp(dir=directory, suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            fh.write(text)
            fh.flush()
            os.fsync(fh.fileno())
        os.replace(tmp, path)
    except BaseException:
        try:
            os.remove(tmp)
        except OSError:
            pass
        raise


def _bundle_hash(bundle: dict) -> str:
    body = {k: v for k, v in bundle.items() if k != "bundle_hash"}
    canonical = json.dumps(body, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


# -- peers registry -----------------------------------------------------------

def read_peers(home: str) -> list[dict]:
    path = os.path.join(home, PEERS_FILE)
    if not os.path.exists(path):
        return []
    try:
        with open(path, "r", encoding="utf-8") as fh:
            data = json.load(fh)
        peers = data.get("peers", [])
        return list(peers) if isinstance(peers, list) else []
    except (json.JSONDecodeError, OSError):
        return []


def _record_peer(home: str, peer_id: str) -> None:
    peers = read_peers(home)
    if any(p.get("instance_id") == peer_id for p in peers):
        return
    peers.append({"instance_id": peer_id, "accepted_at": _utc_now()})
    _atomic_write(
        os.path.join(home, PEERS_FILE),
        json.dumps({"schema": "rhi-mynd/swarm-peers@1",
                    "peers": peers}, indent=2, sort_keys=True))


def swarm_cap(config: dict | None) -> int:
    try:
        return int((config or {}).get("swarm_cap", DEFAULT_SWARM_CAP))
    except (TypeError, ValueError):
        return DEFAULT_SWARM_CAP


# -- export -------------------------------------------------------------------

def _canon_payload(frag) -> dict:
    provenance = dict(frag.provenance or {})
    keep = {k: provenance[k] for k in (
        "url", "domain", "source_tier", "catalog_subject",
        "catalog_predicate", "catalog_value", "catalog_tier",
        "learned_from", "learned_via") if k in provenance}
    return {
        "hash": frag.hash,
        "text": frag.text,
        "tier": frag.tier,
        "contested": bool(frag.contested),
        "stale": bool(frag.stale),
        "survivals": int(frag.rebirths_survived),
        "used_survivals": int(frag.used_survivals),
        "provenance": keep,
        "corroborated_by": [
            {"domain": c.get("domain", ""), "url": c.get("url", ""),
             "source_tier": c.get("source_tier", "")}
            for c in frag.corroborated_by],
    }


def build_bundle(mind, home: str) -> dict:
    instance = ensure_instance(home, mind.ledger)
    canons = sorted(
        (_canon_payload(f) for f in mind.memory.fragments() if f.canon),
        key=lambda c: c["hash"])
    bundle = {
        "schema": BUNDLE_SCHEMA,
        "instance_id": instance["instance_id"],
        "exported_at": _utc_now(),
        "ledger_head": mind.ledger.head(),
        "surface": CLAIM_FRAGMENT_SURFACE.surface_id,
        "canons": canons,
    }
    bundle["bundle_hash"] = _bundle_hash(bundle)
    return bundle


def export_bundle(mind, home: str, path: str) -> dict:
    """Write a sealed swarm bundle. Returns it."""
    bundle = build_bundle(mind, home)
    directory = os.path.dirname(os.path.abspath(path))
    os.makedirs(directory, exist_ok=True)
    _atomic_write(path, json.dumps(bundle, indent=2, sort_keys=True))
    mind.ledger.append("swarm_export", {
        "bundle_hash": bundle["bundle_hash"],
        "canon_count": len(bundle["canons"]),
        "ledger_head": bundle["ledger_head"],
    })
    return bundle


def _load_bundle(path: str) -> dict:
    try:
        with open(path, "r", encoding="utf-8") as fh:
            bundle = json.load(fh)
    except (json.JSONDecodeError, OSError) as exc:
        raise SwarmError(f"swarm bundle is unreadable: {exc!r}")
    if not isinstance(bundle, dict) or bundle.get("schema") != BUNDLE_SCHEMA:
        raise SwarmError(f"not a {BUNDLE_SCHEMA} bundle")
    claimed = bundle.get("bundle_hash")
    if not claimed or claimed != _bundle_hash(bundle):
        raise SwarmError("bundle_hash mismatch (tampered or corrupt bundle)")
    if not bundle.get("instance_id"):
        raise SwarmError("bundle has no instance_id")
    for canon in bundle.get("canons", []):
        if content_hash(str(canon.get("text", ""))) != canon.get("hash"):
            raise SwarmError("bundle canon hash does not match its text")
    return bundle


# -- subject matching + value conflict ------------------------------------------

def _significant_tokens(text: str) -> set:
    return {tok for tok in tokenize(text)
            if len(tok) >= 3 and tok not in _STOPWORDS}


def _subject_key(provenance: dict | None) -> str:
    subject = str((provenance or {}).get("catalog_subject", ""))
    return " ".join(sorted(set(tokenize(subject)))) if subject else ""


def same_subject(incoming: dict, existing_frag) -> bool:
    """Two canons share a subject when their structured catalog
    subjects match by token set, or their significant-token sets
    intersect in at least two tokens."""
    a_key = _subject_key(incoming.get("provenance"))
    b_key = _subject_key(existing_frag.provenance)
    if a_key and b_key:
        return a_key == b_key
    overlap = (_significant_tokens(str(incoming.get("text", "")))
               & _significant_tokens(existing_frag.text))
    return len(overlap) >= 2


def _numbers(text: str) -> set:
    return {tok for tok in tokenize(text)
            if any(ch.isdigit() for ch in tok)}


def _norm_value(value) -> str:
    text = " ".join(str(value).lower().split()).strip(" .,;:")
    try:
        number = float(text.replace(",", ""))
        return str(int(number)) if number == int(number) else repr(number)
    except ValueError:
        return text


def value_conflict(incoming: dict, existing_frag) -> bool:
    """Same-subject value disagreement: structured
    subject/predicate values differ, or both texts carry numeric
    tokens and the sets are disjoint."""
    a = incoming.get("provenance") or {}
    b = existing_frag.provenance or {}
    if (a.get("catalog_subject") and b.get("catalog_subject")
            and a.get("catalog_predicate") and b.get("catalog_predicate")
            and a.get("catalog_value") not in (None, "")
            and b.get("catalog_value") not in (None, "")):
        if (_subject_key(a) == _subject_key(b)
                and str(a["catalog_predicate"]).strip().lower()
                == str(b["catalog_predicate"]).strip().lower()):
            return (_norm_value(a["catalog_value"])
                    != _norm_value(b["catalog_value"]))
    a_numbers = _numbers(str(incoming.get("text", "")))
    b_numbers = _numbers(existing_frag.text)
    return bool(a_numbers and b_numbers
                and a_numbers.isdisjoint(b_numbers))


def _incoming_record(canon: dict) -> dict:
    from .coherence import normalize_prose

    text = str(canon.get("text", ""))
    tokens = normalize_prose(text).split()
    patterns = (
        [f"{tokens[i]} {tokens[i + 1]}" for i in range(len(tokens) - 1)]
        if len(tokens) >= 2 else tokens)
    tier = str(canon.get("tier", "claim"))
    if tier not in _TIER_ENUM:
        tier = "claim"
    record = {"tier": tier,
              "contested": bool(canon.get("contested", False)),
              "patterns": patterns, "text": text}
    domain = str((canon.get("provenance") or {}).get("domain", ""))
    if domain:
        record["source_domain"] = domain
    return record


def decide(mind, canon: dict) -> dict:
    """The Δ decision for one incoming canon against the mind's
    same-subject canons. Pure given memory state."""
    record = _incoming_record(canon)
    comparisons = []
    for frag in mind.memory.fragments():
        if not frag.canon or frag.hash == canon.get("hash"):
            continue
        if not same_subject(canon, frag):
            continue
        detail = delta_detail(
            CLAIM_FRAGMENT_SURFACE, record,
            fragment_record(frag, patterns=mind.memory.patterns_of(frag)))
        comparisons.append({
            "canon_hash": frag.hash,
            "delta": round(detail["delta"], 4),
            "band": detail["band"],
            "value_conflict": value_conflict(canon, frag),
        })
    comparisons.sort(key=lambda c: (c["delta"], c["canon_hash"]))
    if not comparisons:
        return {"outcome": "eligible", "delta": None, "band": None,
                "basis": "no_same_subject_canon",
                "comparisons": []}
    worst = comparisons[0]
    delta_value = worst["delta"]
    band_value = worst["band"]
    conflict = any(c["value_conflict"] for c in comparisons)
    if band_value == "VETO":
        outcome, basis = "rejected", "delta_veto"
    elif conflict:
        outcome, basis = "contested", "value_conflict"
    elif band_value == "ALLOW":
        outcome, basis = "eligible", "delta_allow"
    else:
        outcome, basis = "contested", "delta_amber"
    return {"outcome": outcome, "delta": delta_value,
            "band": band_value, "basis": basis,
            "comparisons": comparisons}


# -- import ---------------------------------------------------------------------

def import_bundle(mind, home: str, path: str, research,
                  config: dict | None = None) -> dict:
    """Import a peer's swarm bundle. Refusals are ledgered
    (``swarm_import_denied``) and raised as SwarmError. Returns
    {peer_instance_id, decisions: [...], counts}."""
    instance = ensure_instance(home, mind.ledger)
    try:
        bundle = _load_bundle(path)
    except SwarmError as exc:
        mind.ledger.append("swarm_import_denied", {"reason": str(exc)})
        raise
    peer_id = str(bundle["instance_id"])
    if peer_id == instance["instance_id"]:
        reason = "an instance cannot exchange with itself"
        mind.ledger.append("swarm_import_denied", {
            "reason": reason, "bundle_hash": bundle["bundle_hash"]})
        raise SwarmError(f"Swarm import refused: {reason}.")
    peers = read_peers(home)
    known = any(p.get("instance_id") == peer_id for p in peers)
    cap = swarm_cap(config)
    if not known and len(peers) >= cap:
        reason = f"swarm_cap {cap} reached ({len(peers)} peer(s) accepted)"
        mind.ledger.append("swarm_import_denied", {
            "reason": reason, "peer_instance_id": peer_id,
            "bundle_hash": bundle["bundle_hash"], "swarm_cap": cap})
        raise SwarmError(f"Swarm import refused: {reason}.")
    if not known:
        _record_peer(home, peer_id)
        mind.ledger.append("swarm_peer_accepted", {
            "peer_instance_id": peer_id, "swarm_cap": cap})

    mind.ledger.append("swarm_import", {
        "peer_instance_id": peer_id,
        "bundle_hash": bundle["bundle_hash"],
        "canon_count": len(bundle.get("canons", [])),
        "peer_ledger_head": bundle.get("ledger_head"),
    })

    decisions: list[dict] = []
    counts = {"eligible": 0, "contested": 0, "rejected": 0,
              "promoted": 0, "merged": 0}
    for canon in sorted(bundle.get("canons", []),
                        key=lambda c: c["hash"]):
        decision = decide(mind, canon)
        outcome = decision["outcome"]
        counts[outcome] += 1
        url = f"swarm://{peer_id}/canon/{canon['hash'][:12]}"
        extra = {
            "peer_instance": peer_id,
            "peer_canon_hash": canon["hash"],
            "peer_source": f"peer:{peer_id}",
            "swarm_delta": decision["delta"],
            "swarm_band": decision["band"],
            "swarm_outcome": outcome,
            "swarm_basis": decision["basis"],
        }
        for key in ("catalog_subject", "catalog_predicate",
                    "catalog_value", "catalog_tier"):
            value = (canon.get("provenance") or {}).get(key)
            if value not in (None, ""):
                extra[key] = value
        claims = research.ingest_claim_text(
            str(canon["text"]), url, 0, extra_provenance=extra)
        frag = mind.memory.get(canon["hash"])
        promoted = False
        merged = bool(claims and claims[0].get("merged"))
        if merged:
            counts["merged"] += 1
        if frag is not None and not merged:
            if outcome == "rejected":
                frag.tier = "rejected"
                frag.archived = True
                frag.contested = False
            elif outcome == "contested":
                frag.contested = True
                frag.tier = "claim"
            else:
                evaluated = research._evaluate_claim(frag)
                promoted = bool(evaluated.get("promoted"))
                if promoted:
                    counts["promoted"] += 1
                if frag.contested:
                    # The trust path itself contested it (canon
                    # negation): the decision record says so.
                    decision = dict(decision, outcome="contested",
                                    basis="trust_path_contest")
                    counts["eligible"] -= 1
                    counts["contested"] += 1
                    outcome = "contested"
        record = {
            "canon_hash": canon["hash"],
            "peer_instance_id": peer_id,
            "outcome": outcome,
            "delta": decision["delta"],
            "band": decision["band"],
            "basis": decision["basis"],
            "comparisons": decision["comparisons"],
            "promoted": promoted,
            "merged": merged,
            "surface": CLAIM_FRAGMENT_SURFACE.surface_id,
        }
        mind.ledger.append("swarm_canon_decision", record)
        decisions.append(record)
    return {"peer_instance_id": peer_id,
            "bundle_hash": bundle["bundle_hash"],
            "decisions": decisions, "counts": counts}


def swarm_status(home: str, mind, config: dict | None = None) -> dict:
    instance = read_instance(home) or ensure_instance(home, mind.ledger)
    peers = read_peers(home)
    decisions = [e["data"] for e in mind.ledger.entries()
                 if e["event"] == "swarm_canon_decision"]
    outcomes: dict[str, int] = {}
    for decision in decisions:
        outcomes[decision.get("outcome", "?")] = (
            outcomes.get(decision.get("outcome", "?"), 0) + 1)
    return {
        "instance_id": instance["instance_id"],
        "swarm_cap": swarm_cap(config),
        "peers": peers,
        "peer_count": len(peers),
        "imports": sum(1 for e in mind.ledger.entries()
                       if e["event"] == "swarm_import"),
        "exports": sum(1 for e in mind.ledger.entries()
                       if e["event"] == "swarm_export"),
        "decision_outcomes": outcomes,
        "surface": CLAIM_FRAGMENT_SURFACE.surface_id,
        "bands_calibrated": False,
    }
