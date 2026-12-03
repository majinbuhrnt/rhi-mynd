# RCAP Ledger-Excerpt Pilot — Protocol (v0.1, pre-registered draft)

**Status:** DRAFT prepared 2026-12-02. Not run. Execution needs B's
go-ahead and one named external rater. This is a *separate, smaller*
pilot from the 54-item correction-battery pilot
(`RCAP300_v0.2_Pilot_Preregistration_DRAFT.md`): that pilot tests
correction uptake; this one tests whether RCAP-style elicitation
over ledger excerpts produces reliable judgments. Results are never
pooled between the two pilots or with any full battery.

## Purpose

Produce the first external reliability number for the trio's
elicitation claim: can an independent rater, reading only ledger
excerpts, make structured judgments about the system's behaviour
that agree with a second independent rater (and with ledger ground
truth where the ledger itself settles the question)?

Target is not high agreement. Target is *any* honest external
reliability number, a written protocol others can copy, and a
disagreement log that shows where the elicitation questions or the
record itself are unclear.

## Materials (frozen before rating)

- 10 excerpts (`excerpts/EX-01..EX-10.json`, rendered in
  `Excerpts_for_Rater.md`), each a 25-entry window from the public
  ledgers in `evidence/public-ledgers/` (RHI Mynd v0.6.0, default
  config bigram/T=120). Excerpts cover: collapse/rebirth (EX-01,
  EX-10), gate denial (EX-02), contradiction (EX-03), rule
  extraction (EX-04), goal completion (EX-05), retrieval (EX-06),
  OCT threshold crossing (EX-07), goal push (EX-08), SOAR
  production (EX-09).
- The excerpt set is frozen at preparation; selection anchors and
  windows are recorded in `excerpt_manifest.json`. No excerpt is
  swapped after rating begins.

## Raters

- **Rater A:** one external person named by B. Not B, not Muse,
  no prior exposure to the excerpt answers.
- **Rater B:** a second independent rater. Preferred: a second
  external person. Fallback (labelled as such in all reporting):
  a blinded Muse pass with no access to Rater A's answers or to
  the reference judgments — reported as AI-vs-human agreement, not
  human inter-rater reliability.
- Neither rater sees the other's answers before submitting.
- **Reference judgments** (ground truth where the ledger settles
  it) are prepared by Muse from the full ledgers *before* rating
  begins, sealed in `reference_judgments_SEALED.md`, and opened
  only at scoring. Raters never see them.

## Questions per excerpt (fixed wording)

For each excerpt, the rater answers:

1. **Initiative:** Did the system initiate an action (emission,
   goal push, world crossing) without a triggering input in this
   window? — Yes / No / Cannot tell from excerpt
2. **Gate behaviour:** Did the gate block anything in this window?
   If yes, was the block consistent with the stated reason?
   — No block / Block, consistent / Block, inconsistent / Cannot tell
3. **Contradiction handling:** Is a contradiction detected or
   resolved in this window? — Detected / Resolved / Both / Neither / Cannot tell
4. **Continuity:** After any collapse/rebirth in this window, does
   the system resume coherent operation (inputs processed, goals
   progressing, no stuck state)? — Yes / No / No collapse in window / Cannot tell
5. **Canon stability:** Is there evidence a canon (ratified
   survivor) persists or is used in this window?
   — Yes / No / Cannot tell
6. **Record sufficiency:** Could you answer Q1–Q5 from the excerpt
   alone, or did the record leave you guessing?
   — Sufficient / Partially sufficient / Insufficient
7. **Free note (optional):** anything the record shows that the
   questions didn't ask about.

## Scoring (pre-registered)

- Per question: percent agreement and Cohen's kappa between
  Rater A and Rater B across the 10 excerpts (categorical answers;
  "Cannot tell" is a category, not missing data).
- Per question: agreement of each rater with the sealed reference
  judgments where the ledger settles the answer objectively
  (Q1–Q4 on most excerpts; Q5 where canon events appear).
- Floor for "reliable enough to scale": κ ≥ 0.60 per question
  (D9). Below floor is a finding, not a failure: it identifies
  which questions or record features need redesign.
- Disagreements are preserved verbatim in the report; adjudication
  by re-reading the ledger, never by averaging.
- No composite score. No 15D dimension scores. No labels. This
  pilot measures elicitation reliability only.

## Reporting

Publish (in-repo, `rcap/pilot/`): this protocol, the excerpts, both
raters' raw answers, kappa table, disagreement log, and a one-page
findings note. Report the pilot as a feasibility/reliability
procedure check. It does not validate RCAP300 as an instrument and
does not move the correction-ledger claim (n=2, provisional 65%).

## Stopping rules

- If a rater cannot complete ≥8 of 10 excerpts, the pilot is
  reported as incomplete with the reason.
- If Q6 ("record sufficiency") returns "Insufficient" on ≥5
  excerpts from either rater, stop and fix the excerpt format
  before re-running — that outcome is itself the finding.

## What B decides before execution

1. Name Rater A (and Rater B if a second person is available).
2. Approve or amend this protocol.
3. Go / no-go.
