"""Coherence Δ synthetic separation measurement (v0.9.0).

Usage:
    python3 -m benchmarks.coherence_separation \
        [--out evidence/coherence_separation_v090.json]

Deterministic synthetic agreeing/disagreeing pairs over the
declared mynd-claim-fragment surface. Publishes whatever the
numbers are; bands are uncalibrated (MVS-1 P6 not claimed).
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from datetime import datetime, timezone

_REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _REPO_ROOT not in sys.path:
    sys.path.insert(0, _REPO_ROOT)

from rhi_mynd.coherence import run_separation_measurement  # noqa: E402


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--out",
        default="evidence/coherence_separation_v090.json",
        help="where to write the JSON report",
    )
    args = parser.parse_args(argv)

    report = run_separation_measurement()
    report["generated_at"] = datetime.now(timezone.utc).isoformat()
    report["command"] = "python3 -m benchmarks.coherence_separation"

    out_path = args.out
    os.makedirs(os.path.dirname(out_path) or ".", exist_ok=True)
    with open(out_path, "w", encoding="utf-8") as fh:
        json.dump(report, fh, indent=2, sort_keys=True)
        fh.write("\n")

    sep = report["separation"]
    a = report["agreeing"]["summary"]
    d = report["disagreeing"]["summary"]
    print(f"surface: {report['surface']}")
    print(
        f"agreeing    n={a['count']} min={a['min']:.4f} mean={a['mean']:.4f} "
        f"max={a['max']:.4f}  >=ALLOW: {sep['agreeing_at_or_above_allow_floor']:.3f}"
    )
    print(
        f"disagreeing n={d['count']} min={d['min']:.4f} mean={d['mean']:.4f} "
        f"max={d['max']:.4f}  <AMBER: {sep['disagreeing_below_amber_floor']:.3f}  "
        f">=ALLOW: {sep['disagreeing_at_or_above_allow_floor']:.3f}"
    )
    print(f"margin (min agreeing - max disagreeing): {sep['margin_min_agreeing_minus_max_disagreeing']:.4f}")
    print(f"report written to {out_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
