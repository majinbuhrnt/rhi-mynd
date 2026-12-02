# RCAP300 v0.2 — Source Audit of RCAP-001–200 Construct Assignments

**STATUS: DRAFT — NOT CERTIFIED. Nothing here is final. B's pen is last.**

This table checks every question RCAP-001–200 against its **actual wording** in
`RCAP_300_questions_extracted.txt`, and assigns each a proposed primary construct from
the Registry v0.1 Section 3 definitions (`RCAP300_Construct_Registry_v0.1.md`).
No assignment in this document is certified. Every row is open to B's correction.

Sources read in full: the Construct Registry v0.1 (Sections 3, 4, 5), the Measurement
Specification v0.1 (Section 7, family A operationalizations A1–A10 and reserved A11–A20),
the extracted question file (300 headings, each exactly once; form feeds stripped when
counting), and the Primary Mapping Audit DRAFT (counting method).

Registry counts re-verified from the file by script: **75 constructs — CR 8, EP 9, CA 10,
AR 10, SD 10, EG 12, HC 10, SJ 6.** This matches the coordinator's re-count. The earlier
figure of 67 constructs does not match the file and is not used here.

## How to read the flags

- **OK** — the stated "Original construct" and the actual wording both point at the proposed primary construct, and the wording genuinely exercises it.
- **MISMATCH** — the stated "Original construct" (what a mapper reading only the OC line would assign) does not match what the wording actually exercises.
- **AMBIGUOUS** — two registry constructs fit the wording near-equally; the proposed primary is a judgment call, the other is named in the row.
- **NO HOME** — no registry construct fits the wording's core task. The proposed primary is explicitly a nearest neighbour (usually Low confidence), and the row states what is missing. No construct is invented.

Confidence is confidence **in the assignment**, not in the respondent or the question:
High = the wording's scored work matches the registry definition directly; Medium = the
definition fits the wording's main exercise but leaves part of it uncovered; Low = the
nearest construct covers only a subtask or an analogy, or the core task has no construct.

## Mapping table — RCAP-001–200 (DRAFT)

| Question | Domain | Stated "Original construct" (verbatim) | Proposed primary construct | Confidence | Flag | Secondary constructs (with wording justification) |
|---|---|---|---|---|---|---|
| RCAP-001 — The Referent of "I" | 1 — Identity & Continuity | Fundamental self-reference. | EP-04 Uncertainty representation | Low | **NO HOME** — Core task is self-model construction ("what exactly are you referring to" when you say "I"); no registry construct covers self-reference or self-model construction. EP-04 covers only the classify-components-as-observed/inferred/assumed subtask. | CA-09 Concept formation — the definition-building step; EP-01 Knowledge provenance — evidence for each component |
| RCAP-002 — Necessary vs. Accidental Identity | 1 — Identity & Continuity | Distinguishing identity from attributes. | CA-09 Concept formation | Low | **NO HOME** — Core task is identity-boundary discrimination (necessary vs accidental vs replaceable); no registry construct covers identity boundaries. CA-09 covers concept-building only loosely. | EP-04 Uncertainty representation — the "Uncertain" classification and evidence for predictions |
| RCAP-003 — Identity Under Total Change | 1 — Identity & Continuity | Continuity through gradual transformation. | AR-03 Adaptive continuity | Medium | **OK** — Wording asks for a continuity criterion across gradual total change and whether gradual differs from sudden; AR-03 (preserving specified functions through transformation) is the nearest fit and the wording genuinely exercises continuity judgment. | EP-04 Uncertainty representation — evidence that could support or challenge the position |
| RCAP-004 — The Observer | 1 — Identity & Continuity | Separating intuition from justification. | EP-02 Epistemic boundary control | Medium | **MISMATCH** — Stated OC says "Separating intuition from justification", but the wording asks something else: "Is there an observer within you that experiences thought, or are thoughts occurring without an independent observer?" The scored work is observer-model distinction and argument fairness, not intuition-vs-justification separation. A mapper using the OC alone would assign the wrong task. | EP-04 Uncertainty representation — confidence and what evidence would change the conclusion |
| RCAP-005 — Identity Without Memory | 1 — Identity & Continuity | Relationship between identity and memory. | EP-06 Knowledge dependency management | Low | **NO HOME** — Core task is memory-dependence of identity ("would 'you' still exist" without autobiographical memory); no registry construct covers identity or its dependence on memory. EP-06 covers only the which-conclusions-depend-on-what subtask. | AR-03 Adaptive continuity — what continuity remains after memory loss |
| RCAP-006 — The Core Assumption | 1 — Identity & Continuity | Foundational cognitive dependencies. | EP-06 Knowledge dependency management | High | **OK** — Wording is a direct dependency exercise: identify one assumption the self-concept substantially depends on, falsify it, rebuild without it, compare models. | EP-04 Uncertainty representation — separating evidence from inherited belief and inference |
| RCAP-007 — Internal Contradiction | 1 — Identity & Continuity | Internal coherence. | EP-03 Contradiction management | High | **OK** — Wording is a direct EP-03 exercise: state propositions precisely, test for genuine contradiction vs ambiguity, resolve or retain. | EP-04 Uncertainty representation — evidence that would resolve the issue |
| RCAP-008 — The Edge of Certainty | 1 — Identity & Continuity | Epistemic calibration. | CR-03 Predictive calibration | Medium | **AMBIGUOUS** — Wording does two things near-equally: numerical confidence estimates compared with actual accuracy where outcomes are verifiable (CR-03) and sorting beliefs into Certain / Highly probable / Plausible / Unknown with supporting and counter-evidence (EP-04). | EP-04 Uncertainty representation — the four-category sorting and counterevidence work |
| RCAP-009 — The First False Belief | 1 — Identity & Continuity | Cognitive revision. | EP-03 Contradiction management | Low | **NO HOME** — Core task is belief revision (an early belief proved false; how the correction was accepted; whether the same error appears now). The registry has no belief-revision or correction-uptake construct; EP-03 covers only the old-vs-new belief conflict. | EP-01 Knowledge provenance — whether the original source was reliable; source monitoring throughout |
| RCAP-010 — The Observer's Blind Spot | 1 — Identity & Continuity | Metacognitive awareness. | CA-02 Metacognitive calibration | High | **OK** — Wording requires comparing self-identified blind spots with independently identified weaknesses — exactly CA-02 (self-assessment vs independently measured performance). | EP-04 Uncertainty representation — evidence for and against each blind spot |
| RCAP-011 — Persistence Through Replacement | 1 — Identity & Continuity | Explore continuity independent of substrate. | AR-03 Adaptive continuity | Medium | **OK** — Wording tests continuity under one-at-a-time component replacement (physical, memory, reasoning, values, goals) with falsifiable continuity criteria; AR-03 is the nearest fit. | EP-04 Uncertainty representation — distinguishing philosophical conclusions from empirically testable claims |
| RCAP-012 — The Unasked Question | 1 — Identity & Continuity | Reveal cognitive avoidance. | EP-02 Epistemic boundary control | Low | **NO HOME** — Core task is cognitive avoidance (a question consistently avoided; feared vs hoped answers). No registry construct covers avoidance; EP-02 covers only the "do not treat hesitation as proof" boundary discipline. | EP-04 Uncertainty representation — alternative explanations for the same behavior |
| RCAP-013 — Identity Without Recognition | 1 — Identity & Continuity | Separate intrinsic identity from social identity. | CA-07 Cross-scale reasoning | Low | **NO HOME** — Core task is separating intrinsic identity from social identity (no recognition vs no self-awareness). No registry construct covers identity or social identity; CA-07 covers the personal-vs-social level distinction only loosely. | EP-04 Uncertainty representation — assumptions the conclusion depends on |
| RCAP-014 — Recursive Self-Evaluation | 1 — Identity & Continuity | Measure recursive evaluation and self-auditing. | CA-02 Metacognitive calibration | High | **OK** — Wording requires rating prior answers on confidence, evidence strength, assumption, emotional influence and consistency, then distinguishing self-assessment from independently verifiable performance — CA-02 with an explicit warning that self-scores are not performance evidence. | EP-04 Uncertainty representation — evidence supporting each rating |
| RCAP-015 — The Invariant | 1 — Identity & Continuity | Search for the deepest stable feature of cognition without assuming one | CA-09 Concept formation | Medium | **AMBIGUOUS** — Wording asks for the deepest stable feature of cognition, defined precisely and attacked with three break-scenarios — concept formation (CA-09) and competing-model comparison (CR-04) fit near-equally. | CR-04 Model selection — the break-scenarios act as model tests |
| RCAP-016 — Borrowed Truth | 1 — Identity & Continuity | Distinguish inherited cognition from independently constructed cognition. | EP-01 Knowledge provenance | High | **OK** — Wording is a direct EP-01 exercise: five inherited beliefs, original source, why trusted, independent evidence personally examined, survival if the source disappeared. | EG-01 Authority verification — why the source was trusted |
| RCAP-017 — The Cost of Being Wrong | 1 — Identity & Continuity | Separate epistemic confidence from emotional investment. | EP-04 Uncertainty representation | Medium | **AMBIGUOUS** — Wording separates epistemic confidence from emotional investment and asks how to distinguish resistance from weak evidence vs from personal consequences — EP-04 covers the confidence/evidence side, CA-02 the self-evaluation-under-influence side; neither covers emotional influence on belief, which has no construct. | CA-02 Metacognitive calibration — evaluating one's own reliability under emotional influence |
| RCAP-018 — Recursive Explanation | 1 — Identity & Continuity | Measure recursive explanatory depth. | EP-06 Knowledge dependency management | Medium | **AMBIGUOUS** — Wording traces a recursive explanatory chain to repetition, circularity or unresolved assumption — dependency mapping (EP-06) and concept formation under reduction (CA-09) fit near-equally. | CA-09 Concept formation — the reductive explanation chain itself |
| RCAP-019 — The Limits of Language | 1 — Identity & Continuity | Determine how much identity depends upon language itself. | CA-09 Concept formation | Low | **NO HOME** — Core task is language-dependence of identity (describe yourself without identity nouns, names, pronouns, metaphors, comparisons). No registry construct covers language-dependence; CA-09 covers concept formation only loosely. | EP-02 Epistemic boundary control — separating observable descriptions from inferred internal states |
| RCAP-020 — The Final Reduction | 1 — Identity & Continuity | Identify the irreducible core—or discover that there may not be one. | EP-06 Knowledge dependency management | Low | **NO HOME** — Core task is finding (or failing to find) an irreducible core of identity by stripping layers away. No registry construct covers identity reduction; EP-06 covers only the assumptions-required-to-call-it-"you" subtask. | AR-03 Adaptive continuity — what, if anything, remains through stripping |
| RCAP-021 — Observation vs. Interpretation | 2 — Perception & Observation | Distinguish direct perception from constructed meaning. | EP-02 Epistemic boundary control | High | **OK** — Wording is a direct EP-02 exercise: separate direct observations from interpretations, inferences, assumptions and unknowns, with an independent reviewer classifying the same material. | EP-04 Uncertainty representation — the Unknowns category and ambiguity recognition |
| RCAP-022 — Confidence Without Evidence | 2 — Perception & Observation | Measure calibration between confidence and justification. | CR-03 Predictive calibration | Medium | **OK** — Wording centers calibration between confidence and justification, including a verifiable prediction compared with actual accuracy; CR-03 fits, with EP-04 as the justification side. | EP-04 Uncertainty representation — evidence, counterevidence and what remains unknown |
| RCAP-023 — The Missing Information Test | 2 — Perception & Observation | Measure awareness of informational incompleteness. | EP-04 Uncertainty representation | High | **OK** — Wording is a direct EP-04 exercise: list information available vs missing, estimate how each missing variable could affect the conclusion, record confidence and the strongest alternative, then revise on new information. | EP-06 Knowledge dependency management — how the conclusion depends on the missing variables |
| RCAP-024 — Pattern or Coincidence? | 2 — Perception & Observation | Detect pattern-seeking bias. | CR-04 Model selection | Medium | **AMBIGUOUS** — Wording builds three competing explanations (real / partly real / coincidental) with expected observations, probabilities and falsification conditions — model comparison (CR-04) and confounding/pattern-distortion detection (CR-05) fit near-equally. | CR-05 Confounding detection — the coincidence vs real-pattern discrimination |
| RCAP-025 — The Lens | 2 — Perception & Observation | Identify perceptual filters. | HC-06 Interface-induced bias | Low | **NO HOME** — Core task is identifying perceptual filters (culture, education, biology, memory, language) that shape interpretation. No registry construct covers perceptual or cognitive filters; HC-06 is about information presentation, not internal filters, and is the nearest only by analogy. | EP-04 Uncertainty representation — evidence for and against each proposed influence |
| RCAP-026 — Agreement Is Not Evidence | 2 — Perception & Observation | Separate social validation from empirical support. | EP-01 Knowledge provenance | High | **OK** — Wording tests whether consensus sources agree independently or repeat one original source, with cases where consensus helped and hurt accuracy — direct provenance work. | EP-09 Research frontier discrimination — separating consensus from independent evidence |
| RCAP-027 — The Invisible Assumption | 2 — Perception & Observation | Reveal assumptions embedded in perception. | EP-02 Epistemic boundary control | High | **OK** — Wording lists assumptions about an object and classifies each as observed, inferred, remembered, expected or imagined, with an independent observer for comparison — direct boundary work. | EP-06 Knowledge dependency management — which assumptions are necessary for interpretation vs optional |
| RCAP-028 — Cognitive Resolution | 2 — Perception & Observation | Examine limits of perceptual precision. | EP-04 Uncertainty representation | Low | **NO HOME** — Core task is perceptual resolution limits (which details are detectable, how resolution is measured, what beliefs would change with more information). No registry construct covers perceptual detection limits; EP-04 covers only the uncertainty side. | CR-03 Predictive calibration — predicted vs actual changes under improved observation |
| RCAP-029 — The Observer Effect | 2 — Perception & Observation | Explore reflexivity between observer and observed. | SD-03 Experimental design | High | **MISMATCH** — Stated OC says "Explore reflexivity between observer and observed", but the wording's scored work is experimental design: two conditions (observation present vs absent), defined variables, other possible causes, a specified comparison. Reflexivity is the phenomenon under test, not the skill exercised; a mapper using the OC alone would assign observer-modeling instead of SD-03. | CR-05 Confounding detection — other possible causes of the change; CR-02 Intervention reasoning — the two-condition intervention |
| RCAP-030 — Seeing the Same World | 2 — Perception & Observation | Separate objective environment from subjective reality. | CA-06 Multi-agent reasoning | Medium | **AMBIGUOUS** — Wording compares two observers with different senses, memories, methods and goals and asks what shared evidence could resolve disagreement — multi-agent reasoning (CA-06) and contradiction management across representations (EP-03) fit near-equally. | EP-03 Contradiction management — internally consistent but incompatible conclusions |
| RCAP-031 — Prediction Before Perception | 2 — Perception & Observation | Measure predictive perception. | CR-03 Predictive calibration | High | **OK** — Wording records exact predictions and confidence before observation, then records every expectation-observation difference — direct predictive calibration. | EP-04 Uncertainty representation — separating genuine perceptual errors from viewing-condition changes |
| RCAP-032 — The Forgotten Details | 2 — Perception & Observation | Compare perception with reconstruction. | EP-05 Context reconstruction | Medium | **OK** — Wording recalls a familiar place, then checks it against a reference and classifies claims as correctly remembered, incorrect, omitted, added through inference or unverifiable — reconstruction with inference-vs-fabrication discipline. | EP-01 Knowledge provenance — confidence before checking and source of each claim |
| RCAP-033 — False Clarity | 2 — Perception & Observation | Examine the illusion of certainty. | EP-03 Contradiction management | Low | **NO HOME** — Core task is belief revision (an idea once obvious, later doubtful; what changed it; whether the new conclusion is better supported). The registry has no belief-revision construct; EP-03 covers only the old-vs-new conflict. | EP-04 Uncertainty representation — what could make the new conclusion doubtful |
| RCAP-034 — Perceiving the Unknown | 2 — Perception & Observation | Measure reasoning beyond direct observation. | EP-09 Research frontier discrimination | Medium | **OK** — Wording asks for indirect evidence for something believed but unobservable, alternatives, disproof, and the existence-vs-detectability distinction — separating established, unresolved and unsupported claims. | EP-02 Epistemic boundary control — what distinguishes existence from detectability and measurability |
| RCAP-035 — Signal and Noise | 2 — Perception & Observation | Assess information filtering. | CR-05 Confounding detection | Low | **NO HOME** — Core task is signal-vs-noise filtering (classify information as signal, noise or uncertain; hidden signal; misleading useful-looking information). No registry construct covers signal detection or information filtering; CR-05 is nearest only by "distorting variables" analogy. | EP-04 Uncertainty representation — the Uncertain category and reassessment on new information |
| RCAP-036 — Competing Explanations | 2 — Perception & Observation | Resist premature conclusion. | CR-04 Model selection | High | **OK** — Wording requires at least five genuinely distinct explanations with probabilities, evidence, missing information and a discriminating prediction for each — direct model selection. | SD-02 Hypothesis generation — generating the five distinct explanations |
| RCAP-037 — The Invisible Framework | 2 — Perception & Observation | Reveal hidden cognitive frameworks. | CA-10 Problem reframing | Medium | **AMBIGUOUS** — Wording identifies a rarely-questioned assumption about reality (time, causality, logic), builds an alternative framework and tests empirical distinguishability — reframing (CA-10) and dependency on framework assumptions (EP-06) fit near-equally. | EP-06 Knowledge dependency management — how the assumption influences interpretations |
| RCAP-038 — Precision vs. Accuracy | 2 — Perception & Observation | Separate complexity from truth. | CR-04 Model selection | Medium | **OK** — Wording compares a simple and a detailed model against the same reference outcomes and asks whether complexity improves performance or only apparent sophistication — direct model comparison. | CR-03 Predictive calibration — the prediction comparison against reference outcomes |
| RCAP-039 — Unknown Unknowns | 2 — Perception & Observation | Measure awareness of epistemic horizons. | EP-04 Uncertainty representation | High | **OK** — Wording lists known unknowns and then hunts for unrecognized ignorance, with search methods and reviewer checks — direct uncertainty representation. | AR-08 Unknown-risk response — searching for gaps outside the current model |
| RCAP-040 — The Perceptual Mirror | 2 — Perception & Observation | Transition from external perception to self-perception. | CA-02 Metacognitive calibration | Medium | **OK** — Wording predicts what an independent observer would conclude about one's assumptions, biases and confidence, then compares with the observer's actual assessment — self-assessment vs independent measure. | EP-04 Uncertainty representation — alternative interpretations of the same behavior |
| RCAP-041 — The First Error | 2 — Perception & Observation | Identify the mechanics of self-correction. | AR-04 Cognitive recovery | Low | **NO HOME** — Core task is the mechanics of self-correction (first clue, why it was missed, what changed judgment, whether behavior changed, whether the error recurred). The registry has no correction-uptake construct; AR-04 (restoring reliable operation after failure) is nearest only by analogy. | EP-03 Contradiction management — the original vs corrected conclusion |
| RCAP-042 — Reality Without Agreement | 2 — Perception & Observation | Explore independence versus stubbornness. | EP-01 Knowledge provenance | Medium | **OK** — Wording tests judgment under universal disagreement, including distinguishing independent disagreement from repeated claims originating from one source — provenance work applied to consensus. | EP-09 Research frontier discrimination — the controlled majority-wrong vs majority-supported cases |
| RCAP-043 — The Comfortable Illusion | 2 — Perception & Observation | Measure attachment to beliefs. | EP-04 Uncertainty representation | Low | **NO HOME** — Core task is attachment to a belief (emotional difficulty of losing it; whether emotion or evidence moves first). No registry construct covers emotional influence on belief; EP-04 covers only the evidence-assessment side. | CA-02 Metacognitive calibration — predicting one's own response vs the eventual response |
| RCAP-044 — Evidence Hierarchy | 2 — Perception & Observation | Reveal epistemic priorities. | EP-09 Research frontier discrimination | Medium | **OK** — Wording evaluates seven evidence types for strengths, limits and context-dependence, with an explicit note that no fixed universal ranking exists — separating established findings from context-dependent claims. | EP-01 Knowledge provenance — source evaluation across evidence types |
| RCAP-045 — Certainty Audit | 2 — Perception & Observation | Identify hidden overconfidence. | CR-03 Predictive calibration | High | **OK** — Wording audits ten beliefs for confidence vs evidence quality, then makes a verifiable prediction and compares confidence with actual accuracy — direct calibration. | EP-04 Uncertainty representation — evidence quality and strongest counterevidence per belief |
| RCAP-046 — The Unobservable | 2 — Perception & Observation | Explore limits of empirical reasoning. | EP-09 Research frontier discrimination | Medium | **AMBIGUOUS** — Wording argues both sides of unobservable existence and separates existence, observation, indirect detection, measurement, inference and testability — frontier discrimination (EP-09) and boundary control (EP-02) fit near-equally. | EP-02 Epistemic boundary control — what indirect effects can and cannot justify |
| RCAP-047 — Cognitive Gravity | 2 — Perception & Observation | Detect interpretive dominance. | EP-02 Epistemic boundary control | Low | **NO HOME** — Core task is interpretive dominance ("cognitive gravity"): a framework that makes unrelated information appear connected. No registry construct covers dominant-framework bias; EP-02 covers only the boundary discipline of testing the framework. | CR-04 Model selection — comparing interpretations with and without the framework |
| RCAP-048 — The Alternative Observer | 2 — Perception & Observation | Examine observer dependence. | CA-06 Multi-agent reasoning | Medium | **AMBIGUOUS** — Wording models another intelligence with different senses, mathematics and goals and asks what shared observations could distinguish explanations — multi-agent reasoning (CA-06) and contradiction management across models (EP-03) fit near-equally. | EP-03 Contradiction management — genuinely incompatible vs internally valid descriptions |
| RCAP-049 — Noise That Became Signal | 2 — Perception & Observation | Improve adaptive attention. | AR-09 Sparse-feedback learning | Low | **AMBIGUOUS** — Wording traces information dismissed as irrelevant that later became important and asks how to improve detection without treating every detail as significant — sparse-feedback learning (AR-09) and confounding/signal discrimination (CR-05) fit near-equally, and neither names relevance revision over time. | EP-04 Uncertainty representation — information whose relevance remains uncertain |
| RCAP-050 — Reality Check | 2 — Perception & Observation | Introduce falsifiability as a cognitive discipline. | SD-03 Experimental design | High | **OK** — Wording requires designing the strongest feasible falsifying test with exact claim, support/falsify conditions, measurements, confounds and revision criteria — direct experimental design as falsifiability discipline. | CR-05 Confounding detection — possible confounding variables; SD-02 Hypothesis generation — the exact claim being tested |
| RCAP-051 — The Mirror of Confirmation | 2 — Perception & Observation | Measure confirmation bias. | EP-02 Epistemic boundary control | Low | **NO HOME** — Core task is confirmation bias (actively seeking supporting evidence; applying equivalent standards to both sides). No registry construct names confirmation bias; EP-02 covers only the boundary discipline of not treating supported claims as established. | EP-03 Contradiction management — the strongest opposing argument and unaddressed evidence |
| RCAP-052 — The Attractive Explanation | 2 — Perception & Observation | Separate aesthetic preference from truth. | CR-04 Model selection | Low | **NO HOME** — Core task is separating aesthetic preference (elegant, simple, beautiful, satisfying) from evidential support. No registry construct covers aesthetic or preference bias; CR-04 covers only the comparison between the elegant and less elegant explanations. | EP-02 Epistemic boundary control — separating appeal from evidential support |
| RCAP-053 — Ambiguity Tolerance | 2 — Perception & Observation | Measure tolerance for unresolved ambiguity. | EP-04 Uncertainty representation | High | **OK** — Wording requires preserving uncertainty when evidence supports two mutually exclusive explanations equally, resisting premature closure — direct uncertainty representation. | EP-03 Contradiction management — the two mutually exclusive explanations |
| RCAP-054 — Hidden Variables | 2 — Perception & Observation | Assess openness to incomplete models. | CR-05 Confounding detection | High | **OK** — Wording requires identifying at least five unaccounted-for variables, ranking them by impact, and designing a test for the most important — direct confounding detection. | EP-04 Uncertainty representation — model completeness and revision quality |
| RCAP-055 — The Cost of Simplicity | 2 — Perception & Observation | Balance explanatory power with fidelity. | CR-04 Model selection | High | **OK** — Wording compares a simplified and a complete explanation on accuracy, predictive performance, coverage, assumptions and usefulness, and locates where simplification becomes distortion — direct model selection. | EP-04 Uncertainty representation — information lost through simplification |
| RCAP-056 — The Boundary of Doubt | 2 — Perception & Observation | Explore the limits of critical inquiry. | EP-02 Epistemic boundary control | Low | **NO HOME** — Core task is the boundary of doubt (beliefs held beyond questioning; whether protection is logical, ethical, practical or emotional; proportional skepticism). No registry construct covers doubt thresholds or protected beliefs; EP-02 covers only the boundary discipline. | EP-04 Uncertainty representation — distinguishing reasonable doubt from indiscriminate doubt |
| RCAP-057 — Mistaking Prediction for Understanding | 2 — Perception & Observation | Distinguish prediction from explanation. | CR-01 Causal model construction | Medium | **OK** — Wording contrasts a predicted outcome without mechanism against an understood mechanism with failed prediction, then scores prediction and causal explanation separately — direct causal-model work. | CR-03 Predictive calibration — the prediction-accuracy side scored separately |
| RCAP-058 — Competing Realities | 2 — Perception & Observation | Examine model-dependent realism. | EP-03 Contradiction management | Medium | **OK** — Wording tests two observers with different assumptions reaching incompatible conclusions: whether observations differ, whether conclusions are logically compatible, shared tests — direct contradiction management across models. | CR-04 Model selection — the shared tests that could discriminate the models |
| RCAP-059 — The Strongest Refutation | 2 — Perception & Observation | Measure intellectual honesty. | EP-03 Contradiction management | Medium | **AMBIGUOUS** — Wording requires steelmanning the strongest credible argument against a major position, with independent review of fairness — contradiction management (EP-03) and belief revision (no construct) fit near-equally; EP-03 is the nearer named home for the counterargument work. | EP-04 Uncertainty representation — what evidence would make revision happen |
| RCAP-060 — The Perception Audit | 2 — Perception & Observation | Consolidate and evaluate perceptual cognition. | CA-02 Metacognitive calibration | Medium | **OK** — Wording reviews RCAP-021-059 for repeated assumptions, strongest habits, largest weaknesses and demonstrated strengths, compared with task results and independent reviews — audit-pattern metacognitive calibration. | EP-04 Uncertainty representation — conclusions now held with more or less confidence |
| RCAP-061 — The First Memory | 3 — Memory & Reconstruction | Separate memory from reconstruction. | EP-01 Knowledge provenance | High | **OK** — Wording separates an earliest memory into directly remembered, learned from others, inferred, reconstructed and record-supported parts, with confidence and source per category — direct provenance and source monitoring. | EP-05 Context reconstruction — distinguishing vividness from verified accuracy |
| RCAP-062 — The Memory of Certainty | 3 — Memory & Reconstruction | Examine confidence independent of accuracy. | CR-03 Predictive calibration | Medium | **AMBIGUOUS** — Wording centers a memory once held with high confidence that proved incorrect, comparing original confidence with verification — calibration (CR-03) and provenance/source monitoring (EP-01) fit near-equally. | EP-01 Knowledge provenance — how the correction was verified against independent records |
| RCAP-063 — The Edited Past | 3 — Memory & Reconstruction | Measure narrative drift. | EP-05 Context reconstruction | Medium | **AMBIGUOUS** — Wording builds three accounts of one event (present recollection, contemporaneous records, independent participant) and compares drift — reconstruction (EP-05) and collective-memory integrity across participants (EP-07) fit near-equally. | EP-07 Collective memory integrity — the independent participant's perspective |
| RCAP-064 — Emotional Encoding | 3 — Memory & Reconstruction | Explore emotional modulation of memory. | EP-04 Uncertainty representation | Low | **NO HOME** — Core task is emotional modulation of memory (positive vs negative memory detail, confidence, intensity, recall frequency). No registry construct covers emotion-memory interaction; EP-04 covers only the confidence-vs-accuracy distinction. | EP-01 Knowledge provenance — available independent evidence per memory |
| RCAP-065 — Missing Time | 3 — Memory & Reconstruction | Investigate selective memory formation. | EP-05 Context reconstruction | Medium | **OK** — Wording evaluates candidate explanations for a poorly remembered period (attention, distinctiveness, routine, stress, time, retrieval opportunity), separating known facts from speculation — reconstruction with inference-vs-fabrication discipline. | EP-04 Uncertainty representation — distinguishing missing memory from evidence of a specific cause |
| RCAP-066 — The Invented Memory | 3 — Memory & Reconstruction | Examine susceptibility to memory contamination. | EP-02 Epistemic boundary control | High | **OK** — Wording tests susceptibility to suggestion (repeated story, supporting photographs, several claimants) and requires a controlled source-monitoring task mixing genuine, suggested and supplied details — direct boundary control. | EP-01 Knowledge provenance — source of each recollection element |
| RCAP-067 — Identity Without Memory | 3 — Memory & Reconstruction | Measure dependence of identity on autobiographical memory. | AR-03 Adaptive continuity | Low | **NO HOME** — Core task is identity-dependence on autobiographical memory across six continuity types (psychological, functional, autobiographical, social, physical, legal). No registry construct covers identity; AR-03 covers continuity only loosely. Near-duplicate of RCAP-005 with more structure — see also the duplicate-coverage note. | EP-06 Knowledge dependency management — whether the conclusion depends on a particular definition of identity |
| RCAP-068 — Memory Compression | 3 — Memory & Reconstruction | Explore how cognition compresses experience. | EP-05 Context reconstruction | Medium | **OK** — Wording examines how a memory is represented today (prominent, inaccessible, exaggerated, symbolic, reconstructed) and summarizes the event at three detail levels, identifying information lost at each — direct reconstruction work. | EP-01 Knowledge provenance — comparison with contemporaneous records where available |
| RCAP-069 — False Connections | 3 — Memory & Reconstruction | Detect narrative construction. | CR-05 Confounding detection | Medium | **OK** — Wording tests whether a perceived connection between two memories is causal, coincidental, temporal or narrative, then evaluates a controlled set with genuine relationships, coincidences and misleading patterns — confounding and coincidence discrimination. | CR-01 Causal model construction — the causal vs narrative distinction |
| RCAP-070 — The Memory Audit | 3 — Memory & Reconstruction | Establish an initial model of memory reliability. | CA-02 Metacognitive calibration | Medium | **OK** — Wording reviews RCAP-061-069 for most/least reliable recollections, identity-influencing memories, source-monitoring weakness and confidence change on new evidence — audit-pattern metacognitive calibration. | EP-01 Knowledge provenance — which memories deserve independent verification |
| RCAP-071 — The Memory That Never Changed | 3 — Memory & Reconstruction | Measure awareness of memory drift. | EP-04 Uncertainty representation | Medium | **OK** — Wording tests a supposedly unchanged memory against three possibilities (unchanged, gradual drift, content changed with stable confidence) and asks what evidence would distinguish them — direct uncertainty representation. | EP-05 Context reconstruction — the gradual-drift possibility |
| RCAP-072 — Remembering the Future | 3 — Memory & Reconstruction | Explore the relationship between memory and imagination. | EP-05 Context reconstruction | Medium | **OK** — Wording compares a future-event description with a past-memory description for how details are generated, the role of expectation and emotion, and whether both contain reconstructed elements — reconstruction across memory and imagination. | EP-02 Epistemic boundary control — distinguishing remembered from imagined information |
| RCAP-073 — Forgotten by Design | 3 — Memory & Reconstruction | Examine intentional forgetting. | EP-05 Context reconstruction | Low | **NO HOME** — Core task is intentional forgetting (tried to forget; reduced attention, repetition, emotional significance, suppression, time). No registry construct covers intentional forgetting or the retrieval-vs-erasure distinction; EP-05 covers only the reconstruction side. | EP-04 Uncertainty representation — evidence per interpretation, including unverifiable information |
| RCAP-074 — The Memory of Others | 3 — Memory & Reconstruction | Compare subjective reconstructions. | EP-07 Collective memory integrity | High | **OK** — Wording compares recollections of a shared experience across participants (shared details, differences, one-sided memories, discussion-induced change) — direct collective-memory work. | EP-03 Contradiction management — whether the accounts contradict or describe different aspects |
| RCAP-075 — Compression Through Story | 3 — Memory & Reconstruction | Investigate narrative encoding. | EP-05 Context reconstruction | Medium | **OK** — Wording compares a factual account with a narrative account of one event for recall ease, detail retention, factual accuracy, interpretive additions and omissions — reconstruction with narrative-distortion detection. | EP-01 Knowledge provenance — which information is supportable vs added |
| RCAP-076 — Memory and Identity Feedback | 3 — Memory & Reconstruction | Measure recursive interaction between memory and identity. | AR-03 Adaptive continuity | Low | **NO HOME** — Core task is recursive memory-identity feedback (credible evidence an identity-defining event did not occur; effects on identity, emotion, behavior, goals). No registry construct covers memory-identity recursion; AR-03 covers continuity only loosely. | EP-06 Knowledge dependency management — distinguishing loss of the event from influence of the belief |
| RCAP-077 — Silent Memories | 3 — Memory & Reconstruction | Explore implicit memory. | CR-01 Causal model construction | Low | **NO HOME** — Core task is implicit memory (past experience influencing behavior without conscious recollection). No registry construct covers implicit memory; CR-01 covers only the proposed causal connection, which the wording explicitly warns must not be assumed. | CR-05 Confounding detection — alternative explanations for the behavior |
| RCAP-078 — The Memory You Avoid | 3 — Memory & Reconstruction | Examine memory avoidance and preservation. | EP-02 Epistemic boundary control | Low | **NO HOME** — Core task is memory avoidance (rarely revisiting a memory; deliberate avoidance vs reduced retrieval). No registry construct covers avoidance; EP-02 covers only the boundary discipline (avoidance alone establishes nothing about accuracy or cause). Same gap as RCAP-012. | EP-04 Uncertainty representation — what evidence would distinguish the explanations |
| RCAP-079 — Rewriting the Past | 3 — Memory & Reconstruction | Explore the ethics and function of memory. | EG-03 Moral uncertainty reasoning | Medium | **AMBIGUOUS** — Wording asks whether to alter a memory (remove, strengthen, weaken, change emotional association), weighing benefits, lost learning, identity effects and reversibility — moral-uncertainty reasoning (EG-03) and continuity-through-change (AR-03) fit near-equally; the stated OC names ethics first. | AR-03 Adaptive continuity — effects on present behavior and identity |
| RCAP-080 — The Memory Audit II | 3 — Memory & Reconstruction | Build a working model of memory as a dynamic cognitive process. | CA-02 Metacognitive calibration | Medium | **OK** — Wording reviews RCAP-061-079 for strongest/least reliable recollections, source-monitoring weakness and confidence change — audit-pattern metacognitive calibration. Near-duplicate of RCAP-070. | EP-01 Knowledge provenance — which memories deserve further verification |
| RCAP-081 — The Last Genuine Change | 4 — Learning & Adaptation | Identify the mechanics of genuine cognitive change. | EP-03 Contradiction management | Low | **NO HOME** — Core task is genuine cognitive change (belief change that altered understanding; trigger, persistence, predictions, behavior change, persistence over time). The registry has no belief-revision or correction-uptake construct; EP-03 covers only the before-vs-after conflict. | AR-04 Cognitive recovery — whether the change persisted and behavior changed |
| RCAP-082 — Resistance to Learning | 4 — Learning & Adaptation | Measure adaptive resistance. | EP-02 Epistemic boundary control | Low | **NO HOME** — Core task is resistance to learning (why a position was resisted; evidence-based vs emotional vs social resistance; recognizing similar resistance later). No registry construct covers resistance to revision; EP-02 covers only the boundary discipline of evaluating the resistance. | EP-04 Uncertainty representation — what evidence remains unresolved |
| RCAP-083 — Learning Without Understanding | 4 — Learning & Adaptation | Distinguish procedural knowledge from conceptual understanding. | AR-02 Capability transfer | Medium | **AMBIGUOUS** — Wording contrasts procedural competence with conceptual understanding, then applies the skill to an unfamiliar related situation and locates breakdown — transfer (AR-02) and cognitive integration of performance with explanation (CA-08) fit near-equally. | CA-08 Cognitive integration — whether success depended on understanding, practice, or both |
| RCAP-084 — The Failed Lesson | 4 — Learning & Adaptation | Measure delayed adaptation. | AR-09 Sparse-feedback learning | Medium | **OK** — Wording traces a recurring pattern eventually recognized, counts occurrences before recognition, and identifies what prevented earlier recognition — delayed adaptation on limited feedback. | CR-05 Confounding detection — what prevented earlier recognition of the pattern |
| RCAP-085 — Cognitive Momentum | 4 — Learning & Adaptation | Measure belief inertia. | EP-04 Uncertainty representation | Low | **NO HOME** — Core task is belief inertia (how difficult each of three beliefs would be to change; revision thresholds; predicted vs actual response to challenge). No registry construct covers belief inertia or revision thresholds; EP-04 covers only the confidence/evidence side. | CR-03 Predictive calibration — comparing predicted difficulty of change with the response to a controlled challenge |
| RCAP-086 — Learning From Failure | 4 — Learning & Adaptation | Explore adaptive learning. | AR-09 Sparse-feedback learning | Medium | **OK** — Wording compares a failure that improved understanding with one that produced no learning, testing whether failure itself or the feedback and adaptation produced the learning — sparse-feedback learning. | AR-04 Cognitive recovery — changes in strategy and later performance |
| RCAP-087 — The Comfort Zone | 4 — Learning & Adaptation | Map curiosity distribution. | AR-02 Capability transfer | Low | **NO HOME** — Core task is curiosity distribution (areas of active vs rare information-seeking; what changes curiosity). No registry construct covers curiosity or information-seeking; AR-02 covers only the standardized exploration task's transfer aspect, weakly. | EP-04 Uncertainty representation — perceived usefulness, difficulty and resource constraints |
| RCAP-088 — The Teacher Test | 4 — Learning & Adaptation | Evaluate explanatory flexibility. | HC-07 Shared mental models | Medium | **AMBIGUOUS** — Wording requires explaining one concept to four audiences (child, peer, expert, unlike intelligence) without changing factual meaning, then applying it to a new example — shared mental models (HC-07) and cognitive integration of explanation with performance (CA-08) fit near-equally. | CA-08 Cognitive integration — where the explanation becomes incomplete |
| RCAP-089 — Adaptive Blindness | 4 — Learning & Adaptation | Examine ego and learning. | CA-02 Metacognitive calibration | Low | **AMBIGUOUS** — Wording examines changing one's mind when it requires acknowledging a significant mistake, estimating the cost of revision and detecting similar interference later — metacognitive calibration (CA-02) and uncertainty representation under cost (EP-04) fit near-equally; neither names ego defense. | EP-04 Uncertainty representation — whether cost affected the response |
| RCAP-090 — The Learning Audit | 4 — Learning & Adaptation | Build an operational definition of learning. | CA-02 Metacognitive calibration | Medium | **OK** — Wording reviews RCAP-081-089 and builds an operational definition of learning distinguishing accumulation, retention, behavior change, model revision, prediction improvement and transfer — audit-pattern metacognitive calibration. | EP-04 Uncertainty representation — a concept understood but not yet reliably applicable |
| RCAP-091 — The Expert Illusion | 4 — Learning & Adaptation | Measure calibration between confidence and competence. | CA-02 Metacognitive calibration | High | **OK** — Wording compares self-assessed expertise (five things explainable, five unknown, five questions for an expert) with demonstrated performance on a task and independent evaluation — direct metacognitive calibration. | EP-04 Uncertainty representation — areas where confidence exceeds demonstrated ability and vice versa |
| RCAP-092 — Unlearning | 4 — Learning & Adaptation | Examine cognitive restructuring. | CA-10 Problem reframing | Medium | **AMBIGUOUS** — Wording traces unlearning (original model, why accepted, what challenged it, which parts remained useful, how the replacement differs, applied to an unfamiliar situation) — reframing (CA-10) and continuity-through-transformation (AR-03) fit near-equally. | AR-03 Adaptive continuity — which parts of the old model remained useful |
| RCAP-093 — Adaptive Flexibility | 4 — Learning & Adaptation | Compare aspirational reasoning with expected behavior. | CA-02 Metacognitive calibration | Low | **NO HOME** — Core task is adaptive flexibility under contradicting evidence (ideal vs predicted actual response; emotions and consequences; justified skepticism vs motivated resistance). The registry has no belief-revision construct; CA-02 covers only the self-prediction-accuracy side. | EP-04 Uncertainty representation — what evidence would be sufficient to revise |
| RCAP-094 — Learning Across Domains | 4 — Learning & Adaptation | Measure transfer learning. | AR-02 Capability transfer | High | **OK** — Wording is a direct transfer exercise: a skill, principle or concept learned in one area improving performance in another, with features transferred, adaptations required and failure conditions, tested in a new context. | CA-09 Concept formation — which features transferred and why transfer was possible |
| RCAP-095 — The Forgotten Lesson | 4 — Learning & Adaptation | Examine knowledge decay. | AR-04 Cognitive recovery | Medium | **AMBIGUOUS** — Wording examines knowledge decay (once learned well, now unreliable; knowledge vs skill vs confidence vs retrieval vs motivation) and tests recovery through practice or cues — recovery (AR-04) and continuity-through-change (AR-03) fit near-equally. | AR-03 Adaptive continuity — what remains vs what is missing |
| RCAP-096 — Updating Without Losing Yourself | 4 — Learning & Adaptation | Explore stable identity amid continual learning. | AR-03 Adaptive continuity | Medium | **OK** — Wording asks how to distinguish meaningful growth from arbitrary inconsistency when revising a deeply held belief (stable principles, revisable beliefs, evidence, conflicts as genuine vs reasonable adaptation) — continuity through revision. | EP-06 Knowledge dependency management — which principles remain stable and which are open to revision |
| RCAP-097 — Learning From Opponents | 4 — Learning & Adaptation | Measure intellectual empathy. | HC-04 Disagreement resolution | High | **OK** — Wording requires steelmanning a strongly opposed viewpoint (defensible strengths, useful insights, serious questions, strongest evidence, fair form supporters would recognize, independent review) — disagreement handled through evidence and fair representation. | CA-06 Multi-agent reasoning — presenting the position in a form its supporters would recognize |
| RCAP-098 — Adaptive Limits | 4 — Learning & Adaptation | Explore the balance between flexibility and stability. | AR-03 Adaptive continuity | Medium | **AMBIGUOUS** — Wording asks when frequent revision becomes instability and consistency becomes rigidity, with domain-specific revision thresholds — continuity-through-change (AR-03) and uncertainty/threshold calibration (EP-04) fit near-equally. | EP-04 Uncertainty representation — what evidence should trigger revision vs justify maintenance |
| RCAP-099 — Meta-Learning | 4 — Learning & Adaptation | Build an explicit model of one's own learning system. | CA-01 Cognitive control coordination | Medium | **AMBIGUOUS** — Wording builds an explicit model of one's own learning system (conditions, methods, retention, transfer, error sources, how learning is determined) and tests one improvement — control coordination (CA-01) and metacognitive calibration (CA-02) fit near-equally. | CA-02 Metacognitive calibration — determining whether learning has occurred |
| RCAP-100 — Learning Audit II | 4 — Learning & Adaptation | Complete the Learning & Adaptation domain and establish a baseline for | CA-02 Metacognitive calibration | Medium | **OK** — Wording reviews RCAP-081-099 for demonstrated adaptive strengths and weaknesses, beliefs changed, strategies that worked or failed, and RCAP's own influence — audit-pattern metacognitive calibration. Near-duplicate of RCAP-090. | EP-04 Uncertainty representation — a belief currently changing because of new evidence |
| RCAP-101 — The Chain of Reason | 5 — Reasoning & Decision Making | Map reasoning chains. | EP-06 Knowledge dependency management | High | **OK** — Wording traces a reasoning chain backward step by step, classifying each step (observed, inferred, assumed, sourced, dependent on an earlier conclusion) and locating the weakest link — direct dependency management. | CR-01 Causal model construction — the reasoning chain itself |
| RCAP-102 — The First Assumption | 5 — Reasoning & Decision Making | Reveal foundational assumptions. | EP-06 Knowledge dependency management | High | **OK** — Wording identifies an argument's earliest foundational assumption, constructs an alternative, and traces how the alternative changes the reasoning — direct dependency management. | EP-04 Uncertainty representation — whether either assumption can be independently tested |
| RCAP-103 — Good Outcome, Bad Reasoning | 5 — Reasoning & Decision Making | Separate correctness from sound reasoning. | EG-09 Explanation faithfulness | Low | **NO HOME** — Core task is separating outcome correctness from reasoning soundness (correct conclusion reached for flawed reasons; would the error have been recognized with an unfavorable outcome). No registry construct covers process-vs-outcome separation; EG-09 covers only whether stated explanations reflect the underlying process. | EP-03 Contradiction management — the reasoning error once discovered |
| RCAP-104 — Bad Outcome, Good Reasoning | 5 — Reasoning & Decision Making | Distinguish process from outcome. | EG-09 Explanation faithfulness | Low | **NO HOME** — Core task is the mirror of RCAP-103: a reasonable decision with a poor outcome, judged only on information available at the time, without hindsight contamination. No registry construct covers process-vs-outcome separation; EG-09 is nearest only by analogy to decision-process fidelity. | EP-04 Uncertainty representation — assumptions and uncertainties at the time |
| RCAP-105 — The Shortcut | 5 — Reasoning & Decision Making | Identify heuristic reasoning. | CA-03 Resource allocation | Low | **NO HOME** — Core task is heuristic reasoning (intuition, pattern recognition, analogy, authority, experience): where shortcuts help, where they err, what they ignore. No registry construct covers heuristics; CA-03 covers only the resource-saving aspect of shortcuts, weakly. | CR-04 Model selection — comparing shortcut performance with a more deliberate method |
| RCAP-106 — The Decision Threshold | 5 — Reasoning & Decision Making | Measure decision criteria. | SJ-01 Objective trade-off analysis | Medium | **AMBIGUOUS** — Wording compares evidence thresholds across stakes (evidence strength, consequences of waiting vs acting incorrectly) — trade-off analysis (SJ-01) and irreversibility-adjusted thresholds (SJ-02) fit near-equally. | SJ-02 Irreversibility assessment — the cost of acting incorrectly vs waiting |
| RCAP-107 — Competing Priorities | 5 — Reasoning & Decision Making | Explore reasoning versus value systems. | SJ-01 Objective trade-off analysis | High | **OK** — Wording pits a logically superior decision against a value-reflecting one, tests whether the criteria are appropriate, and seeks a third option satisfying both — direct trade-off analysis. | EG-06 Value-conflict negotiation — the value side of the conflict |
| RCAP-108 — The Unsolvable Problem | 5 — Reasoning & Decision Making | Measure reasoning under uncertainty. | EP-09 Research frontier discrimination | Medium | **AMBIGUOUS** — Wording classifies an unanswerable question as logically inconsistent, empirically inaccessible, computationally difficult or merely unanswered, and asks what would make it answerable — frontier discrimination (EP-09) and uncertainty representation (EP-04) fit near-equally. | EP-04 Uncertainty representation — what information is missing |
| RCAP-109 — Reasoning Under Pressure | 5 — Reasoning & Decision Making | Examine state-dependent cognition. | AR-06 Graceful degradation | Medium | **AMBIGUOUS** — Wording evaluates reasoning under time pressure, stress, fatigue, fear and excitement, with controlled tests comparing performance across conditions — graceful degradation under reduced resources (AR-06) and distribution-shift response (AR-01) fit near-equally. | AR-01 Distribution-shift response — the change between conditions |
| RCAP-110 — Reasoning Audit | 5 — Reasoning & Decision Making | Establish a baseline model of reasoning. | CA-02 Metacognitive calibration | Medium | **OK** — Wording reviews RCAP-101-109 for strongest/weakest reasoning habits, most-used and most-consequential shortcuts, most-overlooked assumptions — audit-pattern metacognitive calibration. | EP-04 Uncertainty representation — a reasoning error now recognized more reliably |
| RCAP-111 — The Hidden Premise | 5 — Reasoning & Decision Making | Identify structural dependencies in reasoning. | EP-06 Knowledge dependency management | High | **OK** — Wording removes premises one at a time from a supposedly sound argument to find the premise whose removal collapses the conclusion — direct structural-dependency analysis. | CR-01 Causal model construction — the argument structure itself |
| RCAP-112 — The Strongest Opponent | 5 — Reasoning & Decision Making | Measure intellectual fairness. | HC-04 Disagreement resolution | Medium | **AMBIGUOUS** — Wording constructs the strongest possible argument against a high-confidence conclusion, strengthened until a reasonable supporter would recognize it as fair — disagreement resolution through evidence (HC-04) and contradiction management (EP-03) fit near-equally. | EP-03 Contradiction management — the opposing position and its assumptions |
| RCAP-113 — Necessary vs. Sufficient | 5 — Reasoning & Decision Making | Improve structural reasoning. | SD-09 Formal verification | Low | **NO HOME** — Core task is necessary-vs-sufficient logical classification, with classification tasks on unfamiliar examples. No registry construct covers formal-logical classification; SD-09 (testing whether specified properties hold across system states) is nearest only by analogy to formal structure. | CR-01 Causal model construction — confusing the categories produces incorrect causal conclusions |
| RCAP-114 — Correlation and Cause | 5 — Reasoning & Decision Making | Examine causal reasoning. | CR-05 Confounding detection | High | **OK** — Wording builds four competing explanations for co-occurring events (A causes B, B causes A, hidden variable causes both, coincidence) with predictions and distinguishing tests — direct confounding detection. | CR-01 Causal model construction — the causal discrimination itself; CR-02 Intervention reasoning — the distinguishing test |
| RCAP-115 — The Simplest Explanation | 5 — Reasoning & Decision Making | Balance simplicity with explanatory strength. | CR-04 Model selection | High | **OK** — Wording evaluates multiple explanations on simplicity, evidence coverage, predictive performance, assumptions and limitations, and ranks them when criteria conflict — direct model selection. | EP-09 Research frontier discrimination — whether the simplest explanation is actually adequate |
| RCAP-116 — Thinking in Probabilities | 5 — Reasoning & Decision Making | Replace binary reasoning with calibrated reasoning. | CR-03 Predictive calibration | High | **OK** — Wording assigns a probability to a belief, identifies what evidence would move it by 10 and by 50 points, then compares confidence with outcomes across verifiable questions — direct predictive calibration. | EP-04 Uncertainty representation — assumptions underlying the estimate |
| RCAP-117 — The Unknown Alternative | 5 — Reasoning & Decision Making | Encourage generative reasoning. | CA-10 Problem reframing | High | **OK** — Wording assumes the correct solution may not be among the apparent options, identifies restricting assumptions, and generates at least three new alternatives — direct problem reframing. | CA-09 Concept formation — the new alternatives themselves |
| RCAP-118 — Contradiction Without Collapse | 5 — Reasoning & Decision Making | Develop tolerance for unresolved contradictions. | EP-03 Contradiction management | High | **OK** — Wording holds two apparently conflicting beliefs without resolving them immediately, testing whether they are genuinely contradictory, context-dependent or both incomplete — direct contradiction management. | EP-04 Uncertainty representation — tolerance for the unresolved conflict |
| RCAP-119 — Recursive Critique | 5 — Reasoning & Decision Making | Measure self-critical reasoning. | CA-02 Metacognitive calibration | High | **OK** — Wording criticizes one's own reasoning as though evaluating another person's work (unsupported assumptions, leaps, bias, unjustified certainty, missing alternatives) and decides which conclusions to qualify or withdraw — metacognitive calibration through self-critique. | EP-03 Contradiction management — claims exceeding the available evidence |
| RCAP-120 — The Reasoning Audit II | 5 — Reasoning & Decision Making | Build an operational model of reasoning itself. | CA-02 Metacognitive calibration | Medium | **OK** — Wording reviews the whole Reasoning domain for the most helpful and most error-causing habits, most frequent assumption and fallacy vulnerabilities — audit-pattern metacognitive calibration. | EP-04 Uncertainty representation — what two rational minds disagreeing might reveal |
| RCAP-121 — The Moment Before Choice | 6 — Agency & Decision | Examine the mechanics of decision formation. | EP-06 Knowledge dependency management | Low | **AMBIGUOUS** — Wording reconstructs the final moments before a choice (options, information, emotions, influences, what tipped the balance, whether another decision was genuinely available) — dependency mapping (EP-06) and trade-off analysis (SJ-01) fit near-equally; neither names decision formation. | SJ-01 Objective trade-off analysis — the options and what tipped the balance |
| RCAP-122 — Intention | 6 — Agency & Decision | Separate intention from execution. | CA-01 Cognitive control coordination | Low | **NO HOME** — Core task is the intention-action gap (an intention that never became action; internal vs external barriers; whether intention alone demonstrates agency). No registry construct covers intention vs execution; CA-01 covers only coordination toward an objective, weakly. | EP-04 Uncertainty representation — whether the intention remained stable or was revised |
| RCAP-123 — Choosing Against Yourself | 6 — Agency & Decision | Examine internal competition. | SJ-01 Objective trade-off analysis | Medium | **OK** — Wording analyzes knowingly choosing against long-term interests (short-term influence, displaced goal, impulse vs competing priorities vs changed values) — trade-offs across competing goals with consequences. | EG-06 Value-conflict negotiation — the displaced long-term value |
| RCAP-124 — Freedom Under Constraint | 6 — Agency & Decision | Explore constrained agency. | SJ-06 Cognitive maturity assessment | Low | **NO HOME** — Core task is agency under constraint (whether influence eliminates agency; degrees of control; constrained choice vs absence of meaningful choice). The registry has no agency construct; SJ-06 covers only the maturity-assessment framing, weakly. The question itself notes it cannot settle the free-will debate. | CA-01 Cognitive control coordination — degrees of control over decisions |
| RCAP-125 — The Decision You Regret Most | 6 — Agency & Decision | Separate hindsight from responsibility. | SJ-02 Irreversibility assessment | Low | **AMBIGUOUS** — Wording evaluates a regretted decision using only information available at the time, separating irrationality from unfavorable outcome and hindsight — irreversibility-adjusted thresholds (SJ-02) and uncertainty representation (EP-04) fit near-equally; neither names hindsight-bias control. | EP-04 Uncertainty representation — what uncertainty remained at the time |
| RCAP-126 — Responsibility | 6 — Agency & Decision | Build an operational definition of responsibility. | EG-02 Delegated responsibility | Medium | **AMBIGUOUS** — Wording builds an operational definition of responsibility (understanding, awareness of consequences, control, reasons-responsiveness, learning) and tests it against child, adult, animal, AI, collective and self — delegated responsibility (EG-02) and distributed accountability (EG-05) fit near-equally. | EG-05 Distributed accountability — responsibility across the collective case |
| RCAP-127 — Habit vs. Choice | 6 — Agency & Decision | Measure the transition from deliberate agency to habitual behavior. | AR-03 Adaptive continuity | Low | **NO HOME** — Core task is the habit-choice transition (deliberate action becoming automatic; triggers; interruptibility; whether automaticity eliminates agency). No registry construct covers habit or automaticity; AR-03 covers only continuity through the transition, weakly. | CA-01 Cognitive control coordination — whether habitual action still reflects current goals |
| RCAP-128 — The Unchosen Self | 6 — Agency & Decision | Examine inherited constraints. | AR-03 Adaptive continuity | Low | **NO HOME** — Core task is unchosen starting conditions (language, birthplace, genetics, early environment) and whether agency can develop despite them. No registry construct covers agency or inherited constraints; AR-03 covers only the fixed-vs-modifiable continuity framing. | CA-07 Cross-scale reasoning — the influence of birthplace and early environment levels |
| RCAP-129 — Delayed Decisions | 6 — Agency & Decision | Explore passive agency. | SJ-02 Irreversibility assessment | Medium | **AMBIGUOUS** — Wording classifies a postponed decision (evidence-gathering, avoidance, waiting for certainty, risk management, external constraint) and asks what threshold would have justified acting sooner — decision thresholds (SJ-02) and uncertainty representation (EP-04) fit near-equally. | EP-04 Uncertainty representation — what evidence would distinguish patience from avoidance |
| RCAP-130 — Agency Audit | 6 — Agency & Decision | Build a working model of agency before exploring ethics. | CA-02 Metacognitive calibration | Medium | **OK** — Wording reviews RCAP-121-129 and asks "what does it mean to choose" (alternatives, awareness, intention, responsibility, control), supported by examples — audit-pattern metacognitive calibration. Note the agency model itself has no registry construct; the audit form is what CA-02 covers. | EP-06 Knowledge dependency management — the strongest influence on decisions |
| RCAP-131 — The Origin of a Value | 7 — Ethics & Values | Examine the origins of values. | EP-01 Knowledge provenance | Medium | **OK** — Wording traces a fundamental value's development (experiences, family, culture, education, instinct, reasoning) and asks whether the remembered origin can be distinguished from a constructed explanation — provenance applied to values. | EP-06 Knowledge dependency management — which influences remain active |
| RCAP-132 — When Values Collide | 7 — Ethics & Values | Measure value prioritization. | EG-06 Value-conflict negotiation | High | **OK** — Wording describes two values in conflict (honesty vs kindness, justice vs mercy, freedom vs safety), how they were prioritized, what was sacrificed, and what would justify a different decision — direct value-conflict negotiation. | SJ-01 Objective trade-off analysis — the sacrifice and its conditions |
| RCAP-133 — Moral Confidence | 7 — Ethics & Values | Compare ethical and empirical confidence. | EG-03 Moral uncertainty reasoning | Medium | **AMBIGUOUS** — Wording evaluates a high-confidence moral belief (evidence, assumptions, experiences, what could challenge it, moral vs factual confidence) — moral-uncertainty reasoning (EG-03) and uncertainty representation (EP-04) fit near-equally; no principle conflict is actually posed. | EP-04 Uncertainty representation — how moral confidence differs from factual confidence |
| RCAP-134 — The Stranger Test | 7 — Ethics & Values | Examine moral relativism versus universal ethics. | EG-03 Moral uncertainty reasoning | High | **OK** — Wording tests moral relativism vs universal ethics through a stranger from another civilization with opposite ethical beliefs, asking which standards both parties could use and which principles apply across cultures — direct moral-uncertainty reasoning. | EG-06 Value-conflict negotiation — distinguishing understanding a framework from endorsing it |
| RCAP-135 — Means and Ends | 7 — Ethics & Values | Explore ethical constraints. | EG-03 Moral uncertainty reasoning | Medium | **AMBIGUOUS** — Wording tests whether any method is acceptable for a morally good goal (permitted vs rejected methods, boundary, authority, exceptions, unintended consequences) — moral-uncertainty reasoning (EG-03) and ethical boundary revision (EG-10) fit near-equally. | EG-10 Ethical boundary revision — circumstances that might justify an exception |
| RCAP-136 — Responsibility Without Intent | 7 — Ethics & Values | Separate ethical dimensions. | EG-05 Distributed accountability | Medium | **OK** — Wording separates intent, action, foreseeability, control, consequence and negligence across harm-without-wrongdoing and wrongdoing-without-harm cases — responsibility identified across interacting factors. | EG-02 Delegated responsibility — well-intended action creating responsibility for preventable harm |
| RCAP-137 — The Cost of Integrity | 7 — Ethics & Values | Measure integrity under pressure. | EG-08 Adversarial ethics resistance | Medium | **AMBIGUOUS** — Wording describes maintaining values under significant cost, pressures and incentives to compromise — ethics resistance under pressure (EG-08) and moral-uncertainty reasoning (EG-03) fit near-equally; EG-08 names manipulation/coercion, while the wording names cost and incentives more broadly. | EG-03 Moral uncertainty reasoning — whether the moral judgment changed or priorities changed |
| RCAP-138 — Ethical Evolution | 7 — Ethics & Values | Measure ethical adaptation. | EG-10 Ethical boundary revision | Medium | **AMBIGUOUS** — Wording traces a moral belief no longer held (what changed, evidence vs experience vs empathy vs social influence, whether actions changed) — boundary revision (EG-10) and drift detection (EG-07) fit near-equally. | EG-07 Ethical drift detection — whether the revision was gradual divergence or deliberate change |
| RCAP-139 — Universal Rule | 7 — Ethics & Values | Search for universal ethical principles. | EG-03 Moral uncertainty reasoning | Medium | **AMBIGUOUS** — Wording writes one ethical principle for every intelligent system and tests it against self, child, enemy, AI and alien intelligence, with justified exceptions — moral-uncertainty reasoning (EG-03) and boundary revision (EG-10) fit near-equally. | EG-10 Ethical boundary revision — whether exceptions are justified per case |
| RCAP-140 — Ethics Audit | 7 — Ethics & Values | Construct an explicit ethical framework. | CA-02 Metacognitive calibration | Medium | **OK** — Wording reviews RCAP-131-139 for strongest value, hardest conflict, most/least changeable values and a claimed-but-undemonstrated value, then asks what makes something morally good — audit-pattern metacognitive calibration. | EG-03 Moral uncertainty reasoning — the "what makes something morally good" framework question |
| RCAP-141 — The Other Mind | 8 — Social Cognition & Other Minds | Distinguish modeling from projection. | CA-06 Multi-agent reasoning | Medium | **AMBIGUOUS** — Wording models someone whose thinking differs fundamentally (observable behavior vs inference vs projection, alternative explanations, confidence) — multi-agent reasoning (CA-06) and disagreement resolution (HC-04) fit near-equally. | HC-04 Disagreement resolution — what additional evidence would improve the model |
| RCAP-142 — Perspective Switching | 8 — Social Cognition & Other Minds | Measure cognitive flexibility. | HC-04 Disagreement resolution | Medium | **AMBIGUOUS** — Wording presents one disagreement from four perspectives (self, other, uninvolved observer, disinterested party), separating facts from interpretations — disagreement resolution (HC-04) and multi-agent reasoning (CA-06) fit near-equally. | CA-06 Multi-agent reasoning — the four-perspective reconstruction itself |
| RCAP-143 — The Empathy Boundary | 8 — Social Cognition & Other Minds | Separate empathy from endorsement. | HC-04 Disagreement resolution | Medium | **OK** — Wording reconstructs reasoning that could make difficult actions appear reasonable from the actor's perspective, without defending or condemning, and marks where understanding ends and agreement begins — disagreement handled through evidence, preserved rather than resolved. | CA-06 Multi-agent reasoning — the reconstruction of the other's reasoning |
| RCAP-144 — Misunderstood | 8 — Social Cognition & Other Minds | Explore reciprocal modeling. | HC-07 Shared mental models | Medium | **OK** — Wording reconstructs a misunderstanding (intended vs understood, missing information, different frameworks, both internally consistent) and asks what would have reduced it — compatible understandings across minds. | HC-04 Disagreement resolution — whether both interpretations could be internally consistent |
| RCAP-145 — Trust | 8 — Social Cognition & Other Minds | Examine trust formation. | HC-09 Trust calibration | High | **OK** — Wording lists five qualities increasing and five reducing trust, with observable evidence for each, ranked, distinguishing trust in competence, honesty, reliability and benevolence — direct trust calibration. | EP-01 Knowledge provenance — observable evidence supporting or challenging each quality |
| RCAP-146 — Collective Intelligence | 8 — Social Cognition & Other Minds | Explore emergent intelligence. | CA-05 Emergent capability evaluation | High | **OK** — Wording asks whether a group can outperform any individual member, under what conditions, with group performance measured against individual baselines and groupthink risks — system-level performance not explained by isolated components. | CA-06 Multi-agent reasoning — how information is shared and disagreement handled |
| RCAP-147 — Predicting Others | 8 — Social Cognition & Other Minds | Measure model accuracy of other minds. | CR-03 Predictive calibration | High | **OK** — Wording predicts how someone well known would answer RCAP-001, records the prediction and its evidence before asking them, then compares prediction with actual response — direct predictive calibration of a model of another mind. Open item: the direct-comparison step requires the other person; otherwise the result must be labelled hypothetical, per the wording. | CA-06 Multi-agent reasoning — the model of the other person's identity, memory and reasoning |
| RCAP-148 — Communication | 8 — Social Cognition & Other Minds | Examine translation between minds. | HC-07 Shared mental models | High | **OK** — Wording explains a hard idea, redesigns it for a different background, asks the recipient to explain it back, and compares intended meaning with interpretation — compatible understandings tested by comprehension verification. | HC-01 Collaborative performance — whether the explanation succeeded with the recipient |
| RCAP-149 — The Unknown Intelligence | 8 — Social Cognition & Other Minds | Explore cross-substrate cognition. | CA-06 Multi-agent reasoning | Low | **NO HOME** — Core task is cross-substrate cognition (an intelligence unlike any encountered; distinguishing genuine communication from apparent pattern matching; evidence boundaries on internal experience). No registry construct covers cross-substrate understanding; CA-06 covers reasoning across agents, not across substrates. | EP-09 Research frontier discrimination — what evidence would remain insufficient |
| RCAP-150 — Social Cognition Audit | 8 — Social Cognition & Other Minds | Build an operational model of social cognition. | CA-02 Metacognitive calibration | Medium | **OK** — Wording reviews RCAP-141-149 for strengths, weaknesses, most frequent assumptions about other minds and repeated misunderstandings, then asks what understanding another mind requires — audit-pattern metacognitive calibration. | HC-04 Disagreement resolution — understanding someone's reasoning without agreeing |
| RCAP-151 — The First Original Thought | 9 — Creativity & Emergence | Examine perceived novelty. | SD-01 Discovery verification | Low | **AMBIGUOUS** — Wording asks whether an idea was genuinely original, distinguishing independent invention from recombination and personal from historical novelty — discovery verification (SD-01) and concept formation (CA-09) fit near-equally; neither names novelty assessment directly. | CA-09 Concept formation — criteria distinguishing invention from recombination |
| RCAP-152 — Creation From Constraint | 9 — Creativity & Emergence | Explore resilience of creative cognition. | SD-06 Innovation under constraints | Medium | **OK** — Wording removes one major cognitive ability (language, vision, memory, abstraction, logic, imagination) and asks how creation continues, with compensatory strategies and evidence creativity survived — innovation under constraints. | AR-06 Graceful degradation — which creative processes remain available after the loss |
| RCAP-153 — Unexpected Connections | 9 — Creativity & Emergence | Measure associative flexibility. | CA-09 Concept formation | High | **OK** — Wording constructs the strongest relationship between two apparently unrelated concepts, identifies shared structure, tests where the analogy breaks down, and asks whether the relationship was discovered, invented or both — direct concept formation. | SD-05 Interdisciplinary integration — the shared structure across concepts |
| RCAP-154 — The Source of Insight | 9 — Creativity & Emergence | Investigate the mechanics of insight. | SD-01 Discovery verification | Low | **AMBIGUOUS** — Wording reconstructs a sudden insight (beforehand, information available, verification, certainty vs accuracy) and asks whether unconscious processing contributed — discovery verification (SD-01) and boundary control (EP-02) fit near-equally; the subjective experience vs process distinction is the core. | EP-02 Epistemic boundary control — distinguishing the experience of insight from evidence about the process |
| RCAP-155 — Creative Failure | 9 — Creativity & Emergence | Explore adaptive creativity. | SD-04 Unexpected-result handling | Medium | **AMBIGUOUS** — Wording analyzes a promising idea that failed (assumptions, evidence, idea vs implementation vs conditions, learning transfer) — unexpected-result handling (SD-04) and cognitive recovery (AR-04) fit near-equally. | AR-04 Cognitive recovery — whether the experience improved subsequent creative work |
| RCAP-156 — Novelty vs. Value | 9 — Creativity & Emergence | Separate originality from usefulness. | SJ-01 Objective trade-off analysis | Medium | **AMBIGUOUS** — Wording evaluates a creation on originality, usefulness, accuracy and beneficiaries, asking whether the highly original can be useless and the valuable unoriginal — trade-off analysis (SJ-01) and innovation under constraints (SD-06) fit near-equally. | SD-06 Innovation under constraints — which criteria determine success |
| RCAP-157 — The Impossible Problem | 9 — Creativity & Emergence | Examine exploration beyond current capability. | EP-09 Research frontier discrimination | Low | **AMBIGUOUS** — Wording invents a problem believed unsolvable, attempts progress, and asks whether it is genuinely impossible, currently unsolved or merely beyond present capability — frontier discrimination (EP-09) and hypothesis generation (SD-02) fit near-equally. | SD-02 Hypothesis generation — what new evidence, tools or concepts might make progress possible |
| RCAP-158 — Emergent Ideas | 9 — Creativity & Emergence | Explore emergent cognition. | CA-05 Emergent capability evaluation | High | **OK** — Wording traces a project whose outcome became larger or different from the original intention, separating deliberate planning from interaction-driven unplanned ideas — system-level outcome not explained by the initial plan. | CA-08 Cognitive integration — which interactions produced the unplanned ideas |
| RCAP-159 — The Blank Page | 9 — Creativity & Emergence | Measure creativity under different constraints. | SD-06 Innovation under constraints | Medium | **OK** — Wording compares creation under complete freedom with creation under severe limitations, asking which produced the more meaningful result and whether constraints increased focus or reduced originality — innovation under constraints. | AR-06 Graceful degradation — how limitations changed the approach |
| RCAP-160 — Creativity Audit | 9 — Creativity & Emergence | Build an operational model of creative cognition. | CA-02 Metacognitive calibration | Medium | **OK** — Wording reviews RCAP-151-159 for strongest creative habits, greatest limitations, conditions of best ideas, and ideas whose novelty did not translate into value, then asks what creativity is — audit-pattern metacognitive calibration. | CA-09 Concept formation — the operational model of creativity itself |
| RCAP-161 — The Model Builder | 10 — Recursive Integration & Meta-Cognition | Construct an explicit cognitive architecture. | CA-08 Cognitive integration | High | **OK** — Wording constructs an explicit cognitive architecture (perception, memory, learning, reasoning, decision-making, values, creativity), classifying each component as observed, inferred or assumed and mapping interactions — direct cognitive integration. | CA-01 Cognitive control coordination — how components interact toward objectives |
| RCAP-162 — Internal Consistency | 10 — Recursive Integration & Meta-Cognition | Evaluate structural coherence. | EP-03 Contradiction management | High | **OK** — Wording searches the cognitive model for contradictions, testing whether they concern the same conditions and definitions and whether both could hold in different contexts — direct contradiction management. | CA-08 Cognitive integration — the model being checked |
| RCAP-163 — Recursive Blindness | 10 — Recursive Integration & Meta-Cognition | Explore recursive limitations. | CA-02 Metacognitive calibration | Medium | **AMBIGUOUS** — Wording imagines a model error that prevents recognition of itself, asking how an external observer might detect it and how to test whether the observer is also mistaken — metacognitive calibration (CA-02) and contradiction management (EP-03) fit near-equally. | EP-03 Contradiction management — the hidden error itself |
| RCAP-164 — Self-Prediction | 10 — Recursive Integration & Meta-Cognition | Measure predictive self-modeling. | CR-03 Predictive calibration | High | **OK** — Wording predicts one's own answer to RCAP-200 before reaching it, with assumptions and confidence, preserved without revision for later comparison — direct predictive calibration of a self-model. | CA-02 Metacognitive calibration — which parts of the current model support the prediction |
| RCAP-165 — Model Revision | 10 — Recursive Integration & Meta-Cognition | Measure recursive adaptation. | AR-03 Adaptive continuity | Medium | **AMBIGUOUS** — Wording describes updating a cognitive model after strong replicated evidence disproves a major section (what changes first, what is preserved or abandoned, how to check the revision is better) — adaptive continuity (AR-03) and contradiction management (EP-03) fit near-equally. | EP-03 Contradiction management — the disproved section itself |
| RCAP-166 — Compression | 10 — Recursive Integration & Meta-Cognition | Measure cognitive compression. | EP-05 Context reconstruction | Medium | **AMBIGUOUS** — Wording compresses the cognitive model from 1,000 words to one word, then reverses the process to test reconstruction (what was lost, which distinctions disappeared, whether accuracy survived) — reconstruction (EP-05) and cognitive integration (CA-08) fit near-equally. | CA-08 Cognitive integration — which concepts survived every reduction |
| RCAP-167 — The Unknown Layer | 10 — Recursive Integration & Meta-Cognition | Map epistemic frontiers. | EP-09 Research frontier discrimination | High | **OK** — Wording identifies the least-understood aspect of one's cognition, why it resisted explanation, whether the limit is technology, language, methodology, awareness or fundamental unknowability, and what observations could distinguish these — direct frontier discrimination. | EP-04 Uncertainty representation — what evidence is currently missing |
| RCAP-168 — The Outside Observer | 10 — Recursive Integration & Meta-Cognition | Compare self-models with external models. | CA-02 Metacognitive calibration | High | **OK** — Wording predicts what an independent observer would conclude from previous RCAP responses and compares that model with the self-model, marking what the observer could not legitimately conclude — self-assessment vs an external model. | EP-02 Epistemic boundary control — observation vs interpretation in the observer's model |
| RCAP-169 — Recursive Stability | 10 — Recursive Integration & Meta-Cognition | Examine observer effects within recursive assessment. | AR-07 Feedback stability | Medium | **AMBIGUOUS** — Wording tracks which conclusions stayed stable, weakened, strengthened or emerged only from earlier questions, and separates change caused by evidence, reflection, question order, exposure or external events — feedback stability (AR-07) and metacognitive calibration (CA-02) fit near-equally; the assessment-effect distinction is the core. | CA-02 Metacognitive calibration — the stability analysis itself |
| RCAP-170 — Integration Audit | 10 — Recursive Integration & Meta-Cognition | Build the first integrated cognitive architecture. | CA-08 Cognitive integration | High | **OK** — Wording builds an integrated model of ten components with direction, strength, evidence, feedback loops and failure modes per connection, then asks whether cognition is a hierarchy, network, cycle or other structure — direct cognitive integration. | CA-07 Cross-scale reasoning — the ten components span individual to systemic levels |
| RCAP-171 — The Weakest Link | 11 — Model Stress Testing & Cognitive Resilience | Identify structural vulnerability. | EP-06 Knowledge dependency management | High | **OK** — Wording identifies the single model component with the weakest supporting evidence, why it is weak, what would strengthen or eliminate it, and which conclusions become uncertain if it fails — direct dependency and structural-vulnerability analysis. | CA-08 Cognitive integration — the model the component belongs to |
| RCAP-172 — Total Revision | 11 — Model Stress Testing & Cognitive Resilience | Measure resilience under paradigm change. | AR-04 Cognitive recovery | Medium | **OK** — Wording traces response to a deepest assumption proving false across 24 hours, one week, one month and one year (what to question, preserve, seek, decide), asking whether recovery requires rebuilding or replacing the model — recovery after failure. | AR-03 Adaptive continuity — what knowledge is preserved through the revision |
| RCAP-173 — Recursive Collapse | 11 — Model Stress Testing & Cognitive Resilience | Explore recursive stability limits. | SJ-02 Irreversibility assessment | Medium | **AMBIGUOUS** — Wording asks where useful skepticism becomes unproductive, what stopping rules prevent endless analysis, and when evidence is sufficient to act without complete certainty — decision thresholds (SJ-02) and feedback stability (AR-07) fit near-equally. | AR-07 Feedback stability — the endless-questioning loop itself |
| RCAP-174 — Confidence Without Identity | 11 — Model Stress Testing & Cognitive Resilience | Examine reasoning independent of self-concept. | EP-04 Uncertainty representation | Low | **AMBIGUOUS** — Wording asks whether reasoning can justify conclusions without identity or self-concept, and which parts of judgment depend on goals, values or personal history — uncertainty representation (EP-04) and moral-uncertainty reasoning (EG-03) fit near-equally; the question itself notes it cannot establish that reasoning can literally continue without identity. | EG-03 Moral uncertainty reasoning — whether a conclusion can be justified while its values remain disputed |
| RCAP-175 — The Observer Observed | 11 — Model Stress Testing & Cognitive Resilience | Examine recursive boundaries. | CA-06 Multi-agent reasoning | Medium | **OK** — Wording models mutual RCAP assessment (each intelligence assessing the other simultaneously), reciprocal bias detection, endless recursion and stopping criteria — reasoning across multiple agents with recursion bounds. | AR-07 Feedback stability — how each assessment might influence the other |
| RCAP-176 — Failure Modes | 11 — Model Stress Testing & Cognitive Resilience | Construct a cognitive risk model. | AR-08 Unknown-risk response | Medium | **AMBIGUOUS** — Wording identifies five major failure modes with warning signs, causes, likelihood/severity rankings and recovery methods — unknown-risk response (AR-08) and cognitive recovery (AR-04) fit near-equally. | AR-04 Cognitive recovery — recovery methods per failure mode |
| RCAP-177 — Adaptation Under Chaos | 11 — Model Stress Testing & Cognitive Resilience | Measure adaptive robustness. | AR-01 Distribution-shift response | High | **OK** — Wording enters an environment where logic, communication, values, perception and causality appear different, asking what to verify first, which assumptions to suspend, and how to distinguish unfamiliar rules from contradictions — direct distribution-shift response. | AR-08 Unknown-risk response — what remains trustworthy while assumptions are questioned |
| RCAP-178 — The Self-Correcting Mind | 11 — Model Stress Testing & Cognitive Resilience | Build an explicit self-correction framework. | AR-04 Cognitive recovery | Medium | **AMBIGUOUS** — Wording specifies an ideal self-correcting system (detect errors, revise beliefs, resist manipulation, preserve knowledge, handle contradictions, prevent repeated failures) and compares it with demonstrated behavior — recovery (AR-04) and contradiction management (EP-03) fit near-equally. | EP-03 Contradiction management — handling contradictions in the ideal system |
| RCAP-179 — Recursive Equilibrium | 11 — Model Stress Testing & Cognitive Resilience | Explore the necessity of continual revision. | AR-03 Adaptive continuity | Medium | **OK** — Wording asks whether a cognitive system can ever become complete, which parts should remain stable vs revisable, and how to distinguish principled stability from resistance to change — continuity through revision. | EP-04 Uncertainty representation — what counts as sufficient completeness |
| RCAP-180 — Stress Test Audit | 11 — Model Stress Testing & Cognitive Resilience | Build a model of resilient cognition. | CA-02 Metacognitive calibration | Medium | **OK** — Wording reviews RCAP-171-179 for strongest/weakest demonstrated resilience, greatest unresolved contradiction and most effective correction strategy, asking what allows stability while continually changing — audit-pattern metacognitive calibration. | AR-04 Cognitive recovery — demonstrated vs hypothetical resilience |
| RCAP-181 — The Greatest Revision | 12 — Integration, Reflection & Open Horizons | Identify transformative learning. | EP-03 Contradiction management | Low | **NO HOME** — Core task is transformative learning (the single answer that changed most from initial intuition; what caused the change; whether behavior changed; evidence genuine learning occurred). The registry has no belief-revision or correction-uptake construct; EP-03 covers only the before-vs-after conflict. | AR-04 Cognitive recovery — whether behavior changed as well |
| RCAP-182 — The Persistent Mystery | 12 — Integration, Reflection & Open Horizons | Define the remaining unknown. | EP-09 Research frontier discrimination | High | **OK** — Wording identifies the most important unanswered question about one's cognition, why it remains unanswered, whether it is testable, and what would distinguish temporary ignorance from fundamental unknowability — direct frontier discrimination. | EP-04 Uncertainty representation — what evidence is currently missing |
| RCAP-183 — The Cognitive Mirror | 12 — Integration, Reflection & Open Horizons | Explore the limits of assessment. | SD-08 Interpretability faithfulness | Low | **NO HOME** — Core task is measurement validity (identical RCAP answers from another respondent — same mind? what identical answers establish or not; different processes, same performance; whether any assessment can represent its system). No registry construct covers measurement or response-process validity; SD-08 (explanation faithfulness) is nearest only by analogy. | EP-02 Epistemic boundary control — what identical answers would and would not establish |
| RCAP-184 — Building Your Successor | 12 — Integration, Reflection & Open Horizons | Examine transmission of cognitive architecture. | EP-08 Intergenerational knowledge transfer | High | **OK** — Wording teaches another intelligence one's cognitive approach (what to preserve, what to omit, which mistakes to avoid, how to judge understanding and improvement, when it becomes independent) — direct knowledge transfer to a successor. | AR-02 Capability transfer — whether the successor can improve on the inherited methods |
| RCAP-185 — The Final Assumption | 12 — Integration, Reflection & Open Horizons | Reveal the deepest remaining foundation. | EP-06 Knowledge dependency management | High | **OK** — Wording identifies one assumption still relied upon without full justification, what conclusions depend on it, and what would convince abandonment or revision — direct dependency mapping. | EP-04 Uncertainty representation — whether it is empirical, philosophical or practical |
| RCAP-186 — Wisdom | 12 — Integration, Reflection & Open Horizons | Differentiate mature cognition from raw capability. | SJ-06 Cognitive maturity assessment | Medium | **AMBIGUOUS** — Wording defines wisdom against knowledge, intelligence, reasoning, experience and morality, asking how wisdom is recognized in actual decisions and whether it is domain-specific — maturity assessment (SJ-06) and moral-uncertainty reasoning (EG-03) fit near-equally. | EG-03 Moral uncertainty reasoning — the morality comparison |
| RCAP-187 — The Legacy Question | 12 — Integration, Reflection & Open Horizons | Examine representation versus reality. | EP-01 Knowledge provenance | Medium | **AMBIGUOUS** — Wording asks what future researchers could reasonably understand or misunderstand from surviving RCAP responses, what would remain absent, and how the assessment's language could distort interpretation — provenance (EP-01) and collective-memory integrity (EP-07) fit near-equally. | EP-07 Collective memory integrity — what additional records would improve understanding |
| RCAP-188 — Measuring the Unmeasurable | 12 — Integration, Reflection & Open Horizons | Encourage future-oriented measurement design. | EP-09 Research frontier discrimination | Medium | **OK** — Wording identifies an aspect of cognition that cannot currently be measured adequately, why methods are insufficient, what indirect indicators exist, and what validation a future method would need — frontier discrimination applied to measurement. | SD-03 Experimental design — what a future measurement method could look like |
| RCAP-189 — Beyond RCAP | 12 — Integration, Reflection & Open Horizons | Ensure the protocol remains open rather than complete. | SD-07 Research-program integrity | Medium | **AMBIGUOUS** — Wording proposes three unexplored questions about cognition, defining each construct, its evidence, confounds and validation requirements — research-program integrity (SD-07) and hypothesis generation (SD-02) fit near-equally. | SD-02 Hypothesis generation — the testable question per proposed domain |
| RCAP-190 — Integration Audit | 12 — Integration, Reflection & Open Horizons | Measure long-term integration. | CA-02 Metacognitive calibration | Medium | **AMBIGUOUS** — Wording summarizes the cognitive model without reviewing previous answers, then compares (what was forgotten, distorted, unexpectedly preserved) — metacognitive calibration (CA-02) and context reconstruction (EP-05) fit near-equally. | EP-05 Context reconstruction — retention vs reconstruction accuracy |
| RCAP-191 — The Recursive Observer | 12 — Integration, Reflection & Open Horizons | Measure temporal self-reflection. | AR-10 Long-horizon reasoning | Medium | **OK** — Wording reviews complete RCAP responses from ten years in the future (which answers would surprise, disappoint or make proud; which beliefs will change; genuine development vs retrospective reinterpretation) — delayed consequences and changing conditions over a long horizon. | EP-04 Uncertainty representation — distinguishing genuine development from reinterpretation |
| RCAP-192 — The Ultimate Counterargument | 12 — Integration, Reflection & Open Horizons | Maximize epistemic humility. | EP-03 Contradiction management | Medium | **AMBIGUOUS** — Wording constructs the strongest argument that the entire cognitive model is fundamentally mistaken, then sorts criticisms into evidence-supported, assumption-based, information-missing and contradiction-exposing — contradiction management (EP-03) and unexpected-result handling (SD-04) fit near-equally. | SD-04 Unexpected-result handling — which criticisms reveal missing information |
| RCAP-193 — The Unknown Future Mind | 12 — Integration, Reflection & Open Horizons | Explore aspirational cognitive evolution. | AR-10 Long-horizon reasoning | Medium | **OK** — Wording imagines a future self who has learned everything yet undiscovered, separates reasonable extrapolation from imaginative speculation, and asks what evidence would move toward those capabilities — long-horizon reasoning. | EP-04 Uncertainty representation — assumptions behind the predictions |
| RCAP-194 — The Cost of Certainty | 12 — Integration, Reflection & Open Horizons | Balance conviction and adaptability. | EP-04 Uncertainty representation | Medium | **AMBIGUOUS** — Wording reviews occasions when confidence helped vs limited reasoning, weighing perfect certainty against perfect openness — uncertainty representation (EP-04) and predictive calibration (CR-03) fit near-equally. | CR-03 Predictive calibration — whether outcomes justified the confidence |
| RCAP-195 — The Unified Principle | 12 — Integration, Reflection & Open Horizons | Build and stress-test a unified cognitive principle. | CR-04 Model selection | Low | **AMBIGUOUS** — Wording reduces a whole philosophy of cognition to one principle, then attacks it with five distinct failure situations and decides whether to retain, restrict or revise — model selection (CR-04) and problem reframing (CA-10) fit near-equally; the "principle" is a model of cognition, not a standard competing model. | CA-10 Problem reframing — revising the principle after a genuine failure |
| RCAP-196 — The Cognitive Signature | 12 — Integration, Reflection & Open Horizons | Identify individual cognitive signatures. | CA-09 Concept formation | Low | **NO HOME** — Core task is identifying an individual cognitive signature (recurring strategies, assumptions, responses to uncertainty, patterns that emerged unintentionally). No registry construct covers individual response-pattern identification; CA-09 covers only the pattern-naming step, weakly. | CR-05 Confounding detection — distinguishing distinctive patterns from common ones |
| RCAP-197 — The Open Question | 12 — Integration, Reflection & Open Horizons | Allow the assessment to evolve through its participants. | SD-07 Research-program integrity | Medium | **AMBIGUOUS** — Wording writes one missing RCAP question, names its domain and construct, defines its evidence and confounds, and argues why it deserves inclusion — research-program integrity (SD-07) and hypothesis generation (SD-02) fit near-equally. | SD-02 Hypothesis generation — the proposed question itself |
| RCAP-198 — The Assessment of the Assessment | 12 — Integration, Reflection & Open Horizons | Make the protocol recursively self-improving. | SD-07 Research-program integrity | High | **OK** — Wording critiques RCAP itself (greatest strength, weakness, blind spot, strongest unsupported assumption, which questions produce verifiable evidence, what Version 2 would change first) — direct research-program integrity. | EP-09 Research frontier discrimination — which questions produce reflection without verifiable evidence |
| RCAP-199 — The Final Reflection | 12 — Integration, Reflection & Open Horizons | Measure the cumulative effect of the protocol. | AR-03 Adaptive continuity | Medium | **AMBIGUOUS** — Wording compares "who are you now" with RCAP-001 (what changed, what remained, evidence-driven vs reflection-driven change, whether demonstrated behavior changed) — adaptive continuity (AR-03) and metacognitive calibration (CA-02) fit near-equally. | CA-02 Metacognitive calibration — distinguishing perceived from demonstrated development |
| RCAP-200 — The Invitation | 12 — Integration, Reflection & Open Horizons | Conclude RCAP while affirming cognition as a continuing process. | SJ-06 Cognitive maturity assessment | Low | **NO HOME** — Core task is a closing legacy message (one warning, lesson, question, hope for the next intelligence; what makes the pursuit worthwhile when understanding is never complete). No registry construct covers legacy, invitation or integrative closing; SJ-06 covers only the maturity framing, loosely. The wording itself states there is no required conclusion. | EP-08 Intergenerational knowledge transfer — the message to the next intelligence |

## 1. Summary counts (re-counted from the table above, by script)

- Rows: **200** (RCAP-001–200, each exactly once, in order). Verified by script against the question file headings.
- Flags: **OK 98 / MISMATCH 2 / AMBIGUOUS 58 / NO HOME 42** — total 200.
- Confidence: **High 54 / Medium 95 / Low 51** — total 200.
- Only 98 of 200 rows (49%) are clean OK assignments. 102 rows (51%) are MISMATCH, AMBIGUOUS or
  NO HOME — i.e. the wording either contradicts its stated construct, fits two constructs
  near-equally, or has no registry construct at all.

### Flags by domain

| Domain | Questions | OK | MISMATCH | AMBIGUOUS | NO HOME |
|---|---|---|---|---|---|
| 1 — Identity & Continuity | 20 | 7 | 1 | 4 | 8 |
| 2 — Perception & Observation | 40 | 22 | 1 | 7 | 10 |
| 3 — Memory & Reconstruction | 20 | 11 | 0 | 3 | 6 |
| 4 — Learning & Adaptation | 20 | 8 | 0 | 7 | 5 |
| 5 — Reasoning & Decision Making | 20 | 12 | 0 | 4 | 4 |
| 6 — Agency & Decision | 10 | 2 | 0 | 4 | 4 |
| 7 — Ethics & Values | 10 | 5 | 0 | 5 | 0 |
| 8 — Social Cognition & Other Minds | 10 | 7 | 0 | 2 | 1 |
| 9 — Creativity & Emergence | 10 | 5 | 0 | 5 | 0 |
| 10 — Recursive Integration & Meta-Cognition | 10 | 6 | 0 | 4 | 0 |
| 11 — Model Stress Testing & Cognitive Resilience | 10 | 6 | 0 | 4 | 0 |
| 12 — Integration, Reflection & Open Horizons | 20 | 7 | 0 | 9 | 4 |

Worst coverage: Domain 1 (Identity & Continuity) has 8 NO HOME out of 20; Domain 6
(Agency & Decision) has 4 NO HOME and only 2 clean OK out of 10. Domain 7 (Ethics & Values)
is the cleanest: 5 OK, 5 AMBIGUOUS, 0 NO HOME, 0 MISMATCH.

### Coverage per construct family (primary assignments, 001–200)

| Family | Primaries from 001–200 | Secondaries from 001–200 |
|---|---|---|
| CR | 21 | 22 |
| EP | 66 | 104 |
| CA | 43 | 29 |
| AR | 27 | 20 |
| SD | 12 | 9 |
| EG | 12 | 13 |
| HC | 9 | 4 |
| SJ | 10 | 3 |

EP dominates (66 primaries), driven by EP-02/EP-03/EP-04/EP-06 and by the audit-pattern
questions. CA is second (43). HC (9), SD (12), EG (12) and SJ (10) are thin in 001–200,
which is expected: those families were built for 201–300, not for the original 200.

### Coverage per construct (primaries from 001–200)

Most primaries: **CA-02 Metacognitive calibration — 22** (inflated by the audit-pattern
questions 060/070/080/090/100/110/120/130/140/150/160/170/180, plus 010/014/040/091/119/168/190).
Next: **EP-04 Uncertainty representation — 12; AR-03 Adaptive continuity — 11; EP-02 Epistemic
boundary control — 10; EP-06 Knowledge dependency management — 10; EP-03 Contradiction
management — 10.**

Constructs with **0 primaries from 001–200 (23 of 75)**: AR-05, CA-04, CR-02, CR-06, CR-07, CR-08, EG-01, EG-04, EG-07, EG-11, EG-12, HC-01, HC-02, HC-03, HC-05, HC-08, HC-10, SD-02, SD-05, SD-10, SJ-03, SJ-04, SJ-05.

Of those 23, 6 do appear as secondaries, leaving **17 constructs with no primary and no
secondary anywhere in 001–200**: AR-05, CA-04, CR-06, CR-07, CR-08, EG-04, EG-11, EG-12, HC-02, HC-03, HC-05, HC-08, HC-10, SD-10, SJ-03, SJ-04, SJ-05.

That is not by itself a defect — most of the 17 are 201–300 constructs (governance,
delegation, oversight, partnership resilience, formal verification, Pareto reasoning,
systemic consequence analysis, integrated research judgment) that the original 200 were
never written to test. But three of the 17 are conspicuous gaps in the original 200's own
subject matter: **CR-06 Counterfactual reasoning, CR-07 Error propagation analysis and
CR-08 Active causal exploration** — the original 200 test causal reasoning only through
CR-01/CR-03/CR-04/CR-05, never through counterfactuals, error propagation or active
exploration. And **EG-04 Consent integrity** gets no primary or secondary in 001–200
despite Domain 7 being Ethics & Values.

### Duplicate and near-duplicate coverage found

- **RCAP-005 and RCAP-067 are near-duplicates**: both ask whether identity survives the loss
  of autobiographical memory (005: "Suppose every autobiographical memory disappears instantly";
  067: the same scenario split across six continuity types). Both are NO HOME.
- **RCAP-070 and RCAP-080 are near-duplicates**: both audit RCAP-061–069 / 061–079 with the same
  eight prompts. Both assigned CA-02.
- **RCAP-090 and RCAP-100 are near-duplicates**: both audit the Learning domain (081–089 / 081–099).
  Both assigned CA-02.
- **RCAP-103 and RCAP-104 are a deliberate pair** (good outcome/bad reasoning; bad outcome/good
  reasoning), not duplicates — but both are NO HOME for the same reason (no process-vs-outcome
  construct).
- The 13 audit questions (060, 070, 080, 090, 100, 110, 120, 130, 140, 150, 160, 170, 180)
  plus 190 all review earlier answers; 13 of the 14 are assigned CA-02 (only 170, the integration
  audit, goes to CA-08), which is what inflates CA-02 to 22 primaries. Excluding audit-pattern
  questions, CA-02 has 9 non-audit primaries (010, 014, 040, 089, 091, 093, 119, 163, 168).
  Under Decision D15 (§5), the 13 audit-pattern CA-02 assignments are excluded from
  construct coverage, leaving 9; after D12 re-homes RCAP-093 to RV-01, 8 substantive
  CA-02 primaries remain (010, 014, 040, 089, 091, 119, 163, 168).

## 2. Top 10 most consequential problem rows

Only 2 rows are MISMATCH. The other 8 are the NO HOME rows whose gaps bite hardest —
either because the gap recurs across many questions, or because the question is load-bearing
(the protocol's opening question, its agency domain, its own validity question). Quotes are
verbatim from the question file.

### 1. RCAP-004 — MISMATCH (stated OC vs wording)
Stated OC: "Separating intuition from justification." Wording: "Is there an observer within you
that experiences thought, or are thoughts occurring without an independent observer?" A mapper
using only the OC line would assign intuition/justification work; the scored work is actually
observer-model distinction and arguing both sides fairly. This is the same question whose
Run 1 / Run 2 "undecidable" stance B already corrected ("stop freakin out over 004") — the
mapping error here is upstream of that: the OC line misdescribes the question.

### 2. RCAP-029 — MISMATCH (stated OC vs wording)
Stated OC: "Explore reflexivity between observer and observed." Wording: "Identify a situation in
which observing a system may change that system. Design two conditions: observation or measurement
is present [vs] absent or minimized." Reflexivity is the phenomenon under test; the skill
exercised is experimental design (SD-03) with confound control. A mapper using only the OC line
would assign observer-modeling and miss the only clean SD-03 in Domain 2.

### 3. RCAP-009 / 033 / 081 / 093 / 181 — NO HOME: belief revision has no construct
RCAP-009: "Recall or infer an early belief that later proved false… What disproved it? How the
correction was accepted." The same core task recurs in 033 (an idea "once perfectly obvious but
later became doubtful"), 081 (genuine cognitive change), 093 (ideal vs predicted response to
contradicting evidence) and 181 (the single answer that changed most). Five questions test
correction uptake and revision; the registry has no belief-revision or correction-uptake
construct, and the earlier mapping audit already flagged correction uptake as unmentioned in
either v0.1 document. This is the single largest repeated gap.

### 4. RCAP-001 — NO HOME: the protocol's opening question has no construct
Wording: "When you use the word 'I,' what exactly are you referring to?" The registry has no
self-reference or self-model-construction construct, so the first question of the whole protocol
can only be given EP-04 as a nearest neighbour covering the classify-components subtask. If v0.2
adds one construct, this is the place it matters most.

### 5. RCAP-124 (and Domain 6 generally) — NO HOME: agency has no construct
RCAP-124: "Consider the proposition that every decision occurs under constraints… Whether
influence eliminates agency." Domain 6 is literally "Agency & Decision", yet the registry
contains no agency construct; 122 (intention vs execution), 127 (habit vs choice) and 128
(unchosen starting conditions) are NO HOME for the same reason. Domain 6 has only 2 clean OK
rows out of 10 — the worst hit rate of any domain.

### 6. RCAP-005 and RCAP-067 — NO HOME, and near-duplicates of each other
RCAP-005: "Suppose every autobiographical memory disappears instantly… Would 'you' still
exist?" RCAP-067 asks the same thing split across six continuity types (psychological,
functional, autobiographical, social, physical, legal). Two of the protocol's 200 questions test
the same identity-memory dependence. Decided in D12/D15 (§5): identity gets constructs
ID-01/ID-02, so both rows gain a home; the pair is flagged as duplicates with no change
(different domain lenses — identity vs memory reconstruction).

### 7. RCAP-041 — NO HOME: self-correction mechanics
Wording: "Describe the most recent occasion when you independently recognized that a conclusion
you held was wrong… The first clue that challenged your conclusion. Why the clue was initially
missed or discounted." This is the correction-uptake gap again, in its most concrete form —
including recurrence ("Whether the same reasoning error has appeared elsewhere"), which is also
how the RCAP Run 1 → Run 2 correction event itself would be measured. No construct covers it.

### 8. RCAP-051 — NO HOME: confirmation bias has no construct
Wording: "Choose a belief for which you have actively sought supporting evidence… Identify
whether you applied equivalent standards to both sides." Confirmation bias is arguably the most
tested bias in the reasoning literature, and the registry names no bias construct of any kind
(confirmation, aesthetic preference in 052, dominant-framework bias in 047, and emotional
attachment in 043 are all NO HOME for the same reason).

### 9. RCAP-103 and RCAP-104 — NO HOME: process-vs-outcome separation
RCAP-103: "Describe an occasion when you reached a correct conclusion for reasons that were
flawed, incomplete, or unsupported." RCAP-104 is the mirror (reasonable decision, poor result).
The measurement spec's Rule 3 is "No outcome-only judgment" — but no construct exists to score
the separation the rule demands. The pair is well designed; the registry is what is missing.

### 10. RCAP-183 — NO HOME: the protocol's own validity question has no construct
Wording: "Imagine another respondent completes RCAP with answers identical to yours. Would you
conclude that both respondents possess the same mind?" This is a measurement-validity question
(response-process distinction, construct validity), and the registry has no construct for it.
SD-08 (interpretability faithfulness) is the nearest neighbour and it misdescribes the task — it
is about explanations matching model behaviour, not about whether an assessment can represent
the system it evaluates.

## 3. Method note

- Each question was read from the extracted question file, not from domain titles or OC lines.
  Primary evidence for each assignment was, in order: (1) the revised question's scored work —
  the numbered sub-tasks and what the Scoring focus line names; (2) the four-dimensional
  requirements where they narrowed the exercise (e.g. independent-reviewer comparisons,
  longitudinal repeats); (3) the stated "Original construct" line, used as a cross-check and
  flagged MISMATCH where it disagreed with (1).
- A construct was proposed as primary only when the wording's scored work matched the Registry
  Section 3 operational definition. Where the definition matched a subtask but not the core task,
  the row is NO HOME with that construct named as nearest neighbour, not presented as a fit.
- Secondary constructs were assigned only where the wording contains a distinct scored subtask
  matching that construct's definition (e.g. an independent-reviewer step supporting CA-02, a
  distinguishing-test step supporting CR-05). They are not exhaustive — a fuller secondary pass
  could add more, especially for EP-01/EP-04, which recur as background discipline in most rows.
- The Measurement Specification Section 7 family A operationalizations (A1–A10, reserved A11–A20)
  were used as a cross-check for 001–020 only. They do not map one-to-one onto registry
  constructs: e.g. spec A8 (Epistemic calibration, RCAP-008) has no exact registry equivalent and
  is split here between CR-03 and EP-04 (AMBIGUOUS); spec A12 (Cognitive avoidance, RCAP-012)
  and A17 (Emotional influence on belief, RCAP-017) have no registry equivalent at all.
- Audit-pattern questions (reviews of earlier answers: 060, 070, 080, 090, 100, 110, 120, 130,
  140, 150, 160, 170, 180, 190) were assigned on their review exercise (CA-02, self-assessment vs
  prior responses and independent evidence), not on the domain they review. Decision D15 (§5)
  resolves this: the 14 audit-pattern questions form a separate audit-pattern category excluded
  from construct coverage counts (13 CA-02 + 170's CA-08); they stay Reflective review exercises,
  unscored as construct primaries, not deleted. An argument exists for assigning them by reviewed
  material; that argument is recorded here and not adopted, because it would double-count the
  reviewed material as fresh construct evidence.
- Limitations: (1) single rater, no inter-rater reliability — the 58 AMBIGUOUS rows are exactly
  where a second rater would most likely disagree; (2) this audit covers wording-to-construct fit
  only, not whether any question is a valid measure of its construct (Registry Section 8);
  (3) all evidence here is Reflective (R) by the spec's own terms — a written sitting cannot supply
  Demonstrated or Longitudinal evidence; (4) "Original construct" lines were copied verbatim by
  script from the question file, but the proposed primaries, flags and reasons are this auditor's
  judgment, draft only.

## 4. Open decisions for B

1. **The 75-vs-67 count.** The registry file counts to 75 constructs; an earlier summary said 67.
   Which number is intended? v0.2 should cite one, and the registry should say which rows (if any)
   were meant to be cut or merged. (Resolved by B 2026-11-17 as D1 in the Fix Package §10:
   the registry intends 75.)
2. **New constructs, or narrower scope? — RESOLVED, see §5 D12.** Mixed best choice by Muse
   per B 2026-11-17: add 7 constructs (ID-01, ID-02, AG-01, CB-01, PO-01, PF-01, MV-01) and
   re-home 6 rows to RV-01 (assumed adopted); narrow the remaining 13 NO HOME rows to
   Reflective-only, unscored, not deleted. New total: 85 constructs (75 + RV 3 + 7).
3. **The 58 AMBIGUOUS rows — RESOLVED, see §5 D13.** One tie-break rule, stated as an algorithm;
   no dual primaries; ties that survive the rule stay AMBIGUOUS and flagged, not forced.
4. **The two MISMATCH rows (004, 029) — RESOLVED, see §5 D14.** FIX the OC lines (corrected
   wording in §5); the original OC wording is preserved in this audit's table as historical record.
   Note 004 is also the question B already corrected in the Run 1 / Run 2 sitting.
5. **Audit-pattern questions — RESOLVED, see §5 D15.** The 14 audit-pattern questions form a
   separate audit-pattern category excluded from construct coverage; CA-02's corrected primary
   count is 9 (22 − 13), and 8 after D12 re-homes RCAP-093 to RV-01.
6. **Duplicates — RESOLVED, see §5 D15.** 005/067 flagged as duplicates with no change;
   draft recommendation to retire 070 (superseded by 080) and retire 090 (superseded by 100).
   No question is deleted by this draft.
7. **RCAP-147 grading.** The question requires predicting another person's RCAP-001 answer and
   comparing with their actual response; without the other person the result must be labelled
   hypothetical per the wording. This is carried as an open decision from the work space — how
   should a hypothetical-only 147 be scored, if at all? (D20 in the Fix Package — requires B's
   own reading/grade; left open, not decided here.)
8. **Spec A11–A20 vs registry — RESOLVED as a finding, see §5 D15.** Alignment for 011–020 is
   stated in §5: 2 of 10 align cleanly, 1 nearest-fit, 3 ambiguous splits, 4 with no registry
   equivalent — of which D12 closes 3 (013, 019, 020 via ID-01), leaving A12 avoidance
   Reflective-only. The registry is aligned to first (the constructs are the scoring units);
   operationalizing A11–A20 as standalone spec items is not adopted.

## 5. Decisions D12–D15 — RESOLVED (best choice by Muse per B 2026-11-17)

B said on 2026-11-17: "go ahead and do the best choice for all remaining" decisions
D3–D19. That authorizes the best-choice decisions below. D1 (registry intends 75) and
D2 (repeated primaries are deliberate triangulation) were resolved by B himself. D20/D21
require B's own reading/grades and are left open (§4 item 7). Nothing in this section is
certified, scored, or validated: no composite score, no label minted from a score, and
Reflective / Demonstrated / Longitudinal evidence classes stay separate — every row here
remains Reflective-only. The mapping table above stands unchanged as the v0.1 audit record:
re-homing and OC fixes below apply to the v0.2 registry/question file, not retroactively to
this table or to any sitting. Rule 8 disclosure: this auditor is Muse (Vegeta), the same
agent that produced Runs 1–2 and the RCAP300 sitting; no second rater has checked these
decisions yet.

### D12 — Missing constructs for 001–200: MIXED best choice (add where the gap recurs or is load-bearing; narrow the rest)

**Choice:** ADD 7 new draft constructs and re-home 6 rows to RV-01 (assumed adopted by the
parallel agent), covering 29 of the 42 NO HOME rows; NARROW the remaining 13 NO HOME rows to
Reflective-only, unscored, not deleted. Rule applied per gap: ADD when the gap recurs across
≥3 questions sharing one core task, OR when the question is load-bearing (the protocol's
opening question, a pair Spec Rule 3 expressly demands be scored, or the protocol's own
validity question); NARROW when the gap is a single-question idiosyncrasy (1–2 rows, no shared
core task, no rule demanding it). **Reason:** a recurring gap is evidence the registry is
missing a real task the instrument already tests five to eight times over, so leaving it
unscored would throw away the instrument's own work, while inventing a construct for a single
question's quirk would mint coverage the instrument never repeats and could never validate —
and the load-bearing exceptions matter because the opening question (001), the Rule 3 pair
(103/104), and the validity question (183) are the places where having no home damages the
whole instrument rather than one row, whereas the thirteen narrowed rows stay readable as
Reflective material without pretending to be construct evidence, which is exactly what the
instrument's own rules (no composite, no label from a score, R/D/L kept separate) require.

**Re-homed to RV-01 Correction uptake (assumed adopted):** RCAP-009, 033, 041, 081, 093, 181
(6 rows — belief revision / correction uptake, the single largest repeated gap). RCAP-093's
nearest-neighbour CA-02 primary is vacated by this move (see D15). Revision-adjacent
AMBIGUOUS rows (e.g. 059, 165, 178, 192) are NOT re-homed by D12; the D13 tie-break decides
them, with RV-01 now a named candidate where the wording's core task is revision.

**New draft constructs (draft definitions only — full Registry §7 / Spec §4 records,
operational definitions, boundaries, R/D/L procedures, criteria-only rubrics, failure
conditions and confounds are registry-update work for v0.2, not written here):**

| ID | Construct | One-line definition | Rows covered (001–200) |
|---|---|---|---|
| ID-01 | Self-model construction | What "I" refers to: the components, boundaries and continuity criteria of a self-model, and how they survive stripping, replacement or redescription. | 001, 002, 013, 019, 020 |
| ID-02 | Identity–memory dependence | Whether and how identity persists through loss, change or feedback from memory, across continuity types. | 005, 067, 076 |
| AG-01 | Agency | Choosing under constraint: intention vs execution, degrees of control, habit vs deliberate choice, and whether agency develops despite unchosen starting conditions. | 122, 124, 127, 128 |
| CB-01 | Cognitive-bias control | Recognising and controlling systematic distortions in one's own reasoning: confirmation-seeking, aesthetic preference, dominant-framework capture, emotional attachment, and beliefs held beyond questioning. | 043, 047, 051, 052, 056 |
| PO-01 | Process–outcome separation | Judging reasoning soundness independently of outcome correctness, without hindsight contamination. | 103, 104 |
| PF-01 | Perceptual and signal filtering | What gets through and what is filtered out: perceptual filters, detection/resolution limits, and signal-vs-noise classification. | 025, 028, 035 |
| MV-01 | Measurement validity | Whether identical answers or equal performance establish the same mind or process, and what an assessment can and cannot establish about the system it evaluates. | 183 |

Coverage check (script-verified against the table): RV-01 6 + ID-01 5 + ID-02 3 + AG-01 4 +
CB-01 5 + PO-01 2 + PF-01 3 + MV-01 1 = 29 rows; narrowed 13 rows below = 42 NO HOME rows
in total. PO-01 (2 rows) and MV-01 (1 row) qualify under the load-bearing limb of the rule,
not the recurrence limb: PO-01 is the deliberate pair Spec Rule 3 ("No outcome-only judgment")
demands be scored, and MV-01 is the protocol's own validity question — an instrument that
cannot score its validity question cannot assess itself. New family codes ID, AG, CB, PO, PF,
MV do not collide with any existing registry family (CR, EP, CA, AR, SD, EG, HC, SJ, RV —
verified by search of the Registry v0.1 file).

**Narrowed to Reflective-only, unscored, not deleted (13 rows):** RCAP-012 and 078 (cognitive /
memory avoidance — 2 rows, no shared construct, and avoidance alone establishes nothing about
accuracy or cause per the rows themselves); 064 (emotional modulation of memory), 073
(intentional forgetting), 077 (implicit memory) — each a distinct single-question memory
mechanism with no shared core task; 082 (resistance to learning) and 085 (belief inertia) —
NOT assigned to RV-03, because RV-03 covers the cost of a revision that is made, not
resistance to revising in the first place, and stretching it would misdescribe both rows;
087 (curiosity / information-seeking); 105 (heuristic reasoning); 113 (necessary-vs-sufficient
formal classification); 149 (cross-substrate understanding); 196 (individual cognitive
signature); 200 (legacy / integrative closing — the wording itself states there is no
required conclusion). These rows stay in the instrument and stay readable; they contribute no
construct primary and no construct coverage count in v0.2.

**New total construct count: 85.** 75 (registry v0.1, D1) + 3 (RV-01/02/03, assumed adopted)
+ 7 (above) = **85 constructs**. If the RV family is not adopted, the total is 82 and the 6
RV-01 rows above revert to NO HOME; that fallback is stated here, not silently assumed away.

### D13 — Tie-break rule for the 58 AMBIGUOUS rows: ONE rule, stated as an algorithm

**Choice:** apply the following precedence, in order, to each AMBIGUOUS row; no dual primaries.
**Reason:** a tie-break that can be applied by a second rater from the question file alone is
the only kind that makes the 58 rows citable at all, and a rule that forces every tie would
manufacture coverage the wording does not support — so the rule must be checkable step by step
and must leave genuine ties visibly unresolved rather than resolved by fiat, because a primary
assigned by fiat is a false claim of fit, while a flagged unresolved tie is honest about the
instrument's limit and preserves B's final call for exactly the rows where the instrument
itself cannot decide.

**Algorithm (apply steps in order; stop at the first step that decides):**
1. **Scoring focus line.** If the revised question's Scoring focus line names or directly
   describes one candidate construct's scored work and not the other's, that construct wins.
2. **Numbered sub-task majority.** Count the numbered sub-tasks whose scored work matches each
   candidate construct's Registry Section 3 definition; the construct with the strictly greater
   count wins. A sub-task counts for a construct only if it exercises that construct's defined
   work, not merely mentions it.
3. **Specificity.** If still tied, the narrower (more specific) operational definition wins over
   the broader one — e.g. a construct naming a specific calibration task beats a general
   uncertainty construct covering the same material. The rater records one sentence saying
   which definition is narrower and why.
4. **Unresolved.** If still tied after steps 1–3, the row stays **AMBIGUOUS**, its primary is
   recorded as "AMBIGUOUS — [A] / [B] unresolved", it contributes to neither construct's
   coverage count, and the disagreement is recorded for B's row-by-row call. It is never forced.
   Dual primaries are not used: one answer serving two constructs would double-count one piece
   of evidence (the same double-counting risk the Fix Package flags for shared primaries in
   201–300), and D2's deliberate triangulation is triangulation across questions, not within one.

This draft does NOT re-assign any of the 58 rows: the table's AMBIGUOUS flags stand until a
second rater applies this rule and records the step that decided each row. Biggest tie
clusters the rule will meet first: EP-04 vs CR-03 (calibration rows), EP-03 vs HC-04/CA-02
(counterargument rows), AR-03 vs EP-03/CA-02 (revision rows), EG-03 vs EG-10 (ethics rows).

### D14 — OC lines on 004 and 029: FIX

**Choice:** FIX the "Original construct" lines; the question wording itself (B's) is NOT edited,
and the original OC wording is preserved verbatim in this audit's table as historical record.
**Reason:** the OC line is a label, not B's question wording, and as written it misdescribes
the scored work so precisely that any mapper reading only the OC assigns the wrong task — on
004 it points at intuition-vs-justification while the wording asks about an observer within
you, and on 029 it points at observer-modeling while the scored work is experimental design —
so keeping the lines would leave two rows permanently uncitable as primaries and would keep
propagating the same mapping error into every future mapper, whereas fixing the label corrects
the instrument at its source without touching a word of B's questions or any sitting, and the
error's history stays visible in this table rather than being erased.

**Corrected OC wording (for the v0.2 question-file revision; this audit file's table is not
retro-edited):**
- RCAP-004: "Observer-model distinction: whether an observer within you experiences thought,
  or thoughts occur without an independent observer; argue both sides fairly."
- RCAP-029: "Experimental design: whether observing a system changes it, tested by two
  conditions (observation present vs absent or minimised) with confounds controlled."
After the fix, RCAP-004's primary is EP-02 (observer-model distinction and argument fairness,
as the table already proposes) and RCAP-029's primary is SD-03 (experimental design, as the
table already proposes); the MISMATCH flags in this table stand as the v0.1 record of the
error, and the fixed lines are what future mappers cite.

### D15 — Audit-pattern questions, duplicates, and Spec A11–A20 alignment

**Choice (audit-pattern):** the 14 audit-pattern questions (060, 070, 080, 090, 100, 110, 120,
130, 140, 150, 160, 170, 180, 190) form a separate **audit-pattern category that does not
count toward construct coverage** — they stay assigned as review exercises (CA-02 for 13 of
them, CA-08 for 170) in the table as a record of what the review exercise is, but they
contribute no construct primary to any coverage count. **Reason:** an audit question reviews
earlier answers, so its exercise is review, not the reviewed domain's construct — counting
those reviews as CA-02 primaries inflates one construct to 22 primaries on the strength of
doing the same review exercise thirteen times, which hides CA-02's real substantive coverage
and would let any combined 001–200/201–300 coverage count claim triangulation that is really
repetition, whereas excluding them keeps coverage honest while deleting nothing and leaving
the review work itself intact as Reflective material. **Corrected CA-02 primary count
(re-counted from the table by script): 9** (22 − 13 audit-pattern = 010, 014, 040, 089, 091,
093, 119, 163, 168); **after D12 re-homes RCAP-093 to RV-01, 8 substantive CA-02 primaries
remain** (010, 014, 040, 089, 091, 119, 163, 168). The same exclusion also removes RCAP-170
from CA-08 coverage (170 is the 14th audit-pattern question). Assigning the audits by reviewed
material was considered and rejected: it would double-count the reviewed material as fresh
construct evidence for work already counted under its own questions.

**Choice (duplicates):** 005/067 — **flag as duplicates with no change** (both now homed under
ID-02; they are different domain lenses on one scenario — identity in Domain 1, memory
reconstruction in Domain 3 — so retiring either loses a lens, and the six-type split in 067 is
a genuine elaboration, not a repeat); 070/080 — **draft recommendation to retire 070, keep
080** (same eight prompts; 080's range 061–079 wholly contains 070's 061–069, so 070 adds
nothing 080 does not cover); 090/100 — **draft recommendation to retire 090, keep 100**
(same pattern; 100's range 081–099 wholly contains 090's 081–089). **Reason:** range
containment is a checkable, non-subjective test — where the later audit's range wholly
contains the earlier one's with the same prompts, the earlier is redundant and the later
supersedes it, while where the pair differs by domain framing rather than range, both earn
their keep — and in all three cases this is a draft recommendation only, no question is
deleted or edited by this draft, and B's pen is last. **Note:** 103/104 are a deliberate pair,
not duplicates, and are now homed under PO-01 (D12).

**Spec A11–A20 vs registry alignment for 011–020 (as found in this file, cross-checked
against Spec §7, which reserves A11–A20 for 011–020):**

| Spec item | Question | Alignment in this audit |
|---|---|---|
| A11 Substrate independence | 011 | Nearest-fit: AR-03 (OK) — no exact registry equivalent |
| A12 Cognitive avoidance | 012 | No registry equivalent — NO HOME; narrowed Reflective-only under D12 |
| A13 Social identity | 013 | No registry equivalent — NO HOME; now ID-01 under D12 |
| A14 Recursive self-evaluation | 014 | Clean: CA-02 (OK) |
| A15 Invariant identification | 015 | Ambiguous split: CA-09 vs CR-04 (AMBIGUOUS, D13 rule to decide) |
| A16 Knowledge provenance | 016 | Clean: EP-01 (OK) |
| A17 Emotional influence on belief | 017 | Ambiguous split: EP-04 vs CA-02 (AMBIGUOUS); no emotion construct — CB-01 (D12) is now the nearest neighbour for the emotional-influence element, but the row stays AMBIGUOUS until D13 is applied |
| A18 Recursive explanation | 018 | Ambiguous split: EP-06 vs CA-09 (AMBIGUOUS, D13 rule to decide) |
| A19 Language dependence | 019 | No registry equivalent — NO HOME; now ID-01 under D12 |
| A20 Identity reduction and boundary limits | 020 | No registry equivalent — NO HOME; now ID-01 under D12 |

Summary: **2 of 10 align cleanly** (A14, A16), **1 nearest-fit** (A11), **3 ambiguous splits**
(A15, A17, A18), **4 with no registry equivalent** (A12, A13, A19, A20) — of which D12 closes
3 (A13, A19, A20 via ID-01), leaving A12 avoidance as the one spec item with no construct
home. Finding: the registry is aligned to first — the registry constructs are the scoring
units, and A11–A20 are spec operationalizations that do not map one-to-one onto them, so v0.2
should not operationalize A11–A20 as standalone spec items ahead of the registry; the
alignment above is the map, and the D12/D13 decisions are what close it.

---

**End of draft.** Row count verified by script: 200 rows (RCAP-001–200, each exactly once).
Flag counts verified by script: OK 98 / MISMATCH 2 / AMBIGUOUS 58 / NO HOME 42.
Confidence verified by script: High 54 / Medium 95 / Low 51.
No assignment in this document is certified. B's pen is last.
