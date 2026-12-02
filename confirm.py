"""Multi-seed confirmation of the calibration ruling.

The calibration grid ran one seed per cell. This confirms the ruled
default (bigram, T=240) against the smallest qualifying alternative
(bigram, T=60) and the chain-historical config (token, T=15) across
5 seeds x 4 regimes. Seeds vary loop RNG and input streams.

Confirmation criteria for the ruled default:
- zero unresolved collapses across all seeds/regimes
- mixed-regime retention within 0.05 of T=60's mean
- mixed collapse rate below T=60's mean

Run:  python3 confirm.py
"""

from __future__ import annotations

import json
import os
import statistics
from datetime import datetime, timezone

from calibrate import PULSES, run_cell

CONFIGS = [
    ("bigram", 240.0, False, "ruled default (bigram T=240)"),
    ("bigram", 60.0, False, "smallest qualifying (bigram T=60)"),
    ("token", 15.0, False, "chain historical (token T=15)"),
]
SEEDS = [1, 2, 3, 4, 5]
REGIMES = ("novelty", "repetition", "mixed", "loop_driven")


def agg(values: list[float]) -> str:
    if len(values) == 1:
        return f"{values[0]:.3f}"
    return f"{statistics.mean(values):.3f} ± {statistics.stdev(values):.3f}"


def main() -> int:
    ts = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    results = []
    for granularity, t, drag, label in CONFIGS:
        for regime in REGIMES:
            for seed in SEEDS:
                cell = run_cell(regime, t, granularity, drag, seed=seed)
                cell["config"] = label
                results.append(cell)
                print(f"{label:38s} {regime:12s} seed={seed} "
                      f"retention={cell['retention']:.2f} rate={cell['collapse_rate']:.3f} "
                      f"pats={cell['mean_patterns']:.1f} unres={cell['unresolved']}")

    run_dir = os.path.join(os.path.dirname(__file__), "runs")
    json_path = os.path.join(run_dir, f"confirmation_{ts}.json")
    md_path = os.path.join(run_dir, f"confirmation_{ts}.md")
    with open(json_path, "w", encoding="utf-8") as fh:
        json.dump(results, fh, indent=2)

    lines = [
        "# Calibration ruling — multi-seed confirmation",
        "",
        f"Run {ts}. {len(SEEDS)} seeds x {len(REGIMES)} regimes x {PULSES} pulses.",
        "Values are mean ± sd across seeds.",
        "",
    ]
    verdicts = {}
    for granularity, t, drag, label in CONFIGS:
        lines.append(f"## {label}")
        lines.append("")
        lines.append("| regime | retention | collapse rate | mean patterns | canons | unresolved (total) | emergence |")
        lines.append("|---|---|---|---|---|---|---|")
        for regime in REGIMES:
            cells = [c for c in results if c["config"] == label and c["regime"] == regime]
            lines.append(
                f"| {regime} | {agg([c['retention'] for c in cells])} | "
                f"{agg([c['collapse_rate'] for c in cells])} | "
                f"{agg([c['mean_patterns'] for c in cells])} | "
                f"{agg([float(c['canons']) for c in cells])} | "
                f"{sum(c['unresolved'] for c in cells)} | "
                f"{agg([c['emergence'] or 0.0 for c in cells])} |"
            )
        lines.append("")
        verdicts[label] = {
            "unresolved_total": sum(c["unresolved"] for c in results if c["config"] == label),
            "mixed_retention": statistics.mean(
                c["retention"] for c in results
                if c["config"] == label and c["regime"] == "mixed"),
            "mixed_rate": statistics.mean(
                c["collapse_rate"] for c in results
                if c["config"] == label and c["regime"] == "mixed"),
        }

    ruled = verdicts["ruled default (bigram T=240)"]
    alt = verdicts["smallest qualifying (bigram T=60)"]
    checks = [
        ("zero unresolved collapses", ruled["unresolved_total"] == 0),
        ("mixed retention within 0.05 of T=60",
         ruled["mixed_retention"] >= alt["mixed_retention"] - 0.05),
        ("mixed collapse rate below T=60", ruled["mixed_rate"] < alt["mixed_rate"]),
    ]
    lines.append("## Verdict")
    lines.append("")
    for name, ok in checks:
        lines.append(f"- {name}: {'PASS' if ok else 'FAIL'}")
    confirmed = all(ok for _, ok in checks)
    lines.append("")
    lines.append(f"**Ruled default {'CONFIRMED' if confirmed else 'NOT CONFIRMED'}** "
                 f"(mixed retention {ruled['mixed_retention']:.3f} vs T=60 {alt['mixed_retention']:.3f}; "
                 f"mixed rate {ruled['mixed_rate']:.3f} vs {alt['mixed_rate']:.3f}).")
    with open(md_path, "w", encoding="utf-8") as fh:
        fh.write("\n".join(lines) + "\n")
    print(f"\nWrote {json_path}\nWrote {md_path}")
    print("CONFIRMED" if confirmed else "NOT CONFIRMED")
    return 0 if confirmed else 1


if __name__ == "__main__":
    raise SystemExit(main())
