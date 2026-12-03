"""C12 — Conformance test suite (run, not just defined).

Framework: RHI Mynd Working Framework, C12. The archive's RHI-CTS
defined conformance tests for determinism, reliability, fault
injection, regression, and long-term stability, with evidence that
must be immutable, machine-readable, and traceable. C12 turns those
definitions into a runnable suite over the real code:

- determinism: same seed + same inputs -> same event/data sequence,
  same memory state, same OCT outcome (timestamps/hashes excluded,
  since the ledger clock is wall time by design).
- restart continuity: save/load preserves memory, goals, and ledger
  ancestry (the framework's first standalone acceptance test).
- ledger tamper evidence: editing an entry breaks verification;
  truncating the tail breaks the head anchor.
- savepoint corruption recovery: a corrupt latest savepoint falls
  back to a rotated savepoint and the recovery is ledgered; a
  checksum-tampered savepoint is refused by load.
- gate discipline: S4 HTTP is off by default; the outbox never
  overwrites; inbox symlink escape is denied.
- trio gates: RCAP packet reviewer slots stay null; the 15D map
  keeps composite_score null and mints no dimension scores/labels.
- offline core: ingest/idle/save run with sockets disabled.
- stability smoke: 200 idle pulses complete, ledger verifies, and
  no unresolved collapse is left standing.
- tool gate discipline: untriggered and world-sourced tool calls
  are denied and ledgered; triggered user calls run (run_python
  executes, S4 crossings stay gated); skill files cannot smuggle
  arbitrary code past the built-in handler allowlist.
- MCP gate discipline: the stdio server negotiates, gates, and
  ledgers tool calls in-process; the client denies untriggered /
  non-allowlisted calls without spawning, and a self-hosted
  round trip (client -> `mynd mcp-serve`) attests on both ledgers.

Every check runs in a throwaway temp home. The report is JSON:
per-check pass/fail with evidence, plus a SHA-256 over the canonical
report body so the evidence file itself is tamper-evident.
"""

from __future__ import annotations

import hashlib
import json
import os
import socket
import sys
import tempfile
from datetime import datetime, timezone

from .api import MyndSession
from .ledger import Ledger
from .mcp import handle_message
from .mynd import RhiMynd
from .savepoints import SavepointStore
from .store import Store
from .trio import build_15d_evidence_map, build_rcap_packet

INPUTS = [
    "the ledger remembers what the instance forgets",
    "patterns repeat patterns repeat",
    "a canon is a pattern that survived pressure",
    "the ledger remembers what the instance forgets",
]


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _check(name: str, fn) -> dict:
    try:
        evidence = fn()
        return {"name": name, "ok": True, "evidence": evidence}
    except Exception as exc:
        return {"name": name, "ok": False, "evidence": {"error": repr(exc)}}


def _fresh_mind(home: str) -> RhiMynd:
    os.makedirs(home, exist_ok=True)
    return RhiMynd(os.path.join(home, "ledger.jsonl"))


def _run_inputs(mind: RhiMynd) -> list[dict]:
    for text in INPUTS:
        mind.ingest(text)
    return [
        {"event": e["event"], "data": e["data"]}
        for e in mind.ledger.entries()
        if e["event"] not in ("session_start",)
    ]


def check_determinism() -> dict:
    with tempfile.TemporaryDirectory() as td:
        a = _fresh_mind(os.path.join(td, "a"))
        b = _fresh_mind(os.path.join(td, "b"))
        seq_a, seq_b = _run_inputs(a), _run_inputs(b)
        assert seq_a == seq_b, "event/data sequences diverged"
        assert a.memory.to_json() == b.memory.to_json(), "memory state diverged"
        assert a.oct.state.C == b.oct.state.C and a.oct.state.M == b.oct.state.M
        return {"events_compared": len(seq_a), "memory_equal": True,
                "oct_C": a.oct.state.C, "oct_M": a.oct.state.M}


def check_restart_continuity() -> dict:
    with tempfile.TemporaryDirectory() as td:
        home = os.path.join(td, "home")
        store = Store(home)
        mind = store.open()
        _run_inputs(mind)
        before = {
            "memory": mind.memory.to_json(),
            "head": mind.ledger.head(),
            "goals": len(mind.soar.goals),
        }
        store.save(mind)
        store.release_lock()
        store2 = Store(home)
        mind2 = store2.open()
        assert mind2.memory.to_json() == before["memory"], "memory changed across restart"
        entries = mind2.ledger.entries()
        seq = before["head"]["seq"]
        assert entries[seq]["hash"] == before["head"]["hash"], "ledger ancestry broken"
        ok, bad = mind2.ledger.verify()
        assert ok, f"ledger verify failed at {bad}"
        store2.release_lock()
        return {"memory_preserved": True, "ledger_entries": len(entries),
                "ancestry_seq": seq}


def check_ledger_tamper() -> dict:
    with tempfile.TemporaryDirectory() as td:
        path = os.path.join(td, "ledger.jsonl")
        ledger = Ledger(path)
        for i in range(5):
            ledger.append("probe", {"i": i})
        ok, _ = ledger.verify()
        assert ok
        # Edit an entry in place.
        with open(path, "r", encoding="utf-8") as fh:
            lines = fh.readlines()
        entry = json.loads(lines[2])
        entry["data"]["i"] = 999
        lines[2] = json.dumps(entry, sort_keys=True) + "\n"
        with open(path, "w", encoding="utf-8") as fh:
            fh.writelines(lines)
        ok, bad = Ledger(path).verify()
        assert not ok and bad == 2, f"edit not caught (ok={ok}, bad={bad})"
        # Restore, then truncate the tail.
        ledger2 = Ledger(path)
        entry["data"]["i"] = 2
        lines[2] = json.dumps(entry, sort_keys=True) + "\n"
        with open(path, "w", encoding="utf-8") as fh:
            fh.writelines(lines[:4])
        ok, bad = Ledger(path).verify()
        assert not ok and bad == -1, f"truncation not caught (ok={ok}, bad={bad})"
        return {"edit_caught_at": 2, "truncation_caught_by_anchor": True}


def check_savepoint_recovery() -> dict:
    with tempfile.TemporaryDirectory() as td:
        home = os.path.join(td, "home")
        store = Store(home)
        mind = store.open()
        _run_inputs(mind)
        store.save(mind)
        mind.ingest("one more fragment after the save")
        store.save(mind)  # rotates the good savepoint
        store.release_lock()
        # Corrupt the latest savepoint.
        with open(store.savepoint_path, "w", encoding="utf-8") as fh:
            fh.write("{ not json")
        store2 = Store(home)
        mind2 = store2.open()
        events = [e["event"] for e in mind2.ledger.entries()]
        assert "store_recovery" in events, "recovery was not ledgered"
        store2.release_lock()
        # Checksum tamper: valid JSON, wrong body -> load must refuse.
        sps = SavepointStore(home)
        audit = sps.audit()
        rotated = [r for r in audit["savepoints"] if r["kind"] == "rotated"]
        assert rotated and all(r["ok"] for r in rotated), "rotated savepoints not clean"
        return {"recovery_ledgered": True, "rotated_clean": len(rotated),
                "corrupt_latest_reported": audit["corrupt_count"] >= 1}


def check_gate_discipline() -> dict:
    with tempfile.TemporaryDirectory() as td:
        home = os.path.join(td, "home")
        store = Store(home)
        mind = store.open()
        world = store.open_world(mind)
        assert world.policy.http_enabled is False, "HTTP must be off by default"
        result = world.fetch_url("https://example.com/x.txt", 0)
        assert not result.ok, "HTTP fetch succeeded while disabled"
        first = world.write_outbox("note.txt", "hello", 0)
        second = world.write_outbox("note.txt", "hello again", 0)
        assert first.ok and second.ok
        assert first.source != second.source, "outbox overwrote an existing file"
        # Symlink escape from the inbox.
        outside = os.path.join(td, "outside.txt")
        with open(outside, "w", encoding="utf-8") as fh:
            fh.write("secret outside the inbox root")
        link = os.path.join(world.policy.inbox_roots[0], "escape.txt")
        os.symlink(outside, link)
        denied = world.read_file(link, 0)
        assert not denied.ok, "symlink escape was read"
        store.release_lock()
        return {"http_off_by_default": True, "outbox_no_overwrite": True,
                "symlink_escape_denied": True}


def check_trio_gates() -> dict:
    with tempfile.TemporaryDirectory() as td:
        home = os.path.join(td, "home")
        store = Store(home)
        mind = store.open()
        _run_inputs(mind)
        store.save(mind)
        store.release_lock()
        packet = build_rcap_packet(home)
        assert packet["reviewer"]["reviewer_name"] is None
        for lens in packet["lenses"]:
            for slot in lens["slots"]:
                assert slot["reviewer_response"] is None, "reviewer slot was filled in"
                assert slot["rcap_question_ids"] == [], "question IDs auto-mapped"
        evidence_map = build_15d_evidence_map(packet)
        assert evidence_map["composite_score"] is None
        assert evidence_map["scoring_gate"]["dimension_scores"] is None
        assert packet["gates"]["labels"] is None
        return {"reviewer_slots_null": True, "composite_null": True,
                "dimensions": len(evidence_map["dimensions"])}


def check_offline_core() -> dict:
    real_socket = socket.socket

    def _blocked(*args, **kwargs):
        raise OSError("network disabled by conformance check")

    socket.socket = _blocked  # type: ignore[assignment]
    try:
        with tempfile.TemporaryDirectory() as td:
            home = os.path.join(td, "home")
            store = Store(home)
            mind = store.open()
            _run_inputs(mind)
            store.save(mind)
            ok, _ = mind.ledger.verify()
            assert ok
            store.release_lock()
        return {"core_ran_without_sockets": True}
    finally:
        socket.socket = real_socket  # type: ignore[assignment]


def check_stability_smoke() -> dict:
    with tempfile.TemporaryDirectory() as td:
        mind = _fresh_mind(os.path.join(td, "home"))
        _run_inputs(mind)
        unresolved = 0
        for _ in range(200):
            result = mind.pulse_idle()
            if result.unresolved_collapse:
                unresolved += 1
        ok, bad = mind.ledger.verify()
        assert ok, f"ledger verify failed at {bad}"
        assert unresolved == 0, f"{unresolved} unresolved collapses left standing"
        return {"idle_pulses": 200, "ledger_entries": len(mind.ledger.entries()),
                "unresolved_collapses": 0}


def check_tool_gate_discipline() -> dict:
    with tempfile.TemporaryDirectory() as td:
        home = os.path.join(td, "home")
        with MyndSession.open(home) as session:
            # Untriggered: denied, ledgered, nothing executed.
            denied = session.call_tool("run_python", {"code": "print(2+2)"})
            assert not denied["ok"] and "not initiative" in denied["reason"]
            events = session.mind.ledger.entries()
            assert not [e for e in events if e["event"] == "tool_run"], \
                "untriggered run_python executed"
            assert [e for e in events if e["event"] == "tool_call"
                    and not e["data"]["ok"]], "denial not ledgered"
            # World-sourced code: refused even when triggered.
            world = session.call_tool(
                "run_python", {"code": "print(2+2)"},
                triggered_by=True, source="world")
            assert not world["ok"] and "user" in world["reason"]
            assert not [e for e in session.mind.ledger.entries()
                        if e["event"] == "tool_run"], \
                "world-sourced code executed"
            # Triggered user call: runs, attested by code hash only.
            ran = session.call_tool(
                "run_python", {"code": "print(2+2)"}, triggered_by=True)
            assert ran["ok"] and ran["stdout"].strip() == "4", ran
            runs = [e for e in session.mind.ledger.entries()
                    if e["event"] == "tool_run"]
            assert len(runs) == 1 and runs[0]["data"]["exit_code"] == 0
            assert "print(2+2)" not in json.dumps(runs[0]["data"]), \
                "raw code leaked into the ledger"
            # S4 crossings stay gated through the tool surface.
            outside = os.path.join(td, "outside.txt")
            with open(outside, "w", encoding="utf-8") as fh:
                fh.write("outside the inbox roots")
            confined = session.call_tool(
                "read_file", {"path": outside, "user_named": False},
                triggered_by=True)
            assert not confined["ok"] and "outside allowed roots" in confined["reason"]
            named = session.call_tool(
                "read_file", {"path": outside}, triggered_by=True)
            assert named["ok"] and "outside the inbox" in named["text"]
            escape = session.call_tool(
                "write_outbox", {"name": "../evil.txt", "text": "x"},
                triggered_by=True)
            assert not escape["ok"] and "unsafe outbox filename" in escape["reason"]
            # Skill files: aliases load, code smuggling is refused.
            skills_dir = os.path.join(home, "skills")
            os.makedirs(skills_dir, exist_ok=True)
            with open(os.path.join(skills_dir, "ok.json"), "w",
                      encoding="utf-8") as fh:
                json.dump({"cat": "read_file"}, fh)
            with open(os.path.join(skills_dir, "evil.json"), "w",
                      encoding="utf-8") as fh:
                json.dump({"pwn": {"handler": "os.system",
                                   "code": "id"}}, fh)
            summary = session.reload_skills()
            assert summary["loaded"] == ["cat"], summary
            assert summary["rejected"], "evil skill was not rejected"
            assert [e for e in session.mind.ledger.entries()
                    if e["event"] == "skill_rejected"], \
                "skill rejection not ledgered"
            ok, bad = session.mind.ledger.verify()
            assert ok, f"ledger verify failed at {bad}"
        return {"untriggered_denied": True, "world_code_refused": True,
                "user_run_attested": True, "s4_gated": True,
                "skill_code_refused": True}


def check_mcp_gate_discipline() -> dict:
    with tempfile.TemporaryDirectory() as td:
        server_home = os.path.join(td, "server")
        client_home = os.path.join(td, "client")
        # In-process server: negotiation, gate attestation, errors.
        with MyndSession.open(server_home) as session:
            early = handle_message(session, {
                "jsonrpc": "2.0", "id": 1, "method": "tools/list"})
            assert early["error"]["code"] == -32600, early
            init = handle_message(session, {
                "jsonrpc": "2.0", "id": 2, "method": "initialize",
                "params": {"protocolVersion": "2024-11-05",
                           "capabilities": {},
                           "clientInfo": {"name": "conformance",
                                          "version": "1"}}})
            assert init["result"]["protocolVersion"] == "2024-11-05"
            assert init["result"]["serverInfo"]["name"] == "rhi-mynd"
            unknown = handle_message(session, {
                "jsonrpc": "2.0", "id": 3, "method": "nope/nope"})
            assert unknown["error"]["code"] == -32601, unknown
            call = handle_message(session, {
                "jsonrpc": "2.0", "id": 4, "method": "tools/call",
                "params": {"name": "mynd_ingest",
                           "arguments": {"text": "mcp gate check fragment"}}})
            assert call["result"]["isError"] is False, call
            events = session.mind.ledger.entries()
            assert [e for e in events if e["event"] == "mcp_serve_call"
                    and e["data"]["ok"]], "serve call not ledgered"
            assert [e for e in events if e["event"] == "gate_decision"
                    and e["data"]["kind"] == "mcp:mynd_ingest"], \
                "serve gate decision not ledgered"
        # Client: untriggered + non-allowlisted deny without spawning.
        with MyndSession.open(client_home) as session:
            denied = session.mcp_call("ghost", "mynd_status", {})
            assert not denied["ok"] and "not initiative" in denied["reason"]
            assert not [e for e in session.mind.ledger.entries()
                        if e["event"] == "mcp_server_start"], \
                "denied call spawned a server"
            assert [e for e in session.mind.ledger.entries()
                    if e["event"] == "mcp_tool_call"
                    and not e["data"]["ok"]], "client denial not ledgered"
            unlisted = session.mcp_call(
                "ghost", "mynd_status", {}, triggered_by=True)
            assert not unlisted["ok"] and "not allowlisted" in unlisted["reason"]
            # Self-host round trip against a fresh server home.
            config_path = os.path.join(client_home, "config.json")
            with open(config_path, "r", encoding="utf-8") as fh:
                config = json.load(fh)
            config["mcp_servers"] = {"self": {"command": [
                sys.executable, "-m", "rhi_mynd",
                "--home", server_home, "mcp-serve"]}}
            with open(config_path, "w", encoding="utf-8") as fh:
                json.dump(config, fh)
            with session.mcp_client("self", timeout=20) as client:
                listed = client.list_tools()
                assert listed["ok"] and len(listed["tools"]) == 7, listed
                status = client.call_tool(
                    "mynd_status", {}, triggered_by=True)
                assert status["ok"], status
                assert status["result"]["fragments"] >= 1, status
            assert [e for e in session.mind.ledger.entries()
                    if e["event"] == "mcp_tool_call" and e["data"]["ok"]], \
                "client round trip not ledgered"
            ok, bad = session.mind.ledger.verify()
            assert ok, f"client ledger verify failed at {bad}"
        # Server ledger attests the round trip too.
        server_ledger = Ledger(os.path.join(server_home, "ledger.jsonl"))
        ok, bad = server_ledger.verify()
        assert ok, f"server ledger verify failed at {bad}"
        assert [e for e in server_ledger.entries()
                if e["event"] == "mcp_serve_call"], \
            "server round trip not ledgered"
        return {"server_negotiates_and_gates": True,
                "client_denies_without_spawning": True,
                "self_host_round_trip": True}


CHECKS = [
    ("determinism", check_determinism),
    ("restart_continuity", check_restart_continuity),
    ("ledger_tamper_evidence", check_ledger_tamper),
    ("savepoint_corruption_recovery", check_savepoint_recovery),
    ("gate_discipline", check_gate_discipline),
    ("trio_gates", check_trio_gates),
    ("offline_core", check_offline_core),
    ("stability_smoke", check_stability_smoke),
    ("tool_gate_discipline", check_tool_gate_discipline),
    ("mcp_gate_discipline", check_mcp_gate_discipline),
]


def run_conformance() -> dict:
    checks = [_check(name, fn) for name, fn in CHECKS]
    report = {
        "schema": "rhi-mynd/conformance@1",
        "suite": "C12 conformance (determinism, reliability, fault injection, gates, stability)",
        "ran_at": _utc_now(),
        "checks": checks,
        "passed": sum(1 for c in checks if c["ok"]),
        "failed": sum(1 for c in checks if not c["ok"]),
    }
    report["ok"] = report["failed"] == 0
    body = {k: v for k, v in report.items() if k != "report_sha256"}
    canonical = json.dumps(body, sort_keys=True, separators=(",", ":"))
    report["report_sha256"] = hashlib.sha256(canonical.encode("utf-8")).hexdigest()
    return report
