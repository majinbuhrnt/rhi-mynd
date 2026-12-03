"""C7 — Rebirth + canon engine.

Framework: RHI Mynd Working Framework v0.2, section 5.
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
  2026-12-02): after the heredity prune, proportional relief scales
  survivor counts down until C <= T — each fragment's cut deepens
  with its share of the coherence load, so the heaviest contributors
  bear the most relief instead of one uniform cut (v0.8.0, spec
  section 6; replaces doc 18's flat x0.7 coherence cut). If scaling
  to the floor still leaves C > T, relief drops the heaviest
  unprotected spiral fragment until C <= T or the spiral is empty.
  A fragment that alone busts the coherence budget is refused
  (ledgered), never silently kept. Relief drops grant no survivals.
- Retrieval protection (v0.8.0 retention fix, spec section 6): a
  fragment returned by ACT-R retrieval above threshold gains
  protection (memory.grant_protection). Protected fragments are
  exempt from the heredity prune and from relief drops (last-resort
  override only, ledgered) while protection holds; protection
  decays by a fixed factor each rebirth cycle, so retrieval
  practice — not mere age — is what carries a fragment toward
  canon. This answers the v0.7.0 benchmark finding (memory recall
  2/20, loss storage-side: rarity ordering alone penalized new
  fragments against strength-boosted incumbents).
"""

from __future__ import annotations

import math

from .memory import Fragment, SymbolicMemory
from .oct1 import OctState, compute

KEEP_FRACTION = 0.20        # doc 01: keep the rarest 20%
SURVIVOR_STRENGTH_FACTOR = 1.5
CANON_SURVIVALS = 3         # doc 01: ratify at 3+ rebirth survivals
COHERENCE_CUT = 0.7         # doc 18: historical flat cut; superseded
                            # by proportional relief (kept for reference)

# Retrieval-protection defaults (config: retention_protection_*).
DEFAULT_PROTECTION_GRANT = 1.0
DEFAULT_PROTECTION_DECAY = 0.5
DEFAULT_PROTECTION_THRESHOLD = 0.5
# Proportional-relief defaults (config: relief_*).
DEFAULT_RELIEF_MAX_PASSES = 8
DEFAULT_RELIEF_PROTECTED_EXPONENT = 0.5


def _rarity_key(frag: Fragment):
    """Rarest first: lowest ingestion count, then strongest, then oldest."""
    return (frag.count, -frag.strength, frag.first_seen_seq)


def _is_protected(frag: Fragment, protection_threshold: float) -> bool:
    """Prune/relief protection: retrieval protection at/over threshold,
    or canon-eligible tier (a claim that earned promotion)."""
    return frag.protection >= protection_threshold or frag.tier == "canon_eligible"


def plan_rebirth(
    memory: SymbolicMemory,
    protection_threshold: float = DEFAULT_PROTECTION_THRESHOLD,
) -> tuple[list[Fragment], list[Fragment]]:
    """Decide keep/drop for one rebirth. Returns (keep, drop).

    Canons are always kept and are not part of the prune pool.
    Retrieval-protected fragments (protection >= threshold) are
    also kept unconditionally — selection may not prune a fragment
    in the cycle it was retrieved, nor while its protection holds.
    Canon-eligible fragments (claims that earned promotion through
    corroboration or owner ratification) are kept the same way:
    promotion is earned survival, and pruning a promoted claim
    before it can accrue the survivals canonization requires would
    make the trust ladder unclimbable (research benchmark, v0.8.0).
    From the remaining unprotected pool, the rarest KEEP_FRACTION
    survive (at least one, if that pool is non-empty).
    """
    fragments = memory.fragments()
    canons = [f for f in fragments if f.canon]
    pool = [f for f in fragments if not f.canon]
    protected = [f for f in pool if _is_protected(f, protection_threshold)]
    unprotected = [f for f in pool if not _is_protected(f, protection_threshold)]
    if not unprotected:
        return canons + protected, []
    ordered = sorted(unprotected, key=_rarity_key)
    keep_n = max(1, round(KEEP_FRACTION * len(ordered)))
    keep = canons + protected + ordered[:keep_n]
    drop = ordered[keep_n:]
    return keep, drop


def _marginal_contributions(memory: SymbolicMemory) -> dict[str, float]:
    """Spiral fragment hash -> C reduction if that fragment vanished.

    C is a sum of squared pattern tallies, so a fragment's marginal
    contribution is C minus C recomputed with its counts removed
    from its patterns. Canon echoes are not spiral fragments and
    are never scaled or dropped; they only enter through the
    tallies. Deterministic: pure arithmetic over current tallies.
    """
    tallies = memory.pattern_counts()
    total_c = float(sum(v * v for v in tallies.values()))
    contributions: dict[str, float] = {}
    for frag in memory.fragments():
        if frag.canon:
            continue
        reduced = dict(tallies)
        for pat in memory.patterns_of(frag):
            if pat in reduced:
                reduced[pat] -= frag.count
                if reduced[pat] <= 0:
                    del reduced[pat]
        without = float(sum(v * v for v in reduced.values()))
        contributions[frag.hash] = total_c - without
    return contributions


def _proportional_relief(
    memory: SymbolicMemory,
    ledger,
    threshold: float,
    require_drag: bool,
    protection_threshold: float,
    max_passes: int,
    protected_exponent: float,
) -> tuple[list[Fragment], int, int]:
    """Relieve collapse proportionally. Returns (dropped, scaled, passes).

    Scaling passes: the uniform factor that would exactly relieve
    continuous counts is sqrt(T / C) (C is quadratic in counts).
    Each spiral fragment's factor deepens with its share of the
    marginal coherence load — factor ** (0.5 + share) — so heavy
    contributors are cut deepest and light ones barely; protected
    fragments take a half-depth cut (factor ** protected_exponent)
    so canon-echo load cannot crowd out recently used fragments.
    Counts floor at 1. If scaling cannot reach C <= T (all counts
    at floor, or passes exhausted), relief drops the heaviest
    unprotected fragment by marginal contribution, repeating until
    stable; protected fragments drop only as a ledgered last
    resort when nothing unprotected remains. Termination: every
    pass either reduces some count or drops a fragment, and an
    empty spiral has C = 0.
    """
    relief_dropped: list[Fragment] = []
    scaled_total = 0
    passes = 0
    state_now = compute(memory.pattern_counts(), threshold, require_drag)
    while state_now.collapsed:
        spiral = [f for f in memory.fragments() if not f.canon]
        if not spiral:
            break
        scalable = [f for f in spiral if f.count > 1]
        if scalable and passes < max_passes and state_now.C > 0:
            passes += 1
            contributions = _marginal_contributions(memory)
            total = sum(contributions.values()) or 1.0
            scale = math.sqrt(threshold / state_now.C) if threshold > 0 else 0.0
            changed = 0
            for frag in scalable:
                share = contributions.get(frag.hash, 0.0) / total
                factor = scale ** (0.5 + share)
                if _is_protected(frag, protection_threshold):
                    factor = factor ** protected_exponent
                new_count = max(1, int(frag.count * factor))
                if new_count == frag.count:
                    new_count = frag.count - 1
                if new_count != frag.count:
                    frag.count = new_count
                    changed += 1
            scaled_total += changed
            state_now = compute(memory.pattern_counts(), threshold, require_drag)
            if changed:
                continue
        unprotected = [f for f in spiral if not _is_protected(f, protection_threshold)]
        pool = unprotected if unprotected else spiral
        contributions = _marginal_contributions(memory)
        victim = max(
            pool,
            key=lambda f: (
                contributions.get(f.hash, 0.0), f.count,
                len(f.tokens), f.last_seen_seq,
            ),
        )
        ledger.append(
            "relief_drop",
            {
                "hash": victim.hash,
                "text": victim.text,
                "C_before": state_now.C,
                "relief": "proportional",
                "protected_override": _is_protected(victim, protection_threshold),
            },
        )
        memory.prune({f.hash for f in memory.fragments()} - {victim.hash})
        relief_dropped.append(victim)
        state_now = compute(memory.pattern_counts(), threshold, require_drag)
    if passes or relief_dropped:
        ledger.append(
            "proportional_relief",
            {
                "passes": passes,
                "scaled": scaled_total,
                "dropped": sorted(f.hash for f in relief_dropped),
                "post_C": state_now.C,
            },
        )
    return relief_dropped, scaled_total, passes


def execute_rebirth(
    memory: SymbolicMemory,
    ledger,
    oct_state: OctState,
    threshold: float,
    require_drag: bool = False,
    protection_threshold: float = DEFAULT_PROTECTION_THRESHOLD,
    protection_decay: float = DEFAULT_PROTECTION_DECAY,
    relief_max_passes: int = DEFAULT_RELIEF_MAX_PASSES,
    relief_protected_exponent: float = DEFAULT_RELIEF_PROTECTED_EXPONENT,
) -> dict:
    """Run one collapse/rebirth cycle. Returns a summary dict.

    Order of operations (framework section 5):
    1. Ledger: collapse_detected (C, M, T, drag).
    2. Plan keep/drop (canons + retrieval-protected kept; rarest
       unprotected survive); ledger: rebirth_planned.
    3. Prune; survivors gain a survival and strength.
    4. Proportional relief until C <= T (scaling, then drops).
    5. Ratify canons at CANON_SURVIVALS survivals (dedup by content hash).
    6. Decay retrieval protection one cycle.
    7. Ledger: rebirth_complete with the post-rebirth OCT state.
    """
    ledger.append(
        "collapse_detected",
        {"C": oct_state.C, "M": oct_state.M, "T": oct_state.threshold, "drag": oct_state.drag},
    )
    keep, drop = plan_rebirth(memory, protection_threshold)
    keep_hashes = {f.hash for f in keep}
    protected_kept = sorted(
        f.hash for f in keep
        if not f.canon and f.protection >= protection_threshold
    )
    ledger.append(
        "rebirth_planned",
        {
            "keep": sorted(keep_hashes),
            "drop": sorted(f.hash for f in drop),
            "keep_count": len(keep),
            "drop_count": len(drop),
            "protected_kept": protected_kept,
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

    # Proportional relief (v0.8.0): scale survivor counts down in
    # proportion to coherence-load share until C <= T, dropping
    # only when scaling reaches the floor. Replaces the flat x0.7
    # coherence cut + heaviest-drop loop.
    relief_dropped, relief_scaled, relief_passes = _proportional_relief(
        memory, ledger, threshold, require_drag,
        protection_threshold, relief_max_passes, relief_protected_exponent,
    )

    new_canons: list[Fragment] = []
    for frag in memory.fragments():
        if frag.canon or not selection_pressure:
            continue
        # Protected survivals count: use-based survival is
        # selection pressure (the plan kept this fragment while
        # dropping others). With the default decay a fragment
        # gets two protected cycles, so canon still requires at
        # least one survival beyond the retrieval-guaranteed
        # cycle — use plus selection, not use alone.
        frag.rebirths_survived += 1
        frag.strength *= SURVIVOR_STRENGTH_FACTOR
        # Research trust gate (v0.8): web-derived fragments ratify
        # only once corroborated/owner-ratified (tier canon_eligible).
        # Claim-tier and contested fragments accrue survivals but are
        # never canonized by rebirth; canon is never silently
        # overwritten or joined by uncorroborated web content.
        if frag.tier == "claim" or frag.contested:
            continue
        if frag.rebirths_survived >= CANON_SURVIVALS:
            frag.canon = True
            new_canons.append(frag)
            ledger.append(
                "canon_ratified",
                {
                    "hash": frag.hash,
                    "text": frag.text,
                    "survivals": frag.rebirths_survived,
                    # Web-derived canons carry their fetch provenance
                    # into the canon record (staleness decay reads it).
                    **({"tier": frag.tier, "provenance": dict(frag.provenance)}
                       if frag.provenance is not None else {}),
                },
            )

    # Retrieval protection decays one cycle per rebirth: a fragment
    # retrieved this pulse was protected through this rebirth at
    # full grant; without fresh retrieval it fades below threshold
    # after two cycles at the default decay (1.0 -> 0.5 -> 0.25),
    # so canon (3 survivals) always requires at least one
    # unprotected survival. Decay >= ~0.71 would grant three
    # protected cycles and canonize by retrieval alone — measured
    # canonization-by-default; see docs/BENCHMARKS.md.
    protection_decayed = memory.decay_protection(protection_decay)

    post = compute(memory.pattern_counts(), threshold, require_drag)
    summary = {
        "kept": sorted(f.hash for f in memory.fragments()),
        "dropped": sorted(f.hash for f in dropped),
        "relief_dropped": sorted(f.hash for f in relief_dropped),
        "new_canons": [f.hash for f in new_canons],
        "selection_pressure": selection_pressure,
        "echoes_cleared": echoes_cleared,
        # Historical key: fragments whose counts relief adjusted.
        "coherence_cut_adjusted": relief_scaled,
        "relief_scaled": relief_scaled,
        "relief_passes": relief_passes,
        "protected_kept": protected_kept,
        "protection_decayed": protection_decayed,
        "post_oct": post.to_json(),
    }
    ledger.append("rebirth_complete", summary)
    return summary
