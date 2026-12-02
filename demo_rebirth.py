"""Stage B demo — a logged collapse/rebirth sequence.

Drives the Stage B core (C1 memory, C6 OCT-1, C7 rebirth/canon, C10
ledger) through repeated overcoherence collapses and prints what was
kept, what was dropped, and which canons survived. The full provenance
ledger is written alongside the log and verified at the end.

Input design (deterministic, no randomness):
- Rare fragments: unique-vocabulary sentences, each ingested once.
  Rarity is what rebirth preserves, so these are the heredity candidates.
- A common phrase, hammered repeatedly: repetition drives C = sum of
  squared counts up quadratically until OCT-1 collapses (C > T = 15).

Run:  python3 demo_rebirth.py
"""

from __future__ import annotations

import os
from datetime import datetime, timezone

from rhi_mind.mind import RhiMind

ADJECTIVES = [
    "quartz", "velvet", "silent", "copper", "paper", "amber", "willow",
    "iron", "marble", "cedar", "saffron", "obsidian", "hollow", "gentle",
    "northern", "crimson", "patient", "electric", "wooden", "silver",
]
NOUNS = [
    "lantern", "compass", "abacus", "kettle", "crane", "telescope",
    "basket", "key", "staircase", "violin", "banner", "mirror", "anchor",
    "harbor", "meadow", "cipher", "garden", "signal", "archive", "bridge",
]
VERBS = [
    "flickers", "points", "counts", "hums", "drifts", "gathers",
    "carries", "unlocks", "winds", "echoes", "rises", "reflects",
    "waits", "opens", "guards", "maps", "keeps", "crosses", "holds",
    "remembers",
]
OBJECTS = [
    "frozen harbors", "unmapped orchards", "falling maple seeds",
    "winter windows", "midnight reservoirs", "distant comet light",
    "river polished stones", "garden archive doors", "quiet observatories",
    "empty cathedrals", "harbor festivals", "candlelit corridors",
    "sleeping valleys", "hidden stairwells", "morning orchards",
    "ancient waterways", "paper maps", "stone bridges", "salt marshes",
    "forgotten libraries",
]

COMMON = "the system holds the pattern and the pattern holds the system"


def rare_fragment(i: int) -> str:
    return (
        f"{ADJECTIVES[i % len(ADJECTIVES)]} {NOUNS[(i * 7) % len(NOUNS)]} "
        f"{VERBS[(i * 3) % len(VERBS)]} beside {OBJECTS[(i * 11) % len(OBJECTS)]}"
    )


def main() -> int:
    ts = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    run_dir = os.path.join(os.path.dirname(__file__), "runs")
    os.makedirs(run_dir, exist_ok=True)
    ledger_path = os.path.join(run_dir, f"ledger_{ts}.jsonl")
    log_path = os.path.join(run_dir, f"run_{ts}.log")
    lines: list[str] = []

    def log(line: str = "") -> None:
        lines.append(line)
        print(line)

    mind = RhiMind(ledger_path)
    log("RHI-MIND Stage B demo — collapse / rebirth / canon sequence")
    log(f"Run: {ts}  |  calibrated default (bigram patterns, T=120)  |  ledger: {os.path.basename(ledger_path)}")
    log("")

    pulse = 0
    total_rebirths = 0
    rare_index = 0

    def do_pulse(text: str, tag: str) -> None:
        nonlocal pulse, total_rebirths
        pulse += 1
        before = {f.hash: f.text for f in mind.memory.fragments()}
        result = mind.ingest(text)
        st = result.oct_state
        marker = ""
        if result.rebirths:
            total_rebirths += result.rebirths
            marker = f"  REBIRTH x{result.rebirths}"
        if result.new_canons:
            marker += f"  CANON x{len(result.new_canons)}"
        if result.unresolved_collapse:
            marker += "  UNRESOLVED COLLAPSE"
        log(
            f"pulse {pulse:3d} [{tag:6s}] C={st.C:8.1f} M={st.M:3d} "
            f"drag={st.drag:.3f} collapsed={st.collapsed}{marker}"
        )
        if result.rebirths:
            after = {f.hash: f.text for f in mind.memory.fragments()}
            dropped = [t for h, t in before.items() if h not in after]
            kept = [t for h, t in after.items() if h in before]
            log(f"         kept {len(kept)}: " + "; ".join(kept[:3]) + (" ..." if len(kept) > 3 else ""))
            log(f"         dropped {len(dropped)}: " + "; ".join(dropped[:3]) + (" ..." if len(dropped) > 3 else ""))
            for h in result.new_canons:
                frag = mind.memory.get(h)
                if frag:
                    log(f"         canon ratified: {frag.text}")

    log("Phase 1 — seed rare fragments (heredity candidates)")
    for _ in range(30):
        do_pulse(rare_fragment(rare_index), "rare")
        rare_index += 1

    log("")
    log("Phase 2 — hammer the common phrase (repetition-driven overcoherence);")
    log("fresh rare material enters between cycles. Fixed 3 cycles so the")
    log("hammering is always exercised, whatever Phase 1 produced.")
    for cycle in range(3):
        log(f"-- cycle {cycle + 1} --")
        for _ in range(10):
            do_pulse(rare_fragment(rare_index), "rare")
            rare_index += 1
        for _ in range(8):
            do_pulse(COMMON, "common")

    log("")
    log("Phase 3 — fresh input after the hammering (final state stays live)")
    for _ in range(5):
        do_pulse(rare_fragment(rare_index), "rare")
        rare_index += 1

    log("")
    log("Final status")
    status = mind.status()
    log(f"  fragments live: {status['fragments']}")
    log(f"  patterns (M):   {status['patterns']}")
    log(f"  OCT-1: C={status['oct']['C']:.1f} M={status['oct']['M']} "
        f"drag={status['oct']['drag']:.3f} collapsed={status['oct']['collapsed']}")
    log(f"  total rebirths: {total_rebirths}")
    log(f"  canons ratified: {len(status['canons'])}")
    for canon in status["canons"]:
        log(f"    CANON [{canon['hash'][:12]}] survivals={canon['survivals']} :: {canon['text']}")

    survivors = sorted(
        (f for f in mind.memory.fragments() if not f.canon),
        key=lambda f: (-f.rebirths_survived, f.first_seen_seq),
    )
    if survivors:
        log("  top non-canon survivors:")
        for frag in survivors[:5]:
            log(f"    survivals={frag.rebirths_survived} strength={frag.strength:.2f} :: {frag.text}")

    ok, bad = mind.ledger.verify()
    events = mind.ledger.entries()
    log("")
    log(f"Ledger: {len(events)} entries, verify={'OK' if ok else f'FAILED at {bad}'}")
    log(f"Ledger head: seq={status['ledger_head']['seq']} hash={status['ledger_head']['hash'][:16]}...")

    from rhi_mind.metrics9d import compute_9d

    metrics = compute_9d(mind.memory, mind.oct.state)
    log("")
    log("9D metrics from this run's final state (trio seam: brain -> instrument)")
    for name, value in metrics["values"].items():
        log(f"  {name}: {value}")
    log("  not computed (named, not faked):")
    for name, reason in metrics["missing"].items():
        log(f"    {name}: {reason}")
    log("  No 15D composite: scoring stays gated until rubrics + validation exist.")

    snap_path = os.path.join(run_dir, f"savepoint_{ts}.json")
    mind.save_point(snap_path)
    reloaded = RhiMind.load(snap_path, ledger_path)
    match = (
        reloaded.status()["fragments"] == status["fragments"]
        and {c["hash"] for c in reloaded.canons()} == {c["hash"] for c in status["canons"]}
    )
    log(f"Save-point restart continuity: {'OK' if match else 'MISMATCH'} "
        f"({os.path.basename(snap_path)})")

    with open(log_path, "w", encoding="utf-8") as fh:
        fh.write("\n".join(lines) + "\n")
    log("")
    log(f"Log written: {log_path}")
    return 0 if (ok and match and status["canons"]) else 1


if __name__ == "__main__":
    raise SystemExit(main())
