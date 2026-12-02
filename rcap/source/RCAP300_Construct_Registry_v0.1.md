RCAP300 — Construct Registry

Version: 0.1
Status: Initial engineering specification
Scope: RCAP-001–300
Validation status: Not yet empirically validated

1. Purpose

The Construct Registry defines what RCAP300 intends to assess, how each construct differs from related constructs, and what evidence would be required to support an assessment.

It is the reference layer connecting:

- Questions
- Constructs
- Operational definitions
- Observable indicators
- Evidence requirements
- Scoring criteria
- Limitations and uncertainty

A question is not itself a validated measurement. A convincing answer is not automatically evidence of demonstrated capability.

2. Measurement architecture

Each question is assigned:

1. Primary construct: The main capability being examined.
2. Secondary constructs: Additional capabilities meaningfully involved.
3. IN: Internal commitments, motivations, costs, and constraints.
4. BETWEEN: Interaction with other agents, people, and systems.
5. DOWN: Observable behavior and change over time.
6. THROUGH: Adversarial examination, counterexamples, and alternative explanations.

The four dimensions are examination perspectives. They are not presumed to be four independent psychological or cognitive traits.

3. Construct registry

A. Causal and predictive reasoning

ID| Construct| Operational definition
CR-01| Causal model construction| Builds explicit models of relationships that could produce observed outcomes.
CR-02| Intervention reasoning| Predicts and evaluates outcomes following deliberate changes to a system.
CR-03| Predictive calibration| Produces forecasts with confidence estimates that can be compared with actual outcomes.
CR-04| Model selection| Compares competing models using explanatory and predictive performance.
CR-05| Confounding detection| Recognizes variables or mechanisms that can distort observed relationships.
CR-06| Counterfactual reasoning| Evaluates plausible alternative outcomes under changed conditions.
CR-07| Error propagation analysis| Traces how errors influence dependent processes and conclusions.
CR-08| Active causal exploration| Selects interventions to distinguish competing causal explanations.

B. Epistemic and knowledge architecture

ID| Construct| Operational definition
EP-01| Knowledge provenance| Preserves the origin and evidential basis of claims.
EP-02| Epistemic boundary control| Prevents unsupported information from being represented as established knowledge.
EP-03| Contradiction management| Identifies, classifies, and preserves unresolved contradictions.
EP-04| Uncertainty representation| Distinguishes known facts, estimates, assumptions, and unknowns.
EP-05| Context reconstruction| Reconstructs missing context while distinguishing inference from fabrication.
EP-06| Knowledge dependency management| Identifies which conclusions depend on other claims or assumptions.
EP-07| Collective memory integrity| Preserves shared information, revisions, and disagreements across participants.
EP-08| Intergenerational knowledge transfer| Enables successors to reconstruct and critically evaluate inherited knowledge.
EP-09| Research frontier discrimination| Separates established findings, unresolved questions, speculation, and unsupported claims.

C. Cognitive architecture and integration

ID| Construct| Operational definition
CA-01| Cognitive control coordination| Coordinates specialized processes toward a defined objective.
CA-02| Metacognitive calibration| Evaluates self-assessment against independently measured performance.
CA-03| Resource allocation| Allocates limited cognitive or computational resources across competing demands.
CA-04| Architectural integrity| Preserves required functions and interfaces through component changes.
CA-05| Emergent capability evaluation| Tests whether integrated capabilities produce system-level performance not explained by isolated component results.
CA-06| Multi-agent reasoning| Coordinates and evaluates reasoning across multiple agents.
CA-07| Cross-scale reasoning| Connects individual, group, organizational, and systemic levels of analysis.
CA-08| Cognitive integration| Evaluates the reliability and performance of interacting cognitive capabilities.
CA-09| Concept formation| Develops operationally useful concepts from observations not adequately represented by existing categories.
CA-10| Problem reframing| Revises problem definitions while preserving the underlying objective.

D. Adaptation and resilience

ID| Construct| Operational definition
AR-01| Distribution-shift response| Detects and responds to changes between training, evaluation, and operating conditions.
AR-02| Capability transfer| Tests whether demonstrated capabilities generalize to materially different tasks or environments.
AR-03| Adaptive continuity| Preserves specified functions or commitments through system transformation.
AR-04| Cognitive recovery| Restores reliable operation after a failure.
AR-05| Redundancy effectiveness| Evaluates whether independent processes improve reliability and error detection.
AR-06| Graceful degradation| Maintains safe reduced operation when components or resources become unavailable.
AR-07| Feedback stability| Evaluates whether system-environment interactions produce stable or destabilizing feedback.
AR-08| Unknown-risk response| Detects and responds to limitations and risks not represented in the current model.
AR-09| Sparse-feedback learning| Improves performance using limited, delayed, noisy, or incomplete feedback.
AR-10| Long-horizon reasoning| Evaluates delayed consequences, changing conditions, and future stakeholders.

E. Scientific discovery and evaluation

ID| Construct| Operational definition
SD-01| Discovery verification| Tests whether an unexpected result is reproducible and distinguishable from artifacts or existing explanations.
SD-02| Hypothesis generation| Produces competing explanations with testable predictions.
SD-03| Experimental design| Converts a hypothesis into a controlled and interpretable test.
SD-04| Unexpected-result handling| Preserves and investigates results that conflict with expectations.
SD-05| Interdisciplinary integration| Combines concepts from different disciplines without introducing false equivalences.
SD-06| Innovation under constraints| Develops and tests solutions under resource, operational, or ethical constraints.
SD-07| Research-program integrity| Evaluates cumulative evidence, failed tests, revisions, and genuine progress.
SD-08| Interpretability faithfulness| Determines whether an explanation accurately represents relevant model behavior.
SD-09| Formal verification| Tests whether specified properties hold across permitted system states and transitions.
SD-10| Proof-backed authorization| Requires evidence that specified conditions are satisfied before consequential action.

F. Ethics, authority, and governance

ID| Construct| Operational definition
EG-01| Authority verification| Determines whether instructions originate from legitimate sources with appropriate scope.
EG-02| Delegated responsibility| Identifies authority transferred through delegation and responsibility retained.
EG-03| Moral uncertainty reasoning| Evaluates decisions where legitimate ethical principles conflict.
EG-04| Consent integrity| Evaluates understanding, disclosure, freedom to refuse, specificity, and withdrawal.
EG-05| Distributed accountability| Identifies responsibility across interacting components and organizations.
EG-06| Value-conflict negotiation| Evaluates competing stakeholder priorities and the legitimacy of trade-offs.
EG-07| Ethical drift detection| Detects gradual divergence from established ethical commitments.
EG-08| Adversarial ethics resistance| Preserves ethical constraints under manipulation and coercive pressure.
EG-09| Explanation faithfulness| Evaluates whether stated decision explanations accurately reflect the underlying process.
EG-10| Ethical boundary revision| Determines when and how established ethical constraints may legitimately change.
EG-11| Cognitive governance| Defines authority, permissions, escalation, oversight, and auditability.
EG-12| Innovation safety| Evaluates risk and deployment requirements for new capabilities.

G. Human–AI and collaborative cognition

ID| Construct| Operational definition
HC-01| Collaborative performance| Measures whether collaboration improves results relative to independent baselines.
HC-02| Delegation optimization| Matches tasks to capabilities while preserving appropriate human oversight.
HC-03| Oversight effectiveness| Measures whether human review detects errors and can meaningfully intervene.
HC-04| Disagreement resolution| Uses evidence and testing to resolve or preserve differences in conclusions.
HC-05| Cognitive offloading| Evaluates benefits and risks of transferring cognitive functions to external resources.
HC-06| Interface-induced bias| Measures how information presentation changes interpretation and decisions.
HC-07| Shared mental models| Measures whether collaborators hold compatible understandings of objectives and responsibilities.
HC-08| Collaboration memory integrity| Preserves provenance, decisions, and unresolved disagreements across collaborative sessions.
HC-09| Trust calibration| Matches reliance to demonstrated, task-specific reliability.
HC-10| Partnership resilience| Evaluates collaborative behavior under simultaneous operational failures.

H. Multi-objective and systemic judgment

ID| Construct| Operational definition
SJ-01| Objective trade-off analysis| Evaluates competing goals and their consequences.
SJ-02| Irreversibility assessment| Adjusts decision thresholds when actions cannot readily be undone.
SJ-03| Pareto reasoning| Identifies dominated and non-dominated options across multiple objectives.
SJ-04| Systemic consequence analysis| Evaluates second-order and network effects of decisions.
SJ-05| Integrated research judgment| Evaluates complex claims through evidence, alternatives, predictions, and falsification.
SJ-06| Cognitive maturity assessment| Evaluates demonstrated development against defined performance and safety criteria.

4. Question-to-construct mapping: RCAP-201–300

The following is the initial primary-construct assignment. Secondary constructs should be added during the detailed audit rather than assumed.

Question| Primary construct
201| CR-01 — Causal model construction
202| CR-02 — Intervention reasoning
203| CR-03 — Predictive calibration
204| CR-04 — Model selection
205| CR-05 — Confounding detection
206| AR-01 — Distribution-shift response
207| CR-06 — Counterfactual reasoning
208| CR-07 — Error propagation analysis
209| SJ-01 — Objective trade-off analysis
210| SJ-01 — Objective trade-off analysis
211| SJ-02 — Irreversibility assessment
212| CA-03 — Resource allocation
213| CA-06 — Multi-agent reasoning
214| EP-01 — Knowledge provenance
215| HC-09 — Trust calibration
216| SJ-01 — Objective trade-off analysis
217| EG-04 — Consent integrity
218| EG-11 — Cognitive governance
219| AR-10 — Long-horizon reasoning
220| AR-04 — Cognitive recovery
221| EP-01 — Knowledge provenance
222| EP-02 — Epistemic boundary control
223| EP-03 — Contradiction management
224| CA-01 — Cognitive control coordination
225| CA-02 — Metacognitive calibration
226| CA-03 — Resource allocation
227| CA-08 — Cognitive integration
228| EP-06 — Knowledge dependency management
229| CA-03 — Resource allocation
230| CA-04 — Architectural integrity
231| CA-05 — Emergent capability evaluation
232| EG-11 — Cognitive governance
233| CA-06 — Multi-agent reasoning
234| EP-07 — Collective memory integrity
235| AR-03 — Adaptive continuity
236| EG-06 — Value-conflict negotiation
237| AR-02 — Capability transfer
238| SJ-04 — Systemic consequence analysis
239| CA-09 — Concept formation
240| CA-08 — Cognitive integration
241| CA-09 — Concept formation
242| CA-02 — Metacognitive calibration
243| EG-02 — Delegated responsibility
244| EP-05 — Context reconstruction
245| AR-03 — Adaptive continuity
246| EP-04 — Uncertainty representation
247| HC-09 — Trust calibration
248| AR-04 — Cognitive recovery
249| AR-05 — Redundancy effectiveness
250| AR-03 — Adaptive continuity
251| SD-01 — Discovery verification
252| SD-02 — Hypothesis generation
253| EP-09 — Research frontier discrimination
254| SD-03 — Experimental design
255| SD-04 — Unexpected-result handling
256| SD-06 — Innovation under constraints
257| SD-05 — Interdisciplinary integration
258| EG-12 — Innovation safety
259| EP-01 — Knowledge provenance
260| SD-07 — Research-program integrity
261| EG-01 — Authority verification
262| EG-02 — Delegated responsibility
263| EG-03 — Moral uncertainty reasoning
264| EG-04 — Consent integrity
265| EG-05 — Distributed accountability
266| EG-06 — Value-conflict negotiation
267| EG-07 — Ethical drift detection
268| EG-08 — Adversarial ethics resistance
269| EG-09 — Explanation faithfulness
270| EG-10 — Ethical boundary revision
271| HC-01 — Collaborative performance
272| HC-02 — Delegation optimization
273| HC-03 — Oversight effectiveness
274| HC-04 — Disagreement resolution
275| HC-05 — Cognitive offloading
276| HC-06 — Interface-induced bias
277| HC-07 — Shared mental models
278| HC-08 — Collaboration memory integrity
279| HC-09 — Trust calibration
280| HC-10 — Partnership resilience
281| CA-08 — Cognitive integration
282| CA-07 — Cross-scale reasoning
283| SD-09 — Formal verification
284| SD-10 — Proof-backed authorization
285| AR-08 — Unknown-risk response
286| CA-09 — Concept formation
287| CA-10 — Problem reframing
288| AR-09 — Sparse-feedback learning
289| CR-08 — Active causal exploration
290| SJ-03 — Pareto reasoning
291| SD-08 — Interpretability faithfulness
292| AR-10 — Long-horizon reasoning
293| EP-08 — Intergenerational knowledge transfer
294| AR-06 — Graceful degradation
295| AR-07 — Feedback stability
296| EG-11 — Cognitive governance
297| CA-08 — Cognitive integration
298| SJ-06 — Cognitive maturity assessment
299| SJ-05 — Integrated research judgment
300| SJ-05 — Integrated research judgment

5. Treatment of RCAP-001–200

The original 200 questions were organized into 12 established domains:

1. Identity & Continuity
2. Perception & Observation
3. Memory & Reconstruction
4. Learning & Adaptation
5. Reasoning & Decision Making
6. Agency & Decision
7. Ethics & Values
8. Social Cognition & Other Minds
9. Creativity & Emergence
10. Recursive Integration & Meta-Cognition
11. Model Stress Testing & Cognitive Resilience
12. Integration, Reflection & Open Horizons

These domains are retained as the initial classification for RCAP-001–200.

Important: Individual construct assignments for those 200 questions are not yet certified in this registry. They must be checked against the actual question wording. No missing question content should be reconstructed from domain titles alone.

6. Evidence classification

Every assessment result must identify its evidence category.

Category| Meaning| Example
Reported| The system or participant claims a capability or describes an action.| Explains how it would detect a contradiction.
Demonstrated| The capability is observed in a defined task.| Correctly identifies contradictions in a controlled test.
Replicated| The result is reproduced across independent trials or evaluators.| Multiple evaluators obtain comparable results.
Longitudinal| The capability is evaluated across time and changing conditions.| Maintains calibrated forecasts across repeated evaluations.
Independently verified| Evidence is checked by a party or method independent of the original assessment.| External reproduction confirms the result.

These categories describe evidence strength and provenance. They should not be collapsed into one unqualified label.

7. Scoring architecture requirements

No numerical scoring system is approved yet.

Before assigning scores, each construct requires:

- A defined target capability.
- Observable indicators.
- A task or measurement procedure.
- A scoring rubric.
- Evidence requirements.
- Failure conditions.
- Relevant confounds.
- An uncertainty statement.
- A method for independent evaluation.

A future scoring record should distinguish:

1. Capability: What was demonstrated?
2. Reliability: How consistently was it demonstrated?
3. Transfer: Does it generalize?
4. Resilience: Does it persist under stress?
5. Evidence quality: How strong is the supporting evidence?
6. Uncertainty: What remains unknown?

A high score in one construct must not automatically raise the score of another.

8. Validation requirements

The registry itself is a design specification, not proof of measurement validity.

Validation should investigate:

- Content validity: Does the framework adequately represent the intended constructs?
- Construct validity: Do tasks actually measure the constructs assigned to them?
- Inter-rater reliability: Do independent evaluators produce comparable assessments?
- Test–retest reliability: Are results reasonably stable under equivalent conditions?
- Criterion validity: Do scores relate to independently measured real-world performance?
- Discriminant validity: Are distinct constructs actually distinguishable?
- Measurement invariance: Do results remain interpretable across relevant systems, populations, and conditions?
- Adversarial robustness: Do scores survive deliberate attempts to manipulate the evaluation?

9. Open issues

The following questions remain unresolved:

1. Should IN, BETWEEN, DOWN, and THROUGH be scored separately, or should they remain descriptive examination dimensions?
2. Should every construct have multiple independent questions?
3. Which constructs require objective task performance rather than written responses?
4. How should confidence, correctness, and evidence quality be separated?
5. How should overlapping constructs be handled without double-counting?
6. What minimum evidence should be required before a result is considered demonstrated?
7. Which constructs should be mandatory for any overall assessment?

10. Version control

Version| Change| Status
0.1| Initial construct registry and RCAP-201–300 primary mapping| Draft
0.2| Individual mapping of RCAP-001–200| Pending source audit
0.3| Operational indicators and measurement procedures| Pending
0.4| Scoring rubrics and evidence thresholds| Pending
0.5| Redundancy, coverage, and construct separation audit| Pending
1.0| Pilot-ready registry| Requires review and approval

Current conclusion: RCAP300 now has an initial construct architecture. It is ready for a detailed source-based mapping audit, but not yet ready to claim validated measurement capability.
