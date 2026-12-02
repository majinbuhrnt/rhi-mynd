# RCAP300 v0.2 — Stage 2 Summary (DRAFT)

*Coordinator's stage summary, 2026-11-17. This file records what was finished in
stage 2, what changed, and what still needs a human. Nothing here is final —
B's pen is last. No battery or pilot was run; no scores computed; no labels
minted; no construct certified as validated.*

## What was finished (all five remaining work items, in order)

1. **D12 construct records** — `RCAP300_v0.2_D12_Construct_Records_DRAFT.md`
   (19,313 words / 137,839 bytes). Full Registry §7 / Spec §4 records for
   ID-01, ID-02, AG-01, CB-01, PO-01, PF-01, MV-01. All DRAFT, not validated.
2. **D12 task-bank entries** — `RCAP300_v0.6_Task_Bank_D12_Entries_DRAFT.md`
   (3,223 words / 21,737 bytes). 7 entries in the v0.6 bank's format.
   Recorded as a supplement in bank §9; §3 entries untouched.
3. **D13 tie-break, first pass** — `RCAP300_v0.2_D13_Tiebreak_Resolution_DRAFT.md`
   (3,899 words / 25,679 bytes). All 58 AMBIGUOUS rows, each exactly once.
4. **001–200 triangulation** — `RCAP300_v0.3_Triangulation_001-200_DRAFT.md`
   (5,583 words / 35,361 bytes). Combined coverage table for all 85 constructs.
5. **Pilot pre-registration** — `RCAP300_v0.2_Pilot_Preregistration_DRAFT.md`
   (4,443 words / 27,814 bytes). Separate-set choice frozen; also frozen in
   battery draft §6.0.

Five new files total 36,461 words / 248,430 bytes (coordinator-verified by `wc`).

## Verified totals (re-counted by the coordinator from the files)

| Item | Total | How verified |
|---|---|---|
| Registry constructs, v0.2 draft | **85** (75 + RV 3 + D12 7) | Decisions D1, D4, D12 |
| Instrument questions, v0.2 draft | **308** (300 + 301 + 302–308) | Decisions D5, D6 |
| D12 records | 7 records, 23 rows homed (ID-01 5, ID-02 3, AG-01 4, CB-01 5, PO-01 2, PF-01 3, MV-01 1); 23 + 6 RV-01 + 13 narrowed = 42 NO HOME rows | Worker count, matches audit |
| Task bank, combined | **85 entries: Ready 19 / Needs development 48 / No objective task yet 18** (78 in bank §3 + 7 in D12 supplement) | 19+48+18 = 85 |
| D12 entries by status | PO-01 Ready; AG-01, CB-01, PF-01, MV-01 Needs development; ID-01, ID-02 No objective task yet | Supplement file |
| D13 AMBIGUOUS rows | **57 resolved / 1 still ambiguous (RCAP-154)** | `grep -c "^| RCAP-"` = 58 rows in the resolution file |
| D13 by deciding step | Step 1 Scoring focus 35; Step 2 sub-task majority 19; Step 3 specificity 3; Step 4 stays AMBIGUOUS 1 | Resolution file summary, checked against its table (one Step 1/Step 2 labelling slip on RCAP-095 was caught and fixed by the worker) |
| D13 primaries changed | **11** vs the audit's proposal (083, 092, 106, 109, 112, 125, 126, 133, 135, 142, 190) | Resolution file |
| Combined coverage | **333 primary assignments** (173 from 001–200 after D15 exclusion + 159 from 201–300 + 1 from RCAP-301) | Triangulation file, method stated |
| Constructs at/above 2-item bar | **82 of 85** | Triangulation file |
| Shortfall constructs | **3: RV-02 (0), RV-03 (1), MV-01 (1)**; plus SJ-05 substance flag (2 on paper, 1 focused) | Triangulation file |
| New draft questions proposed | **4: RCAP-309, 310, 311, 312**; 1 re-home proposed (089 → RV-03) | Triangulation file |
| If all adopted | Instrument **312** questions; combined primaries **337** | 308 + 4; 333 + 4 |
| Pilot set | **SEPARATE** (PB-001–PB-054), not a subset of the 108; no re-use, no pooling | Preregistration file + battery §6.0 |
| Protected files | Run 1, Run 2, RCAP300 run, Registry v0.1, Spec v0.1 — md5s unchanged after all stage-2 work | Coordinator re-verified |

## What changed vs the stage-1 package

- Task bank: 78 entries covering 78 of 85 constructs → **85 entries covering
  all 85** (supplement, not merged into §3).
- D13: 58 AMBIGUOUS rows → **1 AMBIGUOUS row (RCAP-154)** on first pass.
- Triangulation: 201–300 only, zero singletons → **combined 001–200 + 201–300,
  82 of 85 at the 2-item bar**.
- Pilot: open pre-registration detail → **frozen: separate set**.
- Instrument: 308 questions → **308, with 4 more drafted (309–312) awaiting B**.
- Decisions Log: R5 (001–200 triangulation) now RESOLVED as a v0.3 draft;
  new open cross-piece issue R9 (below).

## Cross-piece tensions — flagged, not silently resolved

- **R9 (new, OPEN): AG-01 / MV-01 sketch tension.** The D12 records file says
  AG-01 has no task sketch at all and MV-01's Demonstrated design is unresolved
  with no sketch deliberately offered. The D12 bank supplement specifies
  Needs-development tasks for both (10-scenario supplied-case task for AG-01;
  8-case underdetermination task for MV-01). A Needs-development specification
  is not a validated Demonstrated procedure, so this is not a direct
  contradiction — but the files disagree on whether a sketch exists. The records
  file's caution stands until a second reviewer or B rules. Do not cite AG-01
  or MV-01 as having a Demonstrated procedure until then.
- **089 re-home vs D13:** the triangulation draft proposes re-homing RCAP-089
  from CA-02 to RV-03. The D13 file's pair for 089 is CA-02/EP-04 — the re-home
  is *not* a D13 tie-break outcome, and the triangulation file discloses this.
  B rules on the re-home separately.
- **D13 vs triangulation shortfall:** the triangulation shortfall list (RV-02,
  RV-03, MV-01) is invariant to D13 outcomes — no new-construct count rests on
  an AMBIGUOUS row. The 57 D13 resolutions change 001–200 primaries for
  existing constructs, not the shortfall list.
- **Pilot pairs:** the pilot runs a half-scale 6-pair matched-pair *procedure
  test* only, because the full 12-pair contrast needs the ≥7-day separation; if
  that separation cannot be met, pairs are abandoned as pairs rather than
  shortened. A ≥3/6 revise-for-B-only flag in the pilot is a design-review
  flag only — never capture demonstrated.
- One worker's run recorded a failed exec (exit code 1) in its execution
  record; its counts were independently re-verified by the coordinator
  (58-row grep, file sizes by `wc`) and stand.

## What still needs a human

- **B's grades only:** D20 (RCAP-147 grade) and D21 (three answer-116
  predictions). Not decided by Muse, not touched in stage 2.
- **Second rater for D13:** all 58 rows need one; thinnest margins first
  (137, 083, 190, 154). No second-rater agreement is claimed for any row.
- **R9 ruling:** second reviewer or B on the AG-01/MV-01 sketch question.
- **RCAP-309–312 and the 089 re-home:** B's call to adopt, amend, or reject.
  Instrument stays 308 until he rules.
- **Appointments by B:** blind rater for the RCAP-164 self-grade; second
  examiner for the next sitting (or his written exception); item-bank author;
  independent domain experts for the pilot keys (B reviews every key).
- **Execution, still needing B's go-ahead:** a stranger for the battery's
  stranger arm (or his acceptance of that arm as `not run`); any pilot run; any
  objective-task pilot. The pilot pre-registration is frozen but the pilot is
  not authorised — D10 is a recommendation, not a go-ahead.
- **Follow-up drafting (not decisions):** full Registry §7 / Spec §4 reliability
  and validity requirements for the 7 D12 constructs (stated as unspecified in
  the records file); task-bank entries are a supplement, not yet merged into
  bank §3; applying D13 resolutions into the audit table with a second rater;
  001–200 triangulation toward the 2-item bar is a v0.3 draft, with the
  remaining shortfalls (RV-02, RV-03, MV-01) open until B rules on 309–312.

*End of stage-2 summary.*
