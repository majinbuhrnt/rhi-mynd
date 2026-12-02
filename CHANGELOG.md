# Changelog

## 0.6.0 — 2026-12-02

- Trio source folders in-repo: `rcap/` (RCAP300 PDF, extracted
  questions, construct registry, measurement specification, and
  fix-package drafts) and `15d/` (15D v3 paper and scoring sheet
  with checksums).
- Trio evidence bridge (`rhi_mynd/trio.py`): RCAP packet export and
  gated 15D evidence map via `mynd trio rcap-export` and
  `mynd trio 15d-map`, with tests and `demo_trio.py`. No 15D scores,
  labels, or invented RCAP answers are produced. Bridge rulings
  recorded: lens slots stay lens-level (examiner assigns question
  IDs); six dimensions stay candidate operational links.
- C11 save-point store hardening (`rhi_mynd/savepoints.py`):
  schema-tagged SHA-256-checksummed savepoints (tamper refused,
  legacy v1 still loads), named decision-point savepoints with
  index/checked restore, Anti-Drift SAVE POINT text, full savepoint
  audit. CLI: `mynd savepoint create/list/restore/show/audit`.
- C12 conformance suite (`rhi_mynd/conformance.py`): runnable checks
  for determinism, restart continuity, ledger tamper/truncation
  evidence, savepoint-corruption recovery, gate discipline, trio
  gates, offline core, and a 200-pulse stability smoke. JSON report
  with its own SHA-256; v0.6.0 evidence in
  `evidence/conformance_20261202.json` (8/8 pass).
- 9D/15D lineage resolved (B, 2026-12-02): 9D preceded and evolved
  into 15D. 15D v3 remains the only scoring scale.
- 100 tests. PRE-TRIAL stands: no pilot, no validated scores, no
  labels; the 15D scoring gate stays closed.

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
