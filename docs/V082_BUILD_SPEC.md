# RHI Mynd v0.8.2 — Provisional Canon Spec (Fix 1 completion)

## Problem

v0.8.1 Fix 1 verified: 18 canons on the retention benchmark are
distinct facts (max pairwise overlap 0.159), each with one used
survival from its ingest pulse. Canonization during ingest is
load-bearing for retention (blocking arrival-cycle use collapsed
recall 8/20 → 3/20). Canon status is currently granted at
arrival and permanent. It should be earned over time.

## Design

- **Provisional canon:** at ratification a fragment becomes a
  provisional canon: full canon behavior (echoes, archive
  separation, protection) so retention during the fragile window
  is unchanged. Ledger `canon_ratified` gains `provisional: true`
  and the rebirth-cycle index.
- **Confirmation:** a provisional canon becomes a full canon when
  it is used (ACT-R retrieval hit or re-occurrence) in a cycle
  strictly after its canonization cycle. Ledger `canon_confirmed`
  with the use basis.
- **Demotion:** a provisional canon not confirmed within
  `canon_provisional_window` rebirths (config, default chosen by
  measurement below) demotes back to an ordinary fragment:
  canon flags cleared, survivals and used_survivals reset to 0
  (it must re-earn canonization), nothing deleted, ledger
  `canon_demoted` with age and window. Demotion runs in the
  consolidation pass and at rebirth planning (whichever the code
  supports cleanly; must be deterministic and restart-persistent).
- **Full canons are never demoted** by this mechanism. Web-derived
  canons keep staleness handling unchanged; a provisional
  web-derived canon confirms/demotes by the same use rule
  (corroboration re-events count as use).
- **A/B switch:** `canon_provisional_window = 0` disables the
  mechanism (immediate full canon = v0.8.1 behavior).

## Measurement gate (falsifiable)

Retention benchmark, same harness/seeds as v0.8.0/v0.8.1:

- Report for window ∈ {0 (baseline), 5, 10, 20}: recall hits,
  fragments retained, canons total, canons full, canons
  provisional remaining, demotions, confirmations.
- Ship criterion: a window where recall >= 8/20 AND demotions
  > 0 AND full canons < 18. Default = smallest window meeting
  the criterion (least retention risk). If no window meets it,
  the mechanism ships disabled-by-default with the measurements
  published, or not at all — integration decides on evidence,
  not preference.
- Research benchmark expectations stay 4/4; full suite green;
  conformance 12/12 (update checks only where surfaces change).

## Constraints

- Deterministic; every transition ledgered; restart-persistent
  (provisional state in savepoints; old savepoints load cleanly,
  existing canons treated as full).
- Tests: provisional ratification; confirmation on later-cycle
  use; no confirmation on same-cycle use; demotion after window
  with ledger + reset; demoted fragment can re-canonize;
  window=0 restores v0.8.1 behavior; persistence round-trip;
  full canon never demoted.
- Docs/CHANGELOG/version handled at integration.
