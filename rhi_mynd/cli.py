"""S1 — I/O shell: the command-line interface.

Framework: RHI Mynd Working Framework v0.3, section 2 (Q16 order:
S1 after S2/S3). Plain stdlib CLI, no dependencies, works offline.

    rhi run                 interactive session (type, it pulses)
    rhi ingest <file>       batch-ingest a text file (paragraphs)
    rhi idle [n]            run n heartbeat pulses
    rhi daemon [--watch]    foreground heartbeat loop (watch = scan inbox)
    rhi inbox               scan the S4 inbox once (gate + ingest)
    rhi fetch <path>        gated read of a file you name
    rhi fetch-url <url>     gated HTTP fetch (off by default)
    rhi outbox              list S4 outbox files
    rhi world               show S4 policy
    rhi status              current state + 9D metrics
    rhi verify              ledger + savepoint integrity
    rhi export <file>       export canons/status/metrics (.md or .json)
    rhi trio rcap-export    export RCAP evidence packet JSON
    rhi trio 15d-map        build gated 15D evidence map JSON
    rhi savepoint create    named decision-point savepoint (C11)
    rhi savepoint list      list named savepoints
    rhi savepoint restore   restore a named savepoint (checked)
    rhi savepoint show      Anti-Drift SAVE POINT text (LIST/WORK/SAVE/SHRINK)
    rhi savepoint audit     audit every savepoint on disk
    rhi conformance         run the C12 conformance suite (JSON report)

All commands accept --home (default ~/.rhi-mynd or $RHI_HOME).
"""

from __future__ import annotations

import argparse
import json
import os
import sys

from .conformance import run_conformance
from .metrics9d import compute_9d
from .savepoints import SavepointError, SavepointStore, render_save_point_text
from .scheduler import Scheduler
from .store import Store, StoreError
from .trio import TrioError, build_15d_evidence_map, build_rcap_packet, load_packet, write_json


def _status_line(result, mind) -> str:
    st = result.oct_state
    parts = [
        f"C={st.C:.0f} M={st.M} drag={st.drag:.2f}",
        f"frags={len(mind.memory)}",
        f"canons={len(mind.canons())}",
        f"goals={len(mind.soar.active_goals())}",
    ]
    if result.rebirths:
        parts.append(f"rebirths={result.rebirths}")
    if result.new_canons:
        parts.append(f"NEW CANON x{len(result.new_canons)}")
    if result.extracted_rules:
        parts.append("learned: " + ",".join(result.extracted_rules))
    if result.contradictions:
        parts.append("contradiction: " + ",".join(c["type"] for c in result.contradictions))
    if result.gate_denials:
        parts.append(f"gate held {len(result.gate_denials)} emission(s)")
    if result.unresolved_collapse:
        parts.append("UNRESOLVED COLLAPSE")
    return " | ".join(parts)


def _open(home: str | None) -> tuple[Store, Scheduler]:
    store = Store(home)
    mind = store.open()
    world = store.open_world(mind)
    return store, Scheduler(store, mind, world=world)


def _print_status(mind, out) -> None:
    status = mind.status()
    metrics = compute_9d(mind.memory, mind.oct.state, soar=mind.soar,
                         clarion=mind.clarion, loops=mind.loops, ledger=mind.ledger)
    out(f"Fragments: {status['fragments']}  Patterns: {status['patterns']}  "
        f"Archive patterns: {status['archive_patterns']}")
    octs = status["oct"]
    out(f"OCT-1: C={octs['C']:.0f} M={octs['M']} drag={octs['drag']:.2f} "
        f"collapsed={octs['collapsed']}")
    out(f"Canons: {len(status['canons'])}")
    for c in status["canons"]:
        out(f"  [{c['hash'][:12]}] survivals={c['survivals']} :: {c['text']}")
    out(f"Goals: {len(status['goals'])} (strength {status['goal_strength']:.1f})")
    for g in status["goals"]:
        out(f"  [{g['id']}] {g['kind']} target={g['target']} priority={g['priority']}")
    out("9D metrics (candidate definitions, unvalidated):")
    for name, value in metrics["values"].items():
        out(f"  {name}: {value}")
    if metrics["missing"]:
        out(f"  missing: {metrics['missing']}")
    out(f"Ledger: {status['ledger_head']['seq'] + 1} entries, "
        f"head {status['ledger_head']['hash'][:16]}...")


def run_repl(store: Store, scheduler: Scheduler, input_fn=input, out=print) -> int:
    mind = scheduler.mind
    out("RHI Mynd — type to pulse. /help for commands, /quit to stop.")
    out(f"Home: {store.home}")
    while True:
        try:
            line = input_fn("rhi> ")
        except (EOFError, KeyboardInterrupt):
            out("")
            break
        line = line.strip()
        if not line:
            continue
        if line.startswith("/"):
            cmd, _, arg = line[1:].partition(" ")
            cmd = cmd.lower()
            if cmd in ("quit", "exit"):
                break
            if cmd == "help":
                out("/status /canons /goals /metrics /idle [n] /save /quit")
            elif cmd == "status" or cmd == "metrics":
                _print_status(mind, out)
            elif cmd == "canons":
                for c in mind.canons():
                    out(f"[{c['hash'][:12]}] survivals={c['survivals']} :: {c['text']}")
                if not mind.canons():
                    out("(no canons yet)")
            elif cmd == "goals":
                for g in mind.soar.active_goals():
                    out(f"[{g.id}] {g.kind} target={g.target} priority={g.priority}")
                if not mind.soar.active_goals():
                    out("(no active goals)")
            elif cmd == "idle":
                n = int(arg) if arg.strip().isdigit() else 1
                for _ in range(n):
                    result = scheduler.pulse_idle()
                    out("[idle] " + _status_line(result, mind))
            elif cmd == "save":
                store.save(mind)
                out("Saved.")
            else:
                out(f"Unknown command: /{cmd} (try /help)")
            continue
        result = scheduler.pulse_input(line)
        out(_status_line(result, mind))
    scheduler.close()
    out("Saved. Bye.")
    return 0


def _split_paragraphs(text: str) -> list[str]:
    return [p.strip() for p in text.split("\n\n") if p.strip()]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="rhi", description="RHI Mynd standalone shell")
    parser.add_argument("--home", default=None, help="brain home directory (default ~/.rhi-mynd)")
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("run", help="interactive session")
    p_start = sub.add_parser("start", help="guided first run (plain language)")
    p_start.add_argument("--text", default=None, help="text to read first")
    p_start.add_argument("--file", default=None, help="text file to read first")
    sub.add_parser("explain", help="plain-language status, no jargon")
    p_ingest = sub.add_parser("ingest", help="batch-ingest a text file")
    p_ingest.add_argument("file")
    p_ingest.add_argument("--lines", action="store_true", help="one fragment per line")
    p_idle = sub.add_parser("idle", help="run heartbeat pulses")
    p_idle.add_argument("n", nargs="?", type=int, default=1)
    p_daemon = sub.add_parser("daemon", help="foreground heartbeat loop")
    p_daemon.add_argument("--interval", type=float, default=60.0)
    p_daemon.add_argument("--max-pulses", type=int, default=None)
    p_daemon.add_argument("--watch", action="store_true",
                          help="scan the S4 inbox each heartbeat")
    p_status = sub.add_parser("status", help="current state + 9D metrics")
    p_status.add_argument("--json", action="store_true")
    sub.add_parser("verify", help="ledger + savepoint integrity")
    p_export = sub.add_parser("export", help="export canons/status/metrics")
    p_export.add_argument("file")
    p_export.add_argument("--outbox", action="store_true",
                          help="write the export through the S4 outbox gate")
    sub.add_parser("inbox", help="scan the S4 inbox once (gate + ingest new files)")
    p_fetch = sub.add_parser("fetch", help="fetch a file you name (gated read + ingest)")
    p_fetch.add_argument("path")
    p_fetch_url = sub.add_parser("fetch-url", help="fetch an allowlisted URL (HTTP off by default)")
    p_fetch_url.add_argument("url")
    sub.add_parser("outbox", help="list S4 outbox files")
    sub.add_parser("world", help="show S4 world policy (inbox/outbox/http)")
    p_trio = sub.add_parser("trio", help="trio evidence bridge (RCAP packet / 15D evidence map)")
    trio_sub = p_trio.add_subparsers(dest="trio_command", required=True)
    p_rcap = trio_sub.add_parser("rcap-export", help="export RCAP elicitation packet JSON")
    p_rcap.add_argument("--out", default="rcap-packet.json", help="output JSON path")
    p_15d = trio_sub.add_parser("15d-map", help="build gated 15D evidence map JSON")
    p_15d.add_argument("--packet", default="rcap-packet.json", help="RCAP packet JSON path")
    p_15d.add_argument("--out", default="15d-evidence-map.json", help="output JSON path")
    p_sp = sub.add_parser("savepoint", help="C11 save-point store (named checkpoints + audit)")
    sp_sub = p_sp.add_subparsers(dest="savepoint_command", required=True)
    p_sp_create = sp_sub.add_parser("create", help="create a named savepoint")
    p_sp_create.add_argument("name")
    p_sp_create.add_argument("--reason", default="", help="why this checkpoint exists")
    sp_sub.add_parser("list", help="list named savepoints")
    p_sp_restore = sp_sub.add_parser("restore", help="restore a named savepoint as the live state")
    p_sp_restore.add_argument("name")
    sp_sub.add_parser("show", help="print the Anti-Drift SAVE POINT text")
    p_sp_audit = sp_sub.add_parser("audit", help="audit all savepoints (checksum + ancestry)")
    p_sp_audit.add_argument("--json", action="store_true", help="print the full JSON audit")
    p_conf = sub.add_parser("conformance", help="run the C12 conformance suite")
    p_conf.add_argument("--out", default=None, help="write the JSON report to this path")

    args = parser.parse_args(argv)
    try:
        return _dispatch(args)
    except StoreError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    except TrioError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    except SavepointError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2


def _plain_status(mind) -> list[str]:
    """Plain-language status for average users (no jargon wall)."""
    status = mind.status()
    octs = status["oct"]
    lines = []
    lines.append(f"Your Mynd has read {status['fragments']} pieces of text "
                 f"and found {status['patterns']} patterns in them.")
    canons = status["canons"]
    if canons:
        lines.append(f"{len(canons)} idea(s) proved durable enough to become "
                     f"canons — the things it keeps through every reset:")
        for c in canons[:5]:
            text = c.get("text", str(c)) if isinstance(c, dict) else str(c)
            lines.append(f"  - {text}")
    else:
        lines.append("No canons yet — canons are ideas that survive resets. "
                     "Feed it more text and some will form.")
    if octs["collapsed"]:
        lines.append("Right now it is in a reset (collapse): coherence got "
                     "too tangled, so it is rebuilding around its canons. "
                     "This is normal and self-correcting.")
    else:
        lines.append(f"Coherence is {octs['C']:.0f} of a {octs['threshold']:.0f} reset "
                     f"threshold — {'calm' if octs['C'] < octs['threshold'] / 2 else 'getting tangled; a reset may come soon'}.")
    rebirths = sum(1 for e in mind.ledger.entries() if e["event"] == "rebirth_complete")
    lines.append(f"It has reset and rebuilt {rebirths} time(s), "
                 f"and every step is recorded in a tamper-evident ledger "
                 f"({status['ledger_head']['seq'] + 1} entries). "
                 f"Run `mynd verify` any time to check the record.")
    lines.append("Nothing here leaves your machine, and the core uses no "
                 "AI tokens — it is plain local computation.")
    return lines


def _cmd_start(args) -> int:
    """Guided first run for average users."""
    store = Store(args.home)
    mind = store.open()
    print("Welcome to RHI Mynd — a local-first cognitive core.")
    print("It reads text you give it, finds patterns, keeps what proves")
    print("durable, and records every step in a ledger you can verify.")
    print("It runs entirely on this machine. No account, no tokens.\n")
    if args.text:
        mind.ingest(args.text, kind="user")
        print("Read your text.")
    elif args.file:
        text = open(args.file, encoding="utf-8").read()
        n = 0
        for para in text.split("\n\n"):
            para = " ".join(para.split())
            if len(para) >= 20:
                mind.ingest(para, kind="user-file"); n += 1
        print(f"Read {n} paragraph(s) from {args.file}.")
    else:
        sample = [
            "Patterns repeat in nature: tides, seasons, heartbeats.",
            "Memory is not storage; it is reconstruction.",
            "A system that cannot reset will eventually jam.",
            "Patterns repeat in language: rhythm, rhyme, refrain.",
            "What survives a reset is what was load-bearing.",
            "Patterns repeat in thought: habits, loops, returns.",
        ]
        for line in sample:
            mind.ingest(line, kind="sample")
        print("No text given, so I fed it a small sample about patterns.")
        print("Next time:  mynd start --text \"your words\"  or  mynd start --file notes.txt")
    for _ in range(5):
        mind.pulse_idle()
    print("\nHere's where your Mynd stands:\n")
    for line in _plain_status(mind):
        print(line)
    store.save(mind)
    print("\nSaved. Try next:")
    print("  mynd status          full status with metrics")
    print("  mynd verify          check the ledger's integrity")
    print("  mynd run             interactive session — type and watch it think")
    print("  mynd savepoint create first --reason \"my first checkpoint\"")
    return 0


def _dispatch(args) -> int:
    if args.command == "start":
        return _cmd_start(args)

    if args.command == "explain":
        store = Store(args.home)
        mind = store.open()
        for line in _plain_status(mind):
            print(line)
        return 0
    if args.command == "verify":
        store = Store(args.home)
        report = store.verify()
        for key, value in report.items():
            print(f"{key}: {value}")
        return 0 if report.get("ok") else 1

    if args.command == "conformance":
        report = run_conformance()
        for check in report["checks"]:
            print(f"{'PASS' if check['ok'] else 'FAIL'}  {check['name']}")
            if not check["ok"]:
                print(f"      {check['evidence'].get('error', check['evidence'])}")
        print(f"Conformance: {report['passed']} passed, {report['failed']} failed")
        print(f"Report SHA-256: {report['report_sha256']}")
        if args.out:
            write_json(args.out, report)
            print(f"Report written to {args.out}")
        return 0 if report["ok"] else 1

    if args.command == "savepoint" and args.savepoint_command in ("list", "audit"):
        store = Store(args.home)
        sps = SavepointStore(store.home)
        if args.savepoint_command == "list":
            named = sps.list_named()
            if not named:
                print("No named savepoints yet. Create one: mynd savepoint create <name>")
            for rec in named:
                print(f"{rec['slug']}  {rec['created_at']}  "
                      f"ledger seq {rec['ledger_head']['seq']}  {rec.get('reason', '')}")
            return 0
        audit = sps.audit()
        if args.json:
            print(json.dumps(audit, indent=2))
        else:
            print(f"Ledger: {'ok' if audit['ledger_ok'] else 'FAILED'} "
                  f"({audit['ledger_entries']} entries)")
            for rec in audit["savepoints"]:
                mark = "ok" if rec["ok"] else "CORRUPT"
                label = rec.get("name") or rec["file"]
                print(f"[{mark}] {rec['kind']}: {label} "
                      f"checksum={rec.get('checksum', rec.get('error', '?'))} "
                      f"ancestry={rec.get('ancestry_ok', '?')}")
            print(f"Audit: {'ok' if audit['ok'] else 'FAILED'} "
                  f"({audit['corrupt_count']} corrupt)")
        return 0 if audit["ok"] else 1

    if args.command == "trio":
        if args.trio_command == "rcap-export":
            packet = build_rcap_packet(args.home)
            write_json(args.out, packet)
            head = packet["source"]["ledger_head"]
            summary = packet["evidence_summary"]
            print(f"RCAP packet written to {args.out}")
            print(f"Ledger head: seq {head['seq']} hash {head['hash'][:16]}...")
            print(f"Ledger entries (evidence count): {summary['ledger_entries_evidence_count']}")
            print("Reviewer slots are blank; no RCAP answers were invented.")
            if not packet["source"]["ledger_integrity"]["ok"]:
                print("Warning: ledger integrity check failed; packet records that status.")
                return 1
            return 0
        if args.trio_command == "15d-map":
            packet = load_packet(args.packet)
            evidence_map = build_15d_evidence_map(packet)
            write_json(args.out, evidence_map)
            coverage = evidence_map["evidence_coverage"]
            print(f"15D evidence map written to {args.out}")
            print(
                "Dimensions with evidence (evidence count only): "
                f"{coverage['dimensions_with_evidence_count']}/{coverage['dimensions_total']}"
            )
            print("Composite score: null (scoring gate closed; no dimension scores computed).")
            return 0
        return 2

    store, scheduler = _open(args.home)
    mind = scheduler.mind
    try:
        if args.command == "run":
            return run_repl(store, scheduler)
        if args.command == "ingest":
            with open(args.file, "r", encoding="utf-8") as fh:
                text = fh.read()
            chunks = ([ln.strip() for ln in text.splitlines() if ln.strip()]
                      if args.lines else _split_paragraphs(text))
            rebirths = 0
            canons_before = len(mind.canons())
            for chunk in chunks:
                rebirths += scheduler.pulse_input(chunk, kind="file").rebirths
            print(f"Ingested {len(chunks)} fragment(s); rebirths={rebirths}; "
                  f"canons {canons_before} -> {len(mind.canons())}")
            print(f"Fragments: {len(mind.memory)}  Patterns: {len(mind.memory.pattern_counts())}")
            return 0
        if args.command == "idle":
            for _ in range(args.n):
                result = scheduler.pulse_idle()
                print("[idle] " + _status_line(result, mind))
            return 0
        if args.command == "daemon":
            print(f"Heartbeat every {args.interval:.0f}s"
                  f"{' + inbox watch' if args.watch else ''}. Ctrl-C to stop.")

            def _on_world(records):
                for rec in records:
                    mark = "ingested" if rec["ok"] else f"DENIED ({rec['reason']})"
                    print(f"[world] {rec['path']}: {mark}")

            ran = scheduler.run_daemon(
                interval_s=args.interval, max_pulses=args.max_pulses,
                on_pulse=lambda r: print("[idle] " + _status_line(r, mind)),
                watch=args.watch, on_world=_on_world)
            print(f"Stopped after {ran} pulse(s). Saved.")
            return 0
        if args.command == "inbox":
            records = scheduler.world_pulse(origin="cli")
            if not records:
                print("Inbox: nothing new.")
            for rec in records:
                if rec["ok"]:
                    print(f"Ingested {rec['path']} ({rec['pulses']} pulse(s))")
                else:
                    print(f"Denied {rec['path']}: {rec['reason']}")
            return 0
        if args.command == "fetch":
            rec = scheduler.fetch_file(args.path)
            if rec["ok"]:
                print(f"Ingested {args.path} ({rec['pulses']} pulse(s))")
                return 0
            print(f"Denied: {rec['reason']}")
            return 1
        if args.command == "fetch-url":
            rec = scheduler.fetch_url(args.url)
            if rec["ok"]:
                print(f"Ingested {args.url} ({rec['pulses']} pulse(s))")
                return 0
            print(f"Denied: {rec['reason']}")
            return 1
        if args.command == "outbox":
            files = scheduler.world.outbox_files() if scheduler.world else []
            if not files:
                print("Outbox is empty.")
            for name in files:
                print(name)
            return 0
        if args.command == "world":
            policy = scheduler.world.policy
            print(f"Inbox: {', '.join(policy.inbox_roots)}")
            print(f"Outbox: {policy.outbox_dir}")
            print(f"HTTP: {'enabled' if policy.http_enabled else 'disabled (offline default)'}")
            print(f"Allowlist: {policy.http_allowlist or '(none)'}")
            print(f"Plain http: {'allowed' if policy.allow_http else 'not allowed (https only)'}")
            print(f"Max bytes per crossing: {policy.max_bytes}")
            return 0
        if args.command == "savepoint":
            sps = SavepointStore(store.home)
            if args.savepoint_command == "create":
                record = sps.save_named(mind, args.name, reason=args.reason)
                print(f"Named savepoint '{record['slug']}' created "
                      f"(ledger seq {record['ledger_head']['seq']}, "
                      f"checksum {record['checksum'][:16]}...)")
                return 0
            if args.savepoint_command == "restore":
                restored = sps.restore_named(args.name)
                scheduler.mind = restored
                store.save(restored)
                print(f"Restored named savepoint '{args.name}' as the live state. "
                      "Restore ledgered; previous latest rotated.")
                return 0
            if args.savepoint_command == "show":
                print(render_save_point_text(mind, store.home))
                return 0
            return 2
        if args.command == "status":
            if args.json:
                payload = {
                    "status": mind.status(),
                    "metrics9d": compute_9d(mind.memory, mind.oct.state,
                                            soar=mind.soar, clarion=mind.clarion,
                                            loops=mind.loops, ledger=mind.ledger),
                }
                print(json.dumps(payload, indent=2, default=str))
            else:
                _print_status(mind, print)
            return 0
        if args.command == "export":
            metrics = compute_9d(mind.memory, mind.oct.state, soar=mind.soar,
                                 clarion=mind.clarion, loops=mind.loops,
                                 ledger=mind.ledger)
            if args.file.endswith(".json"):
                payload = {"status": mind.status(), "metrics9d": metrics}
                text = json.dumps(payload, indent=2, default=str)
            else:
                lines = ["# RHI Mynd export", ""]
                status = mind.status()
                lines.append(f"Fragments: {status['fragments']}  "
                             f"Patterns: {status['patterns']}  "
                             f"Canons: {len(status['canons'])}")
                lines.append("")
                lines.append("## Canons")
                for c in status["canons"]:
                    lines.append(f"- [{c['hash'][:12]}] survivals={c['survivals']} :: {c['text']}")
                lines.append("")
                lines.append("## 9D metrics (candidate definitions, unvalidated)")
                for name, value in metrics["values"].items():
                    lines.append(f"- {name}: {value}")
                text = "\n".join(lines) + "\n"
            if args.outbox:
                rec = scheduler.write_note(os.path.basename(args.file), text,
                                           origin="cli_export")
                if rec["ok"]:
                    print(f"Exported to outbox: {rec['source']}")
                    return 0
                print(f"Denied: {rec['reason']}")
                return 1
            with open(args.file, "w", encoding="utf-8") as fh:
                fh.write(text)
            print(f"Exported to {args.file}")
            return 0
    finally:
        if args.command != "run":
            scheduler.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
