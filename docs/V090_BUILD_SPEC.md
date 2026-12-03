# RHI Mynd v0.9.0 — Claims & Coherence (ASIN-HHC integration spec)

Source: read-only audit of dbottrader/ASIN-HHC-Agent-Mesh
(2026-12-02/03). Three integrations, each required to earn its
place with a falsifiable check. Nothing adopted on vibes.

## 1. Evidence register (`EVIDENCE_REGISTER.yaml`)

Port the claims-ledger discipline under our own name (B: do not copy ASIN-HHC naming or slogans): every public claim about RHI
Mynd carries `id`, `claim`, `status`
(demonstrated | planned | open_defect | not_claimed), `artifact`
(repo path or DOI), `verified` date, `verified_by`
(test_suite | conformance | benchmark | offline_replay |
live_retest), and `boundary` where a claim is narrower than it
sounds.

- Cover at minimum: ledger hash-chain + tail-truncation
  detection; determinism; restart continuity; gate discipline;
  OCT rebirth invariant (public ledgers); retention recall 8/20;
  research trust tiers; reasoning gate discipline; provisional
  canons (status: demonstrated negative result — claim is the
  measurement, boundary stated); 15D scoring (not_claimed);
  RCAP validation (not_claimed / planned pilot); live-model
  validation (not_claimed); verifier/rater independence
  (open_defect until pilot runs); canon precision
  (not_claimed — no labeled data); PyPI/Zenodo availability
  (demonstrated).
- Machine-checkable: a test asserts every non-null `artifact`
  path exists in the repo, every status is in the enum, every
  demonstrated claim has verified + verified_by. CI-style.
- README links EVIDENCE_REGISTER.yaml from the honest-limits section.
  Honest-limits prose stays; the ledger is the checkable form.

Target: test passes; a reader can verify each demonstrated
claim by opening its artifact. No claim without an artifact or
an explicit not_claimed/open_defect status.

## 2. Coherence Δ (MVS-1 style) as candidate 15D operational link

Implement `rhi_mynd/coherence.py`: Δ_S(a, b) → [0,1] similarity
over a declared, versioned comparison surface S (fields, types,
weights summing to 1, per-field distance functions). Δ without
S raises. Δ is agreement on S — NOT truth, quality, or
correctness (state it in the docstring and docs).

- Properties P1–P5 from MVS-1 implemented as tests over Mynd
  artifacts (fragments/canons/claims as declared-surface
  records): totality, exact reflexivity (Δ(a,a)=1.0 bit-exact),
  symmetry, off-surface locality (perturb off-surface fields →
  bit-identical Δ), monotone response with ≥1 strict inequality
  (constant-function trap).
- P6 (calibration bands vs hand-labeled corpus) is NOT claimed:
  no labeled corpus exists. Document as future work; bands
  ALLOW ≥0.70 / AMBER ≥0.25 / VETO <0.25 are declared but
  uncalibrated — mark exactly that.
- Measurement: synthetic separation test — construct agreeing
  pairs (same fact, surface-preserving rewording within declared
  normalization) and disagreeing pairs (contradictory values on
  surface fields); report Δ distributions and separation
  (e.g., fraction of disagreeing pairs below AMBER floor,
  agreeing pairs above ALLOW floor). Publish the numbers
  whatever they are.
- Integration surface: candidate operational link ONLY.
  `docs/9D_TO_15D_MAPPING.md` gains a coherence section mapping
  Δ to Contradiction Resolution + Loop Conflict as
  `candidate_operational_link` with the surface declared.
  Trio bridge behavior unchanged in this release (no new
  scoring; gate untouched). CLI `mynd coherence` optional if
  trivial; not required.

Target: P1–P5 tests pass; separation numbers measured and
reported honestly (a weak separation is a published result,
not a tuned one).

## 3. Counter-vector discipline for RCAP + public challenge

From the ASIN critique §3: a challenge that cannot be falsified
is an assertion.

- `rcap/CHALLENGE_DISCIPLINE.md`: a conforming RCAP challenge /
  review verdict requires (1) target pointer (question/claim +
  exact asserted value), (2) declared surface (the construct /
  lens it addresses; mismatch named as the challenge),
  (3) counter-claim, (4) counter-vector: runnable procedure
  (named inputs, mechanical steps, expected output/predicate),
  (5) falsification condition (what result shows the challenger
  wrong), (6) cost asymmetry note (upheld earns standing,
  dismissed costs — mechanism TBD by B, stated as open).
  Non-conforming challenges downgrade to findings earning no
  standing. Out-of-scope class declared (aesthetic/value claims
  route elsewhere).
- Pilot protocol amendment (`rcap/pilot/Pilot_Protocol.md` +
  repo copy): rater responses for contradiction handling (Q3)
  and any challenge-style judgment must include target pointer
  + falsification condition fields; `Response_Template.csv`
  gains the columns; reporting rules adopt publish-all-pairs +
  known-bad-that-passed table (from ASIN calibration.md).
  Sealed reference judgments unchanged (prepared before rating;
  amendment is to response structure, documented with date).
- `CHALLENGE.md` (repo root): public break-it invitation in
  red-team-week format — five named attacks against the ledger
  (tail truncation, hash forgery), gates (initiative without
  trigger, world-content-as-instruction), rebirth invariants
  (rebirth without C>T, unresolved collapse), research trust
  (canonize without corroboration), determinism (same inputs,
  different ledger). Each: attack steps, success criteria,
  reproduction command, publish-all-outcomes rule including
  "attack failed". Falsifiable claims from the public ledgers
  listed verbatim. No contact/outreach mechanics beyond GitHub
  issues (B's call on anything further).

Target: docs complete and internally consistent; pilot template
columns match protocol text; CHALLENGE.md attacks are actually
runnable against the shipped code (spot-check one reproduction
command per attack class at integration).

## Constraints

- No scoring-gate change. No 15D scores. Δ is candidate-only.
- Deterministic; stdlib only.
- Full suite green; conformance 12/12.
- Version 0.9.0. Docs/CHANGELOG at integration.
