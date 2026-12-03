"""Loop-learning A/B measurement (v0.8.1 protocol, v1.4.0 re-run).

Protocol (unchanged from v0.8.1): RhiMynd threshold=30, bigram
patterns, 48 ingests cycling 6 crafted lines, default loop seed.
Four configurations: both halves off (v0.8.0 rules), both on,
causal penalty only, use reward only.

v1.4.0 gate: with both on, reward:penalty ratio >= 0.85, no
retention regression (measured separately by the retention
benchmark), and no loop weight pinned at a bound [0.25, 2.0] for
>90% of pulses. Bound occupancy is sampled after every ingest
pulse.

Historical v0.8.1 numbers (same protocol): off 42R/56P (0.750),
both on 34R/49P (0.694). v1.4.0 changes what "use" and "causal"
mean (next-cycle use in full; marginal-load penalty), so the
both-on cell is the measurement; the off cell re-baselines the
same trajectories under v0.8.0 rules.
"""

from __future__ import annotations

import json
import os
import tempfile

from rhi_mynd.loops import WEIGHT_MAX, WEIGHT_MIN
from rhi_mynd.mynd import RhiMynd

LINES = [
    "patterns repeat in tides and seasons",
    "patterns repeat in heartbeats and breath",
    "memory reconstructs what patterns repeat",
    "patterns repeat in tides and seasons",
    "loops rehearse patterns until they hold",
    "patterns repeat in heartbeats and breath",
]

V081_BASELINE = {
    "both_off": {"rewards": 42, "penalties": 56, "ratio": 0.750},
    "both_on": {"rewards": 34, "penalties": 49, "ratio": 0.694},
}


def run_cell(causal: bool, use_reward: bool) -> dict:
    with tempfile.TemporaryDirectory() as tmp:
        mind = RhiMynd(os.path.join(tmp, "ledger.jsonl"), threshold=30.0,
                       pattern_mode="bigram",
                       loop_learning_causal_penalty=causal,
                       loop_learning_use_reward=use_reward)
        rebirths = 0
        bound_pulses: dict[str, int] = {l.name: 0 for l in mind.loops.loops}
        pulses = 0
        for i in range(48):
            rebirths += mind.ingest(LINES[i % len(LINES)]).rebirths
            pulses += 1
            for loop in mind.loops.loops:
                if loop.weight <= WEIGHT_MIN + 1e-9 or loop.weight >= WEIGHT_MAX - 1e-9:
                    bound_pulses[loop.name] += 1
        learning = mind.loops.stats()["learning"]
        rewards = learning["rewards"]
        penalties = learning["penalties"]
        weights = mind.loops.stats()["weights"]
        max_bound_fraction = max(
            (n / pulses for n in bound_pulses.values()), default=0.0)
        return {
            "causal_penalty": causal,
            "use_reward": use_reward,
            "rewards": rewards,
            "penalties": penalties,
            "ratio": round(rewards / penalties, 4) if penalties else None,
            "penalties_avoided": learning["penalties_avoided"],
            "rewards_expired": learning["rewards_expired"],
            "rebirths": rebirths,
            "pulses": pulses,
            "weights_final": weights,
            "weights_within_bounds": all(
                WEIGHT_MIN - 1e-9 <= w <= WEIGHT_MAX + 1e-9
                for w in weights.values()),
            "bound_pulses_by_loop": bound_pulses,
            "max_bound_fraction": round(max_bound_fraction, 4),
            "no_weight_pinned_over_90pct": max_bound_fraction <= 0.90,
        }


def run_ab() -> dict:
    cells = {
        "both_off": run_cell(False, False),
        "both_on": run_cell(True, True),
        "causal_only": run_cell(True, False),
        "use_only": run_cell(False, True),
    }
    both_on = cells["both_on"]
    return {
        "schema": "rhi-mynd/loop-learning-ab@1",
        "protocol": {
            "threshold": 30.0,
            "pattern_mode": "bigram",
            "ingests": 48,
            "lines": LINES,
            "loop_seed": 20261202,
        },
        "v081_baseline": V081_BASELINE,
        "cells": cells,
        "gate": {
            "ratio_target": 0.85,
            "ratio_met": (both_on["ratio"] is not None
                          and both_on["ratio"] >= 0.85),
            "weights_within_bounds": both_on["weights_within_bounds"],
            "no_weight_pinned_over_90pct":
                both_on["no_weight_pinned_over_90pct"],
        },
    }


if __name__ == "__main__":
    import sys

    result = run_ab()
    out = sys.argv[1] if len(sys.argv) > 1 else None
    text = json.dumps(result, indent=2, sort_keys=True)
    if out:
        with open(out, "w", encoding="utf-8") as fh:
            fh.write(text + "\n")
    for name, cell in result["cells"].items():
        print(f"{name}: {cell['rewards']}R/{cell['penalties']}P "
              f"ratio={cell['ratio']} avoided={cell['penalties_avoided']} "
              f"expired={cell['rewards_expired']} rebirths={cell['rebirths']} "
              f"max_bound_fraction={cell['max_bound_fraction']}")
    print("gate:", result["gate"])
