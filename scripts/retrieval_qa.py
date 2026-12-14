# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
"""Retrieval QA probes (evidence generation).

Runs the hybrid retrieval probe set — phase 1 gates, phase 2
dense-organ probes, phase 3 selective-rerank probes, phase 4
SR probes — and writes
evidence/retrieval_qa_v<ver>.json.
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
from rhi_mynd.rerank import NullReranker, RerankService  # noqa: E402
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
    "the harbor beacon guides vessels through the mist",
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


class KeywordReranker:
    id = "fake:qa-rerank@r1"

    def __init__(self, boosts):
        self.boosts = boosts
        self.calls = 0

    def score(self, query, texts):
        self.calls += 1
        return [sum(v for w, v in self.boosts.items() if w in t)
                for t in texts]


def _direct(config=None, service=None, fragments=FRAGMENTS,
            rerank_service=None):
    memory = SymbolicMemory()
    fd, path = tempfile.mkstemp(suffix=".jsonl")
    os.close(fd)
    os.unlink(path)
    ledger = Ledger(path)
    for text in fragments:
        ledger.append("input", {"kind": "text", "text": text})
        memory.add(text)
    cfg = {"hybrid_retrieval": True, "rerank_enabled": True}
    cfg.update(config or {})
    hybrid = retrieval.hybrid_config_from(cfg)
    svc = service if service is not None else EmbeddingService(
        FakeModelEmbedder())
    svc._ledger_getter = lambda: ledger
    rsvc = rerank_service if rerank_service is not None \
        else RerankService(NullReranker())
    rsvc._ledger_getter = lambda: ledger

    def ask(query, k=3, with_dense=True, with_rerank=True):
        trace = {}
        dense = ({"service": svc, "query_text": query}
                 if with_dense else None)
        rerank = ({"service": rsvc, "query_text": query}
                  if with_rerank else None)
        hits = retrieval.answering_candidates_hybrid(
            memory, ledger, list(tokenize(query))[:8],
            query_text=query, k=k, hybrid=hybrid, trace=trace,
            dense=dense, rerank=rerank)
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
        "rerank_blend": 99})
    probe("sr_capped_rerank_blend_clamped",
          cfg["weights"]["sr_weight"] == 0.3
          and cfg["weights"]["rerank_blend"] == 0.5)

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

    # Phase 3 selective rerank probes.
    rr = KeywordReranker({"beacon": 10.0})
    ask_rr, ledger_rr = _direct(
        rerank_service=RerankService(rr))
    hits_rr, trace_rr = ask_rr("harbor guides", k=3)
    probe("rerank_trigger_fires_and_reorders",
          trace_rr["rerank"]["fired"]
          and bool(trace_rr["rerank"]["trigger"])
          and "beacon" in hits_rr[0])
    calls_before = rr.calls
    _h, trace_nt = ask_rr("backup code ZX-9917 restores archive vault", k=3)
    probe("rerank_no_trigger_no_call",
          not trace_nt["rerank"]["fired"]
          and rr.calls == calls_before)
    _h2, trace_cache = ask_rr("harbor guides", k=3)
    probe("rerank_cache_hits_counted",
          trace_cache["rerank"]["cache_hits"]
          == trace_cache["rerank"]["pool_size"]
          and rr.calls == calls_before)
    # Absent organ = phase-2 ordering, fallback ledgered once.
    ask_abs, ledger_abs = _direct()
    plain_abs, _ = ask_abs("harbor guides", k=3,
                           with_rerank=False)
    hits_abs, trace_abs = ask_abs("harbor guides", k=3)
    ask_abs("harbor guides", k=3)
    fallbacks_abs = [e for e in ledger_abs.entries()
                     if e["event"] == "rerank_fallback"]
    probe("rerank_absent_phase2_fallback_once",
          hits_abs == plain_abs
          and trace_abs["rerank"]["reason_class"] == "no_organ"
          and len(fallbacks_abs) == 1)
    # Truth gate outranks a lure-loving reranker; gates-off
    # control flips to the lure.
    lure = KeywordReranker({"rises": 100.0, "exception": -100.0})
    ask_lure, _ll = _direct(config={"rerank_blend": 0.5},
                            rerank_service=RerankService(lure))
    hits_lure, _tl = ask_lure("when does confidence not rise",
                              k=3)
    probe("rerank_truth_gate_outranks_lure",
          "exception" in hits_lure[0])
    lure2 = KeywordReranker({"rises": 100.0, "exception": -100.0})
    ask_off2, _lo = _direct(
        config={"rerank_blend": 0.5,
                "retrieval_truth_gates": False},
        rerank_service=RerankService(lure2))
    hits_off2, _to = ask_off2("when does confidence not rise",
                              k=3)
    probe("rerank_gates_off_control_lure_wins",
          "rises" in hits_off2[0])

    # Phase 4 SR probes.
    chain = [
        "in sequence 0 stage 0 is seed following the stage before",
        "in sequence 0 stage 1 is sprout following the stage before",
        "in sequence 0 stage 2 is stem following the stage before",
        "in sequence 0 stage 3 is bloom following the stage before",
        "harbor lighthouse guides ships through fog",
    ]
    ask_sr, _lsr = _direct(config={"sr_enabled": True},
                           fragments=chain)
    _h, trace_sr = ask_sr("in sequence 0 what stage follows seed", k=5)
    probe("sr_channel_live_and_scored",
          trace_sr["sr"]["status"] == "live"
          and "sr" in trace_sr["channels"]
          and any(c["gate_components"]["sr"] > 0
                  for c in trace_sr["candidates"]))
    ask_shadow, _lsh = _direct(
        config={"sr_enabled": True, "sr_weight": 0.0},
        fragments=chain)
    hits_shadow, trace_shadow = ask_shadow(
        "in sequence 0 what stage follows seed", k=5)
    ask_off_sr, _lof = _direct(config={"sr_enabled": False},
                               fragments=chain)
    hits_off_sr, trace_off_sr = ask_off_sr(
        "in sequence 0 what stage follows seed", k=5)
    probe("sr_shadow_admits_nothing_ordering_phase2",
          trace_shadow["sr"]["status"] == "shadow"
          and "sr" not in trace_shadow["channels"]
          and hits_shadow == hits_off_sr)
    probe("sr_off_traced_disabled",
          trace_off_sr["sr"]["status"] == "disabled"
          and "sr" not in trace_off_sr["channels"])
    ask_refused, _lrf = _direct(
        config={"sr_enabled": True, "sr_mode": "random"},
        fragments=chain)
    _h, trace_refused = ask_refused("in sequence 0 seed", k=3)
    hits_promo, trace_promo = ask_sr(
        "in sequence 0 what stage follows seed", k=5)
    probe("sr_continuation_promotion_lifts_successor",
          trace_promo["sr"]["continuation_intent"]
          and trace_promo["sr"]["promotion"] is not None
          and "sprout" in hits_promo[0])
    _h, trace_fact = ask_sr("harbor lighthouse guides ships fog",
                            k=3)
    probe("sr_component_gated_off_without_intent",
          not trace_fact["sr"]["continuation_intent"]
          and trace_fact["sr"]["promotion"] is None
          and all(c["gate_components"]["sr"] == 0.0
                  for c in trace_fact["candidates"]))
    probe("sr_lesion_refused_without_evaluation_mode",
          trace_refused["sr"]["status"]
          == "refused_lesion_without_evaluation_mode")

    # Correction propagation probes (v1.10.0): flagged dependent
    # takes the correction penalty, correction gate demotes it
    # below the correcting fragment, unflagged control unaffected.
    from rhi_mynd.memory import content_hash as _ch
    _old = "the harbor lighthouse flashes amber at night"
    _new = "the harbor lighthouse flashes white at night"
    _dep = "because the harbor lighthouse flashes amber ships steer by it"
    ask_corr, _lcorr = _direct(fragments=[_old, _new, _dep])
    # Reach the memory through a fresh direct build instead:
    _mem = SymbolicMemory()
    _fd, _path = tempfile.mkstemp(suffix=".jsonl")
    os.close(_fd); os.unlink(_path)
    _led = Ledger(_path)
    for _t in (_old, _new, _dep):
        _led.append("input", {"kind": "text", "text": _t})
        _mem.add(_t)
    _dep_frag = _mem.get(_ch(_dep))
    _dep_frag.provenance = {"correction_propagation": {
        "source_hash": _ch(_old), "correcting_hash": _ch(_new),
        "relation": "depends_on", "depth": 1,
        "trigger": "owner_correction"}}
    _dep_frag.contested = True
    _hybrid = retrieval.hybrid_config_from(
        {"hybrid_retrieval": True})
    _trace = {}
    _hits = retrieval.answering_candidates_hybrid(
        _mem, _led,
        list(tokenize("harbor lighthouse flashes amber ships steer"))[:8],
        query_text="harbor lighthouse flashes amber ships steer",
        k=3, hybrid=_hybrid, trace=_trace)
    probe("correction_gate_corrected_fact_leads",
          "white" in _hits[0][0].text
          and any(g["rule"] == "correction"
                  for g in _trace["gates_fired"]))
    probe("correction_penalty_and_trace_flag",
          any(c["gate_components"]["correction"] < 0
              and c["correction"] for c in _trace["candidates"])
          and all(c["gate_components"]["correction"] == 0.0
                  for c in _trace["candidates"]
                  if not c["correction"]))

    # Archive recall (v1.12.0 retention): archived fragment
    # admitted only via archive channel, flagged + penalized;
    # archive_recall off excludes it entirely.
    _amem = SymbolicMemory()
    _fd, _path = tempfile.mkstemp(suffix=".jsonl")
    os.close(_fd); os.unlink(_path)
    _aled = Ledger(_path)
    for _t in ("the lighthouse guides ships through storms",
               "the lighthouse guides ships through fog"):
        _aled.append("input", {"kind": "text", "text": _t})
        _amem.add(_t)
    _arch = _amem.get(_ch("the lighthouse guides ships through fog"))
    _arch.archived = True
    _atrace = {}
    _ahits = retrieval.answering_candidates_hybrid(
        _amem, _aled, list(tokenize("lighthouse guides ships"))[:8],
        query_text="lighthouse guides ships", k=5,
        hybrid=_hybrid, trace=_atrace)
    probe("archive_channel_admits_flagged_penalized",
          _ahits[0][0].text.endswith("storms")
          and any(c["hash"] == _arch.hash and c["archived"]
                  and c["gate_components"]["archive"] < 0
                  and "archive" in c["channels"]  # v2.0.6: may also carry protection (anchor)
                  for c in _atrace["candidates"]))
    _hybrid_off = retrieval.hybrid_config_from(
        {"hybrid_retrieval": True, "archive_recall": False})
    _ahits_off = retrieval.answering_candidates_hybrid(
        _amem, _aled, list(tokenize("lighthouse guides ships"))[:8],
        query_text="lighthouse guides ships", k=5,
        hybrid=_hybrid_off, trace={})
    probe("archive_recall_off_excludes_archived",
          all(f.hash != _arch.hash for f, _a in _ahits_off))


    # 2.0 probes: elicitation tightness, self-diff sourcing,
    # consolidation summary provenance.
    from rhi_mynd.elicitation import decide_elicitation, new_state
    from rhi_mynd.selfdiff import build_self_diff
    probe("elicitation_confident_never_fires",
          decide_elicitation(
              {"hits": [{"hash": "a", "text": "x is y",
                         "canon": True}],
               "question": "what is x"},
              state=new_state()) is None)
    probe("elicitation_contested_fires",
          decide_elicitation(
              {"hits": [{"hash": "a", "text": "x is y",
                         "contested": True}],
               "question": "what is x"},
              state=new_state()) is not None)
    _sd = build_self_diff([
        {"seq": 0, "event": "owner_teaching",
         "data": {"text": "the dock is pier nine"}},
        {"seq": 1, "event": "pulse", "data": {}}], since_seq=-1)
    probe("self_diff_sourced_plain_words",
          len(_sd["lines"]) == 1
          and _sd["changes"][0]["seq"] == 0)
    from rhi_mynd import compaction as _comp
    _cmem = SymbolicMemory()
    for _t in ("the ferry dock gate opens at dawn",
               "the ferry dock gate closes at dusk",
               "the ferry dock gate keeper is Mara"):
        _f = _cmem.add(_t)
        _f.archived = True
    _crep = _comp.consolidate_archived(_cmem, confirm=True)
    _summaries = [f for f in _cmem.fragments()
                  if f.kind == "summary"]
    probe("consolidation_summary_provenance_complete",
          bool(_summaries)
          and len((_summaries[0].provenance or {})
                  .get("summary_of") or []) == 3)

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
