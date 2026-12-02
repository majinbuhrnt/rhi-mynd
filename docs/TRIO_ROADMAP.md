# Trio roadmap — RHI Mynd, RCAP, 15D

RHI Mynd v0.5.0 ships the brain first: the local cognitive core that
produces the record.

The trio is:

- **RHI Mynd** — produces the record (this repo, v0.5.0).
- **RCAP** — elicits the record. RCAP300 record: DOI
  10.5281/zenodo.24315494.
- **15D** — scores the record. 15D v3 record: DOI
  10.5281/zenodo.24496719.

Current release state: RCAP and 15D are linked by DOI/citation, not
bundled into this package. The repo plan is to add all three under one
repo eventually, after B approves the scope for each addition.

Rules that stay in force as the trio is joined:

- The brain never scores itself.
- No 15D composite ships until the scoring gate is lifted by B.
- 15D weights remain uncalibrated priors until calibration data exists.
- RCAP elicitation and 15D scoring must read from records with evidence,
  not from vibes or self-report alone.
