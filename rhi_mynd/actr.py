# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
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
from .memory import Fragment, SymbolicMemory, content_hash, tokenize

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


# ---------------------------------------------------------------------------
# Answering rank (v1.0.3 audit fix, cluster 1)
#
# ACT-R activation models human retrieval: rehearsal and recency
# decide what comes to mind. That is the right dynamics for the
# pulse cycle, but the wrong ordering for answering a host's
# question from the record. The 2026-12-03 functional audit found
# the failure concretely: loop-derived echo fragments (kind
# "loop:*", produced by loops._derive dropping a fragment's
# dominant token — sometimes the answer-bearing one) accumulate
# occurrence times through re-emission and pulse retrieval, while
# a single-presentation fact's base level decays with ledger age.
# Pure activation ranking then leads answers with a truncated
# echo of the query ("the face audit marker is") and can push the
# answering fact below threshold entirely.
#
# Answering rank therefore orders candidates by relevance first:
# cue-match quality (rehearsal-independent), whether the fragment
# carries content beyond the query itself (an echo cannot answer
# anything the query did not already say), derived-fragment
# demotion (the mind's own echoes are weaker evidence than
# ingested/ratified fragments), canon standing, and only then
# activation as a tiebreak. Candidate widening admits fragments
# whose exact cue coverage is strong even when base-level decay
# put them under the ACT-R threshold — for answering, a matching
# record should not be unreachable merely because it is old.
# The pulse cycle keeps pure ACT-R retrieval (mynd.py); this
# layer serves host-facing reads (api.ask, speak context).

STOPWORDS = frozenset({
    "the", "a", "an", "is", "are", "was", "were", "be", "been",
    "what", "who", "whom", "when", "where", "why", "how",
    "of", "in", "on", "at", "to", "for", "and", "or", "it",
    "its", "this", "that", "with", "as", "by", "does", "do",
    "did", "i", "you", "he", "she", "we", "they",
})

# Answering-score weights. Match quality spans [0, 1]; the novel-
# content term must outweigh small cosine advantages a short echo
# fragment gets from being query-shaped, without letting a
# content-rich but cue-poor fragment beat a strong match.
ANSWER_NOVEL_WEIGHT = 0.30
ANSWER_NONDERIVED_WEIGHT = 0.10
ANSWER_CANON_WEIGHT = 0.10
# Archive recall (v1.12.0): archived fragments admitted as cold
# storage rank below active memory at equal match quality in
# every answering order, not only the hybrid gate score.
ANSWER_ARCHIVE_PENALTY = 0.30
# Candidate widening: a fragment joins the answering candidate set
# when at least this fraction of cues appear exactly in it, even
# below the ACT-R threshold.
ANSWER_WIDEN_COVERAGE = 0.5

# Query cues (v2.0.6, after the LongMemEval-S attempt-1 fail):
# recall cues are the query's CONTENT tokens, deduplicated, up
# to a generous cap — not the first 8 raw tokens. The old cap
# spent most slots on question framing ("I was thinking back
# over our earlier...") and dropped the terms that identify
# the memory, so natural questions recalled nothing. Recall
# (which fragments are candidates) is separated from answering
# integrity (truth gates, correction/stale penalties, echo
# demotion still rank and gate the candidates afterwards).
QUERY_CUE_CAP = 32


def is_internal_derived(fragment: Fragment) -> bool:
    """Derived fragments with no source authority of their own.

    Loop-emission fragments (kind "loop:*") are internal
    metabolism — derived token echoes with no source provenance.
    Voicing artifacts (kind "voicing:*") are the same type one
    organ over: a paraphrase of retrieved hits, never source
    record. Both stay in memory for OCT/loops/rebirth, but they
    must never surface as answering hits: provenance-first means
    every hit resolves to an ingested source (v2.0.7, after
    LongMemEval-S attempt 2 failed its 100% provenance bar at
    99.90% — five archived loop echoes entered via the widened
    archive-recall channel).

    A compaction summary (kind "summary") is eligible only
    because its summary_of provenance names its sources; the
    kind label alone is not the credential, so a summary with
    no summary_of pointers is derived text with no authority
    and is excluded the same way."""
    if fragment.kind.startswith(("loop:", "voicing:")):
        return True
    if fragment.kind == "summary":
        return not (fragment.provenance or {}).get("summary_of")
    return False


def query_cues(text: str, cap: int = QUERY_CUE_CAP) -> list[str]:
    tokens = list(tokenize(text or ""))
    content = [t for t in tokens if t not in STOPWORDS]
    picked = content or tokens
    seen: set[str] = set()
    cues: list[str] = []
    for tok in picked:
        if tok not in seen:
            seen.add(tok)
            cues.append(tok)
            if len(cues) >= cap:
                break
    return cues


def retrieval_config_digest(threshold: float, stale_factor: float,
                            semantic: dict | None) -> str:
    """Digest of the effective answering-rank configuration.

    Phase 0 (hybrid retrieval spec 2026-12-11): every retrieval
    trace carries this digest so a ranking can be replayed
    against the exact weights that produced it. The digest covers
    the ranking constants in this module plus the per-ask
    threshold, stale factor, and semantic settings."""
    import hashlib as _hashlib
    import json as _json
    payload = {
        "threshold": threshold,
        "stale_factor": stale_factor,
        "novel_weight": ANSWER_NOVEL_WEIGHT,
        "nonderived_weight": ANSWER_NONDERIVED_WEIGHT,
        "canon_weight": ANSWER_CANON_WEIGHT,
        "widen_coverage": ANSWER_WIDEN_COVERAGE,
        "semantic": semantic,
    }
    canonical = _json.dumps(payload, sort_keys=True, separators=(",", ":"))
    return _hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def novel_content_tokens(fragment: Fragment, cues: list[str]) -> set[str]:
    """Fragment tokens that say something the query did not.

    Tokens in the cue set or the stopword set are not content: a
    fragment with no novel content tokens is a query echo — it
    can be cited, but it cannot answer the question."""
    cue_set = set(cues)
    return {t for t in fragment.tokens
            if t not in cue_set and t not in STOPWORDS}


def exact_coverage(fragment: Fragment, cues: list[str]) -> float:
    """Fraction of cues appearing exactly as fragment tokens."""
    if not cues:
        return 0.0
    chunk_tokens = set(fragment.tokens)
    return sum(1 for c in cues if c in chunk_tokens) / len(cues)


def answer_score(fragment: Fragment, cues: list[str],
                 semantic_similarity: float = 0.0,
                 semantic_weight: float = 0.0) -> float:
    """Relevance score for ordering answering candidates.

    match_quality (cue coverage, rehearsal-independent) plus
    standing terms: novel content, non-derived provenance, canon.
    Activation is deliberately not in the score — it breaks ties
    in rank_for_answering, so rehearsal can order equals but
    cannot promote an echo over the fragment that answers.

    The semantic term (v1.3) is additive and bounded:
    semantic_weight (clamped to [0, 0.5] by config) times the
    floored embedding similarity. It can order near-equals and
    lift a paraphrased answer above cue-poor fragments, but at
    the default weight it cannot outvote the novel-content
    term that keeps echoes from leading. Defaults (0.0/0.0)
    keep pre-v1.3 scores byte-identical."""
    score = match_quality(fragment, cues)
    if novel_content_tokens(fragment, cues):
        score += ANSWER_NOVEL_WEIGHT
    if not is_internal_derived(fragment):
        score += ANSWER_NONDERIVED_WEIGHT
    if fragment.canon:
        score += ANSWER_CANON_WEIGHT
    if fragment.archived:
        score -= ANSWER_ARCHIVE_PENALTY
    if semantic_weight:
        score += semantic_weight * max(0.0, semantic_similarity)
    return score


def rank_for_answering(
        candidates: list[tuple[Fragment, float]],
        cues: list[str], k: int,
        semantic_sims: dict | None = None,
        semantic_weight: float = 0.0) -> list[tuple[Fragment, float]]:
    """Order (fragment, activation) candidates for answering.

    Primary: answer_score (plus the bounded semantic term
    when semantic_sims maps fragment hash -> similarity).
    Tiebreak: activation (recency/frequency among equals),
    then hash for determinism."""
    sims = semantic_sims or {}
    ranked = sorted(
        candidates,
        key=lambda pair: (
            -answer_score(pair[0], cues,
                          semantic_similarity=sims.get(pair[0].hash, 0.0),
                          semantic_weight=semantic_weight),
            -pair[1], pair[0].hash))
    return ranked[:k]


def answering_candidates(
        memory: SymbolicMemory, ledger, cues: list[str],
        threshold: float = DEFAULT_THRESHOLD, k: int = 5,
        stale_factor: float = DEFAULT_STALE_FACTOR,
        semantic: dict | None = None,
        trace: dict | None = None
) -> list[tuple[Fragment, float]]:
    """Top-k fragments for answering `cues`, relevance-ranked.

    Candidates are the ACT-R above-threshold set (wide k) unioned
    with fragments whose exact cue coverage clears
    ANSWER_WIDEN_COVERAGE regardless of base-level decay. Each
    candidate carries its true ACT-R activation (possibly below
    threshold for widened candidates) for reporting and
    tiebreaking. With no cues there is nothing to match, so this
    falls back to plain ACT-R retrieval.

    With `semantic` (v1.3: {"service", "query_text", "weight",
    "recall_threshold"}), fragments whose embedding similarity
    to the query reaches the threshold also join the candidate
    set — paraphrase recall — and ranking blends the bounded
    semantic term. Semantics never removes a lexical candidate
    and never promotes an echo past the novel-content term at
    default weight. Without `semantic`, behavior is
    byte-identical to pre-v1.3.

    With `trace` (phase 0, hybrid retrieval spec 2026-12-11), the
    dict is filled with the candidate set, per-candidate score
    components, admission reasons, and the final ordering, so the
    caller can ledger a `retrieval_trace` event. Tracing never
    changes ranking: the trace is written from the same computed
    values the ranking used."""
    if not cues:
        hits = [(f, a) for f, a in retrieve(
            memory, ledger, cues, threshold=threshold, k=k * 2,
            stale_factor=stale_factor)
            if not is_internal_derived(f)][:k]
        if trace is not None:
            trace.update({
                "cues": [],
                "fallback": "plain_actr_no_cues",
                "candidates": [],
                "final": [f.hash for f, _a in hits],
            })
        return hits
    times = occurrence_times(ledger)
    now = ledger.head()["seq"]
    fans = cue_fans(memory, cues)
    sims: dict[str, float] = {}
    weight = 0.0
    recall_threshold = None
    if semantic is not None:
        service = semantic["service"]
        query_text = semantic["query_text"]
        weight = float(semantic.get("weight", 0.0))
        recall_threshold = float(semantic.get("recall_threshold", 0.35))
        for frag in memory.fragments():
            sims[frag.hash] = service.similarity(query_text, frag)
    candidates: list[tuple[Fragment, float]] = []
    admitted: dict[str, str] = {}
    for frag in memory.fragments():
        if is_internal_derived(frag):
            continue
        a = activation(frag, times, now, cues, stale_factor=stale_factor,
                       fans=fans)
        if a > threshold:
            candidates.append((frag, a))
            admitted[frag.hash] = "actr"
        elif exact_coverage(frag, cues) >= ANSWER_WIDEN_COVERAGE:
            candidates.append((frag, a))
            admitted[frag.hash] = "widen"
        elif recall_threshold is not None \
                and sims.get(frag.hash, 0.0) >= recall_threshold:
            candidates.append((frag, a))
            admitted[frag.hash] = "semantic"
    ranked = rank_for_answering(candidates, cues, k,
                                semantic_sims=sims,
                                semantic_weight=weight)
    if trace is not None:
        trace.update({
            "cues": list(cues),
            "threshold": threshold,
            "stale_factor": stale_factor,
            "semantic": (None if semantic is None else {
                "weight": weight,
                "recall_threshold": recall_threshold,
            }),
            "candidates": [
                {
                    "hash": frag.hash,
                    "admitted_by": admitted.get(frag.hash, ""),
                    "activation": round(a, 4),
                    "exact_coverage": round(exact_coverage(frag, cues), 4),
                    "match_quality": round(match_quality(frag, cues), 4),
                    "semantic_similarity": round(sims.get(frag.hash, 0.0), 4),
                    "answer_score": round(answer_score(
                        frag, cues,
                        semantic_similarity=sims.get(frag.hash, 0.0),
                        semantic_weight=weight), 4),
                    "novel_content": bool(novel_content_tokens(frag, cues)),
                    "canon": bool(frag.canon),
                    "derived": is_internal_derived(frag),
                }
                for frag, a in sorted(candidates,
                                      key=lambda pair: pair[0].hash)
            ],
            "final": [f.hash for f, _a in ranked],
        })
    return ranked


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
