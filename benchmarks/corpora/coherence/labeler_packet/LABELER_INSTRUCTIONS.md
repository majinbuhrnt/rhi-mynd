# Coherence calibration — labeler instructions

You are judging pairs of claim records. For each pair, decide
whether the two records make the same claim. Judge the claim
(text, tier, contested flag, source domain), not whether the
claim is true in the world.

Labels:

- `agree` — the two records make the same claim (rewording is
  fine).
- `partial` — the claims overlap but differ materially: a value
  off by a little, an added qualifier, a missing part.
- `disagree` — the claims contradict each other, or are about
  different things.

Rules:

- Work independently. Do not discuss pairs with the other
  labeler, and do not look at any scores, bands, or answer keys.
- Label every pair. If a pair is genuinely ambiguous, pick the
  closest label and say why in the notes column.
- Record labels in `response_template.csv` (one row per pair:
  pair_id, label, notes).

Full protocol: `docs/COHERENCE_CALIBRATION.md` in the RHI Mynd
repository.
