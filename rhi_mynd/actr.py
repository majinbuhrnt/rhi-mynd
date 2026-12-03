"""C3 — ACT-R declarative memory: activation and retrieval.

Framework: RHI Mynd Working Framework v0.2, section 2 (C3). Chunks are
C1 fragments (slots = tokens). Activation follows ACT-R's shape:

    A_i = B_i + S_i
    B_i = ln( sum_j (now - t_j + 1) ^ -d )     base-level (recency/frequency)
    S_i = sum over cue tokens of max(0, cosine(cue, chunk))   spreading

Occurrence times t_j come from the provenance ledger's input events —
real history, not asserted history. Time is logical (ledger sequence
numbers), so runs reproduce exactly; wall-clock time would make
activation values unrepeatable. Decay d = 0.5 (ACT-R standard).
Retrieval returns chunks above threshold, ranked by activation.

Retrieval practice (v0.8.0 retention fix): ACT-R base-level
learning counts retrievals as occurrences alongside presentations
— a chunk that is successfully retrieved is rehearsed, and its
base level rises. occurrence_times therefore also counts the
hits of ledgered `retrieval` / `host_query` events. Without this,
a fact presented once decays below threshold on ledger age alone
no matter how relevant the cues, and retention protection (C7)
would preserve fragments retrieval can never reach.

Fan effect (same fix, textbook ACT-R): associative strength
S_ji = S - ln(fan_j), where fan_j is the number of chunks cue j
is associated with. Generic cues (and generic chunks built from
them) spread thin; specific cues spread strong. Without the fan
term, hash-embedding cosine noise gives frequent generic
fragments free spreading activation on every query, they are
retrieved every pulse, and retrieval practice compounds into a
monopoly that crowds out specific memories. Fan weighting is
what makes retrieval practice safe.

Partial matching (same fix, textbook ACT-R): a chunk that does
not match a cue takes a penalty proportional to the mismatch,
P * (1 - sim). ACT-R retrieval candidates must match the cue
slots; without a mismatch penalty every chunk is a candidate
for every query, base-level frequency alone decides, and the
first fragments ever retrieved monopolize retrieval forever
(observed: single-presentation facts stuck at rank 6-12 behind
fragments with 47-84 rehearsal occurrences). The penalty makes
cue relevance a condition of retrieval, as in ACT-R.

Honest scope: this is ACT-R's declarative activation core. No procedural
compilation, no partial matching beyond embedding similarity, no
latency modeling. Activation variance over chunks feeds 9D.
"""

from __future__ import annotations

import math
import statistics

from . import embed as embed_mod
from .memory import Fragment, SymbolicMemory, content_hash

DECAY = 0.5
DEFAULT_THRESHOLD = -1.0
# ACT-R associative-strength scale S in S_ji = S - ln(fan_j).
# 2.0 is the standard ACT-R default order (S ~ 1.5-2.5).
SPREAD_S = 2.0
# ACT-R partial-matching penalty P: activation lost per cue the
# chunk does not match, scaled by (1 - sim). P ~ 1.0 standard.
MISMATCH_PENALTY = 1.0
# Staleness decay (v0.8 research): a stale web-derived canon's
# activation takes an additive log-penalty, ln(factor), so a factor
# of 0.5 costs ~0.69 activation — down-weighted in ranking and
# nearer the retrieval threshold, never excluded outright.
DEFAULT_STALE_FACTOR = 0.5


def occurrence_times(ledger) -> dict[str, list[int]]:
    """Fragment hash -> ledger seqs of its occurrences.

    Occurrences are presentations (input events) plus successful
    retrievals (hits of retrieval / host_query events): ACT-R
    base-level learning treats retrieval as rehearsal, so a used
    memory stays reachable. Both sources are ledger history, so
    activation stays deterministic.
    """
    times: dict[str, list[int]] = {}
    for entry in ledger.entries():
        if entry["event"] == "input":
            h = content_hash(entry["data"].get("text", ""))
            times.setdefault(h, []).append(int(entry["seq"]))
        elif entry["event"] in ("retrieval", "host_query"):
            for hit in entry["data"].get("hits", []):
                h = hit.get("hash")
                if h:
                    times.setdefault(h, []).append(int(entry["seq"]))
    return times


def base_level(times: list[int], now: int, decay: float = DECAY) -> float:
    if not times:
        return float("-inf")
    total = sum((now - t + 1) ** -decay for t in times)
    return math.log(total)


def cue_fans(memory: SymbolicMemory, cues: list[str]) -> dict[str, int]:
    """Cue -> fan: how many active fragments contain the cue token.

    Token containment is the association relation (chunks are
    token-slotted); fan drives the ACT-R fan effect in spreading.
    """
    fans = {cue: 0 for cue in cues}
    for frag in memory.fragments():
        toks = set(frag.tokens)
        for cue in cues:
            if cue in toks:
                fans[cue] += 1
    return fans


def spreading(fragment: Fragment, cues: list[str],
              fans: dict[str, int] | None = None) -> float:
    """Spreading activation S_i = sum_j S_ji * sim(cue_j, chunk),
    minus the partial-matching penalty for unmatched cues.

    S_ji = max(0, SPREAD_S - ln(fan_j)): a cue associated with
    many chunks spreads thin (fan effect); a cue unique to one
    chunk spreads at full strength. sim is the embedding cosine
    floored at 0, as before. Without fan data (fans=None) every
    cue spreads at SPREAD_S — the pre-fan behavior scaled.

    Partial matching: a cue whose token the chunk does not
    contain costs MISMATCH_PENALTY * (1 - sim) — full penalty
    for no similarity, none for an exact token match. This is
    what makes cue relevance a condition of retrieval instead
    of letting base-level frequency decide alone.
    """
    if not cues:
        return 0.0
    chunk_vec = embed_mod.embed(fragment.text)
    chunk_tokens = set(fragment.tokens)
    total = 0.0
    for cue in cues:
        fan = (fans or {}).get(cue, 1)
        strength = max(0.0, SPREAD_S - math.log(max(1, fan)))
        sim = max(0.0, embed_mod.cosine(embed_mod.embed(cue), chunk_vec))
        total += strength * sim
        if cue not in chunk_tokens:
            total -= MISMATCH_PENALTY * (1.0 - sim)
    return total


def activation(fragment: Fragment, times: dict[str, list[int]], now: int,
               cues: list[str] | None = None,
               stale_factor: float = DEFAULT_STALE_FACTOR,
               fans: dict[str, int] | None = None) -> float:
    b = base_level(times.get(fragment.hash, []), now)
    if b == float("-inf"):
        return b
    a = b + spreading(fragment, cues or [], fans)
    if fragment.stale and stale_factor > 0:
        a += math.log(stale_factor)
    return a


def activation_margin(activation_value: float,
                      threshold: float = DEFAULT_THRESHOLD) -> float:
    """How far an activation sits above the retrieval threshold.

    Reported alongside match quality for audit; it is NOT the
    weak-hit criterion (v0.8.1 Fix 3a): base-level rehearsal
    inflates activation for hyper-rehearsed fragments, so a large
    margin can hide a poor cue match — exactly the blind spot
    Fix 3a closes."""
    return activation_value - threshold


def match_quality(fragment: Fragment, cues: list[str]) -> float:
    """Cue-match quality of a chunk in [0, 1] (v0.8.1 Fix 3a).

    Mean per-cue match: an exact cue token in the chunk scores
    1.0; an absent cue scores its (floored) embedding cosine
    against the chunk, so morphological near-matches earn partial
    credit and unrelated cues earn ~0. Deliberately independent
    of base-level rehearsal: a hyper-rehearsed fragment that
    contains one of four query cues scores ~0.25 no matter how
    often it has been retrieved, while a fragment matching every
    cue scores 1.0. This is the partial-match measure the
    weak-hit gap uses (config `research.weak_hit_margin` is the
    minimum acceptable quality; <= 0 disables weak-hit gaps)."""
    if not cues:
        return 1.0
    chunk_tokens = set(fragment.tokens)
    chunk_vec = embed_mod.embed(fragment.text)
    total = 0.0
    for cue in cues:
        if cue in chunk_tokens:
            total += 1.0
        else:
            total += max(0.0, embed_mod.cosine(embed_mod.embed(cue),
                                               chunk_vec))
    return total / len(cues)


def retrieve(memory: SymbolicMemory, ledger, cues: list[str],
             threshold: float = DEFAULT_THRESHOLD, k: int = 5,
             stale_factor: float = DEFAULT_STALE_FACTOR) -> list[tuple[Fragment, float]]:
    """Chunks above threshold, ranked by activation (best first).

    Stale web-derived canons (consolidation staleness pass) are
    down-weighted by ln(stale_factor); stale_factor=1.0 disables
    the penalty."""
    times = occurrence_times(ledger)
    now = ledger.head()["seq"]
    fans = cue_fans(memory, cues)
    scored = []
    for frag in memory.fragments():
        a = activation(frag, times, now, cues, stale_factor=stale_factor,
                       fans=fans)
        if a > threshold:
            scored.append((frag, a))
    scored.sort(key=lambda pair: (-pair[1], pair[0].hash))
    return scored[:k]


def activation_variance(memory: SymbolicMemory, ledger) -> float:
    """Population variance of base-level activations across chunks."""
    times = occurrence_times(ledger)
    now = ledger.head()["seq"]
    values = []
    for frag in memory.fragments():
        b = base_level(times.get(frag.hash, []), now)
        if b != float("-inf"):
            values.append(b)
    if len(values) < 2:
        return 0.0
    return statistics.pvariance(values)
