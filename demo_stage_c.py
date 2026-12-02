"""Stage C demo — the full brain on one pulse cycle.

Drives RhiMynd (C1-C10 wired) through mixed input: rare fragments, a
hammered common phrase, a persistent token (CLARION extraction), and a
negation probe against a canon (SOAR contradiction check). Logs OCT
state, loop emissions, gate decisions, goals, rebirths, canons, and
the full 9D set from the final state. Verifies the ledger, save/load
continuity, and deterministic replay.

Run:  python3 demo_stage_c.py
"""

from __future__ import annotations

import os
from datetime import datetime, timezone

from rhi_mynd.metrics9d import compute_9d
from rhi_mynd.mynd import RhiMynd

RARE = [
    "quartz lantern flickers beside frozen harbors",
    "velvet compass points toward unmapped orchards",
    "silent abacus counts falling maple seeds",
    "copper kettle hums beneath winter windows",
    "paper crane drifts over midnight reservoirs",
    "amber telescope gathers distant comet light",
    "willow basket carries river polished stones",
    "iron key unlocks the garden archive door",
    "marble staircase winds toward quiet observatories",
    "cedar violin echoes through empty cathedrals",
]
COMMON = "the system holds the pattern and the pattern holds the system"
BEACON = "beacon beacon beacon signal"


def run_once(ledger_path: str, log, threshold: float = 120.0, pattern_mode: str = "bigram"):
    mind = RhiMynd(ledger_path, threshold=threshold, pattern_mode=pattern_mode)
    pulse = 0
    mid_metrics = None

    def do(text: str, tag: str) -> None:
        nonlocal pulse
        pulse += 1
        r = mind.ingest(text)
        st = r.oct_state
        extras = []
        if r.emissions:
            extras.append(f"emit={len(r.emissions)}")
        if r.gate_denials:
            extras.append(f"gate_denied={len(r.gate_denials)}")
        if r.fired_productions:
            extras.append("fired=" + ",".join(r.fired_productions))
        if r.extracted_rules:
            extras.append("extracted=" + ",".join(r.extracted_rules))
        if r.rebirths:
            extras.append(f"REBIRTH x{r.rebirths}")
        if r.new_canons:
            extras.append(f"CANON x{len(r.new_canons)}")
        if r.contradictions:
            extras.append("contradiction=" + ",".join(c["type"] for c in r.contradictions))
        log(f"pulse {pulse:3d} [{tag:7s}] C={st.C:7.1f} M={st.M:3d} drag={st.drag:.3f} "
            + " ".join(extras))

    log("Phase 1 — rare fragments + common-phrase pressure")
    for i, text in enumerate(RARE):
        do(text, "rare")
        if i % 3 == 2:
            do(COMMON, "common")
    for _ in range(4):
        do(COMMON, "common")

    log("")
    log("Phase 2 — persistent token (CLARION bottom-up extraction)")
    for _ in range(14):
        do(BEACON, "beacon")

    mid_metrics = compute_9d(mind.memory, mind.oct.state, soar=mind.soar,
                             clarion=mind.clarion, loops=mind.loops,
                             ledger=mind.ledger)
    log(f"  [9D after Phase 2] emergence={mid_metrics['values'].get('emergence_score')} "
        f"entropy={mid_metrics['values'].get('entropy'):.3f} "
        f"divergence={mid_metrics['values'].get('divergence')} "
        f"goal_strength={mid_metrics['values'].get('goal_strength')} "
        f"extracted={mind.clarion.extracted}")

    log("")
    log("Phase 3 — negation probe against canon vocabulary")
    canons = mind.canons()
    if canons:
        probe_token = canons[0]["text"].split()[0]
        do(f"this is not {probe_token} at all", "probe")
    else:
        log("  (no canon yet — probe skipped)")

    log("")
    log("Phase 4 — fresh material")
    for text in RARE[:4]:
        do(text, "rare")
    return mind, mid_metrics


def main() -> int:
    ts = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    run_dir = os.path.join(os.path.dirname(__file__), "runs")
    os.makedirs(run_dir, exist_ok=True)
    ledger_path = os.path.join(run_dir, f"ledger_c_{ts}.jsonl")
    log_path = os.path.join(run_dir, f"run_c_{ts}.log")
    lines: list[str] = []

    def log(line: str = "") -> None:
        lines.append(line)
        print(line)

    log("RHI Mynd Stage C demo — full pulse cycle (C1-C10)")
    log(f"Run: {ts}  |  ledger: {os.path.basename(ledger_path)}")
    log("")
    log("=== Run A: calibrated default (bigram patterns, T=120) ===")
    mind, mid_metrics = run_once(ledger_path, log, threshold=120.0, pattern_mode="bigram")

    status = mind.status()
    log("")
    log("Final status")
    log(f"  fragments live: {status['fragments']}  patterns: {status['patterns']}  "
        f"archive patterns: {status['archive_patterns']}")
    log(f"  OCT-1: C={status['oct']['C']:.1f} M={status['oct']['M']} "
        f"drag={status['oct']['drag']:.3f} collapsed={status['oct']['collapsed']}")
    log(f"  goals active: {len(status['goals'])}  goal_strength={status['goal_strength']:.1f}")
    for g in status["goals"]:
        log(f"    GOAL [{g['id']}] {g['kind']} target={g['target']} priority={g['priority']}")
    log(f"  loops: {status['loops']['loops']} registered, "
        f"{status['loops']['total_emitted_tokens']} tokens emitted, "
        f"divergence={status['loops']['divergence']}")
    log(f"  canons: {len(status['canons'])}")
    for c in status["canons"]:
        log(f"    CANON [{c['hash'][:12]}] survivals={c['survivals']} :: {c['text']}")

    metrics = compute_9d(mind.memory, mind.oct.state, soar=mind.soar,
                         clarion=mind.clarion, loops=mind.loops, ledger=mind.ledger)
    log("")
    log("9D metrics from this run (candidate definitions, unvalidated)")
    for name, value in metrics["values"].items():
        log(f"  {name}: {value}")
    log(f"  missing: {metrics['missing'] if metrics['missing'] else 'none — full set computed'}")
    log("  No 15D composite: scoring stays gated until rubrics + validation exist.")

    ok, bad = mind.ledger.verify()
    events = mind.ledger.entries()
    log("")
    log(f"Ledger: {len(events)} entries, verify={'OK' if ok else f'FAILED at {bad}'}")

    snap_path = os.path.join(run_dir, f"savepoint_c_{ts}.json")
    mind.save_point(snap_path)
    reloaded = RhiMynd.load(snap_path, ledger_path)
    match = (
        reloaded.status()["fragments"] == status["fragments"]
        and {c["hash"] for c in reloaded.canons()} == {c["hash"] for c in status["canons"]}
        and len(reloaded.soar.goals) == len(mind.soar.goals)
    )
    log(f"Save-point restart continuity: {'OK' if match else 'MISMATCH'}")

    # Deterministic replay: same seed + inputs -> same canon set + emergence.
    replay_path = os.path.join(run_dir, f"ledger_c_replay_{ts}.jsonl")
    quiet: list[str] = []
    replay, _ = run_once(replay_path, quiet.append, threshold=120.0, pattern_mode="bigram")
    replay_metrics = compute_9d(replay.memory, replay.oct.state, soar=replay.soar,
                                clarion=replay.clarion, loops=replay.loops,
                                ledger=replay.ledger)
    replay_match = (
        {c["hash"] for c in replay.canons()} == {c["hash"] for c in status["canons"]}
        and replay_metrics["values"].get("emergence_score")
        == metrics["values"].get("emergence_score")
    )
    log(f"Deterministic replay: {'OK' if replay_match else 'MISMATCH'}")

    # Contrast: chain-historical config (token patterns, T=15).
    log("")
    log("=== Run B: chain-historical config (token patterns, T=15) ===")
    contrast_path = os.path.join(run_dir, f"ledger_c_chain_{ts}.jsonl")
    contrast, contrast_mid = run_once(contrast_path, log, threshold=15.0, pattern_mode="token")
    c_status = contrast.status()
    c_metrics = compute_9d(contrast.memory, contrast.oct.state, soar=contrast.soar,
                           clarion=contrast.clarion, loops=contrast.loops,
                           ledger=contrast.ledger)
    c_ok, c_bad = contrast.ledger.verify()
    log("")
    log("Config contrast summary")
    log(f"  calibrated (bigram T=120): fragments={status['fragments']} patterns={status['patterns']} "
        f"canons={len(status['canons'])} emergence(final)={metrics['values'].get('emergence_score')} "
        f"emergence(mid)={mid_metrics['values'].get('emergence_score')}")
    log(f"  chain (token T=15): fragments={c_status['fragments']} patterns={c_status['patterns']} "
        f"canons={len(c_status['canons'])} emergence(final)={c_metrics['values'].get('emergence_score')} "
        f"emergence(mid)={contrast_mid['values'].get('emergence_score')}")
    log(f"  chain-run ledger verify={'OK' if c_ok else f'FAILED at {c_bad}'}")

    with open(log_path, "w", encoding="utf-8") as fh:
        fh.write("\n".join(lines) + "\n")
    log("")
    log(f"Log written: {log_path}")
    return 0 if (ok and match and replay_match) else 1


if __name__ == "__main__":
    raise SystemExit(main())
