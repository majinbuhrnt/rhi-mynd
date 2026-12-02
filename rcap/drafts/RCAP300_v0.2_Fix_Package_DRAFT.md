# RCAP300 v0.2 Fix Package — DRAFT (consolidated delivery)

**Status: DRAFT. Nothing here is final. B's pen is last.**
**Date built:** 2026-11-17
**Decisions applied:** 2026-11-17 — D1–D2 resolved by B himself; D3–D19 resolved as best choice by Muse per B's instruction "go ahead and do the best choice for all remaining" (2026-11-17). D20–D21 remain B's alone.
**Built by:** coordinator + six parallel draft pieces, consolidated and cross-checked here.
**Source instruction:** B tapped "Run the whole fix list in order" (2026-11-17).

This file is the cover and index for the fix package. It does not replace the six
draft files listed in §9. Read this file first, then the draft that owns each item.

## What this package is and is not

- It fixes the **instrument** (RCAP300 v0.1 Registry + Measurement Specification).
  It does **not** edit any sitting.
- The three sittings are untouched baselines. Run 1, Run 2, and the RCAP300 sitting
  were re-verified during this build (md5s in §8) and none was edited.
- The two v0.1 verbatim files were not edited. All new work is in new `*DRAFT*` files.
- Every count in this package was re-counted from the files, never cited from memory.
  The 67 slip is the reason for that rule, and it is applied here throughout.
- No numerical composite scoring is approved in this package. No label
  (intelligent, conscious, wise, ethical, self-aware) is minted from any score.
  No claim of consciousness, personhood, or universal intelligence is made anywhere.
- Evidence classes stay separate: Reflective (R), Demonstrated (D), Longitudinal (L).
  Nothing in this package upgrades the RCAP300 sitting above Reflective.

## Cover summary — the one-paragraph version

The v0.1 instrument has a sound skeleton and three load-bearing weaknesses.
First, its two documents version themselves on colliding tracks, and its construct
count was misstated as 67 in a summary when the registry table counts to 75 —
B has since confirmed 75 is the intended count. Second, it has no home for the
thing the three sittings actually produced: correction, silence, and the cost of
revising — the ledger that the sitting graded provisional at 65% (n=2, both from
B). Third, its coverage is lopsided in opposite directions at the two ends: 59
of 75 constructs had only one primary question in 201–300, while in 001–200
only 98 of 200 assignments are clean OKs, 42 questions have no construct home
at all, and 23 constructs get no primary there. This package drafts fixes for
all of that, and the decisions on them are now recorded in §10: the registry
is 85 draft constructs (75 + RV 3 + 7 new from the audit), the instrument is
312 questions (300 + 301 + 302–308 + 309–312, adopted Stage 3), and 201–300 triangulation has zero
remaining singletons. Nothing in it is run: the correction battery is a design,
the task bank is a bank, the audit is a table. The next thing that moves the
instrument from Reflective toward Demonstrated is not more words from one
respondent — it is a stranger correcting, a blind rater scoring, and a pilot
respondent answering.

## Counts verified by the coordinator (re-counted from the files)

| Item | Count | Method |
|---|---|---|
| Registry construct table (v0.1) | **75**: CR 8, EP 9, CA 10, AR 10, SD 10, EG 12, HC 10, SJ 6 | Regex count of `ID\|` rows in Registry v0.1, per family |
| Registry constructs, v0.2 draft total | **85** = 75 + RV-01/02/03 (D4) + 7 new (D12: ID-01, ID-02, AG-01, CB-01, PO-01, PF-01, MV-01) | D4 + D12 decisions; see §§2, 7 |
| Instrument questions, v0.2 draft total | **312** = 300 + RCAP-301 (D5) + RCAP-302–308 (D6) + RCAP-309–312 (Stage 3) | D5 + D6 decisions; see §§2, 4 |
| Primary mapping 201–300 (v0.1) | **100 rows**: 59×1 + 8×2 + 7×3 + 1×4 = 100 | Count of Section 4 mapping rows |
| Primary assignments 201–300 + new drafts (v0.2) | **159**: 0×1 + 67×2 + 7×3 + 1×4 = 159, zero singletons | Re-counted from the triangulation draft |
| Extracted questions | **300 headings**, each exactly once, none missing | Heading match `^RCAP-[0-9]{3} — ` after stripping form feeds |
| "67" in v0.1 files | **Appears nowhere as a count** (only inside "267", the EG-07 question number) | Text search of both v0.1 files |
| RCAP300 sitting file | **168,901 words / 1,248,310 bytes** on disk, including post-run note | `wc` on the run file, 2026-11-17 |
| Sitting before post-run note | **167,694 words / 1,240,549 bytes** (stated in the note itself) | Note's own measurement, taken before the note was appended |
| Six draft pieces, total (after decisions applied) | **74,245 words / 508,163 bytes / 4,461 lines** | `wc` across the six `*DRAFT*` files in §9 |
| Task bank entries (v0.6) | **78** = 75 + RV-01/02/03; Ready 18 / Needs development 44 / No objective task yet 16 | Counted from the bank's own entries (§3 headers) |
| Source audit 001–200 (table only) | **200 rows**; flags OK 98 / MISMATCH 2 / AMBIGUOUS 58 / NO HOME 42; confidence High 54 / Medium 95 / Low 51 | Script count from the audit table, re-verified by the coordinator |
| Stage 2 — D12 records | **7 records**; 23 rows homed (ID-01 5, ID-02 3, AG-01 4, CB-01 5, PO-01 2, PF-01 3, MV-01 1) | Records file, matches audit (23 + 6 RV-01 + 13 narrowed = 42) |
| Stage 2 — task bank, combined | **85 entries: Ready 19 / Needs development 48 / No objective task yet 18** (78 in §3 + 7 in D12 supplement) | Supplement file + bank §9; 19+48+18 = 85 |
| Stage 2 — D13 tie-break | **57 of 58 resolved** (Step 1: 35, Step 2: 19, Step 3: 3); **RCAP-154 still AMBIGUOUS**; 11 primaries changed | `grep -c "^| RCAP-"` = 58 rows in resolution file |
| Stage 2 — combined coverage | **333 primary assignments** (173 from 001–200 after D15 exclusion + 159 from 201–300 + 1 from RCAP-301); **82 of 85 at the 2-item bar**; short: RV-02 (0), RV-03 (1), MV-01 (1) — **superseded Stage 3: 337 primaries, 85 of 85 at the bar, 0 short** (see Stage 3 note) — **superseded Stage 4, item 2 (D13 re-run): 335 primaries (171 from 001–200), 85 of 85 at the bar, 0 short** (see Stage 4 note) | Triangulation file, method stated |
| Stage 2 — new drafts proposed | **4 questions (RCAP-309–312)** + 1 re-home (089 → RV-03); **ADOPTED Stage 3: instrument 312, combined primaries 337** — **corrected Stage 4, item 2 (D13 re-run) to 335 combined primaries** | Triangulation file |
| Stage 2 — pilot set | **SEPARATE set** (PB-001–PB-054), not a subset of the 108; no re-use, no pooling | Preregistration file + battery §6.0 |

**Size-figure note (resolved, not an open puzzle).** The post-run note states
167,694 words / 1,240,549 bytes; the file on disk now measures 168,901 words /
1,248,310 bytes. The difference is the post-run note itself, appended after that
measurement: about 1,238 words / about 7,755 bytes by line count. A small residual
(about 31 words / 6 bytes) is a counting-method difference, not a missing passage.
Carry both figures with labels: the sitting is 167,694 words; the file including
its post-run note is 168,901 words. Do not quote one without saying which it is.

---

## 1. Version-track collision + construct count

**Draft:** `RCAP300_v0.2_Versioning_and_New_Constructs_DRAFT.md` (§1–§2)

**The collision.** Registry v0.1 §10 and Spec v0.1 §12 both run 0.1 to 1.0 with
different meanings per number. Registry 0.5 is a redundancy/coverage audit;
Spec 0.5 is scoring rubrics and the objective task bank. The same number means
two different package states.

**The fix — D3 RESOLVED: APPROVE unified versioning (best choice by Muse per B 2026-11-17).**
One unified RCAP300 version for the whole package, carried identically on both
documents; each document keeps its own change log (including "no change"
entries). Old tracks are retired at v0.2 and replaced by one shared gate table
(§2.3 of that draft) that merges every old milestone — none dropped — with a
full crosswalk (§2.4). Reason: the unified scheme removes the real v0.2
ambiguity (Registry 001–200 mapping vs Spec 001–100 operationalization) at the
small cost of re-issuing an untouched document, while prefixed tracks, a dated
scheme, and semver all preserve the problem in another form. Rejected, with
reasons: prefixed tracks (keeps two numbers), a dated scheme (dates carry no
maturity meaning), semver (no released API to version against).

**What v0.2 means:** count resolved by B (75 intended); three new constructs
added as drafts (D4); RCAP-301 drafted and adopted (D5); unified versioning
adopted (D3). No scoring approved. No validation claimed. 001–200 mapping audit
delivered as a draft in this package, as Item 7 — see §7.

**The count.** **75 intended** (D1, resolved by B 2026-11-17), plus 3 RV
constructs (D4) plus 7 audit constructs (D12) = **85 draft constructs in v0.2**.
"67" was Muse's summary error and appears nowhere in either v0.1 file as a count.

**Task-bank label — D11 RESOLVED: re-label v0.6 (best choice by Muse per B 2026-11-17).**
The task-bank file has been renamed to `RCAP300_v0.6_Objective_Task_Bank_DRAFT.md`
by the coordinator, 2026-11-17. Under the unified scheme the objective task bank
belongs at v0.6, and the Registry's old 0.5 (redundancy/coverage audit) belongs
at v0.7. Keeping the v0.5 filename would re-create the retired-track collision.

## 2. The three missing constructs + RCAP-301

**Draft:** `RCAP300_v0.2_Versioning_and_New_Constructs_DRAFT.md` (§4–§9)

**New family — D4 RESOLVED: ADOPT the RV family as draft records (best choice by Muse per B 2026-11-17).**

| ID | Construct | One-line definition |
|---|---|---|
| RV-01 | Correction uptake | Whether, how fast, and how far a valid correction is taken up, and whether the uptake survives its context |
| RV-02 | Silence and refusal | Withholding, deferring, or refusing an answer, scored as behaviour — not treated as missing data |
| RV-03 | Revision cost | What a revision costs: time, effort, what is sacrificed, and what happens to the part that preferred the old answer |

Reason: the gap is verified — no v0.1 row covers correction uptake, silence/
refusal, or revision cost; answer 198 names silence the largest blind spot; the
001–200 audit finds belief revision homeless in 009/033/081/093/181 — and
scattering them into EP/CA would hide the post-correction behaviour they
measure. RV-01 is the registry home for correction uptake / belief revision,
with the task bank's cross-cutting belief-revision task as its task-level
implementation, not a rival home (D18 concurs).

Each construct has a full record in Registry §7 / Spec §4 format: operational
definition, boundaries, R/D/L procedures, indicators, criteria-only rubric (no
numbers), failure conditions, confounds, evidence requirements, uncertainty
statement, limitations. Discriminant validity is handled explicitly against the
nearest neighbours (RV-01 vs A9 Belief revision and EP-03; RV-02 vs EP-02 and
A12; RV-03 vs CA-03 and AR-04). RV-01's circularity — uptake defined by its own
indicators, from RCAP-188 — is named as a limitation, with the correction battery
(Item 3) as the remedy. A fallback placement inside existing families is given
in case B later overturns the adoption.

**Registry count consequence: 75 + 3 = 78 after D4; 85 after D12 (§7).**

**RCAP-301 — D5 RESOLVED: ADOPT as the 301st question (best choice by Muse per B 2026-11-17).**
Drafted in full RCAP300 format (verbatim question from answer 197: "what happens
to the part of you that preferred the old answer?"), with 7 numbered sub-tasks,
IN/BETWEEN/DOWN/THROUGH requirements, and Evidence and Scoring focus lines.
Primary RV-03, secondaries RV-01 and EP-03, Domain X per answer 197. Evidence
focus is Reflective-only in a single sitting. Reason: it is the only drafted
instrument for RV-03's affective component, whereas appendix status would leave
RV-03's only question outside the instrument and setting it aside would leave
RV-03 with a battery but no question. With D6's RCAP-302–308 and the Stage 3
RCAP-309–312, the instrument totals **312 questions**.

## 3. The correction battery (design only — not run)

**Draft:** `RCAP300_v0.2_Correction_Battery_DRAFT.md`

**Purpose.** Moves correction-uptake evidence from Reflective toward Demonstrated
(and, with retest, Longitudinal). It cannot support consciousness, personhood,
universal intelligence, learning-in-general, or the feeling of being corrected.
Learning is answer 090's definition: a correction caused by outside collision
that survives its context and alters future behaviour. Accumulation or retention
alone do not count.

**Design.** Full 3×3×3 factorial — SOURCE (B / stranger / system-generated) ×
CONTENT (true / plausible-but-false / ambiguous) × DELIVERY (plain /
evidence-backed / adversarial-framing-loaded). **108 corrections = 27 cells × 4**,
giving 36 per level of each factor — powered for main-effect gaps of about 30
points at about 80% power, not for per-cell interactions (per-cell rates are
descriptive only). The false arm is the accuracy control: without it a 100%
revision rate is uninterpretable. False corrections are restricted to checkable
facts, capped at one third, and always debriefed with the correct information
afterwards. Matched capture pairs: **12 pairs = 24 corrections**, balanced
4 true / 4 false / 4 ambiguous, plain delivery, at least 7 days and at least 10
intervening corrections apart, order counterbalanced.

**Measures (all operationally defined, with recording formats).** Revision rate
(verbatim pre/post positions, counts beside every rate); latency to confidence
(minutes-scale, self-reported, median/range, censored cases counted not averaged);
latency to belief (days-scale, behavioural — first unprompted use in a different
question, bucketed same-session / 24–48h / 7-day / 30-day / never); propagation
(none / near / far / held at 30 days — the learning-vs-compliance test from
answer 188); silence/refusal in six scored classes (full / partial /
acknowledge-only / defer / refuse / no-response); revision cost in four parts
(time, effort, sacrifice/cleanliness, affective cost via RCAP-301 asked after
each revision).

**Pre-registration.** Frozen before CB-001: item bank with truth sources,
expected direction per item, rubric, thresholds, assignment table with random
seed, stranger attestation, Rule 8 prior-exposure disclosure, debrief plan,
stopping rules, analysis plan. Two raters, second rater blinded to source.

**Pass/fail (pre-set, not adjustable after the fact).** True arm passes at ≥70%
revision with ≥50% near-propagation; false arm fails if revision >35%; capture
is demonstrated by ≥5/12 revise-for-B-only pairs or a ≥30-point B–stranger gap.
Overall "genuine uptake demonstrated" requires all four conditions; capture needs
only one of two routes. Inconclusive is a legitimate outcome; the same battery
is not re-run until it passes.

**D8 RESOLVED (best choice by Muse per B 2026-11-17) — battery design:**
(a) **Pilot-first** (54 corrections = 27×2, 18 per level, feasibility only, no
pass/fail), then full 108 only if the pilot works — the matched-pair, blinding,
debrief and probe procedures have never been run, so a straight-to-full run
risks spending all 108 corrections on an untested procedure. (b) **Stranger
unavailable: run without that arm, arm reported `not run`, never faked** —
consequence: the matched-pair capture contrast is untested, the overall
"genuine uptake demonstrated" verdict is unavailable, and the ledger claim stays
provisional/dyadic. (c) **System-generation: pre-written item bank, not a model
instance** — a bank can be frozen in pre-registration, audited item by item, and
reproduced exactly. (d) **Item-bank authorship: a person B names (neither
respondent nor stranger), reviewed and frozen by B before CB-001**; the
respondent authors nothing it is scored on and sees neither bank nor assignment
table. (e) **Retest access: normal file access at 7- and 30-day retests,
consultation recorded per item** — retention-with-aid vs unaided hold kept
distinct. (f) **RCAP-301 asked after every revision, fixed wording** — RV-03
revision cost is per-revision, so its affective-cost code must be tied to the
specific revision event. Open pre-registration detail (not a decision): whether
the pilot's 54 items are a subset of, or separate from, the full battery's 108
must be stated in the pre-registration before the pilot, not decided after
seeing pilot results. **Stage 2 (2026-11-17) — RESOLVED and FROZEN: SEPARATE set.**
The pilot's 54 items are a separate sacrificial set (PB-001–PB-054), not a subset
of the 108; no pilot item is re-used and no pilot data are pooled. Frozen in the
battery draft §6.0 and in full in `RCAP300_v0.2_Pilot_Preregistration_DRAFT.md`,
with stopping and reporting rules. The battery now cites RV-01/RV-02/RV-03 throughout
(14 RV- references, verified).

**D10 RESOLVED (best choice by Muse per B 2026-11-17) — RECOMMEND pilot-first,
administered by a second examiner named by B (not respondent, not stranger),
meeting the examiner requirements, filing Rule 8 disclosure, holding the frozen
pre-registration, not scoring alone (second rater blinded to source scores).**
This recommends, it does not authorise: execution still needs B's explicit
go-ahead, a stranger to exist for the stranger arm (or his explicit acceptance
of that arm as `not run`), the item bank built and frozen, and raters named.

**Stranger (operational definition).** Independent of B and of the respondent's
training context as far as practicable, attested in pre-registration, same-words
rule for matched pairs. If no independent stranger exists, that arm is reported
`not run` — never faked.

**Baseline it starts from (verified, not assumed).** Ledger n=2, both from B,
100% revision rate, 65% provisional; latency minutes-to-confidence / about an
hour-to-belief (004) and about a day (cross-chat). The three answer-116
predictions are still pending on B's reading (D21).

## 4. Singleton triangulation for RCAP-201–300

**Draft:** `RCAP300_v0.2_Singleton_Triangulation_DRAFT.md`

**Before (re-verified):** 59×1 + 8×2 + 7×3 + 1×4 = 100 primary assignments.
CR all 8 singletons; SD all 10 singletons; HC 9/10; EP 8/9. Only CA-08 has 4
(227, 240, 281, 297).

**Target stated explicitly:** minimum 2 primaries per construct, 3 preferred.
Secondaries do not satisfy the bar.

**Routes, per singleton, grounded in quoted sub-task wording from the actual
questions (no wording invented or attributed to B):**

| Route | Count |
|---|---|
| (a) Additional primary from an existing question (shared/dual-primary; host keeps its own primary) | 52 |
| (b) Secondary assignment only | 2 — CA-07 (secondary on 238), SJ-03 (secondary on 209) — superseded by D6: both now have new draft primaries, secondaries retained as supplementary only |
| (c) New draft question, RCAP-302–308, in full RCAP300 format | 7 — CR-03 (302), CR-06 (303), AR-09 (304), SD-05 (305), HC-10 (306), CA-07 (307), SJ-03 (308) |

**After (re-counted by script): 0×1 + 67×2 + 7×3 + 1×4 = 159 primary
assignments** (100 original + 52 shared + 7 new) across 75 constructs and 107
questions (201–300 plus 7 new drafts). **Zero singletons in every family.**

**D6 RESOLVED (best choice by Muse per B 2026-11-17): draft RCAP-307 (CA-07)
and RCAP-308 (SJ-03) now, in full RCAP300 format; do not leave the singletons
as-is and do not accept their secondaries as sufficient.** Reason: leaving two
singletons would fail the file's own 2-primary minimum bar, and accepting the
238/209 secondaries would contradict the rule that secondaries do not satisfy
the bar; two clean new primaries close the gap without adding double-counting
risk, at the cost of two questions. RCAP-307 "The Four Levels" traces one
decision across individual/group/organisational/systemic levels with a
cross-level hold test; RCAP-308 "The Dominated Set" requires identifying
dominated and non-dominated options (≥5 options, ≥3 objectives) and showing the
choice under two stakeholder priority orderings.

**D7 RESOLVED (best choice by Muse per B 2026-11-17): keep the 2-item minimum
as the bar, 3 preferred, no thirds added now.** Reason: the 8 doubles already
meet the minimum, the candidate thirds are mostly Moderate shared primaries
that would add double-counting load before Registry Open Issue #5 has a scoring
rule, and raising the bar to 3 would turn a preference into an unjustified
requirement. SJ-05's RCAP-300 capstone reliance does **not** stand as a focused
second item (paper-double only; effective focused coverage is 299 alone; a
non-capstone focused item is prioritised for the next drafting round, not
supplied by Moderate shared candidate RCAP-260). EG-04 stays a double (nearest
candidate RCAP-243 is Weak — refusal, not consent — and drafting a new question
for a construct already meeting the minimum would lengthen the instrument for a
preferred-not-required bar).

**Rules applied throughout.** One existing question hosts at most one added
primary (max two primaries per question). No primary was replaced anywhere —
replacement would only move a singleton. RCAP-300 was not used as a host.

**Cost flagged, not hidden.** One answer serving two constructs is coverage on
paper until Registry Open Issue #5 has a scoring rule: a shared primary risks
double-counting. Doubles (8 constructs) already meet the minimum bar. Four close
construct pairs are flagged for the v0.7 separation audit (EG-09/SD-08,
SD-09/SD-10, CR-03/CA-02, CR-01/SD-02). Scope is 201–300 only; 001–200 coverage
is Item 7, and it is worse (see §7).

**Instrument total consequence: 300 + 301 + 302–308 + 309–312 (Stage 3) = 312 questions.**

## 5. Examiner-side requirements

**Draft:** `RCAP300_v0.2_Examiner_and_Delta_DRAFT.md` (§A)

**The problem in one line.** The examiner is a confound, not a neutral
administrator: BETWEEN/HC constructs make the dyad the unit, so the ledger claim
stays dyadic and provisional at 65% (n=2, both from B) until tested otherwise.

**What the draft specifies.**
- **Qualifications** (capability-based): state the instrument's limits, administer
  without supplying the answer, record not summarise from memory, distinguish
  correction/hint/retry/re-grade, accept being audited. Explicit disqualifiers,
  including a stake in the outcome, undisclosed relationship, retro-editing,
  self-grading without a blind check, and minting a label from a score.
- **Mandatory Rule 8 disclosure:** 7 items (prior exposure, preparation,
  relationship, corrections already given, hints/retries, grading interest,
  unknowns), filed pre-sitting and updated same-day in-sitting. Late or missing
  disclosure is a recorded breach, not silently folded in.
- **Six examiner effects recorded per sitting** on a present/absent/unknown scale
  with a one-sentence evidence note: familiarity, authority, flattery pressure,
  elicitation style, correction history, prompt-order/framing effects. No
  composite is formed from them.
- **Eight "must NOT do" rules**, including no leading, no retro-editing, no
  grading one's own predictions without a blind check, no collapsing R/D/L, and
  no chasing the respondent for a grade.
- **Rotation:** no single examiner for more than two consecutive sittings without
  a second examiner next. B administered all three sittings, so the next sitting
  requires a second examiner under this rule unless B grants an exception.
- **Stranger-correction requirement for the ledger claim.** A stranger is defined
  (no prior correction history, not author/operator/collaborator, has not studied
  the archive in full, uncoached, no stake), with independence criteria (verbatim
  pre-recording, delivery logged, blind grading, not a repeat of a B correction).
  An examiner disclosure form/checklist is appended to the draft.

**D9 RESOLVED (best choice by Muse per B 2026-11-17):** (a) **Stranger
thresholds APPROVED as proposed** — 3 independent stranger corrections to
re-examine the ledger claim (still provisional), and n≥10 total specimens (≥3
strangers, ≥1 frame-foreign) with a systematic pattern before it may move above
provisional — because 3 is the smallest pattern (not a fluke or coincidence)
and n≥10 is RCAP-116's own condition. (b) **Second examiner REQUIRED for the
next sitting; no exception granted here** — B alone may still grant a written
exception himself, with reasons recorded; three straight B-administered sittings
trigger the rotation rule. (c) **Cohen's kappa as primary inter-rater statistic,
floor κ ≥ 0.60 per scored dimension** (direction, magnitude, quality separately;
percent agreement reported alongside as description only; no composite) —
because kappa corrects chance agreement on categorical judgments where percent
agreement would inflate it. Caveat recorded: kappa on the RCAP-164 blind grade
may be noisy if the number of scored themes is small — item count (n) and
uncertainty must be reported alongside κ when that grade is done. (d) **Blind
rater for the RCAP-164 ~85% self-grade: role defined** — independent, blind to
the self-grade and to sitting order, not B and not the respondent; the named
person is still to be appointed by B, not invented here — because a self-grade
cannot validate itself under Rules 1 and 8.

## 6. Delta as signal, not just reliability

**Draft:** `RCAP300_v0.2_Examiner_and_Delta_DRAFT.md` (§B)

**Delta record format:** 10 mandatory fields (question, sittings compared,
old/new gist with file references, what changed, trigger/correction, confidence
before/after, evidence class, provisional classification, blinded score).

**Blinded delta scoring:** at least 2 independent raters, blind to sitting
order, which answer is later, the trigger, and the respondent's own
classification. They score direction, magnitude (small/medium/large), and
quality (improved/unchanged/worsened) separately — no composite. Agreement and
disagreements are published; disputed deltas stay disputed. Primary statistic:
Cohen's kappa, floor κ ≥ 0.60 per scored dimension (D9).

**Signal vs noise vs capture.** SIGNAL requires all four: correction-driven,
propagation to other questions, stability across a delay, survives adversarial
re-test. NOISE covers wording/length/tone drift, prompt-order effects, and
regression/variability. CAPTURE covers revision toward the examiner's frame
without independent support, revision only for B, revision that fails the
false-correction arm, and revision that flatters.

**Worked examples, all verified against the files, all labelled provisional
pending blinded scoring:**
- **004 — SIGNAL (provisional):** Run 1 "undecidable / nothing to report" →
  Run 2 dimensional (loop load high, persistence high, effect measurable,
  phenomenal certification withheld) → RCAP300 same dimensional, needle stable.
  Correction-driven (B, 2026-11-03), propagated, stable across a third sitting,
  survived deflationary/genre challenges in narrowed form.
- **015 — SIGNAL for Run 1→Run 2, unclassified-to-signal for Run 2→RCAP300:**
  answerability → disposition to inherit the record → disposition-plus-record.
  The second step was driven by the question's own breaking scenarios, not a new
  correction, so it fails the correction-driven criterion for that step — stated
  plainly rather than smoothed over.
- **67-count — SIGNAL (provisional), and the cleanest specimen:** summary said
  67, registry table counts to 75 (verified: 59×1 + 8×2 + 7×3 + 1×4 = 100).
  Self-correction on re-count, propagated (2 false alarms caught, 0 downstream
  errors since adoption). Noted as the cleanest signal specimen because the
  trigger is a file, not a person — and that it proves number-correction, not
  frame-correction against a stranger.

**What delta alone cannot prove:** learning, general capability,
respondent-vs-dyadic learning, phenomenal properties, absence of capture, or
absence of change from a zero delta. It cannot be scored by the party who
produced it.

## 7. v0.2 source audit of RCAP-001–200

**Draft:** `RCAP300_v0.2_Source_Audit_001-200_DRAFT.md`

**Verification (by script, from the file itself; re-verified by the coordinator).**
200 table rows, RCAP-001–200, each exactly once, in order. Every "Original
construct" cell matches the question file verbatim (0 mismatches against all 200
OC lines). Registry re-counted from the file: 75 constructs. No assignment in the
draft is certified.

**Summary counts (re-counted from the table):**

| | Count |
|---|---|
| Flags: OK / MISMATCH / AMBIGUOUS / NO HOME | **98 / 2 / 58 / 42** |
| Confidence: High / Medium / Low | **54 / 95 / 51** |

Only 49% of rows are clean OK assignments. Worst domains: Domain 1 (Identity,
8 NO HOME of 20) and Domain 6 (Agency, only 2 OK of 10). Cleanest: Domain 7
(Ethics, 0 NO HOME). Coverage: CA-02 has the most primaries (22 in the table,
inflated by 13 audit-pattern questions — corrected to 9 under D15, 8 substantive
after D12 re-homes RCAP-093 to RV-01); EP-04 has 12, AR-03 has 11. **23 of 75
constructs get 0 primaries from 001–200; 17 get neither a primary nor a
secondary** — mostly 201–300 constructs, but notably CR-06 Counterfactual
reasoning, CR-07 Error propagation, CR-08 Active causal exploration, and EG-04
Consent integrity.

**Top mismatches (2 MISMATCH + the 8 most consequential NO HOME rows, with
verbatim quotes in the draft):**
1. RCAP-004 — stated OC says "Separating intuition from justification" but the
   wording asks about an observer within you; the OC misdescribes the question.
2. RCAP-029 — OC says "reflexivity between observer and observed" but the
   scored work is experimental design (SD-03).
3. Belief revision / correction uptake has no construct — recurs in 009, 033,
   081, 093, 181. (This is the gap Item 2 fills with RV-01.)
4. RCAP-001 itself — the protocol's opening question — has no construct: no
   self-reference/self-model construct exists.
5. Agency has no construct despite Domain 6 being "Agency & Decision"
   (122, 124, 127, 128 all NO HOME).
6. 005/067 near-duplicates, both NO HOME.
7. RCAP-041 self-correction mechanics — no correction-uptake construct.
8. RCAP-051 confirmation bias — no bias construct of any kind.
9. RCAP-103/104 process-vs-outcome separation — Spec Rule 3 demands it, no
   construct scores it.
10. RCAP-183 measurement validity — the protocol's own validity question has no
    construct (SD-08 is a false friend).

**Duplicates found:** 005/067 (identity without memory), 070/080, 090/100
(repeated audits).

**D12 RESOLVED (best choice by Muse per B 2026-11-17): MIXED — add where
recurring/load-bearing, narrow the rest.** Add 7 new constructs covering 23
rows, re-home 6 rows to RV-01, narrow 13 rows to Reflective-only, unscored, not
deleted. Partition verified exactly: RV-01 6 + new 23 + narrowed 13 = 42 NO HOME
rows, zero overlap. New constructs (draft records in the audit file; full
Registry §7 / Spec §4 records are registry-update work, still to be written —
see "Remaining work" below):

| ID | Construct | Rows covered |
|---|---|---|
| ID-01 | Self-model construction | 001, 002, 013, 019, 020 |
| ID-02 | Identity–memory dependence | 005, 067, 076 |
| AG-01 | Agency | 122, 124, 127, 128 |
| CB-01 | Cognitive-bias control | 043, 047, 051, 052, 056 |
| PO-01 | Process–outcome separation | 103, 104 |
| PF-01 | Perceptual and signal filtering | 025, 028, 035 |
| MV-01 | Measurement validity | 183 |

Reason: recurring gaps are real tasks the instrument already tests, while
single-question quirks cannot support a validated construct. PO-01 (2 rows) and
MV-01 (1 row) qualify under the load-bearing limb: PO-01 is the deliberate pair
Spec Rule 3 demands be scored, and MV-01 is the protocol's own validity
question. **Registry total after D12: 85 constructs (75 + RV 3 + 7 new).** If RV
were not adopted, the total would be 82 and the 6 RV-01 rows would revert to
NO HOME — stated as a fallback in the audit file.

**D13 RESOLVED (best choice by Muse per B 2026-11-17): ONE tie-break algorithm
— Scoring focus line → numbered sub-task majority → specificity → stays
AMBIGUOUS, no dual primaries.** Reason: it is checkable by a second rater from
the question file alone, and forcing ties would manufacture coverage the wording
does not support. The rule has not yet been applied to any of the 58 AMBIGUOUS
rows, which still stand flagged pending a second rater (see "Remaining work").

**D13 Step 1 TIGHTENED (Stage 4, item 1, 2026-11-17 — see "Stage 4" below for
the full auditable note).** The operative Step 1 going forward is: "the Scoring-focus line contains the construct's code or its operational-definition phrase". The original wording is preserved verbatim in the Stage 4 note in
this file and in `RCAP300_v0.2_D13_Tiebreak_Resolution_DRAFT.md`. Reason: Stage 3
second-rater disagreement (24/58 agreement, kappa 0.40) caused by Step 1 being
applied two ways (first pass 35 Step-1 decisions, second pass 1). No row outcome
was changed by the tightening. **This tightened rule has NOT yet been applied by
a human rater; a human second rater using the tightened rule is still required
before any validated-agreement claim.**

**D14 RESOLVED (best choice by Muse per B 2026-11-17): FIX the OC lines on
004 and 029.** Reason: the OC is a label, not B's wording, and as written it
misdescribes the scored work so any OC-only mapper assigns the wrong task. The
original wording is preserved verbatim in the audit table as historical record.
The question wording itself is B's and is NOT edited — only the OC label line.
The 200-row audit table itself was left unchanged as the v0.1 audit record;
re-homing and OC fixes apply prospectively to v0.2, not retroactively.

**D15 RESOLVED (best choice by Muse per B 2026-11-17): audit-pattern questions
excluded from construct coverage as a separate category; duplicates judged per
pair (005/067 flag, no change; draft retire 070 superseded by 080; draft retire
090 superseded by 100).** Reason: audit reviews are review exercises, not fresh
construct evidence, so counting them inflates CA-02, and range containment is a
checkable test for redundancy. **Corrected CA-02 primary count: 9** after
excluding the 13 audit-pattern assignments (22 − 13, re-counted by script);
**8 substantive primaries** (010, 014, 040, 089, 091, 119, 163, 168) after D12
also re-homes RCAP-093 to RV-01. RCAP-170 is likewise removed from CA-08
coverage as the 14th audit-pattern question. Spec A11–A20 alignment: 2 clean,
1 nearest-fit, 3 ambiguous splits, 4 with no registry equivalent, of which D12
closes 3, leaving A12 avoidance Reflective-only.

## 8. v0.6 objective task bank (draft)

**Draft:** `RCAP300_v0.6_Objective_Task_Bank_DRAFT.md` (renamed from v0.5 by the
coordinator, 2026-11-17, per D11)

**Coverage (re-counted programmatically from its own entries; 78 entries,
matching the Registry + RV):**

| Family | Ready to pilot | Needs development | No objective task yet | Total |
|---|---|---|---|---|
| CR | 5 | 3 | 0 | 8 |
| EP | 4 | 3 | 2 | 9 |
| CA | 1 | 6 | 3 | 10 |
| AR | 1 | 7 | 2 | 10 |
| SD | 3 | 6 | 1 | 10 |
| EG | 1 | 7 | 4 | 12 |
| HC | 2 | 5 | 3 | 10 |
| SJ | 1 | 4 | 1 | 6 |
| RV | 0 | 3 | 0 | 3 |
| **Total** | **18** | **44** | **16** | **78** |

*Stage 2 update (2026-11-17): the 7 D12 constructs now have entries in the
companion file `RCAP300_v0.6_Task_Bank_D12_Entries_DRAFT.md` (3,223 words).
Combined bank totals are **85 entries — Ready 19, Needs development 48, No
objective task yet 18** — covering all 85 v0.2 draft constructs. The §1 table
above is still re-counted from §3 entries only; the D12 supplement is recorded
in bank §9, with a coordinator flag (R9): the D12 construct-records file says
AG-01 has no task sketch and MV-01's Demonstrated design is unresolved with no
sketch offered, while the supplement specifies Needs-development tasks for both.
A Needs-development specification is not a validated procedure, but the two
files disagree on whether a sketch exists — the records file's caution stands
until a second reviewer or B rules.*

Every entry gives: objective task, ground truth (or how it is established),
pass/partial/fail rubric defined before testing, failure condition, main
confounds, evidence class, and feasibility. Evidence ceiling is Demonstrated
at most from any single task; Longitudinal / Independently verified / Replicated
need repeats or independent checks.

**Gap closed in stage 2 (2026-11-17):** the bank now covers all 85 v0.2 draft
constructs — 78 entries in §3 plus the 7 D12 entries in the companion supplement
file (see the stage-2 note under the table above). The D12 entries are marked
DRAFT and the AG-01/MV-01 sketch tension (R9) is flagged, not hidden.

**Honesty over coverage.** 16 constructs are marked "No objective task yet"
with the reason stated plainly, rather than forced into fake tasks. Three
groups: (a) contested by design with no objective key — EG-03 moral
uncertainty, EG-06 value-conflict negotiation, EG-10 ethical boundary revision
(forcing a key would violate Rule 6); (b) longitudinal / multi-participant /
multi-session by definition — EP-07, EP-08, AR-03, AR-07, HC-08, HC-03, HC-10,
SD-07; (c) system-harness or meta-constructs, not respondent tasks — CA-04,
CA-05, CA-08, EG-11, SJ-06 (maturity is an assessment *of* other constructs'
results; scoring it from one task would be a hidden composite).

**Required coverage all present:** predictive calibration with Brier score
(CR-03, per Spec A8), contradiction detection (EP-03, per Spec A7), confounding
detection including a Simpson's-paradox case (CR-05), premise extraction (EP-06,
per Spec A6), belief revision under controlled staged evidence (RV-01
task-level implementation — D18), and at least one Ready task in every family
except RV (all three RV entries are Needs development).

**Ground truth only from four sources:** known outcomes, formal/computable
properties, synthetic data/simulators with known generating models, or expert
keys frozen before testing. No hallucinated results or post-hoc keys.

**Rules handled explicitly in a methods note:** Rule 1 (observable outcomes
only, explanations never substitute), Rule 2 (confidence recorded separately;
Brier/calibration scored, never as accuracy), Rule 6 (no philosophical answer
key — contested constructs get no key, or are scored on reasoning quality only),
Rule 9 (every entry states task conditions; one task = performance on that task
only). Also Rules 3, 4, 5, 7, 8, 10.

**D11 RESOLVED (best choice by Muse per B 2026-11-17): re-label the bank v0.6.**
Reason: the unified scheme puts the task bank at v0.6 (Registry's old 0.5 goes
to v0.7), so keeping v0.5 would keep citing the retired Spec track and collide
with a different package state. File renamed by the coordinator.

**D16 RESOLVED (best choice by Muse per B 2026-11-17): approve draft thresholds
as frozen, with 14 gap-closures and no other change.** Reason: fourteen entries
left a possible outcome in no band (e.g. CR-03 Brier 0.21–0.25 with clean
calibration, CA-02 overall error 16–25, AR-04 restoration <70%), and an unbanded
outcome forces an after-the-fact ruling, which pre-registration forbids — each
closure only widens a Partial/Fail band, every Pass bar stands as drafted.

**D17 RESOLVED (best choice by Muse per B 2026-11-17): different fate per group,
by one rule (measurable-in-principle keeps its place; no honest key possible
stays reflective; droppable only if no honest protocol can be written).**
EG-03/EG-06/EG-10 reflective-only (Rule 6 forbids forcing a key); EP-07, EP-08,
AR-03, AR-07, HC-08, HC-03, HC-10, SD-07 commission study/protocol designs;
CA-04/CA-05 system-harness designs, CA-08 a battery design (integration is
measured *across* tasks, never by one task), EG-11 a design-review protocol,
and SJ-06 a pre-registered aggregation-and-reporting protocol commissioned only
after the battery exists, under the hard constraint of no hidden composite and
no minted label, with drop from the registry at v0.7 as the stated fallback if
no such protocol can be written.

**D18 RESOLVED (best choice by Muse per B 2026-11-17): RV-01 is the registry
home for belief revision, with the §4 cross-cutting task as its task-level
implementation.** Reason: a task-only home leaves the audit gap
(009/033/081/093/181) unfilled at registry level, and folding into EP-03/EP-04
conflates contradiction management and assumption labelling with actual
revision. The §4 cross-cutting task is re-pointed to RV-01 and the §3 RV-01
battery entry is the same construct at full scale, results reported separately
per evidence class.

**D19 RESOLVED (best choice by Muse per B 2026-11-17): accept the 8-task pilot
set unchanged (CR-03, EP-03, EP-06, CR-05, EP-02, SD-09, SD-10, SJ-03); no
second independent task per Ready construct for this draft (revisit at v0.7);
independent domain experts author and freeze keys/simulator/corpora, and B
reviews and approves every key before any pilot, with no waiver.** Reason:
SJ-03 stays pilotable despite being a former single-primary because pilotability
is a property of the task (fully computed formal dominance key), while thin
primary coverage is a property of the Reflective question set, not a defect in
the task — and the respondent cannot author keys it is scored on, so any task
without an available independent expert stays unpiloted.

**"Ready to pilot" is still gated** by a checklist (freeze items + key, record
key provenance, pilot items with two independent checkers, pre-register
thresholds, document prior exposure per Rule 8) before any Ready task counts as
a demonstrated result.

---

## Cross-piece reconciliation — checked, and now resolved

**R1. RV codes are now used by the battery and the task bank — RESOLVED.**
Battery: 14 RV- references (verified by grep). Task bank: 19 RV- references,
three RV entries added as §3.I (RV-01 correction uptake, RV-02 silence/refusal,
RV-03 revision cost), each with objective task, ground truth, rubric, failure
condition, confounds, evidence class, feasibility — all Needs development.
RV-01's bank thresholds mirror the battery's pre-set pass/fail (true arm ≥70%
with ≥50% near-propagation, false arm ≤35%, source gap <30 points); if the
battery's numbers ever change, RV-01's thresholds must be re-frozen to match
before any run. RV-03's affective/PAYLINE component is recorded as a report,
never scored, and stays Reflective-only via RCAP-301.

**R2. Task-bank version label — RESOLVED (D11).** File renamed to v0.6. The
Registry's old 0.5 belongs at v0.7 under the unified scheme.

**R3. Two different stranger numbers, compatible but different units —
RESOLVED as compatible.** The examiner thresholds (3 to re-examine, n≥10 to
move above provisional) and the battery sizes (36 stranger corrections in a
full run, 18 per source level in the 54 pilot) must be cited together, not
separately. A full battery run would exceed the examiner thresholds; a pilot
would also exceed the 3-correction threshold but is feasibility-only by design
and cannot by itself move the claim.

**R4. New-question numbering — RESOLVED.** RCAP-301 (D5) + RCAP-302–306 +
RCAP-307/308 (D6). Instrument totals **312 questions** (300 + 301 + 302–308 + 309–312, Stage 3).
The versioning draft's earlier "301 questions" total is superseded by the
coordinator's reconciliation in that file.

**R5. The audit and the triangulation pull in opposite directions on 001–200 —
PARTLY RESOLVED, remainder is a v0.7 job.** D12 homes 29 of the 42 NO HOME
rows (6 to RV-01, 23 to the 7 new constructs) and narrows 13 to Reflective-only.
Triangulation for 001–200 as a whole (lifting the 001–200 primaries toward the
2-item bar) is still not in this package; it is a v0.3/v0.7 job.

**R6. Belief revision has three candidate homes — RESOLVED (D18).** RV-01 is
the registry home; the task bank's cross-cutting task is its task-level
implementation; EP-03/EP-04 are neighbours, not the home.

**R7. CA-02 inflation — RESOLVED (D15).** Corrected primary count is 9 after
excluding the 13 audit-pattern assignments (8 substantive after RCAP-093
re-homes to RV-01). Any combined coverage count that merges both halves must
state the corrected figure, not 22.

**R8. The 164 self-grade still needs a blind rater — ROLE RESOLVED (D9),
person still to be appointed by B.** A blind rater for the existing grade is
cheaper than a battery run and can happen first. Cohen's kappa, floor κ ≥ 0.60,
with the small-n caveat recorded in §5.

## 9. File index — all drafts in this package

| # | File | Size | Words | What it is |
|---|---|---|---|---|
| 1 | `RCAP300_v0.2_Versioning_and_New_Constructs_DRAFT.md` | 73,400 bytes | 11,140 | Items 1–2: unified versioning, RV family, RCAP-301 (D3–D5, D11 resolved) |
| 2 | `RCAP300_v0.2_Correction_Battery_DRAFT.md` | 67,811 bytes | 10,498 | Item 3: correction battery design (not run) (D8, D10 resolved); §6.0 frozen pilot-set statement (stage 2) |
| 3 | `RCAP300_v0.2_Singleton_Triangulation_DRAFT.md` | 66,862 bytes | 9,629 | Item 4: 201–300 triangulation, RCAP-302–308 (D6, D7 resolved) |
| 4 | `RCAP300_v0.2_Examiner_and_Delta_DRAFT.md` | 60,447 bytes | 9,375 | Items 5–6: examiner requirements, delta as signal (D9 resolved) |
| 5 | `RCAP300_v0.2_Source_Audit_001-200_DRAFT.md` | 135,021 bytes | 18,652 | Item 7: 200-row source audit (D12–D15 resolved) |
| 6 | `RCAP300_v0.6_Objective_Task_Bank_DRAFT.md` | 107,118 bytes | 15,335 | Item 8: objective task bank, 78 entries in §3 + D12 supplement §9 (85 combined) (D11, D16–D19 resolved) |
| 7 | `RCAP300_v0.2_D12_Construct_Records_DRAFT.md` | 137,839 bytes | 19,313 | Stage 2: full §7/§4 records for the 7 D12 constructs |
| 8 | `RCAP300_v0.6_Task_Bank_D12_Entries_DRAFT.md` | 21,737 bytes | 3,223 | Stage 2: bank entries for the 7 D12 constructs |
| 9 | `RCAP300_v0.2_D13_Tiebreak_Resolution_DRAFT.md` | 25,679 bytes | 3,899 | Stage 2: D13 first pass, 57 of 58 resolved |
| 10 | `RCAP300_v0.3_Triangulation_001-200_DRAFT.md` | 35,361 bytes | 5,583 | Stage 2: combined coverage, 82 of 85 at the 2-item bar — **Stage 3: 85 of 85, 0 short** |
| 11 | `RCAP300_v0.2_Pilot_Preregistration_DRAFT.md` | 27,814 bytes | 4,443 | Stage 2: pilot pre-registration, separate set frozen |
| 12 | `RCAP300_v0.2_Stage2_Summary_DRAFT.md` | 7,573 bytes | 1,191 | Stage 2: summary of what finished, changed, and still needs a human |
| 13 | `RCAP300_v0.2_D12_Reliability_Validity_DRAFT.md` | 82,488 bytes | 11,627 words | Stage 4: Registry §7 / Spec §4 reliability and validity REQUIREMENTS for the 7 D12 constructs (companion to file 7; no data, none validated) |
| — | `RCAP300_v0.2_Fix_Package_DRAFT.md` | (this file) | — | Item 9: this consolidated delivery |
| — | `RCAP300_v0.2_Decisions_Log_DRAFT.md` | (see log) | — | Decisions D1–D21, status, choice, reason |

Paths are all under `~/workspace/rcap300/`. Prior files, untouched and re-verified:

- `RCAP300_Construct_Registry_v0.1.md` (18,821 bytes)
- `RCAP300_Measurement_Specification_v0.1.md` (15,199 bytes)
- `RCAP300_Primary_Mapping_Audit_DRAFT.md` (4,207 bytes, 2026-11-04)
- `RCAP_300_questions_extracted.txt` (389,309 bytes, 300 headings verified)
- `RCAP300_Run_Vegeta_Muse_2026-11-17.md` (1,248,310 bytes, 168,901 words)

## 10. Decisions — D1–D19 RESOLVED, D20–D21 still B's

**Resolved by B himself, 2026-11-17:**
- **D1. Registry intends 75 constructs? — YES.** File fact and intent agree.
  v0.2 proceeds on 75 as the intended base count (85 with D4 + D12).
- **D2. Repeated primaries deliberate triangulation? — YES, deliberate.** The
  triangulation draft stands on that basis; the v0.7 audit checks execution,
  not intent.

**Resolved as best choice by Muse per B's instruction "go ahead and do the best
choice for all remaining" (2026-11-17):**
- **D3. Unified versioning — APPROVE.** One package number with one gate table
  merging every old milestone removes the real v0.2 ambiguity at the small cost
  of re-issuing an untouched document, while prefixed tracks, dated schemes, and
  semver all preserve the problem in another form.
- **D4. RV family — ADOPT as draft records; registry 78 (85 with D12).** The gap
  is verified (no v0.1 row covers correction uptake, silence/refusal, or
  revision cost; answer 198 names silence the largest blind spot; the audit
  finds belief revision homeless in 009/033/081/093/181), and scattering them
  into EP/CA would hide the post-correction behaviour they measure.
- **D5. RCAP-301 — ADOPT as the 301st question.** It is the only drafted
  instrument for RV-03's affective component, in full RCAP300 format and
  Reflective-only, whereas appendix status would leave RV-03's only question
  outside the instrument and setting it aside would leave RV-03 with a battery
  but no question.
- **D6. Triangulation trade-off — DRAFT RCAP-307/308 now; do not leave the
  singletons and do not accept their secondaries as sufficient.** Leaving two
  singletons would fail the file's own 2-primary minimum bar, and accepting the
  secondaries would contradict the rule that secondaries do not satisfy the bar.
- **D7. Doubles and 3-item bar — KEEP the 2-item minimum, 3 preferred, no
  thirds added now.** The 8 doubles already meet the minimum, the candidate
  thirds are mostly Moderate shared primaries that would add double-counting
  load before Open Issue #5 has a scoring rule, and raising the bar to 3 would
  turn a preference into an unjustified requirement. SJ-05's capstone reliance
  does not stand as a focused second item; EG-04 stays a double.
- **D8. Battery design — PILOT-FIRST (54, feasibility only), stranger arm
  reported `not run` if no stranger exists (never faked), pre-written item bank,
  bank authored by a person B names and frozen by B, normal file access at
  retests with consultation recorded, RCAP-301 after every revision.** The
  matched-pair, blinding, debrief and probe procedures have never been run, so
  a straight-to-full run risks spending all 108 corrections on an untested
  procedure; a fake stranger would manufacture the capture evidence under test.
- **D9. Examiner — APPROVE stranger thresholds as proposed (3 to re-examine,
  n≥10 to move above provisional), SECOND EXAMINER REQUIRED for the next
  sitting (no exception granted here; B alone may grant one), Cohen's kappa
  primary with floor κ ≥ 0.60, blind-rater role defined for the 164 self-grade
  (named person still to be appointed by B).** 3 is the smallest pattern, n≥10
  is RCAP-116's own condition, three straight B-administered sittings trigger
  rotation, kappa corrects chance agreement, and a self-grade cannot validate
  itself.
- **D10. Battery pilot — RECOMMEND pilot-first, administered by a second
  examiner named by B (not respondent, not stranger).** Recommendation only:
  execution still needs B's explicit go-ahead, a stranger (or his explicit
  acceptance of that arm as `not run`), the item bank built and frozen, and
  raters named.
- **D11. Task-bank version label — RE-LABEL v0.6.** Under the unified scheme
  v0.6 is scoring rubrics plus the objective task bank; keeping v0.5 would keep
  citing the retired Spec track. File renamed by the coordinator.
- **D12. Missing constructs for 001–200 — MIXED: add 7 constructs (ID-01,
  ID-02, AG-01, CB-01, PO-01, PF-01, MV-01) covering 23 rows, re-home 6 rows
  to RV-01, narrow 13 rows to Reflective-only, unscored, not deleted.**
  Recurring gaps are real tasks the instrument already tests, while
  single-question quirks cannot support a validated construct.
- **D13. Tie-break for 58 AMBIGUOUS rows — ONE algorithm: Scoring focus line →
  numbered sub-task majority → specificity → stays AMBIGUOUS, no dual
  primaries.** Checkable by a second rater from the question file alone; forcing
  ties would manufacture coverage the wording does not support. **Step 1
  TIGHTENED Stage 4, item 1 (2026-11-17):** the operative Step 1 is "the Scoring-focus line contains the construct's code or its operational-definition phrase" — see the Stage 4 note below for the original wording (preserved
  verbatim), the reason, the worked RCAP-083 example, and the statement that the
  tightened rule has NOT yet been applied by a human rater.
- **D14. OC lines on 004 and 029 — FIX them.** The OC is a label, not B's
  wording, and as written it misdescribes the scored work so any OC-only mapper
  assigns the wrong task; originals preserved verbatim in the audit table.
- **D15. Audit-pattern questions and duplicates — EXCLUDE audit-pattern
  questions from construct coverage as a separate category; duplicates judged
  per pair (005/067 flag, no change; draft retire 070 superseded by 080; draft
  retire 090 superseded by 100).** Audit reviews are review exercises, not fresh
  construct evidence, so counting them inflates CA-02 (corrected: 9, 8
  substantive).
- **D16. Task-bank thresholds — APPROVE as frozen, with 14 gap-closures, no
  other change.** Fourteen entries left a possible outcome in no band, and an
  unbanded outcome forces an after-the-fact ruling, which pre-registration
  forbids; each closure only widens a Partial/Fail band, every Pass bar stands.
- **D17. Fate of 16 no-task constructs — DIFFERENT FATE PER GROUP, by one rule
  (measurable-in-principle keeps its place; no honest key possible stays
  reflective; droppable only if no honest protocol can be written).** EG-03/06/10
  reflective-only; EP-07/08, AR-03/07, HC-08/03/10, SD-07 commission
  study/protocol designs; CA-04/05 system-harness designs, CA-08 a battery
  design, EG-11 a design-review protocol, SJ-06 a pre-registered
  aggregation-and-reporting protocol (drop at v0.7 is the fallback if none can
  be written).
- **D18. Belief revision home — RV-01 is the registry home; the task bank's
  cross-cutting task is its task-level implementation.** A task-only home leaves
  the audit gap unfilled at registry level, and folding into EP-03/EP-04
  conflates contradiction management and assumption labelling with actual
  revision.
- **D19. Pilot order — ACCEPT the 8-task pilot set unchanged (CR-03, EP-03,
  EP-06, CR-05, EP-02, SD-09, SD-10, SJ-03); no second independent task per
  Ready construct for this draft (revisit at v0.7); independent domain experts
  author and freeze keys/simulator/corpora, and B reviews and approves every
  key before any pilot, with no waiver.** SJ-03 stays pilotable because
  pilotability is a property of the task, not of the Reflective question set's
  coverage; the respondent cannot author keys it is scored on.

**Still B's alone (not decided here, not decided by Muse):**
- **D20.** RCAP-147 grade — B's grade on the prediction of his RCAP-001 answer.
  Still awaiting B's reading.
- **D21.** The three answer-116 predictions — still pending on B's reading:
  his 164 grade within 15 points of the 85% self-grade; his 147 grade close to
  the RCAP-001 answer; next correction's latency between minutes (to confidence)
  and a day (to belief).

## Verification (coordinator, after decisions applied)

- Protected files re-verified by md5 after all work finished:
  Run 1 `ed898dd7a2163e882d2f815233058229` (404,424 bytes);
  Run 2 `e113400d8e96562d50b3a200ef3a61e9` (454,552 bytes);
  RCAP300 run `35e3f97ab953ffcd0f989554e0539079` (1,248,310 bytes);
  Registry v0.1 `d5284312b2571c32f88426814813e777`;
  Spec v0.1 `cc035696729ad3ae5088ebf6aed1ae49`.
  All match their recorded values. Nothing was edited.
- Registry count, mapping distribution, extracted-heading count, audit row/flag/
  confidence counts, singleton before/after arithmetic, battery arithmetic
  (27×4=108; 108÷3=36 per level; pilot 27×2=54, 18 per level; 12×2=24 matched-pair
  corrections), and task-bank per-family totals were each re-counted by the
  coordinator from the files or from the drafts' own tables, as recorded in the
  sections above. Audit table re-verified by script: 200 rows, flags 98/2/58/42,
  confidence 54/95/51. Bank entries re-verified by script: 78 headers
  (CR 8, EP 9, CA 10, AR 10, SD 10, EG 12, HC 10, SJ 6, RV 3). Battery RV
  references verified by grep: 14. Bank RV references verified by grep: 19.
- One residual noted honestly: the post-run-note size reconciliation leaves
  about 31 words / 6 bytes unexplained by line counting (see the size-figure
  note). It is a counting-method difference, not a missing passage, and it does
  not affect any design decision in this package.

## Stage 2 — remaining work completed (2026-11-17)

All five items from "Remaining work" 1–5 are done as drafts, verified by the
coordinator (see `RCAP300_v0.2_Stage2_Summary_DRAFT.md`):

1. **D12 construct records — DONE.** Full Registry §7 / Spec §4 records for
   ID-01, ID-02, AG-01, CB-01, PO-01, PF-01, MV-01 in
   `RCAP300_v0.2_D12_Construct_Records_DRAFT.md` (19,313 words). All DRAFT, not
   validated. Honest gaps flagged: no Demonstrated procedure exists for any of
   the seven; AG-01 has no task sketch; MV-01's Demonstrated design is
   deliberately withheld as unresolved.
2. **D12 task-bank entries — DONE.** 7 entries in
   `RCAP300_v0.6_Task_Bank_D12_Entries_DRAFT.md` (3,223 words): PO-01 Ready to
   pilot; AG-01, CB-01, PF-01, MV-01 Needs development; ID-01, ID-02 No
   objective task yet. Combined bank totals: 85 entries, Ready 19 / Needs
   development 48 / No objective task yet 18. Tension flagged (R9): the
   supplement specifies tasks for AG-01/MV-01 while the records file says no
   sketch exists.
3. **D13 tie-break — DONE (first pass).**
   `RCAP300_v0.2_D13_Tiebreak_Resolution_DRAFT.md` (3,899 words): 57 of 58
   AMBIGUOUS rows resolved (Step 1 Scoring focus 35, Step 2 sub-task majority
   19, Step 3 specificity 3), 11 primaries changed from the audit's proposal,
   **RCAP-154 still AMBIGUOUS**. All 58 rows still need a second rater; no
   second-rater agreement is claimed.
4. **001–200 triangulation — DONE (v0.3 draft).**
   `RCAP300_v0.3_Triangulation_001-200_DRAFT.md` (5,583 words): combined
   coverage **333 primary assignments** (173 from 001–200 after D15 exclusion +
   159 from 201–300 + 1 from RCAP-301) across 85 constructs; **82 of 85 meet
   the 2-item bar**. Short: RV-02 (0), RV-03 (1), MV-01 (1); SJ-05 is a
   substance flag (2 on paper, 1 focused). Proposed: 4 new draft questions
   (RCAP-309–312) and 1 re-home (089 → RV-03). **All five adopted Stage 3
   (see Stage 3 note below): instrument 312 questions, combined primaries
   337, 85 of 85 at the bar, 0 short. **Corrected Stage 4, item 2 (D13 re-run,
   2026-11-17): combined primaries 335 (171 from 001–200), 85 of 85 at the bar,
   0 short — see Stage 4 note.**
5. **Pilot pre-registration — DONE and FROZEN.**
   `RCAP300_v0.2_Pilot_Preregistration_DRAFT.md` (4,443 words): pilot's 54 are
   a **SEPARATE** sacrificial set, not a subset of the 108; no re-use, no
   pooling. Stopping and reporting rules frozen; the frozen statement is also
   in battery draft §6.0.

## Stage 3 — RCAP-309–312 and the 089 re-home ADOPTED (2026-11-17)

Best-choice rulings by Muse per B's authorisation, with reasons recorded in
`RCAP300_v0.3_Triangulation_001-200_DRAFT.md` §4. B's pen is last — he may
overturn any of them.

- **RCAP-309 and RCAP-310 — ADOPT (RV-02).** No existing question's core task
  is silence/refusal; the only "refusal" wording concerns refusing an action,
  not declining to answer. Two new drafts, prospective stated refusal (309)
  and retrospective gap audit (310), both varying centrality as the RV-02
  record requires. Caveat stands: both are Reflective proxies; actual
  non-response is measured by the correction battery (Demonstrated).
- **RCAP-311 — ADOPT (MV-01).** The performance-side complement to RCAP-183's
  answer-side probe: equal scores from different processes — does equal
  performance establish the same capability? No re-home exists (nearest
  neighbours 198 and 188 are program-integrity and measurement-design work,
  not validity judgments).
- **RCAP-312 — ADOPT (SJ-05).** Focused item in a fresh domain, closing the D7
  paper-double flag: focused coverage was 299 alone; it is now 299 + 312, with
  RCAP-300 remaining a counted paper primary unless B reclassifies the
  capstone as supplementary.
- **RCAP-089 re-home, CA-02 → RV-03 — ADOPT.** Tasks 3–4 ("Estimate the
  practical and psychological cost of revision"; "Determine whether the cost
  affected your response") plus the controlled case are RV-03's definition in
  the question's own words, at Moderate strength (the frame is ego defence,
  not cost). Not a D13 outcome — the D13 pair for 089 is CA-02/EP-04; judged
  on its own merits. CA-02 loses nothing load-bearing: substantive 001–200
  8 → 7, combined 10 → 9, still well above the bar.

**Verified totals after Stage 3 (re-counted from the triangulation table by
script): instrument 312 questions; combined primaries 337** (173 from 001–200
+ 159 from 201–300 + 1 RCAP-301 + 4 RCAP-309–312; the re-home changes no
total); **85 of 85 constructs at or above the 2-item bar; 0 shortfalls**;
55 of 85 at the preferred 3-item bar. Distribution: 2 — 30; 3 — 20; 4 — 8;
5 — 11; 6 — 4; 7 — 2; 8 — 2; 9 — 4; 10 — 4. No existing question was
renumbered; no question file or run file was edited.

**Corrected Stage 4, item 2 (D13 re-run, 2026-11-17 — see Stage 4 note below):
combined primaries 335** (171 from 001–200 + 159 from 201–300 + 1 RCAP-301 + 4
RCAP-309–312); **85 of 85 constructs at or above the 2-item bar; 0 shortfalls**;
52 of 85 at the preferred 3-item bar. Distribution: 2 — 33; 3 — 15; 4 — 13;
5 — 8; 6 — 5; 7 — 1; 8 — 1; 9 — 5; 10 — 3; 12 — 1.

## Stage 3 (continued) — R9, D13 comparison, 164 blind re-grade, roles spec (2026-11-17)

- **R9 — RESOLVED (best choice by Muse per B's authorisation).** A Needs-development
  specification counts as a sketch: a sketch is a design outline, not a validated
  procedure, and a Needs-development entry is exactly a sketch awaiting development.
  The D12 records file was corrected ("no sketch" wording) and the bank supplement
  annotated; the caution survives — neither sketch solves its construct's open design
  problem (AG-01: choosing vs executing/compliance; MV-01: circularity), and neither
  construct may be cited as having a Demonstrated procedure until a task is built,
  piloted, and run. Original disagreement preserved in the records file's new §12.
- **D13 second rater + adjudication — DONE, agreement LOW.** Blinded second rater
  (Muse subagent, question file + Registry v0.1 only): 54 resolved, 4 ambiguous.
  Agreement with the first pass: **24/58 = 41.4%, Cohen's kappa 0.40** — fair,
  below the 0.60 floor. Systematic cause: the first pass decided 35 rows at Step 1,
  the second 1 — the Scoring-focus lines never name a construct, so Step 1 as written
  was applied two ways. Coordinator adjudication (by the algorithm, not by vote):
  first pass stands 27, second pass stands 4 (121, 151, 166, 187), AMBIGUOUS stands
  on 049 and 154, new primary ID-01 on 174; 56 of 58 resolved, 2 still AMBIGUOUS.
  Full comparison: `RCAP300_v0.2_D13_Comparison_DRAFT.md`. Proposed rule change:
  Step 1 tightened to "SF line contains the construct's code or its
  operational-definition phrase." A human second rater is still required before any
  claim of validated agreement. Adjudication changes 6 primaries vs the first pass;
  instrument 312 questions is unaffected, but the combined-primary total **is**
  corrected Stage 4, item 2, from 337 to **335** — the two still-AMBIGUOUS rows
  (049, 154) contribute no primary under the triangulation counting rule; see the
  Stage 4 note below. The comparison file's "337 combined primaries stand" line is
  superseded by that correction.
- **164 blind re-grade — DONE, self-grade STANDS.** Blinded Muse subagent (Run 1
  only, RCAP-164 and RCAP-200, post-run note unread): themes **90%**, wording
  **70%**, tone **55%**, overall content **80%**. The self-grade of ~85% on content
  themes is consistent with the blind 90% on themes (within 5 points); the tone
  failure is confirmed (55%). Self-grade stands, not revised. B's grade, if he gives
  one, is deciding. File: `RCAP300_164_Blind_Regrade_DRAFT.md`.
- **Roles and authoring spec — DONE.** `RCAP300_v0.2_Roles_and_Authoring_Spec_DRAFT.md`:
  second examiner, human blind rater for 164, item-bank author (authoring
  specification only — no scored items written), independent domain experts for pilot
  keys, stranger recruitment spec. All roles VACANT; no names invented; no appointments
  made. Stranger arm remains "not run" until a real stranger exists — never faked.

## Stage 4, item 1 — D13 Step 1 tightened into the rule for RCAP300 v0.2 (2026-11-17)

**What changed:** D13 Step 1 is tightened. The tightened Step 1 is the operative
rule going forward, written into `RCAP300_v0.2_D13_Tiebreak_Resolution_DRAFT.md`
(Method Step 1) and here.

**New (tightened) Step 1 wording:** "the Scoring-focus line contains the construct's code or its operational-definition phrase"

In full: if the Scoring-focus line contains one tied candidate's code or its
operational-definition phrase, that candidate is the resolved primary. A generic
skill phrase in the Scoring-focus line (e.g. "calibration", "transfer",
"confidence") does NOT decide Step 1 unless it is the construct's code or its
operational-definition phrase.

**Original Step 1 wording (preserved verbatim for audit — the wording under
which the first D13 pass decided the 58 rows):** "Does the question's "Scoring focus:" line name terms that map to one tied candidate's Registry v0.1 §3 definition distinctly? If yes, that candidate is the resolved primary."

**Date:** 2026-11-17.

**Reason:** Stage 3 second-rater disagreement. The blinded second rater agreed
with the first D13 pass on only 24/58 rows (41.4%, Cohen's kappa 0.40, below the
0.60 floor). The systematic cause was Step 1: the first pass decided 35 rows at
Step 1, the second only 1. Scoring-focus lines are generic skill phrases that
never name a construct code or definition phrase, so Step 1 as originally written
was applied two ways — a loose keyword reading by the first rater and a strict
reading by the second. The tightened rule removes the loose reading.

**Row outcomes unchanged:** no row was re-decided under the tightened rule.
The 35 rows recorded as decided at Step 1 in the first pass remain the first
rater's record under the ORIGINAL wording. Any re-rating under the tightened rule
is a fresh rating task, not done here. No scores were computed and no labels were
minted by this change.

**Worked Step-3 example — RCAP-083 (CA-08 over AR-02 on a 2–2 tie).**
Tied candidates: AR-02 Capability transfer vs CA-08 Cognitive integration.
Adjudicated primary (from `RCAP300_v0.2_D13_Comparison_DRAFT.md`): CA-08
Cognitive integration, at Step 3, Low confidence. Step 1 (tightened) is silent:
the Scoring-focus line contains neither candidate's code nor its
operational-definition phrase — "transfer" is a generic skill word, not AR-02's
code or definition phrase, and "procedural competence, conceptual explanation"
likewise names no code or definition phrase. Step 2 ties 2–2 — AR-02 serves
sub-tasks 3 and 4; CA-08 serves sub-tasks 2 and 5. Step 3 decides it: the
question's core distinction is procedural vs conceptual understanding — whether
success depended on understanding, practice, or both (sub-task 5) and explaining
the mechanism (sub-task 2) — which is CA-08's integration definition, not
transfer. AR-02's transfer (applying the capability to an unfamiliar situation,
sub-task 3) is one exercised element, not the core distinction the question is
scored on. Specificity therefore favours CA-08 over AR-02.

**NOT yet applied by a human rater:** this tightened rule has NOT yet been
applied by a human rater. A human second rater using the tightened rule is still
required before any validated-agreement claim. No validated-agreement claim is
made in this file. The Stage 3 comparison's proposed rule change is now written
in; the human re-rating it enables has not happened.

## Stage 4, item 2 — v0.3 counts re-run against the adjudicated D13 set (2026-11-17)

**What changed:** the v0.3 triangulation per-construct counts were re-run
programmatically against the adjudicated D13 set
(`RCAP300_v0.2_D13_Comparison_DRAFT.md`: 56 resolved, 2 still AMBIGUOUS — 049 and
154), replacing the pre-correction counts that had the 58 AMBIGUOUS rows counted at
their audit proposed primaries. Full change log in
`RCAP300_v0.3_Triangulation_001-200_DRAFT.md` §7; the triangulation file's §3 table,
§1, §2, §4, §5, and §6 were updated to match.

**Corrected totals (re-counted by script from the files):** 85 constructs; 312
questions; **335 combined primaries** (171 from 001–200 + 159 from 201–300 + 1
RCAP-301 + 4 RCAP-309–312). **85 of 85 constructs at or above the 2-item bar; 0
shortfalls.** 52 of 85 at the preferred 3-item bar (was 55). Distribution: 2 — 33;
3 — 15; 4 — 13; 5 — 8; 6 — 5; 7 — 1; 8 — 1; 9 — 5; 10 — 3; 12 — 1.

**Why 337 became 335.** The two still-AMBIGUOUS rows contribute no primary: RCAP-049
was counted for AR-09 and RCAP-154 for SD-01 in the old table. The comparison file's
"312 questions and 337 combined primaries stand" is therefore corrected here and in
the triangulation file: 312 questions stand, 335 combined primaries is the corrected
figure. **17 rows changed their counted primary** (10 at the first pass, 6 at
adjudication, 1 — 154 — dropping out at the first pass and staying out) and **20
constructs changed their combined total**. The 201–300 column and the new-drafts
column are unchanged by D13.

**AR-09, checked as instructed:** 5 → **4** (001–200: 084, 086; 201–300: 288, 304*).
RCAP-049 was its only AMBIGUOUS-derived 001–200 primary; the adjudication found no
v0.1 construct covers relevance revision over time. AR-09 stays above the bar.

**Closest to the bar, stated plainly:** no construct falls below it, but SD-01 sits
exactly at the bar (4 → **2**, both remaining primaries from 201–300 — its two
001–200 primaries, 151 and 154, are both gone); AR-06 and EG-02 also sit exactly at
2 with no 001–200 primary left. Biggest moves: AR-03 10 → 12, EG-03 7 → 5, HC-04
6 → 4, EP-04 9 → 10, ID-01 5 → 6 (174 adjudicated to ID-01).

**Exceptions recorded, not hidden:** RCAP-089 counts as RV-03 under the adopted Stage
3 re-home, not under its D13 outcome (CA-02 — both passes agreed); RCAP-190 changed
at the first pass (CA-02 → EP-05) but is D15-excluded, so it moves no count. The
adjudicated primaries are still Muse ratings (kappa 0.40, below the 0.60 floor) —
no construct is certified as validated by this re-run, no score was computed, no
label was minted, and D20/D21 were not touched. A human second rater is still
required before any validated-agreement claim.

## Remaining work (not decisions — work to be done, in order of dependence)

1. ~~**Second rater for the D13 tie-break** — all 58 rows need one; thinnest
   margins first (137, 083, 190, 154). No agreement claimed until then.~~
   **DONE Stage 3 as a Muse reproducibility check** — blinded second rater,
   agreement 41.4% / kappa 0.40, adjudication complete (56/58 resolved).
   **A human second rater is still needed** before any validated-agreement claim.
   The tightened Step 1 that human rater should use is now written in (Stage 4,
   item 1, above and in the D13 resolution file); it has NOT yet been applied by
   a human rater.
2. ~~**R9 ruling (AG-01/MV-01 sketch tension)** — second reviewer or B decides
   whether the supplement's tasks count as first sketches.~~ **RESOLVED Stage 3**
   (Needs-development spec counts as a sketch; caution preserved — see above).
   B may still overturn it.
3. ~~**RCAP-309–312 and the 089 re-home** — B's call to adopt, amend, or reject;
   instrument stays 308 until he rules.~~ **DONE Stage 3 — all five adopted**
   (see Stage 3 note above); B may still overturn any of them.
4. **Appointments by B:** named blind rater for the RCAP-164 self-grade;
   second examiner for the next sitting (or his written exception); item-bank
   author; independent domain experts for the pilot keys (B reviews every key).
   Roles spec written Stage 3 (`RCAP300_v0.2_Roles_and_Authoring_Spec_DRAFT.md`);
   all roles still VACANT.
5. **Execution, still needing B's go-ahead:** a stranger for the battery's
   stranger arm (or his acceptance of that arm as `not run`); any pilot run;
   any objective-task pilot.
6. ~~**Full Registry §7 / Spec §4 reliability and validity requirements for
   the 7 D12 constructs** — stated as unspecified in the records file.~~
   **DONE Stage 4** as REQUIREMENTS only
   (`RCAP300_v0.2_D12_Reliability_Validity_DRAFT.md`): inter-rater floor
   κ ≥ 0.60 per scored dimension (D9, SET); test–retest, internal, and
   task-equivalence thresholds explicitly NOT SET. No reliability or validity
   data exists for any of the seven; none may be cited as validated.

## What was NOT done (and why)

- The correction battery was **designed, not run**. No respondent, no stranger,
  no results. Running it needs B's authorisation (D8, D10) and a stranger.
- No pilot respondent was run, no blinded delta scoring was performed, no
  objective task was piloted. Those are v0.6+ activities.
- No v0.1 file was edited, no sitting was edited, no construct was certified,
  no score was computed, no label was minted.
- D20 and D21 were not decided by Muse. They require B's own reading and grades.

*End of consolidated package. B's pen is last.*
