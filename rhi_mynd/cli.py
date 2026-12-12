# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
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
    rhi trio sitting-export export The Sitting evidence packet JSON
                            (alias: rcap-export)
    rhi trio 15d-map        build gated 15D evidence map JSON
    rhi savepoint create    named decision-point savepoint (C11)
    rhi savepoint list      list named savepoints
    rhi savepoint restore   restore a named savepoint (checked)
    rhi savepoint show      Anti-Drift SAVE POINT text (LIST/WORK/SAVE/SHRINK)
    rhi savepoint audit     audit every savepoint on disk
    rhi conformance         run the C12 conformance suite (JSON report)
    rhi speak "..."         ask the language organ (off by default; --ingest keeps the reply)
    rhi language            show language organ + embedder config (never prints keys)
    rhi mcp-serve           serve MCP over stdio (JSON-RPC 2.0; logs to stderr)
    rhi tools               list gate-checked tools (built-ins + skills)
    rhi tool <name> [json]  run one tool with JSON args (prints JSON result)
    rhi learn "<topic>"     queue a topic for autonomous research (claims, corroboration)
    rhi research [--run]    research goals/fetch caps/claim tiers (--run: pulse first)
    rhi ratify <id>         owner-ratify a claim fragment (canon-eligible)
    rhi reject <id>         owner-reject a claim fragment (archived, never deleted)
    rhi reason "<goal>"     grounded reasoning episode (propose -> gate -> act -> verify)
    rhi start --detect      guided first run + local Ollama (local-mind) pairing offer
    rhi face [--lan]        local web face: identity, grounded chat, live panels
    rhi soul                show the self-model (name, origin, commitments, interlocutors)
    rhi soul name "<name>"  owner-set the Mynd's name (ledgered)
    rhi soul name --choose  deterministic self-naming ritual (ledgered, recomputable)
    rhi soul commitments    list commitments (mechanical ones name their enforcement)
    rhi whoami              grounded self-report from the record (every field traceable)
    rhi method list         active-learning methods (candidates/validated/canon)
    rhi method propose      impasse -> validated method, candidate proposal, or abstention
    rhi method confirm      owner-confirm a candidate method (validation event)
    rhi method decline      decline a candidate (excluded; next proposed or abstention)
    rhi method use          apply a validated method (ledgered use/failure)
    rhi method improve      ledger a verified improvement (before/after refs)
    rhi method promote-answer  answer a promotion proposal (approved/refused/deferred)
    rhi method demote-answer   answer a demotion proposal (approved/refused/deferred)
    rhi method revisit      raise a refused/deferred proposal again
    rhi method check-completion  check a deliverable against the confirmed scope

All commands accept --home (default ~/.rhi-mynd or $RHI_HOME).
"""

from __future__ import annotations

import argparse
import json
import os
import sys

from . import lineage as lineage_mod
from . import swarm as swarm_mod
from .api import MyndSession
from .api import plain_status as _plain_status
from .language import LanguageError
from .conformance import run_conformance
from .lineage import LineageError
from .mcp import serve_stdio
from .metrics9d import compute_9d
from .research import ResearchError
from .savepoints import SavepointError, SavepointStore, render_save_point_text
from .scheduler import Scheduler
from .soul import SoulError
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
    # Instance identity: created once on first open (ledgered).
    lineage_mod.ensure_instance(store.home, mind.ledger)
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
    methods = status.get("methods") or {}
    if methods:
        counts = methods.get("counts") or {}
        out(f"Methods: {methods.get('total', 0)} "
            f"(candidate={counts.get('candidate', 0)}, "
            f"validated={counts.get('validated', 0)}, "
            f"canon={counts.get('canon', 0)}, "
            f"demoted={counts.get('demoted', 0)}); "
            f"open searches={len(methods.get('open_searches') or [])}, "
            f"pending proposals={len(methods.get('pending_proposals') or [])}")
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
    p_start.add_argument("--detect", action="store_true",
                         help="probe for a local Ollama server and offer the local-mind preset")
    p_start.add_argument("--ollama-url", default="http://localhost:11434",
                         help="Ollama base URL for --detect (default http://localhost:11434)")
    p_start.add_argument("--pair", action="store_true",
                         help="with --detect, pair a local Ollama model in one "
                              "command (no prompt): `mynd start --detect --pair`")
    p_reason = sub.add_parser(
        "reason",
        help="run a grounded reasoning episode toward a goal (propose -> gate -> act -> verify)")
    p_reason.add_argument("goal", help="the goal, in quotes")
    p_learn = sub.add_parser(
        "learn",
        help="queue a topic for autonomous research (gated fetch -> claims)")
    p_learn.add_argument("topic", help="what to learn about, in quotes")
    p_research = sub.add_parser(
        "research",
        help="research organ status: goals, fetch caps, claim tiers")
    p_research.add_argument("--run", action="store_true",
                            help="run a research pulse first")
    p_research.add_argument("--json", action="store_true",
                            help="print the research status as JSON")
    p_ratify = sub.add_parser(
        "ratify",
        help="owner-ratify a claim fragment (hash or unique prefix)")
    p_ratify.add_argument("fragment_id", help="fragment hash or unique prefix")
    p_reject = sub.add_parser(
        "reject",
        help="owner-reject a claim fragment (archived, never deleted)")
    p_reject.add_argument("fragment_id", help="fragment hash or unique prefix")
    p_ask = sub.add_parser(
        "ask",
        help="ask a question: memory retrieval + card catalog lookup")
    p_ask.add_argument("question", help="the question, in quotes")
    p_ask.add_argument("--json", action="store_true",
                       help="print the full result as JSON")
    p_digest = sub.add_parser(
        "digest",
        help="since-we-last-spoke digest, recomputed from the ledger (seq-mapped)")
    p_digest.add_argument("--json", action="store_true",
                          help="print the digest as JSON")
    p_teach = sub.add_parser(
        "teach",
        help="teach Mynd a fact: enters as an owner-stated claim with provenance")
    p_teach.add_argument("text", help="the fact to teach, in quotes")
    p_promise = sub.add_parser(
        "promise",
        help="record a promised teaching (prospective memory; resurfaces at session open)")
    p_promise.add_argument("topic", help="the topic you promise to teach, in quotes")
    p_catalog = sub.add_parser(
        "catalog",
        help="card catalog: sources Mynd can consult (list/add/remove/enable)")
    cat_sub = p_catalog.add_subparsers(dest="catalog_command")
    cat_sub.add_parser("list", help="list catalog entries (id/name/tier/enabled/origin)")
    p_cat_status = cat_sub.add_parser("status", help="catalog status + source track records")
    p_cat_status.add_argument("--json", action="store_true",
                              help="print the full status as JSON")
    p_cat_add = cat_sub.add_parser(
        "add", help="add a catalog source (JSON file, or interactive prompts)")
    p_cat_add.add_argument("file", nargs="?", default=None,
                           help="JSON file with one entry (or a list); omit for prompts")
    p_cat_add.add_argument("--test", action="store_true",
                           help="run one gated fetch to verify the endpoint answers")
    p_cat_remove = cat_sub.add_parser(
        "remove", help="remove a source (seed entries get a restorable disable)")
    p_cat_remove.add_argument("entry_id", help="catalog entry id")
    p_cat_enable = cat_sub.add_parser("enable", help="enable a catalog source")
    p_cat_enable.add_argument("entry_id", help="catalog entry id")
    p_cat_disable = cat_sub.add_parser("disable", help="disable a catalog source")
    p_cat_disable.add_argument("entry_id", help="catalog entry id")
    cat_sub.add_parser("on", help="turn the catalog on (owner switch)")
    cat_sub.add_parser("off", help="turn the catalog off (owner switch)")
    cat_sub.add_parser("proposals", help="list pending catalog proposals")
    p_cat_approve = cat_sub.add_parser("approve", help="approve a pending proposal")
    p_cat_approve.add_argument("entry_id", help="proposed entry id")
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
    p_daemon.add_argument("--consolidate-every", type=int, default=None,
                          metavar="N",
                          help="run sleep-time consolidation every N pulses (default off)")
    p_daemon.add_argument("--research-every", type=int, default=None,
                          metavar="N",
                          help="run a research pulse every N pulses (default off)")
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
    p_trio = sub.add_parser("trio", help="trio evidence bridge (The Sitting packet / 15D evidence map)")
    trio_sub = p_trio.add_subparsers(dest="trio_command", required=True)
    p_rcap = trio_sub.add_parser(
        "sitting-export", aliases=["rcap-export"],
        help="export The Sitting elicitation packet JSON (alias: rcap-export)")
    p_rcap.add_argument("--out", default="rcap-packet.json", help="output JSON path")
    p_15d = trio_sub.add_parser("15d-map", help="build gated 15D evidence map JSON")
    p_15d.add_argument("--packet", default="rcap-packet.json", help="The Sitting packet JSON path")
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
    p_speak = sub.add_parser("speak", help="ask the language organ (off by default; see `mynd language`)")
    p_speak.add_argument("prompt", help="what to ask, in quotes")
    p_speak.add_argument("--ingest", action="store_true",
                         help="ingest the response as a language fragment")
    p_speak.add_argument("--no-context", action="store_true",
                         help="do not build memory context")
    sub.add_parser("language", help="show language organ + embedder config (never prints keys)")
    sub.add_parser("consolidate",
                   help="sleep-time consolidation (canon review, rule refinement, compression)")
    p_lin = sub.add_parser("lineage", help="instance identity, inheritance, spawning")
    lin_sub = p_lin.add_subparsers(dest="lineage_command")
    p_lin_export = lin_sub.add_parser("export", help="write a sealed lineage bundle")
    p_lin_export.add_argument("file")
    p_lin_import = lin_sub.add_parser("import", help="inherit canons from a lineage bundle")
    p_lin_import.add_argument("file")
    p_lin_import.add_argument("--force", action="store_true",
                              help="replace an existing parent")
    p_lin_spawn = lin_sub.add_parser("spawn", help="spawn a child instance inheriting canons")
    p_lin_spawn.add_argument("new_home")
    p_swarm = sub.add_parser(
        "swarm",
        help="canon exchange with peer instances (Δ-checked, trust-routed)")
    swarm_sub = p_swarm.add_subparsers(dest="swarm_command")
    p_swarm_export = swarm_sub.add_parser(
        "export", help="write a sealed swarm bundle for a peer")
    p_swarm_export.add_argument("file")
    p_swarm_import = swarm_sub.add_parser(
        "import", help="import a peer's swarm bundle (Δ check + trust path)")
    p_swarm_import.add_argument("file")
    p_swarm_status = swarm_sub.add_parser(
        "status", help="swarm state: peers, cap, decision outcomes")
    p_swarm_status.add_argument("--json", action="store_true",
                                help="print the full status as JSON")
    sub.add_parser("mcp-serve",
                   help="serve MCP over stdio (JSON-RPC 2.0; protocol on stdout, logs on stderr)")
    p_tools = sub.add_parser("tools",
                             help="list gate-checked tools (built-ins + <home>/skills aliases)")
    p_tools.add_argument("--json", action="store_true", help="print the tool list as JSON")
    p_tool = sub.add_parser("tool",
                            help="run one gate-checked tool with JSON args (prints JSON result)")
    p_tool.add_argument("name", help="tool name (see `mynd tools`)")
    p_tool.add_argument("args", nargs="?", default="{}",
                        help="JSON object of tool arguments, e.g. '{\"code\": \"print(2+2)\"}'")

    p_compact = sub.add_parser(
        "compact",
        help="compaction (2.0): ledger checkpointing + consolidation summaries; compresses, never erases")
    compact_sub = p_compact.add_subparsers(dest="compact_command", required=True)
    compact_sub.add_parser("plan", help="tiered compaction plan (read-only)")
    p_ck = compact_sub.add_parser("checkpoint", help="move old ledger span to cold storage (dry-run unless --confirm)")
    p_ck.add_argument("--keep-tail", type=int, default=200)
    p_ck.add_argument("--confirm", action="store_true")
    p_rs = compact_sub.add_parser("restore", help="reverse checkpointing, byte-identical ledger (dry-run unless --confirm)")
    p_rs.add_argument("--confirm", action="store_true")
    p_cs = compact_sub.add_parser("consolidate", help="summarize archived clusters with provenance (dry-run unless --confirm)")
    p_cs.add_argument("--min-cluster", type=int, default=3)
    p_cs.add_argument("--confirm", action="store_true")
    compact_sub.add_parser("verify", help="verify ledger chain across checkpoints")
    p_eh = sub.add_parser("export-home", help="export the whole home to a zip with hash manifest (portability)")
    p_eh.add_argument("file")
    p_ih = sub.add_parser("import-home", help="import an exported home zip (hash-verified before any write)")
    p_ih.add_argument("file")
    p_ih.add_argument("--force", action="store_true", help="replace a non-empty home")
    p_ve = sub.add_parser("verify-export", help="verify an export zip's manifest + hashes")
    p_ve.add_argument("file")
    p_sd = sub.add_parser("self-diff", help="plain-words how-I've-changed view from the ledger")
    p_sd.add_argument("--json", action="store_true")
    p_face = sub.add_parser(
        "face",
        help="serve the local web face (identity, chat, live panels)")
    p_face.add_argument("--port", type=int, default=8765,
                        help="port to bind (default 8765)")
    p_face.add_argument("--lan", action="store_true",
                        help="bind all interfaces and require a token "
                             "for non-loopback API calls")
    p_face.add_argument("--home", dest="face_home", default=None,
                        help="brain home directory (same as the global --home)")
    p_face.add_argument("--no-open", action="store_true",
                        help="do not open the face in the default browser")
    p_soul = sub.add_parser(
        "soul", help="the self-model: name, origin, commitments, interlocutors")
    p_soul.add_argument("--json", action="store_true",
                        help="print the self-model as JSON")
    soul_sub = p_soul.add_subparsers(dest="soul_command")
    p_soul_name = soul_sub.add_parser(
        "name", help="owner-set the name, or run the self-naming ritual")
    p_soul_name.add_argument("name", nargs="?", default=None,
                             help="the name to set (omit with --choose)")
    p_soul_name.add_argument("--choose", action="store_true",
                             help="deterministic self-naming: hash(instance + "
                                  "ledger head) picks from the published pool")
    soul_sub.add_parser("commitments",
                        help="list commitments (mechanical ones name their enforcement)")
    p_whoami = sub.add_parser(
        "whoami", help="grounded self-report composed only from the record")
    p_whoami.add_argument("--json", action="store_true",
                          help="print the self-report fields as JSON")
    p_method = sub.add_parser(
        "method",
        help="active learning: procedural-memory methods "
             "(candidate lane, owner validation, promotion)")
    method_sub = p_method.add_subparsers(dest="method_command",
                                         required=True)
    p_m_list = method_sub.add_parser(
        "list", help="list method records, searches, proposals")
    p_m_list.add_argument("--json", action="store_true",
                          help="print the method state as JSON")
    p_m_propose = method_sub.add_parser(
        "propose",
        help="run the impasse flow: apply a validated method, "
             "propose a candidate, or abstain with receipts")
    p_m_propose.add_argument(
        "problem_key",
        help="problem key, impasse-kind:question-shape "
             "(e.g. no_operator:factoid)")
    p_m_propose.add_argument("problem", help="the stuck point, in quotes")
    p_m_propose.add_argument(
        "--candidate-json", default=None,
        help="JSON file (or inline JSON) with candidate(s): "
             "{solution, usage, limits, rationale, source} — "
             "usage is a step string or list of steps, limits "
             "is a string or a mapping; the deterministic "
             "core never fetches on its own")
    p_m_confirm = method_sub.add_parser(
        "confirm", help="owner-confirm a candidate (validation event)")
    p_m_confirm.add_argument("method_id")
    p_m_decline = method_sub.add_parser(
        "decline", help="decline a candidate (stays excluded)")
    p_m_decline.add_argument("method_id")
    p_m_decline.add_argument("--reason", default="")
    p_m_use = method_sub.add_parser(
        "use", help="apply a validated method (candidates denied)")
    p_m_use.add_argument("method_id")
    p_m_use.add_argument("--fail", action="store_true",
                         help="record the application as failed")
    p_m_improve = method_sub.add_parser(
        "improve",
        help="ledger a verified improvement (before/after refs)")
    p_m_improve.add_argument("method_id")
    p_m_improve.add_argument("before_ref")
    p_m_improve.add_argument("after_ref")
    p_m_improve.add_argument("--note", default="")
    p_m_promote = method_sub.add_parser(
        "promote-answer", help="answer a promotion proposal")
    p_m_promote.add_argument("method_id")
    p_m_promote.add_argument(
        "answer", choices=["approved", "refused", "deferred"])
    p_m_promote.add_argument("--canon-name", default=None)
    p_m_demote = method_sub.add_parser(
        "demote-answer", help="answer a demotion proposal")
    p_m_demote.add_argument("method_id")
    p_m_demote.add_argument(
        "answer", choices=["approved", "refused", "deferred"])
    p_m_revisit = method_sub.add_parser(
        "revisit", help="raise a refused/deferred proposal again")
    p_m_revisit.add_argument("method_id")
    p_m_check = method_sub.add_parser(
        "check-completion",
        help="check a deliverable against the confirmed scope "
             "(ledgered; a gap is not a completion)")
    p_m_check.add_argument(
        "--scope", default=None,
        help="confirmed scope items, comma-separated")
    p_m_check.add_argument(
        "--deliverable", default=None,
        help="deliverable items, comma-separated")
    p_m_check.add_argument(
        "--scope-file", default=None,
        help="file with one scope item per line")
    p_m_check.add_argument(
        "--deliverable-file", default=None,
        help="file with one deliverable item per line")
    p_m_check.add_argument("--scope-id", default="")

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
    except LineageError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    except SoulError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2


def _catalog_entry_from_prompts(input_fn=None) -> dict:
    """Interactive catalog-add prompts (terminal use). Returns an
    entry dict for validation; errors are reported by the caller."""
    input_fn = input_fn or input
    print("Add a catalog source. Press Ctrl-C to cancel.\n")
    name = input_fn("Source name (e.g. My Local Library API): ").strip()
    slug = "".join(c if c.isalnum() else "_" for c in name.lower()).strip("_")
    entry_id = input_fn(f"Entry id [{slug}]: ").strip() or slug
    homepage = input_fn("Homepage URL: ").strip()
    url_template = input_fn(
        "Query URL template (use {query} for the search text): ").strip()
    domains = [d.strip() for d in input_fn(
        "Domains, comma-separated (e.g. books, history): ").split(",") if d.strip()]
    keywords = [k.strip() for k in input_fn(
        "Keywords that should route questions here, comma-separated: "
    ).split(",") if k.strip()]
    print("Trust tiers: reference, scholarly, primary_data, news, community")
    trust_tier = input_fn("Trust tier [reference]: ").strip() or "reference"
    print("Publisher types: state, corporate, independent, academic, "
          "community, primary")
    publisher = input_fn("Publisher type [independent]: ").strip() or "independent"
    print("Categories: reference, scholarly, books_history, news, "
          "primary_government, earth_space_life, code_tech, culture_practical")
    category = input_fn("Category [reference]: ").strip() or "reference"
    response_format = input_fn(
        "Response format (json/rss/text) [json]: ").strip() or "json"
    entry = {
        "id": entry_id, "name": name, "homepage": homepage,
        "category": category, "domains": domains, "keywords": keywords,
        "url_template": url_template, "response_format": response_format,
        "trust_tier": trust_tier, "publisher_type": publisher,
        "terms_note": "Owner-added source; owner verified terms.",
        "rate_limit_s": 1.0, "enabled_default": True,
    }
    if response_format == "json":
        items_path = input_fn(
            "JSON path to the results list (blank if the response is "
            "one object): ").strip()
        fields_raw = input_fn(
            "Fields as name=path pairs, comma-separated "
            "(e.g. title=title, year=year): ").strip()
        fields = {}
        for pair in fields_raw.split(","):
            if "=" in pair:
                fname, fpath = pair.split("=", 1)
                fields[fname.strip()] = fpath.strip()
        claim_template = input_fn(
            "Claim template using {field} placeholders "
            "(e.g. {title} ({year})): ").strip()
        predicate = input_fn("Predicate (what the claim asserts, "
                             "e.g. publication): ").strip() or "statement"
        entry["extraction"] = {
            "kind": "json",
            "items_path": items_path or None,
            "fields": fields,
            "claim_template": claim_template,
            "predicate": predicate,
            "required": list(fields)[:1],
        }
    elif response_format == "rss":
        entry["extraction"] = {"kind": "rss", "max_sentences": 3}
    else:
        entry["extraction"] = {"kind": "text", "max_sentences": 3}
    return entry


def _cmd_catalog(args, input_fn=None) -> int:
    """`mynd catalog ...` — card catalog management."""
    input_fn = input_fn or input
    command = args.catalog_command or "list"
    with MyndSession.open(args.home) as session:
        if command in ("on", "off"):
            status = session.catalog_set_global(command == "on")
            print(f"Catalog {'enabled' if status['enabled'] else 'disabled'}"
                  f" — {status['enabled_entries']}/{status['entries']} "
                  f"sources enabled.")
            return 0
        if command == "list":
            entries = session.catalog_list()
            print(f"{'id':<24} {'tier':<14} {'enabled':<8} {'origin':<7} name")
            for row in entries:
                marker = "" if row.get("key_configured", True) \
                    else "  [needs key]"
                print(f"{row['id']:<24} {row['tier']:<14} "
                      f"{'yes' if row['enabled'] else 'no':<8} "
                      f"{row['origin']:<7} {row['name']}{marker}")
            status = session.catalog_status()
            print(f"\nCatalog {'enabled' if status['enabled'] else 'disabled'}"
                  f" — {status['enabled_entries']}/{status['entries']} "
                  f"sources enabled.")
            if not status["enabled"]:
                print("Set catalog.enabled to true in config.json to let "
                      "Mynd consult these sources.")
            return 0
        if command == "status":
            status = session.catalog_status()
            if args.json:
                print(json.dumps(status, indent=2, default=str))
                return 0
            print(f"Catalog: {'enabled' if status['enabled'] else 'disabled'}"
                  f" (top {status['top_k']} sources per question)")
            print(f"Entries: {status['enabled_entries']}/{status['entries']} enabled")
            print(f"By category: {status['by_category']}")
            print(f"By publisher type: {status['by_publisher_type']}")
            budgets = status.get("budgets") or {}
            print(f"Fetches today: {budgets.get('fetches_today', '?')} "
                  f"(per-ask cap "
                  f"{budgets.get('max_fetches_per_ask', '?')}, "
                  "per-host politeness; no daily budget)")
            if status["proposals_pending"]:
                print(f"Pending proposals: {status['proposals_pending']} "
                      "(see `mynd catalog proposals`)")
            stats = status["source_stats"]
            if stats:
                print("Source track records (queries/claims/corroborated/"
                      "contested, routing weight):")
                for cid in sorted(stats):
                    row = stats[cid]
                    print(f"  {cid}: {row['queries']}/{row['claims']}/"
                          f"{row['corroborations']}/{row['contested']}, "
                          f"weight {row['weight']}")
            for error in status["load_errors"]:
                print(f"load error: {error}", file=sys.stderr)
            return 0
        if command == "add":
            entries = []
            if args.file:
                try:
                    with open(args.file, "r", encoding="utf-8") as fh:
                        payload = json.load(fh)
                except (OSError, json.JSONDecodeError) as exc:
                    print(f"error: cannot read {args.file}: {exc}",
                          file=sys.stderr)
                    return 1
                entries = payload if isinstance(payload, list) else [payload]
            elif sys.stdin.isatty():
                entries = [_catalog_entry_from_prompts(input_fn)]
            else:
                print("error: give a JSON file, or run in a terminal "
                      "for interactive prompts", file=sys.stderr)
                return 1
            exit_code = 0
            for entry in entries:
                result = session.catalog_add(entry, test=args.test)
                if result["ok"]:
                    print(f"Added catalog source {result['id']!r} "
                          f"(written to catalog/{result['id']}.json).")
                    if args.test:
                        test = result["test"]
                        if test["ok"]:
                            print(f"  test fetch: endpoint answered, "
                                  f"{test['claims_extracted']} claim(s) "
                                  f"extractable")
                        else:
                            print(f"  test fetch: {test['reason']} "
                                  "(source added anyway; check the URL "
                                  "template and allowlist)")
                else:
                    exit_code = 1
                    print(f"Could not add {result['id']!r}:", file=sys.stderr)
                    for error in result["errors"]:
                        print(f"  - {error}", file=sys.stderr)
            return exit_code
        if command == "remove":
            result = session.catalog_remove(args.entry_id)
            if result["ok"]:
                print(f"Removed {result['id']!r}: {result['effect']}.")
                return 0
            for error in result["errors"]:
                print(f"error: {error}", file=sys.stderr)
            return 1
        if command in ("enable", "disable"):
            result = session.catalog_set_enabled(
                args.entry_id, command == "enable")
            if result["ok"]:
                print(f"{result['id']!r} is now "
                      f"{'enabled' if result['enabled'] else 'disabled'}.")
                return 0
            for error in result["errors"]:
                print(f"error: {error}", file=sys.stderr)
            return 1
        if command == "proposals":
            proposals = session.catalog_proposals()
            if not proposals:
                print("No pending catalog proposals.")
                return 0
            for proposal in proposals:
                print(f"  {proposal['id']}: {proposal['reason']}")
            print("Approve with: mynd catalog approve <id>")
            return 0
        if command == "approve":
            result = session.catalog_approve_proposal(args.entry_id)
            if result["ok"]:
                print(f"Approved and added {result['id']!r}.")
                return 0
            for error in result["errors"]:
                print(f"error: {error}", file=sys.stderr)
            return 1
    print("usage: mynd catalog list|status|add|remove|enable|disable|"
          "proposals|approve", file=sys.stderr)
    return 2


def _cmd_start(args, input_fn=input, detect_fn=None) -> int:
    """Guided first run for average users."""
    store = Store(args.home)
    mind = store.open()
    lineage_mod.ensure_instance(store.home, mind.ledger)
    print("Welcome to RHI Mynd — a local-first cognitive core.")
    print("It reads text you give it, finds patterns, keeps what proves")
    print("durable, and records every step in a ledger you can verify.")
    print("It runs entirely on this machine. No account, no tokens.\n")
    _offer_local_mind(store, mind, args, input_fn, detect_fn)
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


def _offer_local_mind(store, mind, args, input_fn, detect_fn) -> None:
    """Ollama detection + local-mind preset offer (v0.8.0 section 5).

    Runs only with --detect or on an interactive terminal. The
    preset is config values only; declining (or a non-interactive
    run, where no consent is possible) keeps the defaults.
    """
    from .preset import apply_preset, detect_ollama, local_mind_preset, preset_summary

    interactive = sys.stdin.isatty()
    if not args.detect and not interactive:
        return
    detect = detect_fn or detect_ollama
    models = detect(args.ollama_url)
    if models is None:
        if args.detect:
            print(f"No Ollama server answered at {args.ollama_url} — "
                  "keeping the offline defaults. (Install Ollama and "
                  "run `mynd start --detect` later to pair a local model.)\n")
        return
    if not models:
        print(f"An Ollama server answered at {args.ollama_url} but has no "
              "models yet. Pull one (e.g. `ollama pull llama3.2`) and run "
              "`mynd start --detect` again.\n")
        return
    print(f"Found a local Ollama server at {args.ollama_url} with models:")
    for i, name in enumerate(models, 1):
        print(f"  {i}. {name}")
    if getattr(args, "pair", False):
        # One-command path (v1.6.0): --detect --pair pairs
        # without a prompt, preferring small instruct models.
        preferred = ("llama3.2:3b", "qwen2.5:3b", "llama3.2", "qwen2.5")
        model = models[0]
        for pref in preferred:
            match = next((m for m in models
                          if m == pref or m.startswith(pref + ":")), None)
            if match:
                model = match
                break
        preset = local_mind_preset(model, args.ollama_url, models)
        apply_preset(store, preset)
        mind.ledger.append("preset_applied", {
            "preset": preset["preset"], "model": model,
            "base_url": args.ollama_url, "via": "start --detect --pair",
        })
        print("Local mind paired (one-command --pair):")
        for line in preset_summary(preset):
            print(f"  {line}")
        print("Grounded answers will be voiced by this model only "
              "after verification; unverified voicings are "
              "rejected and ledgered.\n")
        return
    if not interactive:
        print("Run `mynd start --detect` in a terminal to pair one of "
              "these as your Mynd's local mind. Defaults kept for now.\n")
        return
    try:
        answer = input_fn("Pair a local mind (language + embeddings + "
                          "research learning via Ollama)? [y/N] ").strip().lower()
    except (EOFError, KeyboardInterrupt):
        answer = ""
    if answer not in ("y", "yes"):
        print("Keeping the offline defaults. You can pair later with "
              "`mynd start --detect`.\n")
        return
    model = models[0]
    if len(models) > 1:
        try:
            pick = input_fn(f"Model number [1-{len(models)}, default 1]: ").strip()
        except (EOFError, KeyboardInterrupt):
            pick = ""
        if pick.isdigit() and 1 <= int(pick) <= len(models):
            model = models[int(pick) - 1]
    preset = local_mind_preset(model, args.ollama_url, models)
    apply_preset(store, preset)
    mind.ledger.append("preset_applied", {
        "preset": preset["preset"], "model": model,
        "base_url": args.ollama_url,
    })
    print("Local mind paired:")
    for line in preset_summary(preset):
        print(f"  {line}")
    print("")


def _method_items(inline: str | None, file: str | None) -> list:
    items: list = []
    if file:
        with open(file, "r", encoding="utf-8") as fh:
            items.extend(line.strip() for line in fh if line.strip())
    if inline:
        items.extend(part.strip() for part in inline.split(",")
                     if part.strip())
    return items


def _print_method_result(result: dict) -> None:
    kind = result.get("kind")
    if kind == "applied":
        print(f"Applied validated method {result['method_id']} "
              f"for {result['problem_key']} (uses={result['uses']}, "
              f"ledger seq {result['seq']}).")
    elif kind == "proposal":
        resumed = " (resumed open search)" if result.get("resumed") else ""
        print(f"Candidate proposed{resumed}: {result['method_id']} "
              f"for {result['problem_key']} "
              f"(ledger seq {result['seq']}).")
        print(f"  Solution: {result['solution']}")
        for step in result.get("usage") or []:
            print(f"    - {step}")
        if result.get("rationale"):
            print(f"  Rationale: {result['rationale']}")
        print(f"  Limits: {json.dumps(result.get('limits') or {})}")
        print(f"  Source: {result.get('source') or '(unspecified)'}; "
              f"sources checked: "
              f"{', '.join(result.get('sources_checked') or [])}")
        print("  Owner confirmation is required before first use: "
              f"mynd method confirm {result['method_id']} "
              f"(or decline: mynd method decline "
              f"{result['method_id']}).")
    elif kind == "abstention":
        print(f"Abstention for {result['problem_key']}: no qualified "
              f"candidate (ledger seq {result.get('seq')}).")
        print(f"  Sources checked: "
              f"{', '.join(result.get('sources_checked') or [])}")
        print(f"  Stuck point: {result.get('stuck_point')}")
        if result.get("excluded_ids"):
            print(f"  Excluded candidates: "
                  f"{', '.join(result['excluded_ids'])}")
        print("  The standard was not lowered; the abstention "
              "names what was tried.")
    else:
        print(json.dumps(result, indent=2, default=str))


def _cmd_method(args, mind) -> int:
    """`mynd method ...` — thin wrappers over MethodStore."""
    from .methods import MethodError

    store = mind.methods
    command = args.method_command
    try:
        if command == "list":
            if args.json:
                payload = {
                    "summary": store.summary(),
                    "records": [r.to_json()
                                for r in store.list_records()],
                }
                print(json.dumps(payload, indent=2, default=str))
                return 0
            summary = store.summary()
            counts = summary["counts"]
            print(f"Methods: {summary['total']} "
                  f"(candidate={counts['candidate']}, "
                  f"validated={counts['validated']}, "
                  f"canon={counts['canon']}, "
                  f"demoted={counts['demoted']})")
            for record in store.list_records():
                extra = ""
                if record.status == "canon":
                    extra = f" :: {record.index_line}"
                print(f"  [{record.method_id}] {record.status} "
                      f"{record.problem_key} uses={record.uses} "
                      f"improvements={record.improvements} "
                      f"failures={record.failures} "
                      f"validated_by={record.validated_by}{extra}")
            for search in summary["open_searches"]:
                print(f"  open search {search['problem_key']}: "
                      f"step={search['step']}, sources checked: "
                      f"{', '.join(search['sources_checked'])}")
            for pending in summary["pending_proposals"]:
                print(f"  pending {pending['kind']} proposal: "
                      f"{pending['method_id']}")
            return 0
        if command == "propose":
            candidates = []
            if args.candidate_json:
                raw = args.candidate_json
                if os.path.exists(raw):
                    with open(raw, "r", encoding="utf-8") as fh:
                        raw = fh.read()
                payload = json.loads(raw)
                candidates = (payload if isinstance(payload, list)
                              else [payload])

            def search_fn(query):
                return {"candidates": candidates,
                        "sources_checked": ["owner_supplied"]}

            result = store.handle_impasse(
                args.problem_key, args.problem,
                search_fn=search_fn if candidates else None)
            _print_method_result(result)
            return 0 if result["kind"] in ("applied", "proposal") else 1
        if command == "confirm":
            result = store.confirm_candidate(args.method_id)
            print(f"Validated {result['method_id']} "
                  f"(owner-validation event at ledger seq "
                  f"{result['validated_by']}). Apply with: "
                  f"mynd method use {result['method_id']}")
            return 0
        if command == "decline":
            result = store.decline_candidate(
                args.method_id, reason=args.reason)
            if result.get("kind") in ("proposal", "abstention"):
                _print_method_result(result)
                return 0 if result["kind"] == "proposal" else 1
            print(f"Declined {args.method_id} "
                  f"(ledger seq {result.get('seq')}); it stays "
                  "excluded for this problem key.")
            return 0
        if command == "use":
            result = store.apply_method(args.method_id,
                                        success=not args.fail)
            if not result["ok"]:
                print(f"Denied: {result['reason']} "
                      f"(denial ledgered at seq {result['seq']}). "
                      "Candidates are never applied without an "
                      "owner-validation event.")
                return 1
            print(f"Applied {result['method_id']}: "
                  f"success={result['success']} "
                  f"uses={result['uses']} "
                  f"failures={result['failures']} "
                  f"(ledger seq {result['seq']}).")
            if result.get("promotion_proposal"):
                print("Promotion proposed (uses>=5, "
                      "improvements>=2; bar adopted, not derived). "
                      f"Answer: mynd method promote-answer "
                      f"{result['method_id']} approved|refused|deferred")
            if result.get("demotion_proposal"):
                prop = result["demotion_proposal"]
                print(f"Demotion proposed (failure rate "
                      f"{prop['failure_rate']} over the declared "
                      f"window). Answer: mynd method demote-answer "
                      f"{result['method_id']} approved|refused|deferred")
            return 0
        if command == "improve":
            result = store.record_improvement(
                args.method_id, args.before_ref, args.after_ref,
                note=args.note)
            print(f"Improvement ledgered for {result['method_id']}: "
                  f"improvements={result['improvements']} "
                  f"(ledger seq {result['seq']}).")
            if result.get("promotion_proposal"):
                print("Promotion proposed (uses>=5, "
                      "improvements>=2; bar adopted, not derived). "
                      f"Answer: mynd method promote-answer "
                      f"{result['method_id']} approved|refused|deferred")
            return 0
        if command == "promote-answer":
            result = store.answer_promotion(
                args.method_id, args.answer,
                canon_name=args.canon_name)
            if args.answer == "approved":
                print(f"Promoted {result['method_id']} to canon "
                      f"procedure {result['canon_name']} "
                      f"v{result['canon_version']} "
                      f"(ledger seq {result['promoted_seq']}).")
                print(f"  Index: {result['index_line']}")
            else:
                print(f"Promotion {args.answer} for "
                      f"{result['method_id']} (ledger seq "
                      f"{result['seq']}); no re-proposal until "
                      f"`mynd method revisit {result['method_id']}`.")
            return 0
        if command == "demote-answer":
            result = store.answer_demotion(args.method_id, args.answer)
            if args.answer == "approved":
                print(f"Demoted {result['method_id']} back to the "
                      f"method lane (status={result['status']}, "
                      f"ledger seq {result['demoted_seq']}); "
                      "history intact, still owner-validated.")
            else:
                print(f"Demotion {args.answer} for "
                      f"{result['method_id']} (ledger seq "
                      f"{result['seq']}).")
            return 0
        if command == "revisit":
            result = store.raise_revisit(args.method_id)
            print(f"Revisit raised for {result['method_id']} "
                  f"(ledger seq {result['revisit_seq']}).")
            if result.get("promotion_proposal"):
                print("Promotion re-proposed. Answer: mynd method "
                      f"promote-answer {result['method_id']} "
                      "approved|refused|deferred")
            if result.get("demotion_proposal"):
                print("Demotion re-proposed. Answer: mynd method "
                      f"demote-answer {result['method_id']} "
                      "approved|refused|deferred")
            return 0
        if command == "check-completion":
            scope = _method_items(args.scope, args.scope_file)
            deliverable = _method_items(
                args.deliverable, args.deliverable_file)
            result = store.check_completion(
                scope, deliverable, scope_id=args.scope_id)
            if result["complete"]:
                print(f"Complete: all {len(result['matched'])} "
                      f"scope item(s) present (ledger seq "
                      f"{result['seq']}).")
                return 0
            print(f"NOT complete: {len(result['missing'])} scope "
                  f"item(s) missing (ledger seq {result['seq']}):")
            for item in result["missing"]:
                print(f"  missing: {item}")
            print("A gap fires the impasse flow, not a completion "
                  "report: mynd method propose <problem_key> "
                  "\"<stuck point>\"")
            return 1
    except MethodError as exc:
        print(f"Refused: {exc}", file=sys.stderr)
        return 1
    except (OSError, json.JSONDecodeError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    return 2


def _dispatch(args) -> int:
    if args.command == "face":
        from .face import FaceServer

        home = getattr(args, "face_home", None) or args.home
        session = MyndSession.open(home, app_first_run=True)
        server = FaceServer(session, port=args.port, lan=args.lan)
        try:
            server.start()
            from .version import __version__

            print(f"RHI Mynd v{__version__} face: {server.open_url}",
                  flush=True)
            print("(That link carries this start's token — "
                  "keep it private.)", flush=True)
            from .face import print_face_self_test
            print_face_self_test(server)
            if server.lan:
                print("LAN mode: non-loopback API calls need this token "
                      "(shown once):", flush=True)
                print(f"  {server.token}", flush=True)
                lan_urls = server.lan_urls
                if lan_urls:
                    for lan_url in lan_urls:
                        print("Open with token (other devices): "
                              f"{lan_url}?token={server.token}",
                              flush=True)
                else:
                    print("Could not detect a LAN address for this "
                          "machine. From another device, open "
                          f"http://<this-machine-LAN-IP>:{server.bound_port}/"
                          f"?token={server.token}", flush=True)
                print(f"This machine only: {server.open_url}",
                      flush=True)
            else:
                print("Loopback only. Use --lan to reach it from other "
                      "devices on your network (token required).",
                      flush=True)
            print("Ctrl-C to stop.", flush=True)
            if not getattr(args, "no_open", False):
                from .face import open_face_browser

                if not open_face_browser(server):
                    print("Could not open your browser "
                          "automatically. Open the link above "
                          "to talk to your Mynd.", flush=True)
            server.serve_forever()
        finally:
            server.shutdown()
            session.close()
        return 0

    if args.command == "start":
        return _cmd_start(args)

    if args.command == "reason":
        with MyndSession.open(args.home) as session:
            outcome = session.reason(args.goal, source="user")
        print(f"Goal: {args.goal}")
        for record in outcome["steps"]:
            mark = {"executed": "ok", "denied": "DENIED",
                    "failed": "failed"}.get(record["status"], record["status"])
            verified = " verified" if record.get("verified") else ""
            print(f"  [{mark}] {record['kind']} {record['step']}{verified} "
                  f"({record['reason']})")
        if outcome["answer"]:
            print(f"\n{outcome['answer']}")
        print(f"\nEpisode {outcome['episode']}: {outcome['status']}"
              f" — {outcome['steps_executed']} step(s) executed, "
              f"{outcome['steps_verified']} verified, "
              f"{len(outcome['denials'])} denial(s), "
              f"{outcome['replans']} replan(s).")
        if outcome["stop_reason"]:
            print(f"Stopped: {outcome['stop_reason']}")
        return 0 if outcome["ok"] else 1

    if args.command == "learn":
        try:
            with MyndSession.open(args.home) as session:
                result = session.learn(args.topic)
        except ResearchError as exc:
            print(f"error: {exc}", file=sys.stderr)
            return 1
        print(f"Research goal {result['goal_id']}: {result['topic']!r} "
              f"-> {result['goal_status']}")
        print(f"Provider: {result['provider']}  Fetches: {result['fetches']}  "
              f"Claims ingested: {len(result['claims'])}  "
              f"Promoted: {len(result['promotions'])}  "
              f"Contested: {len(result['contested'])}")
        for detail in result["claim_details"]:
            mark = ("canon" if detail["canon"]
                    else "contested (held)" if detail["contested"]
                    else "canon-eligible" if detail["tier"] == "canon_eligible"
                    else "claim (uncorroborated)")
            print(f"  [{detail['hash'][:12]}] {mark}")
        if result["budget_exhausted"]:
            print("Per-pulse fetch cap reached; the goal stays open for the next pulse.")
        if result["note"]:
            print(result["note"])
            print("Configure research.search_provider + world.http_allowlist "
                  "in config.json to enable fetching.")
        return 0

    if args.command == "research":
        pulse = None
        with MyndSession.open(args.home) as session:
            if args.run:
                pulse = session.research_pulse()
                if not args.json:
                    print(f"Research pulse: goals created={len(pulse['goals_created'])} "
                          f"done={len(pulse['goals_done'])} "
                          f"failed={len(pulse['goals_failed'])} "
                          f"fetches={pulse['fetches']} "
                          f"claims={len(pulse['claims'])}")
            status = session.research_status()
        if args.json:
            # --json means stdout is pure JSON: the pulse summary
            # rides inside the object, never as a human line
            # before it (v1.0.3 audit fix, cluster 3).
            if pulse is not None:
                status = dict(status, pulse={
                    "goals_created": pulse["goals_created"],
                    "goals_done": pulse["goals_done"],
                    "goals_failed": pulse["goals_failed"],
                    "fetches": pulse["fetches"],
                    "claims": pulse["claims"],
                })
            print(json.dumps(status, indent=2, default=str))
            return 0
        budgets = status.get("budgets") or {}
        print(f"Research organ: {'enabled' if status['enabled'] else 'disabled'}; "
              f"provider: {status['provider']}")
        print(f"Fetches today: {budgets.get('fetches_today', '?')} "
              f"(per-pulse cap {budgets.get('max_fetches_per_pulse', '?')}, "
              "per-host politeness; no daily budget)")
        print(f"Trusted domains: {', '.join(status['trusted_domains']) or '(none)'}")
        claims = status["claims"]
        print(f"Claims: {claims['uncorroborated']} uncorroborated "
              f"({claims['contested']} contested), "
              f"{claims['canon_eligible']} canon-eligible, "
              f"{claims['rejected']} rejected")
        if status["stale_canons"]:
            print(f"Stale canons: {len(status['stale_canons'])} "
                  "(down-weighted until re-corroborated)")
        print(f"Goals: {len(status['goals'])}")
        for goal in status["goals"]:
            print(f"  [{goal['id']}] {goal['status']} ({goal['trigger']}): "
                  f"{goal['topic']}")
        return 0

    if args.command == "ask":
        from .catalog import CatalogError

        try:
            with MyndSession.open(args.home) as session:
                memory_hits = session.ask(args.question)
                catalog_result = session.ask_catalog(args.question)
        except CatalogError as exc:
            print(f"error: {exc}", file=sys.stderr)
            return 1
        if args.json:
            print(json.dumps({"memory": memory_hits,
                              "catalog": catalog_result},
                             indent=2, default=str))
            return 0
        if memory_hits:
            print("From memory:")
            for hit in memory_hits:
                mark = "canon" if hit["canon"] else hit["tier"]
                print(f"  [{mark}] {hit['text']}")
            print()
        print(catalog_result["answer"])
        if catalog_result["claims"]:
            print("\nSources:")
            for claim in catalog_result["claims"]:
                print(f"  - {claim['source_name']} ({claim['tier']}, "
                      f"{claim['corroboration']}): {claim['url']}")
        if not catalog_result["catalog_enabled"]:
            print("\nThe catalog is switched off, so Mynd cannot "
                  "search. Run `mynd catalog on` to turn it on.")
        return 0

    if args.command == "digest":
        with MyndSession.open(args.home) as session:
            digest = session.open_digest()
        if args.json:
            print(json.dumps(digest, indent=2, default=str))
            return 0
        if not digest["sentences"]:
            print(f"Nothing changed in the record since seq "
                  f"{digest['since_seq']} (head seq "
                  f"{digest['head_seq']}).")
            return 0
        print("Since we last spoke:")
        for sentence in digest["sentences"]:
            seqs = ", ".join(str(s) for s in sentence["seqs"])
            print(f"  {sentence['text']} [seq {seqs}]")
        return 0

    if args.command == "teach":
        with MyndSession.open(args.home) as session:
            result = session.teach(args.text)
        print(f"Recorded as an owner-stated claim "
              f"[{result['hash'][:12]}] (taught at ledger seq "
              f"{result['taught_seq']}, teaching ledgered at "
              f"seq {result['ledger_seq']}). Held below canon "
              f"until corroborated or ratified.")
        return 0

    if args.command == "promise":
        with MyndSession.open(args.home) as session:
            result = session.promise_teaching(args.topic)
        print(f"Promised teaching recorded at ledger seq "
              f"{result['seq']}: {result['topic']!r}. It will "
              f"resurface in the session-open digest until "
              f"taught.")
        return 0

    if args.command == "catalog":
        return _cmd_catalog(args)

    if args.command in ("ratify", "reject"):
        try:
            with MyndSession.open(args.home) as session:
                result = (session.ratify(args.fragment_id)
                          if args.command == "ratify"
                          else session.reject(args.fragment_id))
        except ResearchError as exc:
            print(f"error: {exc}", file=sys.stderr)
            return 1
        if not result["ok"]:
            print(f"Refused: {result['reason']}")
            return 1
        if args.command == "ratify":
            print(f"Ratified [{result['hash'][:12]}]: {result['effect']}"
                  + (" (was contested)" if result.get("was_contested") else ""))
        else:
            print(f"Rejected [{result['hash'][:12]}]: archived "
                  "(out of retrieval, never deleted)")
        return 0

    if args.command == "whoami":
        with MyndSession.open(args.home) as session:
            result = session.whoami()
        if args.json:
            print(json.dumps(result["report"], indent=2, default=str))
        else:
            print(result["text"])
        return 0

    if args.command == "soul":
        with MyndSession.open(args.home) as session:
            if args.soul_command == "name":
                if args.choose:
                    if args.name:
                        print("error: give a name or --choose, not both",
                              file=sys.stderr)
                        return 2
                    result = session.choose_name()
                    print(f"Self-naming ritual chose: {result['name']} "
                          f"(pool index {result['pool_index']}, seed "
                          f"{result['seed_hash'][:12]}… — recomputable "
                          "from instance id + ledger head)")
                    return 0
                if not args.name:
                    print("error: mynd soul name needs a name, "
                          "or --choose for the self-naming ritual",
                          file=sys.stderr)
                    return 2
                result = session.set_name(args.name)
                print(f"Name set: {result['name']} "
                      f"(was {result['previous_name']}; ledgered)")
                return 0
            model = session.soul()
        if args.soul_command == "commitments":
            for c in model["commitments"]:
                kind = "mechanical" if c["mechanical"] else "stated"
                print(f"[{c['id']}] ({kind}) {c['text']}")
                if c["mechanical"]:
                    print(f"    enforced by: {c['enforcement']}")
            print(f"Register SHA-256: {model['commitments_sha256']}")
            print("Edit via the API (session.set_commitments) or "
                  "soul.json in the home; API edits are ledgered.")
            return 0
        if args.json:
            print(json.dumps(model, indent=2, default=str))
            return 0
        origin = model["origin"]
        print(f"Name: {model['name']} (basis: {model['name_basis']})")
        print(f"Avatar: {model['avatar']['glyph']} hue={model['avatar']['hue']} "
              f"seed={model['avatar']['seed'][:12]}…")
        print(f"Instance: {origin['instance_id']}")
        print(f"Created: {origin['created_at']}")
        if origin["parent_instance_id"]:
            print(f"Parent: {origin['parent_instance_id']} "
                  f"(recorded lineage depth {origin['lineage_depth']})")
        else:
            print("Parent: none (founding instance)")
        print(f"Children: {origin['children_count']}")
        mech = sum(1 for c in model["commitments"] if c["mechanical"])
        print(f"Commitments: {len(model['commitments'])} "
              f"({mech} mechanically enforced; see `mynd soul commitments`)")
        prefs = model["preferences"]
        if prefs["top_topics"]:
            print("Top topics: " + ", ".join(
                f"{t['topic']} ({t['count']})" for t in prefs["top_topics"][:5]))
        if prefs["trusted_sources"]:
            print("Trusted sources: " + ", ".join(
                f"{s['domain']} ({s['corroborated']} corroborated)"
                for s in prefs["trusted_sources"][:5]))
        interlocutors = model.get("interlocutors") \
            or model.get("relationships") or []
        if interlocutors:
            print("Interlocutors (interaction records; handles "
                  "are caller-supplied):")
            for r in interlocutors:
                topics = ", ".join(t["topic"] for t in r["topics"]) or "—"
                counts = r.get("outcome_counts") or {}
                print(f"  {r['handle']}: {r['interaction_count']} "
                      f"interaction(s), topics: {topics}, "
                      f"notes: {len(r['notes'])}, questions: "
                      f"{counts.get('answered', 0)} answered / "
                      f"{counts.get('abstained', 0)} abstained")
        else:
            print("Interlocutors: none recorded yet.")
        depth = model.get("memory_depth") or {}
        if depth:
            pending = (depth.get("prospective") or {}).get(
                "pending_teachings") or []
            print(f"Memory depth: {depth.get('error_count', 0)} "
                  f"correction(s) in error memory; "
                  f"{len(pending)} promised teaching(s) pending.")
        print("Run `mynd whoami` for the grounded self-report.")
        return 0


    if args.command == "compact":
        import json as _json
        from . import compaction as _comp
        home = Store(args.home).home
        if args.compact_command == "plan":
            with MyndSession.open(args.home) as session:
                print(_json.dumps(_comp.compaction_plan(
                    session.mind.memory), indent=2, default=str))
            return 0
        if args.compact_command == "verify":
            report = _comp.verify_with_checkpoints(home)
            print(_json.dumps(report, indent=2, default=str))
            return 0 if report.get("ok") else 1
        if args.compact_command == "checkpoint":
            report = _comp.checkpoint_ledger(
                home, keep_tail=args.keep_tail,
                confirm=args.confirm)
            print(_json.dumps(report, indent=2, default=str))
            return 0 if report.get("ok") else 1
        if args.compact_command == "restore":
            report = _comp.restore_ledger(
                home, confirm=args.confirm)
            print(_json.dumps(report, indent=2, default=str))
            return 0 if report.get("ok") else 1
        if args.compact_command == "consolidate":
            with MyndSession.open(args.home) as session:
                report = _comp.consolidate_archived(
                    session.mind.memory,
                    ledger=session.mind.ledger,
                    min_cluster=args.min_cluster,
                    confirm=args.confirm)
                if args.confirm:
                    session.store.save(session.mind)
            print(_json.dumps(report, indent=2, default=str))
            return 0
    if args.command in ("export-home", "import-home",
                        "verify-export"):
        import json as _json
        from .portability import (PortabilityError, export_home,
                                  import_home, verify_export)
        try:
            if args.command == "export-home":
                report = export_home(Store(args.home).home,
                                     args.file)
            elif args.command == "import-home":
                report = import_home(args.file,
                                     Store(args.home).home,
                                     force=args.force)
            else:
                report = verify_export(args.file)
        except PortabilityError as exc:
            print(f"portability: {exc}")
            return 1
        print(_json.dumps(report, indent=2, default=str))
        return 0
    if args.command == "self-diff":
        import json as _json
        with MyndSession.open(args.home) as session:
            diff = session.self_diff()
        if args.json:
            print(_json.dumps(diff, indent=2, default=str))
        else:
            for line in diff.get("lines") or []:
                print(line)
        return 0
    if args.command == "explain":
        store = Store(args.home)
        mind = store.open()
        lineage_mod.ensure_instance(store.home, mind.ledger)
        for line in _plain_status(mind):
            print(line)
        return 0
    if args.command == "verify":
        store = Store(args.home)
        report = store.verify()
        for key, value in report.items():
            print(f"{key}: {value}")
        return 0 if report.get("ok") else 1

    if args.command == "language":
        with MyndSession.open(args.home) as session:
            cfg = session.language_config()
        lang = cfg["language"]
        emb = cfg["embedder"]
        print("Language organ (item 1):")
        print(f"  Enabled: {lang['enabled']}")
        print(f"  Provider: {lang['provider']}")
        print(f"  Model: {lang['model']}")
        print(f"  Base URL: {lang['base_url'] or '(none)'}")
        if lang["api_key_env"]:
            present = "set" if lang["api_key_present"] else "NOT SET"
            print(f"  API key env var: {lang['api_key_env']} ({present}; value never shown)")
        else:
            print("  API key env var: (none configured)")
        print(f"  Allowed hosts: {', '.join(lang['allowed_hosts']) or '(none)'}")
        print(f"  Host gate: {'allowed' if lang['host_allowed'] else 'DENIED'} ({lang['host_reason']})")
        print(f"  Max context fragments: {lang['max_context']}")
        print("Embedder (item 5):")
        print(f"  Embedder: {emb['embedder']} (id {emb['embedder_id']})")
        if emb["embedder"] == "ollama":
            print(f"  Model: {emb['embed_model']}")
            print(f"  Base URL: {emb['base_url']}")
            print(f"  Host gate: {'allowed' if emb['host_allowed'] else 'DENIED'} ({emb['host_reason']})")
        if not lang["enabled"]:
            print("The language organ is off. Enable it in config.json, e.g.:")
            print('  "language": {"enabled": true, "provider": "fake"}')
        return 0

    if args.command == "speak":
        try:
            with MyndSession.open(args.home) as session:
                out = session.speak(
                    args.prompt,
                    context="none" if args.no_context else "auto",
                    ingest_response=args.ingest)
        except LanguageError as exc:
            print(f"error: {exc}", file=sys.stderr)
            return 1
        print(out["text"])
        tokens = f", tokens={out['tokens']}" if out["tokens"] is not None else ""
        ingested = "; ingested as language fragment" if out["ingested"] else ""
        print(f"[{out['provider']}/{out['model']}] context: "
              f"{len(out['context_used'])} fragment(s){tokens}{ingested}",
              file=sys.stderr)
        return 0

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
        if args.trio_command in ("sitting-export", "rcap-export"):
            packet = build_rcap_packet(args.home)
            write_json(args.out, packet)
            head = packet["source"]["ledger_head"]
            summary = packet["evidence_summary"]
            print(f"The Sitting packet written to {args.out}")
            print(f"Ledger head: seq {head['seq']} hash {head['hash'][:16]}...")
            print(f"Ledger entries (evidence count): {summary['ledger_entries_evidence_count']}")
            print("Reviewer slots are blank; no The Sitting answers were invented.")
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

    if args.command == "mcp-serve":
        # Stdio MCP: stdout carries JSON-RPC only. The session is
        # saved (and the lock released) when the host disconnects.
        session = MyndSession.open(args.home)
        try:
            return serve_stdio(session)
        finally:
            session.close()

    if args.command == "tools":
        with MyndSession.open(args.home) as session:
            tools = session.tools()
            skills_dir = os.path.join(session.home, "skills")
        if args.json:
            print(json.dumps(tools, indent=2))
            return 0
        for tool in tools:
            flags = tool["effect"] + (
                ", user-source only" if tool["requires_user_source"] else "")
            print(f"{tool['name']}  [{flags}; {tool['origin']}]")
            print(f"    {tool['description']}")
        print(f"Skill aliases: drop JSON files in {skills_dir} "
              "(name -> built-in handler; see `mynd tools --json`).")
        print("Run one with:  mynd tool <name> '<json-args>'")
        return 0

    if args.command == "tool":
        try:
            tool_args = json.loads(args.args)
        except json.JSONDecodeError as exc:
            print(f"error: tool args are not valid JSON: {exc}", file=sys.stderr)
            return 2
        if not isinstance(tool_args, dict):
            print("error: tool args must be a JSON object", file=sys.stderr)
            return 2
        with MyndSession.open(args.home) as session:
            # The CLI invocation itself is the user's initiative:
            # triggered_by=True ledgers the tool_request trigger.
            result = session.call_tool(
                args.name, tool_args, triggered_by=True, source="user")
        print(json.dumps(result, indent=2, default=str))
        return 0 if result.get("ok") else 1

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

            def _on_consolidate(res):
                print(f"[consolidate] canons {res['canons_present']}/{res['canons_reviewed']} present, "
                      f"rules retired={len(res['rules_retired'])} boosted={len(res['rules_boosted'])}, "
                      f"fragments archived={len(res['fragments_archived'])}, "
                      f"stale canons={len(res.get('stale_canons', []))}")

            def _on_research(res):
                print(f"[research] goals done={len(res['goals_done'])} "
                      f"failed={len(res['goals_failed'])}, fetches={res['fetches']}, "
                      f"claims={len(res['claims'])}, promoted={len(res['promotions'])}")

            ran = scheduler.run_daemon(
                interval_s=args.interval, max_pulses=args.max_pulses,
                on_pulse=lambda r: print("[idle] " + _status_line(r, mind)),
                watch=args.watch, on_world=_on_world,
                consolidate_every=args.consolidate_every,
                on_consolidate=_on_consolidate,
                research_every=args.research_every,
                on_research=_on_research)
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
        if args.command == "consolidate":
            cfg_floor = store.config().get("consolidate_strength_floor")
            cfg_stale = (store.config().get("research") or {}).get("staleness_days")
            # Sleep-time re-verification (v1.3): with the
            # catalog enabled, due canons are re-checked
            # against it during the pass.
            from .catalog import build_catalog_organ
            from .embed import make_embedding_service
            from .research import organ_from_config, research_config_from
            research_cfg = research_config_from(store.config())
            research_organ = organ_from_config(
                mind, store.open_world(mind), store.config())
            catalog_organ = build_catalog_organ(
                store, mind, research_organ,
                embed_service=make_embedding_service(
                    store.config(),
                    ledger_getter=lambda: mind.ledger))
            catalog_ask = (catalog_organ.ask_catalog
                           if catalog_organ.enabled else None)
            result = mind.consolidate(
                float(cfg_floor) if cfg_floor is not None else None,
                float(cfg_stale) if cfg_stale is not None else None,
                catalog_ask=catalog_ask,
                reverify_days=research_cfg.get("canon_reverify_days"),
                reverify_max=research_cfg.get("canon_reverify_max"),
                reverify_backoff_days=research_cfg.get(
                    "canon_reverify_backoff_days"))
            print(f"Consolidation pass {result['pass']} complete "
                  f"(strength floor {result['strength_floor']}).")
            print(f"Canons reviewed: {result['canons_reviewed']} "
                  f"({result['canons_present']} present, "
                  f"{len(result['canons_missing'])} missing)")
            for h in result["canons_missing"]:
                print(f"  MISSING CANON [{h[:12]}] — reported, not removed; "
                      "canon removal is a human decision.")
            print(f"Rules retired: {len(result['rules_retired'])}"
                  + (f" ({', '.join(result['rules_retired'])})" if result["rules_retired"] else ""))
            print(f"Rules boosted: {len(result['rules_boosted'])}")
            for b in result["rules_boosted"]:
                print(f"  {b['rule']}: {b['firings']} firings, confidence {b['confidence']}")
            print(f"Fragments archived: {len(result['fragments_archived'])} "
                  "(archived, never deleted; re-ingesting revives)")
            if result["stale_canons"]:
                print(f"Stale canons: {len(result['stale_canons'])} "
                      f"(web-derived, >{result['staleness_days']:.0f} days without "
                      "re-corroboration; down-weighted, not removed)")
                for h in result["stale_canons"]:
                    print(f"  STALE CANON [{h[:12]}]")
            if result.get("reverify_attempted"):
                print(f"Canon re-verification: {result['reverify_attempted']} "
                      f"checked, {len(result['reverified'])} re-verified, "
                      f"{len(result['reverify_conflicts'])} contradicted "
                      f"(flagged contested), "
                      f"{len(result['reverify_unresolved'])} unresolved "
                      "(backed off)")
                for h in result["reverify_conflicts"]:
                    print(f"  REVERIFY CONFLICT [{h[:12]}] — flagged "
                          "contested; `mynd ratify` reaffirms if the "
                          "canon still stands.")
            elif result.get("reverify_skipped") == "catalog_unavailable":
                print("Canon re-verification: skipped (catalog "
                      "disabled; enable catalog.enabled to re-check "
                      "aging canons in sleep).")
            return 0
        if args.command == "swarm":
            cfg = store.config()
            try:
                if args.swarm_command == "export":
                    bundle = swarm_mod.export_bundle(mind, store.home, args.file)
                    print(f"Swarm bundle written to {args.file}")
                    print(f"Instance: {bundle['instance_id']}")
                    print(f"Canons: {len(bundle['canons'])}  "
                          f"Bundle hash: {bundle['bundle_hash'][:16]}...")
                    return 0
                if args.swarm_command == "import":
                    session = MyndSession(store, mind)
                    result = session.swarm_import(args.file)
                    counts = result["counts"]
                    print(f"Imported swarm bundle from peer "
                          f"{result['peer_instance_id']}: "
                          f"{counts['eligible']} eligible "
                          f"({counts['promoted']} promoted, "
                          f"{counts['merged']} merged), "
                          f"{counts['contested']} contested, "
                          f"{counts['rejected']} rejected.")
                    for decision in result["decisions"]:
                        delta_txt = ("n/a" if decision["delta"] is None
                                     else f"{decision['delta']:.3f}")
                        print(f"  [{decision['canon_hash'][:12]}] "
                              f"{decision['outcome']} "
                              f"(Δ {delta_txt}, {decision['basis']})")
                    return 0
                status = swarm_mod.swarm_status(store.home, mind, cfg)
                if getattr(args, "json", False):
                    print(json.dumps(status, indent=2, default=str))
                    return 0
                print(f"Instance: {status['instance_id']}")
                print(f"Peers: {status['peer_count']} of swarm_cap "
                      f"{status['swarm_cap']}")
                for peer in status["peers"]:
                    print(f"  {peer['instance_id']} "
                          f"(accepted {peer.get('accepted_at', '?')})")
                print(f"Imports: {status['imports']}  "
                      f"Exports: {status['exports']}")
                if status["decision_outcomes"]:
                    outcomes = ", ".join(
                        f"{k}={v}" for k, v in
                        sorted(status["decision_outcomes"].items()))
                    print(f"Decisions: {outcomes}")
                print("Δ bands are uncalibrated (P6 not claimed); "
                      "they route peer knowledge into trust paths, "
                      "they do not certify it.")
                return 0
            except swarm_mod.SwarmError as exc:
                print(f"Refused: {exc}", file=sys.stderr)
                return 1
        if args.command == "lineage":
            cfg = store.config()
            try:
                if args.lineage_command == "export":
                    bundle = lineage_mod.export_bundle(mind, store.home, args.file, cfg)
                    print(f"Lineage bundle written to {args.file}")
                    print(f"Instance: {bundle['instance_id']}")
                    print(f"Canons: {len(bundle['canons'])}  "
                          f"Bundle hash: {bundle['bundle_hash'][:16]}...")
                    return 0
                if args.lineage_command == "import":
                    result = lineage_mod.import_bundle(
                        mind, store.home, args.file, force=args.force)
                    print(f"Inherited {len(result['imported_canons'])} canon(s) "
                          f"from parent {result['parent_instance_id']}.")
                    return 0
                if args.lineage_command == "spawn":
                    result = lineage_mod.spawn_child(
                        mind, store.home, args.new_home, cfg)
                    print(f"Spawned child {result['child_instance_id']} "
                          f"at {result['child_home']} "
                          f"({result['canons_inherited']} canon(s) inherited).")
                    return 0
                info = lineage_mod.lineage_info(store.home, cfg, ledger=mind.ledger)
                print(f"Instance: {info['instance_id']}")
                print(f"Created: {info['created_at']}")
                parent = info["parent"]
                if parent:
                    print(f"Parent: {parent['instance_id']} "
                          f"(imported {parent['imported_at']}, "
                          f"{len(parent.get('canon_hashes', []))} canon(s))")
                else:
                    print("Parent: none (founding instance)")
                print(f"Children: {info['children_count']} of swarm_cap {info['swarm_cap']}")
                for child in info["children"]:
                    print(f"  {child['instance_id']} ({child['home_name']})")
                return 0
            except LineageError as exc:
                print(f"Refused: {exc}", file=sys.stderr)
                return 1
        if args.command == "method":
            return _cmd_method(args, mind)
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
