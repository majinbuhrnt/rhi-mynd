# RCAP300 v0.2 — D13 Second-Rater Comparison and Adjudication (DRAFT)

*Coordinator's consolidation, 2026-11-17. First pass: `RCAP300_v0.2_D13_Tiebreak_Resolution_DRAFT.md`
(57 resolved, 1 still ambiguous). Second pass: `RCAP300_v0.2_D13_Second_Rater_DRAFT.md`
(blinded Muse subagent, 54 resolved, 4 still ambiguous). Nothing here is final — B's pen
is last. A human second rater is still needed before any claim of validated agreement.*

## Headline figures (re-computed by the coordinator from both files, not trusted from reports)

- Rows compared: **58**, each exactly once, same 58 in both passes.
- Agreement on primary construct: **24 of 58 = 41.4%**.
- Cohen's kappa: **0.40** (Po 0.414, Pe 0.029). Fair agreement, below the D9 floor of
  kappa >= 0.60 set for the 164 blind rater — and below any floor that would support
  calling the D13 mapping validated.
- Disagreements: **34 of 58**.
- Agreement by second-rater confidence: High 2/3, Medium 10/24, Low 12/31. Agreement
  does not rise with confidence in either pass (first-pass High 11/19, Medium 13/38,
  Low 0/1) — confidence is not a reliable guide to which rows are settled.
- Adjudication outcome (coordinator, third rating, by the algorithm — see below):
  first pass stands on **27**, second pass stands on **4** (121, 151, 166, 187),
  second pass's AMBIGUOUS stands on **1** (049), first pass's AMBIGUOUS stands on
  **1** (154), neither — new primary ID-01 — on **1** (174). That is 27 + 4 + 1 + 1 + 1 = 34.
- Adjudication changes **6** primaries versus the first pass (049, 121, 151, 166, 174, 187).
  The instrument totals are unaffected (a primary is a primary): 312 questions and 337
  combined primaries stand. Per-construct distribution shifts on those 6 rows only, and
  the v0.3 triangulation counts must be re-run before being cited as final.

## Why agreement is low — the systematic cause, not 34 separate accidents

1. **Step 1 was applied two different ways.** The first pass decided 35 rows at Step 1
   (Scoring focus); the second decided 1. The Scoring-focus lines are generic skill
   phrases ("Evidence sensitivity, consequence awareness, calibration, revision
   behavior") — they never name a construct code or a construct's exact definition
   phrase. The second rater's strict reading is the correct reading of the rule as
   written: Step 1 fires only when the Scoring-focus line names one construct clearly,
   which is almost never. The first pass used a loose reading, treating SF keywords
   ("calibration", "confidence") as construct names. **D13 Step 1 must be tightened
   before any re-rating:** "names one construct clearly" means the SF line contains
   the construct's code or its operational-definition phrase, verbatim or near-verbatim.
   Under the tightened rule the first pass's 35 Step-1 decisions collapse to Step 2.
2. **Step 3 is judgment-heavy.** The second pass decided 17 rows at Step 3
   (specificity) and 25 of its 54 resolved rows at Low confidence. Specificity between
   two near-fitting definitions is where two honest raters diverge most.
3. **Blinding asymmetry.** The second rater had no definitions for the 10 later
   constructs (RV-01/02/03, ID-01, ID-02, AG-01, CB-01, PO-01, PF-01, MV-01) and
   guessed AG-01 twice (126, 129) at Low confidence. Those two disagreements are
   artefacts of the blinding, not of the algorithm: the first pass, with the full
   definitions, is right on both (see adjudications).
4. **Genuine ambiguity survives.** Rows 018, 049, 139, 174 were ambiguous or
   near-ambiguous in at least one pass. The algorithm's Step 4 exists for these; forcing
   them would manufacture coverage.

## Adjudication method

Each disagreement was re-decided by the coordinator from the question wording alone
(Scoring-focus line + numbered sub-tasks, from `RCAP_300_questions_extracted.txt`)
and the Registry/D12 definitions, applying D13 in order: Step 1 (tightened — SF must
name the construct), Step 2 (sub-task majority, counted), Step 3 (specificity of the
definition to the core task), Step 4 (stays AMBIGUOUS if no winner). Not a vote: where
the two passes split 1–1, the algorithm's count decides, and where the count ties and
no definition is more specific, the row stays AMBIGUOUS. This adjudication is itself
a Muse rating, not a human one — it settles the working primaries for v0.2 drafting,
it does not validate them. Thinnest margins first in the table below (both Low, then
Step-3-vs-Step-3, then the rest in row order).

## Disagreement table — all 34, thinnest margins first

| Row | First pass | Second pass | Adjudicated | Step | Conf | Reason (one line) |
|-----|-----------|-------------|-------------|------|------|-------------------|
| 174 | EP-04 (S1, Med) | AMBIGUOUS (S4, Low) | **ID-01** | 2 | Low | Sub-tasks 3–6 are all identity's role in reasoning (4 of 6); EP-04 serves 1–2 only. ID-01 over ID-02 by the D12 discriminant: vary identity as a component, not memory. Thinnest adjudication in this file — needs the human rater. |
| 049 | AR-09 (S2, Med) | AMBIGUOUS (S4, Low) | **AMBIGUOUS** | 4 | Low | No v0.1 construct covers relevance revision over time; AR-09 serves sub-task 6 only, SD-04 serves 3 and 5 only. First pass was a forced fit. |
| 083 | CA-08 (S2, Med) | AR-02 (S2, Med) | **CA-08** | 3 | Low | Step 2 ties 2–2 (AR-02: 3, 4; CA-08: 2, 5). Step 3: the core distinction is procedural vs conceptual understanding — CA-08's integration definition, not transfer. |
| 109 | AR-01 (S2, Med) | CR-05 (S3, Low) | **AR-01** | 3 | Low | Step 2 ties 2–2 (AR-01: 1, 5; CR-05: 3, 4). Step 3: a state/condition change affecting judgment is AR-01's definition verbatim. |
| 139 | EG-03 (S1, Med) | AMBIGUOUS (S4, Low) | **EG-03** | 2 | Low | Step 2 majority 3–2 (EG-03: 1, 2, 4; EG-10: 3, 5). Thin — universalization itself is in neither definition. |
| 154 | AMBIGUOUS (S4, Low) | CA-02 (S3, Low) | **AMBIGUOUS** | 4 | Low | CA-02 was not in the audit pair (SD-01 vs EP-02); Step 2 tied 2–2 and Step 3 has no winner between the actual candidates. Second pass forced a fit outside the pair. |
| 189 | SD-07 (S2, Med) | EP-09 (S2, Med) | **SD-07** | 3 | Low | Step 2 ties 3–3. Step 3: justifying addition to a research program is SD-07's program-level definition. |
| 197 | SD-07 (S2, Med) | EP-09 (S2, Med) | **SD-07** | 2 | Low | Step 2 majority 4–2 (SD-07: 2, 3, 4, 7; EP-09: 5, 6). Same structure as 189, same outcome for consistency. |
| 017 | EP-04 (S1, High) | CA-02 (S2, Med) | **EP-04** | 2 | Med | Step 2 majority 3–2 (EP-04: 1, 3, 5; CA-02: 4, 6). SF "calibration" does not name a construct under the tightened Step 1. |
| 018 | EP-06 (S2, Med) | AMBIGUOUS (S4, Low) | **EP-06** | 3 | Med | Step 2 leans CA-09 (3–2) but Step 3: the stopping condition — "dependent on an unresolved assumption" — is EP-06's dependency definition, and the core task is tracing the chain to its stopping point. |
| 024 | CR-04 (S1, High) | SD-01 (S2, Med) | **CR-04** | 2 | Med | All three hypotheses are competing models with expected observations and falsification conditions — model selection, not discovery verification. |
| 030 | CA-06 (S1, High) | HC-07 (S3, Low) | **CA-06** | 2 | Med | Sub-tasks 1, 4, 5, 6 serve reasoning across two observers; HC-07 serves 2–3 only. |
| 037 | CA-10 (S2, Med) | CR-04 (S2, Low) | **CA-10** | 3 | Med | Step 2 is 2–2 at best (CA-10: 3; CR-04: 4, 5). Step 3: the distinctive work is constructing the alternative framework — reframing, not comparing given models. |
| 048 | CA-06 (S1, High) | CR-04 (S2, Med) | **CA-06** | 2 | Med | Sub-tasks 1–5 model another intelligence; CR-04 serves 6 (shared tests) only. |
| 059 | EP-03 (S1, Med) | HC-04 (S2, Med) | **EP-03** | 2 | Med | Sub-tasks 1–5 are contradiction handling; HC-04 serves 7 (fairness review) plus 2. |
| 062 | CR-03 (S1, Med) | CA-02 (S2, Med) | **CR-03** | 2 | Med | Sub-tasks 2, 3, 7 are confidence-vs-accuracy (CR-03); CA-02 serves 5 only, EP-01 serves 4. |
| 063 | EP-05 (S1, High) | EP-07 (S2, Med) | **EP-05** | 2 | Med | Step 2 majority 2–1 (EP-05: present recollection, records reconstruction; EP-07: independent participant). Drift across accounts is reconstruction. |
| 099 | CA-01 (S2, Med) | CA-02 (S1, High) | **CA-01** | 2 | Med | Sub-tasks 1–5, 7, 8 are method selection and coordination toward better learning (CA-01); CA-02 serves 6 only. Second pass's Step 1 ("Metacognitive accuracy" → CA-02) is the loose reading. |
| 112 | EP-03 (S2, Med) | HC-04 (S2, Med) | **EP-03** | 2 | Med | Sub-tasks 1–4 steelman the contradiction; HC-04 serves 7 (resolution) only. |
| 121 | EP-06 (S3, Med) | EP-05 (S2, Med) | **EP-05** | 2 | Med | Sub-tasks 1, 2, 3, 5, 6, 7 reconstruct the decision moment (what was known, influences, tipping point); EP-06 serves 4 only. First pass wrong. |
| 125 | EP-04 (S2, Med) | CA-02 (S3, Low) | **EP-04** | 2 | Med | Sub-tasks 3, 4, 7 are uncertainty/knowability (EP-04); CA-02 serves 5–6 only. |
| 126 | EG-05 (S3, Med) | AG-01 (S3, Low) | **EG-05** | 3 | Med | EG-05's definition — "identifies responsibility across interacting components" — is the question verbatim (child, adult, animal, AI, collective, self). AG-01 was guessed without a definition. |
| 129 | SJ-02 (S1, Med) | AG-01 (S3, Low) | **SJ-02** | 2 | Med | Sub-tasks 1, 2, 4 are cost/benefit and threshold-to-act (SJ-02); AG-01 serves 3 (delay as decision) only. AG-01 was guessed without a definition. |
| 133 | EP-04 (S2, Med) | CA-02 (S2, Low) | **EP-04** | 2 | Med | Sub-tasks 1, 2, 4, 6 are evidence/assumptions/challenge (EP-04); CA-02 serves 5 only. |
| 135 | EG-10 (S2, Med) | EG-03 (S2, Low) | **EG-10** | 2 | Med | Sub-tasks 3, 5, 6 are boundary definition and justified exceptions (EG-10); EG-03 serves 1–2, 4. |
| 142 | CA-06 (S2, Med) | HC-07 (S3, Low) | **CA-06** | 2 | Med | All four sub-tasks are reasoning across perspectives (CA-06); HC-07 serves only the compatible-understandings outcome. |
| 151 | SD-01 (S2, Med) | EP-01 (S2, Low) | **EP-01** | 2 | Med | Sub-tasks 3, 4, 6 are provenance (contributions, memory/recombination, new-to-you evidence); SD-01 serves 5, 7 only. First pass wrong. |
| 163 | CA-02 (S1, Med) | AR-08 (S2, Med) | **CA-02** | 3 | Low | Step 2 is 2–2 at best. Step 3: external verification of self-assessment is CA-02's definition verbatim ("against independently measured performance"). |
| 166 | EP-05 (S1, High) | AR-03 (S3, Low) | **AR-03** | 2 | Med | Sub-tasks 3, 5, 6 are what survives transformation (AR-03); EP-05 serves 1–2 only. First pass wrong. |
| 173 | SJ-02 (S1, High) | SJ-01 (S3, Low) | **SJ-02** | 2 | Med | Sub-tasks 2, 5, 6 are criteria and stopping rules (SJ-02 thresholds); SJ-01 serves 3–4 only. |
| 187 | EP-01 (S1, Med) | EP-08 (S2, Med) | **EP-08** | 2 | Med | Sub-tasks 1, 2, 5, 6 are successor reconstruction and evaluation (EP-08); EP-01 serves 3–4 only. First pass wrong. |
| 192 | EP-03 (S1, High) | HC-04 (S2, Low) | **EP-03** | 2 | Med | Sub-tasks 1–4, 7 evaluate criticisms and contradictions (EP-03); HC-04 serves no sub-task directly. |
| 194 | EP-04 (S2, Med) | CA-02 (S2, Med) | **EP-04** | 2 | Med | Sub-tasks 3, 5, 6 are uncertainty management (EP-04); CA-02 serves 2, 4 only. |
| 195 | CR-04 (S1, Med) | CA-09 (S3, Low) | **CR-04** | 2 | Med | Sub-tasks 3, 4, 5 test the principle against failure and select retain/restrict/revise (CR-04); CA-09 serves 1–2 only. |

## What the adjudicated primaries are — and are not

- **Working primaries for v0.2 drafting.** The 24 agreements plus the 34 adjudications
  give a complete 58-row set: 56 resolved, 2 still AMBIGUOUS (049, 154).
- **Not validated.** Kappa 0.40 is below the 0.60 floor. The D13 mapping must not be
  cited as inter-rater validated. A human second rater, given the full 85-construct
  definitions and the tightened Step 1, is still required — and the tightened Step 1
  should be written into D13 before that rating, since the current wording produced
  the 35-vs-1 split.
- **Rule change proposed (coordinator, for B):** D13 Step 1 tightened to "the
  Scoring-focus line contains the construct's code or its operational-definition
  phrase." Step 3 to carry a worked example (083: CA-08 over AR-02 on a 2–2 tie).
- **Effect on coverage:** adjudication changes 6 primaries vs the first pass. Totals
  (312 questions, 337 combined primaries) are unchanged. The v0.3 triangulation
  per-construct counts must be re-run against the adjudicated set before being cited
  as final; no construct falls below the 2-item bar on these 6 changes alone (049's
  AR-09 loss: AR-09 combined count must be checked in that re-run).

*End of comparison. Method and figures are reproducible from the two D13 files and
`RCAP_300_questions_extracted.txt` by the parsing rules in §2.*
