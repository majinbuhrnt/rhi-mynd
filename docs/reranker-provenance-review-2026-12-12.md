# Reranker license/provenance review — Phase 3 gate

Date: 2026-12-12. Spec: mynd-hybrid-retrieval-sr-spec-2026-12-11.md
§11 phase 3 gate + §12 decision 2 (Qwen3-Reranker-0.6B primary;
BGE reranker v2-m3 only if phase-3 latency fails the bar, and only
with section 7 truth gates active).

## Candidate: Qwen/Qwen3-Reranker-0.6B

- **License: Apache-2.0** (model card front matter, read from the
  local HF cache snapshot `e61197ed45024b0ed8a2d74b80b4d909f1255473`).
  Permits use, modification, and redistribution with attribution
  and license notice. Mynd does not redistribute the weights: the
  reranker is an owner-configured, owner-fetched organ behind the
  loopback HTTP protocol, and the core package stays stdlib-only
  with no torch, ever.
- **Base model:** Qwen/Qwen3-0.6B-Base (card `base_model` field),
  also Apache-2.0. Architecture: 28 layers, 32k context, text
  reranking (cross-encoder style scoring of query/fragment pairs).
- **Training-data provenance: undisclosed.** Same posture as the
  embedding organ (docs/dense-organ-provenance-review-2026-12-12.md):
  the card describes the series as proprietary and gives no
  training corpus, data license, or decontamination statement.
  Recorded as a limit, not hidden. No Mynd claim depends on the
  training data: the reranker only reorders inside the
  gate-ranked shortlist pool, never admits candidates, and the
  protection floor + post-rank truth gates outrank it. The
  pre-registered bar is measured on Mynd's own frozen corpus, not
  the vendor's benchmarks. The gates-off control run exists
  precisely to show the deterministic gate, not the model, does
  the false-gist work.
- **Operational posture:** selective trigger only (spec §6.1),
  pool top-8 interactive (top-20 deep flag), 3,000 ms deadline,
  score cache by (query_hash, fragment_hash, reranker_id),
  loopback-first organ protocol (allowlist, loopback http /
  https otherwise, timeout, gate-ranking fallback ledgered once
  per session per reason class). No query or fragment text leaves
  the machine in the default posture. Reranker id carries model
  revision so cached scores from different revisions are never
  mixed. With no organ configured, answering is exactly phase 2.

## Fallback: BAAI/bge-reranker-v2-m3

- **License: not verified in this review** (the cached snapshot
  `953dc6f6f85a1b2dbfca4c34a2796e7dde08d41e` carries no model card;
  verify the card license before any use). Allowed only if phase-3
  latency on the owner's machine fails the bar, and only with
  section 7 gates active: in the 2026-12-11 benchmark, BGE
  reranking put the false-gist lure at top-1 on 1/4 probes where
  Qwen reranking kept lure 0/4.
- Swap is a config change (`rerank_model`), not a rebuild; the
  score cache is keyed by reranker id, so stale scores from the
  other model are never served.

## Verdict

**Qwen3-Reranker-0.6B passes the license review** (Apache-2.0, no
redistribution by Mynd, owner-fetched organ). Training-data
provenance is undisclosed and stays on the record as a stated
limit; it does not fail the gate because no Mynd claim rests on
it and the organ is optional, local, selective, and
gate-subordinate. If B judges undisclosed training data
disqualifying, BGE reranker v2-m3 is the named fallback under
the latency + gates conditions above. B can overturn.
