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


def occurrence_times(ledger) -> dict[str, list[int]]:
    """Fragment hash -> ledger seqs of its input events."""
    times: dict[str, list[int]] = {}
    for entry in ledger.entries():
        if entry["event"] == "input":
            h = content_hash(entry["data"].get("text", ""))
            times.setdefault(h, []).append(int(entry["seq"]))
    return times


def base_level(times: list[int], now: int, decay: float = DECAY) -> float:
    if not times:
        return float("-inf")
    total = sum((now - t + 1) ** -decay for t in times)
    return math.log(total)


def spreading(fragment: Fragment, cues: list[str]) -> float:
    if not cues:
        return 0.0
    chunk_vec = embed_mod.embed(fragment.text)
    total = 0.0
    for cue in cues:
        total += max(0.0, embed_mod.cosine(embed_mod.embed(cue), chunk_vec))
    return total


def activation(fragment: Fragment, times: dict[str, list[int]], now: int,
               cues: list[str] | None = None) -> float:
    b = base_level(times.get(fragment.hash, []), now)
    if b == float("-inf"):
        return b
    return b + spreading(fragment, cues or [])


def retrieve(memory: SymbolicMemory, ledger, cues: list[str],
             threshold: float = DEFAULT_THRESHOLD, k: int = 5) -> list[tuple[Fragment, float]]:
    """Chunks above threshold, ranked by activation (best first)."""
    times = occurrence_times(ledger)
    now = ledger.head()["seq"]
    scored = []
    for frag in memory.fragments():
        a = activation(frag, times, now, cues)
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
