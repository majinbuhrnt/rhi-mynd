# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
"""Hybrid retrieval phases 1-2 — lexical union + gate ranking,
dense organ channel.

Spec: mynd-hybrid-retrieval-sr-spec-2026-12-11.md sections 3, 4, 7,
10, 11. Candidate generation is a union of channels, each
contributing candidates with provenance tags; no channel can erase
another channel's candidate. Final ordering is a sum of bounded,
individually ablatable gate terms, then deterministic post-rank
truth gates. SR and reranker weights stay 0 until their phases are
built and judged.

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
  semantic   owner-enabled v1.3 similarity admission (recall only)

Gate score (spec section 4, SR/rerank terms at 0):
  score = lexical_weight * lexical_quality
        + dense_weight * dense_similarity (floored cosine)
        + novel_weight * novel_content
        + exact_anchor_weight * exact_anchor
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
from .memory import Fragment, SymbolicMemory, tokenize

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
    # Phase 2: dense term live. Spec section 4 default was 0.6;
    # the dev-split ablation grid (weights 0/0.3/0.6/0.9/1.0)
    # showed hit1/lure/exact flat from 0.3 up and Hit@5 best at
    # the 1.0 cap, so 1.0 ships. It only contributes when a model
    # organ is configured and answering; hash/absent/down organ
    # means component 0.
    "dense_weight": 1.0,
    "sr_weight": 0.0,
    "rerank_blend": 0.0,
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
    # Spec section 10 caps; SR/rerank additionally forced to 0 in
    # hybrid_config_from until their phases are built and judged.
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


DENSE_RECALL_TOPN = 20
DENSE_RECALL_FLOOR = 0.25


def hybrid_config_from(config: dict | None) -> dict:
    """Effective hybrid config from a store config dict.

    `hybrid_retrieval` (bool) enables the pipeline. Weight keys are
    `hybrid_<name>` in the store config (e.g. hybrid_novel_weight);
    spec section 10 top-level aliases (`dense_weight`,
    `dense_recall_topn`, `dense_recall_floor`) are honored when the
    hybrid_ key is absent — new keys win. Values clamp to their
    caps, unparseable values fall back to defaults. SR/rerank
    weights are forced to 0 until those phases are built and
    judged. `dense_retrieval` (default True) gates the dense
    channel; it still needs a configured model organ to fire."""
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
    for forced in ("sr_weight", "rerank_blend"):
        weights[forced] = 0.0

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
    }


def hybrid_config_digest(threshold: float, stale_factor: float,
                         semantic: dict | None,
                         hybrid: dict) -> str:
    """Config digest covering the hybrid pipeline actually used."""
    payload = {
        "pipeline": "hybrid_phase2",
        "dense_enabled": hybrid.get("dense_enabled", True),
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
                       k: int, df: dict | None = None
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

    if order:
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

        # Protection floor: protection-channel fragments stay
        # within the first 3 unless a truth gate above demoted
        # them (recorded); the floor never undoes a truth gate.
        gate_demoted = {g["demoted"] for g in gates if g["demoted"]}
        protected = [e for e in order
                     if "protection" in e["channels"]
                     and e["fragment"].hash not in gate_demoted]
        for entry in protected:
            if order.index(entry) > 2:
                move_to(entry, 2, "protection_floor", None)

    return order, gates


def answering_candidates_hybrid(
        memory: SymbolicMemory, ledger, cues: list[str],
        query_text: str = "",
        threshold: float = actr.DEFAULT_THRESHOLD, k: int = 5,
        stale_factor: float = actr.DEFAULT_STALE_FACTOR,
        semantic: dict | None = None,
        hybrid: dict | None = None,
        trace: dict | None = None,
        dense: dict | None = None,
) -> list[tuple[Fragment, float]]:
    """Hybrid answering candidates: channel union + gate ranking
    + post-rank truth gates. Same return contract as
    actr.answering_candidates: [(fragment, true activation)].

    `dense` (phase 2) is {"service": EmbeddingService,
    "query_text": str} for the organ channel; None (or a hash
    service, or a down organ) means phase-1 behavior exactly,
    with the fallback recorded in the trace."""
    hybrid = hybrid or hybrid_config_from({"hybrid_retrieval": True})
    weights = hybrid["weights"]
    if not cues:
        hits = actr.retrieve(memory, ledger, cues, threshold=threshold,
                             k=k, stale_factor=stale_factor)
        if trace is not None:
            trace.update({
                "cues": [], "pipeline": "hybrid_phase2",
                "fallback": "plain_actr_no_cues",
                "channels": {}, "candidates": [], "gates_fired": [],
                "final": [f.hash for f, _a in hits],
            })
        return hits

    fragments = list(memory.fragments())  # archived never enter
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

    anchors = exact_anchors(query_text, cues, index.df)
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
                         ("lexical", "dense", "actr", "settled",
                          "semantic")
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
    entries: list[dict] = []
    for h, chans in provenance.items():
        frag = frag_by_hash[h]
        mq = _match_quality_cached(frag, content_cues)
        bm25_norm = bm25_scores[h] / max_bm25 if max_bm25 else 0.0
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
            "sr": 0.0,
            "non_derived": round(
                weights["nonderived_weight"]
                if not frag.kind.startswith("loop:") else 0.0, 4),
            "canon": round(
                weights["canon_weight"] if frag.canon else 0.0, 4),
            "settled": round(
                weights["settled_weight"] if settled else 0.0, 4),
            "echo": round(-weights["echo_penalty"] if echo else 0.0, 4),
            "stale": round(
                -weights["stale_penalty"] if frag.stale else 0.0, 4),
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
            "gate_score": gate_score,
            "exception_flag": False,
        })

    entries.sort(key=lambda e: (-e["gate_score"], -e["activation"],
                                e["fragment"].hash))
    ordered, gates = _apply_truth_gates(entries, cues, k, df=index.df)
    final = ordered[:k]
    low_confidence = bool(
        final and final[0]["gate_score"] < 0.35
        and not any("protection" in e["channels"] or e["settled"]
                    for e in final))

    if trace is not None:
        trace.update({
            "cues": list(cues),
            "pipeline": "hybrid_phase2",
            "dense": dense_trace,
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
                    "gate_score": round(e["gate_score"], 4),
                    "answer_score": round(e["gate_score"], 4),
                    "novel_content": e["novel_content"],
                    "exact_anchor": e["exact_anchor"],
                    "settled": e["settled"],
                    "canon": bool(e["fragment"].canon),
                    "derived": e["fragment"].kind.startswith("loop:"),
                    "exception_flag": e["exception_flag"],
                }
                for e in sorted(entries,
                                key=lambda e: e["fragment"].hash)
            ],
            "gates_fired": gates,
            "low_confidence": low_confidence,
            "final": [e["fragment"].hash for e in final],
        })
    return [(e["fragment"], e["activation"]) for e in final]
