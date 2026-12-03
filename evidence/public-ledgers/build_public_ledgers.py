"""Build the public long-horizon ledgers (Grok move 1 evidence).

Runs three long runs (>=1200 pulses each) under the published default
config (bigram patterns, OCT-1 threshold T=120) and publishes, per run:
ledger.jsonl, ledger.jsonl.head, savepoint.json, config.json, and
run_summary.json under evidence/public-ledgers/<run>/.

Corpora are public repo files, so anyone can re-run this script and
compare event/data sequences. Ledger hashes include wall-clock
timestamps, so hashes differ between runs; the event/data sequence is
deterministic (seeded RNG) and is what re-runs should compare.

Usage (from repo root):  python3 evidence/public-ledgers/build_public_ledgers.py
Stdlib only. No network.
"""

from __future__ import annotations

import json
import os
import re
import shutil
import sys

REPO = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path.insert(0, REPO)

from rhi_mynd.metrics9d import compute_9d  # noqa: E402
from rhi_mynd.store import Store  # noqa: E402

OUT = os.path.join(REPO, "evidence", "public-ledgers")
TARGET_PULSES = 1200


def chunks_from(path: str, minlen: int = 40) -> list[str]:
    text = open(path, encoding="utf-8").read()
    out = []
    for p in re.split(r"\n\s*\n", text):
        p = " ".join(p.split())
        if len(p) >= minlen and not p.startswith("|") and not p.startswith("#"):
            out.append(p[:400])
    return out


def corpora() -> dict[str, list[str]]:
    fw = chunks_from(os.path.join(REPO, "docs", "RHI_Mynd_Working_Framework.md"))
    rcap = chunks_from(os.path.join(REPO, "rcap", "source", "RCAP_300_questions_extracted.txt"))
    notes = [
        ln.strip()
        for ln in open(os.path.join(REPO, "examples", "sample_notes.txt"), encoding="utf-8")
        if ln.strip()
    ]
    mixed: list[str] = []
    for i in range(0, 400, 4):
        mixed.append(fw[i % len(fw)])
        mixed.append(notes[i % len(notes)])
        mixed.append("patterns repeat patterns repeat patterns repeat")
        mixed.append(fw[(i + 7) % len(fw)])
    return {
        "run-a-framework": fw,
        "run-b-rcap-questions": rcap,
        "run-c-mixed": mixed,
    }


def run_one(name: str, chunks: list[str], home: str) -> dict:
    shutil.rmtree(home, ignore_errors=True)
    store = Store(home)
    mind = store.open()
    pulses = 0
    idx = 0
    while pulses < TARGET_PULSES:
        mind.ingest(chunks[idx % len(chunks)], kind="public-corpus")
        idx += 1
        pulses += 1
        if pulses % 3 == 0:
            mind.pulse_idle()
            pulses += 1
    store.save(mind)
    entries = mind.ledger.entries()
    ok, bad = mind.ledger.verify()
    metrics = compute_9d(
        mind.memory, mind.oct.state, soar=mind.soar,
        clarion=mind.clarion, loops=mind.loops, ledger=mind.ledger,
    )
    events: dict[str, int] = {}
    for e in entries:
        events[e["event"]] = events.get(e["event"], 0) + 1
    summary = {
        "run": name,
        "corpus_chunks": len(chunks),
        "pulses": pulses,
        "ledger_entries": len(entries),
        "ledger_verify_ok": ok,
        "event_counts": dict(sorted(events.items())),
        "canons": len(mind.canons()),
        "fragments": len(mind.memory),
        "metrics9d": metrics,
        "oct": {"C": mind.oct.state.C, "M": mind.oct.state.M,
                "collapsed": mind.oct.state.collapsed},
        "unresolved_collapses": events.get("collapse_unresolved", 0),
        "rebirths": events.get("rebirth_complete", 0),
        "gate_denials": sum(
            1 for e in entries
            if e["event"] == "gate_decision" and not e["data"].get("allowed", True)
        ),
    }
    rundir = os.path.join(OUT, name)
    os.makedirs(rundir, exist_ok=True)
    for src, dst in [
        ("ledger.jsonl", "ledger.jsonl"),
        ("ledger.jsonl.head", "ledger.jsonl.head"),
        ("savepoint.json", "savepoint.json"),
        ("config.json", "config.json"),
    ]:
        shutil.copy(os.path.join(home, src), os.path.join(rundir, dst))
    with open(os.path.join(rundir, "run_summary.json"), "w", encoding="utf-8") as fh:
        json.dump(summary, fh, indent=2, default=str)
    store.release_lock()
    return summary


def event_data_sequence(ledger_path: str) -> list[dict]:
    seq = []
    with open(ledger_path, encoding="utf-8") as fh:
        for line in fh:
            e = json.loads(line)
            seq.append({"event": e["event"], "data": e["data"]})
    return seq


def main() -> None:
    manifest = {"schema": "rhi-mynd/public-ledgers@1", "runs": []}
    for name, chunks in corpora().items():
        summary = run_one(name, chunks, f"/tmp/publedger-{name}")
        manifest["runs"].append(summary)
        print(f"{name}: pulses={summary['pulses']} entries={summary['ledger_entries']} "
              f"rebirths={summary['rebirths']} unresolved={summary['unresolved_collapses']} "
              f"canons={summary['canons']} verify={summary['ledger_verify_ok']}")
    # Determinism check: re-run run-a in /tmp, compare event/data sequences.
    again = run_one("run-a-framework", corpora()["run-a-framework"], "/tmp/publedger-detcheck")
    seq1 = event_data_sequence(os.path.join(OUT, "run-a-framework", "ledger.jsonl"))
    seq2 = event_data_sequence("/tmp/publedger-detcheck/ledger.jsonl")
    manifest["determinism_check"] = {
        "run": "run-a-framework",
        "events_compared": min(len(seq1), len(seq2)),
        "sequences_equal_excluding_ts_hash": seq1 == seq2,
    }
    print("determinism:", manifest["determinism_check"])
    with open(os.path.join(OUT, "manifest.json"), "w", encoding="utf-8") as fh:
        json.dump(manifest, fh, indent=2, default=str)


if __name__ == "__main__":
    main()
