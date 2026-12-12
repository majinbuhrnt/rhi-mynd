"""Trio evidence bridge demo.

Builds a small RHI Mynd home from examples/sample_notes.txt, exports an
The Sitting (formerly RCAP) elicitation packet, then builds the gated 15D evidence map. The demo
prints evidence counts only; it computes no 15D scores and invents no
The Sitting answers.
"""

from __future__ import annotations

import json
import os
import shutil

from rhi_mynd.scheduler import Scheduler
from rhi_mynd.store import Store
from rhi_mynd.trio import build_15d_evidence_map, build_rcap_packet, write_json

ROOT = os.path.dirname(os.path.abspath(__file__))
DEMO_DIR = os.path.join(ROOT, "runs", "trio_demo")
HOME = os.path.join(DEMO_DIR, "home")
PACKET = os.path.join(DEMO_DIR, "rcap-packet.json")
EVIDENCE_MAP = os.path.join(DEMO_DIR, "15d-evidence-map.json")


def main() -> int:
    if os.path.exists(DEMO_DIR):
        shutil.rmtree(DEMO_DIR)
    os.makedirs(HOME)
    with open(os.path.join(HOME, "config.json"), "w", encoding="utf-8") as fh:
        json.dump({"threshold": 15.0, "pattern_mode": "token"}, fh)

    store = Store(HOME)
    mind = store.open()
    sched = Scheduler(store, mind)
    with open(os.path.join(ROOT, "examples", "sample_notes.txt"), encoding="utf-8") as fh:
        chunks = [p.strip() for p in fh.read().split("\n\n") if p.strip()]
    for chunk in chunks * 3:
        sched.pulse_input(chunk, kind="file")
    sched.run_idle(2)
    sched.close()

    packet = build_rcap_packet(HOME)
    write_json(PACKET, packet)
    evidence_map = build_15d_evidence_map(packet)
    write_json(EVIDENCE_MAP, evidence_map)

    summary = packet["evidence_summary"]
    coverage = evidence_map["evidence_coverage"]
    print("Trio evidence bridge demo")
    print(f"Home: {HOME}")
    print(f"Ledger entries (evidence count): {summary['ledger_entries_evidence_count']}")
    print(f"Ledger head: seq {packet['source']['ledger_head']['seq']} "
          f"hash {packet['source']['ledger_head']['hash'][:16]}...")
    print(f"Canons (evidence count): {summary['canon_evidence_count']}")
    print(f"Rebirths (evidence count): {summary['oct_history']['rebirth_evidence_count']}")
    print(f"The Sitting packet: {PACKET}")
    print(f"15D evidence map: {EVIDENCE_MAP}")
    print("Dimensions with evidence (evidence count only): "
          f"{coverage['dimensions_with_evidence_count']}/{coverage['dimensions_total']}")
    print("Composite score: null (scoring gate closed)")
    print("No-evidence dimensions:")
    for dim in evidence_map["dimensions"]:
        if dim["evidence_status"] == "no_evidence":
            print(f"  - {dim['dimension_name']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
