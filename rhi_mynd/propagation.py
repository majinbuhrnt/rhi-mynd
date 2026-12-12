# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
"""Correction propagation to dependents (pre-2.0, v1.10.0).

Origin: OMNIS value sieve take #2 (2026-12-08) — when a record is
corrected, dependents derived from or corroborated by it must be
found and flagged, not left asserting the corrected-away claim
with full standing. Verified absent at v1.9.0: `correct_claim`
contested only the old fragment; a dependent restating it kept
settled standing and outranked the corrected fact on re-ask
(evidence/correction_propagation_v1100.json).

Dependency edges (all already on the record, plus one explicit):
- ``corroborated_by[].hash`` — this fragment's standing rests in
  part on the source fragment;
- ``merged_into`` — this fragment merged into the source canon,
  and conversely the canon a corrected fragment merged into
  absorbed its content (relation ``merged_canon``);
- ``provenance.depends_on`` — explicit hash list recorded at
  teach/ingest time for summaries and other derived claims
  (``MyndSession.teach(..., depends_on=[...])``);
- loop echoes (``kind`` loop:*) whose tokens are >=80% contained
  in a non-loop fragment — derived restatements with no source
  pointer, matched by containment (best match only).

Propagation is a bounded BFS (depth cap 4) from the corrected
fragment. Each dependent is marked contested (canon dependents
also stale, mirroring the canon_contested pattern), loses settled
standing through the existing contested checks, and carries
``provenance.correction_propagation`` naming the source hash, the
correcting hash, the relation, and the depth. Every flag is
ledgered (``correction_propagated``). Re-propagating the same
correction is idempotent: already-flagged dependents are not
re-ledgered. Re-verification that clears ``contested`` must also
clear the flag (``clear_propagation_flag``) so demotion never
outlives its reason.

Retrieval interaction (retrieval.py): flagged fragments take a
gate-score correction penalty and a correction truth gate demotes
a flagged leader below its correcting fragment when both are
candidates. Both fire only on flagged fragments, so unflagged
corpora rank exactly as before.
"""

from __future__ import annotations

MAX_DEPTH = 4
FLAG_KEY = "correction_propagation"


def dependency_edges(memory) -> dict[str, list[tuple[str, str]]]:
    """source_hash -> [(dependent_hash, relation), ...]."""
    edges: dict[str, list[tuple[str, str]]] = {}

    def add(source: str, dependent: str, relation: str) -> None:
        if not source or not dependent or source == dependent:
            return
        edges.setdefault(source, []).append((dependent, relation))

    for frag in memory.fragments(include_archived=True):
        for corr in frag.corroborated_by or []:
            if isinstance(corr, dict):
                add(str(corr.get("hash") or ""), frag.hash,
                    "corroborated_by")
        if frag.merged_into:
            add(frag.merged_into, frag.hash, "merged_into")
            # The canon absorbed this fragment's content; if the
            # fragment is corrected, the canon is a dependent.
            add(frag.hash, frag.merged_into, "merged_canon")
        prov = frag.provenance or {}
        for dep in prov.get("depends_on") or []:
            add(str(dep), frag.hash, "depends_on")
    # Loop echoes: derived fragments (kind loop:*) carry no
    # source pointer, but an echo restating a fragment is a
    # dependent of it. Edge by token containment: >=80% of the
    # echo's tokens inside a non-loop fragment (best match).
    frags = memory.fragments(include_archived=True)
    by_token: dict[str, list] = {}
    for frag in frags:
        if frag.kind.startswith("loop:"):
            continue
        for tok in set(frag.tokens):
            by_token.setdefault(tok, []).append(frag)
    for frag in frags:
        if not frag.kind.startswith("loop:"):
            continue
        toks = set(frag.tokens)
        if len(toks) < 3:
            continue
        candidates: dict[str, object] = {}
        for tok in toks:
            for cand in by_token.get(tok, []):
                candidates[cand.hash] = cand
        best, best_containment = None, 0.0
        for cand in candidates.values():
            containment = len(toks & set(cand.tokens)) / len(toks)
            if containment > best_containment:
                best, best_containment = cand, containment
        if best is not None and best_containment >= 0.8:
            add(best.hash, frag.hash, "loop_echo")
    return edges


def propagation_flag(fragment) -> dict | None:
    """The correction-propagation flag on a fragment, or None."""
    prov = getattr(fragment, "provenance", None) or {}
    flag = prov.get(FLAG_KEY)
    return flag if isinstance(flag, dict) else None


def clear_propagation_flag(fragment) -> bool:
    """Drop the flag (re-verification). True if one was present."""
    prov = getattr(fragment, "provenance", None)
    if isinstance(prov, dict) and FLAG_KEY in prov:
        prov = dict(prov)
        del prov[FLAG_KEY]
        fragment.provenance = prov
        return True
    return False


def propagate_correction(mind, source_hash: str,
                         correcting_hash: str = "",
                         trigger: str = "owner_correction",
                         max_depth: int = MAX_DEPTH) -> list[dict]:
    """Flag every dependent of a corrected fragment.

    Returns one record per newly flagged dependent:
    {hash, relation, depth, canon}. Ledgered per dependent as
    ``correction_propagated``. Idempotent for the same source.
    The source fragment itself is the caller's to contest.
    """
    edges = dependency_edges(mind.memory)
    flagged: list[dict] = []
    visited = {source_hash}
    frontier = [(source_hash, 0)]
    while frontier:
        current, depth = frontier.pop(0)
        if depth >= max_depth:
            continue
        for dependent_hash, relation in edges.get(current, []):
            if dependent_hash in visited:
                continue
            visited.add(dependent_hash)
            frag = mind.memory.get(dependent_hash)
            if frag is None:
                continue
            frontier.append((dependent_hash, depth + 1))
            existing = propagation_flag(frag)
            if existing and existing.get("source_hash") == source_hash:
                continue  # same correction already propagated here
            was_contested = bool(frag.contested)
            frag.contested = True
            if frag.canon:
                frag.stale = True
            prov = dict(frag.provenance or {})
            prov[FLAG_KEY] = {
                "source_hash": source_hash,
                "correcting_hash": correcting_hash,
                "relation": relation,
                "depth": depth + 1,
                "trigger": trigger,
            }
            frag.provenance = prov
            mind.ledger.append("correction_propagated", {
                "hash": dependent_hash,
                "source_hash": source_hash,
                "correcting_hash": correcting_hash,
                "relation": relation,
                "depth": depth + 1,
                "trigger": trigger,
                "was_contested": was_contested,
                "canon": bool(frag.canon),
            })
            flagged.append({
                "hash": dependent_hash,
                "relation": relation,
                "depth": depth + 1,
                "canon": bool(frag.canon),
            })
    return flagged
