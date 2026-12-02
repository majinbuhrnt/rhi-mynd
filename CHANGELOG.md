# Changelog

## Unreleased — after v0.5.0

- Added trio source folders to `main`: `rcap/` (RCAP300 PDF,
  extracted questions, construct registry, measurement specification,
  and fix-package drafts) and `15d/` (15D v3 paper and scoring sheet
  with checksums).
- Added `docs/TRIO_INTEGRATION.md` describing the evidence bridge:
  RHI Mynd produces the record, RCAP elicits it, 15D reads it.
- Added the trio evidence bridge (`rhi_mynd/trio.py`): RCAP packet
  export and gated 15D evidence map via `mynd trio rcap-export` and
  `mynd trio 15d-map`, with tests and `demo_trio.py`. No 15D scores,
  labels, or invented RCAP answers are produced.
- The v0.5.0 tag/zip remain the RHI Mynd brain package. No 15D
  composite score ships; scoring stays gated.

## 0.5.0 — 2026-12-02

- Brain core C1-C10: symbolic memory, SOAR, ACT-R, CLARION, loop
  engine, OCT-1 monitor, rebirth/canon heredity, embedding layer,
  orchestrator, provenance ledger.
- Standalone shell S1-S4: CLI, persistence store, pulse scheduler,
  gated world interface.
- Calibrated default: bigram patterns, OCT-1 threshold T=120, chain
  collapse rule C > T.
- 85 tests, acceptance demos for Stages B/C/D and S4.
- User guide, sample input, calibration and confirmation evidence.
- License: MPL-2.0.
- Public name: RHI Mynd (formerly RHI-MIND in the archive lineage).
- Ships the working framework in `docs/`, plus a trio roadmap linking
  RCAP and 15D by DOI for the eventual single-repo trio.
- Status: pre-trial. No 15D score ships; 9D metrics are candidate
  definitions, unvalidated as measures.
