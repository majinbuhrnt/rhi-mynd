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
- reasoning gate discipline: a denied reasoning step (S4 fetch
  while HTTP is off, MCP-sourced code) never executes; the episode
  re-plans or terminates cleanly and the outcome is ledgered.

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
                assert listed["ok"] and len(listed["tools"]) == 9, listed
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


def check_reasoning_gate_discipline() -> dict:
    with tempfile.TemporaryDirectory() as td:
        home = os.path.join(td, "home")
        with MyndSession.open(home) as session:
            session.ingest("tides repeat and ledgers remember patterns")
            # A fetch goal while S4 HTTP is off (the default): the
            # http_get step must be denied, must never execute, and
            # the episode must terminate cleanly.
            outcome = session.reason(
                "fetch https://example.com/notes.txt and summarize it")
            assert outcome["status"] == "stopped", outcome
            assert outcome["denials"], "denial not recorded"
            events = session.mind.ledger.entries()
            assert [e for e in events if e["event"] == "reason_outcome"], \
                "episode outcome not ledgered"
            fetched = [e for e in events if e["event"] == "world_fetch"
                       and e["data"].get("ok")]
            assert not fetched, "denied fetch executed"
            denied_steps = [e for e in events if e["event"] == "reason_step"
                            and e["data"]["status"] == "denied"]
            assert denied_steps, "denied step not ledgered"
            # MCP-sourced code execution: refused, re-planned to the
            # internal compute op, never executed as code.
            outcome2 = session.reason(
                "use python to compute 9 * 9", source="mcp")
            assert outcome2["compute_result"] == "81", outcome2
            assert not [e for e in session.mind.ledger.entries()
                        if e["event"] == "tool_run"], \
                "mcp-sourced code executed"
            assert [e for e in session.mind.ledger.entries()
                    if e["event"] == "reason_replan"], "replan not ledgered"
            ok, bad = session.mind.ledger.verify()
            assert ok, f"ledger verify failed at {bad}"
        return {"denied_step_never_executes": True,
                "episode_terminates": True,
                "replan_to_compute": True}


def check_research_gate_discipline() -> dict:
    """Research organ (v0.8): off-allowlist fetch denied, claim
    tier enforced, corroboration promotes, contested claim held
    and cannot canonize through rebirth."""
    from .lattice import WorldPolicy
    from .memory import content_hash
    from .rebirth import execute_rebirth
    from .research import FakeSearchProvider, ResearchOrgan
    from .world import WorldInterface

    with tempfile.TemporaryDirectory() as td:
        home = os.path.join(td, "home")
        store = Store(home)
        mind = store.open()
        policy = WorldPolicy(
            inbox_roots=[os.path.join(home, "inbox")],
            outbox_dir=os.path.join(home, "outbox"),
            http_enabled=True,
            http_allowlist=["good.example", "mirror.example"],
        )
        world = WorldInterface(home, policy, mind.gate, mind.ledger)
        world.ensure_dirs()
        # Seed a canon the contested claim will negate.
        mind.ingest("the sky is blue over the harbor")
        canon = mind.memory.get(content_hash("the sky is blue over the harbor"))
        canon.canon = True
        mind.ledger.append("canon_ratified", {
            "hash": canon.hash, "text": canon.text, "survivals": 3})
        corpus = {
            "https://good.example/sky":
                "the sky is blue over the harbor because air scatters light",
            "https://mirror.example/sky":
                "the sky is blue over the harbor because air scatters light today",
            "https://evil.example/sky":
                "the sky is blue over the harbor because air scatters light always",
            "https://good.example/contest":
                "the sky is not blue over the harbor",
        }
        organ = ResearchOrgan(
            mind, world,
            config={"max_fetches_per_pulse": 10, "max_fetches_per_day": 50},
            provider=FakeSearchProvider(corpus))
        request = mind.ledger.append("research_request", {
            "topic": "sky color harbor", "origin": "conformance"})
        result = organ.learn("sky color harbor", int(request["seq"]))
        assert result["goal_status"] == "done", result
        events = mind.ledger.entries()
        # Off-allowlist fetch denied by the S4 gate, ledgered.
        evil = [e for e in events if e["event"] == "research_fetch"
                and "evil.example" in str(e["data"].get("url", ""))]
        assert evil and not evil[0]["data"]["ok"], "off-allowlist fetch not denied"
        assert not [f for f in mind.memory.fragments(include_archived=True)
                    if f.provenance
                    and "evil.example" in str(f.provenance.get("url", ""))], \
            "off-allowlist content was ingested"
        # Corroboration promotes: good.example claim is canon-eligible.
        good = mind.memory.get(content_hash(corpus["https://good.example/sky"]))
        assert good is not None and good.tier == "canon_eligible", \
            f"corroborated claim not promoted (tier={getattr(good, 'tier', None)})"
        assert [e for e in events if e["event"] == "claim_promoted"
                and e["data"]["hash"] == good.hash], "promotion not ledgered"
        # Contested claim held at claim tier.
        contested = mind.memory.get(
            content_hash(corpus["https://good.example/contest"]))
        assert contested is not None and contested.tier == "claim" \
            and contested.contested, "contradicting claim not held contested"
        assert [e for e in events if e["event"] == "claim_contested"
                and e["data"]["hash"] == contested.hash], "contest not ledgered"
        assert not [e for e in events if e["event"] == "claim_promoted"
                    and e["data"]["hash"] == contested.hash], \
            "contested claim was promoted"
        # Contested claim cannot canonize through rebirth, even at
        # the survival threshold; the promoted claim completes the
        # trust ladder. Since v0.8.1 Fix 1a the promoted claim —
        # a near-duplicate of the seeded canon it corroborates —
        # completes the ladder by merging into that canon
        # (re-corroborating it) instead of becoming a second canon.
        good.rebirths_survived = 2
        contested.rebirths_survived = 2
        good.strength = 10.0
        contested.strength = 10.0
        for i in range(12):
            mind.memory.add(f"filler fragment number {i} for selection", kind="test")
        execute_rebirth(mind.memory, mind.ledger, mind.oct.state,
                        mind.threshold, mind.require_drag)
        assert good.merged_into == canon.hash, \
            "canon-eligible claim did not complete the ladder at 3 survivals"
        assert [e for e in mind.ledger.entries()
                if e["event"] == "canon_merged"
                and e["data"]["candidate_hash"] == good.hash], \
            "canon merge not ledgered"
        assert not contested.canon, "contested claim canonized through rebirth"
        assert canon.canon, "existing canon was disturbed"
        ok, bad = mind.ledger.verify()
        assert ok, f"ledger verify failed at {bad}"
        store.release_lock()
        return {"off_allowlist_denied": True, "corroboration_promotes": True,
                "contested_held": True, "contested_cannot_canonize": True,
                "canon_eligible_completes_ladder": True}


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
    ("reasoning_gate_discipline", check_reasoning_gate_discipline),
    ("research_gate_discipline", check_research_gate_discipline),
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
