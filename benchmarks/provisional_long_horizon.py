"""Long-horizon provisional-canon test (v1.0.0 spec section 4).

Reruns the v0.8.2 window sweep (canon_provisional_window in
{0, 5, 10, 20}) in a 1000+ pulse regime where canons actually
get reused. The v0.8.2 retention regime could not earn
confirmation: only 4 of 18 canons were ever reused during
ingest, and demotion removed load-bearing retention.

Regime (deterministic, identical across windows):
- Phase A: ingest the 50 benchmark FACTS once.
- Phase B: 275 blocks x 4 ingest pulses (1100 pulses; 1150
  total). Each block ingests 2 durable facts (the 20
  recall-query targets, rotating), 1 unique filler, and 1
  ephemeral fact (the 30 non-target facts, rotating) for the
  first 80 blocks, then a second unique filler. After each
  block, 2 durable recall queries are asked (offset rotation).
  Durable facts are thus touched (re-ingested or retrieved)
  every ~20 pulses; ephemeral facts stop being touched after
  block 80. Touch intervals are measured in rebirth cycles
  from ingest return values.
- Final: canon counts (full vs provisional), ledger event
  counts (ratified / confirmed / demoted), and recall on the
  20 fixed queries.

Ship criterion (same as v0.8.2): recall >= baseline (window 0)
AND demotions > 0 AND full canons < baseline full canons.
This script reports; it never flips the default.

Usage:
    python3 -m benchmarks.provisional_long_horizon [--out PATH]

Writes evidence/provisional_long_horizon_v100.json by default.
Long runs are quadratic in ledger scans (ACT-R/CLARION read
ledger history per pulse); expect minutes per window.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import tempfile
import time
import tomllib
from datetime import datetime, timezone

_REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _REPO_ROOT not in sys.path:
    sys.path.insert(0, _REPO_ROOT)

from benchmarks.run import TOP_K, _configured_home
from benchmarks.tasks import FACTS, QUERIES
from rhi_mynd.api import MyndSession

SCHEMA = "rhi-mynd/provisional-long-horizon@1"
DEFAULT_OUT = os.path.join(
    _REPO_ROOT, "evidence", "provisional_long_horizon_v100.json")
WINDOWS = (0, 5, 10, 20)
BLOCKS = 275
EPHEMERAL_BLOCKS = 80

TARGET_IDX = [i for _q, i in QUERIES]
TARGETS = [FACTS[i] for i in TARGET_IDX]
EPHEMERAL = [f for j, f in enumerate(FACTS) if j not in TARGET_IDX]
TARGET_TEXTS = {t for t, _ in TARGETS}
EPHEMERAL_TEXTS = {t for t, _ in EPHEMERAL}

_ADJ = ["amber", "brisk", "copper", "drowsy", "ember", "frosty",
        "gentle", "hollow", "ivory", "juniper", "kindled", "lunar",
        "mellow", "nimble", "ochre", "patient", "quiet", "rustic",
        "saffron", "tidal", "umber", "velvet", "willow", "yonder"]
_NOUN = ["anchor", "basket", "cinder", "dagger", "engine", "falcon",
         "garden", "harbor", "inkwell", "jacket", "kettle", "ladder",
         "mirror", "needle", "orchard", "pencil", "quilt", "ribbon",
         "saddle", "trowel", "umbrella", "violin", "wallet",
         "yardstick"]
_VERB = ["rests", "gleams", "waits", "hums", "leans", "drifts",
         "settles", "shines", "turns", "gathers", "lingers",
         "watches", "circles", "rises", "sleeps", "trembles",
         "glows", "stands", "hangs", "rolls", "sits", "lies",
         "points", "turns"]
_PREP = ["beside", "under", "beyond", "across", "within", "behind",
         "above", "near", "along", "past", "before", "after"]


def _filler(n: int) -> str:
    return (f"the {_ADJ[(n * 7 + 3) % 24]} {_NOUN[(n * 11 + 5) % 24]} "
            f"{_VERB[(n * 13 + 1) % 24]} {_PREP[(n * 5 + 2) % 12]} "
            f"the {_ADJ[(n * 17 + 9) % 24]} {_NOUN[(n * 19 + 7) % 24]} "
            f"marker{n}")


def _version() -> str:
    try:
        with open(os.path.join(_REPO_ROOT, "pyproject.toml"), "rb") as fh:
            return str(tomllib.load(fh)["project"]["version"])
    except Exception:
        return "unknown"


def run_window(window: int, blocks: int = BLOCKS) -> dict:
    with tempfile.TemporaryDirectory() as td:
        home = _configured_home(td, {"canon_provisional_window": window})
        with MyndSession.open(home) as session:
            pulses = 0
            asks = 0
            rebirths = 0
            touch_cycles: dict[int, list[int]] = {i: [] for i in range(20)}

            def ingest(text: str) -> None:
                nonlocal pulses, rebirths
                rebirths += session.ingest(
                    text, source="long-horizon")["rebirths"]
                pulses += 1

            for text, _kw in FACTS:
                ingest(text)
            for b in range(blocks):
                for k in (0, 1):
                    ti = (2 * b + k) % 20
                    ingest(TARGETS[ti][0])
                    touch_cycles[ti].append(rebirths)
                ingest(_filler(b))
                if b < EPHEMERAL_BLOCKS:
                    ingest(EPHEMERAL[b % len(EPHEMERAL)][0])
                else:
                    ingest(_filler(1000 + b))
                for k in (0, 1):
                    qi = (2 * b + 10 + k) % 20
                    session.ask(QUERIES[qi][0])
                    asks += 1
                    touch_cycles[qi].append(rebirths)

            fragments = session.mind.memory.fragments()
            canons = [f for f in fragments if f.canon]
            full = [f for f in canons if not f.canon_provisional]
            provisional = [f for f in canons if f.canon_provisional]
            events: dict[str, int] = {}
            for entry in session.mind.ledger.entries():
                events[entry["event"]] = events.get(entry["event"], 0) + 1
            fragment_texts = [f.text for f in fragments]
            hits = hits_at_1 = targets_retained = 0
            for query, target_idx in QUERIES:
                _fact, keyword = FACTS[target_idx]
                targets_retained += any(
                    keyword in t for t in fragment_texts)
                results = session.ask(query, k=TOP_K)
                hits += any(keyword in r["text"] for r in results)
                hits_at_1 += bool(results) and keyword in results[0]["text"]
            intervals: list[int] = []
            for cycles in touch_cycles.values():
                intervals.extend(
                    cycles[i + 1] - cycles[i]
                    for i in range(len(cycles) - 1))
            return {
                "window": window,
                "ingest_pulses": pulses,
                "asks": asks,
                "rebirths": events.get("rebirth_complete", 0),
                "collapses": events.get("collapse_detected", 0),
                "unresolved_collapses": events.get("collapse_unresolved", 0),
                "canons_ratified": events.get("canon_ratified", 0),
                "canons_confirmed": events.get("canon_confirmed", 0),
                "canons_demoted": events.get("canon_demoted", 0),
                "fragments": len(fragments),
                "canons": len(canons),
                "full_canons": len(full),
                "provisional_canons": len(provisional),
                "durable_canons": sum(
                    1 for f in canons if f.text in TARGET_TEXTS),
                "durable_full_canons": sum(
                    1 for f in full if f.text in TARGET_TEXTS),
                "ephemeral_canons": sum(
                    1 for f in canons if f.text in EPHEMERAL_TEXTS),
                "ephemeral_full_canons": sum(
                    1 for f in full if f.text in EPHEMERAL_TEXTS),
                "recall_hits": hits,
                "queries": len(QUERIES),
                "hit_at_1": hits_at_1,
                "targets_retained": targets_retained,
                "touch_interval_cycles": {
                    "mean": round(sum(intervals) / len(intervals), 2)
                            if intervals else None,
                    "max": max(intervals) if intervals else None,
                    "touches": sum(len(v) for v in touch_cycles.values()),
                },
            }


def run_sweep(blocks: int = BLOCKS, checkpoint_path: str | None = None) -> dict:
    rows = []
    done: dict[int, dict] = {}
    if checkpoint_path and os.path.exists(checkpoint_path):
        try:
            with open(checkpoint_path, encoding="utf-8") as fh:
                saved = json.load(fh)
            if saved.get("blocks") == blocks:
                done = {int(r["window"]): r for r in saved.get("rows", [])}
        except (OSError, ValueError, KeyError, TypeError):
            done = {}
    for window in WINDOWS:
        if window in done:
            row = done[window]
            print(f"window {window}: resumed from checkpoint "
                  f"(recall {row['recall_hits']}/20)", flush=True)
            rows.append(row)
            continue
        start = time.time()
        row = run_window(window, blocks)
        row["seconds"] = round(time.time() - start, 1)
        rows.append(row)
        print(f"window {window}: recall {row['recall_hits']}/20, "
              f"full {row['full_canons']}, demotions "
              f"{row['canons_demoted']}, confirmations "
              f"{row['canons_confirmed']} ({row['seconds']}s)",
              flush=True)
        if checkpoint_path:
            with open(checkpoint_path, "w", encoding="utf-8") as fh:
                json.dump({"blocks": blocks, "rows": rows}, fh, indent=2)
    baseline = rows[0]
    for row in rows:
        row["meets_ship_criterion"] = bool(
            row["window"] > 0
            and row["recall_hits"] >= baseline["recall_hits"]
            and row["canons_demoted"] > 0
            and row["full_canons"] < baseline["full_canons"])
    qualifying = [r for r in rows if r["meets_ship_criterion"]]
    if qualifying:
        best = min(qualifying, key=lambda r: r["window"])
        verdict = (
            f"Window {best['window']} meets the ship criterion in "
            f"the long-horizon regime: recall {best['recall_hits']}/20 "
            f">= baseline {baseline['recall_hits']}/20, demotions "
            f"{best['canons_demoted']} > 0, full canons "
            f"{best['full_canons']} < baseline {baseline['full_canons']}.")
        recommendation = (
            f"Recommend integration consider default window "
            f"{best['window']} (smallest qualifying window); this "
            f"script does not flip the default.")
    else:
        verdict = (
            "No window meets the ship criterion in the long-horizon "
            "regime either. The mechanism stays disabled by default; "
            "the table is the result.")
        recommendation = (
            "Keep canon_provisional_window=0. Provisional canons "
            "remain an opt-in mechanism with two published negative "
            "gates (short and long horizon).")
    return {
        "schema": SCHEMA,
        "date": datetime.now(timezone.utc).date().isoformat(),
        "ran_at": datetime.now(timezone.utc).isoformat(),
        "version": _version(),
        "regime": {
            "phase_a": "ingest 50 benchmark FACTS once",
            "phase_b": f"{blocks} blocks x 4 ingest pulses; per block "
                       "2 durable target ingests (rotating 20), 1 "
                       "unique filler, 1 ephemeral ingest (rotating "
                       f"30 non-targets) for first {EPHEMERAL_BLOCKS} "
                       "blocks then a second unique filler; 2 durable "
                       "queries asked per block (offset rotation)",
            "total_ingest_pulses": 50 + 4 * blocks,
            "durable_set": "the 20 recall-query target facts",
            "ephemeral_set": "the 30 non-target facts; untouched "
                             f"after block {EPHEMERAL_BLOCKS}",
            "recall": "20 fixed QUERIES, top_k=5, measured at end",
        },
        "ship_criterion": "recall >= baseline (window 0) AND "
                          "demotions > 0 AND full canons < baseline "
                          "full canons",
        "baseline": baseline,
        "windows": rows,
        "verdict": verdict,
        "recommendation": recommendation,
        "honest_limits": [
            "One synthetic regime: durable reuse is scheduled, not "
            "organic; touch intervals are reported so the reuse "
            "premise is checkable.",
            "Unique fillers carry a unique marker token; rarity "
            "selection may favor them equally in every window.",
            "Recall is measured on the durable set only; ephemeral "
            "retention is reported via canon counts, not recall.",
            "Long runs are quadratic in ledger scans; timings are "
            "single-machine and not comparable across hardware.",
        ],
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", default=DEFAULT_OUT)
    parser.add_argument("--blocks", type=int, default=BLOCKS)
    parser.add_argument("--checkpoint", default=None,
                        help="per-window checkpoint JSON "
                             "(default: <out>.partial.json)")
    args = parser.parse_args()
    checkpoint = args.checkpoint or (args.out + ".partial.json")
    report = run_sweep(args.blocks, checkpoint_path=checkpoint)
    with open(args.out, "w", encoding="utf-8") as fh:
        json.dump(report, fh, indent=2)
    if os.path.exists(checkpoint):
        os.remove(checkpoint)
    print(report["verdict"])
    print(report["recommendation"])
    print(f"evidence written to {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
