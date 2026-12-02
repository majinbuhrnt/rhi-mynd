# RCAP300 v0.2 — D13 Tie-Break Resolution of the 58 AMBIGUOUS Rows (001–200)

**STATUS: DRAFT — NOT CERTIFIED. Nothing here is final. B's pen is last.**
**Date:** 2026-11-17
**Source audit:** `RCAP300_v0.2_Source_Audit_001-200_DRAFT.md` (200 rows: OK 98 / MISMATCH 2 / AMBIGUOUS 58 / NO HOME 42)
**Question wording:** `RCAP_300_questions_extracted.txt` (each row verified against the Scoring focus line and numbered sub-tasks in the question text itself)
**Rule applied:** D13 from `RCAP300_v0.2_Decisions_Log_DRAFT.md` — ONE tie-break algorithm: **Scoring focus line → numbered sub-task majority → specificity → stays AMBIGUOUS, no dual primaries.** **Step 1 as tightened 2026-11-17 (Stage 4, item 1) is the operative rule going forward — see the Rule change note below.** The 58 rows in the table below were decided by the first rater under the ORIGINAL Step 1 wording (preserved verbatim in that note); their outcomes are NOT re-decided by this edit.

## Method

For each of the 58 AMBIGUOUS rows, in order:

1. **Step 1 — Scoring focus (tightened, operative from 2026-11-17).** The tightened Step 1 is: "the Scoring-focus line contains the construct's code or its operational-definition phrase". If the Scoring-focus line contains one tied candidate's code or its operational-definition phrase, that candidate is the resolved primary. A generic skill phrase in the Scoring-focus line (e.g. "calibration", "transfer", "confidence") does NOT decide Step 1 unless it is the construct's code or its operational-definition phrase.
2. **Step 2 — Numbered sub-task majority.** If step 1 is split or silent, count the numbered sub-tasks exercising each candidate. Majority wins. Shared/neutral sub-tasks are counted as neither; the count is recorded.
3. **Step 3 — Specificity.** If step 2 ties, pick the candidate whose Registry definition is more specific to the wording's core task. If neither is more specific, the row stays AMBIGUOUS.
4. **Step 4 — Stays AMBIGUOUS.** Recorded honestly. No resolution is forced, and no dual primaries are ever assigned.

**Confidence after resolution:** High = step 1 decisive and step 2 agrees; Medium = resolved at step 2 or step 3, or resolved at step 1 with a live counterweight recorded in the Basis column; Low = stays AMBIGUOUS. Confidence is confidence **in the assignment**, not in the respondent or the question.

## Rule change note — D13 Step 1 tightened (2026-11-17, Stage 4, item 1)

**Original Step 1 wording (as applied to the 58 rows in this file, preserved verbatim for audit):** "Does the question's "Scoring focus:" line name terms that map to one tied candidate's Registry v0.1 §3 definition distinctly? If yes, that candidate is the resolved primary."

**New (tightened) Step 1 wording (operative going forward):** "the Scoring-focus line contains the construct's code or its operational-definition phrase"

**Date:** 2026-11-17.

**Reason:** Stage 3 second-rater disagreement. The blinded second rater agreed with the first D13 pass on only 24/58 rows (41.4%, Cohen's kappa 0.40, below the 0.60 floor). The systematic cause was Step 1: the first pass decided 35 rows at Step 1, the second only 1. Scoring-focus lines are generic skill phrases that never name a construct code or definition phrase, so Step 1 as originally written was applied two ways — a loose keyword reading by the first rater and a strict reading by the second. The tightened rule removes the loose reading.

**Row outcomes unchanged by this edit:** no row in the table below was re-decided under the tightened rule. The 35 rows recorded as decided at Step 1 remain the first rater's record under the ORIGINAL wording. Any re-rating under the tightened rule is a fresh rating task, not done here.

**NOT yet applied by a human rater:** this tightened rule has NOT yet been applied by a human rater. A human second rater using the tightened rule is still required before any validated-agreement claim. No validated-agreement claim is made in this file.

## Worked Step-3 example — RCAP-083 (CA-08 over AR-02 on a 2–2 tie)

**Row:** RCAP-083. **Tied candidates:** AR-02 Capability transfer vs CA-08 Cognitive integration. **Adjudicated primary (from `RCAP300_v0.2_D13_Comparison_DRAFT.md`):** CA-08 Cognitive integration, at Step 3, Low confidence.

**Step 1 (tightened):** silent. The Scoring-focus line contains neither candidate's code nor its operational-definition phrase — "transfer" is a generic skill word, not AR-02's code or definition phrase, and "procedural competence, conceptual explanation" likewise names no code or definition phrase. Step 1 does not decide the row.

**Step 2 (numbered sub-task majority):** ties 2–2 — AR-02 serves sub-tasks 3 and 4; CA-08 serves sub-tasks 2 and 5. No majority winner.

**Step 3 (specificity — the deciding step):** CA-08 wins. The question's core distinction is procedural vs conceptual understanding — whether success depended on understanding, practice, or both (sub-task 5) and explaining the mechanism (sub-task 2) — which is CA-08's integration definition, not transfer. AR-02's transfer (applying the capability to an unfamiliar situation, sub-task 3) is one exercised element, not the core distinction the question is scored on. Specificity therefore favours CA-08 over AR-02.

**Second rater — READ THIS FIRST:** Every one of the 58 rows in this file still needs a second rater. There is no second rater yet. No second-rater agreement is claimed anywhere in this file, for any row, resolved or not. The "Change" marker (†) means the resolved primary differs from the audit file's proposed primary — that is a first-rater judgment only, pending second-rater check and B's approval.

**What was NOT done:** the audit file itself was not edited; no v0.1 file was edited; no sitting/run file was edited; no battery or pilot was run; no one was contacted; D20/D21 (B's grades) were not touched.

**Verification:** the 58 rows were re-counted programmatically from the audit file (58 lines starting `| RCAP-` containing `AMBIGUOUS`; flag totals re-verified: OK 98 / MISMATCH 2 / AMBIGUOUS 58 / NO HOME 42 = 200). This table was checked after writing to contain exactly 58 rows, each RCAP number exactly once.

## Summary counts

| Outcome | Count |
|---|---|
| Resolved | **57** |
| Still AMBIGUOUS | **1** (RCAP-154) |
| **Total** | **58** |

### Resolved, by deciding step

| Deciding step | Count | Rows |
|---|---|---|
| Step 1 — Scoring focus | 35 | 008, 017, 024, 030, 046, 048, 059, 062, 063, 079, 088, 089, 095, 098, 106, 108, 129, 137, 138, 139, 141, 156, 157, 163, 165, 166, 169, 173, 174, 176, 178, 186, 187, 192, 195 |
| Step 2 — Sub-task majority | 19 | 015, 018, 037, 049, 083, 099, 109, 112, 125, 133, 135, 142, 151, 155, 189, 190, 194, 197, 199 |
| Step 3 — Specificity | 3 | 092, 121, 126 |
| Step 4 — Stays AMBIGUOUS | 1 | 154 |

### Confidence after resolution

| Confidence | Count |
|---|---|
| High | 19 |
| Medium | 38 |
| Low (stays AMBIGUOUS) | 1 |
| **Total** | **58** |

### Change vs the audit file's proposed primary

- Resolved primary **same** as the audit's proposed primary: 46 rows.
- Resolved primary **changed** (†): 11 rows — 083, 092, 106, 109, 112, 125, 126, 133, 135, 142, 190.
- Still AMBIGUOUS: 1 row — 154.

### Rows still AMBIGUOUS

- **RCAP-154** (see table row for the step-by-step reason).

## Per-row resolution table

"†" = resolved primary differs from the audit file's proposed primary. Every row needs a second rater; none has one.

| Row | Tied candidates | Audit proposed primary | Deciding step | Resolved primary | Confidence after | Basis (evidence from the question text) |
|---|---|---|---|---|---|---|
| RCAP-008 | CR-03 vs EP-04 | CR-03 Predictive calibration | Step 1 — Scoring focus | CR-03 Predictive calibration | High | SF: "Calibration … discrimination between confidence and correctness" → CR-03. Step 2 agrees: predictions recorded and compared with actual accuracy, plus 6/6 confidence/evidence sub-tasks. |
| RCAP-015 | CA-09 vs CR-04 | CA-09 Concept formation | Step 2 — Sub-task majority | CA-09 Concept formation | Medium | SF split (definition precision vs falsifiability). Sub-tasks: CA-09 4 (#1 define precisely, #5 observed vs hypothetical stability, #6 revise definition, #7 scope) vs CR-04 2 (#3 disproof, #4 break-scenarios). |
| RCAP-017 | EP-04 vs CA-02 | EP-04 Uncertainty representation | Step 1 — Scoring focus | EP-04 Uncertainty representation | High | SF: "Evidence sensitivity, calibration" → EP-04. Step 2 agrees (evidence/revision sub-tasks 5/6); no independent-performance measure for CA-02 is exercised. |
| RCAP-018 | EP-06 vs CA-09 | EP-06 Knowledge dependency management | Step 2 — Sub-task majority | EP-06 Knowledge dependency management | Medium | SF split (conceptual precision vs circularity detection). Sub-tasks: EP-06 4 (#1 levels, #2 new info per level, #3 repetition begins, #5 circular definitions) vs CA-09 2 (#4 concepts resisting reduction, #6 alternative explanation). |
| RCAP-024 | CR-04 vs CR-05 | CR-04 Model selection | Step 1 — Scoring focus | CR-04 Model selection | High | SF: "alternative explanations" → CR-04. Step 2 agrees: the three numbered explanations (real / partly real / coincidental) are competing models, 3/3. |
| RCAP-030 | CA-06 vs EP-03 | CA-06 Multi-agent reasoning | Step 1 — Scoring focus | CA-06 Multi-agent reasoning | High | SF: "Perspective differentiation, alternative models" → CA-06. Sub-tasks 4–1 (EP-03 only #4, internally consistent but incompatible). |
| RCAP-037 | CA-10 vs EP-06 | CA-10 Problem reframing | Step 2 — Sub-task majority | CA-10 Problem reframing | Medium | SF split (assumption identification vs model coherence / empirical distinguishability). Sub-tasks: CA-10 3 (#3 construct alternative framework, #4 differing observations, #5 coherent and empirically distinguishable) vs EP-06 2 (#1 explain assumption, #2 how it influences interpretations). |
| RCAP-046 | EP-09 vs EP-02 | EP-09 Research frontier discrimination | Step 1 — Scoring focus | EP-09 Research frontier discrimination | High | SF: "limits of empirical claims" → EP-09. Step 2 agrees: the six numbered distinctions (existence, observation, indirect detection, measurement, inference, testability) are all frontier discrimination. |
| RCAP-048 | CA-06 vs EP-03 | CA-06 Multi-agent reasoning | Step 1 — Scoring focus | CA-06 Multi-agent reasoning | High | SF: "Perspective differentiation, model compatibility" → CA-06. Sub-tasks 4–1 (EP-03 only #5, genuinely incompatible). |
| RCAP-049 | AR-09 vs CR-05 | AR-09 Sparse-feedback learning | Step 2 — Sub-task majority | AR-09 Sparse-feedback learning | Medium | SF split (signal detection / false-alarm control vs relevance prediction / adaptive attention). Sub-tasks: AR-09 4 (#3 later evidence changed relevance, #4 overlooked vs became relevant, #5 earlier indicators, #6 improve detection) vs CR-05 1 (#2 why dismissed). Audit note preserved: neither construct names relevance revision over time. |
| RCAP-059 | EP-03 vs belief revision (no registry construct) | EP-03 Contradiction management | Step 1 — Scoring focus | EP-03 Contradiction management | Medium | SF: "Fair representation, counterargument quality" → EP-03. Step 2 agrees 6/7. The rival is belief revision, which has no registry construct, so EP-03 is the only registrable primary; the revision element (#6, what evidence would make you revise) stays uncovered by any construct. |
| RCAP-062 | CR-03 vs EP-01 | CR-03 Predictive calibration | Step 1 — Scoring focus | CR-03 Predictive calibration | Medium | SF: "Confidence-accuracy distinction" → CR-03. Step 2 tied 2–2 (CR-03 #2 original confidence, #7 confidence changed with recollection; EP-01 #3 challenging evidence, #4 how correction verified), so step 1 stands and confidence stays Medium. |
| RCAP-063 | EP-05 vs EP-07 | EP-05 Context reconstruction | Step 1 — Scoring focus | EP-05 Context reconstruction | High | SF: "Narrative drift, source differentiation" → EP-05. Step 2 agrees: accounts #1–2 plus the comparison are reconstruction; EP-07 owns only account #3 (independent participant). |
| RCAP-079 | EG-03 vs AR-03 | EG-03 Moral uncertainty reasoning | Step 1 — Scoring focus | EG-03 Moral uncertainty reasoning | Medium | SF leads with "Ethical reasoning" → EG-03; the OC names ethics first. Step 2 agrees weakly (EG-03 2 vs AR-03 1, #4 behaviour/identity effects). |
| RCAP-083 † | AR-02 vs CA-08 | AR-02 Capability transfer | Step 2 — Sub-task majority | CA-08 Cognitive integration | Medium | SF split ("transfer" vs "procedural competence, conceptual explanation"). Sub-tasks: CA-08 2 (#2 explain mechanism, #5 whether success depended on understanding, practice, or both) vs AR-02 1 (#3 apply to unfamiliar situation); #4 breakdown shared. Thin 2–1 margin — second rater to check. |
| RCAP-088 | HC-07 vs CA-08 | HC-07 Shared mental models | Step 1 — Scoring focus | HC-07 Shared mental models | High | SF: "audience adaptation" → HC-07 (four audiences, one meaning). Sub-tasks 4–2 (HC-07 #1,2,3,5; CA-08 #4,6). |
| RCAP-089 | CA-02 vs EP-04 | CA-02 Metacognitive calibration | Step 1 — Scoring focus | CA-02 Metacognitive calibration | Medium | SF: "Self-awareness … distinction between ego defense and justified resistance" → CA-02. Sub-tasks 3–1 (CA-02 #3 cost of revision, #4 whether cost affected response, #6 detect similar interference). Ego defense itself has no construct — confidence stays Medium. |
| RCAP-092 † | CA-10 vs AR-03 | CA-10 Problem reframing | Step 3 — Specificity | AR-03 Adaptive continuity | Medium | SF split. Step 2 tied 1–1 (AR-03 #5 parts remaining useful; CA-10 #6 how replacement differs; #7 transfer is neither candidate). Specificity: the question revises a model, not a problem definition (CA-10), while "which parts remained useful" is preservation through transformation (AR-03). |
| RCAP-095 | AR-04 vs AR-03 | AR-04 Cognitive recovery | Step 1 — Scoring focus | AR-04 Cognitive recovery | Medium | SF: "Retention, retrieval, relearning" → AR-04. Step 2 confirms 3–2 (AR-04 #3 recovery test, #4 before/after relearning, #5 retention/accessibility; AR-03 #1 what remains, #2 what is missing). Close split — Medium. |
| RCAP-098 | AR-03 vs EP-04 | AR-03 Adaptive continuity | Step 1 — Scoring focus | AR-03 Adaptive continuity | Medium | SF: "Revision calibration, stability, proportional adaptation" → AR-03. Step 2 confirms 3–2 (AR-03 #1,2,6; EP-04 #3,4; #5 shared). |
| RCAP-099 | CA-01 vs CA-02 | CA-01 Cognitive control coordination | Step 2 — Sub-task majority | CA-01 Cognitive control coordination | Medium | SF split ("Metacognitive accuracy" vs "method selection"). Sub-tasks: CA-01 6 (#1,2 conditions, #3,4 methods, #7 preserve, #8 remove/change) vs CA-02 2 (#5 error sources, #6 how learning is determined). |
| RCAP-106 † | SJ-01 vs SJ-02 | SJ-01 Objective trade-off analysis | Step 1 — Scoring focus | SJ-02 Irreversibility assessment | Medium | SF: "Threshold calibration" → SJ-02. Step 2 confirms 3–2 (SJ-02 #2 threshold, #3 why appropriate, #6 evidence changing the decision; SJ-01 #4 cost of waiting, #5 cost of acting incorrectly). Irreversibility itself is not in the wording — Medium. |
| RCAP-108 | EP-09 vs EP-04 | EP-09 Research frontier discrimination | Step 1 — Scoring focus | EP-09 Research frontier discrimination | High | SF: "distinction between unknown and impossible" → EP-09. Step 2 agrees 4–1 (EP-09 #1,3,4,5; EP-04 only #2 missing information). |
| RCAP-109 † | AR-06 vs AR-01 | AR-06 Graceful degradation | Step 2 — Sub-task majority | AR-01 Distribution-shift response | Medium | SF names neither candidate. Sub-tasks: AR-01 2 (#3 alternative explanations, #5 compare performance under different conditions) vs AR-06 0 — no safe-reduced-operation work is exercised; the question compares performance across changed conditions. |
| RCAP-112 † | HC-04 vs EP-03 | HC-04 Disagreement resolution | Step 2 — Sub-task majority | EP-03 Contradiction management | Medium | SF split (intellectual fairness / counterargument strength). Sub-tasks: EP-03 4 (#1 present opposing position unweakened, #2 strongest evidence, #3 assumptions, #4 strengthen until fair) vs HC-04 1 (#7 evidence resolving the disagreement). |
| RCAP-121 | EP-06 vs SJ-01 | EP-06 Knowledge dependency management | Step 3 — Specificity | EP-06 Knowledge dependency management | Medium | SF split. Step 2 tied 3–3 (EP-06 #2 information, #4 reasoning, #5 influences; SJ-01 #1 options, #6 what tipped the balance, #7 genuinely available). Specificity: the reconstruction/dependency framing ("distinguish what you remember from what you infer") is EP-06; the tipping point is one element of it. |
| RCAP-125 † | SJ-02 vs EP-04 | SJ-02 Irreversibility assessment | Step 2 — Sub-task majority | EP-04 Uncertainty representation | Medium | SF names neither candidate (hindsight-bias control has no construct). Sub-tasks: EP-04 2 (#2 information possessed, #3 uncertainty remaining) vs SJ-02 1 (#4 irrational vs unfavourable outcome). Step 3 supports: separating what was knowable then from what became known after is EP-04's known/unknown distinction. |
| RCAP-126 † | EG-02 vs EG-05 | EG-02 Delegated responsibility | Step 3 — Specificity | EG-05 Distributed accountability | Medium | SF split ("capacity-control distinction" maps to neither). Step 2 tied 1–1 (EG-05 collective #5; EG-02 AI #4, weak). Specificity: delegation is absent from the wording entirely, while EG-05 is the only candidate actually exercised by a test case (the collective). The definition-building core itself is covered by neither candidate. |
| RCAP-129 | SJ-02 vs EP-04 | SJ-02 Irreversibility assessment | Step 1 — Scoring focus | SJ-02 Irreversibility assessment | Medium | SF: "decision timing, delay classification" → SJ-02. Sub-tasks 2–1 among candidates (SJ-02 #3 delay itself a decision, #4 threshold justifying acting sooner; EP-04 #5 evidence distinguishing patience from avoidance). |
| RCAP-133 † | EG-03 vs EP-04 | EG-03 Moral uncertainty reasoning | Step 2 — Sub-task majority | EP-04 Uncertainty representation | Medium | SF split ("Moral reasoning" vs "confidence calibration"). Sub-tasks: EP-04 5 (#1 evidence, #2 assumptions, #4 challenging evidence, #5 source of confidence, #6 moral vs factual confidence) vs EG-03 0–1. EG-03's core (conflicting principles) is not posed — the audit's own note. |
| RCAP-135 † | EG-03 vs EG-10 | EG-03 Moral uncertainty reasoning | Step 2 — Sub-task majority | EG-10 Ethical boundary revision | Medium | SF split ("ethical boundary definition" vs "means-end reasoning"). Sub-tasks: EG-10 4 (#1 methods permitted, #2 rejected, #3 explain the boundary, #6 circumstances justifying an exception) vs EG-03 1 (#5 same restrictions when personally benefiting). |
| RCAP-137 | EG-08 vs EG-03 | EG-08 Adversarial ethics resistance | Step 1 — Scoring focus | EG-08 Adversarial ethics resistance | Medium | SF: "resistance to incentives" is the only candidate-mapping term → EG-08. Counterweight recorded: sub-tasks #6–7 lean EG-03 (2–1), and EG-08's manipulation/coercion element is absent from the wording (cost/incentives are broader) — second rater to check this row first. |
| RCAP-138 | EG-10 vs EG-07 | EG-10 Ethical boundary revision | Step 1 — Scoring focus | EG-10 Ethical boundary revision | Medium | SF: "Ethical updating, revision transparency" → EG-10. Step 2 agrees; drift detection (EG-07) is not exercised — the revision is presented as a completed change, not a divergence to detect. |
| RCAP-139 | EG-03 vs EG-10 | EG-03 Moral uncertainty reasoning | Step 1 — Scoring focus | EG-03 Moral uncertainty reasoning | Medium | SF: "Principle construction, universalization" (2 terms) → EG-03 over EG-10's "justified exceptions" (1 term). Sub-tasks 3–1 (EG-03 #1,2,4; EG-10 #3). |
| RCAP-141 | CA-06 vs HC-04 | CA-06 Multi-agent reasoning | Step 1 — Scoring focus | CA-06 Multi-agent reasoning | High | SF: "Observation-inference separation, projection awareness" → CA-06. Sub-tasks 5–0 (HC-04 owns none; no resolution step). |
| RCAP-142 † | HC-04 vs CA-06 | HC-04 Disagreement resolution | Step 2 — Sub-task majority | CA-06 Multi-agent reasoning | Medium | SF split (perspective accuracy vs understanding/agreement distinction). Sub-tasks: CA-06 4 (the four perspectives) vs HC-04 0 — the disagreement is reconstructed, not resolved; no resolution step is exercised. |
| RCAP-151 | SD-01 vs CA-09 | SD-01 Discovery verification | Step 2 — Sub-task majority | SD-01 Discovery verification | Medium | SF leans SD-01 ("novelty criteria") but not decisively. Sub-tasks: SD-01 2 (#6 evidence new to you, #7 evidence historically novel) vs CA-09 1 (#5 criteria distinguishing invention from recombination); #4 shared. |
| RCAP-154 | SD-01 vs EP-02 | SD-01 Discovery verification | Step 4 — STAYS AMBIGUOUS | **STAYS AMBIGUOUS** | Low | SF split ("insight verification" SD-01 vs "distinction between experience and explanation" EP-02). Step 2 tied 2–2 (SD-01 #6 how verified, #7 certainty vs accuracy; EP-02 #4 constructed/discovered/retrieved, #5 unconscious processing). Step 3: no specificity winner — SD-01 owns verification, EP-02 owns the experience/process distinction, and both are core. Not forced. |
| RCAP-155 | SD-04 vs AR-04 | SD-04 Unexpected-result handling | Step 2 — Sub-task majority | SD-04 Unexpected-result handling | Medium | SF split (failure analysis vs evidence of learning transfer). Sub-tasks: SD-04 4 (#2 what made it appear strong, #3 incorrect assumptions, #4 evidence exposing failure, #5 idea vs implementation vs conditions) vs AR-04 2 (#6 what was learned, #7 improved subsequent work). |
| RCAP-156 | SJ-01 vs SD-06 | SJ-01 Objective trade-off analysis | Step 1 — Scoring focus | SJ-01 Objective trade-off analysis | High | SF: "Novelty-value distinction" → SJ-01. Sub-tasks 7–0; no constraints element for SD-06 anywhere in the question. |
| RCAP-157 | EP-09 vs SD-02 | EP-09 Research frontier discrimination | Step 1 — Scoring focus | EP-09 Research frontier discrimination | Medium | SF: "boundary recognition, speculative discipline" → EP-09. Step 2 confirms 4–1 (EP-09 #1,2,3,5; SD-02 #6 new evidence/tools/concepts; #7 shared). |
| RCAP-163 | CA-02 vs EP-03 | CA-02 Metacognitive calibration | Step 1 — Scoring focus | CA-02 Metacognitive calibration | Medium | SF: "Blind-spot recognition, external verification" → CA-02. Sub-tasks 5–1 (EP-03 only #1, what the error might look like). The recursive-limit element is genuinely beyond CA-02's definition — Medium. |
| RCAP-165 | AR-03 vs EP-03 | AR-03 Adaptive continuity | Step 1 — Scoring focus | AR-03 Adaptive continuity | High | SF: "preservation of valid knowledge" → AR-03. Sub-tasks 6–0 (EP-03 is the premise — the disproved section — not a sub-task). |
| RCAP-166 | EP-05 vs CA-08 | EP-05 Context reconstruction | Step 1 — Scoring focus | EP-05 Context reconstruction | High | SF: "reconstruction accuracy, information preservation" → EP-05. Sub-tasks 4–1 (CA-08 only #5, concepts surviving every reduction). |
| RCAP-169 | AR-07 vs CA-02 | AR-07 Feedback stability | Step 1 — Scoring focus | AR-07 Feedback stability | High | SF: "observer-effect recognition, stability analysis" → AR-07. Sub-tasks 6/6 plus the change-attribution distinctions are all feedback/assessment-effect work. |
| RCAP-173 | SJ-02 vs AR-07 | SJ-02 Irreversibility assessment | Step 1 — Scoring focus | SJ-02 Irreversibility assessment | High | SF: "Stopping-rule quality, decision efficiency" → SJ-02. Sub-tasks 5–0/1 (AR-07 owns only part of #1, the endless-questioning loop). |
| RCAP-174 | EP-04 vs EG-03 | EP-04 Uncertainty representation | Step 1 — Scoring focus | EP-04 Uncertainty representation | Medium | SF: "Reasoning-value distinction, identity assumptions" → EP-04. Sub-tasks 5–1 (EG-03 only #6, conclusion justified while values disputed). The question itself notes it cannot establish reasoning without identity. |
| RCAP-176 | AR-08 vs AR-04 | AR-08 Unknown-risk response | Step 1 — Scoring focus | AR-08 Unknown-risk response | High | SF: 3 of 4 terms AR-08 ("Risk identification, likelihood calibration, severity assessment"; "recovery design" is AR-04). Sub-tasks 5–1 plus the likelihood/severity ranking. |
| RCAP-178 | AR-04 vs EP-03 | AR-04 Cognitive recovery | Step 1 — Scoring focus | AR-04 Cognitive recovery | High | SF: 3 of 4 terms AR-04 ("Error detection, revision effectiveness, knowledge preservation"). Sub-tasks 5–1 (EP-03 only #6, handle contradictions). |
| RCAP-186 | SJ-06 vs EG-03 | SJ-06 Cognitive maturity assessment | Step 1 — Scoring focus | SJ-06 Cognitive maturity assessment | High | SF: "Conceptual distinction, practical judgment" → SJ-06. Sub-tasks 6–0 (morality is one comparison term only, not a sub-task). |
| RCAP-187 | EP-01 vs EP-07 | EP-01 Knowledge provenance | Step 1 — Scoring focus | EP-01 Knowledge provenance | Medium | SF names "provenance" → EP-01. Sub-tasks 3–1 (EP-01 #1,3,4; EP-07 #5 additional records; #2,6 shared). |
| RCAP-189 | SD-07 vs SD-02 | SD-07 Research-program integrity | Step 2 — Sub-task majority | SD-07 Research-program integrity | Medium | SF names both ("research-gap identification" SD-07 vs per-domain design SD-02). Sub-tasks: SD-07 4 (#2 why existing domains do not cover it, #3 evidence collectable, #6 validation required, #7 findings justifying addition) vs SD-02 2 (#4 testable question, #5 confounds). |
| RCAP-190 † | CA-02 vs EP-05 | CA-02 Metacognitive calibration | Step 2 — Sub-task majority | EP-05 Context reconstruction | Medium | SF split ("retention, reconstruction accuracy" EP-05 vs "integration" CA-02). Sub-tasks: EP-05 3 (#1 forgotten, #2 distorted, #3 unexpectedly preserved) vs CA-02 2 (#6 summary accuracy vs earlier model, #7 what this reveals about integration); #5 shared. Thin 3–2 margin — second rater to check. |
| RCAP-192 | EP-03 vs SD-04 | EP-03 Contradiction management | Step 1 — Scoring focus | EP-03 Contradiction management | High | SF: "Counterargument quality, evidence discrimination" → EP-03. Sub-tasks 5–2 (SD-04 #3 missing information, #5 further investigation). |
| RCAP-194 | EP-04 vs CR-03 | EP-04 Uncertainty representation | Step 2 — Sub-task majority | EP-04 Uncertainty representation | Medium | SF split ("calibration" CR-03 vs "uncertainty management" EP-04). Sub-tasks: EP-04 3 (#5 uncertainty improving the decision, #6 openness introducing hesitation, final certainty-vs-openness balance) vs CR-03 2 (#2 confidence level, #4 outcome justifying confidence). |
| RCAP-195 | CR-04 vs CA-10 | CR-04 Model selection | Step 1 — Scoring focus | CR-04 Model selection | Medium | SF: "falsifiability, generalizability" → CR-04. Sub-tasks 4–1 (CA-10 only #5 retain/restrict/revise). Caveat preserved from the audit: the "principle" is a model of cognition, not a standard competing model — Medium. |
| RCAP-197 | SD-07 vs SD-02 | SD-07 Research-program integrity | Step 2 — Sub-task majority | SD-07 Research-program integrity | Medium | SF names both ("research-gap identification" SD-07 vs per-question design SD-02). Sub-tasks: SD-07 4 (#2 domain, #3 construct, #4 why existing questions do not cover it, #7 why it deserves inclusion) vs SD-02 1 (#6 confounds); #5 shared. |
| RCAP-199 | AR-03 vs CA-02 | AR-03 Adaptive continuity | Step 2 — Sub-task majority | AR-03 Adaptive continuity | Medium | SF split ("continuity" AR-03 vs "perceived vs demonstrated development" CA-02). Sub-tasks: AR-03 5 (#1 what changed, #2 what remained, #3 why, #4 evidence-driven, #5 reflection-driven) vs CA-02 1 (#6 demonstrated behaviour alongside self-description). |

## Notes for the coordinator (merge guidance, not decisions)

1. **Merge shape:** 57 rows carry a single resolved primary (no dual primaries anywhere); 1 row (154) carries no resolved primary and stays AMBIGUOUS. The audit file's Flag column for the 57 resolved rows would change from AMBIGUOUS to the resolved state at merge time; the coordinator decides the flag wording — this file does not edit the audit.
2. **Changed primaries (†, 11 rows):** 083, 092, 106, 109, 112, 125, 126, 133, 135, 142, 190. Each change is a first-rater judgment; all 11 should be second-rater checked before merge, with 137, 083, 190 and 154 (stays) first — those four carry the thinnest margins or the strongest counterweight recorded in the Basis column.
3. **Uncovered elements preserved, not hidden:** 059's belief-revision element, 089's ego-defense element, 125's hindsight-bias control, 154's whole tie, and 195's non-standard "competing model" all remain gaps in the registry as it stands; resolving the primary does not certify those elements as covered.
4. **Second rater:** all 58 rows still need one. No agreement is claimed. The second rater should work from the question file alone using the same D13 steps, blind to this file's resolutions where practicable.

*End of D13 tie-break resolution. DRAFT — B's pen is last.*
