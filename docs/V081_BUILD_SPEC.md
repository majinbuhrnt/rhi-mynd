# RHI Mynd v0.8.1 — Hardening Patch Spec

Four fixes for measured v0.8.0 weaknesses. Each fix ships with a
falsifiable target on existing benchmarks; a fix that regresses its
target is reverted, not tuned by feel.

## Fix 1 — Canon dilution (canons 7 → 18 in retention benchmark)

Problem: retrieval protection lets mediocre fragments survive to
canonization; near-duplicate canons accumulate.

1a. Canon dedup at ratification: when a fragment would canonize,
    compare against existing canons (word-3-gram Jaccard, same
    similarity machinery as corroboration, threshold 0.5). If a
    near-duplicate canon exists, merge: the existing canon is
    re-corroborated (clears staleness, counts as corroboration),
    the candidate does NOT become a second canon; ledger
    `canon_merged` with both ids. The candidate fragment stays in
    memory at its tier (not deleted).
1b. Used-survival requirement: the at-least-one unprotected survival
    required for canonization must be a survival in a cycle where
    the fragment was retrieved (ACT-R hit) or echoed (canon echo /
    loop emission match). Passive survival still counts toward the
    survival total but cannot satisfy the unprotected requirement.
    Track per-fragment `used_survivals` (or equivalent) in rebirth
    planning; ledger the basis in `canon_ratified`.

Target: retention benchmark (same harness/seeds as v0.8.0) — canon
count materially below 18 with recall >= 8/20. If recall < 8/20,
fix fails.

## Fix 2 — Unpromoted-claim fragility

Problem: claim-tier fragments can be pruned by rebirth before a
corroborating source arrives.

2a. Claim grace window: claim-tier fragments (not contested, not
    rejected) hold a protection floor equal to the protection
    threshold for up to `claim_grace_rebirths` (default 5) rebirths
    after ingest, while awaiting corroboration. Grace expires
    (ledger `claim_grace_expired`) if no corroboration arrives;
    normal retention then applies. Grace NEVER canonizes: trust
    gate unchanged. Contested claims get no grace (they are held
    for owner/trusted resolution by design).
2b. Corroboration priority: research pulses fetch corroboration
    for existing unpromoted claims before opening new-topic goals
    (within the same budgets).

Target: research benchmark variant with delayed corroboration —
the delayed claim survives to promotion. Existing research
expectations stay 4/4.

## Fix 3 — Gap-detection blind spot

Problem: hyper-rehearsed fragments weakly answer every query, so
no gap fires; C2 emits no true impasses.

3a. Weak-hit gap: when a host ask (or pulse retrieval) returns a
    best hit whose match quality is below a floor (partial match:
    ACT-R activation margin above threshold < `weak_hit_margin`,
    default 0.5, or similarity-based equivalent — implementer
    picks the measure the code supports and documents it), ledger
    `weak_hit` and treat as a research gap (goal trigger
    `weak_hit`) even though a hit occurred. Weak-hit goals dedupe
    against existing goals like other triggers.
3b. (Designed follow-up, NOT in this patch: true impasse emission
    from C2. Note it in docs as pending.)

Target: a benchmark query that v0.8.0 answers weakly now produces
a research goal; strong-hit queries produce none. Existing
research expectations stay 4/4 (weak-hit goals may add goals;
expectations must be updated only where the new behavior is the
correct one, with the change documented).

## Fix 4 — Penalty/reward imbalance (61 penalties vs 36 rewards)

Problem: every collapse penalizes the preceding pulse's emissions
for mere presence.

4a. Causal penalty: an emission pays the collapse penalty only if
    its patterns contributed load toward the crossing (its emitted
    fragments' load share in the collapsing spiral is > 0 — i.e.,
    at least one emitted pattern matches a fragment present in the
    spiral at collapse with nonzero load). Emissions with no
    load-bearing pattern pay nothing.
4b. Use-based reward: an emission earns the survival reward only
    if at least one of its patterns was retrieved (ACT-R hit) in
    the cycle after the rebirth it survived. Survival without use
    earns nothing.

Target: same loop-learning evidence run as v0.6.1/v0.8.0 —
reward/penalty ratio moves toward balance (report both counts);
weights stay within [0.25, 2.0]; determinism preserved; no
regression in retention benchmark recall.

## Constraints (all fixes)

- Deterministic core: no RNG in new rules; same input sequence →
  same ledger event/data sequence.
- Every new state change ledgered with a named event.
- Config keys for new parameters with defaults above; defaults
  preserve v0.8.0 behavior only where a fix is opt-in — these
  fixes are default-on (they are corrections), but each parameter
  must be settable to a value that disables its fix for A/B
  measurement.
- Full test suite green; new tests per fix incl. regression tests
  that fail on v0.8.0 behavior.
- Conformance suite still 12/12 (add checks only if a fix changes
  a conformance surface).
- Benchmarks re-run; evidence file `evidence/benchmarks_v081.json`
  with v0.8.0 baselines embedded for comparison.
- Docs: CHANGELOG 0.8.1, README honest-limits updated with
  measured outcomes (including any fix that failed its target),
  USER_GUIDE config rows if user-visible.
- Version bump to 0.8.1 (pyproject, CITATION.cff version; DOI
  stays v0.8.0 until Zenodo v0.8.1 exists).
