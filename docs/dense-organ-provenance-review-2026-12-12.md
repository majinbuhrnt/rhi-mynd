# Dense organ embedder license/provenance review — Phase 2 gate

Date: 2026-12-12. Spec: mynd-hybrid-retrieval-sr-spec-2026-12-11.md
§11 phase 2 gate + §12 decision 1 (Qwen3-Embedding-0.6B primary,
BGE-m3 named fallback if provenance review fails).

## Candidate: Qwen/Qwen3-Embedding-0.6B

- **License: Apache-2.0** (model card front matter, read from the
  local HF cache snapshot `97b0c614be4d77ee51c0cef4e5f07c00f9eb65b3`).
  Permits use, modification, and redistribution with attribution
  and license notice. Mynd does not redistribute the weights: the
  organ is owner-configured and owner-fetched (Ollama/HF), and the
  core package stays stdlib-only with no torch.
- **Base model:** Qwen/Qwen3-0.6B-Base (card `base_model` field),
  also Apache-2.0. Architecture Qwen3ForCausalLM, 28 layers,
  hidden 1024, embedding dim up to 1024, 32k context.
- **Training-data provenance: undisclosed.** The card describes
  the series as proprietary and gives no training corpus, data
  license, or decontamination statement. This is recorded as a
  limit, not hidden: Mynd makes no claim that depends on the
  training data. The organ only proposes candidates; deterministic
  gates decide, protections outrank it, and every dense admission
  is traced with the organ id. The pre-registered bar is measured
  on Mynd's own frozen corpus, not the vendor's benchmarks.
- **Operational posture:** loopback-first organ protocol
  (allowlist, loopback http / https otherwise, timeout, hash
  fallback). No query or fragment text leaves the machine in the
  default posture. Embedder id carries model revision
  (`ollama:<model>@<rev>`) so vectors from different revisions are
  never compared.

## Fallback: BAAI/bge-m3

- **License: MIT** (model card front matter, local cache).
  Paper: arXiv 2402.03216. Training data partially described in
  the paper (multilingual corpora + synthetic data); provenance
  stronger on paper than Qwen's, measured performance inside
  Mynd's ask weaker (phase 0/benchmark: Hit@1 0.783 vs Qwen
  0.819; doc encode median 599 ms vs 222 ms).
- Swap is a config change (`embed_model`), not a rebuild; the
  same-embedder rule forces re-attach of fragment vectors.

## Verdict

**Qwen3-Embedding-0.6B passes the license review** (Apache-2.0,
no redistribution by Mynd, owner-fetched organ). Training-data
provenance is undisclosed and stays on the record as a stated
limit; it does not fail the gate because no Mynd claim rests on
it and the organ is optional, local, and gate-subordinate. If B
judges undisclosed training data disqualifying, BGE-m3 (MIT) is
the named fallback and the swap is config-only. B can overturn.
