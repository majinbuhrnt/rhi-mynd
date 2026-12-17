# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
"""Hybrid retrieval phases 1-4 — lexical union + gate ranking,
dense organ channel, selective rerank, successor representation.

Spec: mynd-hybrid-retrieval-sr-spec-2026-12-11.md sections 3, 4, 5,
7, 10, 11. Candidate generation is a union of channels, each
contributing candidates with provenance tags; no channel can erase
another channel's candidate. Final ordering is a sum of bounded,
individually ablatable gate terms, then deterministic post-rank
truth gates.

Phase 4 adds the SR layer (spec section 5, sr.py): successor
occupancy learned from experienced transitions in the ledger
(use, co-retrieval, ingest order) seeds from the top lexical and
dense fragments plus the previous ask's used fragments
(cross-ask context, decision 12.5), admits a top-10 channel, and
contributes sr_weight * normalized bias to the gate score on
continuation-intent queries ("what follows X", "what comes
next", "moves on from X"). Two dev-evidenced amendments to the
spec text, recorded in the phase-4 evidence: (1) seeds are the
top-1 lexical and top-1 dense context anchors, not top-3 —
top-3 seeds include answer candidates themselves and boost
their successors (later stages) over the expected successor;
(2) the SR score term is continuation-gated — on factual
queries the successor of the answer is not the answer, and an
always-on term measurably flipped false-gist lures on dev.
Channel admission (recall) is always live. On continuation
queries a promotion gate moves the highest-bias candidate
admitted by a non-SR channel ahead of the premise seed: the
context fragment the query names is the premise, not the
answer, and the capped score term alone cannot close the
premise's lexical/dense lead. Non-premise protection fragments
still block promotion, SR cannot promote a contested fragment
over its contradicting canon (crossing repair below), and truth
gates still outrank it. sr_enabled false (or weight 0 shadow)
means phase-2 ordering exactly — shadow computes and traces
the bias without admitting candidates or scoring.

Phase 3 adds selective reranking (spec section 6): when a trigger
fires on the gate-ranked shortlist (low margin, low confidence,
channel disagreement, false-gist risk, paraphrase-only win), an
owner-configured reranker organ (rerank.py, loopback HTTP, no
torch in core) reorders inside the pool only —
final = gate + rerank_blend * normalized_rerank — and the
protection floor + post-rank truth gates still outrank it. No
trigger, no organ, organ down, or deadline exceeded all mean the
gate ranking stands (phase-2 behavior exactly), with the reason
traced and the fallback ledgered once per session per reason.

Phase 2 adds the dense organ channel: an owner-configured model
embedder (loopback HTTP organ behind embed.EmbeddingService)
admits top-N fragments by cosine above a recall floor, and the
gate score gains dense_weight * floored cosine. Dense is a recall
channel inside the union, never the ranker: protections and truth
gates still outrank it. With no organ configured (hash default) or
the organ down, the pipeline is exactly phase 1 — the fallback is
ledgered and traced, never silent.

Channels:
  lexical    BM25 top-N + TF-IDF top-N + exact-coverage widening
             (the pre-existing widen rule, kept)
  actr       ACT-R above-threshold set (existing dynamics)
  dense      organ embedding top-N above recall floor (phase 2)
  settled    settled fragments (fresh canon / corroborated
             canon-eligible) with lexical overlap
  protection exact rare anchors: digit-bearing tokens, quoted
             strings, and rare tokens (document frequency <= 2)
             from the query, matched exactly in the fragment
  sr         successor-occupancy top-10 from context seeds
             (phase 4; bias > 0.05)
  semantic   owner-enabled v1.3 similarity admission (recall only)

Gate score (spec section 4; rerank blend applies after gate
ranking, inside the pool only):
  score = lexical_weight * lexical_quality
        + dense_weight * dense_similarity (floored cosine)
        + novel_weight * novel_content
        + exact_anchor_weight * exact_anchor
        + sr_weight * sr_bias (normalized occupancy, cap 0.3)
        + nonderived_weight * non_derived
        + canon_weight * canon_standing
        + settled_weight * settled
        - echo_penalty * echo
        - stale_penalty * stale
  tiebreak: ACT-R activation, then fragment hash.

lexical_quality blends content-cue match quality with pool-normalized
BM25 and TF-IDF cosine; the blend weights are config so the dev-split
ablation grid can zero each part. Everything is stdlib and
deterministic: ledger-seq time, hash tiebreaks, no wall clock.
"""

from __future__ import annotations

import hashlib
import json
import math
import re
from functools import lru_cache

from . import actr
from . import embed as embed_mod
from . import sr as sr_mod
from .memory import Fragment, SymbolicMemory, tokenize
from .propagation import propagation_flag

# Channel caps (spec section 3: union capped at 60 by per-channel
# rank interleaving, protections first).
LEXICAL_TOPN = 20
UNION_CAP = 60
RARE_DF_MAX = 2

DEFAULT_WEIGHTS = {
    "lexical_weight": 1.0,
    "mq_weight": 0.5,
    "bm25_weight": 0.3,
    "tfidf_weight": 0.2,
    "novel_weight": 0.30,
    "exact_anchor_weight": 0.20,
    "nonderived_weight": 0.10,
    "canon_weight": 0.10,
    "settled_weight": 0.10,
    "echo_penalty": 0.25,
    "stale_penalty": 0.15,
    # Correction propagation (v1.10.0): fragments flagged by a
    # correction (superseded original + propagated dependents)
    # take this gate penalty until re-verified. Fires only on
    # flagged fragments; unflagged corpora rank exactly as
    # before (corpus v2 has no flags).
    "correction_penalty": 0.30,
    # Retention/consolidation (v1.12.0): archive recall channel.
    # Archived fragments (rebirth-pruned to archive, never
    # deleted) admitted by exact coverage take this gate
    # penalty, so active memory outranks cold storage at equal
    # match quality. Fires only on archived fragments; corpora
    # with no archive rank exactly as before.
    "archive_penalty": 0.30,
    # Phase 2: dense term live. Spec section 4 default was 0.6;
    # the dev-split ablation grid (weights 0/0.3/0.6/0.9/1.0)
    # showed hit1/lure/exact flat from 0.3 up and Hit@5 best at
    # the 1.0 cap, so 1.0 ships. It only contributes when a model
    # organ is configured and answering; hash/absent/down organ
    # means component 0.
    "dense_weight": 1.0,
    # Phase 4: SR term live (spec section 5.3 default 0.15,
    # hard cap 0.3). Only contributes when sr_enabled is on;
    # weight 0 is shadow mode (computed + traced, no admission,
    # no score). Default enablement is set in store config
    # after the phase-4 bar judgment.
    "sr_weight": 0.15,
    # Phase 3: selective rerank blend (spec section 6.2 default
    # 0.35, cap 0.5). Only contributes when rerank_enabled is
    # on, a trigger fires, AND a reranker organ is configured
    # and answering in deadline. The phase-3 held-out bar
    # MISSED (2026-12-12: Hit@1 0.6760 vs bar 0.6960, organ
    # p50 ~6.3 s vs 3 s deadline on the eval VM), so reranking
    # ships shadow/off: rerank_enabled defaults false and the
    # owner must opt in explicitly. Absent/down organ means
    # gate ranking exactly either way.
    "rerank_blend": 0.35,
}

_WEIGHT_CAPS = {
    "lexical_weight": (0.0, 2.0),
    "mq_weight": (0.0, 1.0),
    "bm25_weight": (0.0, 1.0),
    "tfidf_weight": (0.0, 1.0),
    "novel_weight": (0.0, 1.0),
    "exact_anchor_weight": (0.0, 1.0),
    "nonderived_weight": (0.0, 0.5),
    "canon_weight": (0.0, 0.5),
    "settled_weight": (0.0, 0.5),
    "echo_penalty": (0.0, 1.0),
    "stale_penalty": (0.0, 1.0),
    "correction_penalty": (0.0, 1.0),
    "archive_penalty": (0.0, 1.0),
    # Spec section 10 caps (dense <= 1.0, SR <= 0.3,
    # rerank blend <= 0.5).
    "dense_weight": (0.0, 1.0),
    "sr_weight": (0.0, 0.3),
    "rerank_blend": (0.0, 0.5),
}

EXCEPTION_MARKERS = frozenset({
    "except", "unless", "not", "never", "only", "no", "without",
    "fails", "fail", "exception", "instead", "rather",
})
_EXCEPTION_QUERY_CUES = frozenset({
    "except", "unless", "not", "never", "only",
    "exception", "without", "fail", "fails",
})

_QUOTED_RE = re.compile(r'"([^"]+)"|\'([^\']+)\'')

# Continuation intent: the query asks what succeeds a named
# context, so successor occupancy is the answering signal.
# Patterns are deliberately narrow — bare "after"/"follows"
# appear in factual queries ("code after a lockout", "when does
# confidence not simply follows as usual") and must not fire.
_CONTINUATION_RE = re.compile(
    r"\bwhat\s+(?:\w+\s+)?(?:follows|comes\s+next|comes\s+after)\b"
    r"|\bmoves?\s+on\s+from\b"
    r"|\bcomes\s+next\b|\bwhat\s+next\b|\bnext\s+after\b"
    r"|\bsuccessor\b|\bsucceeds\b|\bthen\s+what\b"
    r"|\band\s+then\b|\bhappened\s+next\b"
    r"|\bafter\b.+\bnext\b",
    re.IGNORECASE)


def continuation_intent(query_text: str) -> bool:
    """True when the query asks for a successor/continuation."""
    return bool(_CONTINUATION_RE.search(query_text or ""))


DENSE_RECALL_TOPN = 20
DENSE_RECALL_FLOOR = 0.25


def hybrid_config_from(config: dict | None) -> dict:
    """Effective hybrid config from a store config dict.

    `hybrid_retrieval` (bool) enables the pipeline. Weight keys are
    `hybrid_<name>` in the store config (e.g. hybrid_novel_weight);
    spec section 10 top-level aliases (`dense_weight`,
    `dense_recall_topn`, `dense_recall_floor`) are honored when the
    hybrid_ key is absent — new keys win. Values clamp to their
    caps, unparseable values fall back to defaults.
    `dense_retrieval` (default True) gates the dense channel; it
    still needs a configured model organ to fire. Rerank keys
    (spec section 10): `rerank_enabled`, `rerank_pool` (8
    interactive; `rerank_deep` raises the pool to 20),
    `rerank_blend` (clamped <= 0.5), `rerank_margin`,
    `rerank_confidence_floor`, `rerank_deadline_ms`.
    `retrieval_truth_gates` (default True) exists for the
    section 11 gates-off control run; turning it off skips the
    section 7 gates (protection floor still applies) and is
    traced in the config digest. SR keys (spec sections 5/10):
    `sr_enabled`, `sr_mode` (intact/shifted/random/off),
    `sr_gamma`, `sr_weight` (clamped <= 0.3), `sr_cross_ask`
    (default True, decision 12.5), `evaluation_mode` — lesion
    modes (shifted/random) are refused unless evaluation_mode
    is set: refusal disables SR and is traced, never silent."""
    cfg = config or {}
    weights = {}
    for name, default in DEFAULT_WEIGHTS.items():
        raw = cfg.get(f"hybrid_{name}", cfg.get(name, default))
        try:
            value = float(raw)
        except (TypeError, ValueError):
            value = default
        lo, hi = _WEIGHT_CAPS[name]
        weights[name] = max(lo, min(hi, value))

    def _num(key, default, lo, hi):
        raw = cfg.get(f"hybrid_{key}", cfg.get(key, default))
        try:
            value = float(raw)
        except (TypeError, ValueError):
            value = default
        return max(lo, min(hi, value))

    return {
        "enabled": bool(cfg.get("hybrid_retrieval", False)),
        "weights": weights,
        "lexical_topn": LEXICAL_TOPN,
        "union_cap": UNION_CAP,
        "dense_enabled": bool(cfg.get("dense_retrieval", True)),
        "dense_recall_topn": int(_num(
            "dense_recall_topn", DENSE_RECALL_TOPN, 1, 500)),
        "dense_recall_floor": _num(
            "dense_recall_floor", DENSE_RECALL_FLOOR, -1.0, 1.0),
        "rerank_enabled": bool(cfg.get("rerank_enabled", False)),
        "rerank_pool": 20 if bool(cfg.get("rerank_deep", False))
        else int(_num("rerank_pool", 8, 1, 20)),
        "rerank_margin": _num("rerank_margin", 0.08, 0.0, 1.0),
        "rerank_confidence_floor": _num(
            "rerank_confidence_floor", 0.55, 0.0, 2.0),
        "rerank_deadline_ms": _num(
            "rerank_deadline_ms", 3000.0, 1.0, 60000.0),
        "truth_gates_enabled": bool(
            cfg.get("retrieval_truth_gates", True)),
        # Archive recall (v1.12.0): `archive_recall` (default
        # True) admits archived fragments by exact coverage with
        # the archive_penalty gate term; False restores
        # active-only retrieval exactly.
        "archive_recall": bool(cfg.get("archive_recall", True)),
        "archive_topn": int(_num("archive_topn", 20, 1, 50)),
        **_sr_config(cfg, _num),
    }


def _sr_config(cfg: dict, _num) -> dict:
    mode = str(cfg.get("sr_mode", "intact") or "intact").lower()
    if mode not in sr_mod.SR_MODES:
        mode = "intact"
    evaluation = bool(cfg.get("evaluation_mode", False))
    refused = mode in sr_mod.LESION_MODES and not evaluation
    enabled = bool(cfg.get("sr_enabled", False)) \
        and mode != "off" and not refused
    return {
        "sr_enabled": enabled,
        "sr_mode": mode,
        "sr_mode_refused": refused,
        "sr_gamma": _num("sr_gamma", sr_mod.SR_GAMMA_DEFAULT,
                         0.0, 0.99),
        "sr_cross_ask": bool(cfg.get("sr_cross_ask", True)),
        "sr_seed_rank_decay": bool(
            cfg.get("sr_seed_rank_decay", False)),
        "evaluation_mode": evaluation,
    }


def hybrid_config_digest(threshold: float, stale_factor: float,
                         semantic: dict | None,
                         hybrid: dict) -> str:
    """Config digest covering the hybrid pipeline actually used."""
    payload = {
        "pipeline": "hybrid_phase4",
        "dense_enabled": hybrid.get("dense_enabled", True),
        "rerank_enabled": hybrid.get("rerank_enabled", False),
        "rerank_pool": hybrid.get("rerank_pool", 8),
        "rerank_margin": hybrid.get("rerank_margin", 0.08),
        "rerank_confidence_floor": hybrid.get(
            "rerank_confidence_floor", 0.55),
        "rerank_deadline_ms": hybrid.get(
            "rerank_deadline_ms", 3000.0),
        "truth_gates_enabled": hybrid.get(
            "truth_gates_enabled", True),
        "sr_enabled": hybrid.get("sr_enabled", False),
        "sr_mode": hybrid.get("sr_mode", "intact"),
        "sr_gamma": hybrid.get("sr_gamma",
                               sr_mod.SR_GAMMA_DEFAULT),
        "sr_cross_ask": hybrid.get("sr_cross_ask", True),
        "sr_seed_rank_decay": hybrid.get(
            "sr_seed_rank_decay", False),
        "dense_recall_topn": hybrid.get("dense_recall_topn"),
        "dense_recall_floor": hybrid.get("dense_recall_floor"),
        "threshold": threshold,
        "stale_factor": stale_factor,
        "semantic_admission": semantic,
        "weights": hybrid["weights"],
        "lexical_topn": hybrid["lexical_topn"],
        "union_cap": hybrid["union_cap"],
        "widen_coverage": actr.ANSWER_WIDEN_COVERAGE,
        "rare_df_max": RARE_DF_MAX,
    }
    canonical = json.dumps(payload, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


@lru_cache(maxsize=8192)
def _embed_cached(text: str) -> tuple:
    return tuple(embed_mod.embed(text))


def _activation_cached(fragment: Fragment, times: dict, now: int,
                       cues: list[str], stale_factor: float,
                       fans: dict) -> float:
    """actr.activation with cached embeddings; identical math."""
    b = actr.base_level(times.get(fragment.hash, []), now)
    if b == float("-inf"):
        return b
    chunk_vec = _embed_cached(fragment.text)
    chunk_tokens = set(fragment.tokens)
    total = 0.0
    for cue in cues:
        fan = fans.get(cue, 1)
        strength = max(0.0, actr.SPREAD_S - math.log(max(1, fan)))
        sim = max(0.0, embed_mod.cosine(list(_embed_cached(cue)),
                                        list(chunk_vec)))
        total += strength * sim
        if cue not in chunk_tokens:
            total -= actr.MISMATCH_PENALTY * (1.0 - sim)
    a = b + total
    if fragment.stale and stale_factor > 0:
        a += math.log(stale_factor)
    return a


def _match_quality_cached(fragment: Fragment, cues: list[str]) -> float:
    if not cues:
        return 1.0
    chunk_tokens = set(fragment.tokens)
    chunk_vec = list(_embed_cached(fragment.text))
    total = 0.0
    for cue in cues:
        if cue in chunk_tokens:
            total += 1.0
        else:
            total += max(0.0, embed_mod.cosine(
                list(_embed_cached(cue)), chunk_vec))
    return total / len(cues)


def is_settled(fragment: Fragment) -> bool:
    """Settled standing, mirroring api._hit_settled: fresh
    uncontested canon, or corroborated canon-eligible claim."""
    if fragment.contested:
        return False
    if fragment.canon and not fragment.stale:
        return True
    return fragment.tier == "canon_eligible" and bool(
        fragment.corroborated_by)


def exact_anchors(query_text: str, cues: list[str],
                  df: dict) -> list[str]:
    """Rare/exact anchor tokens in the query (spec section 3, L6):
    digit-bearing tokens (numbers, ids, codes), quoted-string
    tokens, and rare content tokens (df <= RARE_DF_MAX)."""
    anchors: list[str] = []
    quoted: set[str] = set()
    for match in _QUOTED_RE.finditer(query_text or ""):
        quoted.update(tokenize(match.group(1) or match.group(2) or ""))
    for cue in cues:
        if cue in actr.STOPWORDS:
            continue
        # An anchor must be rare in the record, not merely
        # digit-bearing: a case number repeated across eighty
        # fragments anchors nothing. Digit/quoted tokens get a
        # slightly wider rarity cap than plain rare tokens.
        digit_or_quoted = any(ch.isdigit() for ch in cue) or cue in quoted
        if df.get(cue, 0) >= 1 and (
                (digit_or_quoted and df.get(cue, 0) <= 8)
                or df.get(cue, 0) <= RARE_DF_MAX):
            if cue not in anchors:
                anchors.append(cue)
    return anchors


class _LexicalIndex:
    """BM25 + TF-IDF over the active fragment set, built per ask.

    Deterministic and stdlib-only. Scores use the same formulas as
    the phase 0 harness baselines so channel behavior is comparable
    to the recorded TF-IDF/BM25 arms."""

    def __init__(self, fragments: list[Fragment]):
        self.fragments = fragments
        self.df: dict[str, int] = {}
        self.tf: dict[str, dict[str, int]] = {}
        for frag in fragments:
            counts: dict[str, int] = {}
            for tok in frag.tokens:
                counts[tok] = counts.get(tok, 0) + 1
            self.tf[frag.hash] = counts
            for tok in counts:
                self.df[tok] = self.df.get(tok, 0) + 1
        self.n = len(fragments)
        self.avg_len = (sum(len(f.tokens) for f in fragments) / self.n
                        if self.n else 1.0) or 1.0
        self._idf = {
            tok: math.log(1 + self.n / (1 + d))
            for tok, d in self.df.items()
        }
        self._tfidf_vec: dict[str, dict[str, float]] = {}
        for frag in fragments:
            vec = {tok: count * self._idf.get(tok, 0.0)
                   for tok, count in self.tf[frag.hash].items()}
            norm = math.sqrt(sum(v * v for v in vec.values())) or 1.0
            self._tfidf_vec[frag.hash] = {t: v / norm
                                          for t, v in vec.items()}

    def bm25(self, fragment: Fragment, cues: list[str]) -> float:
        tf = self.tf[fragment.hash]
        length = len(fragment.tokens)
        score = 0.0
        for cue in cues:
            count = tf.get(cue, 0)
            if not count:
                continue
            d = self.df.get(cue, 0)
            idf = math.log(1 + (self.n - d + 0.5) / (d + 0.5))
            denom = count + 1.5 * (0.25 + 0.75 * length / self.avg_len)
            score += idf * (count * 2.5) / denom
        return score

    def tfidf(self, fragment: Fragment, cues: list[str]) -> float:
        qvec: dict[str, float] = {}
        for cue in cues:
            qvec[cue] = qvec.get(cue, 0) + 1
        for cue in qvec:
            qvec[cue] *= math.log(1 + self.n / (1 + self.df.get(cue, 0)))
        norm = math.sqrt(sum(v * v for v in qvec.values())) or 1.0
        dvec = self._tfidf_vec[fragment.hash]
        return sum((v / norm) * dvec.get(t, 0.0)
                   for t, v in qvec.items())


def _is_exception(fragment: Fragment) -> bool:
    return bool(set(fragment.tokens) & EXCEPTION_MARKERS)


def _subject_overlap(a: Fragment, b: Fragment,
                     df: dict | None = None) -> set[str]:
    """Shared subject tokens: content tokens that are not generic
    scaffolding. High-df tokens (template words like "case" shared
    by every pair in a family) and digit tokens do not pair an
    exception with a general rule — the subject token does."""
    shared = (set(a.tokens) & set(b.tokens)) - actr.STOPWORDS
    shared -= EXCEPTION_MARKERS
    shared = {t for t in shared
              if not any(ch.isdigit() for ch in t) and len(t) > 2}
    if df:
        cap = max(4, int(0.05 * max(df.values(), default=0)))
        specific = {t for t in shared if df.get(t, 0) <= cap}
        if specific:
            return specific
    return shared


def _apply_truth_gates(ranked: list[dict], cues: list[str],
                       k: int, df: dict | None = None,
                       enabled: bool = True
                       ) -> tuple[list[dict], list[dict]]:
    """Post-rank truth gates (spec section 7), in order.

    `ranked` is gate-score order (full candidate list). Gates may
    reorder; each change is recorded with rule id + hashes. The
    protection floor (protection-channel fragments not below
    position 3) is enforced last, and a truth gate may demote a
    protection fragment only by recording its reason — gates that
    demote one are named in the floor record instead of the floor
    silently undoing them."""
    gates: list[dict] = []
    order = list(ranked)
    cue_set = set(cues)

    def move_to(entry: dict, index: int, rule: str,
                demoted: dict | None) -> None:
        nonlocal order
        if order.index(entry) == index:
            return
        order.remove(entry)
        order.insert(index, entry)
        gates.append({
            "rule": rule,
            "promoted": entry["fragment"].hash,
            "demoted": demoted["fragment"].hash if demoted else None,
        })

    if order and enabled:
        # 1. Exception / false-gist gate. Pairing is by shared
        # subject tokens against the leading general fragment, so
        # a same-template exception from another subject cannot
        # steal the promotion.
        exceptions = [e for e in order if _is_exception(e["fragment"])]
        generals = [e for e in order if not _is_exception(e["fragment"])]
        query_exceptional = bool(cue_set & _EXCEPTION_QUERY_CUES)
        if exceptions and generals:
            lead_general = generals[0]
            paired = [e for e in exceptions
                      if _subject_overlap(e["fragment"],
                                          lead_general["fragment"], df)]
            if paired:
                exc = paired[0]
                exc["exception_flag"] = True
                if query_exceptional:
                    # The query asks about the exceptional case: the
                    # exception fragment leads its general pair.
                    if order.index(exc) > order.index(lead_general):
                        move_to(exc, order.index(lead_general),
                                "exception", lead_general)
                else:
                    # General query: general leads, but the exception
                    # must surface inside the final k with its flag.
                    if order.index(exc) >= k and k >= 2:
                        move_to(exc, k - 1, "exception_surface", None)

        # 2. Contradiction gate: a canon in the candidate set leads
        # a contested fragment it contradicts (shared subject
        # tokens); contested follows with its flag.
        top = order[0]
        if top["fragment"].contested:
            canons = [e for e in order[1:]
                      if e["fragment"].canon
                      and not e["fragment"].contested
                      and _subject_overlap(top["fragment"],
                                           e["fragment"], df)]
            if canons:
                move_to(canons[0], 0, "contradiction", top)

        # 3. Echo gate: no-novel-content fragment cannot lead when
        # a novel-content fragment is within 0.2 gate score.
        top = order[0]
        if not top["novel_content"]:
            rivals = [e for e in order[1:]
                      if e["novel_content"]
                      and top["gate_score"] - e["gate_score"] <= 0.2]
            if rivals:
                move_to(rivals[0], 0, "echo", top)

        # 4. Stale gate: a stale canon cannot outrank a fresh
        # corroborated fragment on shared subject tokens.
        top = order[0]
        if top["fragment"].canon and top["fragment"].stale:
            fresh = [e for e in order[1:]
                     if not e["fragment"].stale
                     and (e["fragment"].corroborated_by
                          or e["fragment"].canon)
                     and _subject_overlap(top["fragment"],
                                          e["fragment"], df)]
            if fresh:
                move_to(fresh[0], 0, "stale", top)

        # 5. Correction gate: a correction-flagged fragment
        # (superseded original or propagated dependent) cannot
        # lead when its correcting fragment is a candidate; the
        # correcting fragment takes the lead and the flagged
        # fragment stays visible below with its flag.
        top = order[0]
        flag = propagation_flag(top["fragment"])
        if flag and flag.get("correcting_hash"):
            correcting = [e for e in order[1:]
                          if e["fragment"].hash
                          == flag["correcting_hash"]]
            if correcting:
                move_to(correcting[0], 0, "correction", top)

    if order:
        # Protection floor: protection-channel fragments stay
        # within the first 3 unless a truth gate above demoted
        # them (recorded); the floor never undoes a truth gate.
        gate_demoted = {g["demoted"] for g in gates if g["demoted"]}
        # v2.0.6: an archived fragment carrying an exact anchor
        # (unique token, rarity judged over the whole record)
        # gets the same floor — it enters only via the archive
        # channel, but near-duplicate active fragments must not
        # crowd the exact cold-storage record out of the top 3.
        protected = [e for e in order
                     if ("protection" in e["channels"]
                         or (e["fragment"].archived
                             and e.get("exact_anchor")))
                     and e["fragment"].hash not in gate_demoted]
        for entry in protected:
            if order.index(entry) > 2:
                move_to(entry, 2, "protection_floor", None)

    return order, gates



def _sr_crossing_repair(entries: list[dict],
                        df: dict | None = None
                        ) -> tuple[list[dict], list[dict]]:
    """SR hard rules (spec 4/5.3): SR bias cannot move a fragment
    past a protection-channel fragment, and cannot promote a
    contested fragment over its contradicting canon.

    `entries` is post-SR gate order; each entry carries
    `pre_sr_score` (gate score minus SR component). A crossing
    exists when entry E ranks above protected/canon entry P
    post-SR but P ranked above E pre-SR. Repair is a stable
    topological order: post-SR order preserved except where a
    constraint forces P back ahead of E. Returns (order,
    repairs) with each repair ledgered in the trace."""
    if not any(e["components"].get("sr") for e in entries):
        return entries, []
    pre_order = sorted(
        entries,
        key=lambda e: (-e["pre_sr_score"], -e["activation"],
                       e["fragment"].hash))
    pre_rank = {e["fragment"].hash: i
                for i, e in enumerate(pre_order)}
    constraints: dict[str, set[str]] = {
        e["fragment"].hash: set() for e in entries}
    repairs: list[dict] = []
    for guard in entries:
        is_protection = "protection" in guard["channels"]
        is_canon = bool(guard["fragment"].canon) \
            and not guard["fragment"].contested
        if not (is_protection or is_canon):
            continue
        for entry in entries:
            if entry is guard:
                continue
            if is_protection and "protection" in entry["channels"]:
                continue
            if not is_protection and not entry["fragment"].contested:
                continue
            if not is_protection and not _subject_overlap(
                    entry["fragment"], guard["fragment"], df):
                continue
            gh, eh = guard["fragment"].hash, entry["fragment"].hash
            if pre_rank[gh] < pre_rank[eh]:
                constraints[eh].add(gh)
    post_rank = {e["fragment"].hash: i
                 for i, e in enumerate(entries)}
    placed: list[dict] = []
    placed_hashes: set[str] = set()
    remaining = list(entries)
    while remaining:
        ready = [e for e in remaining
                 if constraints[e["fragment"].hash]
                 <= placed_hashes]
        pick = min(ready or remaining,
                   key=lambda e: post_rank[e["fragment"].hash])
        placed.append(pick)
        placed_hashes.add(pick["fragment"].hash)
        remaining.remove(pick)
    for held_hash, guard_hashes in constraints.items():
        for guard_hash in sorted(guard_hashes):
            if post_rank[guard_hash] > post_rank[held_hash]:
                repairs.append({
                    "rule": "sr_crossing_repair",
                    "guard": guard_hash,
                    "held": held_hash,
                })
    return placed, repairs


def rerank_triggers(shortlist: list[dict],
                    channels: dict[str, list],
                    df: dict | None = None,
                    margin: float = 0.08,
                    confidence_floor: float = 0.55) -> list[str]:
    """Selective rerank triggers (spec section 6.1), evaluated on
    the gate-ranked shortlist. Returns every trigger that holds,
    in spec order; empty means the gate ranking stands and any
    rerank would be a bug."""
    triggers: list[str] = []
    if not shortlist:
        return triggers
    top1 = shortlist[0]
    if len(shortlist) >= 2 and \
            top1["gate_score"] - shortlist[1]["gate_score"] < margin:
        triggers.append("low_margin")
    if top1["gate_score"] < confidence_floor:
        triggers.append("low_confidence")
    lexical = channels.get("lexical") or []
    dense = channels.get("dense") or []
    if lexical and dense:
        lex_top = lexical[0][0].hash
        dense_top = dense[0][0].hash
        pool_hashes = {e["fragment"].hash for e in shortlist}
        if lex_top != dense_top and lex_top in pool_hashes \
                and dense_top in pool_hashes:
            triggers.append("channel_disagreement")
    exceptions = [e for e in shortlist
                  if _is_exception(e["fragment"])]
    generals = [e for e in shortlist
                if not _is_exception(e["fragment"])]
    if any(_subject_overlap(exc["fragment"], gen["fragment"], df)
           for exc in exceptions for gen in generals):
        triggers.append("false_gist_risk")
    if ("dense" in top1["channels"] or "sr" in top1["channels"]) \
            and top1["lexical_quality"] < 0.3:
        triggers.append("paraphrase_only_win")
    return triggers


def answering_candidates_hybrid(
        memory: SymbolicMemory, ledger, cues: list[str],
        query_text: str = "",
        threshold: float = actr.DEFAULT_THRESHOLD, k: int = 5,
        stale_factor: float = actr.DEFAULT_STALE_FACTOR,
        semantic: dict | None = None,
        hybrid: dict | None = None,
        trace: dict | None = None,
        dense: dict | None = None,
        rerank: dict | None = None,
        sr: dict | None = None,
) -> list[tuple[Fragment, float]]:
    """Hybrid answering candidates: channel union + gate ranking
    + post-rank truth gates. Same return contract as
    actr.answering_candidates: [(fragment, true activation)].

    `dense` (phase 2) is {"service": EmbeddingService,
    "query_text": str} for the organ channel; None (or a hash
    service, or a down organ) means phase-1 behavior exactly,
    with the fallback recorded in the trace.

    `rerank` (phase 3) is {"service": RerankService,
    "query_text": str}; the organ is consulted only when a
    section 6.1 trigger fires on the gate-ranked shortlist and
    `rerank_enabled` is on. Absent/down/deadline-exceeded organ
    means phase-2 ordering exactly, traced + ledgered.

    `sr` (phase 4) is {"model": sr.SRModel} — the session's
    cached occupancy model. When absent and SR is enabled, the
    model is built from the ledger here (direct callers/tests).
    SR disabled or weight-0 shadow means phase-2 ordering
    exactly; shadow still computes and traces the bias."""
    hybrid = hybrid or hybrid_config_from({"hybrid_retrieval": True})
    weights = hybrid["weights"]
    if not cues:
        hits = [(f, a) for f, a in actr.retrieve(
            memory, ledger, cues, threshold=threshold,
            k=k * 2, stale_factor=stale_factor)
            if not actr.is_internal_derived(f)][:k]
        if trace is not None:
            trace.update({
                "cues": [], "pipeline": "hybrid_phase4",
                "fallback": "plain_actr_no_cues",
                "channels": {}, "candidates": [], "gates_fired": [],
                "final": [f.hash for f, _a in hits],
            })
        return hits

    # Archived never enter active channels; internal derived
    # fragments (loop:*/voicing:*/provenance-less summaries)
    # never enter answering at all (v2.0.7 provenance).
    fragments = [f for f in memory.fragments()
                 if not actr.is_internal_derived(f)]
    index = _LexicalIndex(fragments)
    times = actr.occurrence_times(ledger)
    now = ledger.head()["seq"]
    fans = actr.cue_fans(memory, cues)
    content_cues = [c for c in cues if c not in actr.STOPWORDS] or list(cues)

    activations: dict[str, float] = {}
    bm25_scores: dict[str, float] = {}
    tfidf_scores: dict[str, float] = {}
    for frag in fragments:
        activations[frag.hash] = _activation_cached(
            frag, times, now, cues, stale_factor, fans)
        bm25_scores[frag.hash] = index.bm25(frag, content_cues)
        tfidf_scores[frag.hash] = index.tfidf(frag, content_cues)
    max_bm25 = max(bm25_scores.values(), default=0.0) or 1.0

    sims: dict[str, float] = {}
    recall_threshold = None
    if semantic is not None:
        service = semantic["service"]
        recall_threshold = float(semantic.get("recall_threshold", 0.35))
        for frag in fragments:
            sims[frag.hash] = service.similarity(
                semantic["query_text"], frag)

    # Dense organ channel (phase 2). The envelope decides: ok
    # carries {hash: cosine}; domain_error (no organ) and
    # OrganUnavailable (organ down) both degrade to phase 1 with
    # the reason traced — never a silent ranking change.
    dense_sims: dict[str, float] = {}
    dense_trace: dict = {"status": "absent"}
    if dense is not None and hybrid.get("dense_enabled", True):
        service = dense["service"]
        try:
            envelope = service.dense_scores(
                dense.get("query_text", query_text), fragments)
        except embed_mod.OrganUnavailable as exc:
            dense_trace = {"status": "fallback",
                           "reason_class": exc.reason_class,
                           "organ_id": service.active_id,
                           "actor": service.actor}
        else:
            dense_trace = envelope.ledger_dict()
            if envelope.ok:
                dense_sims = envelope.value or {}
            else:
                dense_trace["status"] = "fallback"

    # Anchor rarity is judged over the whole record, archive
    # included (v2.0.6): a unique token whose only fragment was
    # pruned to cold storage is still an exact anchor, and its
    # fragment earns protection instead of being crowded out
    # by near-duplicate active fragments.
    archived_all = (list(memory.archived_fragments())
                    if hybrid.get("archive_recall", True) else [])
    combined_df = dict(index.df)
    for frag in archived_all:
        for tok in set(frag.tokens):
            combined_df[tok] = combined_df.get(tok, 0) + 1
    anchors = exact_anchors(query_text, cues, combined_df)
    anchor_set = set(anchors)

    def by_score(scores: dict) -> list[Fragment]:
        ranked = sorted(fragments,
                        key=lambda f: (-scores[f.hash], f.hash))
        return [f for f in ranked if scores[f.hash] > 0]

    channels: dict[str, list[tuple[Fragment, float]]] = {}
    lexical_ranked: list[tuple[Fragment, float]] = []
    seen_lex: set[str] = set()
    for frag in by_score(bm25_scores)[:hybrid["lexical_topn"]]:
        lexical_ranked.append((frag, bm25_scores[frag.hash]))
        seen_lex.add(frag.hash)
    for frag in by_score(tfidf_scores)[:hybrid["lexical_topn"]]:
        if frag.hash not in seen_lex:
            lexical_ranked.append((frag, tfidf_scores[frag.hash]))
            seen_lex.add(frag.hash)
    for frag in fragments:
        if frag.hash not in seen_lex and actr.exact_coverage(
                frag, cues) >= actr.ANSWER_WIDEN_COVERAGE:
            lexical_ranked.append(
                (frag, actr.exact_coverage(frag, cues)))
            seen_lex.add(frag.hash)
    channels["lexical"] = lexical_ranked
    channels["actr"] = sorted(
        ((f, activations[f.hash]) for f in fragments
         if activations[f.hash] > threshold),
        key=lambda p: (-p[1], p[0].hash))
    channels["settled"] = [
        (f, bm25_scores[f.hash]) for f in by_score(bm25_scores)
        if is_settled(f)]
    channels["protection"] = [
        (f, float(len(anchor_set & set(f.tokens))))
        for f in fragments if anchor_set & set(f.tokens)]
    channels["protection"].sort(key=lambda p: (-p[1], p[0].hash))
    if dense_sims:
        floor = hybrid.get("dense_recall_floor", DENSE_RECALL_FLOOR)
        topn = hybrid.get("dense_recall_topn", DENSE_RECALL_TOPN)
        channels["dense"] = sorted(
            ((f, dense_sims[f.hash]) for f in fragments
             if dense_sims.get(f.hash, -2.0) >= floor),
            key=lambda p: (-p[1], p[0].hash))[:topn]
    if semantic is not None:
        channels["semantic"] = sorted(
            ((f, sims[f.hash]) for f in fragments
             if sims.get(f.hash, 0.0) >= recall_threshold),
            key=lambda p: (-p[1], p[0].hash))

    # Archive recall channel (v1.12.0 retention; admission
    # widened v2.0.6): archived fragments are cold storage,
    # not erasure. Admission is by BM25 rank over the archive
    # index (any positive score, top archive_topn) — the old
    # exact-coverage >= 0.5 floor plus top-5 cap meant a
    # session-sized memory in cold storage was effectively
    # unreachable for natural questions, and hit lists stayed
    # sparse (Hit@10 == Hit@5 in attempt 1). Recall admission
    # is not answering: archive_penalty, truth gates, and the
    # correction gate still rank/gate below. Scoring stats
    # come from a separate archive index so active df/scores
    # are untouched.
    archived_admitted: list[Fragment] = []
    if hybrid.get("archive_recall", True):
        archived = archived_all
        if archived:
            arch_index = _LexicalIndex(archived)
            scored = []
            for frag in archived:
                # Owner-rejected fragments stay hidden: archive
                # recall is for pruned memory, not for reversing
                # an owner rejection.
                if frag.tier == "rejected":
                    continue
                if actr.is_internal_derived(frag):
                    continue
                score = arch_index.bm25(frag, content_cues)
                if score > 0:
                    scored.append((frag, score))
            scored.sort(key=lambda p: (-p[1], p[0].hash))
            admitted = scored[:hybrid.get("archive_topn", 20)]
            if admitted:
                channels["archive"] = admitted
                for frag, _cov in admitted:
                    archived_admitted.append(frag)
                    activations[frag.hash] = _activation_cached(
                        frag, times, now, cues, stale_factor, fans)
                    bm25_scores[frag.hash] = arch_index.bm25(
                        frag, content_cues)
                    tfidf_scores[frag.hash] = arch_index.tfidf(
                        frag, content_cues)

    # SR channel (phase 4, spec section 5 as amended on dev
    # evidence). Seeds: top-1 lexical and top-1 dense context
    # anchors (group weight 1.0 each) plus the previous ask's
    # used fragments at group weight 0.5 when cross-ask context
    # is on (decision 12.5). Bias is normalized
    # by the max over active fragments. Shadow (weight 0)
    # computes and traces bias but admits nothing and scores
    # nothing; disabled/refused SR is traced, never silent.
    sr_bias: dict[str, float] = {}
    sr_intent = continuation_intent(query_text)
    sr_trace: dict = {
        "continuation_intent": sr_intent,
        "status": "disabled",
        "mode": hybrid.get("sr_mode", "intact"),
        "gamma": hybrid.get("sr_gamma", sr_mod.SR_GAMMA_DEFAULT),
        "weight": weights["sr_weight"],
        "cross_ask": bool(hybrid.get("sr_cross_ask", True)),
        "seeds": [],
        "channel": [],
        "repairs": [],
    }
    if hybrid.get("sr_mode_refused"):
        sr_trace["status"] = "refused_lesion_without_evaluation_mode"
    elif hybrid.get("sr_enabled"):
        model = (sr or {}).get("model")
        if model is None:
            model = sr_mod.build_sr_model(
                ledger.entries(),
                gamma=float(hybrid.get(
                    "sr_gamma", sr_mod.SR_GAMMA_DEFAULT)),
                mode=hybrid.get("sr_mode", "intact"),
                valid_hashes={f.hash for f in fragments})
        seed_weights: dict[str, float] = {}
        seed_sources: dict[str, list[str]] = {}

        def _seed(hashes, group_weight, source):
            hashes = [h for h in hashes if h]
            if not hashes:
                return
            if hybrid.get("sr_seed_rank_decay"):
                raw = [1.0 / (i + 1) for i in range(len(hashes))]
                total = sum(raw)
                shares = [group_weight * r / total for r in raw]
            else:
                shares = [group_weight / len(hashes)] * len(hashes)
            for h, share in zip(hashes, shares):
                seed_weights[h] = seed_weights.get(h, 0.0) + share
                seed_sources.setdefault(h, []).append(source)

        # Context-anchor eligibility: when the query carries a
        # rare anchor (df <= 2, e.g. the named stage), a seed
        # must share it — otherwise the dense top-1 is often the
        # answer candidate itself, and seeding it boosts the
        # stage after the answer over the answer.
        rare_anchors = {a for a in anchors
                        if index.df.get(a, 0) <= RARE_DF_MAX}

        def _anchor_seed(ranked):
            if not ranked:
                return []
            frag = ranked[0][0]
            if rare_anchors and not (
                    rare_anchors & set(frag.tokens)):
                return []
            return [frag.hash]

        _seed(_anchor_seed(channels["lexical"]), 1.0, "lexical")
        _seed(_anchor_seed(channels.get("dense", [])),
              1.0, "dense")
        if hybrid.get("sr_cross_ask", True):
            prev = (sr or {}).get("previous_use")
            if prev is None:
                prev = sr_mod.previous_use_hashes(ledger.entries())
            _seed(list(prev)[:3], 0.5, "previous_use")
        seeds = sorted(seed_weights.items())
        sr_bias, _sr_raw = sr_mod.sr_bias(model, seeds)
        sr_trace.update({
            "status": "shadow" if weights["sr_weight"] == 0
            else "live",
            "model": model.stats(),
            "seeds": [{"hash": h, "weight": round(w, 4),
                       "sources": seed_sources[h]}
                      for h, w in seeds],
            "bias_top": [[h, round(b, 4)] for h, b in sorted(
                sr_bias.items(), key=lambda p: (-p[1], p[0]))[:10]],
        })
        if weights["sr_weight"] > 0 and sr_bias:
            frag_map = {f.hash: f for f in fragments}
            channels["sr"] = [
                (frag_map[h], b) for h, b in sorted(
                    sr_bias.items(),
                    key=lambda p: (-p[1], p[0]))
                if b > 0.05 and h in frag_map][:10]
            sr_trace["channel"] = [f.hash
                                   for f, _b in channels["sr"]]

    # Union with provenance; cap by per-channel rank interleaving,
    # protections first (spec section 3).
    provenance: dict[str, dict[str, int]] = {}
    for name, ranked in channels.items():
        for rank, (frag, _score) in enumerate(ranked):
            provenance.setdefault(frag.hash, {})[name] = rank
    if len(provenance) > hybrid["union_cap"]:
        keep: list[str] = []
        keep_set: set[str] = set()
        for frag, _s in channels["protection"]:
            if frag.hash not in keep_set:
                keep.append(frag.hash)
                keep_set.add(frag.hash)
        channel_lists = [channels[name] for name in
                         ("lexical", "dense", "sr", "actr",
                          "settled", "semantic", "archive")
                         if name in channels]
        depth = 0
        while len(keep) < hybrid["union_cap"]:
            progressed = False
            for ranked in channel_lists:
                if depth < len(ranked):
                    progressed = True
                    h = ranked[depth][0].hash
                    if h not in keep_set and len(keep) < hybrid["union_cap"]:
                        keep.append(h)
                        keep_set.add(h)
            if not progressed:
                break
            depth += 1
        provenance = {h: provenance[h] for h in keep}

    frag_by_hash = {f.hash: f for f in fragments}
    frag_by_hash.update({f.hash: f for f in archived_admitted})
    entries: list[dict] = []
    for h, chans in provenance.items():
        frag = frag_by_hash[h]
        mq = _match_quality_cached(frag, content_cues)
        bm25_norm = min(1.0, bm25_scores[h] / max_bm25) \
            if max_bm25 else 0.0
        lexical_quality = (
            weights["mq_weight"] * mq
            + weights["bm25_weight"] * bm25_norm
            + weights["tfidf_weight"] * max(0.0, tfidf_scores[h]))
        novel = bool(actr.novel_content_tokens(frag, cues))
        anchor_hit = bool(anchor_set & set(frag.tokens))
        settled = is_settled(frag)
        echo = not novel
        components = {
            "lexical": round(weights["lexical_weight"]
                             * lexical_quality, 4),
            "dense": round(weights["dense_weight"]
                           * max(0.0, dense_sims.get(h, 0.0)), 4),
            "novel": round(weights["novel_weight"] if novel else 0.0, 4),
            "exact_anchor": round(
                weights["exact_anchor_weight"] if anchor_hit else 0.0, 4),
            "sr": round(weights["sr_weight"]
                        * sr_bias.get(h, 0.0), 4)
            if hybrid.get("sr_enabled") and sr_intent else 0.0,
            "non_derived": round(
                weights["nonderived_weight"]
                if not actr.is_internal_derived(frag) else 0.0, 4),
            "canon": round(
                weights["canon_weight"] if frag.canon else 0.0, 4),
            "settled": round(
                weights["settled_weight"] if settled else 0.0, 4),
            "echo": round(-weights["echo_penalty"] if echo else 0.0, 4),
            "stale": round(
                -weights["stale_penalty"] if frag.stale else 0.0, 4),
            "correction": round(
                -weights["correction_penalty"]
                if propagation_flag(frag) else 0.0, 4),
            "archive": round(
                -weights["archive_penalty"]
                if frag.archived else 0.0, 4),
        }
        gate_score = sum(components.values())
        entries.append({
            "fragment": frag,
            "activation": activations[h],
            "channels": sorted(chans),
            "channel_ranks": dict(chans),
            "lexical_quality": lexical_quality,
            "match_quality": mq,
            "bm25": bm25_scores[h],
            "tfidf": tfidf_scores[h],
            "novel_content": novel,
            "exact_anchor": anchor_hit,
            "settled": settled,
            "components": components,
            "sr_bias": round(sr_bias.get(h, 0.0), 4)
            if hybrid.get("sr_enabled") else 0.0,
            "pre_sr_score": gate_score - components["sr"],
            "gate_score": gate_score,
            "rerank_score": None,
            "rerank_normalized": None,
            "final_score": gate_score,
            "exception_flag": False,
        })

    entries.sort(key=lambda e: (-e["gate_score"], -e["activation"],
                                e["fragment"].hash))
    # SR crossing repair (spec 4/5.3) before rerank: protections
    # and contradicting canons keep their pre-SR precedence.
    if hybrid.get("sr_enabled") and weights["sr_weight"] > 0:
        entries, sr_repairs = _sr_crossing_repair(entries, df=index.df)
        sr_trace["repairs"] = sr_repairs
    # Continuation promotion gate: on a successor query, the
    # highest-bias candidate admitted by a non-SR channel is the
    # predicted answer; it moves ahead of the premise seed (the
    # lexical context anchor the query names). Non-premise
    # protection fragments block promotion; a contested
    # candidate cannot be promoted over a contradicting canon
    # ahead of it. Traced as a gate firing.
    sr_trace["promotion"] = None
    if sr_intent and hybrid.get("sr_enabled") \
            and weights["sr_weight"] > 0 and entries:
        premise = None
        for seed in sr_trace.get("seeds", []):
            if "lexical" in seed["sources"]:
                premise = seed["hash"]
                break
        eligible = [e for e in entries
                    if e["sr_bias"] >= 0.5
                    and e["fragment"].hash != premise
                    and ("lexical" in e["channels"]
                         or "dense" in e["channels"])]
        if eligible:
            best = max(eligible,
                       key=lambda e: (e["sr_bias"],
                                      e["gate_score"],
                                      e["fragment"].hash))
            idx = entries.index(best)
            blocked = False
            insert_at = 0
            for j, ahead in enumerate(entries[:idx]):
                if "protection" in ahead["channels"] \
                        and ahead["fragment"].hash != premise:
                    insert_at = j + 1
                if best["fragment"].contested \
                        and ahead["fragment"].canon \
                        and not ahead["fragment"].contested \
                        and _subject_overlap(
                            best["fragment"], ahead["fragment"],
                            index.df):
                    blocked = True
            if not blocked and insert_at < idx:
                entries.pop(idx)
                entries.insert(insert_at, best)
                sr_trace["promotion"] = {
                    "rule": "sr_continuation_promotion",
                    "promoted": best["fragment"].hash,
                    "bias": best["sr_bias"],
                    "from_index": idx,
                    "to_index": insert_at,
                    "premise": premise,
                }

    # Selective rerank (phase 3, spec section 6). Trigger first:
    # no trigger, no organ call — a rerank with no trigger is a
    # bug, so the call is structurally unreachable without one.
    # The organ reorders within the pool only; it never admits
    # non-union candidates, and truth gates + protection floor
    # below outrank it.
    pool_size = max(1, int(hybrid.get("rerank_pool", 8)))
    shortlist = entries[:pool_size]
    triggers = rerank_triggers(
        shortlist, channels, df=index.df,
        margin=float(hybrid.get("rerank_margin", 0.08)),
        confidence_floor=float(
            hybrid.get("rerank_confidence_floor", 0.55)))
    rerank_trace: dict = {
        "triggered": bool(triggers),
        "trigger": triggers,
        "fired": False,
        "status": "not_triggered" if not triggers else "pending",
        "pool": [e["fragment"].hash for e in shortlist],
        "pool_size": len(shortlist),
        "blend": weights["rerank_blend"],
        "deadline_ms": float(hybrid.get("rerank_deadline_ms", 3000.0)),
        "deadline_outcome": "not_fired",
        "cache_hits": 0,
        "ms": 0.0,
        "scores": {},
        "reranker_id": None,
        "actor": None,
    }
    if triggers and not hybrid.get("rerank_enabled", False):
        rerank_trace["status"] = "disabled"
    elif triggers and rerank is None:
        rerank_trace["status"] = "absent"
    elif triggers:
        service = rerank["service"]
        rerank_trace["reranker_id"] = service.active_id
        rerank_trace["actor"] = service.actor
        try:
            envelope = service.score_pool(
                rerank.get("query_text", query_text),
                [(e["fragment"].hash, e["fragment"].text)
                 for e in shortlist],
                deadline_ms=rerank_trace["deadline_ms"])
        except embed_mod.OrganUnavailable as exc:
            rerank_trace.update({
                "status": "fallback",
                "reason_class": exc.reason_class,
                "deadline_outcome": (
                    "exceeded" if exc.reason_class == "timeout"
                    else "organ_unavailable"),
            })
        else:
            if envelope.ok:
                value = envelope.value or {}
                normalized = value.get("normalized", {})
                raw_scores = value.get("scores", {})
                for entry in shortlist:
                    h = entry["fragment"].hash
                    if h in normalized:
                        entry["rerank_score"] = round(
                            raw_scores[h], 4)
                        entry["rerank_normalized"] = round(
                            normalized[h], 4)
                        entry["final_score"] = (
                            entry["gate_score"]
                            + weights["rerank_blend"]
                            * normalized[h])
                # Reorder within the pool only; the rest of the
                # union keeps gate order below the pool.
                shortlist.sort(
                    key=lambda e: (-e["final_score"],
                                   -e["gate_score"],
                                   -e["activation"],
                                   e["fragment"].hash))
                entries = shortlist + entries[pool_size:]
                rerank_trace.update({
                    "fired": True,
                    "status": "ok",
                    "deadline_outcome": "met",
                    "ms": value.get("ms", 0.0),
                    "cache_hits": value.get("cache_hits", 0),
                    "cache_misses": value.get("cache_misses", 0),
                    "scores": {
                        h: {"raw": round(raw_scores[h], 4),
                            "normalized": round(normalized[h], 4)}
                        for h in normalized},
                })
            else:
                rerank_trace.update({
                    "status": "fallback",
                    "reason_class": envelope.reason_class,
                    "deadline_outcome": "organ_unavailable",
                })

    ordered, gates = _apply_truth_gates(
        entries, cues, k, df=index.df,
        enabled=bool(hybrid.get("truth_gates_enabled", True)))
    final = ordered[:k]
    low_confidence = bool(
        final and final[0]["gate_score"] < 0.35
        and not any("protection" in e["channels"] or e["settled"]
                    for e in final))

    if trace is not None:
        trace.update({
            "cues": list(cues),
            "pipeline": "hybrid_phase4",
            "dense": dense_trace,
            "sr": sr_trace,
            "rerank": rerank_trace,
            "threshold": threshold,
            "stale_factor": stale_factor,
            "semantic": (None if semantic is None else {
                "weight": 0.0,
                "recall_threshold": recall_threshold,
                "admission_only": True,
            }),
            "anchors": anchors,
            "channels": {
                name: [[frag.hash, rank, round(score, 4)]
                       for rank, (frag, score) in enumerate(ranked)]
                for name, ranked in channels.items()
            },
            "union_size": len(entries),
            "candidates": [
                {
                    "hash": e["fragment"].hash,
                    "admitted_by": e["channels"][0] if e["channels"] else "",
                    "channels": e["channels"],
                    "channel_ranks": e["channel_ranks"],
                    "activation": round(e["activation"], 4),
                    "exact_coverage": round(
                        actr.exact_coverage(e["fragment"], cues), 4),
                    "match_quality": round(e["match_quality"], 4),
                    "bm25": round(e["bm25"], 4),
                    "tfidf": round(e["tfidf"], 4),
                    "semantic_similarity": round(
                        sims.get(e["fragment"].hash, 0.0), 4),
                    "dense_similarity": round(
                        dense_sims.get(e["fragment"].hash, 0.0), 4),
                    "gate_components": e["components"],
                    "sr_bias": e["sr_bias"],
                    "gate_score": round(e["gate_score"], 4),
                    "rerank_score": e["rerank_score"],
                    "rerank_normalized": e["rerank_normalized"],
                    "final_score": round(e["final_score"], 4),
                    "answer_score": round(e["final_score"], 4),
                    "novel_content": e["novel_content"],
                    "exact_anchor": e["exact_anchor"],
                    "settled": e["settled"],
                    "canon": bool(e["fragment"].canon),
                    "derived": actr.is_internal_derived(e["fragment"]),
                    "exception_flag": e["exception_flag"],
                    "archived": bool(e["fragment"].archived),
                    "correction": propagation_flag(e["fragment"]),
                }
                for e in sorted(entries,
                                key=lambda e: e["fragment"].hash)
            ],
            "gates_fired": gates,
            "low_confidence": low_confidence,
            "final": [e["fragment"].hash for e in final],
        })
    return [(e["fragment"], e["activation"]) for e in final]
