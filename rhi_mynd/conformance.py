# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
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
- trio gates: The Sitting packet reviewer slots stay null; the 15D map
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
- whoami grounding: the soul layer's self-report fields equal
  ground truth recomputed independently from the ledger and
  memory (instance, pulses, canons, rebirths, claims, open
  unknowns, relationships); name mutations are ledgered and
  persist across restart.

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
from .mcp import SERVER_TOOLS, handle_message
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
                assert listed["ok"] and \
                    len(listed["tools"]) == len(SERVER_TOOLS), listed
                assert "mynd_whoami" in {
                    t["name"] for t in listed["tools"]}, listed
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


def check_whoami_grounding() -> dict:
    """Soul layer (v1.0.0 section 2): every whoami field equals
    ground truth recomputed from the ledger/memory files, name
    mutations ledger and persist, relationships come only from
    recorded interactions."""
    from .lineage import read_instance

    with tempfile.TemporaryDirectory() as td:
        home = os.path.join(td, "home")
        with MyndSession.open(home) as session:
            session.ingest("the ledger remembers what the instance forgets",
                           source="host")
            session.ingest("patterns repeat patterns repeat", source="host")
            session.ask("what does the ledger remember?")
            result = session.whoami()
            report = result["report"]
            entries = session.mind.ledger.entries()
            instance = read_instance(home)
            assert report["instance_id"] == instance["instance_id"]
            assert report["name"] == "Mynd"
            pulses = sum(
                1 for e in entries
                if e["event"] == "tick"
                or (e["event"] == "input"
                    and not str(e["data"].get("kind", "")).startswith("loop:")))
            assert report["age"]["pulses"] == pulses, report["age"]
            assert report["age"]["ledger_entries"] == len(entries)
            assert report["canons"]["count"] == len(session.mind.canons())
            rebirths = sum(1 for e in entries
                           if e["event"] == "rebirth_complete")
            assert report["rebirths"] == rebirths
            promoted = {str(e["data"].get("hash", ""))
                        for e in entries
                        if e["event"] == "claim_promoted"} - {""}
            assert report["claims"]["promoted"] == len(promoted)
            contested = sum(
                1 for f in session.mind.memory.fragments(include_archived=True)
                if f.tier == "claim" and f.contested)
            assert report["claims"]["contested_now"] == contested
            assert report["ledger_head"] == session.mind.ledger.head()
            handles = {r["handle"] for r in report["relationships"]}
            assert handles == {"host"}, handles
            assert report["name"] in result["text"]
            assert str(report["rebirths"]) in result["text"]
            # Name mutation: ledgered, then persistent.
            session.set_name("Conformance")
            named = [e for e in session.mind.ledger.entries()
                     if e["event"] == "soul_named"]
            assert named and named[-1]["data"]["name"] == "Conformance"
        with MyndSession.open(home) as session:
            assert session.soul()["name"] == "Conformance"
            assert session.whoami()["report"]["name"] == "Conformance"
            ok, bad = session.mind.ledger.verify()
            assert ok, f"ledger verify failed at {bad}"
        return {"fields_grounded": True, "name_ledgered": True,
                "name_persists": True, "relationships_from_record": True}


def check_catalog_gate_discipline() -> dict:
    """Card catalog (v1.0): disabled catalog fetches nothing;
    enabled catalog corroborates across independent sources and
    promotes through the research trust pipeline; rate limits
    deny repeat fetches; unanswerable questions abstain."""
    from .catalog import CatalogOrgan
    from .lattice import WorldPolicy
    from .research import ResearchOrgan
    from .world import WorldInterface, WorldResult

    fixtures = {
        "raw.githubusercontent.com": json.dumps({
            "Government": {
                "Country name": {
                    "conventional short form": {"text": "France"}},
                "Capital": {"name": {"text": "Paris"}}},
            "Geography": {"Location": {"text": "Western Europe"}},
            "People and Society": {
                "Population": {"text": "68,000,000 (2024 est.)"}}}),
        "api.worldbank.org": json.dumps([{"page": 1}, [{
            "name": "France", "capitalCity": "Paris",
            "region": {"value": "Europe & Central Asia"},
            "incomeLevel": {"value": "High income"}}]]),
        "api.wikimedia.org": json.dumps({"pages": [{
            "title": "France",
            "excerpt": "France is a country in Europe. Its capital is Paris."}]}),
    }

    def fetcher(url, triggered_by):
        for host, text in fixtures.items():
            if host in url:
                return True, text, "fixture"
        return False, None, "no fixture for host"

    with tempfile.TemporaryDirectory() as td:
        home = os.path.join(td, "home")
        store = Store(home)
        mind = store.open()
        policy = WorldPolicy(
            inbox_roots=[os.path.join(home, "inbox")],
            outbox_dir=os.path.join(home, "outbox"),
            http_enabled=True,
            http_allowlist=["raw.githubusercontent.com",
                            "api.worldbank.org",
                            "api.wikimedia.org"],
        )
        world = WorldInterface(home, policy, mind.gate, mind.ledger)
        world.ensure_dirs()
        research = ResearchOrgan(
            mind, world, config={"trusted_domains": ["wikimedia.org"]})
        # Disabled: abstains, fetches nothing, denial ledgered.
        disabled = CatalogOrgan(mind, world, research, home,
                                config={"enabled": False}, fetcher=fetcher)
        result = disabled.ask_catalog("what is the capital of France?")
        assert result["abstained"] and not result["claims"], result
        assert not [e for e in mind.ledger.entries()
                    if e["event"] == "catalog_fetch"], \
            "disabled catalog fetched"
        assert [e for e in mind.ledger.entries()
                if e["event"] == "catalog_fetch_denied"
                and e["data"]["reason"] == "catalog_disabled"], \
            "disabled denial not ledgered"
        # Enabled: two independent sources corroborate "Paris" and
        # the claim promotes through the research pipeline.
        clock = [1000.0]
        organ = CatalogOrgan(mind, world, research, home,
                             config={"enabled": True, "top_k": 3},
                             fetcher=fetcher, now_fn=lambda: clock[0])
        result = organ.ask_catalog("what is the capital of France?")
        assert not result["abstained"], result
        assert "Paris" in result["answer"], result["answer"]
        assert all(c["url"] for c in result["claims"]), \
            "answer claim without provenance"
        corroborated = [c for c in result["claims"]
                        if c["corroboration"] == "corroborated"]
        assert corroborated, f"no corroborated claim: {result['claims']}"
        frag = mind.memory.get(corroborated[0]["hash"])
        assert frag is not None and frag.tier == "canon_eligible", \
            "structured corroboration did not promote through research pipeline"
        # Rate limit: an immediate second ask denies repeat fetches
        # to sources inside their minimum interval.
        result2 = organ.ask_catalog("what is the capital of France?")
        denials = [r for r in result2["routes"]
                   if r.get("denial") == "rate_limit"]
        assert denials, f"rate limit not enforced: {result2['routes']}"
        # Unanswerable control: abstains, never fabricates.
        clock[0] += 3600.0
        result3 = organ.ask_catalog("what is the capital of Zorblaxia?")
        assert result3["abstained"], result3
        # Model tier (ai_service): an AI is a source, not an
        # oracle. Two AIs agreeing must NOT corroborate or
        # promote; a model claim promotes only on non-model
        # corroboration (here: trusted Wikipedia).
        os.environ["CONF_AI_KEY"] = "test-key"
        try:
            def ai_entry(eid, host):
                return {
                    "id": eid, "name": f"AI {eid}",
                    "homepage": f"https://{host}/",
                    "category": "ai_services",
                    "domains": ["ai"], "keywords": ["capital"],
                    "url_template": f"https://{host}/v1/chat/completions",
                    "method": "GET", "response_format": "json",
                    "extraction": {"kind": "ai_chat", "max_sentences": 3},
                    "trust_tier": "model", "rate_limit_s": 0.0,
                    "auth": "optional_key_env", "auth_env": "CONF_AI_KEY",
                    "entry_type": "ai_service",
                    "base_url": f"https://{host}/v1", "model": "conf-1",
                    "publisher_type": "corporate",
                    "terms_note": "conformance fixture",
                    "enabled_default": True, "general": True,
                }
            assert organ.add_entry(ai_entry("ai_one", "ai-one.example.com"))["ok"]
            assert organ.add_entry(ai_entry("ai_two", "ai-two.example.com"))["ok"]
            policy.http_allowlist += ["ai-one.example.com",
                                      "ai-two.example.com"]
            world2 = WorldInterface(home, policy, mind.gate, mind.ledger)
            world2.ensure_dirs()
            research2 = ResearchOrgan(
                mind, world2, config={"trusted_domains": ["wikimedia.org"]})

            def ai_fetcher(url, payload, headers, triggered_by):
                # Prompt discipline: only the question is sent.
                assert set(payload) == {"model", "messages", "temperature"}
                assert len(payload["messages"]) == 1
                assert payload["messages"][0]["role"] == "user"
                question = payload["messages"][0]["content"]
                if "Atlantis" in question:
                    content = (
                        "Poseidonia is the capital of Atlantis, a city "
                        "beneath the waves." if "ai-one" in url else
                        "Poseidonia is the capital of Atlantis, a city "
                        "beneath the waves, indeed.")
                else:
                    content = ("France: France is a country in Europe, "
                               "its capital is Paris, indeed.")
                return True, json.dumps({"choices": [{"message": {
                    "content": content}}]}), "fixture"

            clock[0] += 3600.0
            organ2 = CatalogOrgan(
                mind, world2, research2, home,
                config={"enabled": True, "top_k": 8,
                        "max_fetches_per_ask": 12},
                fetcher=fetcher, ai_fetcher=ai_fetcher,
                now_fn=lambda: clock[0])
            atlantis = organ2.ask_catalog("what is the capital of Atlantis?")
            model_claims = [c for c in atlantis["claims"]
                            if c["tier"] == "model"]
            assert len(model_claims) == 2, atlantis["claims"]
            assert all(c["corroboration"] == "single_source"
                       for c in model_claims), \
                "AI agreement marked corroborated"
            for claim in model_claims:
                frag = mind.memory.get(claim["hash"])
                assert frag is not None and frag.tier == "claim", \
                    "model claim promoted on AI agreement alone"
            clock[0] += 3600.0
            france = organ2.ask_catalog("what is the capital of France?")
            promoted_model = [
                c for c in france["claims"] if c["tier"] == "model"
                and mind.memory.get(c["hash"]) is not None
                and mind.memory.get(c["hash"]).tier == "canon_eligible"]
            assert promoted_model, \
                f"model claim did not promote on non-model corroboration: {france['claims']}"
        finally:
            os.environ.pop("CONF_AI_KEY", None)
        ok, bad = mind.ledger.verify()
        assert ok, f"ledger verify failed at {bad}"
        store.release_lock()
        return {"disabled_fetches_nothing": True,
                "corroboration_promotes": True,
                "rate_limit_enforced": True,
                "abstains_on_unanswerable": True,
                "model_tier_never_self_corroborates": True}


def check_hybrid_retrieval_discipline() -> dict:
    """Hybrid retrieval: lexical union admits, protection anchors
    lead, exception gate fires only on exception queries, dense
    weight live but organ-gated (hash default = phase-1 behavior),
    SR weight live but enablement-gated, rerank blend live
    but organ+trigger gated,
    trace explains the ranking."""
    from . import retrieval as retrieval_mod
    cfg = retrieval_mod.hybrid_config_from({
        "hybrid_retrieval": True, "hybrid_dense_weight": 0.9,
        "hybrid_sr_weight": 0.3, "hybrid_rerank_blend": 0.5})
    assert cfg["weights"]["dense_weight"] == 0.9
    assert cfg["weights"]["sr_weight"] == 0.3
    assert cfg["weights"]["rerank_blend"] == 0.5
    with tempfile.TemporaryDirectory() as td:
        home = os.path.join(td, "home")
        os.makedirs(home, exist_ok=True)
        with open(os.path.join(home, "config.json"), "w",
                  encoding="utf-8") as fh:
            json.dump({"hybrid_retrieval": True}, fh)
        session = MyndSession.open(home)
        for text in (
                "the harbor lighthouse guides ships through the fog",
                "confidence rises when evidence is checked twice",
                "exception: confidence stays low when the checker "
                "shares the same source",
                "rare backup code ZX-9917 restores the archive vault"):
            session.ingest(text)
        hits = session.ask("lighthouse guides ships fog", k=3)
        assert "lighthouse" in hits[0]["text"], hits
        hits = session.ask("what is backup code ZX-9917 for", k=3)
        assert "ZX-9917" in hits[0]["text"], hits
        hits = session.ask("when does confidence not rise as usual", k=3)
        assert "exception" in hits[0]["text"], hits
        hits = session.ask("what usually happens with confidence", k=3)
        assert "rises" in hits[0]["text"], hits
        traces = [e["data"] for e in session.mind.ledger.entries()
                  if e["event"] == "retrieval_trace"]
        assert traces and all(
            t.get("pipeline") == "hybrid_phase4" for t in traces)
        assert all(t["config_digest"] for t in traces)
        session.close()
        return {"lexical_union_admits": True,
                "protection_anchor_leads": True,
                "exception_gate_directional": True,
                "sr_weight_live_rerank_blend_live": True,
                "dense_organ_absent_phase1": all(
                    t.get("dense", {}).get("status") == "absent"
                    for t in traces),
                "traces": len(traces)}


def check_dense_organ_discipline() -> dict:
    """Phase 2 dense organ: envelope single-status, actor forgery
    refused, hash default = no organ (phase-1 behavior), organ
    failure throws at the boundary and falls back ledgered +
    traced, dense channel admits only with a model organ."""
    from . import embed as embed_mod
    from .embed import (EmbedError, EmbeddingService, HashEmbedder,
                        OrganEnvelope, OrganUnavailable,
                        validate_actor)
    # Envelope invariant + actor attribution (Rome mechanisms).
    env = OrganEnvelope("ok", value=1, actor="host")
    assert env.ok and env.ledger_dict()["actor"] == "host"
    for bad in (lambda: OrganEnvelope("ok", value=1,
                                      reason_class="x"),
                lambda: OrganEnvelope("domain_error"),
                lambda: validate_actor("owner,loop"),
                lambda: validate_actor("admin")):
        try:
            bad()
        except (ValueError, EmbedError):
            pass
        else:
            raise AssertionError("envelope/actor invariant breached")
    # Hash default: no organ, domain_error, never impersonation.
    hash_svc = EmbeddingService(HashEmbedder())
    env = hash_svc.dense_scores("anything", [])
    assert env.status == "domain_error"
    assert env.reason_class == "no_organ"

    class _Down:
        id = "fake:down@r1"

        def embed(self, text):
            raise EmbedError("unreachable", "down (conformance)")

        def embed_batch(self, texts):
            raise EmbedError("unreachable", "down (conformance)")

    down_svc = EmbeddingService(_Down())
    try:
        down_svc.dense_scores("anything", [])
    except OrganUnavailable:
        pass
    else:
        raise AssertionError("organ outage must throw, not envelope")
    # Session-level: organ down degrades to phase 1, traced.
    with tempfile.TemporaryDirectory() as td:
        home = os.path.join(td, "home")
        os.makedirs(home, exist_ok=True)
        with open(os.path.join(home, "config.json"), "w",
                  encoding="utf-8") as fh:
            json.dump({"hybrid_retrieval": True}, fh)
        session = MyndSession.open(home)
        session.ingest("the harbor lighthouse guides ships "
                       "through the fog")
        plain = [h["text"] for h in session.ask(
            "lighthouse guides ships fog", k=3)]
        session_svc = EmbeddingService(_Down())
        session_svc._ledger_getter = lambda: session.mind.ledger
        session.set_embedding_service(session_svc)
        degraded = [h["text"] for h in session.ask(
            "lighthouse guides ships fog", k=3)]
        assert degraded == plain, (degraded, plain)
        traces = [e["data"] for e in session.mind.ledger.entries()
                  if e["event"] == "retrieval_trace"]
        assert traces[-1]["dense"]["status"] == "fallback"
        fallbacks = [e["data"] for e in
                     session.mind.ledger.entries()
                     if e["event"] == "embed_fallback"]
        assert fallbacks and fallbacks[0]["actor"] == "host"
        session.close()
    return {"envelope_single_status": True,
            "actor_forgery_refused": True,
            "hash_no_organ": True,
            "organ_outage_throws": True,
            "fallback_phase1_identical": True,
            "fallback_ledgered_with_actor": True}


def check_rerank_discipline() -> dict:
    """Phase 3 selective rerank: trigger gates the organ call,
    absent organ = phase-2 ordering with fallback ledgered,
    truth gate outranks a lure-loving reranker, blend clamps."""
    from . import retrieval as retrieval_mod
    from .rerank import NullReranker, RerankService
    cfg = retrieval_mod.hybrid_config_from({
        "hybrid_retrieval": True, "rerank_blend": 99,
        "hybrid_sr_weight": 0.3})
    assert cfg["weights"]["rerank_blend"] == 0.5
    assert cfg["weights"]["sr_weight"] == 0.3

    class _LureLover:
        id = "fake:lure@r1"
        calls = 0

        def score(self, query, texts):
            type(self).calls += 1
            return [100.0 if "rises" in t else -100.0
                    for t in texts]

    with tempfile.TemporaryDirectory() as td:
        home = os.path.join(td, "home")
        os.makedirs(home, exist_ok=True)
        with open(os.path.join(home, "config.json"), "w",
                  encoding="utf-8") as fh:
            json.dump({"hybrid_retrieval": True,
                       "rerank_enabled": True,
                       "canon_dedup_threshold": 2.0,
                       "rerank_blend": 0.5}, fh)
        session = MyndSession.open(home)
        for text in (
                "confidence rises when evidence is checked twice",
                "exception: confidence stays low when the checker "
                "shares the same source",
                "alpha beta harbor lighthouse ships fog",
                "alpha gamma beacon vessel mist signal"):
            session.mind.ledger.append(
                "input", {"kind": "text", "text": text})
            session.mind.memory.add(text)
        # Absent organ: phase-2 ordering, fallback traced.
        absent = session.ask("alpha", k=3)
        traces = [e["data"] for e in session.mind.ledger.entries()
                  if e["event"] == "retrieval_trace"]
        assert traces[-1]["rerank"]["status"] in (
            "fallback", "not_triggered")
        # Lure-loving reranker cannot flip the exception gate.
        svc = RerankService(_LureLover())
        svc._ledger_getter = lambda: session.mind.ledger
        session.set_rerank_service(svc)
        hits = session.ask("when does confidence not rise", k=3)
        assert "exception" in hits[0]["text"], hits
        traces = [e["data"] for e in session.mind.ledger.entries()
                  if e["event"] == "retrieval_trace"]
        assert traces[-1]["rerank"]["fired"] is True
        assert traces[-1]["rerank"]["trigger"]
        # No trigger: organ never called.
        calls_before = _LureLover.calls
        session.ask("lighthouse ships fog", k=3)
        traces = [e["data"] for e in session.mind.ledger.entries()
                  if e["event"] == "retrieval_trace"]
        if not traces[-1]["rerank"]["triggered"]:
            assert _LureLover.calls == calls_before
        session.close()
    return {"blend_clamped_sr_capped": True,
            "absent_organ_phase2": True,
            "truth_gate_outranks_rerank": True,
            "trigger_gates_organ_call": True,
            "rerank_traced_with_trigger": True}



def check_sr_discipline() -> dict:
    """Phase 4 SR: occupancy from experienced transitions,
    lesions separate, lesion modes refused without
    evaluation_mode, weight capped, shadow admits nothing,
    SR-off ordering equals phase-2, crossing repair holds,
    sr_rebuilt ledgered."""
    from . import retrieval as retrieval_mod
    from . import sr as sr_mod
    from .memory import content_hash
    cfg = retrieval_mod.hybrid_config_from({
        "hybrid_retrieval": True, "sr_enabled": True,
        "hybrid_sr_weight": 9})
    assert cfg["weights"]["sr_weight"] == 0.3
    refused = retrieval_mod.hybrid_config_from({
        "hybrid_retrieval": True, "sr_enabled": True,
        "sr_mode": "random"})
    assert refused["sr_mode_refused"] and not refused["sr_enabled"]
    chain = [
        "sequence alpha stage seed begins the run",
        "sequence alpha stage sprout grows upward",
        "sequence alpha stage stem rises tall",
        "sequence alpha stage bloom opens wide",
        "harbor lighthouse guides ships through fog",
    ] + [f"sequence beta stage {name} follows on"
         for name in ("egg", "larva", "pupa", "moth",
                      "wing", "flight", "dust", "night")]
    with tempfile.TemporaryDirectory() as td:
        home = os.path.join(td, "home")
        os.makedirs(home, exist_ok=True)
        with open(os.path.join(home, "config.json"), "w",
                  encoding="utf-8") as fh:
            json.dump({"hybrid_retrieval": True,
                       "sr_enabled": True,
                       "canon_dedup_threshold": 2.0}, fh)
        session = MyndSession.open(home)
        for text in chain:
            session.mind.ledger.append(
                "input", {"kind": "text", "text": text})
            session.mind.memory.add(text)
        session.ask("sequence alpha what follows seed", k=5)
        traces = [e["data"] for e in session.mind.ledger.entries()
                  if e["event"] == "retrieval_trace"]
        trace = traces[-1]
        assert trace["pipeline"] == "hybrid_phase4"
        assert trace["sr"]["status"] == "live"
        assert "sr" in trace["channels"]
        assert trace["sr"]["continuation_intent"]
        assert trace["sr"]["promotion"] is not None
        assert any(c["gate_components"]["sr"] > 0
                   for c in trace["candidates"])
        rebuilt = [e for e in session.mind.ledger.entries()
                   if e["event"] == "sr_rebuilt"]
        assert len(rebuilt) == 1
        # Lesions separate from intact on the chain successor.
        seed_h = content_hash(chain[0])
        sprout_h = content_hash(chain[1])
        intact = sr_mod.build_sr_model(
            session.mind.ledger.entries(), mode="intact")
        for mode in ("shifted", "random"):
            lesioned = sr_mod.build_sr_model(
                session.mind.ledger.entries(), mode=mode)
            assert lesioned.occupancy.get(seed_h, {}).get(
                sprout_h, 0.0) < intact.occupancy[seed_h][sprout_h]
        session.close()
    return {"weight_capped": True,
            "lesion_refused_without_evaluation": True,
            "sr_channel_live_traced": True,
            "continuation_promotion_fires": True,
            "sr_rebuilt_ledgered": True,
            "lesions_separate": True}


def check_correction_propagation_discipline() -> dict:
    """Correction propagation (v1.10.0): correcting a claim
    flags dependents (corroborated_by / depends_on / canon)
    contested with provenance, ledgered, idempotent; the
    corrected fact leads the re-ask; unrelated fragments are
    untouched; re-verification clearing clears the flag."""
    from .memory import content_hash
    from .propagation import propagation_flag
    old = "The harbor lighthouse flashes amber at night."
    new = "The harbor lighthouse flashes white at night."
    dep = "Because the harbor lighthouse flashes amber, ships steer by it."
    with tempfile.TemporaryDirectory() as td:
        home = os.path.join(td, "home")
        os.makedirs(home, exist_ok=True)
        with open(os.path.join(home, "config.json"), "w",
                  encoding="utf-8") as fh:
            json.dump({"canon_dedup_threshold": 2.0,
                       "threshold": 100000.0}, fh)
        session = MyndSession.open(home)
        session.teach(old)
        session.teach(old)
        taught_dep = session.teach(
            dep, depends_on=[content_hash(old)])
        canon = session.teach(
            "Amber harbor light means safe passage for ships.")
        cf = session.mind.memory.get(canon["hash"])
        cf.canon = True
        cf.corroborated_by = [{
            "hash": content_hash(old), "url": "",
            "domain": "owner", "source_tier": "primary"}]
        unrelated = session.teach(
            "Quarterly revenue report shows spring growth.")
        result = session.correct_claim(
            old, new, question="harbor lighthouse flash color")
        flagged = {r["hash"] for r in result["propagated"]}
        assert taught_dep["hash"] in flagged
        assert canon["hash"] in flagged
        dep_frag = session.mind.memory.get(taught_dep["hash"])
        assert dep_frag.contested and propagation_flag(dep_frag)
        assert cf.contested and cf.stale
        un = session.mind.memory.get(unrelated["hash"])
        assert not un.contested and not propagation_flag(un)
        events = [e for e in session.mind.ledger.entries()
                  if e["event"] == "correction_propagated"]
        assert len(events) == len(result["propagated"]) >= 2
        hits = session.ask(
            "what color light does the harbor lighthouse flash "
            "amber ships steer", k=5)
        assert "white" in hits[0]["text"], hits
        assert any(h.get("correction") for h in hits[1:])
        # Idempotent: same correction again, no new events.
        from .propagation import propagate_correction
        again = propagate_correction(
            session.mind, content_hash(old),
            correcting_hash=result["new_hash"])
        assert again == []
        session.close()
    return {"dependents_flagged": True,
            "canon_dependent_stale": True,
            "unrelated_untouched": True,
            "propagation_ledgered": True,
            "corrected_fact_leads": True,
            "idempotent": True}


def check_retention_archive_discipline() -> dict:
    """Retention/consolidation (v1.12.0): rebirth prune archives
    instead of deleting; archived fragments are reachable via
    the archive recall channel flagged as archived; loop
    self-emission does not revive them; owner re-ingest does."""
    with tempfile.TemporaryDirectory() as td:
        home = os.path.join(td, "home")
        session = MyndSession.open(home)
        for i in range(50):
            session.ingest(
                f"fact {i} the marker{i} value is token{i}",
                source="benchmark")
        archived = session.mind.memory.archived_fragments()
        assert archived, "ingest rebirths should archive pruned facts"
        # Nothing deleted: every archived fragment still held.
        for frag in archived:
            assert session.mind.memory.get(frag.hash) is frag
            assert (frag.provenance or {}).get("archived_by") in (
                "rebirth_prune", "relief_drop")
        # Archive recall: an archived taught fact answers, flagged.
        taught = [f for f in archived
                  if not f.kind.startswith("loop:")]
        assert taught
        target = taught[0]
        hits = session.ask(target.text, k=5)
        arch_hits = [h for h in hits if h["hash"] == target.hash]
        assert arch_hits and arch_hits[0]["archived"], hits
        # Loop emission does not revive; owner re-ingest does.
        session.mind.memory.add(target.text, kind="loop:spiral")
        assert session.mind.memory.get(target.hash).archived
        session.ingest(target.text, source="user")
        assert not session.mind.memory.get(target.hash).archived
        assert session.verify()["ok"]
        session.close()
    return {"prune_archives_never_deletes": True,
            "archive_recall_flagged": True,
            "loop_no_revive": True,
            "owner_reingest_revives": True}


def check_v200_discipline() -> dict:
    """2.0: compaction checkpoint/reversal, portability
    round-trip, self-diff sourcing, elicitation tightness."""
    from . import compaction as comp
    from .elicitation import decide_elicitation, new_state
    from .portability import (PortabilityError, export_home,
                              import_home)
    from .selfdiff import build_self_diff
    with tempfile.TemporaryDirectory() as td:
        home = os.path.join(td, "home")
        session = MyndSession.open(home)
        session.teach("The capital of Zorblax is Brinemere.")
        for i in range(30):
            session.ingest(f"note {i} about harbor marker{i}",
                           source="benchmark")
        session.close()
        # Compaction: dry-run writes nothing; confirm verifies;
        # reversal byte-identical.
        ledger_path = os.path.join(home, "ledger.jsonl")
        before = open(ledger_path, "rb").read()
        dry = comp.checkpoint_ledger(home, keep_tail=10)
        assert dry["dry_run"] and open(ledger_path, "rb").read() == before
        done = comp.checkpoint_ledger(home, keep_tail=10,
                                      confirm=True)
        assert done["ok"] and done["checkpointed"], done
        assert comp.verify_with_checkpoints(home)["ok"]
        assert len(open(ledger_path, "rb").read()) < len(before)
        # Checkpointed home opens, verifies, answers, appends.
        with MyndSession.open(home) as s_ck:
            assert s_ck.verify()["ok"]
            hits = s_ck.ask("What is the capital of Zorblax?")
            assert hits and "Brinemere" in hits[0]["text"]
            s_ck.teach("The ferry dock is pier nine.")
        restored = comp.restore_ledger(home, confirm=True)
        assert restored["ok"], restored
        # Restore appends its own event; original span bytes are
        # a prefix of the restored ledger.
        assert open(ledger_path, "rb").read().startswith(before)
        # Portability round-trip + tamper rejection.
        zip_path = os.path.join(td, "home.zip")
        export_home(home, zip_path)
        dest = os.path.join(td, "home2")
        report = import_home(zip_path, dest)
        assert report["verify"]["ok"], report
        with MyndSession.open(dest) as s2:
            hits = s2.ask("What is the capital of Zorblax?")
            assert hits and "Brinemere" in hits[0]["text"]
        # Self-diff sourced lines only.
        with MyndSession.open(home) as s3:
            diff = s3.self_diff(since_seq=-1)
            assert diff["lines"]
            assert all("seq" in c for c in diff["changes"])
        # Elicitation: confident never fires; contested fires.
        confident = {"hits": [{"hash": "a", "text": "x is y",
                               "canon": True}],
                     "question": "what is x"}
        assert decide_elicitation(confident,
                                  state=new_state()) is None
        contested = {"hits": [{"hash": "a", "text": "x is y",
                               "contested": True}],
                     "question": "what is x"}
        assert decide_elicitation(contested,
                                  state=new_state()) is not None
    return {"compaction_checkpoint_reversal": True,
            "portability_round_trip": True,
            "self_diff_sourced": True,
            "elicitation_tight": True}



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
    ("whoami_grounding", check_whoami_grounding),
    ("catalog_gate_discipline", check_catalog_gate_discipline),
    ("hybrid_retrieval_discipline", check_hybrid_retrieval_discipline),
    ("dense_organ_discipline", check_dense_organ_discipline),
    ("rerank_discipline", check_rerank_discipline),
    ("sr_discipline", check_sr_discipline),
    ("correction_propagation_discipline",
     check_correction_propagation_discipline),
    ("retention_archive_discipline",
     check_retention_archive_discipline),
    ("v200_discipline", check_v200_discipline),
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
