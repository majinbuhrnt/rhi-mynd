# Trio integration — RHI Mynd, RCAP, 15D

The trio has one job split three ways:

- **RHI Mynd produces the record.** It runs locally, keeps symbolic
  memory, and writes a hash-chained ledger of inputs, retrievals,
  goals, emissions, gate decisions, collapses, rebirths, and canons.
- **RCAP elicits the record.** RCAP300 is the assessment instrument:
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

- RHI Mynd v0.5.0: GitHub tag `v0.5.0` in this repo. The v0.5.0 tag
  and zip are the brain package; RCAP and 15D source folders were added
  to `main` after that tag.
- RCAP300: DOI 10.5281/zenodo.24315494.
- 15D v3: DOI 10.5281/zenodo.24496719.

## Gates still in force

- No 15D composite score ships from RHI Mynd until B lifts the scoring
  gate.
- 15D weights remain uncalibrated priors until calibration data exists.
- RCAP300 fix-package files in `rcap/drafts/` are drafts. They are not
  a validated instrument release.
- RCAP elicitation and 15D scoring must read from records with
  evidence, not from self-report alone.
- 9D metrics computed by RHI Mynd are candidate operational inputs,
  not 15D scores.

## Next build step

The next code step is an evidence bridge, not a score button:

1. RCAP runner reads an RHI Mynd ledger/savepoint and produces an
   elicitation record with question IDs, evidence pointers, and
   reviewer notes.
2. 15D worksheet maps that evidence to dimension-level observations
   with source links back to ledger events.
3. Composite scoring stays off until rubrics, reliability checks, and
   B's explicit go exist.
