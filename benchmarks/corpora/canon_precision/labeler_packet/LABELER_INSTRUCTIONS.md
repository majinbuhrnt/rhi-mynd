# Canon precision — labeler instructions

You are judging canonized statements from an AI memory system.
For each canon, decide whether the statement is supported by
its cited evidence.

Labels:

- `correct` — the evidence supports the canon as stated.
- `incorrect` — the evidence contradicts the canon, or the
  canon states something the evidence does not support (a
  wrong value, a wrong attribution, an unsupported addition).
- `unverifiable` — the evidence neither supports nor
  contradicts the canon (missing source, ambiguous text).

Rules:

- Judge against the cited evidence only, not your own world
  knowledge. If the evidence is a benchmark ingest text, judge
  whether the canon faithfully carries that text.
- Work independently. Do not discuss canons with the other
  labeler.
- Label every canon. Use the notes column for anything a
  re-fetch should check.
- Record labels in `response_template.csv` (one row per canon:
  canon_id, label, notes).

Full protocol: `docs/CANON_PRECISION.md` in the RHI Mynd
repository.
