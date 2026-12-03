# Canon precision labeling protocol

Status: **prep complete, precision not yet measured.** Canon
precision — the fraction of canonized fragments that are
actually correct against their cited sources — has never been
measured with human labels. This document is the frozen
protocol for measuring it. Until labeling happens, precision
stays `not_claimed` in the evidence register.

## The question

Canons are the fragments a Mynd keeps as settled knowledge:
they survived selection, corroboration, and (for web-derived
knowledge) the trust ladder. The retention benchmarks measure
*recall* — whether planted facts survive. Precision is the
other side: of what the mind kept as canon, how much is
right? A mind can have perfect recall and poor precision
(keeping everything, including errors), and the canon-dilution
measurements in `docs/BENCHMARKS.md` show why the distinction
matters.

## The corpus

`benchmarks/corpora/canon_precision/` (generator:
`benchmarks/corpora/canon_precision.py`):

- `canons.json` — 44 canonized fragments exported from four
  benchmark regimes, deduplicated by content hash with
  regimes recorded: long-horizon (27), retention (19),
  research loop (2), catalog fixture (10). 11 are web-derived
  and cite source texts as evidence; memory-tier canons cite
  their benchmark ingest text. `manifest.json` carries the
  corpus SHA-256; volatile provenance fields (fetch times,
  ledger sequence numbers) are stripped so regeneration
  reproduces the hash.
- Each canon carries its provenance (source URL/domain where
  web-derived, corroborators, learned-from trail) and its
  used-survivals count, so labelers judge the canon *as the
  mind holds it*, with the same evidence trail.
- `labeler_packet.zip` — canons with evidence, response
  template, labeler instructions.
- `dry_run_results.json` — pipeline proof only (below).

**Honest limit, stated up front:** the regimes are synthetic.
Human labels on this corpus measure canon quality on
benchmark knowledge. Memory-tier canons judged against their
ingest text measure retention fidelity, not world truth.
Web-derived canons judged against source texts measure
whether the trust ladder canonized what its sources actually
said. Both are worth measuring; neither is a real-world
precision number. A real-world corpus (canons from a mind
that lived on real input) is the follow-on this protocol is
designed to be reused for.

## Labeling procedure

Two labelers, working independently:

1. Each labeler receives only `labeler_packet.zip`. Neither
   sees the other labeler's answers, regime internals beyond
   what the packet shows, or the dry-run results.
2. For each canon, the labeler judges it **against its cited
   evidence in the packet** (not against the labeler's own
   world knowledge):
   - `correct` — the evidence supports the canon as stated,
     including its numbers, names, and scope.
   - `incorrect` — the evidence contradicts the canon, or the
     canon asserts something the evidence does not contain
     (a number, entity, or relation the source never stated).
   - `unverifiable` — the evidence in the packet is
     insufficient to decide either way.
   Labelers record a one-line note for every `incorrect`
   (what the evidence actually says).
3. Returned CSVs are scored with:

   ```
   python3 -m benchmarks.corpora.canon_precision score \
       labeler_a.csv labeler_b.csv
   ```

## Scoring (predeclared)

- **Precision** = `correct / (correct + incorrect)`.
  `unverifiable` is reported separately and never folded into
  either side — a corpus that is mostly unverifiable has a
  provenance problem, and the number must say so.
- Precision is reported three ways: per labeler, and on the
  consensus subset (canons both labelers judged identically).
  The headline number, when one is quoted, is consensus
  precision with the consensus count attached.
- **Inter-labeler reliability:** Cohen's kappa over the three
  labels, reported whatever its value.
- **Adjudication:** canons the labelers split on go to
  adjudication by **source re-fetch** — a third pass re-reads
  the cited source (for web canons, the live source; for
  memory canons, the benchmark ingest record) and decides
  `correct`/`incorrect`/`unverifiable` with the re-fetched
  text quoted. Adjudicated labels are reported alongside, not
  instead of, the raw split. Adjudication never changes the
  per-labeler or consensus figures.
- **Publish-all-canons:** the report lists every canon with
  both labels, consensus, and adjudication outcome.

## Dry run (pipeline proof, not a measurement)

`dry_run_results.json` labels the corpus with two scripted
stand-ins (substring containment; token-subset containment).
Kappa 0.7829; consensus precision 1.0 on 41 consensus canons;
3 adjudication cases. These numbers prove the scoring
pipeline end to end — CSV in, kappa/precision/adjudication
out — and nothing else. Containment is near-tautological for
memory canons (their evidence is their own ingest text), and
scripted labels are not human judgments. **No precision claim
rests on the dry run.**

## What labeling will and will not show

Human labels will produce the first measured canon precision
for benchmark knowledge, with a kappa and an adjudication
trail. They will not measure precision on real-world input,
will not validate the trust ladder's thresholds (that needs
the labeled corpus plus threshold variation), and will not
by themselves change any default. If precision comes back
low, the register records it as measured and the fix work
starts from the incorrect canons' provenance trails.
