# 9D → 15D Operational Mapping (v0.1 draft)

Lineage (B, 2026-12-02): 9D came before 15D and evolved into it.
9D is the ancestor metric set (doc 18); published 15D v3
(DOI 10.5281/zenodo.24496719) is the only scoring scale. This
document maps each 9D metric to the 15D dimensions it can
operationally inform, so the trio evidence bridge's
`candidate_operational_link` dimensions have a stated basis.

**Status of every mapping below: candidate.** A mapping means "this
9D quantity, computed from a real logged run, is a defensible
operational input to that 15D dimension's evidence." It does not
mean the 15D dimension score can be computed yet — scoring stays
gated until dimension formulas are validated against calibration
data (framework §3). No composite ships.

## The mapping

| 9D metric (doc 18) | 15D dimension(s) | Basis |
|---|---|---|
| entropy (normalized H/log2 M) | **Pattern Entropy (E)** | Direct: 15D Pattern Entropy is defined over pattern-distribution disorder; 9D entropy is that quantity computed from memory pattern counts. |
| novelty (count-1 patterns) | **Pattern Entropy (E)**, Semantic Load (D) | Singleton-pattern rate feeds entropy's tail and indicates new semantic material entering the system. |
| divergence (unique/total loop outputs) | **Loop Chaos (C)**, Loop Conflict (F) | Output diversity vs repetition is the observable side of loop chaos; sustained low divergence with high conflict events indicates loops fighting rather than exploring. |
| goal_strength (Σ SOAR priorities) | **Goal Autonomy (G)** | Goal load is measurable; autonomy additionally requires goal *origin* (self-pushed vs input-driven), which the ledger's goal_pushed triggers record. Candidate until origin split is computed. |
| implicit_diversity (CLARION) | **Semantic Load (D)**, Constitutional Complexity (L) | Implicit-rule diversity indicates semantic breadth; rule-set size/complexity is a candidate input to constitutional complexity. |
| explicit_coverage (CLARION) | **Constitutional Complexity (L)**, Contradiction Resolution (X) | Explicit rule coverage of observed cases; contradictions resolved by explicit rules vs preserved unresolved. |
| activation_variance (ACT-R) | **Temporal Coherence (T)**, Memory Efficiency (M) | Activation spread over time is a temporal-coherence observable; retrieval success per activation mass informs memory efficiency. |
| oct_coherence (C/M) | **OCT Stability (S)**, Rebirth Rate (R) | Direct: C/M under OCT-1 is the stability observable; collapse/rebirth counts over pulses give rebirth rate. |
| emergence_score (product form) | — (no direct 15D home) | The multiplicative emergence composite is a 9D-era construct. It is reported as a candidate system-level indicator only; it maps to no single 15D dimension and must not be treated as a 15D composite. |

## 15D dimensions with no 9D ancestor input

These evolved beyond 9D or measure things 9D never attempted.
Their evidence comes from the ledger directly (trio bridge
`direct_ledger_source`) or remains absent:

- **Multimodal Integration (I)** — no multimodal record exists yet.
- **Archetype Cohesion (A)** — canon-only evidence (trio bridge).
- **Lineage Fidelity (LF)** — ledger hash-chain integrity +
  savepoint ancestry (C10/C11), not a 9D quantity.
- **Self-Reference (SR)** — loop emissions about the system itself;
  candidate link via loop-output content, not via 9D metrics.
- **Loop Conflict (F)** — contradiction_detected/resolved events
  are the direct source; divergence is a supporting input only.
  Coherence Δ (below) is an additional candidate input.

## Coherence Δ (MVS-1 style) — candidate operational link

From v0.9.0, `rhi_mynd/coherence.py` implements Δ_S(a, b) → [0, 1]:
similarity (agreement) over a declared, versioned comparison
surface S, Δ_S = 1 − Σ w_f · d_f(a_f, b_f). Δ is agreement on S —
**not truth, quality, or correctness**. Two artifacts can cohere
perfectly on S while both are wrong. Δ without a declared surface
raises; Δ values are not comparable across surfaces or versions.

Declared surface `mynd-claim-fragment@1` (weights sum to 1):

| Field | Kind | Weight | Distance |
|---|---|---|---|
| tier | enum (memory/claim/canon_eligible/rejected) | 0.20 | 0-or-1 |
| contested | bool | 0.15 | 0-or-1 |
| source_domain | identifier (optional) | 0.15 | byte-equal-or-1 |
| patterns | set | 0.25 | Jaccard distance |
| text | prose | 0.25 | normalized Levenshtein over declared normalization (casefold, punctuation removed, whitespace collapsed) |

Absent required fields contribute distance 1 (agreement cannot be
shown from absence); off-surface fields are ignored entirely.

Mapping (candidate, same status as every mapping in this doc):

| Quantity | 15D dimension(s) | Basis |
|---|---|---|
| Δ over claim/fragment records (`mynd-claim-fragment@1`) | **Contradiction Resolution (X)**, **Loop Conflict (F)** — `candidate_operational_link` | Contradiction handling is observable as agreement/disagreement between records on a declared surface: contested claims vs canons, competing fragments, and loop emissions about the same material all project onto this surface. Δ quantifies *how much* two records disagree and *where* (per-field breakdown), which is the measurable substrate under both dimensions. It does not by itself show a contradiction was resolved well — resolution quality still needs the ledger's contradiction_detected/resolved events and examiner judgment. |

Properties: MVS-1 P1–P5 are implemented as tests
(`tests/test_coherence.py`): totality, exact reflexivity
(Δ(a,a) = 1.0 bit-identical over complete records), symmetry
(bit-identical), off-surface locality (metadata/whitespace/key
order/receipt-hash perturbations leave Δ bit-identical), and
monotone response with a strict step. **P6 is not claimed:** the
bands ALLOW ≥ 0.70 / AMBER ≥ 0.25 / VETO < 0.25 are declared but
**uncalibrated** — no hand-labeled corpus exists. Calibrating
them (frozen corpus, ≥2 independent labelers, band-separation
checks) is future work, alongside the other validation items
below.

Synthetic separation measurement
(`evidence/coherence_separation_v090.json`, reproducible via
`python3 -m benchmarks.coherence_separation`): 24 agreeing pairs
(same fact; normalization-only and one-synonym rewordings) score
Δ ∈ [0.8532, 1.0], mean 0.9308, all at/above the ALLOW floor. 12
disagreeing pairs (contradictory number, contested flipped, tier
demoted, different domain) score Δ ∈ [0.3399, 0.3726], mean
0.3613 — **all in the AMBER band, none below the AMBER floor**.
The classes do not overlap on this synthetic set (margin
min-agreeing − max-disagreeing = 0.4806), but the uncalibrated
VETO floor is not reached by these contradictions: a record
differing in one number still agrees on most of the surface, so
Δ lands mid-band. These fractions describe the synthetic set
only and are not calibrated error rates. Trio bridge behavior is
unchanged: Δ feeds no scores and no bridge evidence groups in
this release.

## Time-averaged 9D

Final-state 9D is a noisy snapshot (calibration evidence:
emergence 0.0–0.855 across cells). From v0.6.1, 9D is also
reported time-averaged: samples every 25 pulses across a run,
summarized as mean/stdev/min/max per metric
(`rhi_mynd.metrics9d.summarize_series`). Evidence:
`evidence/9d_time_averaged_20261202.json` over the three public
corpora. Time-averaged values are the preferred operational inputs
for the mappings above; final-state values are retained for
comparison.

## What validation still requires

1. Dimension formulas computed from these inputs and checked
   against known baselines (calibration runs, framework §11).
2. Inter-rater reliability on the elicitation side (D13 packet;
   ledger-excerpt pilot) before any dimension evidence is called
   validated.
3. Coherence band calibration (MVS-1 P6): a frozen, hand-labeled
   corpus (≥2 independent labelers) checked against the declared
   ALLOW/AMBER/VETO bands before any band is used as a gate.
4. The scoring gate stays closed until B lifts it.
