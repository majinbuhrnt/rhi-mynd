# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
"""Live-model validation check — run this on a machine with Ollama.

What it measures (all through RHI Mynd's public surfaces, in a
throwaway temp home — your real Mynd home is never touched):

1. Language organ grounded answers: Mynd ingests 50 fixed facts,
   retrieves context for 20 fixed questions, and the local model
   answers from that context. A grounded hit requires the
   expected keyword in the retrieved context AND in the model's
   answer (after stripping the echoed question). A stateless
   baseline asks the same model with no context.
2. Research loop (fake corpus control): the deterministic
   research organ over an in-memory corpus — the same control
   the benchmark harness runs. Research extraction is
   deterministic by design; there is no live-model extraction
   path to measure, and the evidence says so.
3. Reasoning with live proposals: the grounded reasoning loop
   with the local model proposing plans (proposals are parsed
   as data, gate-checked, and verified — a bad proposal cannot
   execute past the gate).
4. Card catalog ask (if catalog.py is present): three fixed
   questions through session.ask_catalog with the catalog
   enabled — two answerable, one unanswerable control that
   must abstain rather than fabricate. Needs internet; per-
   question failures are recorded, never fatal.

Output: live_model_evidence.json (model name, timings, scores,
honest limits). Send that file back — it is the whole result.

Usage:
    python scripts/live_model_check.py [--model llama3.2:3b]
                                       [--base-url http://localhost:11434]
                                       [--out live_model_evidence.json]
                                       [--provider ollama|fake]

--provider fake runs the same logic against the deterministic
fake voice (offline plumbing test; not a model measurement).
Stdlib only. If Ollama is absent the script still writes the
evidence file with status "not_run" and plain instructions —
it never crashes and never invents numbers.
"""

from __future__ import annotations

import argparse
import json
import os
import platform
import sys
import tempfile
import time
import tomllib
from datetime import datetime, timezone

_REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _REPO_ROOT not in sys.path:
    sys.path.insert(0, _REPO_ROOT)

SCHEMA = "rhi-mynd/live-model-evidence@1"
PREFERRED_MODELS = ("llama3.2:3b", "qwen2.5:3b", "llama3.2", "qwen2.5")
CATALOG_QUESTIONS = [
    ("What is the capital of France?", "paris", "answerable"),
    ("Who wrote Pride and Prejudice?", "austen", "answerable"),
    ("What did the mayor of Atlantis announce yesterday?",
     None, "unanswerable_control"),
]


def _version() -> str:
    try:
        with open(os.path.join(_REPO_ROOT, "pyproject.toml"), "rb") as fh:
            return str(tomllib.load(fh)["project"]["version"])
    except Exception:
        return "unknown"


def _configured_home(td: str, overrides: dict) -> str:
    from rhi_mynd.store import Store

    home = os.path.join(td, "home")
    os.makedirs(home, exist_ok=True)
    cfg = Store(home).config()
    for key, value in overrides.items():
        if isinstance(value, dict) and isinstance(cfg.get(key), dict):
            merged = dict(cfg[key])
            merged.update(value)
            cfg[key] = merged
        else:
            cfg[key] = value
    with open(os.path.join(home, "config.json"), "w", encoding="utf-8") as fh:
        json.dump(cfg, fh, indent=2)
    return home


def _pick_model(models: list[str], requested: str | None) -> str | None:
    if requested:
        return requested
    for pref in PREFERRED_MODELS:
        for name in models:
            if name == pref or name.startswith(pref + ":"):
                return name
    return models[0] if models else None


# ------------------------------------------------------------ task 1: grounded

def task_grounded(provider: str, model: str, base_url: str,
                  timeout_s: float) -> dict:
    from benchmarks.tasks import FACTS, QUERIES
    from rhi_mynd.api import MyndSession
    from rhi_mynd.language import LanguageConfig, LanguageError, LanguageOrgan

    config = LanguageConfig(
        enabled=True, provider=provider, model=model,
        base_url=base_url if provider == "ollama" else "",
        timeout_s=timeout_s)
    per_query = []
    grounded = context_hits = alone_hits = 0
    with tempfile.TemporaryDirectory() as td:
        home = _configured_home(td, {"language": {
            "enabled": True, "provider": provider, "model": model,
            "base_url": base_url if provider == "ollama" else None,
            "allowed_hosts": ["localhost", "127.0.0.1"],
            "timeout_s": timeout_s}})
        with MyndSession.open(home) as session:
            for text, _kw in FACTS:
                session.ingest(text, source="live-model-check")
            canons = [c["text"] for c in session.status()["canons"]]
            organ = LanguageOrgan(
                config, ledger_getter=lambda: session.mind.ledger)
            for query, target_idx in QUERIES:
                _fact, keyword = FACTS[target_idx]
                hits = session.ask(query, k=5)
                prompt = f"What does memory say about {query}?"
                context_texts = [h["text"] for h in hits]
                start = time.perf_counter()
                try:
                    spoken = organ.speak(
                        prompt, context_texts=context_texts,
                        canon_texts=canons,
                        context_hashes=[h["hash"] for h in hits])
                    alone = organ.speak(
                        prompt, context_texts=[], canon_texts=[],
                        context_hashes=[])
                except LanguageError as exc:
                    return {"status": "not_run", "provider": provider,
                            "model": config.effective_model,
                            "reason_class": exc.reason_class,
                            "reason": str(exc),
                            "queries_completed": len(per_query)}
                elapsed = round(time.perf_counter() - start, 3)
                context_hit = any(keyword in t
                                  for t in context_texts + canons)
                body = spoken["text"].replace(prompt, "").replace(query, "")
                answer_hit = keyword in body.lower()
                alone_body = alone["text"].replace(prompt, "").replace(query, "")
                alone_hit = keyword in alone_body.lower()
                grounded += bool(context_hit and answer_hit)
                context_hits += context_hit
                alone_hits += alone_hit
                per_query.append({
                    "query": query, "expected_keyword": keyword,
                    "context_hit": context_hit,
                    "answer_hit": answer_hit,
                    "grounded_hit": bool(context_hit and answer_hit),
                    "model_alone_hit": alone_hit,
                    "seconds": elapsed,
                    "answer_preview": spoken["text"][:200],
                })
    n = len(QUERIES)
    return {
        "status": "ran", "provider": provider,
        "model": config.effective_model, "queries": n,
        "context_hits": context_hits,
        "grounded_hits": grounded,
        "grounded_rate": round(grounded / n, 4),
        "model_alone_hits": alone_hits,
        "model_alone_rate": round(alone_hits / n, 4),
        "note": ("fake provider echoes its top context item: plumbing "
                 "check only, not a model measurement"
                 if provider == "fake" else
                 "real local model; grounded requires the keyword in "
                 "retrieved context AND in the answer after stripping "
                 "the echoed question"),
        "per_query": per_query,
    }


# ------------------------------------------------- task 2: research control

def task_research_control() -> dict:
    """Fake-corpus research loop (deterministic control).

    Research extraction in RHI Mynd is deterministic (structured
    extraction + trust tiers); no live-model extraction path
    exists. This runs the benchmark control so the evidence can
    compare live-model tasks against a known-good baseline.
    """
    from benchmarks.run import task_research_loop

    result = task_research_loop()
    return {
        "status": "ran",
        "live_model_extraction": {
            "status": "not_supported",
            "note": "research claim extraction is deterministic by "
                    "design (structured extraction + corroboration "
                    "tiers); the language organ is never the "
                    "extractor, so there is no live-model extraction "
                    "path to measure",
        },
        "fake_corpus_control": {
            "expectations_met": result["expectations_met"],
            "of": len(result["per_question"]),
            "claims_ingested": result["claims_ingested"],
            "promotions": result["promotions"],
            "contested_holds": result["contested_holds"],
            "fetches_ok": result["fetches_ok"],
            "fetches_denied": result["fetches_denied"],
            "ask_before_hits": result["ask_before_hits"],
            "ask_after_hits": result["ask_after_hits"],
            "promoted_claim_canonized":
                result["promoted_claim_canonized"],
            "contested_claim_canonized":
                result["contested_claim_canonized"],
        },
    }


# ------------------------------------------- task 3: reasoning with proposals

def task_reasoning_live(provider: str, model: str, base_url: str,
                        timeout_s: float) -> dict:
    from rhi_mynd.api import MyndSession
    from rhi_mynd.language import LanguageConfig, LanguageError, LanguageOrgan

    config = LanguageConfig(
        enabled=True, provider=provider, model=model,
        base_url=base_url if provider == "ollama" else "",
        timeout_s=timeout_s)
    goals = [
        "compute 17 * 6 + 4 and write a note about the result",
        "compute 9 * 7 and write a note about the result",
    ]
    per_task = []
    with tempfile.TemporaryDirectory() as td:
        home = _configured_home(td, {"language": {
            "enabled": True, "provider": provider, "model": model,
            "base_url": base_url if provider == "ollama" else None,
            "allowed_hosts": ["localhost", "127.0.0.1"],
            "timeout_s": timeout_s}})
        with MyndSession.open(home) as session:
            organ = LanguageOrgan(
                config, ledger_getter=lambda: session.mind.ledger)

            def proposer(goal, _ctx):
                prompt = (
                    "Propose a JSON list of steps to achieve this goal. "
                    "Each step is {\"tool\": <name>, \"args\": {...}}. "
                    "Allowed tools: compute, write_outbox, read_file, "
                    "fetch_url. Reply with the JSON list only.\n"
                    f"Goal: {goal}")
                return organ.speak(
                    prompt, context_texts=[], canon_texts=[],
                    context_hashes=[])["text"]

            for goal in goals:
                start = time.perf_counter()
                try:
                    outcome = session.reason(
                        goal, source="user", proposer=proposer)
                except LanguageError as exc:
                    return {"status": "not_run", "provider": provider,
                            "model": config.effective_model,
                            "reason_class": exc.reason_class,
                            "reason": str(exc),
                            "tasks_completed": len(per_task)}
                per_task.append({
                    "goal": goal,
                    "status": outcome["status"],
                    "steps_attempted": outcome["steps_attempted"],
                    "steps_executed": outcome["steps_executed"],
                    "steps_verified": outcome["steps_verified"],
                    "denials": len(outcome["denials"]),
                    "replans": outcome["replans"],
                    "compute_result": outcome.get("compute_result"),
                    "written": outcome["written"],
                    "seconds": round(time.perf_counter() - start, 3),
                })
    completed = sum(1 for t in per_task if t["status"] == "complete")
    return {
        "status": "ran", "provider": provider,
        "model": config.effective_model,
        "tasks": len(per_task), "completed": completed,
        "note": "model proposals are parsed as data, gate-checked, "
                "and verified; completion here measures the "
                "propose->gate->verify loop with a live proposer, "
                "not raw model quality",
        "per_task": per_task,
    }


# ------------------------------------------------------ task 4: catalog ask

def task_catalog() -> dict:
    try:
        import rhi_mynd.catalog  # noqa: F401
    except ImportError:
        return {"status": "not_present",
                "note": "rhi_mynd/catalog.py not in this build; "
                        "catalog ask skipped"}
    from rhi_mynd.api import MyndSession

    if not hasattr(MyndSession, "ask_catalog"):
        return {"status": "not_present",
                "note": "catalog module present but MyndSession has "
                        "no ask_catalog surface in this build"}
    per_question = []
    with tempfile.TemporaryDirectory() as td:
        home = _configured_home(td, {"catalog": {"enabled": True}})
        with MyndSession.open(home) as session:
            status = {}
            try:
                status = session.catalog_status()
            except Exception as exc:  # status is informational only
                status = {"error": str(exc)}
            for question, keyword, kind in CATALOG_QUESTIONS:
                start = time.perf_counter()
                try:
                    result = session.ask_catalog(question)
                    answer = result.get("answer", "")
                    abstained = bool(result.get("abstained"))
                    claims = result.get("claims") or []
                    hit = bool(keyword and keyword in answer.lower())
                    if kind == "answerable":
                        passed = hit and not abstained
                    else:
                        passed = abstained
                    per_question.append({
                        "question": question, "kind": kind,
                        "expected_keyword": keyword,
                        "abstained": abstained,
                        "keyword_in_answer": hit,
                        "claims": len(claims),
                        "claims_with_provenance": sum(
                            1 for c in claims
                            if c.get("url") or c.get("source_name")
                            or c.get("source")),
                        "routes": len(result.get("routes") or []),
                        "passed": passed,
                        "seconds": round(time.perf_counter() - start, 3),
                        "answer_preview": answer[:300],
                    })
                except Exception as exc:
                    per_question.append({
                        "question": question, "kind": kind,
                        "expected_keyword": keyword,
                        "passed": False,
                        "error": f"{type(exc).__name__}: {exc}",
                        "seconds": round(time.perf_counter() - start, 3),
                    })
    return {
        "status": "ran",
        "catalog_status": status,
        "passed": sum(1 for q in per_question if q.get("passed")),
        "of": len(per_question),
        "note": "catalog fetches go through the S4 gate (allowlist "
                "= catalog domains, https, robots, budgets); the "
                "unanswerable control passes only by abstaining",
        "per_question": per_question,
    }


# --------------------------------------------------------------------- driver

def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", default=None,
                        help="Ollama model name (default: first "
                             "preferred model the server lists)")
    parser.add_argument("--base-url", default="http://localhost:11434")
    parser.add_argument("--out", default="live_model_evidence.json")
    parser.add_argument("--provider", choices=("ollama", "fake"),
                        default="ollama")
    parser.add_argument("--timeout", type=float, default=120.0,
                        help="per-call model timeout seconds "
                             "(first call loads the model)")
    parser.add_argument("--skip-catalog", action="store_true")
    args = parser.parse_args()

    evidence = {
        "schema": SCHEMA,
        "ran_at": datetime.now(timezone.utc).isoformat(),
        "mynd_version": _version(),
        "environment": {
            "python": platform.python_version(),
            "platform": platform.platform(),
        },
        "provider_requested": args.provider,
        "ollama": {"base_url": args.base_url},
        "results": {},
        "honest_limits": [
            "Synthetic fixed tasks (50 facts / 20 questions); "
            "scores describe this harness, not general model "
            "quality.",
            "Grounded = keyword in retrieved context AND in the "
            "answer after stripping the echoed question; a model "
            "can fail by paraphrasing around the keyword.",
            "Research extraction is deterministic; the research "
            "task is a control, not a live-model measurement.",
            "Catalog answers depend on live third-party sources "
            "and network conditions on the machine that ran this.",
            "Timings include model load on early calls and are "
            "single-machine; do not compare across hardware.",
        ],
    }

    model = args.model or ""
    if args.provider == "ollama":
        from rhi_mynd.language import detect_ollama

        models = detect_ollama(args.base_url, timeout_s=3.0)
        evidence["ollama"]["models_found"] = models
        if models is None:
            evidence["ollama"]["status"] = "unreachable"
            evidence["results"] = {
                "grounded_answers": {"status": "not_run",
                                     "reason": "ollama unreachable"},
                "reasoning_live_proposals": {"status": "not_run",
                                             "reason": "ollama unreachable"},
            }
            _write(evidence, args.out)
            print("Ollama did not answer at "
                  f"{args.base_url}.")
            print("Nothing was measured — the evidence file records "
                  "that honestly.")
            print("Fix: install Ollama (https://ollama.com/download), "
                  "make sure it is running, then run:")
            print("  ollama pull llama3.2:3b")
            print(f"then re-run: python scripts/live_model_check.py")
            print(f"Evidence written to {args.out} — send it back "
                  "either way.")
            return 0
        if not models:
            evidence["ollama"]["status"] = "no_models"
            evidence["results"] = {
                "grounded_answers": {"status": "not_run",
                                     "reason": "server has no models"},
                "reasoning_live_proposals": {"status": "not_run",
                                             "reason": "server has no models"},
            }
            _write(evidence, args.out)
            print("Ollama is running but has no models pulled.")
            print("Run:  ollama pull llama3.2:3b   then re-run this "
                  "script.")
            print(f"Evidence written to {args.out} — send it back "
                  "either way.")
            return 0
        model = _pick_model(models, args.model) or ""
        evidence["ollama"]["status"] = "ok"
        evidence["ollama"]["model_used"] = model
        if args.model and args.model not in models:
            evidence["ollama"]["model_note"] = (
                f"requested model {args.model!r} not in server list; "
                "the run will record the provider's verdict")

    print(f"Running live-model check (provider={args.provider}, "
          f"model={model or 'default'}) ...")
    results = {}
    print("  [1/4] grounded answers ...", flush=True)
    results["grounded_answers"] = task_grounded(
        args.provider, model, args.base_url, args.timeout)
    print("  [2/4] research control (fake corpus) ...", flush=True)
    results["research"] = task_research_control()
    print("  [3/4] reasoning with live proposals ...", flush=True)
    results["reasoning_live_proposals"] = task_reasoning_live(
        args.provider, model, args.base_url, args.timeout)
    if args.skip_catalog:
        results["catalog_ask"] = {"status": "skipped_by_flag"}
    else:
        print("  [4/4] catalog ask ...", flush=True)
        results["catalog_ask"] = task_catalog()
    evidence["results"] = results
    _write(evidence, args.out)

    g = results["grounded_answers"]
    if g.get("status") == "ran":
        print(f"Grounded answers: {g['grounded_hits']}/{g['queries']} "
              f"(model alone: {g['model_alone_hits']}/{g['queries']})")
    else:
        print(f"Grounded answers: not run ({g.get('reason', g.get('status'))})")
    r = results["reasoning_live_proposals"]
    if r.get("status") == "ran":
        print(f"Reasoning with live proposals: {r['completed']}/"
              f"{r['tasks']} completed")
    c = results["catalog_ask"]
    if c.get("status") == "ran":
        print(f"Catalog ask: {c['passed']}/{c['of']} passed "
              "(incl. abstention control)")
    print(f"Evidence written to {args.out} — send that file back.")
    return 0


def _write(evidence: dict, out: str) -> None:
    with open(out, "w", encoding="utf-8") as fh:
        json.dump(evidence, fh, indent=2)


if __name__ == "__main__":
    raise SystemExit(main())
