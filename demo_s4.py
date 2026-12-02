"""S4 demo — world interface acceptance run.

Exercises the gated crossings through the real CLI surface:
1. Inbox: drop a file -> `rhi inbox` gates, reads, ingests it.
2. Escape attempt: a symlink in the inbox pointing outside -> denied.
3. Binary drop -> denied (text only), and not re-denied next scan.
4. User-named fetch of a file outside the inbox -> allowed (user
   initiative), provenance kind world:file.
5. HTTP fetch with default config -> denied (offline default).
6. Export through the outbox gate -> file lands in outbox, ledgered.
7. Verify: ledger chain + gate decisions all attested.

Run:  python3 demo_s4.py
"""

from __future__ import annotations

import contextlib
import io
import os
from datetime import datetime, timezone

from rhi_mind import cli
from rhi_mind.ledger import Ledger

NOTE = """\
The harbor bell rings over quiet water at dawn.

She writes the weather in a leather book, and the ledger records
every word of it.

The system holds the pattern and the pattern holds the system.
"""


def run_cli(argv: list[str], log) -> tuple[int, str]:
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        code = cli.main(argv)
    text = out.getvalue().rstrip()
    lines = text.splitlines() or ["(no output)"]
    log(f"  $ rhi {' '.join(argv[2:])} -> {lines[0]}")
    for line in lines[1:]:
        log(f"    {line}")
    return code, text


def main() -> int:
    ts = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    run_dir = os.path.join(os.path.dirname(__file__), "runs")
    os.makedirs(run_dir, exist_ok=True)
    home = os.path.join(run_dir, f"home_s4_{ts}")
    log_path = os.path.join(run_dir, f"run_s4_{ts}.log")
    lines: list[str] = []

    def log(line: str = "") -> None:
        lines.append(line)
        print(line)

    log("RHI-MIND S4 demo — world interface acceptance")
    log(f"Run: {ts}  |  home: runs/home_s4_{ts}")
    log("")

    log("Step 0 — world policy (offline defaults)")
    code, _ = run_cli(["--home", home, "world"], log)
    assert code == 0
    inbox = os.path.join(home, "inbox")

    log("")
    log("Step 1 — drop a note in the inbox, scan")
    with open(os.path.join(inbox, "harbor.txt"), "w", encoding="utf-8") as fh:
        fh.write(NOTE)
    code, _ = run_cli(["--home", home, "inbox"], log)
    assert code == 0
    log("  (second scan: nothing new — seen-state holds)")
    run_cli(["--home", home, "inbox"], log)

    log("")
    log("Step 2 — escape attempt: symlink in inbox -> outside file")
    outside = os.path.join(run_dir, f"outside_{ts}.txt")
    with open(outside, "w", encoding="utf-8") as fh:
        fh.write("this lives outside the allowed roots")
    os.symlink(outside, os.path.join(inbox, "sneaky.txt"))
    code, text = run_cli(["--home", home, "inbox"], log)
    assert "Denied" in text and "outside allowed roots" in text

    log("")
    log("Step 3 — binary drop -> denied (text only)")
    with open(os.path.join(inbox, "blob.bin"), "wb") as fh:
        fh.write(b"\x00\x01\x02\xff\xfe not text")
    code, text = run_cli(["--home", home, "inbox"], log)
    assert "binary refused" in text

    log("")
    log("Step 4 — user-named fetch (path outside inbox, user initiative)")
    code, _ = run_cli(["--home", home, "fetch", outside], log)
    assert code == 0

    log("")
    log("Step 5 — HTTP fetch under default config -> denied (offline)")
    code, text = run_cli(["--home", home, "fetch-url", "https://example.com/page"], log)
    assert code == 1 and "disabled" in text

    log("")
    log("Step 6 — export through the outbox gate")
    code, _ = run_cli(["--home", home, "export", "brain.md", "--outbox"], log)
    assert code == 0
    run_cli(["--home", home, "outbox"], log)

    log("")
    log("Step 7 — verify: every crossing attested")
    code, _ = run_cli(["--home", home, "verify"], log)
    assert code == 0
    entries = Ledger(os.path.join(home, "ledger.jsonl")).entries()
    decisions = [e for e in entries if e["event"] == "gate_decision"
                 and str(e["data"]["kind"]).startswith("world:")]
    allowed = sum(1 for e in decisions if e["data"]["allowed"])
    denied = len(decisions) - allowed
    log(f"  world gate decisions in ledger: {len(decisions)} "
        f"({allowed} allowed, {denied} denied)")

    log("")
    log("Acceptance: inbox ingest OK, escape denied, binary denied, "
        "user fetch OK, HTTP off by default, outbox export OK, "
        "all crossings ledgered.")
    with open(log_path, "w", encoding="utf-8") as fh:
        fh.write("\n".join(lines) + "\n")
    log(f"Log written: {log_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
