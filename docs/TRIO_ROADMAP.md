# Trio roadmap — RHI Mynd, RCAP, 15D

RHI Mynd v0.5.0 ships the brain first: the local cognitive core that
produces the record.

The trio is:

- **RHI Mynd** — produces the record (this repo, v0.5.0). Zenodo
  record: DOI 10.5281/zenodo.24762732 (all versions:
  10.5281/zenodo.24762731).
- **RCAP** — elicits the record. RCAP300 record: DOI
  10.5281/zenodo.24315494.
- **15D** — scores the record. 15D v3 record: DOI
  10.5281/zenodo.24496719.

Current release state: the v0.5.0 tag and zip ship the RHI Mynd brain
package. After that tag, `main` adds the trio source folders:
`rcap/` with the RCAP300 PDF, extracted questions, registry/spec
sources, and fix-package drafts; and `15d/` with the 15D v3 paper and
scoring sheet. The Zenodo DOIs remain the canonical published records
for RCAP300 and 15D v3.

Next build step: the evidence bridge is on `main` — RCAP elicitation
packets over RHI Mynd ledger records, then 15D dimension-level
evidence mapping. Composite scoring stays off until the scoring gate
is lifted by B. See `docs/TRIO_INTEGRATION.md`.

Rules that stay in force as the trio is joined:

- The brain never scores itself.
- No 15D composite ships until the scoring gate is lifted by B.
- 15D weights remain uncalibrated priors until calibration data exists.
- RCAP elicitation and 15D scoring must read from records with evidence,
  not from vibes or self-report alone.
