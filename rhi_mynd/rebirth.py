# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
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
- Canon dedup (v0.8.1 Fix 1a): protection also let mediocre
  fragments canonize and near-duplicate canons accumulate (canons
  7 -> 18 in the retention benchmark). At ratification a candidate
  is compared against existing canons with the corroboration
  machinery (word-3-gram Jaccard, research.shingle_overlap,
  threshold canon_dedup_threshold). A near-duplicate candidate
  merges into the existing canon instead of becoming a second
  canon: the canon is re-corroborated (staleness cleared,
  provenance refreshed), the candidate stays in memory at its
  tier with merged_into set, and the merge is ledgered
  (canon_merged). Content is immutable per hash, so a merge
  verdict is permanent while the canon exists (canons are never
  removed).
- Used-survival requirement (v0.8.1 Fix 1b): canonization
  requires at least canon_min_used_survivals (default 1) used
  survivals — survivals in cycles where the fragment was
  retrieved (ACT-R hit) or re-occurred (loop-emission match /
  re-ingest / echo). Passive rarity survival still counts toward
  the survival total but cannot by itself ratify. Measured
  boundary (retention benchmark): the benchmark's 18 canons are
  distinct facts (pairwise shingle overlap < 0.3), each with one
  arrival-cycle used survival (the ingest pulse retrieves the
  just-ingested fragment by its own cues); excluding arrival-
  cycle use dropped canon count to 1 but collapsed recall
  8/20 -> 3/20, because canonization during ingest is
  load-bearing for retention. The Fix 1 canon-count target is
  therefore not met on this benchmark and is reported as such;
  the mechanisms stand (dedup merges true near-duplicates;
  used-survival blocks purely passive canonization), and the
  count target needs a quality-based replacement, not tuning. Canon-eligible
  fragments (corroborated/owner-ratified claims) satisfy the
  requirement through corroboration: external validation is use
  evidence of a stronger kind, and blocking the trust ladder's
  final step would break the research contract. The basis is
  ledgered in canon_ratified. Note on the spec's "unprotected
  used survival" wording: under default config a retrieval hit
  grants protection, so a same-cycle unprotected+retrieved
  survival cannot occur via the retrieval path; the requirement
  is therefore implemented as a used-survival requirement (any
  protection state), which is what stops passive canonization
  while keeping ACT-R hits qualifying, as the spec's own
  "retrieved (ACT-R hit)" wording intends.
- Claim grace (v0.8.1 Fix 2a): uncorroborated claim-tier
  fragments hold a protection floor (treated as protected) for
  up to claim_grace_rebirths (default 5) rebirths after ingest,
  so a claim is not pruned before a corroborating source can
  arrive. Grace expiry is ledgered (claim_grace_expired) and
  normal retention resumes. Grace never canonizes (trust gate
  unchanged) and contested claims never hold grace.
- Provisional canon (v0.8.2, Fix 1 completion): v0.8.1
  verified the retention benchmark's 18 canons are distinct
  facts, each ratified on an arrival-cycle used survival;
  blocking arrival-cycle use collapsed recall 8/20 -> 3/20
  because canonization during ingest is load-bearing for
  retention. Ratification therefore grants provisional canon
  status — full canon behavior (echoes, archive separation,
  prune exemption) so retention is unchanged — and full canon
  is earned by use (retrieval hit, re-occurrence, or
  corroboration re-event) in a rebirth cycle strictly after
  the canonization cycle (canon_confirmed, basis ledgered). A
  provisional not confirmed within canon_provisional_window
  rebirths demotes back to an ordinary fragment (canon flags
  cleared, survivals/used_survivals reset, merges into it
  released, echoes dropped; nothing deleted; canon_demoted).
  Full canons are never demoted by this mechanism.
  canon_provisional_window = 0 disables it (immediate full
  canon = v0.8.1 behavior). Demotion runs at the end of
  execute_rebirth (after this rebirth's prune, so a demoted
  fragment faces selection from the next cycle rather than
  being demoted and pruned in the same breath) and in the
  consolidation pass; both go through
  demote_expired_provisionals. The default window is chosen by
  the retention-benchmark measurement gate in
  docs/V082_BUILD_SPEC.md.
"""

from __future__ import annotations

import math

from .memory import Fragment, SymbolicMemory
from .oct1 import OctState, compute
from .research import shingle_overlap

KEEP_FRACTION = 0.20        # doc 01: keep the rarest 20%
SURVIVOR_STRENGTH_FACTOR = 1.5
CANON_SURVIVALS = 3         # doc 01: ratify at 3+ rebirth survivals
COHERENCE_CUT = 0.7         # doc 18: historical flat cut; superseded
                            # by proportional relief (kept for reference)

# Retrieval-protection defaults (config: retention_protection_*).
DEFAULT_PROTECTION_GRANT = 1.0
DEFAULT_PROTECTION_DECAY = 0.5
DEFAULT_PROTECTION_THRESHOLD = 0.5
# Continuous decay (v1.4.0): protection(t) = grant * exp(-lambda*t).
# lambda = ln(2) reproduces the old x0.5-per-cycle protection values
# at integer cycles exactly (1.0, 0.5, 0.25, ...); what changes is
# that fractional protection now contributes fractionally to prune
# selection and relief instead of a binary protected/unprotected
# cut (see protection_fraction). The v1.0.0 calibration showed the
# binary cut made grant/decay act through one discrete quantity
# (protected cycles), so intermediate retention settings did not
# exist; lambda + fractional contribution is the redesign.
DEFAULT_PROTECTION_LAMBDA = math.log(2.0)
# Proportional-relief defaults (config: relief_*).
DEFAULT_RELIEF_MAX_PASSES = 8
DEFAULT_RELIEF_PROTECTED_EXPONENT = 0.5
# v0.8.1 hardening defaults. Each is settable to a disabling
# value for A/B measurement: claim_grace_rebirths 0 (no grace),
# canon_dedup_threshold > 1.0 (Jaccard never reaches it),
# canon_min_used_survivals 0 (passive canonization restored).
DEFAULT_CLAIM_GRACE_REBIRTHS = 5
DEFAULT_CANON_DEDUP_THRESHOLD = 0.5
DEFAULT_CANON_MIN_USED_SURVIVALS = 1
# Provisional-canon default (v0.8.2): rebirths a provisional
# canon has to earn confirmation through later-cycle use.
# 0 disables the mechanism (immediate full canon).
# Measurement gate (retention benchmark, windows 0/5/10/20):
# no window met the ship criterion (recall >= 8/20 AND
# demotions > 0 AND full canons < 18) — w=5: recall 2/20,
# w=10: recall 6/20, w=20: recall 8/20 but 0 demotions (window
# exceeds the benchmark's 17-rebirth ingest horizon; only 4 of
# 18 canons ever confirm, so demotion during ingest removes
# load-bearing retention). The mechanism therefore ships
# disabled-by-default; see docs/V082_BUILD_SPEC.md.
DEFAULT_CANON_PROVISIONAL_WINDOW = 20


def _rarity_key(frag: Fragment):
    """Rarest first: lowest ingestion count, then strongest, then oldest."""
    return (frag.count, -frag.strength, frag.first_seen_seq)


def _grace_active(frag: Fragment) -> bool:
    """Claim grace (v0.8.1 Fix 2a): an uncorroborated, uncontested
    claim inside its grace window holds a protection floor."""
    return (
        frag.tier == "claim"
        and not frag.contested
        and (frag.grace_rebirths_left or 0) > 0
    )


def _is_protected(frag: Fragment, protection_threshold: float) -> bool:
    """Prune/relief protection: retrieval protection at/over threshold,
    canon-eligible tier (a claim that earned promotion), or an
    active claim-grace window (v0.8.1 Fix 2a)."""
    return (
        frag.protection >= protection_threshold
        or frag.tier == "canon_eligible"
        or _grace_active(frag)
    )


def protection_fraction(frag: Fragment, protection_threshold: float) -> float:
    """How much effective protection a fragment carries, in [0, 1].

    Retrieval protection contributes fractionally across the band
    between half-threshold and threshold:
    clamp(2 * protection / threshold - 1, 0, 1). Protection at or
    above the threshold is full (1.0); protection at or below
    half-threshold is spent (0.0 — residual protection that no
    longer changes selection); between the two it counts
    proportionally. The band is what makes the default
    lambda = ln(2) reproduce the pre-v1.4.0 binary behavior
    exactly at integer cycles: protection values 1.0 and 0.5 map
    to full, 0.25 maps to spent — the old protected/unprotected
    cut — while other lambdas land inside the band and move
    selection continuously. (A plain protection/threshold mapping
    was measured first: at the default lambda it granted a
    semi-protected third survival and retention recall jumped
    8/20 -> 17/20 with canons 18 -> 34 — canonization-by-retrieval
    through the fractional back door. The band mapping is the
    equivalence-preserving form; see docs/BENCHMARKS.md v1.4.0.)
    Canon-eligible tier and active claim grace are earned
    protections and stay full (1.0) — trust/grace semantics do
    not fractionalize. _is_protected(frag, t) is exactly
    protection_fraction(frag, t) >= 1.0.
    """
    if frag.tier == "canon_eligible" or _grace_active(frag):
        return 1.0
    if protection_threshold <= 0.0:
        return 1.0 if frag.protection > 0.0 else 0.0
    return min(1.0, max(0.0, 2.0 * frag.protection / protection_threshold - 1.0))


def _find_merge_target(
    memory: SymbolicMemory,
    candidate: Fragment,
    dedup_threshold: float,
) -> tuple[Fragment, float] | None:
    """Existing canon near-duplicating `candidate`, if any (Fix 1a).

    Word-3-gram Jaccard via research.shingle_overlap — the same
    near-duplicate machinery corroboration uses. Deterministic:
    canons are scanned in hash order and the highest overlap wins
    (ties keep the first, i.e. smallest hash). A threshold > 1.0
    disables dedup (Jaccard never exceeds 1.0).
    """
    best: tuple[Fragment, float] | None = None
    canons = sorted(
        (f for f in memory.fragments() if f.canon and f.hash != candidate.hash),
        key=lambda f: f.hash,
    )
    for canon in canons:
        overlap = shingle_overlap(candidate.tokens, canon.tokens)
        if overlap >= dedup_threshold and (best is None or overlap > best[1]):
            best = (canon, overlap)
    return best


def confirm_provisional_canons(
    memory: SymbolicMemory,
    ledger,
    cycle: int,
) -> list[dict]:
    """Confirm provisional canons used in a later cycle (v0.8.2).

    A provisional canon becomes a full canon when it was used
    (ACT-R retrieval hit, re-occurrence, or corroboration
    re-event — memory.used_basis records which marked it first
    this cycle) in a rebirth cycle strictly after its
    canonization cycle. Use in the canonization cycle itself
    (the arrival-cycle self-retrieval that ratified it) never
    confirms: the cycle guard is strict. Confirmation is
    ledgered (canon_confirmed) with the use basis. Returns the
    confirmation records. Deterministic: fragments are scanned
    in hash order.
    """
    confirmed: list[dict] = []
    provisionals = sorted(
        (f for f in memory.fragments() if f.canon and f.canon_provisional),
        key=lambda f: f.hash,
    )
    for frag in provisionals:
        if not frag.used_this_cycle or cycle <= frag.canon_cycle:
            continue
        basis = frag.used_basis or "retrieval"
        frag.canon_provisional = False
        record = {
            "hash": frag.hash,
            "text": frag.text,
            "basis": basis,
            "canon_cycle": frag.canon_cycle,
            "cycle": cycle,
            "age": cycle - frag.canon_cycle,
        }
        frag.canon_cycle = -1
        ledger.append("canon_confirmed", record)
        confirmed.append(record)
    return confirmed


def demote_expired_provisionals(
    memory: SymbolicMemory,
    ledger,
    cycle: int,
    window: int,
) -> list[dict]:
    """Demote provisional canons past their window (v0.8.2).

    A provisional canon not confirmed within `window` rebirths
    of its canonization cycle demotes back to an ordinary
    fragment: canon flags cleared, survivals and used_survivals
    reset to 0 (canonization must be re-earned), spiral echoes
    dropped (its patterns count directly again), and merges
    into it released (a merged fragment's verdict was permanent
    only while the canon existed). Nothing is deleted; the
    fragment rejoins the spiral and faces selection from the
    next rebirth. Full canons are never demoted. window <= 0
    disables the mechanism. Demotion is ledgered
    (canon_demoted) with age, window, and released merges.
    Returns the demotion records. Deterministic: hash order.
    """
    if window <= 0:
        return []
    demoted: list[dict] = []
    provisionals = sorted(
        (f for f in memory.fragments() if f.canon and f.canon_provisional),
        key=lambda f: f.hash,
    )
    for frag in provisionals:
        age = cycle - frag.canon_cycle
        if age < window:
            continue
        released = sorted(
            f.hash for f in memory.fragments(include_archived=True)
            if f.merged_into == frag.hash
        )
        for other in memory.fragments(include_archived=True):
            if other.merged_into == frag.hash:
                other.merged_into = None
        echoes_dropped = memory.drop_echoes(frag.hash)
        record = {
            "hash": frag.hash,
            "text": frag.text,
            "canon_cycle": frag.canon_cycle,
            "cycle": cycle,
            "age": age,
            "window": window,
            "released_merges": released,
            "echoes_dropped": echoes_dropped,
            "survivals_reset": frag.rebirths_survived,
            "used_survivals_reset": frag.used_survivals,
        }
        frag.canon = False
        frag.canon_provisional = False
        frag.canon_cycle = -1
        frag.rebirths_survived = 0
        frag.used_survivals = 0
        ledger.append("canon_demoted", record)
        demoted.append(record)
    return demoted


def plan_rebirth(
    memory: SymbolicMemory,
    protection_threshold: float = DEFAULT_PROTECTION_THRESHOLD,
) -> tuple[list[Fragment], list[Fragment]]:
    """Decide keep/drop for one rebirth. Returns (keep, drop).

    Canons are always kept and are not part of the prune pool.
    Pool selection is protection-weighted (v1.4.0 continuous
    retention): each pool fragment carries a protection fraction
    p in [0, 1] (protection_fraction). The keep quota generalizes
    the old binary rule: every fully protected fragment (p = 1)
    is kept, and the partially protected remainder contributes
    round(KEEP_FRACTION * U + (1 - KEEP_FRACTION) * sum(p)) more
    survivors (at least one while any partial fragment exists) —
    which reduces exactly to "all protected + rarest
    KEEP_FRACTION of the rest" when every p is 0 or 1, and moves
    continuously between those extremes as protection decays.
    Ordering is by protection-adjusted rarity: effective count =
    count * (1 - p), then the old rarity key. A fully protected
    fragment (retrieval protection at/over threshold,
    canon-eligible tier, or active claim grace) therefore ranks
    ahead of every partially protected one and the quota always
    covers it — selection still may not prune a fragment in the
    cycle it was retrieved, nor while its protection holds; what
    is new is that fading protection now fades the fragment's
    selection priority gradually instead of dropping it off a
    cliff at the threshold.
    """
    fragments = memory.fragments()
    canons = [f for f in fragments if f.canon]
    pool = [f for f in fragments if not f.canon]
    if not pool:
        return canons, []
    fractions = {f.hash: protection_fraction(f, protection_threshold)
                 for f in pool}
    full = sum(1 for p in fractions.values() if p >= 1.0)
    partial = [p for p in fractions.values() if p < 1.0]
    if partial:
        partial_quota = (KEEP_FRACTION * len(partial)
                         + (1.0 - KEEP_FRACTION) * sum(partial))
        keep_n = full + max(1, round(partial_quota))
    else:
        keep_n = full
    keep_n = min(len(pool), keep_n)

    def selection_key(frag: Fragment):
        p = fractions[frag.hash]
        return (frag.count * (1.0 - p),) + _rarity_key(frag)

    ordered = sorted(pool, key=selection_key)
    return canons + ordered[:keep_n], ordered[keep_n:]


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
    contributors are cut deepest and light ones barely. Protection
    shallows the cut fractionally (v1.4.0): the exponent is
    1 - p * (1 - protected_exponent) with p the fragment's
    protection fraction, so a fully protected fragment takes the
    half-depth cut (factor ** protected_exponent) and fading
    protection deepens the cut gradually. Counts floor at 1. If
    scaling cannot reach C <= T (all counts at floor, or passes
    exhausted), relief drops the fragment with the highest
    protection-discounted marginal contribution —
    contribution * (1 - p) — repeating until stable; a fully
    protected fragment's discounted score is 0, so it drops only
    as a ledgered last resort when nothing less protected
    remains (ties at 0 break by raw contribution). Termination:
    every pass either reduces some count or drops a fragment, and
    an empty spiral has C = 0.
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
                p = protection_fraction(frag, protection_threshold)
                if p > 0.0:
                    factor = factor ** (1.0 - p * (1.0 - protected_exponent))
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
        contributions = _marginal_contributions(memory)

        def victim_key(frag: Fragment):
            p = protection_fraction(frag, protection_threshold)
            contribution = contributions.get(frag.hash, 0.0)
            return (contribution * (1.0 - p), contribution, frag.count,
                    len(frag.tokens), frag.last_seen_seq)

        victim = max(spiral, key=victim_key)
        ledger.append(
            "relief_drop",
            {
                "hash": victim.hash,
                "text": victim.text,
                "C_before": state_now.C,
                "relief": "proportional",
                "protected_override": _is_protected(victim, protection_threshold),
                "protection_fraction": round(
                    protection_fraction(victim, protection_threshold), 4),
            },
        )
        memory.prune({f.hash for f in memory.fragments()} - {victim.hash},
                     archived_by="relief_drop")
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
    protection_lambda: float = DEFAULT_PROTECTION_LAMBDA,
    protection_decay: float | None = None,
    relief_max_passes: int = DEFAULT_RELIEF_MAX_PASSES,
    relief_protected_exponent: float = DEFAULT_RELIEF_PROTECTED_EXPONENT,
    claim_grace_rebirths: int = DEFAULT_CLAIM_GRACE_REBIRTHS,
    canon_dedup_threshold: float = DEFAULT_CANON_DEDUP_THRESHOLD,
    canon_min_used_survivals: int = DEFAULT_CANON_MIN_USED_SURVIVALS,
    canon_provisional_window: int = DEFAULT_CANON_PROVISIONAL_WINDOW,
    cycle: int | None = None,
) -> dict:
    """Run one collapse/rebirth cycle. Returns a summary dict.

    Order of operations (framework section 5):
    1. Ledger: collapse_detected (C, M, T, drag).
    2. Start claim-grace windows for newly seen claims (Fix 2a);
       ledger: claim_grace_started.
    3. Plan keep/drop (canons + retrieval-protected + grace-held
       kept; rarest unprotected survive); ledger: rebirth_planned.
    4. Prune; survivors gain a survival and strength; survivals
       in used cycles also gain a used survival (Fix 1b).
    5. Proportional relief until C <= T (scaling, then drops).
    6. Ratify canons at CANON_SURVIVALS survivals with the
       used-survival requirement met; near-duplicate candidates
       merge into the existing canon instead (Fix 1a; ledger:
       canon_merged). Ratification grants provisional canon
       status when canon_provisional_window > 0 (v0.8.2).
    7. Confirm provisional canons used in this cycle (strictly
       after their canonization cycle; ledger: canon_confirmed),
       then demote provisionals past their window (ledger:
       canon_demoted). Age claim-grace windows one rebirth;
       ledger expiries (claim_grace_expired). Clear per-cycle
       use flags.
    8. Decay retrieval protection one cycle.
    9. Ledger: rebirth_complete with the post-rebirth OCT state.

    `cycle` is this rebirth's cycle index (1-based count of
    rebirths executed). RhiMynd passes its persisted counter;
    direct callers may omit it, in which case it is derived
    from the ledger's rebirth_complete count + 1.
    """
    if cycle is None:
        cycle = 1 + sum(
            1 for e in ledger.entries() if e["event"] == "rebirth_complete"
        )
    ledger.append(
        "collapse_detected",
        {"C": oct_state.C, "M": oct_state.M, "T": oct_state.threshold, "drag": oct_state.drag},
    )

    # Claim grace (v0.8.1 Fix 2a): a claim's window starts at the
    # first rebirth after its ingest. Contested claims never start
    # one (held for owner/trusted resolution by design).
    grace_started: list[str] = []
    grace_expired: list[str] = []
    if claim_grace_rebirths > 0:
        for frag in memory.fragments():
            if (
                frag.tier == "claim"
                and not frag.contested
                and frag.grace_rebirths_left is None
            ):
                frag.grace_rebirths_left = int(claim_grace_rebirths)
                grace_started.append(frag.hash)
                ledger.append(
                    "claim_grace_started",
                    {
                        "hash": frag.hash,
                        "text": frag.text,
                        "rebirths": int(claim_grace_rebirths),
                    },
                )
    # A claim contested mid-window loses grace immediately
    # (contested claims are held for owner/trusted resolution, not
    # corroboration). Revoke before planning so the revocation is
    # ledgered even if the now-unprotected claim is pruned by
    # this same rebirth.
    for frag in memory.fragments():
        if (
            frag.tier == "claim"
            and frag.contested
            and (frag.grace_rebirths_left or 0) > 0
        ):
            frag.grace_rebirths_left = 0
            grace_expired.append(frag.hash)
            ledger.append(
                "claim_grace_expired",
                {"hash": frag.hash, "text": frag.text, "reason": "contested"},
            )

    keep, drop = plan_rebirth(memory, protection_threshold)
    keep_hashes = {f.hash for f in keep}
    protected_kept = sorted(
        f.hash for f in keep
        if not f.canon and f.protection >= protection_threshold
    )
    grace_kept = sorted(
        f.hash for f in keep if not f.canon and _grace_active(f)
    )
    # v1.4.0: kept fragments whose protection was fractional
    # (0 < p < 1) at planning time — evidence the continuous
    # contribution actually engaged.
    fractional_kept = sorted(
        f.hash for f in keep
        if not f.canon
        and 0.0 < protection_fraction(f, protection_threshold) < 1.0
    )
    ledger.append(
        "rebirth_planned",
        {
            "keep": sorted(keep_hashes),
            "drop": sorted(f.hash for f in drop),
            "keep_count": len(keep),
            "drop_count": len(drop),
            "protected_kept": protected_kept,
            "grace_kept": grace_kept,
            "fractional_kept": fractional_kept,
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
    merged_canons: list[dict] = []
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
        # Used-survival accounting (v0.8.1 Fix 1b): a survival in
        # a cycle where the fragment was retrieved or re-occurred
        # is evidence of use; passive presence is not. (Arrival-
        # cycle self-retrieval counts: excluding it was measured
        # to collapse retention-benchmark recall 8/20 -> 3/20,
        # because canonization during ingest is load-bearing for
        # retention — see docs/BENCHMARKS.md v0.8.1 notes.)
        if frag.used_this_cycle:
            frag.used_survivals += 1
        # Research trust gate (v0.8): web-derived fragments ratify
        # only once corroborated/owner-ratified (tier canon_eligible).
        # Claim-tier and contested fragments accrue survivals but are
        # never canonized by rebirth; canon is never silently
        # overwritten or joined by uncorroborated web content.
        if frag.tier == "claim" or frag.contested:
            continue
        if frag.merged_into is not None:
            # Already merged into an existing canon (Fix 1a):
            # content is immutable, so the verdict stands.
            continue
        if frag.rebirths_survived < CANON_SURVIVALS:
            continue
        # Used-survival requirement (Fix 1b): passive rarity
        # survival alone no longer ratifies. Canon-eligible
        # fragments meet the requirement through corroboration —
        # external validation is stronger use evidence than a
        # retrieval hit, and the trust ladder's final step must
        # stay climbable (research contract).
        used_ok = (
            canon_min_used_survivals <= 0
            or frag.used_survivals >= canon_min_used_survivals
            or frag.tier == "canon_eligible"
        )
        if not used_ok:
            continue
        # Canon dedup (Fix 1a): a near-duplicate of an existing
        # canon merges into it instead of becoming a second canon.
        merge = _find_merge_target(memory, frag, canon_dedup_threshold)
        if merge is not None:
            canon, overlap = merge
            cleared_stale = canon.stale
            canon.stale = False
            canon.corroborated_by.append({
                "via": "canon_merge",
                "candidate_hash": frag.hash,
                "overlap": overlap,
            })
            # A merge is a corroboration re-event (v0.8.2): it
            # counts as use for provisional-canon confirmation.
            # The strict cycle guard in confirm_provisional_canons
            # keeps a same-cycle merge from confirming a canon
            # ratified in this very rebirth.
            memory.mark_used([canon.hash], basis="corroboration")
            frag.merged_into = canon.hash
            entry = ledger.append(
                "canon_merged",
                {
                    "candidate_hash": frag.hash,
                    "candidate_text": frag.text,
                    "canon_hash": canon.hash,
                    "overlap": overlap,
                    "cleared_stale": cleared_stale,
                    "survivals": frag.rebirths_survived,
                    "used_survivals": frag.used_survivals,
                },
            )
            # Merge counts as re-corroboration: refresh the
            # canon's provenance clock so the staleness pass
            # measures age from the merge, mirroring
            # research._recorroborate_canon. The timestamp comes
            # from the ledger entry just written (logical time
            # of the record), not a fresh wall-clock read.
            if canon.provenance is not None:
                canon.provenance["fetched_at"] = entry["ts"]
                canon.provenance["fetched_seq"] = entry["seq"]
                canon.provenance["last_corroborated_by"] = (
                    f"canon_merge:{frag.hash}"
                )
            merged_canons.append(
                {"candidate": frag.hash, "canon": canon.hash}
            )
            continue
        frag.canon = True
        # Provisional canon (v0.8.2): ratification grants full
        # canon behavior immediately (retention during the
        # fragile window is unchanged), but full canon status
        # is earned by use in a strictly later cycle. Window 0
        # restores immediate full canon (v0.8.1 behavior).
        provisional = canon_provisional_window > 0
        frag.canon_provisional = provisional
        frag.canon_cycle = cycle if provisional else -1
        new_canons.append(frag)
        if canon_min_used_survivals <= 0:
            basis = "survivals_only"
        elif frag.used_survivals >= canon_min_used_survivals:
            basis = "used_survival"
        else:
            basis = "corroboration"
        ledger.append(
            "canon_ratified",
            {
                "hash": frag.hash,
                "text": frag.text,
                "survivals": frag.rebirths_survived,
                # Ratification basis (Fix 1b): why the survival
                # evidence was sufficient.
                "used_survivals": frag.used_survivals,
                "min_used_survivals": canon_min_used_survivals,
                "basis": basis,
                # Provisional canon (v0.8.2): status granted and
                # the rebirth-cycle index it was granted in.
                "provisional": provisional,
                "cycle": cycle,
                # Web-derived canons carry their fetch provenance
                # into the canon record (staleness decay reads it).
                **({"tier": frag.tier, "provenance": dict(frag.provenance)}
                   if frag.provenance is not None else {}),
            },
        )

    # Provisional canon (v0.8.2): confirm provisionals used in
    # this cycle (strictly after their canonization cycle — the
    # arrival-cycle use that ratified them never confirms), then
    # demote provisionals whose window has elapsed. Demotion
    # runs after this rebirth's prune: a demoted fragment
    # rejoins the spiral and faces selection from the next
    # rebirth, so demotion is never a same-breath deletion.
    confirmed_canons = confirm_provisional_canons(memory, ledger, cycle)
    demoted_canons = demote_expired_provisionals(
        memory, ledger, cycle, canon_provisional_window)

    # Claim grace aging (v0.8.1 Fix 2a): each rebirth consumes one
    # grace cycle for surviving claims. Window expiry is ledgered;
    # normal retention applies from the next rebirth. Contested
    # revocation happens before planning (above). Promoted claims
    # leave the claim tier, so their grace simply stops applying —
    # promotion is ledgered by research (claim_promoted).
    for frag in memory.fragments():
        if frag.tier != "claim" or frag.contested:
            continue
        if frag.grace_rebirths_left is None or frag.grace_rebirths_left <= 0:
            continue
        frag.grace_rebirths_left -= 1
        if frag.grace_rebirths_left == 0:
            grace_expired.append(frag.hash)
            ledger.append(
                "claim_grace_expired",
                {"hash": frag.hash, "text": frag.text,
                 "reason": "window_elapsed"},
            )

    # Per-cycle use flags are consumed by this rebirth (Fix 1b):
    # use evidence attaches to the cycle in which it happened.
    memory.clear_used_cycle()

    # Retrieval protection decays one cycle per rebirth under
    # exp(-lambda*t) (v1.4.0): a fragment retrieved this pulse was
    # protected through this rebirth at full grant; without fresh
    # retrieval its protection fraction fades continuously. At
    # the default lambda = ln(2) the values match the old x0.5
    # decay at integer cycles (1.0 -> 0.5 -> 0.25), so full
    # protection still spans two cycles and canon (3 survivals)
    # still requires at least one survival without full
    # protection. The legacy protection_decay factor, when
    # passed, maps to lambda = -ln(factor). See
    # docs/BENCHMARKS.md (v1.4.0 lambda sweep).
    if protection_decay is not None:
        lam = -math.log(protection_decay) if protection_decay > 0.0 else 700.0
    else:
        lam = protection_lambda
    protection_decayed = memory.decay_protection_lambda(lam)

    post = compute(memory.pattern_counts(), threshold, require_drag)
    summary = {
        "kept": sorted(f.hash for f in memory.fragments()),
        "dropped": sorted(f.hash for f in dropped),
        "relief_dropped": sorted(f.hash for f in relief_dropped),
        "new_canons": [f.hash for f in new_canons],
        "merged_canons": merged_canons,
        # Provisional canon (v0.8.2): this cycle's confirmations
        # and demotions, with the cycle index they ran in.
        "cycle": cycle,
        "confirmed_canons": [r["hash"] for r in confirmed_canons],
        "demoted_canons": [r["hash"] for r in demoted_canons],
        "grace_started": sorted(grace_started),
        "grace_expired": sorted(grace_expired),
        "grace_kept": grace_kept,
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
