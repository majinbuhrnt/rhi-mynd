"""Stage D demo — standalone shell acceptance run.

Exercises the real CLI surface end to end:
1. Fresh home -> ingest a text file (batch pulses).
2. Idle heartbeat pulses (autonomous metabolism).
3. Restart: reopen and show continuity (fragments, canons, ledger).
4. Crash simulation: corrupt the latest savepoint -> recovery from
   rotated savepoint, ledgered.
5. Export + verify.

Run:  python3 demo_stage_d.py
"""

from __future__ import annotations

import contextlib
import io
import os
import shutil
from datetime import datetime, timezone

from rhi_mind import cli
from rhi_mind.store import Store

TEXT = """\
The river runs cold under the bridge in winter, and the town keeps its
lamps lit along the water.

She keeps the letters in a wooden box by the door, and reads one every
morning before the market opens.

The system holds the pattern and the pattern holds the system, said the
keeper, watching the tide gauges climb.

The system holds the pattern and the pattern holds the system. The
harbor bell answered from the far shore.

The system holds the pattern and the pattern holds the system, and the
ledger recorded every word of it.

The children built a tower of stones by the river and named it for the
winter star.

He fixed the gate with wire and an old hinge, then walked the long
road home through the fields.

The lighthouse keeper watches the ships at night and writes the weather
in a leather book.
"""


def run_cli(argv: list[str], log) -> tuple[int, str]:
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        code = cli.main(argv)
    text = out.getvalue().rstrip()
    for line in text.splitlines():
        log(f"  $ rhi {' '.join(argv[2:])} -> {line}" if line == text.splitlines()[0]
            else f"    {line}")
    return code, text


def main() -> int:
    ts = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    run_dir = os.path.join(os.path.dirname(__file__), "runs")
    os.makedirs(run_dir, exist_ok=True)
    home = os.path.join(run_dir, f"home_d_{ts}")
    log_path = os.path.join(run_dir, f"run_d_{ts}.log")
    lines: list[str] = []

    def log(line: str = "") -> None:
        lines.append(line)
        print(line)

    log("RHI-MIND Stage D demo — standalone shell acceptance")
    log(f"Run: {ts}  |  home: runs/home_d_{ts}  |  offline, stdlib only")
    log("")

    src = os.path.join(run_dir, f"demo_input_{ts}.txt")
    with open(src, "w", encoding="utf-8") as fh:
        fh.write(TEXT)

    log("Step 1 — fresh home, batch ingest")
    code, _ = run_cli(["--home", home, "ingest", src], log)
    assert code == 0

    log("")
    log("Step 2 — idle heartbeat (autonomous metabolism)")
    code, _ = run_cli(["--home", home, "idle", "5"], log)
    assert code == 0

    log("")
    log("Step 3 — restart continuity (new process view of the same home)")
    store = Store(home)
    before = store.verify()
    code, status_text = run_cli(["--home", home, "status"], log)
    assert code == 0
    log(f"  verify before restart-check: ok={before['ok']} "
        f"entries={before['ledger_entries']}")

    log("")
    log("Step 4 — crash simulation: corrupt latest savepoint, recover")
    with open(os.path.join(home, "savepoint.json"), "w") as fh:
        fh.write("{ torn write from a crash")
    code, _ = run_cli(["--home", home, "status"], log)
    assert code == 0
    store2 = Store(home)
    from rhi_mind.ledger import Ledger
    entries = Ledger(store2.ledger_path).entries()
    recovered = any(e["event"] == "store_recovery" for e in entries)
    log(f"  recovery ledgered: {recovered}")

    log("")
    log("Step 5 — export + final verify")
    export_path = os.path.join(run_dir, f"export_d_{ts}.md")
    code, _ = run_cli(["--home", home, "export", export_path], log)
    assert code == 0
    code, _ = run_cli(["--home", home, "verify"], log)
    assert code == 0

    log("")
    log(f"Acceptance: restart continuity OK, crash recovery "
        f"{'OK' if recovered else 'FAILED'}, export written, ledger verified.")
    log(f"Home kept at runs/home_d_{ts} (inspect it: ledger.jsonl, savepoint.json, savepoints/)")
    with open(log_path, "w", encoding="utf-8") as fh:
        fh.write("\n".join(lines) + "\n")
    log(f"Log written: {log_path}")
    return 0 if recovered else 1


if __name__ == "__main__":
    raise SystemExit(main())
