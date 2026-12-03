"""Host adapter example — an LLM host running RHI Mynd as its brain.

Shows the embedding pattern end to end, offline, with a fake host
(no LLM, no network):

1. Open a MyndSession.
2. Before replying, ask Mynd for relevant memories.
3. Ingest each conversation turn (the brain pulses on it).
4. Savepoint at decision points.
5. Close (saves + releases the lock).

Run:  python examples/host_adapter.py [home-dir]
"""

from __future__ import annotations

import os
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from rhi_mynd.api import MyndSession


def fake_host_reply(user_text: str, memories: list[dict]) -> str:
    """Stand-in for an LLM call: answer from retrieved memory."""
    if memories:
        top = memories[0]["text"]
        return f"Based on what I remember — \"{top}\" — here's my take on: {user_text}"
    return f"I don't have memory on that yet, but noted: {user_text}"


def main(home: str | None = None) -> int:
    home = home or tempfile.mkdtemp(prefix="rhi-host-demo-")
    print(f"Brain home: {home}\n")

    with MyndSession.open(home) as session:
        turns = [
            "The deploy is scheduled for Friday morning.",
            "Maria owns the rollback plan if anything breaks.",
            "We decided the deploy window is 9am Eastern.",
        ]
        for turn in turns:
            result = session.ingest(turn, source="host:user-turn")
            print(f"[ingest] rebirths={result['rebirths']} "
                  f"C={result['oct_C']:.0f} collapsed={result['collapsed']}")

        # Decision point: checkpoint before acting on the plan.
        record = session.savepoint("deploy-plan-locked",
                                   reason="deploy window + rollback owner set")
        print(f"[savepoint] {record['slug']} at ledger seq "
              f"{record['ledger_head']['seq']}\n")

        question = "When is the deploy and who handles rollback?"
        memories = session.ask(question)
        print(f"[ask] {question}")
        for m in memories:
            print(f"  memory (activation {m['activation']}): {m['text']}")
        print(f"[host] {fake_host_reply(question, memories)}\n")

        print("[explain]")
        for line in session.explain():
            print(f"  {line}")

        report = session.verify()
        print(f"\n[verify] ok={report['ok']} "
              f"ledger_entries={report['ledger_entries']}")

    # Reopen: state survived the restart.
    with MyndSession.open(home) as session:
        memories = session.ask("deploy Friday morning schedule")
        print(f"\n[after restart] recalled: {memories[0]['text'] if memories else '(nothing)'}")
        print(f"[after restart] savepoints: "
              f"{[s['slug'] for s in session.savepoints()]}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1] if len(sys.argv) > 1 else None))
