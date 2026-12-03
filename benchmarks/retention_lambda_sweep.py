"""Continuous-retention lambda sweep (v1.4.0).

Sweeps retention_protection_lambda over 0.1..1.0 (10 steps) plus
the default ln(2) anchor, on two regimes:

- the retention benchmark (50 facts, 20 queries — same protocol
  as benchmarks.run.task_memory_recall, parameterized by lambda);
- the long-horizon regime (benchmarks.provisional_long_horizon
  run_window body at provisional window 20, parameterized by
  lambda), with a window-0 baseline at the default lambda.

Gates (v1.4.0 spec):
(a) equivalence at default lambda: retention recall 8/20 and
    long-horizon w20 meets the ship criterion (recall 20/20,
    demotions > 0, full canons < w0 baseline);
(b) smoothness: adjacent-lambda steps must not flip retention
    recall to 20/20 with canon explosion (canon fraction of
    retained fragments > 0.60, the v1.0.0 calibration guard);
(c) a new default is adopted ONLY if some lambda dominates the
    default on both retention recall and canon count while
    keeping the long-horizon criterion.

Cells checkpoint to a JSON file so a long sweep can resume.
"""

from __future__ import annotations

import json
import math
import os
import tempfile

from benchmarks.provisional_long_horizon import (
    BLOCKS,
    EPHEMERAL,
    EPHEMERAL_BLOCKS,
    EPHEMERAL_TEXTS,
    TARGETS,
    TARGET_TEXTS,
    _filler,
)
from benchmarks.run import _configured_home
from benchmarks.tasks import FACTS, QUERIES
from rhi_mynd.api import MyndSession

TOP_K = 5
DEFAULT_LAMBDA = math.log(2.0)
GRID = [round(0.1 * i, 2) for i in range(1, 11)]


def run_retention_cell(lam: float) -> dict:
    with tempfile.TemporaryDirectory() as td:
        home = _configured_home(td, {"retention_protection_lambda": lam})
        with MyndSession.open(home) as session:
            rebirths = 0
            for text, _kw in FACTS:
                rebirths += session.ingest(text, source="benchmark")["rebirths"]
            fragments = session.mind.memory.fragments()
            fragment_texts = [f.text for f in fragments]
            canons = sum(1 for f in fragments if f.canon)
            hits = hits_at_1 = 0
            for query, target_idx in QUERIES:
                _fact, keyword = FACTS[target_idx]
                results = session.ask(query, k=TOP_K)
                hits += any(keyword in r["text"] for r in results)
                hits_at_1 += bool(results) and keyword in results[0]["text"]
            return {
                "lambda": lam,
                "hits": hits,
                "queries": len(QUERIES),
                "hit_at_1": hits_at_1,
                "fragments": len(fragments),
                "canons": canons,
                "canon_fraction": round(canons / len(fragments), 4)
                if fragments else 0.0,
                "rebirths": rebirths,
            }


def run_long_horizon_cell(lam: float, window: int = 20,
                          blocks: int = BLOCKS) -> dict:
    with tempfile.TemporaryDirectory() as td:
        home = _configured_home(td, {
            "canon_provisional_window": window,
            "retention_protection_lambda": lam,
        })
        with MyndSession.open(home) as session:
            pulses = asks = rebirths = 0

            def ingest(text: str) -> None:
                nonlocal pulses, rebirths
                rebirths += session.ingest(
                    text, source="long-horizon")["rebirths"]
                pulses += 1

            for text, _kw in FACTS:
                ingest(text)
            for b in range(blocks):
                for k in (0, 1):
                    ingest(TARGETS[(2 * b + k) % 20][0])
                ingest(_filler(b))
                if b < EPHEMERAL_BLOCKS:
                    ingest(EPHEMERAL[b % len(EPHEMERAL)][0])
                else:
                    ingest(_filler(1000 + b))
                for k in (0, 1):
                    session.ask(QUERIES[(2 * b + 10 + k) % 20][0])
                    asks += 1

            fragments = session.mind.memory.fragments()
            canons = [f for f in fragments if f.canon]
            full = [f for f in canons if not f.canon_provisional]
            events: dict[str, int] = {}
            for entry in session.mind.ledger.entries():
                events[entry["event"]] = events.get(entry["event"], 0) + 1
            fragment_texts = [f.text for f in fragments]
            hits = hits_at_1 = 0
            for query, target_idx in QUERIES:
                _fact, keyword = FACTS[target_idx]
                results = session.ask(query, k=TOP_K)
                hits += any(keyword in r["text"] for r in results)
                hits_at_1 += bool(results) and keyword in results[0]["text"]
            return {
                "lambda": lam,
                "window": window,
                "ingest_pulses": pulses,
                "asks": asks,
                "rebirths": events.get("rebirth_complete", 0),
                "canons_ratified": events.get("canon_ratified", 0),
                "canons_confirmed": events.get("canon_confirmed", 0),
                "canons_demoted": events.get("canon_demoted", 0),
                "fragments": len(fragments),
                "canons": len(canons),
                "full_canons": len(full),
                "durable_full_canons": sum(
                    1 for f in full if f.text in TARGET_TEXTS),
                "ephemeral_full_canons": sum(
                    1 for f in full if f.text in EPHEMERAL_TEXTS),
                "recall_hits": hits,
                "queries": len(QUERIES),
                "hit_at_1": hits_at_1,
            }


def _load_checkpoint(path: str) -> dict:
    if path and os.path.exists(path):
        with open(path, "r", encoding="utf-8") as fh:
            return json.load(fh)
    return {"retention": {}, "long_horizon": {}, "baseline_w0": None}


def _save_checkpoint(path: str, data: dict) -> None:
    if not path:
        return
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(data, fh, indent=2, sort_keys=True)


def run_sweep(checkpoint_path: str | None = None) -> dict:
    data = _load_checkpoint(checkpoint_path or "")
    lambdas = sorted(set(GRID + [round(DEFAULT_LAMBDA, 4)]))
    for lam in lambdas:
        key = f"{lam:.4f}"
        if key not in data["retention"]:
            data["retention"][key] = run_retention_cell(lam)
            _save_checkpoint(checkpoint_path or "", data)
            print(f"retention lambda={lam}: {data['retention'][key]}",
                  flush=True)
    if data["baseline_w0"] is None:
        data["baseline_w0"] = run_long_horizon_cell(DEFAULT_LAMBDA, window=0)
        _save_checkpoint(checkpoint_path or "", data)
        print(f"baseline w0 default lambda: {data['baseline_w0']}", flush=True)
    for lam in lambdas:
        key = f"{lam:.4f}"
        if key not in data["long_horizon"]:
            data["long_horizon"][key] = run_long_horizon_cell(lam, window=20)
            _save_checkpoint(checkpoint_path or "", data)
            print(f"long-horizon lambda={lam}: {data['long_horizon'][key]}",
                  flush=True)

    baseline = data["baseline_w0"]
    default_key = f"{round(DEFAULT_LAMBDA, 4):.4f}"
    default_ret = data["retention"][default_key]
    default_lh = data["long_horizon"][default_key]

    def lh_criterion(cell: dict) -> bool:
        return (cell["recall_hits"] >= baseline["recall_hits"]
                and cell["canons_demoted"] > 0
                and cell["full_canons"] < baseline["full_canons"])

    retention_rows = [data["retention"][f"{lam:.4f}"] for lam in lambdas]
    lh_rows = [data["long_horizon"][f"{lam:.4f}"] for lam in lambdas]
    max_ret_jump = 0
    cliffs = []
    for prev, cur in zip(retention_rows, retention_rows[1:]):
        jump = abs(cur["hits"] - prev["hits"])
        max_ret_jump = max(max_ret_jump, jump)
        # Spec cliff: one step flips recall 8/20 -> 20/20 (jump
        # >= 12) landing in canon explosion. Gradual passage
        # through intermediate recalls (the discrete system's
        # missing settings) is the smoothness being demonstrated.
        if jump >= 12 and max(prev["hits"], cur["hits"]) >= 20 \
                and cur["canon_fraction"] > 0.60:
            cliffs.append({"from_lambda": prev["lambda"],
                           "to_lambda": cur["lambda"],
                           "hits": cur["hits"],
                           "canon_fraction": cur["canon_fraction"]})
    max_lh_jump = max(
        (abs(cur["recall_hits"] - prev["recall_hits"])
         for prev, cur in zip(lh_rows, lh_rows[1:])), default=0)
    dominating = [
        row["lambda"] for row in retention_rows
        if row["hits"] > default_ret["hits"]
        and row["canons"] <= default_ret["canons"]
        and lh_criterion(data["long_horizon"][f"{row['lambda']:.4f}"])
    ]
    return {
        "schema": "rhi-mynd/retention-lambda-sweep@1",
        "grid": GRID,
        "default_lambda": DEFAULT_LAMBDA,
        "retention": retention_rows,
        "long_horizon_w20": lh_rows,
        "baseline_w0_default_lambda": baseline,
        "gate": {
            "equivalence_retention_hits_8": default_ret["hits"] == 8,
            "equivalence_long_horizon_criterion": lh_criterion(default_lh),
            "max_adjacent_retention_jump": max_ret_jump,
            "max_adjacent_long_horizon_jump": max_lh_jump,
            "cliffs": cliffs,
            "smooth": not cliffs,
            "dominating_lambdas": dominating,
            "adopt_new_default": bool(dominating),
        },
    }


if __name__ == "__main__":
    import sys

    out = sys.argv[1] if len(sys.argv) > 1 else None
    checkpoint = (out + ".checkpoint.json") if out else None
    result = run_sweep(checkpoint)
    text = json.dumps(result, indent=2, sort_keys=True)
    if out:
        with open(out, "w", encoding="utf-8") as fh:
            fh.write(text + "\n")
    print(json.dumps(result["gate"], indent=2))
