# Coherence Δ calibration protocol (P6)

Status: **prep complete, calibration not yet run.** The Δ bands
(ALLOW ≥ 0.70 / AMBER ≥ 0.25 / VETO < 0.25) are declared, not
calibrated. This document is the frozen protocol two human
labelers will use to calibrate them. Until that labeling
happens, P6 stays `not_claimed` in the evidence register and
the bands gate nothing that requires calibrated agreement
(swarm exchange routes peer knowledge into trust paths; it
does not certify agreement — see `docs/SWARM.md`).

## What Δ is

Δ is the coherence function in `rhi_mynd/coherence.py`: agreement
between two claim-fragment records on the declared, versioned
surface `mynd-claim-fragment@1` (patterns, prose, tier,
contested flag, source domain). Δ is agreement on a declared
surface, **not truth**. Two fragments can agree and both be
wrong; Δ says nothing about that. Calibration asks a narrower
question: do the bands line up with what humans judge as
agreement, partial agreement, and disagreement between two
claims?

## The corpus

`benchmarks/corpora/coherence/` (generator:
`benchmarks/corpora/coherence_calibration.py`):

- `pairs.json` — 216 claim-fragment pairs (36 per kind) across
  the agreement spectrum: identical, paraphrase, partial
  overlap, numeric near-miss, direct contradiction, unrelated.
  Deterministic (seed 20261203), frozen; `manifest.json`
  carries the SHA-256 of the pairs file. Regeneration
  reproduces the hash (test-enforced).
- `construction_labels.json` — the label each pair was
  *constructed* to exemplify. **Construction labels are not
  ground truth.** A pair constructed as a paraphrase may read
  to a human as partial agreement; that is exactly what the
  labeling measures. Construction labels never enter the
  labeler packet.
- `labeler_packet.zip` — the hand-off packet: pairs without
  construction labels, kinds, Δ values, or patterns; response
  template CSV; labeler instructions.
- `dry_run_results.json` — pipeline proof only (below).

## Labeling procedure

Two labelers, working independently:

1. Each labeler receives only `labeler_packet.zip`. Neither
   sees construction labels, Δ values, the other labeler's
   answers, or this protocol's dry-run results before labeling.
2. For each pair, the labeler judges the agreement between the
   two claims **as claims about the world** (not style, not
   length, not plausibility of either claim alone):
   - `agree` — the two claims assert the same thing; a reader
     who accepts one has no reason to reject the other.
   - `partial` — the claims overlap but differ in scope,
     precision, or a secondary assertion; both could be partly
     right.
   - `disagree` — the claims conflict, or address unrelated
     subjects such that neither supports the other.
   Labelers record a one-line note for every `partial` (what
   overlaps, what differs) — notes are published with results.
3. Labelers work the full 216 pairs in packet order, in at
   most two sittings, without consulting each other or any
   external reference about the corpus construction.
4. Returned CSVs are scored with:

   ```
   python3 -m benchmarks.corpora.coherence_calibration score \
       labeler_a.csv labeler_b.csv
   ```

## Scoring and band fitting (predeclared)

- **Inter-labeler reliability:** Cohen's kappa over the three
  labels, computed on all 216 pairs. Kappa is reported
  whatever its value; there is no kappa floor for proceeding,
  but bands fitted on a low-kappa consensus must be reported
  with that kappa attached. (The project's The Sitting (formerly RCAP) instruments
  use a 0.60 floor for *instrument* claims; if kappa < 0.60
  the fitted bands are reported as exploratory, not adopted.)
- **Consensus:** pairs where both labelers agree. Band fitting
  uses consensus pairs only; split pairs are published in full
  and excluded from fitting (never adjudicated into the fit —
  a split is evidence about the surface, not noise to erase).
- **Band-fitting rule (fixed before labeling):** choose
  (allow_floor, amber_floor) on a 0.01 grid
  (0.05 ≤ amber < allow ≤ 0.99) maximizing band accuracy
  against consensus labels, where `agree` ↔ ALLOW,
  `partial` ↔ AMBER, `disagree` ↔ VETO. Ties break toward the
  declared defaults (0.70, 0.25) by Euclidean distance, then
  toward the higher allow floor. The rule is implemented in
  `fit_bands` and cannot be changed after labels exist
  without re-freezing this protocol.
- **Publish-all-pairs:** the scoring report lists every pair
  with both labels, Δ, declared band, and fitted band. No
  pair is dropped from publication for any reason.

Adopting fitted bands as the new declared defaults is a
separate, owner-approved change: the calibration report
recommends, the register records, and only then do defaults
move. A band change re-runs the swarm scenario tests, since
exchange outcomes route on bands.

## Dry run (pipeline proof, not calibration)

`dry_run_results.json` scores the corpus with construction
labels as labeler A and declared-band labels as labeler B.
Kappa was **−0.0278** (observed agreement 0.3148): construction
intent and the declared bands agree at chance level. Δ by
kind: identical 1.0; paraphrase 0.67–0.75; partial overlap
0.82–0.85; numeric near-miss 0.88–0.90; direct contradiction
0.52–0.88; unrelated 0.21–0.61. The honest reading: Δ as
declared does not separate numeric near-misses or partial
overlaps from agreement — surface agreement is high exactly
where human agreement is not. That is the finding P6
calibration exists to quantify with human labels; the dry
run's fitted bands (0.70/0.25, accuracy 1.0 on the 68
consensus pairs) are circular by construction and **must not
be adopted**.

## What calibration will not show

Human labels on a synthetic corpus calibrate bands against
human agreement judgments on constructed pairs. They do not
validate Δ on real-world claim traffic, do not make Δ a truth
measure, and do not by themselves promote Δ to a 15D scoring
input (the candidate operational link in
`docs/9D_TO_15D_MAPPING.md` still needs its own validation).
