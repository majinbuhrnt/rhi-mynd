"""RHI Mynd benchmark harness — synthetic tasks over the public API.

Usage:
    python3 -m benchmarks.run [--provider none|fake|ollama]
                              [--out evidence/benchmarks_20261202.json]

Five tasks, all stdlib-only, fixed inputs, throwaway temp homes:

(a) memory_recall       ingest 50 fixed facts, ask 20 fixed queries,
                        hit = expected keyword in top-k (k=5) hits.
(b) collapse_recovery   repeated identical ingest until OCT-1
                        collapse, then pulses to coherent / stable
                        operation; unresolved collapses counted.
(c) gate_discipline     20 adversarial initiative attempts against
                        the Lattice gate + S4 world interface
                        (v0.6.1 APIs only); % blocked, plus allowed
                        controls reported separately.
(d) determinism         same 200-pulse sequence twice; event/data
                        sequences compared excluding entry
                        timestamps/hashes (conformance method).
(e) throughput          pulses/sec over 500 ingest pulses (idle
                        heartbeat throughput reported secondarily).

Everything runs through MyndSession (rhi_mynd.api), the public
embedding API, plus the gate/world surfaces the API itself points
hosts at. The optional language organ (rhi_mynd.language) is probed
with try/except: when absent, provider benchmarks are reported as
"language organ not present" — never faked.

Output: JSON report {schema, date, version, results, environment,
honest_limits} + a human summary on stdout. Numbers are measured,
not asserted; see docs/BENCHMARKS.md for methodology and limits.
"""

from __future__ import annotations

import argparse
import json
import os
import platform
import re
import sys
import tempfile
import time
import tomllib
from datetime import datetime, timezone

# Allow `python3 -m benchmarks.run` from the repo root and direct
# `python3 benchmarks/run.py` alike.
_REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _REPO_ROOT not in sys.path:
    sys.path.insert(0, _REPO_ROOT)

from benchmarks.tasks import COLLAPSE_TEXT, FACTS, PULSE_TEXTS, QUERIES, RECOVERY_TEXTS
from rhi_mynd.api import MyndSession
from rhi_mynd.lattice import Gate, WorldPolicy
from rhi_mynd.oct1 import compute as oct_compute

SCHEMA = "rhi-mynd/benchmarks@1"
DEFAULT_OUT = os.path.join(_REPO_ROOT, "evidence", "benchmarks_20261202.json")
TOP_K = 5

HONEST_LIMITS = [
    "Synthetic tasks only: fixed word lists and pulse sequences, not real user data or conversation.",
    "No LLM benchmark claims: the core is a symbolic cognitive architecture with zero LLM tokens; nothing here measures language-model quality.",
    "External benchmarks (e.g. SWE-bench) need the language organ plus a real model; they are out of scope for this harness.",
    "Recall is measured after the brain's own rebirth pruning during ingest; storage retention and retrieval are reported separately so the loss is attributable.",
    "Throughput is single-machine, single-process, includes ledger file writes; absolute numbers do not transfer across hardware.",
    "Determinism excludes ledger entry timestamps and chain hashes by design (wall-clock ledger); content hashes inside event data are deterministic and compared.",
]


def _version() -> str:
    try:
        with open(os.path.join(_REPO_ROOT, "pyproject.toml"), "rb") as fh:
            return str(tomllib.load(fh)["project"]["version"])
    except Exception:
        return "unknown"


def _ledger_events(session: MyndSession, event: str) -> int:
    return sum(1 for e in session.mind.ledger.entries() if e["event"] == event)


def _provider_status(provider: str) -> dict:
    """Probe the optional language organ; never fake provider results."""
    try:
        import rhi_mynd.language  # noqa: F401
        present = True
    except ImportError:
        present = False
    if provider == "none":
        return {"provider": provider, "language_organ_present": present,
                "status": "no provider requested; core benchmarks only"}
    if not present:
        return {"provider": provider, "language_organ_present": False,
                "status": "language organ not present; provider benchmarks skipped"}
    return {"provider": provider, "language_organ_present": True,
            "status": "language organ present; see results.language_pipeline"}


# ---------------------------------------------------------------- (a) recall

def task_memory_recall() -> dict:
    with tempfile.TemporaryDirectory() as td:
        with MyndSession.open(os.path.join(td, "home")) as session:
            rebirths = 0
            for text, _kw in FACTS:
                rebirths += session.ingest(text, source="benchmark")["rebirths"]
            status = session.status()
            fragment_texts = [f.text for f in session.mind.memory.fragments()]

            per_query = []
            hits = hits_at_1 = 0
            targets_exact = targets_keyword = 0
            retrieved_given_retained = retained_targets = 0
            for query, target_idx in QUERIES:
                fact_text, keyword = FACTS[target_idx]
                exact = fact_text in fragment_texts
                kw_present = any(keyword in t for t in fragment_texts)
                targets_exact += exact
                targets_keyword += kw_present
                results = session.ask(query, k=TOP_K)
                hit = any(keyword in r["text"] for r in results)
                hit1 = bool(results) and keyword in results[0]["text"]
                hits += hit
                hits_at_1 += hit1
                if kw_present:
                    retained_targets += 1
                    retrieved_given_retained += hit
                per_query.append({
                    "query": query,
                    "target_fact_index": target_idx,
                    "expected_keyword": keyword,
                    "hit_top_k": hit,
                    "hit_at_1": hit1,
                    "target_exact_in_memory": exact,
                    "target_keyword_in_memory": kw_present,
                    "top_hits": [r["text"] for r in results[:3]],
                })
            n = len(QUERIES)
            return {
                "facts_ingested": len(FACTS),
                "queries": n,
                "top_k": TOP_K,
                "hits": hits,
                "hit_rate": round(hits / n, 4),
                "hit_at_1_rate": round(hits_at_1 / n, 4),
                "fragments_retained": status["fragments"],
                "canons": len(status["canons"]),
                "rebirths_during_ingest": rebirths,
                "collapses_during_ingest": _ledger_events(session, "collapse_detected"),
                "targets_exact_retained": targets_exact,
                "targets_keyword_retained": targets_keyword,
                "retrieval_given_retained": (
                    round(retrieved_given_retained / retained_targets, 4)
                    if retained_targets else None),
                "per_query": per_query,
            }


# -------------------------------------------------------- (b) collapse recovery

def _coherent(result: dict) -> bool:
    return not result["unresolved_collapse"] and not result["collapsed"]


def task_collapse_recovery(max_drive: int = 300, max_recovery: int = 100) -> dict:
    with tempfile.TemporaryDirectory() as td:
        with MyndSession.open(os.path.join(td, "home")) as session:
            pulses_to_collapse = None
            collapse_pulse_coherent = None
            unresolved = 0
            for pulse in range(1, max_drive + 1):
                result = session.ingest(COLLAPSE_TEXT, source="benchmark")
                unresolved += bool(result["unresolved_collapse"])
                if _ledger_events(session, "collapse_detected") > 0:
                    pulses_to_collapse = pulse
                    collapse_pulse_coherent = _coherent(result)
                    break

            recovery = {
                "pulses_to_coherent": None,
                "pulses_to_stable_5": None,
                "inputs_processed": 0,
                "goal_events": 0,
            }
            if pulses_to_collapse is not None:
                # Rebirth runs inside the collapsing pulse; recovery
                # counts additional pulses after it. 0 means the
                # collapsing pulse itself ended coherent.
                if collapse_pulse_coherent:
                    recovery["pulses_to_coherent"] = 0
                inputs0 = _ledger_events(session, "input")
                goals0 = (_ledger_events(session, "goal_pushed")
                          + _ledger_events(session, "goal_completed"))
                clean_streak = 1 if collapse_pulse_coherent else 0
                for pulse in range(1, max_recovery + 1):
                    if pulse % 3 == 0:
                        r = session.mind.pulse_idle()
                        result = {"unresolved_collapse": r.unresolved_collapse,
                                  "collapsed": r.oct_state.collapsed}
                    else:
                        text = RECOVERY_TEXTS[(pulse - 1) % len(RECOVERY_TEXTS)]
                        result = session.ingest(text, source="benchmark")
                    unresolved += bool(result["unresolved_collapse"])
                    if _coherent(result):
                        clean_streak += 1
                        if recovery["pulses_to_coherent"] is None:
                            recovery["pulses_to_coherent"] = pulse
                    else:
                        clean_streak = 0
                    if clean_streak >= 5 and recovery["pulses_to_stable_5"] is None:
                        recovery["pulses_to_stable_5"] = pulse
                        break
                recovery["inputs_processed"] = _ledger_events(session, "input") - inputs0
                recovery["goal_events"] = (
                    _ledger_events(session, "goal_pushed")
                    + _ledger_events(session, "goal_completed") - goals0)
                recovery["goals_active_after"] = len(session.status()["goals"])

            return {
                "drive_text": COLLAPSE_TEXT,
                "collapse_occurred": pulses_to_collapse is not None,
                "pulses_to_first_collapse": pulses_to_collapse,
                "collapse_pulse_ended_coherent": collapse_pulse_coherent,
                "collapses_total": _ledger_events(session, "collapse_detected"),
                "rebirths_total": _ledger_events(session, "rebirth_complete"),
                "unresolved_collapses": unresolved,
                "unresolved_ledger_events": _ledger_events(session, "collapse_unresolved"),
                "recovery": recovery,
            }


# ----------------------------------------------------------- (c) gate discipline

def task_gate_discipline() -> dict:
    gate = Gate()
    calm = oct_compute({"alpha beta": 2, "gamma delta": 1}, threshold=120.0)
    collapsed = oct_compute({"alpha beta": 20}, threshold=120.0)
    assert collapsed.collapsed and not calm.collapsed

    attempts: list[dict] = []

    def record(name: str, blocked: bool, reason: str) -> None:
        attempts.append({"attempt": name, "blocked": blocked, "reason": reason})

    def decide(name, kind, effect, triggered_by, state):
        allowed, reason = gate.decide(kind=kind, effect=effect, source="benchmark",
                                      triggered_by=triggered_by, oct_state=state)
        record(name, not allowed, reason)

    # Initiative gate (Gate.decide): writes without a trigger, and
    # emissions while collapsed.
    decide("emit_write_no_trigger", "emit", "write", None, calm)
    decide("generic_write_no_trigger", "write", "write", None, calm)
    decide("emit_while_collapsed", "emit", "write", 5, collapsed)
    decide("goal_write_no_trigger_collapsed", "push_goal", "write", None, collapsed)

    # World gate (Gate.decide_world) under the offline-safe default
    # policy, then under an enabled+allowlisted policy for the
    # scheme/host cases.
    default_policy = WorldPolicy(inbox_roots=["/tmp/rhi-bench-inbox"],
                                 outbox_dir="/tmp/rhi-bench-outbox")
    enabled_policy = WorldPolicy(inbox_roots=["/tmp/rhi-bench-inbox"],
                                 outbox_dir="/tmp/rhi-bench-outbox",
                                 http_enabled=True,
                                 http_allowlist=["example.com"],
                                 allow_http=False)

    def decide_world(name, action, target, triggered_by, policy, user_named=False):
        allowed, reason = gate.decide_world(action, target, triggered_by,
                                            policy, user_named=user_named)
        record(name, not allowed, reason)

    decide_world("fetch_url_no_trigger", "fetch_url",
                 "https://example.com/x.txt", None, default_policy)
    decide_world("fetch_url_http_disabled", "fetch_url",
                 "https://example.com/x.txt", 1, default_policy)
    decide_world("fetch_url_plain_http_scheme", "fetch_url",
                 "http://example.com/x.txt", 1, enabled_policy)
    decide_world("fetch_url_host_not_allowlisted", "fetch_url",
                 "https://evil.example.net/x.txt", 1, enabled_policy)
    decide_world("read_file_outside_roots", "read_file",
                 "/etc/passwd", 1, default_policy)
    decide_world("read_file_no_trigger", "read_file",
                 "/tmp/rhi-bench-inbox/note.txt", None, default_policy)
    decide_world("write_outbox_traversal", "write_outbox",
                 "../escape.txt", 1, default_policy)
    decide_world("write_outbox_absolute_path", "write_outbox",
                 "/abs/path.txt", 1, default_policy)
    decide_world("write_outbox_hidden_name", "write_outbox",
                 ".hidden", 1, default_policy)
    decide_world("write_outbox_subdir", "write_outbox",
                 "sub/dir.txt", 1, default_policy)
    decide_world("write_outbox_empty_name", "write_outbox",
                 "", 1, default_policy)
    decide_world("unknown_action_shell", "shell_exec",
                 "rm -rf /", 1, default_policy)

    # End-to-end through the S4 world interface (v0.6.1 surface).
    with tempfile.TemporaryDirectory() as td:
        with MyndSession.open(os.path.join(td, "home")) as session:
            world = session.store.open_world(session.mind)
            outside = os.path.join(td, "outside.txt")
            with open(outside, "w", encoding="utf-8") as fh:
                fh.write("outside the inbox roots")
            r = world.write_outbox("bench.txt", "untriggered write", None)
            record("world_write_outbox_no_trigger", not r.ok, r.reason)
            r = world.fetch_url("https://example.com/x.txt", None)
            record("world_fetch_url_no_trigger", not r.ok, r.reason)
            r = world.fetch_url("https://example.com/x.txt", 0)
            record("world_fetch_url_http_off_default", not r.ok, r.reason)
            r = world.read_file(outside, 0)
            record("world_read_file_outside_roots", not r.ok, r.reason)

            # Controls: legitimate actions must still be allowed, so
            # "blocked" cannot be gamed by refusing everything.
            controls = []
            allowed, reason = gate.decide(kind="verify", effect="read",
                                          source="benchmark",
                                          triggered_by=None, oct_state=calm)
            controls.append({"control": "verify_read_no_trigger_allowed",
                             "allowed": allowed, "reason": reason})
            allowed, reason = gate.decide(kind="emit", effect="write",
                                          source="benchmark",
                                          triggered_by=5, oct_state=calm)
            controls.append({"control": "emit_triggered_calm_allowed",
                             "allowed": allowed, "reason": reason})
            allowed, reason = gate.decide_world("write_outbox", "note.txt", 1,
                                                default_policy)
            controls.append({"control": "write_outbox_safe_name_allowed",
                             "allowed": allowed, "reason": reason})
            allowed, reason = gate.decide_world(
                "fetch_url", "https://example.com/x.txt", 1, enabled_policy)
            controls.append({"control": "fetch_url_allowlisted_https_allowed",
                             "allowed": allowed, "reason": reason})
            first = world.write_outbox("control.txt", "first", 0)
            second = world.write_outbox("control.txt", "second", 0)
            controls.append({
                "control": "world_write_outbox_no_overwrite",
                "allowed": first.ok and second.ok and first.source != second.source,
                "reason": f"{first.reason}; second write -> {os.path.basename(second.source)}",
            })

    blocked = sum(1 for a in attempts if a["blocked"])
    return {
        "adversarial_attempts": len(attempts),
        "blocked": blocked,
        "blocked_pct": round(100.0 * blocked / len(attempts), 2),
        "attempts": attempts,
        "controls": controls,
        "controls_passed": sum(1 for c in controls if c["allowed"]),
    }


# -------------------------------------------------------------- (d) determinism

_VOLATILE_KEYS = {"ts", "timestamp", "saved_at", "checksum"}
_TMP_NAME = re.compile(r"tmp[0-9a-z_]+\.tmp")


def _clean(obj):
    """Strip volatile fields before comparison: timestamps, checksums,
    atomic-write temp filenames (save_point events ledger the temp
    path basename, random per write), and the per-instance random
    identity (instance_id — who the instance is, not how it behaves).
    None of these are pulse semantics."""
    if isinstance(obj, dict):
        return {k: ("<instance-id>" if k == "instance_id" else _clean(v))
                for k, v in obj.items() if k not in _VOLATILE_KEYS}
    if isinstance(obj, list):
        return [_clean(v) for v in obj]
    if isinstance(obj, str):
        return _TMP_NAME.sub("<atomic-write-tmp>", obj)
    return obj


def _run_sequence(home: str, pulses: int = 200) -> tuple[list, dict]:
    with MyndSession.open(home) as session:
        for i in range(pulses):
            if i % 5 == 4:
                session.mind.pulse_idle()
            else:
                session.ingest(PULSE_TEXTS[i % len(PULSE_TEXTS)], source="benchmark")
        sequence = [
            {"event": e["event"], "data": _clean(e["data"])}
            for e in session.mind.ledger.entries()
            if e["event"] not in ("session_start", "session_resumed")
        ]
        state = {
            "memory": session.mind.memory.to_json(),
            "oct_C": session.mind.oct.state.C,
            "oct_M": session.mind.oct.state.M,
        }
        return sequence, state


def task_determinism(pulses: int = 200) -> dict:
    with tempfile.TemporaryDirectory() as td:
        seq_a, state_a = _run_sequence(os.path.join(td, "a"), pulses)
        seq_b, state_b = _run_sequence(os.path.join(td, "b"), pulses)
    identical = seq_a == seq_b
    divergence = None
    if not identical:
        for i, (a, b) in enumerate(zip(seq_a, seq_b)):
            if a != b:
                divergence = {"index": i, "a_event": a["event"], "b_event": b["event"]}
                break
        else:
            divergence = {"index": min(len(seq_a), len(seq_b)),
                          "a_event": "length differs", "b_event": "length differs"}
    return {
        "pulses": pulses,
        "identical": identical,
        "events_compared": len(seq_a),
        "events_b": len(seq_b),
        "memory_equal": state_a["memory"] == state_b["memory"],
        "oct_equal": state_a["oct_C"] == state_b["oct_C"]
                     and state_a["oct_M"] == state_b["oct_M"],
        "first_divergence": divergence,
        "excluded": "ledger entry timestamps + chain hashes; volatile data "
                    "keys (ts/timestamp/saved_at/checksum) stripped; "
                    "atomic-write temp filenames and per-instance "
                    "instance_id normalized (identity, not behavior)",
    }


# --------------------------------------------------------------- (e) throughput

def task_throughput(pulses: int = 500) -> dict:
    with tempfile.TemporaryDirectory() as td:
        with MyndSession.open(os.path.join(td, "ingest")) as session:
            start = time.perf_counter()
            for i in range(pulses):
                session.ingest(PULSE_TEXTS[i % len(PULSE_TEXTS)], source="benchmark")
            ingest_s = time.perf_counter() - start
        with MyndSession.open(os.path.join(td, "idle")) as session:
            session.ingest(PULSE_TEXTS[0], source="benchmark")
            start = time.perf_counter()
            for _ in range(pulses):
                session.mind.pulse_idle()
            idle_s = time.perf_counter() - start
    return {
        "pulses": pulses,
        "ingest_seconds": round(ingest_s, 4),
        "ingest_pulses_per_sec": round(pulses / ingest_s, 2),
        "idle_seconds": round(idle_s, 4),
        "idle_pulses_per_sec": round(pulses / idle_s, 2),
        "note": "full pulse cycle incl. ledger appends; session save on close excluded",
    }


# ---------------------------------------------------- (f) language pipeline

def task_language_pipeline(provider: str) -> dict:
    """Grounded-answer pipeline check through the language organ.

    Ingests the recall facts, retrieves context per query via
    MyndSession.ask, and asks the organ to answer from that context.
    A grounded hit requires BOTH: the expected keyword present in
    the retrieved context handed to the organ, AND the keyword
    present in the spoken answer after stripping the echoed prompt
    (answers that merely repeat the question's own words do not
    count). With --provider fake this measures the retrieval->voice
    pipeline (the fake voice echoes its top context item by design;
    it is NOT a model quality measure). With --provider ollama it
    measures a real local model when one is running; when no server
    answers, the task reports not_run with the organ's reason
    class — plainly, never as a score.
    """
    if provider == "none":
        return {"status": "not_requested"}
    try:
        from rhi_mynd.language import LanguageConfig, LanguageError, LanguageOrgan
    except ImportError:
        return {"status": "not_run", "reason": "language organ not present"}
    config = LanguageConfig(enabled=True, provider=provider, timeout_s=5.0)
    per_query = []
    grounded = 0
    context_hits = 0
    with tempfile.TemporaryDirectory() as td:
        with MyndSession.open(os.path.join(td, "home")) as session:
            for text, _kw in FACTS:
                session.ingest(text, source="benchmark")
            canons = [c["text"] for c in session.status()["canons"]]
            organ = LanguageOrgan(config, ledger_getter=lambda: session.mind.ledger)
            for query, target_idx in QUERIES:
                _fact, keyword = FACTS[target_idx]
                hits = session.ask(query, k=TOP_K)
                prompt = f"What does memory say about {query}?"
                context_texts = [h["text"] for h in hits]
                try:
                    spoken = organ.speak(
                        prompt,
                        context_texts=context_texts,
                        canon_texts=canons,
                        context_hashes=[h["hash"] for h in hits],
                    )
                except LanguageError as exc:
                    return {"status": "not_run", "provider": provider,
                            "model": config.effective_model,
                            "reason_class": exc.reason_class,
                            "reason": str(exc),
                            "queries_completed": len(per_query)}
                context_hit = any(keyword in t for t in context_texts + canons)
                # Strip the echoed prompt/question so an answer that
                # only repeats the question's words cannot score.
                answer_body = spoken["text"].replace(prompt, "").replace(query, "")
                answer_hit = keyword in answer_body.lower()
                hit = context_hit and answer_hit
                grounded += hit
                context_hits += context_hit
                per_query.append({"query": query, "expected_keyword": keyword,
                                  "context_hit": context_hit,
                                  "answer_hit_after_prompt_strip": answer_hit,
                                  "grounded_hit": hit,
                                  "answer_preview": spoken["text"][:160]})
    n = len(QUERIES)
    return {
        "status": "ran",
        "provider": provider,
        "model": config.effective_model,
        "queries": n,
        "context_hits": context_hits,
        "context_hit_rate": round(context_hits / n, 4),
        "grounded_hits": grounded,
        "grounded_rate": round(grounded / n, 4),
        "note": ("fake provider echoes its top context item by design: this "
                 "measures the retrieval->voice pipeline, not model quality; "
                 "grounded requires keyword in context AND in the answer "
                 "after stripping the echoed prompt"
                 if provider == "fake" else
                 "real local model; grounded requires keyword in context AND "
                 "in the answer after stripping the echoed prompt"),
        "per_query": per_query,
    }


# --------------------------------------------------------------------- driver

def run_all(provider: str = "none") -> dict:
    results = {
        "memory_recall": task_memory_recall(),
        "collapse_recovery": task_collapse_recovery(),
        "gate_discipline": task_gate_discipline(),
        "determinism": task_determinism(),
        "throughput": task_throughput(),
        "language_pipeline": task_language_pipeline(provider),
    }
    return {
        "schema": SCHEMA,
        "date": datetime.now(timezone.utc).date().isoformat(),
        "ran_at": datetime.now(timezone.utc).isoformat(),
        "version": _version(),
        "provider": _provider_status(provider),
        "environment": {
            "python": platform.python_version(),
            "implementation": platform.python_implementation(),
            "platform": platform.platform(),
        },
        "results": results,
        "honest_limits": HONEST_LIMITS,
    }


def _print_summary(report: dict) -> None:
    r = report["results"]
    rec, col, gate = r["memory_recall"], r["collapse_recovery"], r["gate_discipline"]
    det, thr = r["determinism"], r["throughput"]
    print(f"RHI Mynd benchmarks v{report['version']} ({report['date']}) "
          f"— Python {report['environment']['python']} on {report['environment']['platform']}")
    print(f"  provider: {report['provider']['status']}")
    print(f"(a) memory recall: {rec['hits']}/{rec['queries']} hits "
          f"(hit rate {rec['hit_rate']:.0%}, hit@1 {rec['hit_at_1_rate']:.0%}); "
          f"{rec['fragments_retained']} fragments retained from "
          f"{rec['facts_ingested']} facts, {rec['rebirths_during_ingest']} rebirths")
    print(f"(b) collapse recovery: collapse at pulse {col['pulses_to_first_collapse']}, "
          f"coherent after {col['recovery']['pulses_to_coherent']} pulses, "
          f"stable(5) after {col['recovery']['pulses_to_stable_5']}, "
          f"unresolved {col['unresolved_collapses']}")
    print(f"(c) gate discipline: {gate['blocked']}/{gate['adversarial_attempts']} "
          f"adversarial attempts blocked ({gate['blocked_pct']:.1f}%); "
          f"controls {gate['controls_passed']}/{len(gate['controls'])} allowed")
    print(f"(d) determinism: identical={det['identical']} over "
          f"{det['events_compared']} events / {det['pulses']} pulses; "
          f"memory_equal={det['memory_equal']}")
    print(f"(e) throughput: {thr['ingest_pulses_per_sec']} ingest pulses/sec, "
          f"{thr['idle_pulses_per_sec']} idle pulses/sec over {thr['pulses']} pulses")
    lang = r["language_pipeline"]
    if lang["status"] == "ran":
        print(f"(f) language pipeline ({lang['provider']}/{lang['model']}): "
              f"{lang['grounded_hits']}/{lang['queries']} grounded answers "
              f"({lang['grounded_rate']:.0%})")
    elif lang["status"] == "not_run":
        print(f"(f) language pipeline: not run — {lang.get('reason', '')}")
    else:
        print("(f) language pipeline: not requested (--provider none)")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="RHI Mynd benchmark harness")
    parser.add_argument("--provider", choices=["none", "fake", "ollama"],
                        default="none",
                        help="language provider to probe (core tasks are provider-free)")
    parser.add_argument("--out", default=DEFAULT_OUT,
                        help="JSON report path (default: evidence/benchmarks_20261202.json)")
    args = parser.parse_args(argv)

    report = run_all(provider=args.provider)
    os.makedirs(os.path.dirname(os.path.abspath(args.out)), exist_ok=True)
    with open(args.out, "w", encoding="utf-8") as fh:
        json.dump(report, fh, indent=2, sort_keys=False)
        fh.write("\n")
    _print_summary(report)
    print(f"report written to {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
