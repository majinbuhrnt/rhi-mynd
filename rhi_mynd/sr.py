# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
"""Successor representation (hybrid retrieval phase 4, spec 5).

SR learns from what Mynd actually did, in ledger order — never
from synthetic pairs. Transition sources (spec 5.1):

1. Use transitions: fragments used by one use event
   (`host_query` hits, pulse `retrieval` hits) -> fragments used
   by the next use event. Total mass 1.0 per event pair,
   distributed over the ordered used sets by rank decay so a
   20-hit ask cannot flood the graph with 400 unit edges.
2. Co-retrieval transitions: fragments retrieved together in one
   event, symmetric edges, total mass 0.25 per fragment per event
   (0.25/(n-1) per pair).
3. Ingest-order transitions: consecutive non-loop `input` events
   in ledger order, edge weight 0.5. Captures topical runs in
   owner-fed material (a batch-ingested file's paragraphs arrive
   as consecutive inputs).

Excluded: loop echoes (`kind` starts `loop:`) as sources or
targets — Mynd talking to itself is not experience — and
conversational host_queries (greetings are not use).

Math (spec 5.2): sparse counts with ledger-seq decay
0.999**delta_seq applied at rebuild (deterministic, no wall
clock); row-normalize with Laplace alpha=0.1 over observed
successors only; occupancy M = sum_{i=1..I} (gamma T)^i,
gamma=0.85 default, I=12 or max change < 1e-6. The i=0 identity
term is omitted because a seed's self-occupancy is excluded from
its own bias by rule (see sr_bias), so identity can only ever
contribute to a fragment that is itself a seed.

Lesions are first-class (spec 5.3): mode in {intact, shifted,
random, off}. Shifted rotates successor rows by one over sorted
row keys (fixed deterministic offset); random permutes rows by
seeded RNG. Config validation refuses lesion modes unless
evaluation_mode is set (retrieval.hybrid_config_from).

Rebuild policy: the session caches the model and consolidates on
ingest — the cache key is the input-event count, so use
transitions accumulated since the last ingest fold in at the
next rebuild after new material arrives, and a run of asks never
learns from its own probe queries mid-flight. Rebuild is a full
sparse recompute (occupancy is global; touched-row incremental
updates would need the same Neumann series), cached so it runs
once per experience change, and ledgered as `sr_rebuilt`.
"""

from __future__ import annotations

import random

from .memory import content_hash

SR_GAMMA_DEFAULT = 0.85
SR_TERMS = 12
SR_ALPHA = 0.1
SR_DECAY = 0.999
USE_WEIGHT = 1.0
CO_RETRIEVAL_WEIGHT = 0.25
INGEST_WEIGHT = 0.5
LESION_MODES = ("shifted", "random")
SR_MODES = ("intact", "shifted", "random", "off")


class SRModel:
    """Built SR occupancy over fragment hashes."""

    def __init__(self, occupancy, transitions, rows, gamma, mode,
                 seq_range, edge_count):
        self.occupancy = occupancy          # {src: {dst: float}}
        self.transitions = transitions      # {src: {dst: float}} T
        self.rows = rows                    # source hashes with rows
        self.gamma = gamma
        self.mode = mode
        self.seq_range = seq_range          # (first_seq, last_seq)
        self.edge_count = edge_count

    def stats(self) -> dict:
        return {
            "edges": self.edge_count,
            "rows": len(self.rows),
            "gamma": self.gamma,
            "mode": self.mode,
            "ledger_seq_range": list(self.seq_range),
        }


def _used_hashes(entry) -> list[str]:
    data = entry.get("data") or {}
    if data.get("conversational"):
        return []
    out = []
    for hit in data.get("hits") or []:
        h = hit.get("hash") if isinstance(hit, dict) else None
        if h and h not in out:
            out.append(h)
    return out


def extract_counts(entries, valid_hashes=None):
    """Sparse transition counts from ledger entries (spec 5.1).

    Returns (counts, seq_range, edge_count). Counts are decayed
    by 0.999**(head_seq - event_seq). `valid_hashes`, when given,
    restricts sources and targets to the active fragment set —
    archived fragments never enter SR either."""
    entries = list(entries)
    if not entries:
        return {}, (0, 0), 0
    head_seq = int(entries[-1].get("seq", 0))
    first_seq = int(entries[0].get("seq", 0))
    counts: dict[str, dict[str, float]] = {}

    def ok(h):
        return valid_hashes is None or h in valid_hashes

    def add(src, dst, weight, seq):
        if src == dst or not ok(src) or not ok(dst):
            return
        decayed = weight * (SR_DECAY ** max(0, head_seq - seq))
        row = counts.setdefault(src, {})
        row[dst] = row.get(dst, 0.0) + decayed

    prev_input = None       # (hash, seq)
    prev_use = None         # (hashes, seq)
    for entry in entries:
        event = entry.get("event")
        seq = int(entry.get("seq", 0))
        data = entry.get("data") or {}
        if event == "input":
            kind = str(data.get("kind") or "text")
            if kind.startswith("loop:"):
                prev_input = None
                continue
            h = content_hash(data.get("text", ""))
            if prev_input is not None:
                add(prev_input[0], h, INGEST_WEIGHT, seq)
            prev_input = (h, seq)
        elif event in ("host_query", "retrieval"):
            used = [h for h in _used_hashes(entry) if ok(h)]
            if not used:
                continue
            # Co-retrieval: symmetric, 0.25 total per fragment.
            if len(used) > 1:
                pair_w = CO_RETRIEVAL_WEIGHT / (len(used) - 1)
                for a in used:
                    for b in used:
                        if a != b:
                            add(a, b, pair_w, seq)
            # Use transition from the previous use event: mass
            # 1.0, rank-decayed on both sides.
            if prev_use is not None:
                prev_hashes, _prev_seq = prev_use
                wa = [1.0 / (i + 1) for i in range(len(prev_hashes))]
                wb = [1.0 / (i + 1) for i in range(len(used))]
                sa, sb = sum(wa), sum(wb)
                for i, a in enumerate(prev_hashes):
                    for j, b in enumerate(used):
                        add(a, b,
                            USE_WEIGHT * (wa[i] / sa) * (wb[j] / sb),
                            seq)
            prev_use = (used, seq)
    edge_count = sum(len(row) for row in counts.values())
    return counts, (first_seq, head_seq), edge_count


def _transition_rows(counts):
    rows = {}
    for src, succ in counts.items():
        total = sum(succ.values()) + SR_ALPHA * len(succ)
        if total > 0:
            rows[src] = {dst: (c + SR_ALPHA) / total
                         for dst, c in succ.items()}
    return rows


def _apply_lesion(rows, mode, lesion_seed=7):
    if mode not in LESION_MODES or len(rows) < 2:
        return rows
    keys = sorted(rows)
    if mode == "shifted":
        # Successor rows rotated by a fixed offset (one position
        # over sorted keys — deterministic, hash-order based).
        return {k: rows[keys[(i + 1) % len(keys)]]
                for i, k in enumerate(keys)}
    perm = keys[:]
    random.Random(lesion_seed).shuffle(perm)
    return {k: rows[p] for k, p in zip(keys, perm)}


def build_sr_model(entries, gamma=SR_GAMMA_DEFAULT, mode="intact",
                   valid_hashes=None, lesion_seed=7) -> SRModel:
    """Build occupancy M = sum_{i=1..I} (gamma T)^i (sparse)."""
    counts, seq_range, edge_count = extract_counts(
        entries, valid_hashes=valid_hashes)
    rows = _apply_lesion(_transition_rows(counts), mode, lesion_seed)
    occupancy: dict[str, dict[str, float]] = {}
    frontier = {src: {dst: gamma * w for dst, w in row.items()}
                for src, row in rows.items()}
    for _term in range(SR_TERMS):
        max_change = 0.0
        for src, dist in frontier.items():
            occ_row = occupancy.setdefault(src, {})
            for dst, w in dist.items():
                occ_row[dst] = occ_row.get(dst, 0.0) + w
                if w > max_change:
                    max_change = w
        if max_change < 1e-6:
            break
        nxt: dict[str, dict[str, float]] = {}
        for src, dist in frontier.items():
            nxt_row = nxt.setdefault(src, {})
            for mid, w in dist.items():
                for dst, w2 in rows.get(mid, {}).items():
                    nxt_row[dst] = nxt_row.get(dst, 0.0) \
                        + gamma * w * w2
        frontier = {src: dist for src, dist in nxt.items() if dist}
        if not frontier:
            break
    return SRModel(occupancy, rows, sorted(rows), gamma, mode,
                   seq_range, edge_count)


def sr_bias(model: SRModel, seeds, candidate_hashes=None):
    """Normalized SR bias in [0,1] per fragment hash.

    `seeds` is [(hash, weight)]. bias(f) = sum over seeds of
    w_seed * M[seed][f], with a seed's contribution to itself
    excluded (no self-boost), normalized by the max over the
    candidate set (all fragments with bias when no candidate set
    is given). Returns (bias_dict, raw_dict)."""
    raw: dict[str, float] = {}
    seed_hashes = {h for h, _w in seeds}
    for seed, weight in seeds:
        for dst, occ in model.occupancy.get(seed, {}).items():
            if dst == seed:
                continue
            raw[dst] = raw.get(dst, 0.0) + weight * occ
    # A seed fragment still receives bias from other seeds; only
    # its own self-occupancy was excluded above.
    if candidate_hashes is not None:
        cand = [raw.get(h, 0.0) for h in candidate_hashes]
        peak = max(cand) if cand else 0.0
    else:
        peak = max(raw.values(), default=0.0)
    if peak <= 0:
        return {}, raw
    bias = {h: v / peak for h, v in raw.items() if v > 0}
    _ = seed_hashes
    return bias, raw


def previous_use_hashes(entries, cap=3) -> list[str]:
    """Fragments used by the most recent host_query (cross-ask
    context seeds, spec 5.2 / decision 12.5), top `cap` hits."""
    for entry in reversed(list(entries)):
        if entry.get("event") == "host_query":
            used = _used_hashes(entry)
            if used:
                return used[:cap]
    return []
