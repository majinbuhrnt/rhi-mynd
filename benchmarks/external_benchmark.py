"""External benchmark harness: LongMemEval-S retrieval vs SQLite FTS5 BM25.

Pre-registration: evidence/external_benchmark_bars.json (frozen 2026-12-13,
before any headline dataset download). Anti-rigging rules live there;
this module implements them exactly:

- one chunk = one session, identical chunk text for both systems
  ("Session date: <date>" + "<Role>: <content>" lines, verbatim);
- questions/answers/evidence IDs/category labels never ingested;
- fresh Mynd home / fresh SQLite DB per question instance;
- query = benchmark question verbatim, both systems, k=10;
- Mynd hit maps to a session iff fragment hash == content_hash(chunk);
  unmapped hits occupy their rank slot as non-gold and count against
  provenance completeness (no post-filtering);
- abstention questions excluded from Hit@k denominators, scored
  separately (Mynd abstains iff zero hits or all low_confidence).

Debug on synthetic data only: `python -m benchmarks.external_benchmark
--synthetic`. The headline dataset is downloaded once, hashed, stored
outside the repo, and first opened by this frozen harness via
`--dataset <path> --out <evidence.json>`.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import random
import re
import sqlite3
import statistics
import sys
import tempfile
import time

K = 10
BOOTSTRAP_SEED = 20261213
BOOTSTRAP_RESAMPLES = 10000
AUDIT_SEED = 20261213
AUDIT_SAMPLE = 20


# ---------------------------------------------------------------- chunks

def session_chunk(date: str, turns: list[dict]) -> str:
    lines = [f"Session date: {date}"]
    for turn in turns:
        role = str(turn.get("role", "")).strip().capitalize()
        content = str(turn.get("content", ""))
        lines.append(f"{role}: {content}")
    return "\n".join(lines)


def instance_chunks(inst: dict) -> list[dict]:
    """[{session_id, date, text}] from a LongMemEval instance.

    Reads ONLY haystack fields. Evidence IDs, answers, question type
    and per-turn has_answer flags are never touched here.
    """
    ids = inst["haystack_session_ids"]
    dates = inst["haystack_dates"]
    sessions = inst["haystack_sessions"]
    assert len(ids) == len(dates) == len(sessions), "haystack shape"
    return [{"session_id": str(sid), "date": str(date),
             "text": session_chunk(str(date), turns)}
            for sid, date, turns in zip(ids, dates, sessions)]


def is_abstention(inst: dict) -> bool:
    qtype = str(inst.get("question_type", ""))
    gold = inst.get("answer_session_ids") or []
    return "abstention" in qtype or len(gold) == 0


# ---------------------------------------------------------------- baseline

_TERM = re.compile(r"[A-Za-z0-9]+")


def fts5_query(question: str) -> str:
    """Verbatim question -> FTS5 MATCH string (syntax safety only).

    Alphanumeric terms, OR-joined, each quoted. No stemming, synonyms,
    stopword removal, or expansion beyond FTS5 defaults.
    """
    terms = _TERM.findall(question)
    return " OR ".join(f'"{t}"' for t in terms)


class BM25Baseline:
    """SQLite FTS5 BM25, one row per session chunk. The honest opponent."""

    def __init__(self, chunks: list[dict]):
        self.db = sqlite3.connect(":memory:")
        self.db.execute(
            "CREATE VIRTUAL TABLE docs USING fts5("
            "session_id UNINDEXED, date UNINDEXED, text)")
        self.db.executemany(
            "INSERT INTO docs (session_id, date, text) VALUES (?, ?, ?)",
            [(c["session_id"], c["date"], c["text"]) for c in chunks])
        self.db.commit()

    def query(self, question: str, k: int = K) -> list[str]:
        match = fts5_query(question)
        if not match:
            return []
        rows = self.db.execute(
            "SELECT session_id FROM docs WHERE docs MATCH ? "
            "ORDER BY bm25(docs) LIMIT ?", (match, k)).fetchall()
        return [r[0] for r in rows]

    def close(self):
        self.db.close()


# ---------------------------------------------------------------- mynd arm

def run_mynd_instance(inst: dict, chunks: list[dict],
                      ablation: bool = False) -> dict:
    """Fresh home, ingest chunks, ask verbatim question, map hits.

    Returns ranked session_ids (None for unmapped hits, rank slot
    kept), receipts per hit, ledger verify result, timings.
    """
    from rhi_mynd.api import MyndSession
    from rhi_mynd.memory import content_hash

    hash_to_chunk = {content_hash(c["text"]): c for c in chunks}
    with tempfile.TemporaryDirectory(prefix="mynd-bench-") as home:
        if ablation:
            with open(os.path.join(home, "config.json"), "w",
                      encoding="utf-8") as fh:
                json.dump({"sr_enabled": False,
                           "dense_retrieval": False}, fh)
        t0 = time.time()
        with MyndSession.open(home) as session:
            cfg = session.store.config()
            config_snapshot = {
                key: cfg.get(key) for key in (
                    "hybrid_retrieval", "dense_retrieval", "sr_enabled",
                    "rerank_enabled", "archive_recall")}
            config_snapshot["catalog_enabled"] = bool(
                (cfg.get("catalog") or {}).get("enabled"))
            for c in chunks:
                session.ingest(
                    c["text"], source=f"benchmark:{c['session_id']}")
            ingest_s = time.time() - t0
            # Ledger input seq per chunk hash, for receipts.
            input_seq = {}
            for entry in session.mind.ledger.entries():
                if entry["event"] == "input":
                    text = str((entry.get("data") or {}).get("text")
                               or "")
                    if text:
                        input_seq.setdefault(content_hash(text),
                                             int(entry["seq"]))
            t1 = time.time()
            hits = session.ask(inst["question"], k=K)
            query_s = time.time() - t1
            verify_ok, _ = session.mind.ledger.verify()
            home_bytes = sum(
                os.path.getsize(os.path.join(root, f))
                for root, _dirs, files in os.walk(home) for f in files)
    ranked, receipts = [], []
    for hit in hits:
        chunk = hash_to_chunk.get(hit["hash"])
        if chunk is None:
            ranked.append(None)
            receipts.append({"resolved": False, "hash": hit["hash"],
                             "low_confidence": bool(
                                 hit.get("low_confidence"))})
        else:
            ranked.append(chunk["session_id"])
            receipts.append({
                "resolved": True,
                "session_id": chunk["session_id"],
                "date": chunk["date"],
                "ledger_input_seq": input_seq.get(hit["hash"]),
                "hash": hit["hash"],
                "low_confidence": bool(hit.get("low_confidence")),
                "correction": hit.get("correction"),
            })
    return {"ranked": ranked, "receipts": receipts,
            "ledger_verify_ok": bool(verify_ok),
            "config": config_snapshot,
            "ingest_s": ingest_s, "query_s": query_s,
            "home_bytes": home_bytes}


def run_baseline_instance(inst: dict, chunks: list[dict]) -> dict:
    t0 = time.time()
    baseline = BM25Baseline(chunks)
    ingest_s = time.time() - t0
    t1 = time.time()
    ranked = baseline.query(inst["question"], k=K)
    query_s = time.time() - t1
    baseline.close()
    return {"ranked": ranked, "ingest_s": ingest_s, "query_s": query_s}


# ---------------------------------------------------------------- metrics

def hit_at(ranked: list, gold: set, k: int) -> float:
    return 1.0 if any(r in gold for r in ranked[:k]) else 0.0


def recall_at(ranked: list, gold: set, k: int) -> float:
    if not gold:
        return 0.0
    return len({r for r in ranked[:k] if r in gold}) / len(gold)


def reciprocal_rank(ranked: list, gold: set) -> float:
    for i, r in enumerate(ranked, start=1):
        if r in gold:
            return 1.0 / i
    return 0.0


def summarize(rows: list[dict], arm: str) -> dict:
    """rows: per-instance dicts with gold/abstention + arm results."""
    scored = [r for r in rows if not r["abstention"]]
    out = {"n_scored": len(scored)}
    for k in (1, 5, 10):
        out[f"hit@{k}"] = (statistics.fmean(
            hit_at(r[arm]["ranked"], r["gold"], k) for r in scored)
            if scored else None)
    out["recall@5"] = (statistics.fmean(
        recall_at(r[arm]["ranked"], r["gold"], 5) for r in scored)
        if scored else None)
    out["mrr"] = (statistics.fmean(
        reciprocal_rank(r[arm]["ranked"], r["gold"]) for r in scored)
        if scored else None)
    by_cat: dict[str, list[float]] = {}
    for r in scored:
        by_cat.setdefault(r["question_type"], []).append(
            hit_at(r[arm]["ranked"], r["gold"], 5))
    out["hit@5_by_category"] = {
        cat: {"n": len(v), "hit@5": statistics.fmean(v)}
        for cat, v in sorted(by_cat.items())}
    lat = sorted(r[arm]["query_s"] for r in rows)
    if lat:
        out["query_latency_s"] = {
            "median": statistics.median(lat),
            "p95": lat[min(len(lat) - 1,
                           math.ceil(0.95 * len(lat)) - 1)]}
    out["ingest_s_total"] = sum(r[arm]["ingest_s"] for r in rows)
    return out


def paired_bootstrap_ci(rows: list[dict], arm_a: str, arm_b: str,
                        resamples: int = BOOTSTRAP_RESAMPLES,
                        seed: int = BOOTSTRAP_SEED) -> dict:
    """95% CI on Hit@5 delta (arm_a - arm_b), paired by question."""
    scored = [r for r in rows if not r["abstention"]]
    deltas = [hit_at(r[arm_a]["ranked"], r["gold"], 5)
              - hit_at(r[arm_b]["ranked"], r["gold"], 5)
              for r in scored]
    if not deltas:
        return {"delta": None, "ci95": None, "n": 0}
    rng = random.Random(seed)
    means = []
    n = len(deltas)
    for _ in range(resamples):
        means.append(statistics.fmean(
            deltas[rng.randrange(n)] for _ in range(n)))
    means.sort()
    return {"delta": statistics.fmean(deltas),
            "ci95": [means[int(0.025 * resamples)],
                     means[int(0.975 * resamples) - 1]],
            "n": n, "resamples": resamples, "seed": seed}


def provenance_summary(rows: list[dict]) -> dict:
    total = resolved = 0
    for r in rows:
        for receipt in r["mynd"]["receipts"]:
            total += 1
            if (receipt["resolved"]
                    and receipt.get("ledger_input_seq") is not None):
                resolved += 1
    return {"hits_total": total, "hits_resolved_with_receipt": resolved,
            "completeness": (resolved / total) if total else None,
            "ledger_verify_all_ok": all(
                r["mynd"]["ledger_verify_ok"] for r in rows)}


def abstention_summary(rows: list[dict]) -> dict:
    abst = [r for r in rows if r["abstention"]]
    mynd_abstained = sum(
        1 for r in abst
        if not r["mynd"]["receipts"]
        or all(rec["low_confidence"] for rec in r["mynd"]["receipts"]))
    return {"n_abstention": len(abst),
            "mynd_abstained": mynd_abstained,
            "mynd_abstention_rate": (mynd_abstained / len(abst)
                                     if abst else None),
            "baseline_abstained": 0,
            "note": "baseline has no abstention mechanism; asymmetry "
                    "reported, not scored as a win by default"}


def judge_bar(rows: list[dict]) -> dict:
    """Apply the frozen bar. Returns verdict + the numbers behind it."""
    mynd = summarize(rows, "mynd")
    base = summarize(rows, "baseline")
    boot = paired_bootstrap_ci(rows, "mynd", "baseline")
    prov = provenance_summary(rows)
    delta = boot["delta"]
    prov_ok = (prov["completeness"] == 1.0
               and prov["ledger_verify_all_ok"])
    if delta is None or not prov_ok or delta < -0.02:
        verdict = "fail"
    elif delta >= 0.03 and boot["ci95"][0] > 0:
        verdict = "strong_pass"
    else:
        verdict = "pass"
    return {"verdict": verdict, "mynd_hit@5": mynd["hit@5"],
            "baseline_hit@5": base["hit@5"], "delta": delta,
            "bootstrap": boot, "provenance": prov,
            "bar": "pass: delta >= -0.02 and provenance 100%; "
                   "strong: delta >= +0.03, CI excludes 0, "
                   "provenance 100%"}


def tamper_check() -> dict:
    """Synthetic firing/non-firing chain check (provenance test 2).

    Ingest synthetic chunks into a throwaway home; untampered ledger
    verifies (non-firing), one flipped character in a copy of the
    ledger file is detected (firing).
    """
    import shutil
    from rhi_mynd.api import MyndSession
    from rhi_mynd.ledger import Ledger

    inst = synthetic_instances(n=1, sessions=4)[0]
    chunks = instance_chunks(inst)
    with tempfile.TemporaryDirectory(prefix="mynd-bench-") as home:
        with MyndSession.open(home) as session:
            for c in chunks:
                session.ingest(
                    c["text"], source=f"benchmark:{c['session_id']}")
            ledger_path = session.mind.ledger.path
            clean_ok, _ = session.mind.ledger.verify()
        tampered = os.path.join(home, "ledger-tampered.jsonl")
        shutil.copyfile(ledger_path, tampered)
        with open(tampered, "r+", encoding="utf-8") as fh:
            text = fh.read()
            # Flip one letter inside a string value so the file
            # stays valid JSON and detection is by hash chain.
            at = text.index("benchmark:") + len("benchmark:")
            flip = "x" if text[at] != "x" else "y"
            fh.seek(0)
            fh.write(text[:at] + flip + text[at + 1:])
        tampered_ok, fail_index = Ledger(tampered).verify()
    return {"untampered_verifies": bool(clean_ok),
            "tamper_detected": not tampered_ok,
            "tamper_fail_index": fail_index}


# ---------------------------------------------------------------- runner

def run_instances(instances: list[dict],
                  arms: tuple = ("baseline", "mynd", "ablation"),
                  progress: bool = False) -> list[dict]:
    rows = []
    for i, inst in enumerate(instances):
        chunks = instance_chunks(inst)
        row = {"question_id": inst.get("question_id"),
               "question_type": str(inst.get("question_type", "")),
               "gold": set(inst.get("answer_session_ids") or []),
               "abstention": is_abstention(inst)}
        if "baseline" in arms:
            row["baseline"] = run_baseline_instance(inst, chunks)
        if "mynd" in arms:
            row["mynd"] = run_mynd_instance(inst, chunks)
        if "ablation" in arms:
            row["ablation"] = run_mynd_instance(
                inst, chunks, ablation=True)
        rows.append(row)
        if progress:
            print(f"[{i + 1}/{len(instances)}] "
                  f"{row['question_id']}", file=sys.stderr)
    return rows


def evidence_packet(rows: list[dict], meta: dict) -> dict:
    packet = {"meta": meta, "judgement": judge_bar(rows),
              "abstention": abstention_summary(rows),
              "tamper_check": tamper_check()}
    for arm in ("baseline", "mynd", "ablation"):
        if rows and arm in rows[0]:
            packet[arm] = summarize(rows, arm)
    # Manual audit sample: seeded pick of resolved receipts.
    pool = [(r["question_id"], rec) for r in rows
            for rec in r["mynd"]["receipts"] if rec["resolved"]]
    rng = random.Random(AUDIT_SEED)
    packet["audit_sample"] = [
        {"question_id": qid, "receipt": rec}
        for qid, rec in rng.sample(pool, min(AUDIT_SAMPLE, len(pool)))]
    packet["per_instance"] = [{
        "question_id": r["question_id"],
        "question_type": r["question_type"],
        "gold": sorted(r["gold"]), "abstention": r["abstention"],
        **{arm: {"ranked": r[arm]["ranked"]}
           for arm in ("baseline", "mynd", "ablation") if arm in r},
    } for r in rows]
    return packet


# ---------------------------------------------------------------- synthetic

def synthetic_instances(n: int = 6, sessions: int = 12,
                        seed: int = 7) -> list[dict]:
    """LongMemEval-shaped synthetic data for harness debugging ONLY.

    Each instance hides one needle session with a unique fact among
    filler sessions; one instance is abstention-shaped. Never used
    for any reported number.
    """
    rng = random.Random(seed)
    filler = ("garden market travel family work school music book river "
              "mountain coffee winter summer friend health money house "
              "dog cat").split()
    instances = []
    for i in range(n):
        abstention = (i == n - 1)
        needle_at = rng.randrange(sessions)
        ids, dates, haystack = [], [], []
        for s in range(sessions):
            sid = f"syn-{i}-{s}"
            ids.append(sid)
            dates.append(f"2023/{1 + s % 12:02d}/{1 + s % 28:02d}")
            turns = []
            if s == needle_at and not abstention:
                turns.append({"role": "user", "content":
                              f"My zebra{i} is named Quokka{i} and "
                              f"lives in the blue barn."})
                turns.append({"role": "assistant",
                              "content": "What a memorable zebra."})
            for _ in range(6):
                turns.append({"role": "user", "content": " ".join(
                    rng.choices(filler, k=25)) + "."})
                turns.append({"role": "assistant", "content": " ".join(
                    rng.choices(filler, k=25)) + "."})
            haystack.append(turns)
        instances.append({
            "question_id": f"syn-q{i}",
            "question_type": ("abstention" if abstention
                              else "single-session-user"),
            "question": f"What is my zebra{i} named?",
            "answer": f"Quokka{i}",
            "haystack_session_ids": ids,
            "haystack_dates": dates,
            "haystack_sessions": haystack,
            "answer_session_ids": ([] if abstention
                                   else [ids[needle_at]]),
        })
    return instances


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--synthetic", action="store_true",
                        help="debug run on synthetic data only")
    parser.add_argument("--dataset",
                        help="headline dataset JSON (outside repo); "
                             "only after pre-registration commit + "
                             "final check")
    parser.add_argument("--out", help="evidence JSON output path")
    parser.add_argument("--no-ablation", action="store_true")
    args = parser.parse_args(argv)

    if args.synthetic:
        instances = synthetic_instances()
        meta = {"kind": "synthetic_debug_only",
                "note": "NOT a benchmark result; harness debugging"}
    elif args.dataset:
        with open(args.dataset, "rb") as fh:
            raw = fh.read()
        instances = json.loads(raw)
        meta = {"kind": "headline",
                "dataset_path": os.path.basename(args.dataset),
                "dataset_sha256": hashlib.sha256(raw).hexdigest(),
                "n_instances": len(instances)}
    else:
        parser.error("pass --synthetic or --dataset")

    arms = ("baseline", "mynd") if args.no_ablation else (
        "baseline", "mynd", "ablation")
    rows = run_instances(instances, arms=arms, progress=True)
    packet = evidence_packet(rows, meta)
    text = json.dumps(packet, indent=1, default=str)
    if args.out:
        with open(args.out, "w", encoding="utf-8") as fh:
            fh.write(text)
    print(json.dumps({"judgement": packet["judgement"],
                      "baseline_hit@5": packet["baseline"]["hit@5"],
                      "mynd_hit@5": packet["mynd"]["hit@5"],
                      "abstention": packet["abstention"]}, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
