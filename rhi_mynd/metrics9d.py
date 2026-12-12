# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
"""9D emergence metrics — full set (trio seam, Stage C).

Framework: RHI Mynd Working Framework v0.2, section 3. Doc 18's 9D
candidate definitions, computed from real run state:

    entropy (normalized, H / log2(M); raw bits also reported)
    novelty = count of count-1 patterns
    divergence = unique / total loop outputs (doc 18's definition;
        pattern divergence labeled as fallback before any loop output)
    goal_strength = sum of active goal priorities (SOAR, C2)
    implicit_diversity, explicit_coverage (CLARION, C4)
    activation_variance (ACT-R base-level activations, C3)
    oct_coherence = C / M (OCT-1)
    emergence = entropy x divergence x implicit_diversity
                x (1 + goal_strength/10) x (1 + activation_variance)

The trio architecture (B, 2026-12-02): RHI Mynd produces the record,
The Sitting elicits it, 15D scores it. This module is the brain->instrument
seam. Terms whose components are not wired in are reported as missing
with reasons — never faked. The emergence number is a candidate
definition computed from a real logged run; it is unvalidated as a
measure (framework D13), and no 15D composite is computed anywhere in
Stage C: 15D scoring stays gated on rubrics and validation.
"""

from __future__ import annotations

import math
import statistics

from . import actr
from .memory import SymbolicMemory
from .oct1 import OctState


def compute_9d(memory: SymbolicMemory, oct_state: OctState,
               soar=None, clarion=None, loops=None, ledger=None) -> dict:
    counts = memory.pattern_counts()
    total = sum(counts.values())
    M = len(counts)

    if total > 0:
        entropy_bits = -sum((c / total) * math.log2(c / total) for c in counts.values())
    else:
        entropy_bits = 0.0
    entropy = (entropy_bits / math.log2(M)) if M > 1 else 0.0

    novelty = sum(1 for c in counts.values() if c == 1)
    oct_coherence = (oct_state.C / M) if M > 0 else None

    values: dict = {
        "entropy": entropy,
        "entropy_bits": entropy_bits,
        "novelty": novelty,
        "oct_coherence": oct_coherence,
    }
    missing: dict[str, str] = {}
    inputs: dict = {
        "C": oct_state.C,
        "M": M,
        "total_occurrences": total,
        "fragments": len(memory),
        "canons": sum(1 for f in memory.fragments() if f.canon),
    }

    # Divergence: doc 18 defines it over loop outputs.
    if loops is not None and loops.divergence() is not None:
        values["divergence"] = loops.divergence()
        inputs["divergence_source"] = "loop outputs (doc 18)"
    elif total > 0:
        values["divergence"] = M / total
        inputs["divergence_source"] = "pattern fallback (no loop outputs yet)"
    else:
        missing["divergence"] = "no patterns and no loop outputs"

    if soar is not None:
        values["goal_strength"] = soar.goal_strength()
    else:
        missing["goal_strength"] = "SOAR (C2) not wired in"

    if clarion is not None and soar is not None:
        cm = clarion.metrics(memory, soar)
        values["implicit_diversity"] = cm["implicit_diversity"]
        values["explicit_coverage"] = cm["explicit_coverage"]
    else:
        missing["implicit_diversity"] = "CLARION (C4) not wired in"
        missing["explicit_coverage"] = "CLARION (C4) not wired in"

    if ledger is not None:
        values["activation_variance"] = actr.activation_variance(memory, ledger)
    else:
        missing["activation_variance"] = "ACT-R (C3) needs the ledger for occurrence times"

    strengths = [f.strength for f in memory.fragments()]
    inputs["strength_variance_analog"] = (
        statistics.pvariance(strengths) if strengths else 0.0
    )

    needed = ["entropy", "divergence", "implicit_diversity",
              "goal_strength", "activation_variance"]
    absent = [n for n in needed if n not in values]
    if not absent:
        values["emergence_score"] = (
            values["entropy"]
            * values["divergence"]
            * values["implicit_diversity"]
            * (1 + values["goal_strength"] / 10)
            * (1 + values["activation_variance"])
        )
    else:
        missing["emergence_score"] = f"missing terms: {', '.join(absent)}"

    return {"values": values, "inputs": inputs, "missing": missing}


def summarize_series(samples: list[dict]) -> dict:
    """Time-averaged summary over compute_9d samples (v0.6.1).

    Final-state 9D is a noisy snapshot (framework §3, calibration
    evidence). The time-averaged form reports mean, standard
    deviation, min, and max per metric across samples taken during a
    run, plus the final-state value for comparison. Metrics missing
    from a sample are skipped for that sample, never imputed.
    """
    keys: list[str] = []
    for s in samples:
        for k in s.get("values", {}):
            if k not in keys:
                keys.append(k)
    summary: dict = {"samples": len(samples), "metrics": {}}
    for k in keys:
        vals = [s["values"][k] for s in samples
                if isinstance(s.get("values", {}).get(k), (int, float))]
        if not vals:
            continue
        summary["metrics"][k] = {
            "n": len(vals),
            "mean": statistics.fmean(vals),
            "stdev": statistics.pstdev(vals) if len(vals) > 1 else 0.0,
            "min": min(vals),
            "max": max(vals),
            "final": vals[-1],
        }
    return summary
