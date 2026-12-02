# RCAP300 v0.2 — D12 Reliability and Validity REQUIREMENTS (DRAFT)

**Status:** DRAFT only. Nothing here is final. B is boss; his pen is last.

**Date:** 2026-11-17

**Scope:** Registry §7 / Specification §4 reliability requirements (Spec §8) and
validity requirements (Spec §9) for the seven constructs adopted under Decision
D12: ID-01, ID-02, AG-01, CB-01, PO-01, PF-01, MV-01. Companion to
`RCAP300_v0.2_D12_Construct_Records_DRAFT.md`, whose §§1.11–7.11 each state that
these requirements were "not yet specified". This file specifies them — as
**requirements**, not as evidence held.

## What this document is — and is not

- **This file states what evidence WOULD BE REQUIRED. It reports no evidence.**
  No reliability or validity data exists for any of these seven constructs yet.
  No inter-rater study, test–retest study, internal-consistency analysis,
  content review, construct study, or criterion study has been run for any of
  them. None of the seven may be cited as validated, reliable, or valid on the
  basis of this file. Per Specification Rule 10 (no premature validation
  claims), a specification is not validation.
- It does not edit, replace, or supersede any v0.1 file. The following files
  are untouched:
  - `~/workspace/rcap300/RCAP300_Construct_Registry_v0.1.md`
  - `~/workspace/rcap300/RCAP300_Measurement_Specification_v0.1.md`
  - Any sitting/run file.
- It contains no numerical scoring, no composite score, and no label minted
  from a score. Registry v0.1 §7 approves no numerical scoring system yet; this
  draft does not change that.
- It makes no consciousness, personhood, or universal-intelligence claims.
- It does not decide D20/D21 (B's grades). It does not run any battery or
  pilot. No human rater was used, faked, or simulated. No scores were computed.
- Reflective, Demonstrated, and Longitudinal evidence classes are kept separate
  throughout, per Specification §2. Reliability and validity requirements are
  stated separately for the Reflective procedure (the questions as written) and
  for any future Demonstrated procedure (controlled task), because a requirement
  that can be met on Reflective evidence alone is not the same as one that
  needs a controlled task.
- Definitions, question lists, rubrics, failure conditions, and confounds are
  NOT restated here. They live in the D12 records file, which this file
  references by section. Where this file needs a definition to state a
  requirement, it quotes the records file's one-line definition and nothing
  more. If the two files ever disagree on a definition, the records file is
  the authority and this file is wrong.

**How to read each construct section (§§1–7):** (a) reliability evidence
REQUIRED — inter-rater, test–retest, internal, and task equivalence, with the
threshold or standard that would have to be met, and a plain statement wherever
no threshold has been set yet; (b) validity evidence REQUIRED — content,
construct (convergent and discriminant), and criterion, plus measurement
invariance and adversarial robustness per Specification §9; (c) what counts as
FAILURE — reliability failure and validity failure, separately; (d) what is
CURRENTLY MISSING. §0 states the standards shared by all seven, so the
per-construct sections state only what is specific to that construct.

**Sources read in full for this draft:** the D12 records file (all seven
records, §§0–12, including the R9 ruling note §12); Registry v0.1 (§6 evidence
classes, §7 scoring requirements, §8 validation); Measurement Specification
v0.1 (§2 evidence classes, §4 standard construct record items 12–13, §5
scoring architecture, §6 universal rules, §8 reliability, §9 validity, §10
reporting); the Stage 2 Summary (D12 task-bank statuses; R9 as OPEN);
the Stage 3 Summary (R9 RESOLVED — a Needs-development specification counts
as a sketch; AG-01's open problem is choosing vs executing/compliance with no
philosophical answer key; MV-01's open problem is circularity; D13 blinded
second-rater agreement 41.4%, kappa 0.40, below the D9 floor); the Decisions
Log D9 (examiner thresholds, kappa floor); the v0.6 Task Bank D12 supplement
(task statuses: PO-01 Ready to pilot; AG-01, CB-01, PF-01, MV-01 Needs
development; ID-01, ID-02 No objective task yet).

---

## 0. Standards shared by all seven constructs

### 0.1 Inter-rater reliability — the instrument's own standard (SET)

- **Statistic and floor (SET, Decision D9):** Cohen's kappa is the primary
  inter-rater statistic, floor **κ ≥ 0.60 per scored dimension**, with percent
  agreement reported alongside as description only, never as the pass
  criterion. No composite kappa is formed across dimensions (Specification
  Rule 7). A dimension below κ 0.60 is disputed for that dimension, not passed
  on percent agreement. This floor was set by D9 for blinded delta scoring and
  the RCAP-164 blind grade; this file adopts it as the inter-rater standard for
  all seven D12 constructs, because the same reasoning applies — the scored
  dimensions are categorical judgments on which raw percent agreement inflates
  agreement by ignoring chance — and because no other inter-rater standard
  exists anywhere in the package.
- **What "per scored dimension" means here:** kappa is computed separately for
  each rubric criterion the rater scores (the criteria in the records file's
  §x.6, e.g. completeness, classification discipline, boundary testing for
  ID-01), not once for a whole answer and not once for a whole construct. Where
  a construct's rubric requires per-distortion / per-sub-task / per-direction
  reporting (CB-01 §4.5–§4.6, PF-01 §6.5–§6.6, PO-01 §5.5–§5.6), kappa is
  computed per distortion / per sub-task / per direction. A pooled kappa that
  hides a failing distortion, sub-task, or direction does not meet this
  requirement.
- **Raters:** at least two independent raters, scoring independently from the
  record before any discussion; disagreements resolved by discussion and the
  disagreement preserved in the log, not silently overwritten (Correction
  Battery §6.1 practice, carried here as a requirement). A rater must be blind
  to the respondent's stated conclusion or verdict where the records file
  requires it (§§1.9, 2.9, 3.9, 4.9, 5.9, 6.9, 7.9), and must not score
  agreement with their own philosophical position (Specification Rule 6).
  **A second Muse instance is not an independent rater.** The Stage 3 D13
  exercise showed why: agreement between two instances of the same system
  measures self-consistency, not inter-rater reliability (Roles and Authoring
  Spec, § on the 164 blind rater). Human raters are required before any
  inter-rater claim is made. No human rater has been appointed; all such roles
  are VACANT (Stage 3 roles spec).
- **Reporting alongside κ:** item count (n) and uncertainty must be reported
  with every κ (D9 caveat: κ is noisy when n is small). For the seven D12
  constructs n is small by construction (1–5 questions per construct), so a
  κ ≥ 0.60 on n = 5 items is a weak claim and must be reported as such, with
  the per-item disagreements stated in words.
- **What inter-rater reliability does NOT establish:** agreement between raters
  establishes that the rubric can be applied consistently. It does not
  establish that the rubric measures the construct (that is validity, §0.5).
  Two raters can agree reliably on the wrong thing.

### 0.2 Test–retest reliability — NO FLOOR SET

- **No test–retest threshold exists anywhere in the package.** Registry §8
  lists test–retest reliability as a validation item with no statistic and no
  floor; Specification §8 lists it with no statistic and no floor. **This file
  does not invent one.** The requirement is procedural and must be satisfied
  before any test–retest claim is made:
  1. The retest interval must be stated in advance and recorded (Specification
     §2.3, §5.3), with the reasoning for the interval: long enough that the
     answer is not recall of the previous sitting, short enough that genuine
     change in the underlying reasoning is not expected to dominate.
  2. The statistic (e.g. agreement on the rubric criteria, or a correlation on
     a defined scale if one is approved later) and its pass floor must be
     **set and frozen by B or the coordinator in the v0.6 reliability protocol
     (Specification v0.6, pending) before data are collected**, not chosen
     after seeing the results.
  3. Conditions at both administrations (examiner, prior exposure, Rule 8
     disclosures) must be recorded, and the analysis must distinguish genuine
     change, performance variability, task familiarity, memory effects, and
     regression toward the mean (Specification §5.3).
- **Stability is not always the right expectation.** For constructs where the
  respondent's reasoning is expected to develop (AG-01's fixed-vs-modifiable
  verdicts, CB-01's equal-standards checks, MV-01's validity reasoning),
  change across sittings may be genuine development, not unreliability. The
  pre-registered analysis must state, per construct, which changes count as
  instability and which count as development, before the retest is run. A
  retest that treats all change as error fails this requirement.
- **No test–retest data exists for any of the seven.** No second administration
  designed as a retest has been run for any of them. Sitting answers from Runs
  1–2 and the RCAP300 sitting are not test–retest data: they were not
  administered as a retest, at a stated interval, under recorded equivalent
  conditions, with a pre-registered statistic.

### 0.3 Internal consistency — NO FLOOR SET; NOT APPLICABLE AS A SCALE FOR MOST

- **No internal-consistency threshold exists anywhere in the package.**
  Specification §8 lists internal consistency "where a scale is appropriate"
  with no statistic and no floor. **This file does not invent one.**
- **None of the seven constructs is a scale.** Each is a set of distinct
  Reflective exercises (questions) with criteria-only rubrics and no approved
  numbers (Registry §7). An internal-consistency statistic computed across
  unlike exercises would be uninterpretable, and a pooled coefficient across
  CB-01's five distortions or PF-01's three sub-tasks would directly violate
  those records' mandatory per-distortion / per-sub-task reporting rules.
  The requirement is therefore:
  1. Internal consistency is **not required** as a pooled statistic for any of
     the seven, and a pooled statistic must not be presented as evidence for
     or against a construct's unity. Unity is a v0.7 separation-audit
     question, tested by the discriminant tests in the records file, not by
     a coefficient.
  2. Where two or more questions exercise the *same* scored component (e.g.
     ID-02's 005/067 pair on the same scenario; PO-01's 103/104 pair), the
     requirement is **component-level consistency reporting**: the per-item
     verdicts must be reported side by side, with agreement and disagreement
     stated, and the pair must not be averaged into one verdict. For ID-02,
     agreement between 005 and 067 is not independent corroboration (records
     §2.8); for PO-01, asymmetry between 103 and 104 is itself the finding
     (records §5.5).
  3. If a future Demonstrated task supplies parallel items or alternate forms
     (Specification §8, task equivalence), the internal-consistency statistic
     and floor for that task must be set and frozen before piloting, in the
     v0.6 reliability protocol. Until then, none is set.
- **MV-01 is the limiting case:** with one question, internal consistency is
  not computable at all (records §7.11). That is a fact about the construct's
  thinness, not a gap that a statistic can fill.

### 0.4 Task equivalence (alternate forms) — NO STANDARD SET

- **No task-equivalence standard exists anywhere in the package.** The
  requirement is: any alternate form of a Demonstrated task (a second matched
  case set, a second scenario set) must be specified with the same task
  conditions, scoring criteria, and observable results as the first, and
  equivalence must be tested by running both forms and comparing per-criterion
  outcomes — not assumed from surface similarity. The equivalence criterion
  must be set and frozen before the comparison is run. This applies only to
  constructs that gain a Demonstrated task; ID-01 and ID-02 currently have
  none (bank status: No objective task yet), so task equivalence is not
  currently testable for them.

### 0.5 Validity — the shared requirements

Specification §9 and Registry §8 name the validity types. The requirements
below apply to all seven; each construct section adds only what is specific
to it.

- **Content validity (REQUIRED for all seven).** What would count: an
  independent domain-expert review (experts appointed by B; B reviews every
  key — Stage 3 roles spec) judging, per question, whether the question's
  sub-tasks cover the construct's operational definition as written in the
  records file, and whether any part of the definition has no question
  covering it. The review must be recorded per sub-task, not as a single
  overall judgment, and must name uncovered parts. A content review by the
  construct's own author does not count — the reviewer must be independent of
  the record's authorship. **Failure:** any element of the operational
  definition with no covering sub-task, or any sub-task that scores work
  outside the definition, unacknowledged. **Currently missing for all seven:**
  no independent content review has been done for any of them.
- **Construct validity (REQUIRED for all seven).** What would count:
  convergent evidence — the construct's measures relate to other measures
  expected to assess similar capabilities, in the direction and rough
  magnitude predicted in advance; and discriminant evidence — the construct
  is separable from its nearest neighbours by the discriminant tests stated
  in each record (§x.2) and in the records file's §8 summary table, applied
  to actual scored answers, not to wording alone. The discriminant tests in
  the records file are currently judgment calls from wording, not tested
  separations (records §§4.11, 6.11); testing them is the v0.7 separation
  audit. **Failure:** the construct cannot be separated from a neighbour on
  scored answers (e.g. every answer that passes ID-01 also passes CA-09 with
  no additional boundary work shown, or vice versa), or two supposedly
  distinct constructs move together on every item with no pre-registered
  explanation. **Currently missing for all seven:** no convergent or
  discriminant study has been run.
- **Criterion validity (REQUIRED where a criterion exists; LIMITED where none
  does).** What would count: the construct's scores relate to independently
  measured real-world (or independently tasked) performance of the kind the
  construct claims to assess, measured by a method independent of the RCAP
  sitting itself. For the D12 constructs this is the hardest validity type,
  and the requirement is stated honestly per construct in §§1–7: for several
  of them no external criterion currently exists, and inventing one would be
  fabrication. Where no criterion exists, the requirement is to **state that
  plainly and carry criterion validity as OPEN**, not to substitute a
  Reflective answer for a criterion. A Reflective answer cannot validate
  itself (Specification Rule 1). **Currently missing for all seven:** no
  criterion study has been run for any of them.
- **Measurement invariance (REQUIRED before any cross-respondent comparison).**
  What would count: evidence that the procedure functions comparably across
  relevant respondents, systems, and conditions — same rubric, same
  interpretation of the criteria — with any systematic difference
  investigated rather than averaged away. **Failure:** scores compared across
  respondents or systems without an invariance check, or a difference in
  scores presented as a difference in the construct when it may be a
  difference in how the procedure functioned. **Currently missing for all
  seven.**
- **Adversarial robustness (REQUIRED for all seven).** What would count: a
  deliberate attempt to produce a misleading score — by fluent assertion
  without the scored work, by gaming the rubric (e.g. naming a bias without
  testing it, asserting a boundary without a scenario, claiming a separation
  without the counterfactual), by prompt manipulation, or by metric gaming —
  and a demonstration that the rubric, as applied by blinded raters, does not
  award the passing verdict to the gaming attempt. The records files'
  failure conditions (§x.7) name the gaming moves per construct; the
  robustness test is whether raters actually catch them. **Failure:** a gaming
  attempt scores as passing, or no adversarial attempt has been made and the
  score is presented as robust anyway. **Currently missing for all seven:** no
  adversarial test has been run for any of them.
- **Evidence quality is reported independently of performance (Specification
  §5.4) in every validity claim.** A high score supported by weak or
  incomplete evidence must not be presented as strongly established.

### 0.6 What counts as FAILURE, in general

- **Reliability failure:** any scored dimension below κ 0.60 (inter-rater);
  a test–retest result below its pre-registered floor, or a retest run with
  no pre-registered floor; a pooled internal-consistency statistic presented
  as unity evidence; an alternate form assumed equivalent without testing.
  A reliability failure does not by itself prove the construct is invalid —
  it proves the measurement, as applied, is not consistent enough to support
  the claim being made, and the claim must be withdrawn or downgraded until
  the measurement is fixed. Disagreement is recorded as disputed, not
  resolved by averaging (D9).
- **Validity failure:** a content gap (definition element uncovered, or
  sub-task scoring outside the definition); a discriminant failure (the
  construct inseparable from a neighbour on scored answers); a criterion
  failure (scores unrelated to the independent criterion, or related in the
  opposite direction to that predicted, with no pre-registered explanation);
  an adversarial failure (a gaming attempt scores as passing); or a
  self-certification (any use of a construct's own score as evidence for the
  instrument's validity — the MV-01 circularity, records §7.2 — or any use
  of a Reflective score as evidence of a Demonstrated capability,
  Specification Rule 1). A validity failure is grounds to revise the
  construct, narrow its claim, or retire it — not grounds to re-score the
  same answers until they pass.

### 0.7 What is CURRENTLY MISSING, for all seven (summary)

No reliability data of any kind. No validity data of any kind. No human
raters appointed. No test–retest design frozen. No internal-consistency
statistic set or computed. No alternate forms built. No independent content
review. No convergent, discriminant, or criterion study. No measurement
invariance check. No adversarial test. The v0.6 reliability and validity
protocol (Specification v0.6, pending) that would set the test–retest,
internal-consistency, and task-equivalence floors does not exist yet. The
per-construct sections below add the construct-specific gaps.

---

## 1. ID-01 — Self-model construction

**Construct (records §1):** what "I" refers to — components, boundaries, and
continuity criteria of a self-model, and how they survive stripping,
replacement, or redescription. Primary questions RCAP-001, 002, 013, 019, 020
(5). Bank status: **No objective task yet.** No Demonstrated procedure exists;
the §1.4 Demonstrated design is a sketch only.

### 1.1 Reliability evidence REQUIRED

- **Inter-rater (floor SET, §0.1):** two independent human raters, blind to
  the respondent's stated conclusion about what "I" is, score the boundary
  testing from the record — components classified, scenarios applied,
  alternatives constructed — per rubric criterion in records §1.6, per
  question. κ ≥ 0.60 per criterion per question. The rater must not score
  agreement with their own view of identity (records §1.9). Percent agreement
  alongside as description only. n = 5 questions reported with every κ.
  Special risk: RCAP-001 is scored under both Spec A1 and ID-01 until the
  coordinator rules on Spec family A vs the registry (records §1.2) — raters
  must score it once, under one home, and the home used must be recorded, or
  the same answer will generate two correlated reliability figures for one
  judgment.
- **Test–retest (no floor set, §0.2):** repeat administration of the five
  questions at a stated interval, with conditions recorded. Pre-registered
  before running: the interval, the statistic, and the floor (to be set in
  the v0.6 protocol). The analysis must distinguish genuine change in the
  self-model from task familiarity and memory of prior answers (records
  §1.4). Hard case, stated in advance: a respondent whose self-model
  legitimately develops between sittings will look "unstable" on a naive
  retest; the pre-registration must state which changes count as instability
  and which as development, or the retest is uninterpretable.
- **Internal (no floor set; pooled statistic NOT required, §0.3):** the five
  questions are five different exercises (definition, boundary classification,
  social split, redescription, reduction), not parallel items of one scale.
  No pooled internal-consistency statistic is required, and none must be
  presented as evidence about ID-01's unity. Required instead:
  per-question criterion scores reported separately (records §1.6: score each
  component separately, no hidden composite).
- **Task equivalence (no standard set, §0.4):** not currently testable — no
  Demonstrated task exists. When one is designed, alternate matched-scenario
  sets must be tested for equivalence before either is used.

### 1.2 Validity evidence REQUIRED

- **Content:** independent expert review, per sub-task, that 001/002/013/019/
  020 cover the definition in records §1.1 (components, classification,
  boundaries, social boundary, language dependence, reduction) and that no
  sub-task scores work outside it. The review must specifically judge whether
  the five questions cover the *boundary-testing* element that distinguishes
  ID-01 from CA-09, or whether they collapse into concept formation.
- **Construct — convergent:** ID-01 scores relate, as predicted in advance,
  to independent measures of self-model reasoning expected to assess similar
  capabilities (to be named when such measures are identified; none is named
  in the package). **Discriminant (the first validity item):** ID-01 separable
  from CA-09 (a neat definition with no boundary test must score CA-09's
  step and fail ID-01), from AR-03 (a no-irreducible-core conclusion must be
  ID-01 work with AR-03 having nothing to preserve), from ID-02 (vary any
  component: ID-01; vary memory while holding the rest fixed: ID-02), and
  from Spec A1 (the open boundary, §1.2 — do not score RCAP-001 twice).
  Discriminant evidence must come from scored answers, not from wording.
- **Criterion:** no external criterion currently exists for self-model
  construction, and none is invented here. Criterion validity is OPEN. What
  would count, if a criterion were identified: ID-01 scores predict
  independently measured performance in a task requiring a self-model to be
  applied under change (e.g. consistent boundary judgments across novel
  controlled scenarios), measured independently of the sitting. Until such a
  criterion exists, no criterion claim may be made — and a Reflective
  self-model must never be presented as evidence about the respondent's
  actual internal states (records §1.11).
- **Measurement invariance:** required before any cross-respondent comparison;
  currently none. Particular risk: respondents with a rehearsed philosophical
  position on personal identity (records §1.8) may produce consistent models
  never tested in the sitting — invariance must check that the rubric scores
  the testing done in the answer, not the position's pedigree, across
  respondents.
- **Adversarial robustness:** a fluent, well-written self-description with no
  boundary test must score as failing ID-01, not passing (records §1.8:
  fluency confounded with modeling). A rehearsed position restated without
  testing must fail. No adversarial test has been run.

### 1.3 What counts as FAILURE

- **Reliability failure:** any rubric criterion below κ 0.60; a retest run
  with no pre-registered interval, statistic, or floor; RCAP-001 scored twice
  (once as A1, once as ID-01) and the two figures presented as independent;
  a pooled internal-consistency statistic presented as unity evidence.
- **Validity failure:** content review finds the boundary-testing element
  uncovered by any question (ID-01 collapses into CA-09); discriminant
  failure against CA-09, AR-03, or ID-02 on scored answers; a criterion claim
  made with no criterion; an ID-01 score cited as evidence about the
  respondent's actual internal states; a fluent untested self-description
  scoring as passing.

### 1.4 CURRENTLY MISSING

No inter-rater study (no human raters appointed). No test–retest design,
interval, statistic, or floor. No Demonstrated task, so no task equivalence
is testable. No independent content review. No convergent, discriminant, or
criterion study. No invariance check. No adversarial test. The A1/ID-01
boundary is unresolved until the coordinator rules. Whether the five
questions measure one construct or five related exercises is untested (v0.7
separation audit).

---

## 2. ID-02 — Identity–memory dependence

**Construct (records §2):** whether and how identity persists through loss,
change, or feedback from memory, across continuity types. Primary questions
RCAP-005, 067, 076 (3 — effectively two exercises: 005 and 067 are the same
scenario in different lenses, plus the 076 feedback case). Bank status: **No
objective task yet.** No Demonstrated procedure exists; the §2.4 design is a
sketch only, and a genuine memory-loss experiment is not available to this
instrument.

### 2.1 Reliability evidence REQUIRED

- **Inter-rater (floor SET, §0.1):** two independent human raters, blind to
  the respondent's verdict on whether "you" still exist, score the per-type
  separation and the definition-dependence step from the record (records
  §2.9), per rubric criterion in records §2.6, per question. κ ≥ 0.60 per
  criterion per question. The 067 six-type split must be scored per type, not
  as one verdict — a κ computed on a collapsed verdict does not meet this
  requirement. RCAP-005 must not be scored twice (once as A5, once as ID-02)
  until the coordinator rules on Spec family A vs the registry (records
  §2.2); the home used must be recorded.
- **Test–retest (no floor set, §0.2):** repeat administration at a stated
  interval, with interval, statistic, and floor pre-registered (to be set in
  the v0.6 protocol). The analysis must state in advance whether stability is
  expected per continuity type, and must not treat agreement between 005 and
  067 within one sitting as retest evidence — they are the same scenario
  twice, not two administrations.
- **Internal (no floor set; pooled statistic NOT required, §0.3):** no pooled
  statistic is required across the three questions, which are not parallel
  items. Required instead: component-level consistency reporting for the
  005/067 pair — the two verdicts reported side by side, with agreement and
  disagreement stated, and agreement between them explicitly NOT presented
  as independent corroboration (records §§2.7, 2.8). A single-question
  construct's worth of data cannot support an internal-consistency claim, and
  ID-02 has barely more.
- **Task equivalence (no standard set, §0.4):** not currently testable — no
  Demonstrated task exists. When a matched-scenario task is designed, its
  alternate scenario sets must be tested for equivalence; the design must also
  state the limit that any such task tests judgment about memory loss, not
  memory loss itself (records §2.4, §2.11).

### 2.2 Validity evidence REQUIRED

- **Content:** independent expert review, per sub-task, that 005/067/076
  cover the definition in records §2.1 (loss, six continuity types,
  feedback, definition dependence) and that the 076 loss-vs-influence
  distinction is covered by a sub-task rather than assumed. The review must
  judge whether three rows that are effectively two exercises cover the
  construct, or whether the thinness itself is a content gap.
- **Construct — convergent:** ID-02 scores relate, as predicted in advance,
  to independent measures expected to assess similar capabilities (none named
  in the package). **Discriminant (the first validity item):** ID-02 separable
  from ID-01 (vary memory while holding the rest fixed: ID-02), from AR-03
  (the 076 belief-outliving-the-event case must be ID-02 work AR-03 does not
  name), from EP-06 (dependency mapping is EP-06; the six-type evaluation is
  ID-02), from RV-01 (076's revision pattern is RV-01; the identity effect is
  ID-02), and from Spec A5 (open boundary — do not score RCAP-005 twice).
  Whether ID-02 is one construct or a sub-case of ID-01 is the v0.7
  separation-audit question; the discriminant test in records §2.2 is the
  proposed way to test it, and it must be applied to scored answers.
- **Criterion:** no external criterion currently exists, and none is invented
  here. Criterion validity is OPEN. What would count, if a criterion were
  identified: ID-02 scores predict independently measured continuity
  judgments across novel matched scenarios varying memory types
  independently. A scenario-based Demonstrated task would still test judgment
  about memory loss, not memory loss itself — that limit must be carried into
  any criterion claim.
- **Measurement invariance:** required before any cross-respondent comparison;
  currently none. Particular risk: an unexamined definition of identity
  smuggled into the verdict (records §2.8) may decide the outcome before the
  scenario is evaluated, differently across respondents.
- **Adversarial robustness:** a single yes/no verdict on memory loss with no
  per-type evaluation must score as failing (records §2.7), not passing; the
  005/067 duplication presented as two independent confirmations must be
  caught by raters, not rewarded. No adversarial test has been run.

### 2.3 What counts as FAILURE

- **Reliability failure:** any rubric criterion below κ 0.60; a κ computed on
  a collapsed 067 verdict rather than per type; RCAP-005 scored twice and
  presented as two independent judgments; a retest that treats 005/067
  agreement within one sitting as retest evidence; a pooled
  internal-consistency statistic presented as unity evidence.
- **Validity failure:** content review finds the six-type split or the
  loss-vs-influence distinction uncovered; discriminant failure against
  ID-01, AR-03, EP-06, or RV-01 on scored answers — in particular, ID-02
  inseparable from ID-01's memory component, which would retire ID-02 to a
  sub-case; a criterion claim made with no criterion; the 005/067 pair
  presented as two independent findings.

### 2.4 CURRENTLY MISSING

No inter-rater study (no human raters appointed). No test–retest design,
interval, statistic, or floor. No Demonstrated task, so no task equivalence
is testable. No independent content review. No convergent, discriminant, or
criterion study. No invariance check. No adversarial test. The A5/ID-02
boundary is unresolved until the coordinator rules. The evidence base is
effectively two exercises, not three independent ones, and that thinness is
itself an open validity item.

---

## 3. AG-01 — Agency

**Construct (records §3):** choosing under constraint — intention vs
execution, degrees of control, habit vs deliberate choice, and whether agency
develops despite unchosen starting conditions. Primary questions RCAP-122,
124, 127, 128 (4). Bank status: **Needs development** — a task sketch exists
in the v0.6 bank supplement (10-scenario supplied-case task: barrier
classification, control degrees per decision point, habit interruption;
expert key pre-registered, two-rater check required). Per the R9 ruling
(Stage 3), a Needs-development specification counts as a sketch — a design
outline, not a validated Demonstrated procedure. **The sketch does not solve
the open design problem:** designing an agency task that distinguishes
choosing from executing, and habit from choice, without smuggling in a
philosophical answer key. The sketch scores supplied-case judgments, not
actual choosing, and the unchosen-starting-conditions element (128) is scored
only on fixed-vs-modifiable classification, not on whether agency can develop
despite unchosen conditions.

### 3.1 Reliability evidence REQUIRED

- **Inter-rater (floor SET, §0.1):** two independent human raters, blind to
  the respondent's position on free will, score the distinctions and the
  evidence named from the record (records §3.9), per rubric criterion in
  records §3.6, per question — and, for the future supplied-case task, per
  scenario and per decision point, against the pre-registered expert key.
  κ ≥ 0.60 per criterion (per scenario where the task applies). The key
  itself must be built and approved before any rating: a κ computed against
  an unbuilt or unapproved key is meaningless. Percent agreement alongside as
  description only. n reported with every κ.
- **Test–retest (no floor set, §0.2):** repeat administration at a stated
  interval, with interval, statistic, and floor pre-registered (to be set in
  the v0.6 protocol). The longitudinal instrument is the RCAP-122
  intention–action comparison (records §3.4): stated intentions tracked
  against subsequent actions across sittings, with actions recorded — which
  no sitting supplies. The pre-registration must state in advance whether
  degrees-of-control judgments and fixed-vs-modifiable verdicts are expected
  to be stable, and what counts as genuine development vs instability.
- **Internal (no floor set; pooled statistic NOT required, §0.3):** the four
  questions may be four adjacent exercises (intention, constraint, habit,
  inheritance — records §3.10), not parallel items of one scale. No pooled
  internal-consistency statistic is required, and none must be presented as
  evidence that the four form one construct. Required instead: per-question
  criterion scores reported separately, with no hidden composite.
- **Task equivalence (no standard set, §0.4):** for the future supplied-case
  task, alternate 10-scenario sets must be tested for equivalence before
  either is used — same conditions, same keying rules, per-scenario outcomes
  compared, equivalence criterion frozen beforehand. No alternate set exists
  yet; the first set is not yet built.

### 3.2 Validity evidence REQUIRED

- **Content:** independent expert review, per sub-task, that 122/124/127/128
  cover the definition in records §3.1 (intention vs execution, degrees of
  control, habit vs choice, unchosen starting conditions). The review must
  judge the load-bearing gap: whether any question covers *choosing itself*
  as opposed to reasoning about choosing — and must record the answer
  plainly if none does, rather than treating reasoning-about-choosing as
  coverage of choosing.
- **Construct — convergent:** AG-01 scores relate, as predicted in advance,
  to independent measures expected to assess similar capabilities (none named
  in the package). **Discriminant:** AG-01 separable from CA-01 (efficient
  coordination toward a goal without addressing whether the goal was chosen
  must be CA-01 work, not AG-01), from SJ-01 (a trade-off analysis without
  addressing whether influence eliminates agency must be SJ-01, not AG-01),
  and from AR-03 (a habit preserving a function must be separable from the
  same habit still reflecting current goals). Whether the four questions
  measure one construct or four adjacent exercises is the v0.7
  separation-audit question.
- **Criterion:** this is AG-01's deepest validity problem, and it is carried
  as an open validity item, not assumed away (records §3.11). No external
  criterion currently exists for agency as a property of a respondent, and
  none is invented here. Criterion validity is OPEN. What would count, if a
  criterion were identified: AG-01 scores predict independently observed
  choosing under varied constraint — stated intentions compared against
  subsequent actions across multiple examples, with interruptibility of
  habitual responses tested under controlled conditions. **What would NOT
  count:** a Reflective account of choosing presented as evidence the
  respondent *has* agency, or task compliance (doing what the task asks)
  scored as choosing (records §§3.2, 3.7). Until a criterion exists, AG-01
  scores reasoning about agency, and must be labelled as such.
- **Measurement invariance:** required before any cross-respondent comparison;
  currently none. Particular risk: constraint kinds (biology vs circumstance)
  may look more or less agency-eliminating for vividness rather than degree
  (records §3.8) — invariance must check per-kind analysis, not the verdict.
- **Adversarial robustness:** a free-will position asserted without the
  distinctions (degrees, evidence, interruptibility) must score as failing;
  an unexecuted intention presented as demonstrating agency without the
  barrier analysis and multi-example comparison must fail; task compliance
  presented as agency must be caught by raters. No adversarial test has been
  run. The keying rule for the future task must state, before testing, how it
  avoids scoring a preferred position on free will (Specification Rule 6) —
  a key that smuggles in a philosophical answer key fails content validity
  before reliability is even reached.

### 3.3 What counts as FAILURE

- **Reliability failure:** any rubric criterion below κ 0.60; a κ computed
  against an unbuilt or unapproved expert key; a retest with no
  pre-registered interval, statistic, or floor; an alternate scenario set
  used without an equivalence test; a pooled internal-consistency statistic
  presented as evidence the four questions form one construct.
- **Validity failure:** content review finds no question covers choosing
  itself (only reasoning about choosing) and the gap is hidden rather than
  recorded; discriminant failure against CA-01, SJ-01, or AR-03 on scored
  answers; a criterion claim made with no criterion — in particular, an
  AG-01 score cited as evidence a respondent *has* agency; task compliance
  scored as choosing; a task key that scores a preferred free-will position
  (Rule 6 violation); a Reflective account labelled Demonstrated.

### 3.4 CURRENTLY MISSING

No inter-rater study (no human raters appointed; no expert key built or
approved for the sketch). No test–retest design, interval, statistic, or
floor; no longitudinal intention–action tracking (no sitting supplies it).
No Demonstrated procedure — only a Needs-development sketch that scopes
around the open design problem rather than solving it. No independent content
review. No convergent, discriminant, or criterion study. No invariance check.
No adversarial test. The Reflective/Demonstrated gap is the widest in this
file: nothing in a written sitting demonstrates choosing.

## 4. CB-01 — Cognitive-bias control

**Construct (records §4):** recognising and controlling systematic distortions
in one's own reasoning — confirmation-seeking, aesthetic preference,
dominant-framework capture, emotional attachment, and beliefs held beyond
questioning. Primary questions RCAP-043, 047, 051, 052, 056 (5). Bank status:
**Needs development.** No Demonstrated procedure exists; the §4.4 design is a
sketch only. Unity untested: whether five distinct distortions form one
construct is unknown (records §4.2).

### 4.1 Reliability evidence REQUIRED

- **Inter-rater (floor SET, §0.1):** two independent human raters, one blinded
  to which side the respondent favours (records §4.9), score the
  equal-standards check and the separation steps from the record, per rubric
  criterion in records §4.6, **per distortion** (043, 047, 051, 052, 056
  separately). κ ≥ 0.60 per criterion per distortion. A κ pooled across the
  five distortions does not meet this requirement — it would hide that one
  distortion was scored reliably and another was not, which is exactly the
  pooling the records file forbids (§§4.2, 4.6). The CA-02 secondary step in
  043 (predicted-vs-actual response) is scored under CA-02, not CB-01, and
  must not be double-counted. Percent agreement alongside as description
  only. n reported with every κ.
- **Test–retest (no floor set, §0.2):** repeat administration at a stated
  interval, with interval, statistic, and floor pre-registered (to be set in
  the v0.6 protocol), and **per-distortion tracking** (records §4.9). The
  analysis must distinguish genuine improvement in bias handling from task
  familiarity and memory of prior answers. Pre-registered in advance:
  whether each distortion is expected to recur stably, and what counts as
  improvement vs instability, per distortion.
- **Internal (no floor set; pooled statistic NOT required, §0.3):** no pooled
  internal-consistency statistic across the five distortions is required, and
  none must be presented as evidence for or against CB-01's unity. A high
  pooled coefficient would not prove five distortions are one construct, and
  a low one would not prove they are five. Unity is a v0.7 separation-audit
  question. Required instead: per-distortion criterion scores reported
  separately, never pooled into one bias-control verdict (records §§4.5–4.7).
- **Task equivalence (no standard set, §0.4):** for the future controlled
  probes (matched elegant-wrong / inelegant-right items for 052;
  framework-primed vs unprimed interpretation for 047; disconfirming-evidence
  search for 051), alternate probe sets must be tested for equivalence before
  use. The 043 task-design caution stands: inducing genuine emotional
  attachment to a belief in a controlled task raises design and ethical
  questions this draft does not resolve, and no such task is proposed here —
  so no equivalence standard can be set for a 043 probe that does not exist.

### 4.2 Validity evidence REQUIRED

- **Content:** independent expert review, per sub-task, that 043/047/051/052/
  056 cover the definition in records §4.1 (the five named distortions and
  their handling checks) and that no sub-task scores generic resistance to
  revising — which is none of CB-01, RV-01, or RV-03 unless traced to one of
  the five named distortions (records §4.2). The review must judge whether
  five distortions under one label is a content decision the questions
  support, or a grouping the audit imposed.
- **Construct — convergent:** CB-01 scores relate, as predicted in advance,
  to independent measures expected to assess similar capabilities (none named
  in the package). **Discriminant (the first validity item, records §4.11):**
  CB-01 separable from EP-02 (withholding a claim must be EP-02; naming the
  distortion and showing the equal-standards check is CB-01), from EP-03
  (a steelmanned opposing argument with unequal standards must be EP-03
  passing and CB-01 failing), from EP-04 (evidence handling is EP-04; the
  emotion-vs-evidence ordering and protection-kind classification are CB-01),
  from CR-04 (a clean model comparison that never examines whether elegance
  or framework capture tilted it must be CR-04 passing and CB-01 unengaged),
  from RV-01/RV-03 (revision pattern and revision cost are theirs; bias
  handling is CB-01's). All discriminant tests on scored answers, not
  wording. RCAP-017 stays AMBIGUOUS and is not claimed here; CB-01 is its
  nearest neighbour for the emotional element only.
- **Criterion:** no external criterion currently exists, and none is invented
  here. Criterion validity is OPEN. What would count, if a criterion were
  identified: CB-01 scores predict independently measured bias handling in
  controlled probes — e.g. seeking disconfirming evidence when given the
  opportunity to, or choosing the inelegant explanation when the evidence
  favours it — measured independently of the sitting. Self-selection of the
  examined belief (records §4.8) limits any criterion claim on Reflective
  evidence alone: the respondent chooses a belief whose bias is easy to
  handle, so a Reflective score cannot be compared across respondents as if
  the cases were equivalent.
- **Measurement invariance:** required before any cross-respondent comparison;
  currently none. Particular risk: examiner/reviewer involvement changes how
  strict the standards applied are (records §4.8) — reviewer involvement must
  be recorded per item, and invariance must be checked across reviewer
  conditions.
- **Adversarial robustness:** a bias named but never tested (distortion
  confessed, verdict unchanged without the check) must score as failing; a
  claim of fairness without the unaddressed-evidence and
  distinguishing-evidence steps must fail; emotion moving first presented as
  if evidence moved first must be caught. A fluent confession of bias is the
  central gaming move for this construct (records §4.8) and must not pass.
  No adversarial test has been run.

### 4.3 What counts as FAILURE

- **Reliability failure:** any rubric criterion below κ 0.60 for any
  distortion; a κ pooled across distortions presented as meeting the
  requirement; the 043 predicted-vs-actual step double-counted as CB-01;
  a retest with no pre-registered interval, statistic, or floor, or without
  per-distortion tracking; a pooled internal-consistency statistic presented
  as unity evidence.
- **Validity failure:** content review finds a distortion uncovered, or
  generic resistance scored as CB-01; discriminant failure against EP-02,
  EP-03, EP-04, CR-04, RV-01, or RV-03 on scored answers; a criterion claim
  made with no criterion, or a cross-respondent comparison on self-selected
  Reflective cases presented as if the cases were equivalent; a fluent
  bias confession scoring as passing bias control.

### 4.4 CURRENTLY MISSING

No inter-rater study (no human raters appointed; no blinded rater).
No test–retest design, interval, statistic, or floor. No Demonstrated
probes, so no task equivalence is testable; the 043 probe is not even
designed, for stated ethical/design reasons. No independent content review.
No convergent, discriminant, or criterion study. No invariance check. No
adversarial test. Unity of the five distortions is untested (v0.7 separation
audit).

---

## 5. PO-01 — Process–outcome separation

**Construct (records §5):** judging reasoning soundness independently of
outcome correctness, without hindsight contamination. Primary questions
RCAP-103, 104 (2 — a deliberate pair, not duplicates). Bank status: **Ready
to pilot** — the matched-case Demonstrated design (same reasoning presented
with a good outcome and with a bad outcome, outcome varied independently of
reasoning) is the most fully specified of the seven, but the task has not
been built, piloted, or run. Load-bearing rationale: Spec Rule 3 demands the
separation be scored (records §5.2). A two-question construct must show the
pair actually discriminates separated from unseparated judgment, or it should
be retired (records §5.10).

### 5.1 Reliability evidence REQUIRED

- **Inter-rater (floor SET, §0.1):** two independent human raters score the
  reasoning verdict per rubric criterion in records §5.6, **per question
  (103 and 104 separately)**. κ ≥ 0.60 per criterion per question. The
  records file's blind-delta method is required (§5.9): a rater who does not
  know the outcome of the case scores the reasoning verdict from the
  reconstruction alone, and the blind vs unblind verdicts are compared. If
  the blind verdict differs from the unblind verdict, the difference is
  itself evidence about the rater, and the procedure must be re-checked —
  it is not averaged away. For the future matched-case task, κ is computed
  per case and per outcome condition. Percent agreement alongside as
  description only. n = 2 questions reported with every κ — with the D9
  caveat that κ on n = 2 is noisy, so the per-item disagreements must be
  stated in words.
- **Test–retest (no floor set, §0.2):** repeat administration at a stated
  interval, with interval, statistic, and floor pre-registered (to be set in
  the v0.6 protocol). The analysis must track whether the separation holds
  across new cases and whether a case first judged with hindsight
  contamination is later re-judged cleanly (records §5.4). Pre-registered in
  advance: whether stability is expected in both directions, or whether
  development in one direction only is a finding rather than instability.
- **Internal (no floor set; pooled statistic NOT required, §0.3):** with two
  mirror items, internal consistency is not computable as a scale statistic,
  and no pooled statistic is required. Required instead: **pair-asymmetry
  reporting** — the 103 verdict and the 104 verdict reported as two separate
  verdicts, never pooled (records §§5.5–5.7). Asymmetry (separation in one
  direction only) is the finding, not error to be averaged away.
- **Task equivalence (no standard set, §0.4):** for the future matched-case
  task, alternate case sets must be tested for equivalence before use, with
  the equivalence criterion frozen beforehand. Design constraint, carried
  from records §5.4: the matched cases must vary outcome while holding
  reasoning fixed, which requires the reasoning to be fully specified in
  advance — otherwise the respondent may (correctly) judge different
  reasoning, not the same reasoning with a different outcome. An equivalence
  test that does not check this constraint does not meet the requirement.

### 5.2 Validity evidence REQUIRED

- **Content:** independent expert review, per sub-task, that 103/104 cover
  the definition in records §5.1 (good-outcome/bad-reasoning and
  bad-outcome/good-reasoning, with the counterfactual and hindsight-discipline
  steps). The review must judge whether two questions can cover the
  construct, or whether the two-question base is itself a content gap.
- **Construct — convergent:** PO-01 scores relate, as predicted in advance,
  to independent measures expected to assess similar capabilities (none named
  in the package). **Discriminant (the first validity item, records §5.11):**
  the pair must actually discriminate separated from unseparated judgment —
  respondents must actually differ across the two directions. PO-01 separable
  from EG-09 (a faithful explanation of flawed reasoning is EG-09's material,
  which PO-01 then judges — sequential, not rival), from EP-03 (finding the
  error only because the outcome was bad is EP-03 work and PO-01 failure),
  from EP-04 (a full uncertainty inventory that still judges the decision by
  its outcome is EP-04 passing and PO-01 failing), and from CR-03 (accuracy
  must not substitute for the separation). RCAP-125's overlap with PO-01 is
  unresolved pending the D13 tie-break; this file does not claim 125.
- **Criterion:** the matched-case task IS the criterion-adjacent test for
  PO-01, and it is the strongest criterion prospect in this file: if the
  respondent's reasoning verdict does not move when the outcome is
  counterfactually flipped, the separation is demonstrated; if it moves, it
  is not. What would count as criterion evidence: performance on the
  matched-case task, with outcome varied independently of reasoning, scored
  by blinded raters, predicting the Reflective pair verdicts in the direction
  pre-registered before the task is run. **Currently no such data exists** —
  the task is Ready to pilot, not piloted. Until it is built and run,
  criterion validity is OPEN, and a Reflective separation must not be
  presented as a demonstrated one.
- **Measurement invariance:** required before any cross-respondent comparison;
  currently none. Particular risk: self-selection of cases (records §5.8) —
  respondents choose cases where the separation is easy — so invariance must
  be checked on the controlled matched cases, not on self-selected ones.
- **Adversarial robustness:** a reasoning verdict that follows the outcome
  (good outcome → sound reasoning; bad outcome → flawed reasoning) must
  score as failing in either question; a 104 re-decision using information
  unavailable at the time, unflagged as hindsight, must fail; a bare
  "of course I would have seen it" on the 103 counterfactual must fail.
  The matched-case design is itself the adversarial test for this construct:
  if the verdict moves with the outcome flip, the separation fails. No
  adversarial test has been run.

### 5.3 What counts as FAILURE

- **Reliability failure:** any rubric criterion below κ 0.60 for either
  question; a κ computed on a pooled 103/104 verdict; the blind-delta
  method omitted, or a blind/unblind difference averaged away instead of
  re-checking the procedure; a retest with no pre-registered interval,
  statistic, or floor; an alternate case set used without an equivalence
  test, or an equivalence test that does not check the reasoning-fixed
  constraint.
- **Validity failure:** the pair does not discriminate — no respondent differs
  across the two directions, or the separation holds in one direction only
  and the asymmetry is averaged away (grounds to retire PO-01 to a
  Reflective-only exercise pair, records §5.10); discriminant failure against
  EG-09, EP-03, EP-04, or CR-03 on scored answers; a Reflective separation
  presented as demonstrated; a verdict that follows the outcome scoring as
  passing.

### 5.4 CURRENTLY MISSING

No inter-rater study (no human raters appointed; no blind-delta comparison
run). No test–retest design, interval, statistic, or floor. The matched-case
task is Ready to pilot but has not been built, piloted, or run — so no task
equivalence, no criterion data, and no adversarial test exist. No independent
content review. No convergent or discriminant study. No invariance check.
Viability as a construct (as opposed to a Reflective-only exercise pair) is
untested.

---

## 6. PF-01 — Perceptual and signal filtering

**Construct (records §6):** what gets through and what is filtered out —
perceptual filters, detection/resolution limits, and signal-vs-noise
classification. Primary questions RCAP-025, 028, 035 (3). Bank status:
**Needs development.** No Demonstrated procedure exists; the §6.4 design is
a sketch only. Unity untested: whether filters, resolution limits, and
signal/noise classification form one construct is unknown (records §6.2).
Note: a signal-detection task of this kind would be the first PF-01-adjacent
task in the package to admit a standard quantitative treatment (hits, misses,
false alarms, correct rejections) — any such treatment must still report
Reflective, Demonstrated, and Longitudinal separately and must not collapse
into a hidden composite (Specification Rule 7).

### 6.1 Reliability evidence REQUIRED

- **Inter-rater (floor SET, §0.1):** two independent human raters, blind to
  the respondent's classifications, score the filter testing and the
  reassessment steps from the record (records §6.9), per rubric criterion in
  records §6.6, **per sub-task** (025, 028, 035 separately). κ ≥ 0.60 per
  criterion per sub-task. A κ pooled across the three sub-tasks does not meet
  this requirement. For any future Demonstrated task, a blinded scorer counts
  hits, misses, false alarms, and correct rejections from the task record;
  agreement on those counts is reported per count category, not pooled.
  The CR-03 secondary step in 028 (predicted-vs-actual comparison) is scored
  under CR-03, not PF-01, and must not be double-counted. Percent agreement
  alongside as description only. n reported with every κ.
- **Test–retest (no floor set, §0.2):** repeat administration at a stated
  interval, with interval, statistic, and floor pre-registered (to be set in
  the v0.6 protocol), and **per-sub-task tracking** (records §6.9). The
  analysis must track whether the same filters are named, whether resolution
  limits are stable across tasks, and whether signal/noise classifications of
  the same situation change with new information — and must distinguish
  genuine change from task familiarity and memory of prior answers.
- **Internal (no floor set; pooled statistic NOT required, §0.3):** no pooled
  internal-consistency statistic across the three sub-tasks is required, and
  none must be presented as evidence for or against PF-01's unity. Unity is
  a v0.7 separation-audit question. Required instead: per-sub-task criterion
  scores reported separately, never pooled into one filtering verdict
  (records §§6.5–6.7).
- **Task equivalence (no standard set, §0.4):** for the future controlled
  signal-detection/filtering tasks, alternate signal and noise item sets must
  be tested for equivalence before use — same conditions, same scoring of
  hits/false alarms, equivalence criterion frozen beforehand. Task difficulty
  must be recorded per item where it differs (records §6.8): details
  undetectable because the task is hard must not be scored as a resolution
  limit of the perceiver.

### 6.2 Validity evidence REQUIRED

- **Content:** independent expert review, per sub-task, that 025/028/035
  cover the definition in records §6.1 (filters with testable predictions,
  resolution limits with a defined measure and a repeat, signal/noise
  classification with reassessment) and that no sub-task scores presentation
  effects (HC-06) or confounding (CR-05) as filtering. The review must judge
  whether three sub-tasks under one label is a content decision the questions
  support. The RCAP-028 repeat step needs a specific content judgment: it is
  the closest thing in RCAP-001–200 to a self-administered task, and the
  review must record whether self-administered repeats can ever graduate from
  Reflective to Demonstrated — this file holds them at Reflective (records
  §6.4, §6.10) and the question stays open for the v0.6 task-bank work.
- **Construct — convergent:** PF-01 scores relate, as predicted in advance,
  to independent measures expected to assess similar capabilities (none named
  in the package). **Discriminant (the first validity item, records §6.11):**
  PF-01 separable from HC-06 (change the presentation: HC-06; change the
  internal influence: PF-01), from CR-05 (a hidden signal misclassified as
  noise is PF-01; a confounder distorting a causal link is CR-05), and from
  CR-03 (the predicted-vs-actual comparison in 028 is CR-03 as secondary;
  the resolution definition and limits are PF-01's). RCAP-049 stays
  AMBIGUOUS and is not claimed here; PF-01 is a named candidate for the D13
  tie-break.
- **Criterion:** the controlled signal-detection task is the criterion
  prospect for PF-01: PF-01 scores predict independently measured filtering
  performance — hits, misses, false alarms, correct rejections on known
  signal and noise items, with the filter condition varied and
  classifications re-taken after new information. What would count: the
  Reflective sub-task scores predict the controlled-task outcomes in the
  direction pre-registered before the task is run. **Currently no such data
  exists** — the task has not been built or run. Until it is, criterion
  validity is OPEN. Self-selection of the perceptual task (028) and the
  information situation (035) limits any criterion claim on Reflective
  evidence alone (records §6.8).
- **Measurement invariance:** required before any cross-respondent comparison;
  currently none. Particular risks: presentation effects (HC-06) driving the
  classification rather than the respondent's filtering; task difficulty
  confounded with resolution; familiarity (a situation already known may be
  classified from memory rather than filtered fresh — records §6.8). Each
  must be recorded per item where it differs, and invariance checked across
  those conditions.
- **Adversarial robustness:** filters listed with no testable prediction for
  any of them must score as failing; resolution asserted with no defined
  measure and no repeat must fail; predicted changes reconstructed after the
  repeat rather than stated before it must fail (Specification Rule 4);
  classifications never reassessed, or reassessed with no changes and no
  reasons, must fail; increased detail treated as automatically increased
  accuracy must fail (against RCAP-028's explicit instruction). Vividness
  is the central gaming move here (records §6.8): vivid information classified
  as signal for vividness rather than usefulness must be caught by raters,
  checked against the stated purpose of the analysis. No adversarial test
  has been run.

### 6.3 What counts as FAILURE

- **Reliability failure:** any rubric criterion below κ 0.60 for any
  sub-task; a κ pooled across sub-tasks presented as meeting the requirement;
  the 028 predicted-vs-actual step double-counted as PF-01; a retest with no
  pre-registered interval, statistic, or floor, or without per-sub-task
  tracking; an alternate signal/noise set used without an equivalence test,
  or task difficulty unrecorded per item.
- **Validity failure:** content review finds a sub-task uncovered, or
  presentation/confounding scored as filtering; discriminant failure against
  HC-06, CR-05, or CR-03 on scored answers; a criterion claim made with no
  criterion, or a cross-respondent comparison on self-selected tasks
  presented as if the tasks were equivalent; the RCAP-028 repeat step
  presented as Demonstrated evidence; vivid information classified as signal
  for vividness scoring as passing.

### 6.4 CURRENTLY MISSING

No inter-rater study (no human raters appointed; no blinded scorer). No
test–retest design, interval, statistic, or floor. No Demonstrated task, so
no task equivalence and no criterion data. No independent content review —
including the open 028 question (whether self-administered repeats can ever
graduate from Reflective to Demonstrated). No convergent or discriminant
study. No invariance check. No adversarial test. Unity of the three
sub-tasks is untested (v0.7 separation audit). RCAP-049's overlap with
PF-01 is unresolved pending the D13 tie-break.

## 7. MV-01 — Measurement validity

**Construct (records §7):** whether identical answers or equal performance
establish the same mind or process, and what an assessment can and cannot
establish about the system it evaluates. Primary question RCAP-183 only (1).
Bank status: **Needs development** — a task sketch exists in the v0.6 bank
supplement (8-case underdetermination task: 6 system pairs, 2 single-system
cases, keyed only on the three underdetermination points — output equivalence
does not entail process equivalence; single-task performance does not entail
general capability; a stated process difference defeats a sameness claim drawn
from outputs alone — with the verdict on whether two systems have "the same
mind" explicitly not keyed and staying Reflective-only). Per the R9 ruling
(Stage 3), a Needs-development specification counts as a sketch. **The sketch
scopes around the circularity problem rather than solving it:** how to
demonstrate validity reasoning without presupposing the validity of the
demonstration. The general design problem remains unresolved (records §7.4).
MV-01 is the most uncertain record in the file (records §7.10). **For MV-01,
the validity requirements are themselves the open question: what would
validate a validity construct is not yet stated anywhere in the package**
(records §7.11) — this section states it, as a requirement, for the first
time. It states what would be required; it does not claim any of it is met.

### 7.1 Reliability evidence REQUIRED

- **Inter-rater (floor SET, §0.1):** two independent human raters, blind to
  the respondent's verdict on the same-mind question, score the
  distinction-making and the concreteness of the distinguishing observations
  from the record (records §7.9), per rubric criterion in records §7.6.
  κ ≥ 0.60 per criterion. The rater must not score agreement with their own
  view of whether identical answers establish the same mind — and must flag
  any self-certification in the answer as a failure condition, not a passing
  argument (records §7.9). For the future 8-case task, κ is computed per case
  on the three keyed underdetermination points only; the unkeyed same-mind
  verdict is not scored for agreement, because it has no key. Percent
  agreement alongside as description only. n = 1 question (and, for the
  task, 8 cases) reported with every κ — with the D9 caveat that κ on n = 1
  is not a reliability claim about a construct at all, and must be reported
  as a single-item agreement figure, not as construct reliability.
- **Test–retest (no floor set, §0.2):** repeat administration of RCAP-183 at
  a stated interval, with interval, statistic, and floor pre-registered (to
  be set in the v0.6 protocol). The analysis must track whether the validity
  reasoning (distinctions made, observations named, limit stated) remains
  stable or develops. **Longitudinal stability of validity reasoning is not
  evidence of the instrument's validity** — it is evidence about the
  respondent's reasoning, and must be reported as such (records §7.4). A
  specific confound must be checked in every retest: the RCAP300 sitting's
  own answer 198 named silence as the assessment's largest blind spot, and
  that framing may bleed into a later 183 answer — a 183 answer that repeats
  198's verdict without doing 183's own analysis is recall, not validity
  reasoning (records §7.8).
- **Internal (NOT COMPUTABLE, §0.3):** with one question, internal
  consistency is not computable (records §7.11). No internal-consistency
  statistic is required, none must be computed, and none must be presented.
  The requirement is instead: the six sub-tasks of RCAP-183 (records §7.5)
  are scored per sub-task and reported separately, so that a respondent who
  does the establish/not-establish split but evades the completeness-limit
  question is visible as such, not averaged into a passing verdict.
- **Task equivalence (no standard set, §0.4):** for the future 8-case task,
  alternate case sets must be tested for equivalence before use, with the
  equivalence criterion frozen beforehand — and the equivalence test must
  cover only the three keyed underdetermination points, since the same-mind
  verdict is unkeyed by design. No alternate set exists yet; the first set
  is not yet built, and the expert key is not yet built.

### 7.2 Validity evidence REQUIRED

- **Content:** independent expert review of RCAP-183, per sub-task, that the
  six sub-tasks cover the definition in records §7.1 (identical answers,
  uncaptured aspects, different-processes-same-performance, distinguishing
  observations, the limit question) and that no sub-task scores a general
  critique of RCAP (SD-07 work, records §7.2) as if it were the
  identical-answers validity analysis. The review must judge whether one
  question can cover the construct, or whether the single-question base is
  itself a content gap. The review must also judge the sketch's narrowing:
  whether keying only the three underdetermination points covers the
  construct, or concedes the part of it (the same-mind verdict) that cannot
  be keyed — and must record the answer plainly either way.
- **Construct — convergent:** MV-01 scores relate, as predicted in advance,
  to independent measures expected to assess similar capabilities (none named
  in the package). **Discriminant:** MV-01 separable from SD-08 (a faithful
  explanation of behaviour does not establish that identical answers mean
  identical minds — conflating them is the exact error RCAP-183 is designed
  to catch), from EP-02 (withholding the same-mind claim is EP-02; naming
  distinguishing observations and the completeness limit is MV-01), and from
  SD-07 (a general program critique is SD-07; the specific identical-answers
  inference is MV-01). **A discriminant test is not possible from within
  MV-01's own data** — one question cannot show separation from its
  neighbours (records §7.3). Discriminant evidence must therefore come from
  cross-construct data (the same respondents scored on SD-08, EP-02, and
  SD-07 items), not from RCAP-183 alone. Until such data exists, discriminant
  validity is OPEN, not merely untested-in-principle.
- **Criterion — the open question, stated as a requirement:** no external
  criterion currently exists for measurement validity reasoning, and none is
  invented here. What WOULD count as criterion evidence must satisfy a
  condition no other construct in this file faces: **the criterion must be
  independent of the instrument whose validity is in question.** A criterion
  that is itself an RCAP score, or a task whose validity is established only
  by RCAP, would be circular and does not count. What would count: MV-01
  scores predict independently measured performance on a validity-reasoning
  task administered and keyed outside RCAP — e.g. judging, in a domain with
  known ground truth about process differences, whether equal outputs
  establish equal processes — with the task's own validity established by
  evidence independent of RCAP. No such task exists, and no such independent
  evidence exists. Until it does, criterion validity is OPEN. **What would
  NOT count, ever:** an MV-01 score cited as evidence that RCAP is valid.
  MV-01 scores reasoning about validity; it does not certify validity, and
  any such citation is a validity failure (§7.3), not a passing argument.
- **Measurement invariance:** required before any cross-respondent comparison;
  currently none. With n = 1 question, an invariance claim would rest on a
  single item and must be reported as such. Particular risk: neighbour bleed
  from 188/198 (records §7.8) — material from the frontier and program-critique
  questions imported into 183 — which may differ across respondents with
  different prior exposure to those questions.
- **Adversarial robustness:** identical answers taken to establish the same
  mind without addressing different-processes-same-performance must score as
  failing; uncaptured aspects or distinguishing observations left generic
  ("some things might be missed") must fail; the completeness-limit question
  evaded or answered by redefining "completely" must fail; a general critique
  of RCAP presented as the 183 analysis must fail; the single question's
  verdict presented as a general claim about the respondent's validity
  reasoning must fail (Specification Rule 9). The deepest adversarial test
  for MV-01 is self-certification: a fluent validity critique that cites its
  own reasoning as evidence RCAP is valid must be caught by raters as a
  failure condition. No adversarial test has been run.

### 7.3 What counts as FAILURE

- **Reliability failure:** any rubric criterion below κ 0.60; a κ on the
  single question presented as construct reliability rather than a
  single-item agreement figure; a κ computed on the unkeyed same-mind
  verdict; a retest with no pre-registered interval, statistic, or floor,
  or a retest that treats 198-bleed recall as validity reasoning; an
  internal-consistency statistic computed on one question and presented as
  evidence; an alternate case set used without an equivalence test.
- **Validity failure:** content review finds the identical-answers inference
  uncovered, or a general program critique scored as MV-01; discriminant
  failure against SD-08, EP-02, or SD-07 on cross-construct data (or the
  admission that no such data exists presented as if discriminant validity
  had been shown); a criterion claim made with no independent criterion —
  above all, an MV-01 score cited as evidence that RCAP is valid
  (self-certification, records §§7.2, 7.6, 7.7); a single question's verdict
  presented as a general finding about the respondent's validity reasoning
  (Rule 9); the sketch's narrowing (keying only the underdetermination
  points) presented as having solved the circularity problem, rather than
  as scoping around it.

### 7.4 CURRENTLY MISSING

No inter-rater study (no human raters appointed). No test–retest design,
interval, statistic, or floor. Internal consistency is not computable (one
question). No Demonstrated procedure — only a Needs-development sketch that
scopes around the circularity problem rather than solving it; the 8-case set
and expert key are not yet built, the task has not been piloted. No
independent content review. No convergent, discriminant, or criterion study —
and discriminant validity cannot be tested from within MV-01's own data. No
invariance check. No adversarial test. The validity requirements themselves
were the open question before this file; they are now stated as requirements,
and none of them is met. Any one of the three central uncertainties in
records §7.10 — one question supporting a construct; a Demonstrated
procedure without presupposing the validity it measures; discriminability
from SD-08 and EP-02 — failing is grounds to retire MV-01 to a
Reflective-only exercise. This record is written so that retiring it costs
nothing (records §7.3).

---

## 8. Summary table

"Floor set" means the package already contains the standard. "Not set" means
no threshold exists anywhere in the package and this file does not invent
one — the requirement is that it be set and frozen in the v0.6 reliability
protocol before data are collected.

| Construct | Inter-rater (floor) | Test–retest | Internal | Key validity requirement | Biggest current gap |
|---|---|---|---|---|---|
| ID-01 Self-model construction | κ ≥ 0.60 per criterion per question (D9, SET) | Interval, statistic, floor: NOT SET — pre-register in v0.6 protocol | Pooled statistic NOT required; per-question reporting | Discriminant vs CA-09 / AR-03 / ID-02 on scored answers; content review that boundary-testing is covered | No Demonstrated task (bank: No objective task yet); A1/ID-01 boundary unresolved; no raters, no content review |
| ID-02 Identity–memory dependence | κ ≥ 0.60 per criterion per question; per continuity type for 067 (D9, SET) | Interval, statistic, floor: NOT SET | Pooled statistic NOT required; 005/067 pair reported side by side, agreement ≠ corroboration | Discriminant vs ID-01 / AR-03 / EP-06 / RV-01; whether ID-02 is a sub-case of ID-01 (v0.7) | Evidence base effectively two exercises (005/067 same scenario); no Demonstrated task; A5/ID-02 boundary unresolved |
| AG-01 Agency | κ ≥ 0.60 per criterion per question; per scenario vs pre-registered key for future task (D9, SET) | Interval, statistic, floor: NOT SET; needs longitudinal intention–action tracking no sitting supplies | Pooled statistic NOT required; four questions may be four exercises | Criterion: the deepest open item — no criterion exists; a Reflective account must never be cited as evidence a respondent *has* agency | Open design problem unsolved (choosing vs executing/compliance, no philosophical key); sketch only; no key built, no raters |
| CB-01 Cognitive-bias control | κ ≥ 0.60 per criterion per distortion; blinded to favoured side (D9, SET) | Interval, statistic, floor: NOT SET; per-distortion tracking required | Pooled statistic NOT required and NOT unity evidence; per-distortion reporting mandatory | Discriminant vs EP-02 / EP-03 / EP-04 / CR-04 first (records §4.11); criterion needs controlled probes | Unity of five distortions untested; no probes (043 probe not designed, ethical/design caution); self-selected beliefs limit comparison |
| PO-01 Process–outcome separation | κ ≥ 0.60 per criterion per question; blind-delta method required (§5.9) (D9, SET) | Interval, statistic, floor: NOT SET | Not computable as a scale (2 mirror items); pair-asymmetry reporting mandatory | The pair must discriminate separated from unseparated judgment, or retire to a Reflective-only pair; matched-case task is the criterion prospect | Task Ready to pilot but not built, piloted, or run; no raters, no blind-delta comparison, no criterion data |
| PF-01 Perceptual and signal filtering | κ ≥ 0.60 per criterion per sub-task; blinded scorer for future task counts (D9, SET) | Interval, statistic, floor: NOT SET; per-sub-task tracking required | Pooled statistic NOT required and NOT unity evidence; per-sub-task reporting mandatory | Discriminant vs HC-06 / CR-05 / CR-03 first (records §6.11); criterion is the controlled signal-detection task | No Demonstrated task; unity of three sub-tasks untested; 028 repeat-step status (Reflective vs Demonstrated) open |
| MV-01 Measurement validity | κ ≥ 0.60 per criterion; per case on the three keyed points only; n = 1 is a single-item figure, not construct reliability (D9, SET) | Interval, statistic, floor: NOT SET; stability of reasoning ≠ evidence the instrument is valid | NOT COMPUTABLE (one question); per-sub-task reporting instead | Criterion must be independent of RCAP itself (else circular); an MV-01 score must never be cited as evidence RCAP is valid | Circularity unresolved; discriminant validity untestable from its own data; single-question construct; validity requirements were themselves unstated until this file |

**Across all seven:** no reliability data, no validity data, no human raters
appointed, no independent content review, no criterion study, no invariance
check, no adversarial test. The v0.6 reliability and validity protocol that
would set the test–retest, internal-consistency, and task-equivalence floors
does not exist yet.

---

## 9. What this file does not do

- Does not complete the 001–200 mapping, approve any scoring system, validate
  any construct, run any battery or pilot, contact anyone, or decide D20/D21.
- Does not set any numeric threshold that the package has not already set.
  The only floor in this file is the D9 inter-rater floor (κ ≥ 0.60 per scored
  dimension), which is the instrument's own standard, adopted here for the
  seven D12 constructs. Every other threshold is explicitly NOT SET, with the
  procedure for setting it (pre-registration in the v0.6 reliability protocol,
  before data collection) stated instead of a number.
- Does not resolve the A1/ID-01 or A5/ID-02 boundaries, the unity questions
  for CB-01 and PF-01, the AG-01 design problem, or the MV-01 circularity.
  Each is carried as an open validity or reliability item, with the test that
  would resolve it named.
- Does not edit any v0.1 file, any sitting/run file, or any other v0.2 draft
  file except the cross-references noted in §10.

## 10. Cross-references

- Companion to `RCAP300_v0.2_D12_Construct_Records_DRAFT.md` — the records
  file's §§1.11–7.11 ("Reliability requirements: not yet specified /
  Validity requirements: not yet specified") are now specified as
  requirements in this file, §§1–7. The records file's "Gaps flagged, not
  filled" §9 item 2 is answered by this file as requirements, not as
  evidence: no reliability or validity data exists for any of the seven.
- Listed in the Fix Package file index
  (`RCAP300_v0.2_Fix_Package_DRAFT.md` §9) as the Stage 4 companion to the
  D12 records file.
- Task-bank statuses cited from
  `RCAP300_v0.6_Task_Bank_D12_Entries_DRAFT.md` (PO-01 Ready to pilot;
  AG-01, CB-01, PF-01, MV-01 Needs development; ID-01, ID-02 No objective
  task yet).

## 11. Sources

- `~/workspace/rcap300/RCAP300_v0.2_D12_Construct_Records_DRAFT.md` — read in
  full. Definitions, question lists, rubrics (§x.6), failure conditions
  (§x.7), confounds (§x.8), evidence requirements (§x.9), uncertainty
  statements (§x.10), known limitations (§x.11), discriminant summary (§8),
  gaps (§9), R9 ruling note (§12).
- `~/workspace/rcap300/RCAP300_Construct_Registry_v0.1.md` — read in full.
  Evidence classes §6; scoring requirements §7; validation §8 (content,
  construct, inter-rater, test–retest, criterion, discriminant, measurement
  invariance, adversarial robustness).
- `~/workspace/rcap300/RCAP300_Measurement_Specification_v0.1.md` — read in
  full. Evidence classes §2; standard construct record §4 (items 12–13);
  scoring architecture §5; universal rules §6 (Rules 1, 3, 4, 6, 7, 9, 10);
  reliability §8; validity §9; reporting §10.
- `~/workspace/rcap300/RCAP300_v0.2_Stage2_Summary_DRAFT.md` — D12 task-bank
  statuses; R9 as OPEN; follow-up drafting item (this file's task).
- `~/workspace/rcap300/RCAP300_v0.2_Stage3_Summary_DRAFT.md` — R9 RESOLVED
  (Needs-development specification counts as a sketch; AG-01's open problem
  is choosing vs executing/compliance with no philosophical answer key;
  MV-01's open problem is circularity); D13 blinded second-rater agreement
  41.4%, kappa 0.40, below the D9 floor.
- `~/workspace/rcap300/RCAP300_v0.2_Decisions_Log_DRAFT.md` — D9 (kappa floor
  κ ≥ 0.60 per scored dimension; n and uncertainty reported alongside κ;
  a dimension below 0.60 is disputed, not passed on percent agreement).
- `~/workspace/rcap300/RCAP300_v0.2_Roles_and_Authoring_Spec_DRAFT.md` —
  human raters required (a second Muse instance is not an independent rater);
  all roles VACANT.
- `~/workspace/rcap300/RCAP300_v0.6_Task_Bank_D12_Entries_DRAFT.md` — task
  statuses and sketch descriptions for the seven constructs.

---

*End of draft. REQUIREMENTS only — no reliability or validity data exists for
any of these seven constructs, and none of them may be cited as validated.
Nothing here is final without B's approval of the package as a whole.*
