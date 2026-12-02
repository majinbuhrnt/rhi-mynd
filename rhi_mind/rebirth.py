"""C7 — Rebirth + canon engine.

Framework: RHI-MIND Working Framework v0.2, section 5.
Sources: Batch 4 doc 01 (cleanest collapse/rebirth loop; keep rarest 20%,
strengthen survivors, ratify a canon at 3+ rebirth survivals), doc 02
(canon governance narrative: constitution not goal; archive vs spiral),
doc 18 (coherence cut). The v12 fork ruling (Q12, 2026-12-02) takes
doc 01's loop and canon idea only.

Defects from the chain that this rewrite fixes:
- Duplicate ratification: the chain compared raw text against numbered
  "FCANON_nnnn: ..." strings, which never match, ratifying the same
  content thousands of times. Here a canon is identified by content hash;
  one fragment exists per hash, so identical content ratifies once.
- Random-drop rebirth (doc 18): replaced by rarity-preferring prune.
  Rarity is the heredity mechanism — what survives collapse is what was
  rare, not what was common.

Rules:
- Canons are never pruned (archive vs spiral: collapse prunes the spiral,
  never the archive). Canon fragments stay in memory, exempt from prune,
  patterns still counted.
- Canon numbering is unresolved in the archive (framework Q1, still B's
  call), so canons are cited by content hash, not by number.
- Ledger before action: the collapse and the rebirth plan are written to
  the provenance ledger before pruning; the outcome is written after.
- Heredity requires selection: survivals count only when the heredity
  prune actually drops something (demo failure, 2026-12-02).
- Rebirth must always be able to relieve collapse (third demo failure,
  2026-12-02): after the heredity prune, survivors take a coherence cut
  (counts x0.7, floor 1 — doc 18's cut translated into OCT-1 terms,
  since counts are what C is made of). If C still exceeds T, a relief
  phase drops the heaviest spiral fragment until C <= T or the spiral
  is empty. A fragment that alone busts the coherence budget is refused
  (ledgered), never silently kept. Relief drops grant no survivals.
"""

from __future__ import annotations

from .memory import Fragment, SymbolicMemory
from .oct1 import OctState, compute

KEEP_FRACTION = 0.20        # doc 01: keep the rarest 20%
SURVIVOR_STRENGTH_FACTOR = 1.5
CANON_SURVIVALS = 3         # doc 01: ratify at 3+ rebirth survivals
COHERENCE_CUT = 0.7         # doc 18: coherence cut x0.7, applied to counts


def _rarity_key(frag: Fragment):
    """Rarest first: lowest ingestion count, then strongest, then oldest."""
    return (frag.count, -frag.strength, frag.first_seen_seq)


def plan_rebirth(memory: SymbolicMemory) -> tuple[list[Fragment], list[Fragment]]:
    """Decide keep/drop for one rebirth. Returns (keep, drop).

    Canons are always kept and are not part of the prune pool. From the
    pool, the rarest KEEP_FRACTION survive (at least one, if the pool is
    non-empty).
    """
    fragments = memory.fragments()
    canons = [f for f in fragments if f.canon]
    pool = [f for f in fragments if not f.canon]
    if not pool:
        return canons, []
    ordered = sorted(pool, key=_rarity_key)
    keep_n = max(1, round(KEEP_FRACTION * len(ordered)))
    keep = canons + ordered[:keep_n]
    drop = ordered[keep_n:]
    return keep, drop


def execute_rebirth(
    memory: SymbolicMemory,
    ledger,
    oct_state: OctState,
    threshold: float,
    require_drag: bool = False,
) -> dict:
    """Run one collapse/rebirth cycle. Returns a summary dict.

    Order of operations (framework section 5):
    1. Ledger: collapse_detected (C, M, T, drag).
    2. Plan keep/drop; ledger: rebirth_planned.
    3. Prune; survivors gain a survival and strength.
    4. Ratify canons at CANON_SURVIVALS survivals (dedup by content hash).
    5. Ledger: rebirth_complete with the post-rebirth OCT state.
    """
    ledger.append(
        "collapse_detected",
        {"C": oct_state.C, "M": oct_state.M, "T": oct_state.threshold, "drag": oct_state.drag},
    )
    keep, drop = plan_rebirth(memory)
    keep_hashes = {f.hash for f in keep}
    ledger.append(
        "rebirth_planned",
        {
            "keep": sorted(keep_hashes),
            "drop": sorted(f.hash for f in drop),
            "keep_count": len(keep),
            "drop_count": len(drop),
        },
    )

    dropped = memory.prune(keep_hashes)
    echoes_cleared = memory.clear_echoes()

    # Heredity requires selection: a survival counts only when the rebirth
    # actually dropped something. A prune that drops nothing (sole
    # fragment, pool within the keep quota) is not a selection event and
    # must not ratify canons by default (demo failure, 2026-12-02: the
    # hammered common phrase canonized itself through trivial survivals).
    selection_pressure = len(dropped) > 0

    # Coherence cut (doc 18): survivors' counts scale down so rebirth
    # relieves load, not just membership. Floor 1: a survivor keeps at
    # least one occurrence of itself.
    cut_adjusted = 0
    for frag in memory.fragments():
        if frag.canon:
            continue
        new_count = max(1, int(frag.count * COHERENCE_CUT))
        if new_count != frag.count:
            frag.count = new_count
            cut_adjusted += 1

    # Relief phase: if C still exceeds T, drop the heaviest spiral
    # fragment until stable. Guarantees termination: each iteration
    # removes one fragment, and an empty spiral has C = 0.
    relief_dropped: list[Fragment] = []
    state_now = compute(memory.pattern_counts(), threshold, require_drag)
    while state_now.collapsed:
        spiral = [f for f in memory.fragments() if not f.canon]
        if not spiral:
            break
        heaviest = max(spiral, key=lambda f: (f.count, len(f.tokens), f.last_seen_seq))
        ledger.append(
            "relief_drop",
            {"hash": heaviest.hash, "text": heaviest.text, "C_before": state_now.C},
        )
        memory.prune({f.hash for f in memory.fragments()} - {heaviest.hash})
        relief_dropped.append(heaviest)
        state_now = compute(memory.pattern_counts(), threshold, require_drag)

    new_canons: list[Fragment] = []
    for frag in memory.fragments():
        if frag.canon or not selection_pressure:
            continue
        frag.rebirths_survived += 1
        frag.strength *= SURVIVOR_STRENGTH_FACTOR
        if frag.rebirths_survived >= CANON_SURVIVALS:
            frag.canon = True
            new_canons.append(frag)
            ledger.append(
                "canon_ratified",
                {
                    "hash": frag.hash,
                    "text": frag.text,
                    "survivals": frag.rebirths_survived,
                },
            )

    post = compute(memory.pattern_counts(), threshold, require_drag)
    summary = {
        "kept": sorted(f.hash for f in memory.fragments()),
        "dropped": sorted(f.hash for f in dropped),
        "relief_dropped": sorted(f.hash for f in relief_dropped),
        "new_canons": [f.hash for f in new_canons],
        "selection_pressure": selection_pressure,
        "echoes_cleared": echoes_cleared,
        "coherence_cut_adjusted": cut_adjusted,
        "post_oct": post.to_json(),
    }
    ledger.append("rebirth_complete", summary)
    return summary
