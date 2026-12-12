# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
"""Retrieval QA probes (evidence generation).

Runs the hybrid retrieval probe set — phase 1 gates plus phase 2
dense-organ probes — and writes evidence/retrieval_qa_v<ver>.json.
Each probe is a firing/non-firing check against the real pipeline
(direct memory+ledger, no ingest pulses). Exit 1 if any probe
fails, so this doubles as a release gate.
"""
import json
import math
import os
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from rhi_mynd import retrieval  # noqa: E402
from rhi_mynd.embed import (EmbedError, EmbeddingService,  # noqa: E402
                            HashEmbedder, OrganEnvelope,
                            validate_actor)
from rhi_mynd.ledger import Ledger  # noqa: E402
from rhi_mynd.memory import SymbolicMemory, tokenize  # noqa: E402
from rhi_mynd.version import __version__  # noqa: E402

AXES = [
    {"harbor", "lighthouse", "ships", "ship", "fog", "beacon",
     "vessel", "mist", "guides"},
    {"backup", "code", "vault", "archive", "restores"},
    {"confidence", "evidence", "checked", "checker", "source"},
    {"revenue", "quarterly", "report", "growth", "expenses"},
]

FRAGMENTS = [
    "the harbor lighthouse guides ships through the fog",
    "quarterly revenue report shows growth in the spring quarter",
    "confidence rises when evidence is checked twice",
    "exception: confidence stays low when the checker shares "
    "the same source",
    "rare backup code ZX-9917 restores the archive vault",
    "beacon vessel mist are three words in a list",
]


class FakeModelEmbedder:
    id = "fake:qa-emb@r1"

    def embed(self, text):
        toks = set(text.lower().replace(":", " ").split())
        vec = [float(len(toks & axis)) for axis in AXES] + [0.1]
        norm = math.sqrt(sum(v * v for v in vec)) or 1.0
        return [v / norm for v in vec]

    def embed_batch(self, texts):
        return [self.embed(t) for t in texts]


class DownEmbedder:
    id = "fake:down@r1"

    def embed(self, text):
        raise EmbedError("unreachable", "down (qa)")

    def embed_batch(self, texts):
        raise EmbedError("unreachable", "down (qa)")


def _direct(config=None, service=None, fragments=FRAGMENTS):
    memory = SymbolicMemory()
    fd, path = tempfile.mkstemp(suffix=".jsonl")
    os.close(fd)
    os.unlink(path)
    ledger = Ledger(path)
    for text in fragments:
        ledger.append("input", {"kind": "text", "text": text})
        memory.add(text)
    cfg = {"hybrid_retrieval": True}
    cfg.update(config or {})
    hybrid = retrieval.hybrid_config_from(cfg)
    svc = service if service is not None else EmbeddingService(
        FakeModelEmbedder())
    svc._ledger_getter = lambda: ledger

    def ask(query, k=3, with_dense=True):
        trace = {}
        dense = ({"service": svc, "query_text": query}
                 if with_dense else None)
        hits = retrieval.answering_candidates_hybrid(
            memory, ledger, list(tokenize(query))[:8],
            query_text=query, k=k, hybrid=hybrid, trace=trace,
            dense=dense)
        return [f.text for f, _a in hits], trace

    return ask, ledger


def probes():
    out = []

    def probe(name, ok):
        out.append({"probe": name, "ok": bool(ok)})

    ask, _ = _direct()
    hits, trace = ask("lighthouse guides ships fog")
    probe("lexical_union_admits", "lighthouse" in hits[0])
    hits, _ = ask("what is backup code ZX-9917 for")
    probe("protection_anchor_leads", "ZX-9917" in hits[0])
    hits, _ = ask("when does confidence not rise as usual")
    probe("exception_gate_fires_exception_query",
          "exception" in hits[0])
    hits, trace = ask("what usually happens with confidence")
    probe("exception_gate_silent_general_query", "rises" in hits[0])
    probe("dense_channel_admits_paraphrase",
          "dense" in trace["channels"])
    hits, trace = ask("beacon vessel mist", k=5)
    probe("dense_gate_component_positive", any(
        c["gate_components"]["dense"] > 0
        for c in trace["candidates"]))
    probe("dense_trace_actor_attributed",
          trace["dense"].get("actor") == "host"
          and trace["dense"].get("status") == "ok")

    ask_off, _ = _direct(config={"hybrid_dense_weight": 0.0})
    _hits, trace_off = ask_off("beacon vessel mist", k=5)
    probe("dense_weight_ablation_zeroes_term", all(
        c["gate_components"]["dense"] == 0.0
        for c in trace_off["candidates"]))

    cfg = retrieval.hybrid_config_from({
        "hybrid_retrieval": True, "hybrid_sr_weight": 0.3,
        "hybrid_rerank_blend": 0.5})
    probe("sr_rerank_weights_forced_zero",
          cfg["weights"]["sr_weight"] == 0.0
          and cfg["weights"]["rerank_blend"] == 0.0)

    # Organ absent (hash): phase-1 behavior, dense absent in trace.
    ask_hash, _ = _direct(service=EmbeddingService(HashEmbedder()))
    _hits, trace_hash = ask_hash("beacon vessel mist", k=5)
    probe("organ_absent_phase1", trace_hash["dense"]["status"]
          in ("absent", "fallback")
          and "dense" not in trace_hash["channels"])

    # Organ down: fallback traced, ordering = no-dense ordering.
    ask_down, ledger_down = _direct(
        service=EmbeddingService(DownEmbedder()))
    hits_down, trace_down = ask_down("lighthouse guides ships fog")
    ask_plain, _ = _direct()
    hits_plain, _ = ask_plain("lighthouse guides ships fog",
                              with_dense=False)
    probe("organ_down_fallback_identical", hits_down == hits_plain
          and trace_down["dense"]["status"] == "fallback")
    fallbacks = [e["data"] for e in ledger_down.entries()
                 if e["event"] == "embed_fallback"]
    probe("organ_down_fallback_ledgered_actor",
          bool(fallbacks) and fallbacks[0].get("actor") == "host")

    # Rome envelope + actor forgery.
    env = OrganEnvelope("ok", value=1, actor="owner")
    probe("envelope_single_status", env.ok
          and env.ledger_dict()["actor"] == "owner")
    try:
        validate_actor("owner,loop")
        forged_refused = False
    except EmbedError:
        forged_refused = True
    probe("actor_forgery_refused", forged_refused)

    # Deterministic replay: two fresh direct pipelines, same asks.
    ask_a, _ = _direct()
    ask_b, _ = _direct()
    queries = ["beacon vessel mist", "lighthouse guides ships fog",
               "what is backup code ZX-9917 for"]
    probe("deterministic_replay",
          [ask_a(q, k=5)[0] for q in queries]
          == [ask_b(q, k=5)[0] for q in queries])
    return out


def main():
    results = probes()
    version_tag = __version__.replace(".", "")
    path = os.path.join(os.path.dirname(__file__), "..", "evidence",
                        f"retrieval_qa_v{version_tag}.json")
    payload = {"schema": "rhi-mynd/retrieval-qa@1",
               "version": __version__, "probes": results,
               "passed": sum(1 for p in results if p["ok"]),
               "total": len(results)}
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(payload, fh, indent=1)
    for p in results:
        print(("PASS" if p["ok"] else "FAIL"), p["probe"])
    print(f"{payload['passed']}/{payload['total']} -> {path}")
    return 0 if payload["passed"] == payload["total"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
