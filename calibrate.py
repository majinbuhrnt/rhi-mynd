"""OCT-1 calibration experiments (Stage C).

Question: what should T be, at what pattern granularity, under which
collapse rule — for a loop-driven RHI Mynd? The framework default
(T=15, token patterns, chain rule C>T) is the chain's value, never
calibrated against a running system. This grid measures it.

Regimes (120 pulses each):
- novelty:    all-unique fragments (pure diversity growth)
- repetition: common phrase hammered, occasional rare
- mixed:      naturalistic sentences with ordinary word repetition
- loop_driven: sparse external input; loops generate the load

Grid: T in {15,30,60,120,240} x granularity {token,bigram}
      x collapse rule {chain C>T, C>T and C>M}.

Metrics per run: rebirths, collapse rate, mean live fragments/patterns,
canons, unresolved pulses, retention (distinct external inputs still
present at end / distinct inputs), final 9D emergence, extractions.

Output: runs/calibration_<ts>.json + .md. The report recommends; B rules.
The framework default does not change until B says so.

Run:  python3 calibrate.py
"""

from __future__ import annotations

import json
import os
import random
import tempfile
from datetime import datetime, timezone

from rhi_mynd.memory import content_hash
from rhi_mynd.metrics9d import compute_9d
from rhi_mynd.mynd import RhiMynd

PULSES = 120
THRESHOLDS = [15.0, 30.0, 60.0, 120.0, 240.0]
COMMON = "the system holds the pattern and the pattern holds the system"

ADJ = ["quartz", "velvet", "silent", "copper", "paper", "amber", "willow",
       "iron", "marble", "cedar", "saffron", "obsidian", "hollow", "gentle",
       "northern", "crimson", "patient", "electric", "wooden", "silver"]
NOUN = ["lantern", "compass", "abacus", "kettle", "crane", "telescope",
        "basket", "key", "staircase", "violin", "banner", "mirror", "anchor",
        "harbor", "meadow", "cipher", "garden", "signal", "archive", "bridge"]
VERB = ["flickers", "points", "counts", "hums", "drifts", "gathers",
        "carries", "unlocks", "winds", "echoes", "rises", "reflects",
        "waits", "opens", "guards", "maps", "keeps", "crosses", "holds",
        "remembers"]
OBJ = ["frozen harbors", "unmapped orchards", "falling maple seeds",
       "winter windows", "midnight reservoirs", "distant comet light",
       "river polished stones", "garden archive doors", "quiet observatories",
       "empty cathedrals", "harbor festivals", "candlelit corridors",
       "sleeping valleys", "hidden stairwells", "morning orchards",
       "ancient waterways", "paper maps", "stone bridges", "salt marshes",
       "forgotten libraries"]

CORPUS = [
    "the river runs cold under the bridge in winter",
    "she keeps the letters in a wooden box by the door",
    "the market opens early and the bakers light their ovens",
    "he walked the long road home through the fields",
    "the old house on the hill has stood for a hundred years",
    "we watched the storm roll in over the water",
    "the children built a tower of stones by the river",
    "she reads the same book every winter by the fire",
    "the train was late and the platform was crowded",
    "he fixed the gate with wire and an old hinge",
    "the garden needs rain and the soil is dry",
    "they carried the harvest in before the storm",
    "the lighthouse keeper watches the ships at night",
    "she wrote her name in the dust on the window",
    "the dog sleeps by the door and waits for morning",
    "we planted the trees along the road to the village",
    "the clock in the tower strikes twelve at noon",
    "he told the story of the river and the bridge",
    "the winter market sells bread and honey and wool",
    "she mends the nets while the boats come in",
    "the road over the hill is closed in deep snow",
    "they built the wall stone by stone over the summer",
    "the cat watches the birds from the garden wall",
    "he keeps his tools in the shed behind the house",
    "the river bends around the old mill and the fields",
    "she sings while she works in the morning light",
    "the village gathers at the hall on winter nights",
    "we found the path through the woods by the river",
    "the baker rises before dawn to light the oven",
    "he carved the name into the beam above the door",
    "the ships wait for the tide outside the harbor",
    "she gathers the herbs from the garden in summer",
    "the road home is long but the fields are green",
    "they lit the lamps along the street at dusk",
    "the old dog follows the children to the river",
    "he reads the letters again by the winter fire",
]


def rare_fragment(i: int) -> str:
    return (f"{ADJ[i % len(ADJ)]} {NOUN[(i * 7) % len(NOUN)]} "
            f"{VERB[(i * 3) % len(VERB)]} beside {OBJ[(i * 11) % len(OBJ)]}")


def regime_inputs(regime: str, seed: int = 7) -> list[str]:
    if regime == "novelty":
        return [rare_fragment(i + seed * 13) for i in range(PULSES)]
    if regime == "repetition":
        out = []
        i = seed
        while len(out) < PULSES:
            out.extend([COMMON] * 3)
            out.append(rare_fragment(i))
            i += 1
        return out[:PULSES]
    if regime == "mixed":
        rng = random.Random(seed)
        out = []
        while len(out) < PULSES:
            cycle = list(CORPUS)
            rng.shuffle(cycle)
            out.extend(cycle)
        return out[:PULSES]
    if regime == "loop_driven":
        # Sparse external input: one rare fragment per 5 pulses, unique
        # single-token ticks otherwise — loop emissions carry the load.
        out = []
        i = seed
        while len(out) < PULSES:
            out.append(rare_fragment(i))
            i += 1
            for j in range(4):
                out.append(f"tick{i}_{j}")
        return out[:PULSES]
    raise ValueError(regime)


def run_cell(regime: str, threshold: float, granularity: str, require_drag: bool,
             seed: int = 20261202) -> dict:
    inputs = regime_inputs(regime, seed=seed)
    emissions = 3 if regime == "loop_driven" else 2
    with tempfile.TemporaryDirectory() as tmp:
        mind = RhiMynd(
            os.path.join(tmp, "ledger.jsonl"),
            threshold=threshold,
            pattern_mode=granularity,
            require_drag=require_drag,
            loop_seed=seed,
            emissions_per_pulse=emissions,
        )
        rebirths = 0
        unresolved = 0
        frag_samples: list[int] = []
        pattern_samples: list[int] = []
        denials = 0
        for text in inputs:
            r = mind.ingest(text)
            rebirths += r.rebirths
            unresolved += 1 if r.unresolved_collapse else 0
            denials += len(r.gate_denials)
            frag_samples.append(len(mind.memory))
            pattern_samples.append(len(mind.memory.pattern_counts()))
        distinct_inputs = {content_hash(t) for t in inputs}
        present = {f.hash for f in mind.memory.fragments()}
        retention = len(distinct_inputs & present) / max(1, len(distinct_inputs))
        metrics = compute_9d(mind.memory, mind.oct.state, soar=mind.soar,
                             clarion=mind.clarion, loops=mind.loops,
                             ledger=mind.ledger)
        ok, _ = mind.ledger.verify()
        return {
            "regime": regime,
            "seed": seed,
            "T": threshold,
            "granularity": granularity,
            "rule": "C>T and C>M" if require_drag else "C>T",
            "rebirths": rebirths,
            "collapse_rate": round(rebirths / PULSES, 3),
            "mean_fragments": round(sum(frag_samples) / len(frag_samples), 1),
            "mean_patterns": round(sum(pattern_samples) / len(pattern_samples), 1),
            "canons": len(mind.canons()),
            "unresolved": unresolved,
            "retention": round(retention, 3),
            "emergence": metrics["values"].get("emergence_score"),
            "extractions": len(mind.clarion.extracted),
            "gate_denials": denials,
            "ledger_ok": ok,
        }


def main() -> int:
    ts = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    results = []
    for regime in ("novelty", "repetition", "mixed", "loop_driven"):
        for granularity in ("token", "bigram"):
            for require_drag in (False, True):
                for t in THRESHOLDS:
                    cell = run_cell(regime, t, granularity, require_drag)
                    results.append(cell)
                    print(f"{regime:12s} {granularity:7s} {cell['rule']:12s} T={t:6.0f} "
                          f"rebirths={cell['rebirths']:4d} retention={cell['retention']:.2f} "
                          f"canons={cell['canons']:3d} unresolved={cell['unresolved']}")

    run_dir = os.path.join(os.path.dirname(__file__), "runs")
    os.makedirs(run_dir, exist_ok=True)
    json_path = os.path.join(run_dir, f"calibration_{ts}.json")
    md_path = os.path.join(run_dir, f"calibration_{ts}.md")
    with open(json_path, "w", encoding="utf-8") as fh:
        json.dump(results, fh, indent=2)

    lines = [
        "# OCT-1 calibration report",
        "",
        f"Run {ts}. {PULSES} pulses per cell. Metrics: rebirths, collapse rate",
        "(rebirths/pulse), mean live fragments/patterns, canons, unresolved",
        "pulses, retention (distinct external inputs still present at end),",
        "final 9D emergence (candidate definition, unvalidated), CLARION",
        "extractions, gate denials.",
        "",
    ]
    for regime in ("novelty", "repetition", "mixed", "loop_driven"):
        lines.append(f"## Regime: {regime}")
        lines.append("")
        lines.append("| granularity | rule | T | rebirths | rate | mean frags | mean pats | canons | unres | retention | emergence | extract |")
        lines.append("|---|---|---|---|---|---|---|---|---|---|---|---|")
        for c in results:
            if c["regime"] != regime:
                continue
            em = c["emergence"]
            em_s = f"{em:.3f}" if isinstance(em, float) else "n/a"
            lines.append(
                f"| {c['granularity']} | {c['rule']} | {c['T']:.0f} | {c['rebirths']} | "
                f"{c['collapse_rate']} | {c['mean_fragments']} | {c['mean_patterns']} | "
                f"{c['canons']} | {c['unresolved']} | {c['retention']} | {em_s} | {c['extractions']} |"
            )
        lines.append("")

    # Recommendation: smallest T with unresolved==0 everywhere and mixed
    # retention >= 0.5, per granularity+rule; report all candidates.
    lines.append("## Recommendation candidates")
    lines.append("")
    lines.append("Criteria: unresolved == 0 in all regimes; mixed-regime retention")
    lines.append(">= 0.5; mixed collapse rate <= 0.5/pulse. Smallest qualifying T per")
    lines.append("granularity+rule combination:")
    lines.append("")
    for granularity in ("token", "bigram"):
        for require_drag in (False, True):
            rule = "C>T and C>M" if require_drag else "C>T"
            pick = None
            for t in THRESHOLDS:
                cells = [c for c in results
                         if c["granularity"] == granularity and c["rule"] == rule and c["T"] == t]
                mixed = next(c for c in cells if c["regime"] == "mixed")
                if (all(c["unresolved"] == 0 for c in cells)
                        and mixed["retention"] >= 0.5
                        and mixed["collapse_rate"] <= 0.5):
                    pick = t
                    break
            lines.append(f"- {granularity} / {rule}: T = {pick if pick else 'none qualifies in grid'}")
    lines.append("")
    lines.append("The framework default (T=15, token, C>T) stands until B rules.")
    with open(md_path, "w", encoding="utf-8") as fh:
        fh.write("\n".join(lines) + "\n")
    print(f"\nWrote {json_path}\nWrote {md_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
