"""Synthetic conversation-memory DEV corpus for retrieval work.

Written 2026-12-13 after the LongMemEval-S attempt-1 fail
(Hit@5 0.664 vs BM25 0.970, provenance 100%). This corpus is
the ONLY tuning surface for the retrieval fix lane: no
LongMemEval data or questions are read here. Instances mimic
the failure shapes named in the pre-registered risks, in
original synthetic wording:

- long natural questions whose content terms fall after the
  first 8 raw tokens (cue-cap stress);
- needle facts stated by the ASSISTANT (recommendations,
  explanations) as well as by the user;
- preference and knowledge-update needles;
- distractor sessions sharing topic vocabulary;
- session-sized chunks that rebirth pruning archives, so
  recall must work through cold storage.

Deterministic (seeded). Run: python -m
benchmarks.dev_conversation_retrieval [--n 48] [--workers 4]
"""
from __future__ import annotations

import argparse
import json
import random
import statistics
from concurrent.futures import ProcessPoolExecutor

from benchmarks.external_benchmark import (
    BM25Baseline, hit_at, instance_chunks, recall_at,
    reciprocal_rank, run_mynd_instance)

TOPICS = [
    ("kayak", "river", "paddle"), ("sourdough", "starter", "flour"),
    ("telescope", "nebula", "lens"), ("marathon", "training", "shoes"),
    ("bonsai", "pruning", "soil"), ("violin", "strings", "rosin"),
    ("aquarium", "filter", "coral"), ("camping", "tent", "lantern"),
    ("photography", "aperture", "tripod"), ("gardening", "tomatoes", "mulch"),
    ("chess", "opening", "endgame"), ("cycling", "gears", "helmet"),
]
NAMES = ["Marisol", "Fenwick", "Alder", "Priya", "Tomas", "Ines",
         "Callum", "Odette", "Rurik", "Selma", "Ambrose", "Nadia"]
PLACES = ["Cedar Falls", "Port Ellery", "Kestrel Bay", "Mount Sable",
          "Juniper Flats", "Harbor Linde", "Vesper Hollow", "Stonebridge"]
FILLER = ("we talked about the weather and weekend plans and how the "
          "week had gone at work and home and what to cook for "
          "dinner and whether the car needed looking at soon").split()


def _filler_turns(rng, topic, n=6):
    turns = []
    for i in range(n):
        words = rng.choices(FILLER, k=22) + list(topic)
        rng.shuffle(words)
        turns.append({"role": "user" if i % 2 == 0 else "assistant",
                      "content": " ".join(words) + "."})
    return turns


def dev_instances(n=48, sessions=36, seed=20261213):
    rng = random.Random(seed)
    kinds = ["assistant_fact", "user_fact", "preference", "update"]
    instances = []
    for i in range(n):
        kind = kinds[i % len(kinds)]
        topic = TOPICS[i % len(TOPICS)]
        name = NAMES[i % len(NAMES)]
        place = PLACES[(i * 3) % len(PLACES)]
        code = f"{topic[0]}-{100 + i}"
        needle_at = rng.randrange(sessions)
        ids, dates, haystack = [], [], []
        for s in range(sessions):
            sid = f"dev-{i}-{s}"
            ids.append(sid)
            dates.append(f"2024/{1 + s % 12:02d}/{1 + s % 28:02d}")
            turns = _filler_turns(rng, topic)
            if s != needle_at and s % 3 == 0:
                # Hard distractor: same topic, different person,
                # place, and model code.
                turns.insert(2, {"role": "assistant", "content":
                    f"For a {topic[0]} project, one option is the "
                    f"{topic[0]}-{700 + s} from "
                    f"{NAMES[(i + s) % len(NAMES)]} over in "
                    f"{PLACES[(i + s) % len(PLACES)]}; its "
                    f"{topic[1]} handling suits some setups."})
            if s == needle_at:
                if kind == "assistant_fact":
                    turns.insert(3, {"role": "assistant", "content":
                        f"For your {topic[0]} project, the model I "
                        f"recommend is the {code} from {name} over in "
                        f"{place}; its {topic[1]} handling is why it "
                        f"suits your setup better than the others we "
                        f"discussed at length earlier this spring."})
                elif kind == "user_fact":
                    turns.insert(3, {"role": "user", "content":
                        f"Just so it is written down somewhere, my "
                        f"{topic[0]} is the {code} that {name} gave me "
                        f"when we met in {place} last autumn."})
                elif kind == "preference":
                    turns.insert(3, {"role": "user", "content":
                        f"I keep coming back to the same taste: for "
                        f"{topic[0]} work I strongly prefer the {code} "
                        f"style that {name} showed me in {place}, "
                        f"nothing else feels right to me."})
                else:  # update: needle is the newer statement
                    turns.insert(3, {"role": "user", "content":
                        f"Update on the {topic[0]} situation: I moved "
                        f"from {place} and now keep the {code} at "
                        f"{name}'s place instead, that is the current "
                        f"arrangement going forward from now on."})
            haystack.append(turns)
        long_prefix = ("I was thinking back over our earlier "
                       "conversations together and trying to remember "
                       "the details properly, so could you remind me: ")
        if kind == "assistant_fact":
            q = (long_prefix + f"which {topic[0]} model did you "
                 f"recommend for my project, and who was it from?")
        elif kind == "user_fact":
            q = (long_prefix + f"what {topic[0]} do I have, and who "
                 f"gave it to me and where?")
        elif kind == "preference":
            q = (long_prefix + f"what style of {topic[0]} do I "
                 f"prefer, the one {name} showed me?")
        else:
            q = (long_prefix + f"where do I keep the {topic[0]} "
                 f"now, after the update I mentioned?")
        instances.append({
            "question_id": f"dev-q{i}", "question_type": kind,
            "question": q, "answer": code,
            "haystack_session_ids": ids, "haystack_dates": dates,
            "haystack_sessions": haystack,
            "answer_session_ids": [ids[needle_at]]})
    return instances


def _run_one(inst):
    chunks = instance_chunks(inst)
    base = BM25Baseline(chunks)
    ranked_base = base.query(inst["question"], k=10)
    base.close()
    mynd = run_mynd_instance(inst, chunks)
    gold = set(inst["answer_session_ids"])
    return {"kind": inst["question_type"],
            "base_ranked": ranked_base, "mynd_ranked": mynd["ranked"],
            "gold": gold, "receipts": mynd["receipts"],
            "verify": mynd["ledger_verify_ok"]}


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--n", type=int, default=48)
    p.add_argument("--workers", type=int, default=4)
    p.add_argument("--out")
    args = p.parse_args(argv)
    instances = dev_instances(n=args.n)
    if args.workers > 1:
        with ProcessPoolExecutor(max_workers=args.workers) as ex:
            rows = list(ex.map(_run_one, instances))
    else:
        rows = [_run_one(i) for i in instances]
    def summ(key):
        return {f"hit@{k}": round(statistics.fmean(
                    hit_at(r[key], r["gold"], k) for r in rows), 4)
                for k in (1, 5, 10)} | {
                "recall@5": round(statistics.fmean(
                    recall_at(r[key], r["gold"], 5) for r in rows), 4),
                "mrr": round(statistics.fmean(
                    reciprocal_rank(r[key], r["gold"]) for r in rows), 4),
                "avg_hits": round(statistics.fmean(
                    len(r[key]) for r in rows), 2)}
    by_kind = {}
    for kind in sorted({r["kind"] for r in rows}):
        sub = [r for r in rows if r["kind"] == kind]
        by_kind[kind] = {
            "n": len(sub),
            "mynd_hit@5": round(statistics.fmean(
                hit_at(r["mynd_ranked"], r["gold"], 5) for r in sub), 4),
            "base_hit@5": round(statistics.fmean(
                hit_at(r["base_ranked"], r["gold"], 5) for r in sub), 4)}
    total = sum(len(r["receipts"]) for r in rows)
    resolved = sum(1 for r in rows for rec in r["receipts"]
                   if rec["resolved"]
                   and rec.get("ledger_input_seq") is not None)
    result = {"corpus": "synthetic_dev_conversation_v1",
              "n": len(rows), "baseline": summ("base_ranked"),
              "mynd": summ("mynd_ranked"), "by_kind": by_kind,
              "provenance": {"hits": total, "resolved": resolved,
                             "completeness": resolved / total if total else None,
                             "ledger_verify_all_ok": all(r["verify"] for r in rows)}}
    text = json.dumps(result, indent=1)
    print(text)
    if args.out:
        with open(args.out, "w", encoding="utf-8") as fh:
            fh.write(text + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
