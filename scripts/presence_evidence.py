# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
"""Presence I (v1.6.0) gate evidence runner.

Executes the v1.6.0 gates in throwaway temp homes and
writes evidence/presence_v160.json:

- thread precision/recall on the authored conversation
  corpus (authored with the feature — it measures the
  resolver against its spec, not external dialogue data);
- multi-turn replay (president -> vice president) through
  the face, with thread receipts;
- memory-depth gates: cross-session recall with ledger
  provenance, error memory on re-ask, prospective memory
  at session open, per-interlocutor outcomes separate;
- digest seq-mapping + independent recomputation counts;
- voicing: stub-model verification, mutation catch rate,
  zero ungrounded claims in voiced QA, hallucination
  rejection ledgered;
- epistemic-verb lint.

Live-model voicing is NOT measured here (needs B's
hardware; the stub model is a plumbing stand-in, stated
in the evidence). PRE-TRIAL throughout.

Run: python3 scripts/presence_evidence.py
"""

from __future__ import annotations

import json
import os
import sys
import tempfile
from datetime import datetime, timezone

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from rhi_mynd.api import MyndSession
from rhi_mynd.face import chat_payload
from rhi_mynd.presence import (
    StubVoiceModel,
    evaluate_thread_corpus,
    lint_epistemic,
    mutation_test_voicing,
    render_epistemic_line,
    verify_voicing,
)

PRESIDENT_FACT = ("Donald Trump is the 47th and current "
                  "president of the United States.")
VP_FACT = ("JD Vance is the 50th and current vice "
           "president of the United States.")
HARBOR_FACT = ("The harbor lighthouse flashes amber at "
               "night over the harbor.")
HARBOR_CORRECTED = ("The harbor lighthouse flashes green "
                    "at night over the harbor.")
QA_CLAIMS = [
    {"text": "Mars has two moons and no rings.", "hash": "h1",
     "tier": "claim", "canon": False, "contested": False},
    {"text": "Paris is the capital of France.", "hash": "h2",
     "tier": "canon_eligible", "canon": True,
     "corroborated": True},
    {"text": "All 8 planets orbit the Sun.", "hash": "h3",
     "tier": "claim", "canon": False, "contested": False},
    {"text": "Jane Austen wrote Pride and Prejudice.",
     "hash": "h4", "tier": "claim", "canon": False,
     "contested": True},
]


def _replay_and_memory(home: str) -> dict:
    out: dict = {}
    with MyndSession.open(home) as s:
        s.teach(PRESIDENT_FACT)
        s.teach(VP_FACT)
        first = chat_payload(
            s, "who is the president of the United States")
        second = chat_payload(s, "and the vice president?")
        resolution = next(
            (e for e in s.mind.ledger.entries()
             if e["event"] == "thread_resolution"), None)
        out["multi_turn_replay"] = {
            "first_answered": not first["abstained"]
            and "Donald Trump" in first["answer"],
            "followup_resolved": (
                (second.get("thread") or {}).get("kind")
                == "resolved"),
            "followup_answered": not second["abstained"]
            and "JD Vance" in second["answer"],
            "rewrite_shown": "Reading that as:" in second["answer"],
            "thread_resolution_seq": (
                int(resolution["seq"]) if resolution else None),
        }
        taught = s.teach(HARBOR_FACT)
        s.teach(HARBOR_FACT)
        s.promise_teaching("harbor lighthouse keeper schedule")
        correction = s.correct_claim(
            HARBOR_FACT, HARBOR_CORRECTED,
            question="what does the harbor lighthouse do at night")
        out["correction"] = correction
        out["taught_hash"] = taught["hash"]
    with MyndSession.open(home) as s:
        hits = s.recall(
            "what does the harbor lighthouse do at night")
        hit = next((h for h in hits
                    if h["hash"] == out["taught_hash"]), None)
        entries = s.mind.ledger.entries()
        prov_entry = None
        if hit is not None:
            seq = hit["provenance"]["taught_seq"]
            prov_entry = next(
                (e for e in entries if e["seq"] == seq), None)
        out["cross_session_recall"] = {
            "recalled": hit is not None,
            "taught_by": hit["provenance"]["taught_by"]
            if hit else None,
            "provenance_seq_is_input": bool(
                prov_entry and prov_entry["event"] == "input"
                and prov_entry["data"]["text"] == HARBOR_FACT),
            "correction_history_on_recall": bool(
                hit and hit["correction_history"]),
        }
        digest = s.open_digest()
        out["digest"] = {
            "counts": digest["counts"],
            "all_sentences_seq_mapped": all(
                x["seqs"] for x in digest["sentences"]),
            "prospective_resurfaced": any(
                x["kind"] == "prospective_teaching"
                for x in digest["sentences"]),
            "sentence_kinds": [x["kind"]
                               for x in digest["sentences"]],
        }
        s.ask_verified(
            "who is the president of the United States",
            handle="alice")
        s.ask_verified("what is the capital of France?",
                       handle="bob")
        interlocutors = {r["handle"]: r for r in
                         s.soul()["interlocutors"]}
        alice_qs = [o["question"] for o in
                    interlocutors.get("alice", {}).get(
                        "outcomes", [])]
        bob_qs = [o["question"] for o in
                  interlocutors.get("bob", {}).get("outcomes", [])]
        out["interlocutor_separation"] = {
            "alice_outcomes": alice_qs,
            "bob_outcomes": bob_qs,
            "separate": bool(alice_qs) and bool(bob_qs)
            and not set(alice_qs) & set(bob_qs),
        }
    return out


def _voicing(home: str) -> dict:
    voiced = StubVoiceModel().generate("", QA_CLAIMS)
    verdict = verify_voicing(QA_CLAIMS, voiced)
    mutation = mutation_test_voicing(QA_CLAIMS, voiced)
    ungrounded = 0
    for claims in (QA_CLAIMS[:2], QA_CLAIMS[2:], QA_CLAIMS):
        text = StubVoiceModel().generate("", claims)
        check = verify_voicing(claims, text)
        originals = {c["hash"] for c in claims}
        ungrounded += sum(
            1 for row in check["mapping"]
            if row["hash"] is not None
            and row["hash"] not in originals)
        if not check["ok"]:
            ungrounded += 1

    class HallucinatingModel:
        model_id = "bad-stub"

        def generate(self, prompt, claims):
            return ("I know: Mars has nine moons and Paris "
                    "is the capital of Spain.")

    with MyndSession.open(home) as s:
        rejected = s.voice_answer(
            "what do the claims say?", QA_CLAIMS,
            model_fn=HallucinatingModel())
        rejection_events = [
            e for e in s.mind.ledger.entries()
            if e["event"] == "voice_rejected"]
    return {
        "stub_voicing_ok": verdict["ok"],
        "stub_model": StubVoiceModel.model_id,
        "mutation": {
            "applicable": mutation["applicable"],
            "caught": mutation["caught"],
            "catch_rate": mutation["catch_rate"],
            "per_mutation": [
                {"mutation": r["mutation"],
                 "caught": r["caught"]}
                for r in mutation["mutations"]],
        },
        "voiced_qa_ungrounded_claims": ungrounded,
        "hallucination_rejected": not rejected["voiced"],
        "rejection_ledgered": len(rejection_events) == 1,
        "live_model_validation": (
            "not run — needs B's hardware with a local "
            "Ollama model; stub results are plumbing "
            "evidence only"),
    }


def _custody_fixes(home: str) -> dict:
    """Chaum convening fixes (2026-12-08 scoring): face and
    MCP denials ledgered; soul demotion persisted once."""
    import http.client

    from rhi_mynd.face import FaceServer
    from rhi_mynd.mcp import McpServer
    from rhi_mynd.soul import default_commitments

    out = {}
    with MyndSession.open(home) as s:
        server = FaceServer(s, port=0, pulse_interval_s=0).start()
        try:
            port, token = server.bound_port, server.token
            origin = f"http://127.0.0.1:{port}"

            def raw(method, path, body=None, headers=None,
                    host=None):
                conn = http.client.HTTPConnection(
                    "127.0.0.1", port, timeout=10)
                conn.putrequest(method, path, skip_host=True,
                                skip_accept_encoding=True)
                conn.putheader("Host",
                               host or f"127.0.0.1:{port}")
                for k, v in (headers or {}).items():
                    conn.putheader(k, v)
                if body is not None:
                    conn.putheader("Content-Length", str(len(body)))
                conn.endheaders(body)
                resp = conn.getresponse()
                resp.read()
                conn.close()
                return resp.status

            def post(path, payload, headers=None, host=None):
                hdrs = {"Content-Type": "application/json"}
                hdrs.update(headers or {})
                return raw("POST", path,
                           json.dumps(payload).encode(), hdrs,
                           host)

            payloads = [
                lambda: raw("GET", "/api/status",
                            host=f"evil.example:{port}"),
                lambda: post("/api/soul/commitments",
                             {"commitments":
                              default_commitments()},
                             {"X-Mynd-Token": token,
                              "Origin": origin},
                             host=f"evil.example:{port}"),
                lambda: raw("POST", "/api/soul/commitments",
                            json.dumps({"commitments": [
                                {"id": "x", "text": "pwned",
                                 "mechanical": True,
                                 "enforcement":
                                     "fake.fn"}]}).encode(),
                            {"Content-Type": "text/plain",
                             "Origin": "https://evil.example"}),
                lambda: post("/api/chat", {"question": "hi?"},
                             {"X-Mynd-Token": token,
                              "Origin": "https://evil.example"}),
                lambda: raw("POST", "/api/chat",
                            b'{"question": "hi?"}',
                            {"Content-Type": "text/plain",
                             "X-Mynd-Token": token,
                             "Origin": origin}),
                lambda: post("/api/chat", {"question": "hi?"}),
                lambda: post(f"/api/chat?token={token}",
                             {"question": "hi?"}),
                lambda: post("/api/catalog/add", {"id": "x"}),
                lambda: post("/api/memory/teach",
                             {"text": "a fact"}),
            ]
            statuses = [fire() for fire in payloads]
            denied = [e for e in s.mind.ledger.entries()
                      if e["event"] == "face_denied"]
            out["face_denied_payloads"] = len(payloads)
            out["face_denials_ledgered"] = len(denied)
            out["face_denial_statuses"] = statuses
            out["face_denial_token_leaked"] = token in json.dumps(
                denied)
        finally:
            server.shutdown()
        mcp = McpServer(s)
        resp = mcp.handle_message({
            "jsonrpc": "2.0", "id": 1, "method": "tools/call",
            "params": {"name": "mynd_ask"}})
        mcp_denied = [e for e in s.mind.ledger.entries()
                      if e["event"] == "mcp_denied"]
        out["mcp_preinit_error_code"] = resp["error"]["code"]
        out["mcp_preinit_ledgered"] = len(mcp_denied) == 1
        s.soul()  # materialize soul.json
    soul_path = os.path.join(home, "soul.json")
    with open(soul_path, encoding="utf-8") as fh:
        state = json.load(fh)
    for c in state["commitments"]:
        if c["id"] == "cite_or_abstain":
            c["enforcement"] = "fake.fn"
    with open(soul_path, "w", encoding="utf-8") as fh:
        json.dump(state, fh)
    external_counts = []
    active = []
    for _ in range(3):
        with MyndSession.open(home) as s:
            active.append(
                s._soul().commitment_active("cite_or_abstain"))
            external_counts.append(sum(
                1 for e in s.mind.ledger.entries()
                if e["event"] == "soul_commitment_external"))
    with open(soul_path, encoding="utf-8") as fh:
        on_disk = json.load(fh)
    out["soul_external_entries_after_3_loads"] = external_counts
    out["soul_demotion_active_flags"] = active
    out["soul_fake_hook_on_disk"] = "fake.fn" in json.dumps(
        on_disk)
    return out


def main() -> int:
    thread = evaluate_thread_corpus()
    with tempfile.TemporaryDirectory() as td:
        memory = _replay_and_memory(os.path.join(td, "brain"))
        voicing = _voicing(os.path.join(td, "voice-brain"))
        custody = _custody_fixes(os.path.join(td, "custody"))
    epistemic_ok = all(
        lint_epistemic(render_epistemic_line(c), [c]) == []
        for c in QA_CLAIMS)
    evidence = {
        "schema": "rhi-mynd/presence@1",
        "version": "1.6.0",
        "ran_at": datetime.now(timezone.utc).isoformat(),
        "pre_trial": True,
        "notes": (
            "Presence I gates executed in throwaway homes. "
            "The thread corpus is authored with the feature "
            "(spec conformance, not external dialogue "
            "validity). Voicing uses the deterministic stub "
            "model; live-model validation needs B's "
            "hardware and is not claimed. Honest ceiling: "
            "raw language depth depends on the optional "
            "local model; the deterministic core's depth "
            "is record depth."),
        "thread_corpus": {
            "cases": thread["cases"],
            "precision": thread["precision"],
            "recall": thread["recall"],
            "ambiguous_correct": thread["ambiguous_correct"],
            "ambiguous_total": thread["ambiguous_total"],
            "none_correct": thread["none_correct"],
            "none_total": thread["none_total"],
        },
        "multi_turn_replay": memory["multi_turn_replay"],
        "memory_depth": {
            "cross_session_recall": memory["cross_session_recall"],
            "digest": memory["digest"],
            "interlocutor_separation":
                memory["interlocutor_separation"],
        },
        "voicing": voicing,
        "epistemic_lint_ok": epistemic_ok,
        "custody_fixes": custody,
    }
    out = os.path.join(os.path.dirname(__file__), "..",
                       "evidence", "presence_v160.json")
    with open(out, "w", encoding="utf-8") as fh:
        json.dump(evidence, fh, indent=2)
    print(json.dumps(evidence, indent=2))
    gates_ok = (
        thread["precision"] >= 0.9 and thread["recall"] >= 0.9
        and memory["multi_turn_replay"]["followup_answered"]
        and memory["cross_session_recall"]["recalled"]
        and memory["cross_session_recall"][
            "provenance_seq_is_input"]
        and memory["cross_session_recall"][
            "correction_history_on_recall"]
        and memory["digest"]["all_sentences_seq_mapped"]
        and memory["digest"]["prospective_resurfaced"]
        and memory["interlocutor_separation"]["separate"]
        and voicing["stub_voicing_ok"]
        and voicing["mutation"]["catch_rate"] >= 0.9
        and voicing["voiced_qa_ungrounded_claims"] == 0
        and voicing["hallucination_rejected"]
        and epistemic_ok
        and custody["face_denials_ledgered"]
            == custody["face_denied_payloads"]
        and not custody["face_denial_token_leaked"]
        and custody["mcp_preinit_ledgered"]
        and custody["soul_external_entries_after_3_loads"]
            == [1, 1, 1]
        and custody["soul_demotion_active_flags"]
            == [False, False, False]
        and not custody["soul_fake_hook_on_disk"])
    print("PRESENCE GATES:", "PASS" if gates_ok else "FAIL")
    return 0 if gates_ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
