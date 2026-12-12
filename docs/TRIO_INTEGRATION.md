# Trio integration — RHI Mynd, The Sitting (formerly RCAP), 15D

The trio has one job split three ways:

- **RHI Mynd produces the record.** It runs locally, keeps symbolic
  memory, and writes a hash-chained ledger of inputs, retrievals,
  goals, emissions, gate decisions, collapses, rebirths, and canons.
- **The Sitting elicits the record.** RCAP300 is the assessment instrument:
  questions and examination lenses that draw out evidence a reviewer
  can inspect instead of trusting a self-description.
- **15D scores the record.** 15D v3 is the fifteen-dimension frame for
  reading symbolic cognition across humans and machines.

The brain never scores itself. RHI Mynd can expose ledger evidence and
candidate dimension inputs, but assessment and scoring stay outside the
brain until the gates below are lifted by B.

## Repo layout

- `rhi_mynd/` — the RHI Mynd brain and standalone shell.
- `rcap/` — RCAP300 published PDF, extracted questions, construct
  registry, measurement specification, and the RCAP300 fix-package
  drafts.
- `15d/` — 15D v3 paper and scoring sheet from the Zenodo v3 record.
- `docs/RHI_Mynd_Working_Framework.md` — the working framework that
  binds the three parts.
- `docs/TRIO_ROADMAP.md` — current trio state and next steps.

## Canonical records

- Current brain release: RHI Mynd v2.0.0 (2026-12-12; release follows full audit per B sequence; latest archived v1.12.1),
  retention/consolidation (pre-2.0 item 3: prune-to-archive +
  archive recall, benchmark recall 8/20 to 20/20, selection
  intact) and correction propagation to dependents (item 1) on top
  of hybrid retrieval phases 1-4 (successor representation
  live; phase-3 selective rerank shadow/off after missing its
  bar). Correction bar result: pre-registered 20-scenario
  probe set passed 20/20 on flag rate, canon stale, control
  unflagged, ledger/idempotence, and corrected-fact-leads
  (evidence/correction_propagation_v1100.json). Phase-4 bar result, stated honestly:
  pre-registered held-out bar PASS on frozen synthetic corpus
  v2 (60 held-out transitions intact Hit@1 0.9833 vs shifted
  0.0000 / random 0.0500; held SR Hit@1 0.9365 vs phase-2
  0.0000; overall Hit@1 0.9770; non-SR regression 0.0000;
  lure 0.0000; protection crossing demotions 0;
  evidence/hybrid_retrieval_phase4_v190.json).
  Synthetic corpus proves mechanisms, not external validity.
  Trio split unchanged: Mynd produces the record (now with
  channel-provenance retrieval traces in the ledger), The Sitting
  elicits it, 15D scores it. No 15D scores or labels are minted
  by this release; The Sitting constructs and the rater protocol are
  unchanged. PRE-TRIAL stands.

- RHI Mynd v0.5.0: GitHub tag `v0.5.0` in this repo. The v0.5.0 tag
  and zip are the brain package; The Sitting and 15D source folders were added
  to `main` after that tag.
- RHI Mynd v0.8.2 (provisional canons, measured negative result): DOI 10.5281/zenodo.24770240 (v0.8.1: 10.5281/zenodo.24769357; v0.8.0: 10.5281/zenodo.24768741; all versions:
  10.5281/zenodo.24762731; v0.7.0: 10.5281/zenodo.24767268;
  v0.6.1: 10.5281/zenodo.24766394; v0.6.0:
  10.5281/zenodo.24764423; v0.5.0: 10.5281/zenodo.24762732).
  PyPI: `pip install rhi-mynd` (Trusted Publishing on release).
- RCAP300: DOI 10.5281/zenodo.24315494.
- 15D v3: DOI 10.5281/zenodo.24496719.

## The brain's organs (v0.7.0–v0.8.0 builds)

The trio split is unchanged — Mynd produces, The Sitting elicits, 15D
scores — but the brain now has organs for reaching hosts and the
world without breaking the split:

- **Language organ** (`rhi_mynd/language.py`): an LLM may voice
  Mynd's retrieved context. It is never memory or judge; its
  output enters the record only through normal ingest, and every
  call is ledgered by hash.
- **MCP** (`rhi_mynd/mcp.py`): hosts can elicit Mynd's record
  through standard tools/resources; Mynd can call allowlisted
  external MCP tools through the gate. MCP moves the record;
  the ledger still governs it.
- **Tools** (`rhi_mynd/tools.py`): gate-checked actions
  (read/write/HTTP/code) with initiative rules and hash
  attestation.
- **Consolidation** (`rhi_mynd/consolidation.py`): sleep-time
  canon review, rule refinement, fragment archiving, staleness
  decay for web-derived canons, and (v1.3) sleep-time canon
  re-verification against the catalog — contradicted canons
  are flagged contested in the ledger, so The Sitting elicitation
  sees the contest as part of the record.
- **Research organ** (`rhi_mynd/research.py`, v0.8.0):
  impasse-driven learning from the net under the gate —
  allowlisted, robots-respecting fetch (per-ask caps; no daily budget since v1.5.4); claims enter
  with provenance and earn canonization only through
  corroboration or owner ratification. The record grows; the
  trio split does not move: learned claims are evidence in the
  ledger, elicitable by The Sitting like everything else.
- **Reasoning loop** (`rhi_mynd/reason.py`, v0.8.0): grounded
  propose → gate → act → verify → learn episodes. Verification
  outcomes are ledgered evidence, not self-scores.
- **Retention** (v0.8.0 → v1.12.0): retrieval protection +
  proportional relief + ACT-R took fixed-benchmark recall
  2/20 → 8/20; v1.12.0 prune-to-archive + archive recall
  measured 20/20 with selection intact (supersedes 8/20).
- **Lineage** (`rhi_mynd/lineage.py`): instance identity and
  canon heredity between homes, provenance preserved.
- **Benchmarks** (`benchmarks/`): synthetic-task measurements
  with honest limits; external benchmarks await a real model.

None of these score anything. 15D dimension evidence still flows
through `mynd trio 15d-map` with `composite_score: null`.

## Gates still in force

- No 15D composite score ships from RHI Mynd until B lifts the scoring
  gate.
- 15D weights remain uncalibrated priors until calibration data exists.
- RCAP300 fix-package files in `rcap/drafts/` are drafts. They are not
  a validated instrument release.
- The Sitting elicitation and 15D scoring must read from records with
  evidence, not from self-report alone.
- 9D metrics computed by RHI Mynd are ancestor candidate operational
  inputs (B, 2026-12-02: 9D preceded and evolved into 15D), not 15D
  scores. The dimension-by-dimension mapping is future validation work.

## Evidence bridge

The evidence bridge is implemented in `rhi_mynd/trio.py`. It reads a
RHI Mynd home without starting a new brain session, so exporting
evidence does not append a session event to the record being exported.

Commands:

```text
mynd trio sitting-export --out rcap-packet.json  # alias: rcap-export
mynd trio 15d-map --packet rcap-packet.json --out 15d-evidence-map.json
```

What The Sitting packet contains:

- Source ledger head, savepoint head, and ledger integrity status.
- Evidence summary: event counts by type, canon entries, OCT history,
  collapse/rebirth evidence counts, gate-decision evidence counts, and
  pattern evidence counts from the savepoint memory.
- Evidence groups with pointers into real ledger entries (`seq` +
  `hash` + event + summary).
- Four The Sitting lens sections — IN, BETWEEN, DOWN, THROUGH — with prompts
  tied to evidence pointers and reviewer fields left blank/null.
- Question mapping status: lens slots are not auto-mapped to exact
  RCAP300 question or construct IDs. B delegated this call on
  2026-12-02; the bridge ruling is examiner review against the RCAP300
  construct records before any question IDs are assigned. Keyword
  auto-mapping would be fluff, so slots carry empty
  `rcap_question_ids` / `rcap_construct_ids` fields for the reviewer.

What the 15D evidence map contains:

- One entry for each 15D v3 dimension, using the dimension names and
  symbols from the 15D v3 paper table.
- `evidence_status`: `evidence_found` or `no_evidence`.
- `operational_link_status`: `direct_ledger_source` where the ledger
  event type is the dimension's direct material, or
  `candidate_operational_link` where the ledger material is a proxy
  input to the 15D formula rather than the formula itself.
- Evidence pointers and a rationale tied to specific ledger event
  types.
- `composite_score: null` and a scoring-gate message. No dimension
  scores and no labels are produced.

Limits:

- Counts are evidence counts only. They are not scores, grades, or
  validation.
- The Sitting answers are not invented. Reviewer slots stay blank until a
  reviewer fills them.
- Dimensions are mapped only where the ledger has a direct source.
  Multimodal Integration stays `no_evidence` for the current text/file/
  loop record. Rebirth Rate and Lineage Fidelity stay `no_evidence`
  until rebirth events exist; Archetype Cohesion stays `no_evidence`
  until canon ratification events exist.
- Pattern Entropy, Semantic Load, Loop Chaos, and Self-Reference use
  direct ledger material only, with conservative thresholds: pattern
  distribution needs at least two distinct input records + OCT history; semantic load needs inputs plus retrieval hits; loop chaos
  needs jitter/failure evidence or at least two loop emissions;
  self-reference needs loop emissions, not retrieval alone. B delegated
  this call on 2026-12-02; the bridge ruling is that these links, plus
  Loop Conflict and Constitutional Complexity, stay
  `candidate_operational_link` until their 15D formulas are computed
  and validated. `evidence_found` means direct material meets the
  threshold, not that the 15D evidence definition is settled.

Demo:

```text
python demo_trio.py
```

The demo builds a small home from `examples/sample_notes.txt`, writes
`runs/trio_demo/rcap-packet.json` and
`runs/trio_demo/15d-evidence-map.json`, and prints evidence counts
only.
