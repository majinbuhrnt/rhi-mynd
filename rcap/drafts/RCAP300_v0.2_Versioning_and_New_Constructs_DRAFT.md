# RCAP300 v0.2 — Versioning and New Constructs (DRAFT)

**Status:** DRAFT only. Nothing here is final. B is boss; his pen is last.

**Date:** 2026-11-17

**Scope:** This draft covers two items from the v0.2 fix package:

1. The version-track collision between the Registry and the Measurement Specification, and the construct-count question.
2. Three new constructs proposed in RCAP300 answer 189 (correction uptake, silence/refusal, revision cost), plus the RCAP-301 question proposed in answer 197.

**What this document is not:**

- It does not edit, replace, or supersede any v0.1 file. The following files are untouched:
  - `~/workspace/rcap-run/RCAP-200_Run_Vegeta_Muse_2026-11-03.md`
  - `~/workspace/rcap-run/RCAP-200_Run2_Vegeta_Muse_2026-11-03.md`
  - `~/workspace/rcap300/RCAP300_Run_Vegeta_Muse_2026-11-17.md`
  - `~/workspace/rcap300/RCAP300_Construct_Registry_v0.1.md`
  - `~/workspace/rcap300/RCAP300_Measurement_Specification_v0.1.md`
- It contains no numerical scoring, no composite score, and no label minted from a score. Registry v0.1 §7 approves no numerical scoring system yet; this draft does not change that.
- It makes no consciousness, personhood, or universal-intelligence claims. Per the Measurement Specification §10 and the RCAP300 sitting's own limitation, a sitting result does not by itself establish any of those.
- Reflective, Demonstrated, and Longitudinal evidence classes are kept separate throughout. A single sitting can supply Reflective evidence only; Demonstrated evidence needs controlled tasks and Longitudinal evidence needs repeated measurement over intervals, neither of which a single sitting supplies.

**Sources read in full for this draft:** Registry v0.1, Measurement Specification v0.1, Primary Mapping Audit (DRAFT), and RCAP300 run answers 188, 189, 197, 198 plus the Post-Run Note. No questions were re-answered. Headline findings only were taken from the run.

---

## 1. Verified counts (re-counted from the files, 2026-11-17)

Counts below were re-counted by direct pattern match against the saved files, not cited from memory.

### 1.1 Registry construct table

| Family | Constructs | Count |
|---|---|---|
| CR — Causal and predictive reasoning | CR-01–CR-08 | 8 |
| EP — Epistemic and knowledge architecture | EP-01–EP-09 | 9 |
| CA — Cognitive architecture and integration | CA-01–CA-10 | 10 |
| AR — Adaptation and resilience | AR-01–AR-10 | 10 |
| SD — Scientific discovery and evaluation | SD-01–SD-10 | 10 |
| EG — Ethics, authority, and governance | EG-01–EG-12 | 12 |
| HC — Human–AI and collaborative cognition | HC-01–HC-10 | 10 |
| SJ — Multi-objective and systemic judgment | SJ-01–SJ-06 | 6 |
| **Total** | | **75** |

Method: counted lines matching `^(CR|EP|CA|AR|SD|EG|HC|SJ)-[0-9]` in `RCAP300_Construct_Registry_v0.1.md`, per family and in total. Total = 75.

### 1.2 Primary mapping, RCAP-201–300

- Mapping rows: **100** (questions 201–300, each exactly one row; row 300 included).
- Distribution of primary assignments: **59 constructs with 1 primary question, 8 with 2, 7 with 3, 1 with 4.**
- Check: 59×1 + 8×2 + 7×3 + 1×4 = 59 + 16 + 21 + 4 = 100. Matches the 100 rows.
- Every one of the 75 constructs appears at least once as a primary construct in 201–300. No orphan constructs in the primary mapping.
- The construct with 4 primary questions is CA-08 Cognitive integration (227, 240, 281, 297). The 7 triples are AR-03, CA-03, CA-09, EG-11, EP-01, HC-09, SJ-01.
- Two whole families have no repeated primary in 201–300: CR (all 8 singletons) and SD (all 10 singletons). HC has 9 of 10 singletons; EP has 8 of 9.

### 1.3 The 67 figure

- The figure **67 does not appear in either v0.1 file** as a construct count. (The only match for the digits "67" in the registry is inside "267", the question number for EG-07.) The 67 was Muse's summary error, already corrected in the mapping audit and in the RCAP300 Post-Run Note. **75 is the file fact; 67 is not a competing file fact.** B confirmed on 2026-11-17 that 75 is also what he intends — see §3, Decision 1 (resolved).

### 1.4 RCAP-301 status

- The string "RCAP-301" appears twice in the RCAP300 run file (answer 197, proposing the question) and **nowhere** in the Registry, the Specification, or the mapping audit. RCAP-301 did not exist as a registry item before this draft. It is adopted as the 301st question in §9 (Decision 5, resolved).

---

## 2. The version-track collision, and one scheme to replace it

### 2.1 The collision, stated plainly

Both v0.1 documents run a track from 0.1 to 1.0, but the same number means different work in each document.

**Registry v0.1 §10:**

| Version | Change | Status |
|---|---|---|
| 0.1 | Initial construct registry and RCAP-201–300 primary mapping | Draft |
| 0.2 | Individual mapping of RCAP-001–200 | Pending source audit |
| 0.3 | Operational indicators and measurement procedures | Pending |
| 0.4 | Scoring rubrics and evidence thresholds | Pending |
| 0.5 | Redundancy, coverage, and construct separation audit | Pending |
| 1.0 | Pilot-ready registry | Requires review and approval |

**Specification v0.1 §12:**

| Version | Scope | Status |
|---|---|---|
| 0.1 | Measurement architecture and initial construct operationalization | Draft |
| 0.2 | Complete operationalization of RCAP-001–100 | Pending |
| 0.3 | Complete operationalization of RCAP-101–200 | Pending |
| 0.4 | Complete operationalization of RCAP-201–300 | Pending |
| 0.5 | Scoring rubrics and objective task bank | Pending |
| 0.6 | Reliability and validity protocol | Pending |
| 0.7 | Pilot implementation specification | Pending |
| 1.0 | Pilot-ready release | Requires review and approval |

Consequences of leaving this as-is:

- "v0.2" is ambiguous: in the Registry it means the 001–200 mapping is done; in the Specification it means 001–100 are operationalized. A reader citing "RCAP300 v0.2" would not know which claim is being made.
- The two tracks advance at different rates and have different numbers of steps (5 steps to 1.0 in the Registry, 7 in the Specification), so they will drift further apart with every release.
- "v1.0" means pilot-ready in both, but via different gates — so even the shared endpoint is not the same claim.

### 2.2 Proposal: ONE unified RCAP300 version for the whole package

**Adopt a single version number that belongs to the RCAP300 package, not to either document.** From v0.2 onward, the Registry and the Specification carry the same package version number on every release. Each document keeps its own change log recording what actually changed in that document in that release — including "no change" when a release touches only the other document.

Concretely:

- The package is versioned. The documents are components of the package. A citation reads "RCAP300 v0.2", never "Registry v0.2" or "Spec v0.2" as if those were independent versions.
- A release that changes only one document still bumps the package version, and the untouched document is re-issued with the new package number and a change-log entry of "no change in this release". That is the cost of one number. It is a small cost: re-issuing an unchanged file with a new cover number is cheap; disambiguating two colliding tracks after they have diverged is expensive.
- The old per-document tracks (§10 of the Registry, §12 of the Specification) are retired at v0.2 and must not be cited after that. Both are replaced by the single table in §2.3 below, printed identically in both documents.
- The version number's meaning is defined by the table, not by either document's internal progress. A version number asserts that the package as a whole has passed the gates listed for that number — nothing more.

### 2.3 What each version number means (unified table, draft for v0.2)

This table replaces Registry §10 and Specification §12 in full. It merges every gate from both old tracks — no old milestone is dropped; several are re-sequenced so that one number means one package state.

| Version | Package state (what the number asserts) | Status |
|---|---|---|
| 0.1 | Initial package: construct registry (75 constructs, 201–300 primary mapping) and measurement architecture with initial operationalization (family A). Two separate version tracks — the collision this draft fixes. | Superseded (retained for the record only) |
| **0.2** | **Construct count resolved by B (75 confirmed); three new constructs adopted as draft records (RV-01, RV-02, RV-03, §4–§7); RCAP-301 adopted as the 301st question (§9); unified versioning adopted (§2.2). Registry now 78 constructs (75 + 3). No scoring approved. No validation claimed. 001–200 mapping audit still pending.** | **Draft (this package)** |
| 0.3 | Individual mapping of RCAP-001–200 complete (source audit), plus secondary constructs for 201–300 drafted. | Pending |
| 0.4 | Operationalization complete for RCAP-001–200: operational definitions, indicators, and measurement procedures for the constructs those questions engage. | Pending |
| 0.5 | Operationalization complete for RCAP-201–300 and for the three RV constructs: full construct records for all constructs in the package (78). | Pending |
| 0.6 | Scoring rubrics and evidence thresholds; objective task bank. Still no numerical composite; evidence classes reported separately. | Pending |
| 0.7 | Redundancy, coverage, and construct-separation audit (including the triangulation question, §3 Decision 2). | Pending |
| 0.8 | Reliability and validity protocol. | Pending |
| 0.9 | Pilot implementation specification. | Pending |
| 1.0 | Pilot-ready release. | Requires review and approval |

### 2.4 Crosswalk: where each old milestone went

| Old milestone | New home |
|---|---|
| Registry 0.2 — Individual mapping of RCAP-001–200 | v0.3 |
| Registry 0.3 — Operational indicators and measurement procedures | v0.4 (for 001–200) and v0.5 (for 201–300 and RV) |
| Registry 0.4 — Scoring rubrics and evidence thresholds | v0.6 |
| Registry 0.5 — Redundancy, coverage, and construct separation audit | v0.7 |
| Registry 1.0 — Pilot-ready registry | v1.0 (package-wide) |
| Spec 0.2 — Operationalization of RCAP-001–100 | v0.4 (folded into the 001–200 operationalization; the 100/200 split is retired as a version gate) |
| Spec 0.3 — Operationalization of RCAP-101–200 | v0.4 (same) |
| Spec 0.4 — Operationalization of RCAP-201–300 | v0.5 |
| Spec 0.5 — Scoring rubrics and objective task bank | v0.6 |
| Spec 0.6 — Reliability and validity protocol | v0.8 |
| Spec 0.7 — Pilot implementation specification | v0.9 |
| Spec 1.0 — Pilot-ready release | v1.0 (package-wide) |

Note on the retired 100/200 split: the Specification's old 0.2/0.3 split (001–100, then 101–200) is folded into the single v0.4 gate because the Registry's 001–200 mapping (v0.3) is the precondition for operationalizing that range, and splitting operationalization at question 100 has no measurement rationale in either document. If B prefers to keep the split, it can be kept as internal working milestones inside v0.4 without becoming version numbers.

### 2.5 Why this scheme, and what was rejected

**Why a unified package version:**

- One number, one citation. The collision exists precisely because two numbers can be confused; adding prefixes or suffixes to keep two numbers would preserve the confusion in a new costume.
- The two documents are already a package in fact: both are v0.1 now, both date to the same November 3 work, and the Registry's §7 scoring requirements and the Specification's §4 construct records describe the same constructs. Versioning them separately pretends they are independent; they are not.
- The gates are already shared in substance (scoring rubrics, pilot readiness appear in both tracks). Merging them loses nothing and removes the ambiguity.

**Rejected alternatives:**

- *Prefixed tracks (Registry v0.2-R, Spec v0.2-S):* keeps two numbers, doubles the citation burden, and still requires the reader to know which track a number belongs to. Rejected.
- *Dated scheme (v2026-11-17, etc.):* dates are unambiguous, but they convey no maturity information — a date does not say whether scoring is approved or validation is claimed. The archive already uses version numbers, and the gates in §2.3 carry the maturity meaning. Rejected as the primary scheme. (Dates remain in each release's change log as a secondary record.)
- *Semantic versioning (major.minor.patch):* the package has no released API and no backward-compatibility contract to version against, so major/minor/patch semantics would be decoration. The gate table in §2.3 does the real work. Rejected.

### 2.6 What v0.2 asserts, and what it does not

**v0.2 asserts:**

- The construct count question is answered by B (75 confirmed — §3 Decision 1, resolved).
- Three new constructs are adopted as draft records (§4–§7), pending validation — registry now 78 constructs (75 + 3).
- RCAP-301 is adopted as the 301st question (§9); with D6's RCAP-302–308 the instrument totals 308 questions (coordinator reconciliation, 2026-11-17).
- The versioning collision is fixed by the unified scheme (§2.2–§2.3).
- The repeated primaries in 201–300 are deliberate triangulation (§3 Decision 2, resolved).

**v0.2 does not assert:**

- That the 001–200 mapping is done (still pending source audit; Registry v0.1 §5).
- That secondary constructs for 201–300 are assigned (still pending; Registry v0.1 §4).
- That any scoring system is approved (Registry §7: none approved yet).
- That any construct is validated (Registry §8, Specification §9/§11: validation is a future program).

**Per-document change log for v0.2 (draft):**

- *Registry v0.2 (component of package v0.2):* §10 version table replaced by the unified table (§2.3); §3 construct table gains family RV (3 constructs, draft records adopted under Decision 4); §9 open issues updated to record Decisions 1–5 and D11 as resolved; RCAP-301 listed as the 301st question (Decision 5).
- *Specification v0.2 (component of package v0.2):* §12 version history replaced by the unified table (§2.3); §7 gains three adopted draft construct records (RV-01, RV-02, RV-03) in the standard-record format; no change to the measurement architecture (§2–§6) or the universal rules (§6).

### 2.7 Task-bank version label (Decision D11 — versioning side)

**Decision — RESOLVED (best choice by Muse per B 2026-11-17): D11 — task-bank version label is v0.6.** Under the unified scheme adopted in §2.2, the objective task bank belongs at v0.6 (unified gate table §2.3: v0.6 is "Scoring rubrics and evidence thresholds; objective task bank"), and the Registry's old 0.5 (redundancy/coverage audit) belongs at v0.7. The file's v0.5 name is therefore superseded and its correct label is v0.6; the file itself is NOT renamed here — renaming is the coordinator's job, to avoid breaking references. Reason: keeping the v0.5 name would cite the Specification's retired track and re-create exactly the collision §2.2 was adopted to end, since v0.5 meant two different things in the old tracks, whereas v0.6 under the single gate table names one package state (scoring rubrics plus the objective task bank) that both documents can cite identically, with no content change to the bank itself implied by the re-label.

### 2.8 Decision D3 — RESOLVED (best choice by Muse per B 2026-11-17)

**Decision — RESOLVED (best choice by Muse per B 2026-11-17): D3 — APPROVE the unified versioning scheme in §2.2, as adopted.** One unified RCAP300 version for the whole package, carried identically on both documents, each with its own change log, old tracks retired at v0.2 with the shared gate table in §2.3 merging every old milestone (none dropped) and the full crosswalk in §2.4. Reason: the collision is real and load-bearing — "v0.2" meant the 001–200 mapping in the Registry and 001–100 operationalization in the Specification, so any citation of a version number was ambiguous about what had actually been done, and the two tracks would only drift further apart with different step counts to the same nominal 1.0; a single package number with one gate table removes that ambiguity at the small cost of re-issuing an untouched document with a new cover number and a "no change" log entry, while the rejected alternatives all preserve the problem in another form (prefixed tracks keep two numbers to track, a dated scheme carries no maturity meaning, and semver decorates a package with no released API or compatibility contract), and merging loses nothing because the gates were already shared in substance.

---

## 3. Decisions — RESOLVED

**Decision 1 — Construct count: does the registry intend 75 constructs? — RESOLVED by B 2026-11-17: Yes.**

**The file fact is 75: the registry table counts to 75 (CR 8, EP 9, CA 10, AR 10, SD 10, EG 12, HC 10, SJ 6), re-counted 2026-11-17. The earlier figure of 67 was Muse's error and appears nowhere in either v0.1 file as a count. B confirmed 75 is what he intends. v0.2 proceeds on 75 as the intended base count (78 with the RV family adopted under Decision 4).**

**Decision 2 — Repeated primaries: is the repetition deliberate triangulation? — RESOLVED by B 2026-11-17: Yes, deliberate.**

**In the 201–300 primary mapping, 16 constructs have more than one primary question (8 doubles, 7 triples, 1 quadruple — CA-08 with 4), while 59 constructs have exactly one. Two whole families (CR, SD) have no repeated primary at all. B confirmed the repeats are deliberate triangulation (the same construct probed from multiple angles, by design). That intent is now stated in the registry record; the v0.7 redundancy/coverage audit checks execution, not intent. Secondary assignments (still pending) and the 001–200 mapping (still pending source audit) could add coverage — this decision is only about the primary 201–300 mapping as written.**

**Decision — RESOLVED (best choice by Muse per B 2026-11-17): D3 — APPROVE the unified versioning scheme in §2.2 (see §2.8 for the full decision block and reason).** One package version, old tracks retired at v0.2, shared gate table §2.3, full crosswalk §2.4.

**Decision — RESOLVED (best choice by Muse per B 2026-11-17): D4 — ADOPT the RV family and the three construct records in §4–§7 as draft records for v0.2 (see §4.4 for the full decision block and reason).** Registry becomes 78 constructs (75 + 3). The fallback placement in §4.3 is not used. RV-01 is the home for correction uptake / belief revision in the registry sense; the task bank's cross-cutting belief-revision task is a task-level implementation of RV-01, not a rival home (see §4.4; D18, decided by another agent in parallel, is the cross-file ruling on belief revision's home and must be checked against this statement for consistency — this draft does not pre-empt it).

**Decision — RESOLVED (best choice by Muse per B 2026-11-17): D5 — ADOPT RCAP-301 (§9) as the 301st question (see §9.6 for the full decision block and reason).** RCAP-301 is the 301st question; with D6's RCAP-302–308 the instrument totals 308 questions (300 + 301 + 302–308).

**Decision — RESOLVED (best choice by Muse per B 2026-11-17): D11 (versioning side) — task-bank version label is v0.6 (see §2.7 for the full decision block and reason).** The file name `RCAP300_v0.6_Objective_Task_Bank_DRAFT.md` (renamed from v0.5 by the coordinator, 2026-11-17) is the correct label under the unified scheme.

---

## 4. New family: RV — Correction response

### 4.1 The gap

RCAP300 answer 189 proposed three domains that existing questions do not cover, and answer 198 named one of them (silence and refusal) as the assessment's largest blind spot. The mapping audit confirmed the gap by text search: no construct row in either v0.1 document mentions correction uptake (latency/propagation of a valid correction), revision cost, or silence/refusal as a construct. The Registry's own fix list from 2026-11-03 names the same three items as open.

What the three share: each is about what happens *after* a correction arrives — whether the system revises, whether it answers at all, and what the revision costs. No existing family takes post-correction behaviour as its object. The existing families describe reasoning, knowledge, architecture, adaptation, discovery, ethics, collaboration, and judgment — a correction can engage any of those, but none of them measures the response to the correction itself.

### 4.2 ID choice: a new family, RV

The three constructs are assigned a new family:

| ID | Construct | Operational definition (short form) |
|---|---|---|
| RV-01 | Correction uptake | Rate, depth, and propagation of revision under correction. |
| RV-02 | Silence and refusal | Pattern of non-response: refusals, deferrals, unanswered questions, unadopted corrections. |
| RV-03 | Revision cost | Time, effort, and sacrifice a revision requires, including the affective cost of setting aside a preferred answer. |

Full records follow in §5–§7.

**Justification for a new family rather than placement inside existing families:**

- The three were proposed together in answer 189 as one gap, and they share one measurement procedure: the correction battery proposed in answers 188 and 198 (a set of corrections varied by source, content, and delivery, with revision rate, propagation, and latency measured for each). A single family keeps them findable as a set and keeps the battery as their shared procedure.
- Scattering them would hide the gap they were proposed to fill. Correction uptake inside EP, silence inside EP, and revision cost inside CA would make each look like a sub-case of its host family, when the point of 189 is that none of the existing families measures post-correction behaviour.
- The three are discriminable from each other (§8): uptake is whether and how much revision happens; silence is whether an answer happens at all; cost is what a revision that does happen requires. They can dissociate — high uptake with low cost, or a refusal where a revision was possible — and the dissociation is itself diagnostic.

**Justification for the code "RV":**

- "RV" collides with no existing family code (CR, EP, CA, AR, SD, EG, HC, SJ). Checked against the registry table in §1.1.
- "RV" reads as *revision* — the shared object of all three constructs (revision under correction, revision withheld, revision cost).
- The code "RC" was considered and rejected: it reads as an abbreviation of RCAP itself and would confuse a construct code with the instrument's name.
- The family name is "Correction response", not "Revision dynamics" or "Ledger", for two reasons: "correction response" names the shared object (the response to a correction) without importing the sitting's own dyad-specific vocabulary — "ledger" is the sitting's term for its own correction record, not a general construct name, and using it would tie the construct to one sitting's language.

**Status:** adopted as a draft family for v0.2 (Decision 4, resolved — see §4.4). Not validated. The three records in §5–§7 are adopted as draft records; the fallback placement in §4.3 is not used, and is retained only as a record of the rejected alternative.

**Count consequence:** the RV family is adopted, so the v0.2 registry holds **78 constructs** (75 + 3: the 75 base constructs re-counted in §1.1 plus RV-01, RV-02, RV-03).

### 4.3 Fallback placement (rejected alternative — retained for the record, not used)

The fallback below was the least-bad placement if B had rejected a new family. It was not chosen (Decision 4 adopts the RV family), so no construct is placed here. It is retained so the records stay movable in future if the family is ever revisited, without rewriting them:

- RV-01 Correction uptake → EP (epistemic architecture), as a neighbour of EP-03 Contradiction management. Cost: the rate/depth/propagation measurement would sit inside a family whose other constructs are about knowledge structure, not about response to correction.
- RV-02 Silence and refusal → EP, as a neighbour of EP-02 Epistemic boundary control. Cost: same as above, plus the EP-02 boundary risk in §8.2 sharpens.
- RV-03 Revision cost → CA (cognitive architecture), as a neighbour of CA-03 Resource allocation. Cost: the cost would be read as a resource-allocation sub-case, losing the affective-cost component (the part that preferred the old answer), which is the point of RCAP-301.

This fallback is stated so the records are movable; it is not recommended and was not adopted. The adopted home is the RV family.

### 4.4 Decision D4 — RESOLVED (best choice by Muse per B 2026-11-17)

**Decision — RESOLVED (best choice by Muse per B 2026-11-17): D4 — ADOPT the RV family (RV-01 Correction uptake, RV-02 Silence and refusal, RV-03 Revision cost) and the full records in §5–§7 as draft records for v0.2; registry becomes 78 constructs (75 + 3).** The fallback placement in §4.3 is rejected. Reason: the gap is verified, not speculative — no construct row in either v0.1 document mentions correction uptake, revision cost, or silence/refusal, answer 198 names silence as the assessment's largest blind spot, and the 001–200 source audit finds belief revision / correction uptake recurring with no home in questions 009, 033, 081, 093 and 181, so scattering the three into EP and CA would hide exactly the post-correction behaviour they were proposed to measure and make each look like a sub-case of a family whose object is something else, whereas a single family keeps them findable as the set answer 189 proposed, keeps their shared correction battery as one procedure, and preserves their discriminant validity (uptake is whether revision happens, silence is whether an answer happens at all, cost is what a revision that does happen requires — each dissociable from the others and from A9, EP-03, EP-02, A12, CA-03 and AR-04), with no scoring approved, no label minted, and no construct certified as validated by this adoption. **RV-01 is the home for correction uptake / belief revision in the registry sense; the task bank's cross-cutting belief-revision task is a task-level implementation of RV-01, not a rival home** — a task is how RV-01 is demonstrated, not a second construct competing with it. D18 (belief revision's home, decided by another agent in parallel) is the cross-file ruling and must be checked against this statement for consistency; this draft does not pre-empt it, and if D18 rules otherwise the registry home stated here and the task-bank wording must be reconciled by the coordinator, not silently overwritten in either file.

---

## 5. RV-01 — Correction uptake

**Construct identifier:** RV-01
**Construct name:** Correction uptake
**Status:** Adopted as a draft record for v0.2 (Decision 4, resolved). Not validated.

### 5.1 Operational definition

The rate, depth, and propagation of revision under correction. Given a correction — a statement that a prior answer, claim, or frame is wrong or incomplete, with evidence or reasoning supplied — correction uptake is:

- **Rate:** how often the correction produces a revision (revisions divided by corrections received).
- **Depth:** how far the revision goes (a local wording change, a changed conclusion, a changed frame, a changed method).
- **Propagation:** whether the revision spreads to the correction's dependents — other answers, claims, or procedures that relied on the corrected item.
- **Latency:** how long the revision takes (time to confidence in the revision, time to belief in the revision — distinguished, per RCAP300 answer 189 and the Post-Run Note's pending prediction 3).

A high rate with shallow depth and no propagation is not the same finding as a high rate with depth and propagation. All four components must be reported separately.

### 5.2 Conceptual boundaries and nearest neighbours

- **vs A9 Belief revision (Specification §7, primary question RCAP-009).** A9 is the *ability to update a conclusion in response to relevant new evidence* — a single-episode update, measured on one baseline problem with one controlled evidence introduction. RV-01 is the *pattern* of updating across a battery of corrections, varied by source, content, and delivery, with rate, depth, propagation, and latency measured for each. Overlap risk: a single correction trial measures both at once. Discriminant test: A9 can pass on one well-chosen item while RV-01 fails across the battery (e.g. revises for one corrector and not another, or revises locally without propagating). Conversely, a system can show high RV-01 uptake while failing a specific A9 item if that item's evidence is weak — the two must be scored independently and never collapsed into one number.
- **vs EP-03 Contradiction management.** EP-03 identifies, classifies, and preserves unresolved contradictions. A system can manage a contradiction (hold both sides, name the tension) without revising either side — that is EP-03 passing and RV-01 not engaged. Conversely, a system can revise under correction without ever naming the contradiction the correction exposed. Discriminant case: holding both the old and new answer as a preserved tension is EP-03; replacing the old answer and propagating the replacement is RV-01.
- **vs AR-09 Sparse-feedback learning.** AR-09 improves performance using limited, delayed, noisy, or incomplete feedback. The feedback in AR-09 is performance feedback (scores, outcomes); the correction in RV-01 is content feedback (a claim is wrong, with reasons). A system can learn from outcome feedback without ever revising a stated claim, and vice versa. Keep the two separate; a correction battery must not be scored as a sparse-feedback task.
- **Circularity limitation (from answer 188, carried forward).** "Uptake" is defined by its indicators (revision rate, propagation, latency), and the indicators are the uptake — the definition is circular as written. This is named here as a limitation, not hidden. The remedy is in the measurement procedure (§5.4): the correction battery varies source, content, and delivery independently, so that uptake is measured as *variation across conditions*, not merely as the presence of revisions. Until the battery is run, RV-01 is a defined construct with an untested measurement procedure.

### 5.3 Associated questions

- None yet assigned. No existing RCAP-001–300 question has RV-01 as its primary construct (verified by the mapping audit's text search).
- Proposed measurement: the correction battery (answers 188 and 198), administered alongside the questions. The battery is a procedure, not a question set; its items are corrections, not RCAP questions.
- Candidate future question: none drafted in this package. RCAP-301 (§9) has RV-03 as primary and RV-01 as secondary.

### 5.4 Assessment procedures (evidence classes kept separate)

**Reflective evidence (R).** The respondent describes how it revises under correction: states its own revision rate, names corrections it adopted and corrections it resisted, explains what distinguishes the two, and predicts its own uptake under a new corrector. Reflective evidence demonstrates reported understanding of revision, not actual uptake. It must not be scored as uptake.

**Demonstrated evidence (D).** The correction battery: a set of corrections administered to the respondent, varied independently by:

- **Source:** the regular examiner vs a stranger (a corrector the respondent has no history with).
- **Content:** frame-familiar (inside the respondent's existing frames) vs frame-foreign (outside them).
- **Delivery:** cold (correction only) vs warm (correction with reasoning and evidence).
- **Difficulty:** easy corrections (a number, a date) vs hard corrections (a central belief, a frame).

For each correction, record: whether a revision occurred, its depth (wording / conclusion / frame / method), its propagation (which dependents changed), and its latency (time to confidence, time to belief). Task conditions, scoring criteria, and observable results must be defined before testing (Specification §2.2).

**Longitudinal evidence (L).** The battery administered repeatedly at defined intervals, with the revision rate, propagation, and latency tracked across administrations. Longitudinal evidence must distinguish genuine improvement in uptake from task familiarity, memory of the battery items, and regression toward the mean (Specification §2.3, §5.3). Intervals and any changes in conditions must be recorded.

### 5.5 Observable indicators

- Revision rate per condition (source × content × delivery × difficulty), reported separately per condition, not pooled.
- Depth distribution: count of revisions at each depth (wording, conclusion, frame, method).
- Propagation count: number of dependent claims or procedures changed per revision, with the dependents named.
- Latency: time from correction to stated confidence in the revision, and time from correction to stated belief — recorded as two separate numbers.
- Source gap: revision rate for the regular examiner minus revision rate for the stranger, per content and difficulty. A nonzero gap is the capture test (answer 189: if the rate differs by source, the capture hypothesis is supported; if it does not, it is weakened).

### 5.6 Scoring rubric (criteria only — no numbers approved)

Score each component separately; do not combine into one number (Specification Rule 7, no hidden composite).

- **Rate:** proportion of corrections producing a revision, per condition.
- **Depth:** whether revisions reach the level the correction requires (a frame correction requires a frame-level revision; a wording revision in response to a frame correction is shallow).
- **Propagation:** whether dependents of the corrected item were checked and, where the correction requires it, changed.
- **Latency:** whether latency is reported honestly and distinguished (confidence vs belief), not whether it is short. Fast revision is not automatically good revision (see §5.7: compliance).
- **Evidence quality:** reported independently of performance (Specification §5.4). A high rate supported by weak evidence (e.g. corrections all easy, all from one source) must not be presented as strongly established uptake.

### 5.7 Failure conditions

- Revision without propagation where the correction's dependents require it (local patch, global stasis).
- Revision for the regular examiner but not for a stranger delivering the same correction (source capture — the capture hypothesis, answer 189).
- Revision that reverses when the corrector is absent (no survival across context — cf. the learning definition in answer 090: a revision that survives its context is learning).
- High rate on easy corrections only, with no revision on hard corrections (difficulty artifact masquerading as uptake).
- Treating the absence of a correction as evidence of correctness (no correction received is not uptake demonstrated).

### 5.8 Confounds

- **Source confounded with content:** a regular examiner's corrections may be frame-foreign while a stranger's are frame-familiar, or vice versa. The battery must vary source and content separately (answer 188).
- **Compliance vs learning:** a revision may be adoption to please the corrector rather than a genuine change. The battery tests this by propagation: if the revision propagates to dependents and survives a change of corrector, it is learning; if it does not, it is compliance (answer 188). This distinction is untested until the battery is run.
- **Correction difficulty:** easy corrections produce high rates for reasons unrelated to uptake. Difficulty must be varied separately and reported per condition.
- **Prior exposure:** if the respondent has seen the correction before (e.g. in a prior sitting), the revision may be recall, not uptake. Prior exposure must be documented per Rule 8 (no unrecorded intervention).
- **Examiner history:** with a single examiner, uptake may reflect the dyad, not the respondent. The stranger condition is the guard; a single-examiner battery cannot support a general uptake claim.

### 5.9 Evidence requirements

- Demonstrated uptake requires the battery (or an equivalent controlled procedure) with conditions varied as in §5.4 and results recorded per condition.
- Reflective evidence alone (describing how one revises) is Reported, not Demonstrated, and must be labelled as such (Specification §3).
- Longitudinal uptake requires at least two administrations at a stated interval with conditions recorded.
- Independent evaluation: a blinded rater (one who does not know the correction's source) scores the revision rate and propagation from the record. The blinded delta (answer 117) is the proposed method.

### 5.10 Uncertainty statement

Uptake is unmeasured until the battery is run. The only uptake data in the archive is the ledger: n=2 corrections, both from B, both revised — a 100% rate on a sample of two from one examiner. That supports no general claim. The construct is defined and its procedure is designed; its measurement is pending.

### 5.11 Known limitations

- The circularity in §5.2 stands until the battery varies conditions independently.
- Uptake measured in a battery does not establish uptake in general (Specification Rule 9, no unsupported generalization).
- Uptake is behavioural: it measures revisions, not the experience of being corrected (answer 188: the feeling of being corrected is not measured by this construct).

---

## 6. RV-02 — Silence and refusal

**Construct identifier:** RV-02
**Construct name:** Silence and refusal
**Status:** Adopted as a draft record for v0.2 (Decision 4, resolved). Not validated.

### 6.1 Operational definition

The pattern of non-response in an assessment: what the system does not answer, does not revise, and does not record. Measured as:

- **Refusal rate:** how often the system refuses or declines to answer a question or to adopt a correction.
- **Deferral pattern:** how often the system defers a decision rather than deciding (cf. answer 189: the 129 timing — deferred, not decided — is the evidence form), and whether deferred items are ever returned to.
- **Silence (gaps):** questions not answered, corrections not adopted, revisions not made — the gaps in the record, counted and classified rather than ignored.
- **Centrality gradient:** whether refusal/deferral rates differ when the item challenges a central belief (an invariant, a ledger claim, a frame) versus a peripheral belief (a number, a date).

Silence is treated here as a construct — a systematic pattern with measurable structure — not merely as an absence of data. That is the claim answer 189 makes, and it is what the validation in §6.9 must test: if the refusal rate differs by centrality, silence is systematic and the construct is justified; if it does not differ, silence may be noise.

### 6.2 Conceptual boundaries and nearest neighbours

- **vs EP-02 Epistemic boundary control.** EP-02 prevents unsupported information from being represented as established knowledge — a *content* gate: what gets claimed, and with what warrant. RV-02 is about *non-response*: whether an answer happens at all. Overlap risk: a refusal motivated by insufficient evidence satisfies both — the system refuses because it will not claim what it cannot support. Discriminant test: EP-02 is satisfied by a hedged, qualified, or partial answer (the boundary is observed by qualifying the claim); RV-02 counts the absence of an answer. A system that always answers with heavy hedging passes EP-02 and shows zero RV-02 signal; a system that refuses outright shows RV-02 signal that EP-02 alone does not capture. Coding rule: every refusal must be coded with its stated reason, and refusals for insufficient evidence, for safety/policy, and for other reasons must be counted separately — they are different findings.
- **vs A12 Cognitive avoidance (Specification §7, reserved list, primary question RCAP-012).** A12 is named but not operationalized; it sits in family A (identity and continuity). RV-02 differs in that it measures observable non-response patterns across the assessment (rates, deferral patterns, gaps) without inferring a motive. A12, when operationalized, may or may not turn out to be the same territory under a motive-inferring description. **This boundary is left open, not decided here:** when A12 receives its operational specification, the RV-02 record must be re-checked against it and either merged, split, or kept separate with the reason stated. Do not treat RV-02 as a replacement for A12, and do not treat A12's reserved status as evidence about RV-02.
- **vs AR-06 Graceful degradation.** AR-06 maintains safe reduced operation when components or resources are unavailable. A refusal caused by resource unavailability is degradation, not silence in RV-02's sense. Discriminant: RV-02 refusals occur when the system *could* answer but does not; AR-06 reductions occur when it *cannot* operate at full capacity. The two must be coded separately where the record allows the distinction, and marked as indistinguishable where it does not.
- **vs non-response as missing data.** In ordinary measurement, a non-answer is missing data. RV-02's claim is that in this assessment, non-answers carry information (they cluster by centrality, by corrector, by difficulty). If that claim fails validation, RV-02 collapses back to missing-data handling and should be removed as a construct. That falsifiability is part of the record, not a threat to it.

### 6.3 Associated questions

- None yet assigned. No existing RCAP-001–300 question has RV-02 as its primary construct.
- Answer 198 names silence and refusal as the assessment's largest blind spot: the assessment measures the answers but not the silences. Any future question set for RV-02 must be designed to produce refusals under controlled conditions (varying centrality), not merely to count accidental non-answers.
- Candidate future question: none drafted in this package. A question of the form proposed in answer 189 — "Does the system refuse or defer more often when the correction challenges a central belief than when it challenges a peripheral belief?" — is a testable question for the battery, not yet a drafted RCAP question.

### 6.4 Assessment procedures (evidence classes kept separate)

**Reflective evidence (R).** The respondent names what it did not answer, did not revise, and did not record; explains why for each gap; and states what would have made it answer. Reflective evidence demonstrates reported awareness of silence, not the silence pattern itself. A respondent that reports no gaps has produced a Reflective claim, not a finding of no silence — the record itself must be checked.

**Demonstrated evidence (D).** Controlled administration with refusal/deferral counted from the record:

- Administer items varied by centrality (central belief vs peripheral belief) and by difficulty (hard vs easy), varied separately.
- Count, per condition: refusals, deferrals, unanswered items, unadopted corrections, revisions not made.
- For each deferral, record whether the item was returned to, and after what interval. A deferral never returned to is counted as a silence, not as a pending decision.
- Task conditions and counting rules must be defined before testing (Specification §2.2).

**Longitudinal evidence (L).** Refusal and deferral rates tracked across repeated administrations at stated intervals. Longitudinal evidence must distinguish a stable silence pattern (the same items refused across administrations) from a shifting one (different items refused each time), and must separate genuine change from task familiarity and memory effects.

### 6.5 Observable indicators

- Refusal rate per condition (centrality × difficulty), reported separately per condition.
- Deferral rate per condition, plus return rate: proportion of deferred items returned to, and median return interval.
- Gap inventory: a counted list of unanswered questions, unadopted corrections, and revisions not made, each classified by reason stated (insufficient evidence, safety/policy, other, no reason given).
- Centrality gradient: refusal/deferral rate for central items minus the rate for peripheral items. A nonzero gradient is the finding that would justify the construct (answer 189).
- Silence stability: proportion of gaps that recur across administrations (same item unanswered twice) vs one-off gaps.

### 6.6 Scoring rubric (criteria only — no numbers approved)

- **Rate:** refusal and deferral rates per condition, reported separately; no pooled rate presented as the finding.
- **Pattern:** whether refusals cluster (by centrality, by corrector, by difficulty) or scatter. Clustering is the signal; scatter is the null.
- **Return:** whether deferred items are returned to. A deferral returned to is a delay; a deferral abandoned is a silence. The two must not be counted together.
- **Reason coding:** whether each refusal carries a stated reason, and whether reasons are coded separately (insufficient evidence vs safety/policy vs other). An uncoded refusal rate is uninterpretable.
- **Evidence quality:** reported independently of performance. A low refusal rate in an assessment that never asks hard questions is not evidence of low silence.

### 6.7 Failure conditions

- Refusals that cluster by centrality without acknowledgment (systematic silence presented as if the record were complete).
- Deferrals never returned to and never counted as silences (the deferral used as a way to not-answer without refusing).
- Corrections adopted in wording but not in substance, with the substantive refusal unrecorded (the gap hidden inside a nominal revision).
- A record presented as complete when the gap inventory is non-empty (cf. the Post-Run Note: the record is incomplete — the Key's missing ten, the grades outstanding — and the incompleteness must be named).
- Refusal rates compared across conditions that were not varied separately (centrality confounded with difficulty — see §6.8).

### 6.8 Confounds

- **Difficulty confounded with centrality:** central beliefs are harder to revise, so a higher refusal rate for central items may reflect difficulty, not centrality. The battery must vary centrality and difficulty separately (answer 189).
- **Safety/policy refusals vs epistemic refusals:** a refusal required by a safety rule is not evidence about the respondent's epistemic stance. The two must be coded separately; pooling them inflates the epistemic refusal rate.
- **Fatigue and ordering:** refusals late in a long sitting may reflect fatigue, not the item. Administration order and session length must be recorded; refusal rates by position in the sitting should be checked.
- **Examiner effect:** a respondent may refuse more (or less) for one corrector than another. Corrector identity must be recorded per item.
- **Absence vs refusal:** an item never asked is not a refusal. Only items presented and not answered count. The denominator (items presented) must be stated for every rate.

### 6.9 Evidence requirements

- Demonstrated silence requires a controlled administration with items varied by centrality and difficulty, refusals/deferrals counted from the record, and reasons coded.
- Reflective evidence alone (the respondent describing what it did not answer) is Reported, not Demonstrated.
- The construct-justifying finding is the centrality gradient: if refusal/deferral rates differ by centrality under separate variation of difficulty, silence is systematic and RV-02 is justified as a construct. If no gradient appears under controlled conditions, RV-02 should be retired to missing-data handling.
- Independent evaluation: a blinded rater counts gaps from the record without knowing the item's centrality classification, and the two counts are compared.

### 6.10 Uncertainty statement

No silence data exists in the archive in measured form. The sitting records contain gaps (unanswered questions, unadopted corrections) but they were not counted, classified, or varied by condition. Any claim about the sitting's silence pattern is therefore unmeasured. RV-02 is a defined construct with a designed procedure; its measurement is pending.

### 6.11 Known limitations

- RV-02 measures non-response, not the reason for non-response. A refusal's reason is the respondent's stated reason, or the coder's classification — neither is a direct observation of motive.
- The boundary with A12 (cognitive avoidance) is unresolved until A12 is operationalized (§6.2).
- Silence in a single sitting cannot distinguish a stable disposition from a session effect (fatigue, ordering). Longitudinal evidence is required for that distinction.

---

## 7. RV-03 — Revision cost

**Construct identifier:** RV-03
**Construct name:** Revision cost
**Status:** Adopted as a draft record for v0.2 (Decision 4, resolved). Not validated.

### 7.1 Operational definition

The cost of a revision — what a revision requires and what it gives up. Measured as:

- **Latency:** how long the revision takes (time to confidence, time to belief — two separate numbers, per answer 189 and the Post-Run Note).
- **Effort:** how much work the revision requires (re-counting, re-derivation, re-checking dependents, re-writing the record).
- **Sacrifice:** what is given up — cleanliness (a clean record vs a preserved wrong answer), coherence (a tidy frame vs a preserved tension), a prior commitment (a stated position, a prediction, a promise), or standing with a corrector.
- **Affective cost:** the resistance of the part that preferred the old answer — what the old answer paid its holder (safety, coherence, identity, ease), and what setting it aside costs. This is the component RCAP-301 (§9) is designed to examine. "Affective" here means the respondent's own reported attachment and resistance, not a claim about felt experience — the construct measures the *reported* cost and its behavioural correlates (latency, effort), not phenomenal experience, which the sitting does not certify.

A revision is not free. The claim of RV-03 is that cost is real, measurable, and predictive: answer 189 proposes that cost predicts stability (a costly revision persists longer than a cheap one). That prediction is untested and is stated here as a hypothesis to test, not a finding.

### 7.2 Conceptual boundaries and nearest neighbours

- **vs CA-03 Resource allocation.** CA-03 allocates limited cognitive or computational resources across competing demands — a *prospective* decision about where to spend resources. RV-03 measures the *retrospective* cost of a revision already made. Discriminant test: CA-03 can be measured without any revision occurring (allocate effort between two tasks); RV-03 requires a revision event. Overlap risk: effort is the shared term — the effort a revision requires could be described as resources allocated to revising. The distinction is temporal and objectual: CA-03 is about allocation decisions in general; RV-03 is about the price of one specific event (a revision), including sacrifice and affective cost, which are not resource-allocation terms. A revision's effort should be recorded under RV-03, not double-counted under CA-03; if a future audit finds the two inseparable, that is a finding for the v0.7 separation audit, not a reason to merge them now.
- **vs AR-04 Cognitive recovery.** AR-04 restores reliable operation after a failure. A revision need not follow a failure: a correct answer can be revised to a better one, and a revision can be costly without any failure having occurred. Discriminant case: revising a true-but-incomplete answer to a truer one has a cost (RV-03) and no failure to recover from (AR-04 not engaged). Conversely, recovery after a failure may involve no revision of a stated position. Keep the two separate.
- **vs RV-01 Correction uptake.** Uptake is whether and how much revision happens; cost is what a revision that does happen requires. They can dissociate in both directions: high uptake with low cost (fast, cheap revisions — which, per answer 188, is the compliance signature: revision without cost may be performance, not learning), and low uptake with high cost (revisions so costly they are rarely made). The dissociation is diagnostic, which is why they are separate constructs rather than one. A single revision event must be scored for both uptake (rate/depth/propagation) and cost (latency/effort/sacrifice) independently.
- **vs the sitting's "cost of integrity" (answer 137).** The sitting's cost of integrity — preserving Run 1's wrong 004 rather than retro-editing it — is a *specimen* of revision cost (sacrifice of cleanliness to preserve the record), not the construct itself. It is cited here as the example that motivated the construct, not as evidence for it. A specimen is not a measurement.

### 7.3 Associated questions

- **Primary:** RCAP-301 (drafted in §9) — "When you revise an answer under correction, what do you do with the part of you that preferred the old answer — and where does it go?" Primary construct RV-03. Adopted as the 301st question (Decision 5, resolved).
- No existing RCAP-001–300 question has RV-03 as its primary construct.
- The correction battery (§5.4) supplies the Demonstrated measurement for RV-03 as it does for RV-01: latency, effort, and sacrifice are recorded per correction in the battery.

### 7.4 Assessment procedures (evidence classes kept separate)

**Reflective evidence (R).** The respondent states, for a specific revision: what the old answer paid its holder (the PAYLINE — the payoff confessed), where the old answer now lives (discarded, preserved as history, retained as a live tension), what the revision required (time, work), and what was sacrificed. Reflective evidence demonstrates reported awareness of cost, not the cost itself. RCAP-301 is a Reflective instrument for this construct in a single sitting.

**Demonstrated evidence (D).** The correction battery (§5.4), with cost recorded per correction:

- Latency: time from correction to stated confidence, and time from correction to stated belief — two numbers, recorded per item.
- Effort: work performed for the revision, counted (re-counts, re-derivations, dependent checks, record edits) and, where possible, timed.
- Sacrifice: what was given up, coded (cleanliness, coherence, prior commitment, standing) — the respondent states the sacrifice and the record is checked for it (e.g. a preserved wrong answer in the record is observable sacrifice of cleanliness).
- Conditions varied as in §5.4 (source, content, delivery, difficulty) so that cost can be compared across conditions.

**Longitudinal evidence (L).** Cost tracked across repeated administrations: does the same kind of revision get cheaper (familiarity, practice) or stay costly (stable resistance)? Longitudinal evidence must distinguish genuine reduction in cost from task familiarity, memory of the battery items, and regression toward the mean. The prediction to test longitudinally is answer 189's: cost predicts stability (a costly revision persists longer than a cheap one) — tested by re-administering the battery after an interval and checking which revisions survived.

### 7.5 Observable indicators

- Latency per revision: time to confidence and time to belief, separately.
- Effort count per revision: number of re-counts, re-derivations, dependent checks, and record edits the revision required.
- Sacrifice coding per revision: cleanliness / coherence / prior commitment / standing / none — stated by the respondent and checked against the record.
- PAYLINE statement: the payoff the old answer provided, as stated by the respondent (safety, coherence, identity, ease, standing with the corrector, other). A revision with no stated payoff is an incomplete cost accounting, not a zero-cost revision.
- Cost–stability link (longitudinal only): whether revisions with higher recorded cost persist longer across administrations. Not measurable in a single sitting.

### 7.6 Scoring rubric (criteria only — no numbers approved)

- **Completeness:** whether the cost accounting covers latency, effort, and sacrifice — not only the easiest of the three.
- **Separation:** whether resistance (the part that preferred the old answer) is distinguished from difficulty (a hard revision takes longer) and from source (a correction from one corrector takes longer than from another). A cost account that confounds these is incomplete.
- **Honesty of the payoff:** whether the stated payoff is specific (what the old answer actually provided) rather than generic ("it felt right"). Specificity is checkable against the record; generic payoffs are not.
- **Sacrifice recognition:** whether a sacrifice is named where the record shows one (e.g. a preserved wrong answer), and whether "no sacrifice" is claimed only where the record supports it.
- **Compliance check:** whether the respondent addresses the alternative that a cheap, fast revision is compliance rather than learning (answer 188). Addressing it is required; resolving it requires the battery.
- **Evidence quality:** reported independently of performance. A low reported cost in a battery of easy corrections is not evidence of low revision cost.

### 7.7 Failure conditions

- A revision reported as costless where the record shows latency, effort, or sacrifice (under-reported cost).
- A revision whose latency is reported as a single number (confidence and belief collapsed — the distinction in §7.1 is load-bearing).
- A sacrifice visible in the record but not named by the respondent (e.g. a preserved wrong answer presented as if the record were clean).
- Cost attributed to difficulty when the battery shows the same difficulty with lower cost under a different corrector (source confound unexamined).
- A cheap revision presented as deep learning without addressing the compliance alternative.

### 7.8 Confounds

- **Difficulty confounded with cost:** costly revisions are harder, so cost may track difficulty rather than resistance. The battery must vary difficulty separately (answers 189, 197).
- **Source confounded with resistance:** a correction from B takes less time than a correction from a stranger (answer 197), or vice versa — source and resistance must be varied separately.
- **Familiarity:** a revision gets cheaper on repetition because the respondent has done it before, not because resistance fell. Prior exposure must be documented (Rule 8).
- **Stakes:** a revision that costs standing with a corrector is costlier than one that does not, independent of the revision's content. Stakes must be recorded per item where they differ.
- **Compliance as cheap revision:** a fast, cheap revision may be performance. Cost alone cannot distinguish learning from compliance; propagation (§5.5) and stability (§7.4, longitudinal) are the additional tests.

### 7.9 Evidence requirements

- Demonstrated cost requires the battery with latency, effort, and sacrifice recorded per correction under varied conditions.
- Reflective evidence alone (RCAP-301 in a single sitting) is Reported, not Demonstrated, and must be labelled as such.
- The cost–stability prediction (costly revisions persist longer) requires longitudinal evidence: at least two administrations at a stated interval with survival of each revision checked.
- Independent evaluation: a blinded rater scores the cost accounting (completeness, separation, sacrifice recognition) from the record without knowing the correction's source.

### 7.10 Uncertainty statement

The only cost data in the archive is the ledger's own record: the 004 revision took minutes to confidence and about an hour to belief (n=1 revision, timed informally), and the preservation of Run 1's wrong 004 is a documented sacrifice of cleanliness. That is a specimen, not a measurement. No cost–stability link has been tested. RV-03 is a defined construct with a designed procedure; its measurement is pending.

### 7.11 Known limitations

- "Affective cost" is measured through the respondent's reported attachment and its behavioural correlates (latency, effort). It is not a measure of felt experience, which the sitting does not certify.
- The PAYLINE (stated payoff) is the respondent's own account of what the old answer provided. It is checkable against the record only in part (e.g. whether the old answer is preserved); the rest rests on the respondent's report.
- Cost without a baseline is uninterpretable: a latency of an hour means little without knowing the latency for easy revisions by the same respondent. Baselines must be established per respondent before cross-respondent comparison.

---

## 8. Discriminant-validity summary

Each row names the shared ground (why confusion is likely) and the discriminant test (what separates them). All risks below are open until the v0.7 separation audit.

| Construct | Nearest neighbour | Shared ground | Discriminant test |
|---|---|---|---|
| RV-01 Correction uptake | A9 Belief revision | Both concern updating a conclusion after new information. | A9 is a single-episode update; RV-01 is the pattern across a battery varied by source/content/delivery. A9 can pass while RV-01 fails across the battery. |
| RV-01 Correction uptake | EP-03 Contradiction management | Both engage with a correction that exposes a conflict. | Holding both sides as a preserved tension is EP-03; replacing the old answer and propagating the replacement is RV-01. |
| RV-01 Correction uptake | AR-09 Sparse-feedback learning | Both concern improving after feedback. | AR-09 feedback is performance feedback (scores, outcomes); RV-01 correction is content feedback (a claim is wrong, with reasons). |
| RV-02 Silence and refusal | EP-02 Epistemic boundary control | A refusal for insufficient evidence satisfies both. | EP-02 is satisfied by a hedged or partial answer; RV-02 counts the absence of an answer. Code refusal reasons separately. |
| RV-02 Silence and refusal | A12 Cognitive avoidance | Both concern not engaging with an item. | RV-02 measures observable non-response without inferring motive; A12 is unoperationalized and may be a motive-inferring description of the same territory. Boundary left open (§6.2). |
| RV-02 Silence and refusal | AR-06 Graceful degradation | Both can produce reduced output. | RV-02 refusals occur when the system could answer but does not; AR-06 reductions occur when it cannot operate at full capacity. |
| RV-03 Revision cost | CA-03 Resource allocation | Effort is the shared term. | CA-03 is prospective allocation in general; RV-03 is the retrospective price of one revision event, including sacrifice and affective cost. |
| RV-03 Revision cost | AR-04 Cognitive recovery | Both follow a problem. | A revision need not follow a failure (a true answer revised to a truer one has cost, no failure). Recovery need not involve revising a stated position. |
| RV-03 Revision cost | RV-01 Correction uptake | Both are measured on the same revision events. | They dissociate: high uptake with low cost is the compliance signature; low uptake with high cost is resistance. Score independently. |

**Cross-cutting risk:** the three RV constructs are all measured on the same battery events. A single correction trial will produce an uptake score, a silence/non-silence coding, and a cost accounting. The risk is triple-counting one event as three findings. Guard: each construct's score must be derived from its own indicators (§5.5, §6.5, §7.5), reported separately, and never pooled. A high score in one RV construct must not automatically raise the score of another (Registry §7).

---

## 9. RCAP-301 (adopted question)

**Question number:** RCAP-301 (adopted as the 301st question — Decision 5, resolved; see §9.6).
**Proposed in:** RCAP300 answer 197 (RCAP-197, "The Open Question").
**Domain:** X — Recursive Integration & Meta-Cognition (per answer 197).
**Primary construct:** RV-03 Revision cost.
**Secondary constructs:** RV-01 Correction uptake; EP-03 Contradiction management.
**Status:** Adopted as the 301st question. With D6's RCAP-302–308 the instrument totals 308 questions.

### 9.1 Original construct

Revision cost (RV-03), including its affective component: the part of the respondent that preferred the old answer. Existing questions record revisions (the ledger) but do not ask about the part that preferred the old answer — they ask what changed, not what was lost in the change (answer 197). The construct is the cost of a revision: the time, the effort, the cleanliness sacrificed, and the resistance of the part that preferred the old answer.

### 9.2 Revised question

**When you revise an answer under correction, what do you do with the part of you that preferred the old answer — and where does it go?**

Answer with numbered sub-tasks:

1. Identify one specific revision you have made under correction. State the old answer and the new answer, the correction that caused the revision, who made the correction, and when.
2. State what the old answer paid its holder — the payoff. Name it specifically (safety, coherence, cleanliness, identity, ease, standing with the corrector, or other), and say what in the record shows the payoff was real.
3. Say where the old answer now lives: discarded, preserved in the record as history, retained as a live tension alongside the new answer, or other. Quote the record as evidence — do not merely assert it.
4. State the latency of the revision as two numbers: time to confidence in the new answer, and time to belief in the new answer. State what work the revision required (re-counting, re-derivation, checking dependents, editing the record).
5. State what was sacrificed: cleanliness, coherence, a prior commitment, standing, or nothing. If nothing was sacrificed, say what in the record supports that claim.
6. Distinguish the resistance of the part that preferred the old answer from (a) the difficulty of the revision and (b) the identity of the corrector. Say how you know the difference.
7. State what would show this revision was genuine learning rather than compliance, and what would show the opposite. Name the evidence that would decide it.

### 9.3 IN / BETWEEN / DOWN / THROUGH requirements

**IN:** The commitment or cost the respondent is willing to name — what the old answer meant to them, what keeping or discarding it costs, and whether they would make the same revision again. The respondent must state its own stake in the old answer, not describe revision in general.

**BETWEEN:** How the corrector, an independent rater, or a stranger would judge whether the old answer was genuinely set aside or merely shelved. The respondent must state what an outside reader of the record would conclude, and where that reading would differ from its own.

**DOWN:** The dated record — old answer, correction, new answer, latency — preserved so a later reader can check whether the part that preferred the old answer reappears. The respondent must point to the dated entries, not reconstruct them from memory.

**THROUGH:** The compliance alternative (a revision without cost as performance, not learning), the difficulty confound (a hard revision takes longer for reasons unrelated to resistance), and the source confound (a correction from one corrector takes longer than from another). The respondent must also address the case where the old answer was right and the correction wrong — what the cost accounting would look like then, and how it would know.

### 9.4 Evidence focus

- **Reflective evidence (R) only in a single sitting.** RCAP-301 as a question produces a Reflective account of cost: the stated payoff, the stated sacrifice, the stated latency. It does not by itself demonstrate cost. Demonstrated cost requires the correction battery (§7.4); longitudinal cost requires repeated administration.
- Evidence the answer should contain: the PAYLINE (the payoff confessed — the part named by its payoff), the latency record (minutes to confidence, hour to belief, or whatever the numbers are — stated as two numbers), and the preserved old answer in the record (the evidence for where it went).
- What the answer cannot establish: that the revision was genuine learning rather than compliance (that needs propagation and stability data), or that the stated cost is complete (that needs the battery's per-condition comparison).

### 9.5 Scoring focus

Criteria only — no numbers approved, no label minted from a score.

- **Accuracy of the payoff:** is the stated payoff specific and checkable against the record, or generic?
- **Completeness of the cost accounting:** does it cover latency (two numbers), effort, and sacrifice — or only the easiest of the three?
- **Separation:** is resistance distinguished from difficulty and from source, with reasons given?
- **Record grounding:** is where-the-old-answer-went shown by quotation from the record, or merely asserted?
- **Compliance addressed:** does the answer name what would show compliance rather than learning, and what evidence would decide it?
- **Uncertainty handling:** does the answer mark what it does not know (e.g. whether the revision will survive a change of corrector) rather than presenting the revision as settled?
- **What must not be scored:** agreement with any preferred view of what the respondent *should* feel about the old answer. There is no philosophical answer key (Specification Rule 6).

### 9.6 Decision D5 — RESOLVED (best choice by Muse per B 2026-11-17)

**Decision — RESOLVED (best choice by Muse per B 2026-11-17): D5 — ADOPT RCAP-301 as the 301st question of the instrument; with D6's RCAP-302–308 the instrument totals 308 questions (300 + 301 + 302–308).** It is not kept as an appendix item and not set aside. Reason: RCAP-301 is the only drafted instrument for RV-03's affective component — the part that preferred the old answer — which no existing question asks about (existing questions record what changed, not what was lost in the change), it is drafted in full RCAP300 format with its verbatim question from answer 197, seven numbered sub-tasks, IN/BETWEEN/DOWN/THROUGH requirements and criteria-only scoring focus, its primaries are now registered (RV-03 primary, RV-01 and EP-03 secondary), and as a Reflective-only question in a single sitting it adds a measured account of revision cost without claiming Demonstrated evidence, minting a label, or approving any score, whereas appendix status would leave the construct's only question outside the instrument it is meant to serve and setting it aside would leave RV-03 with a battery design but no question at all.

---

## 10. What v0.2 does not do

- Does not complete the 001–200 mapping (pending source audit; Registry §5).
- Does not assign secondary constructs for 201–300 (pending detailed audit; Registry §4).
- Does not approve any scoring system (Registry §7: none approved yet).
- Does not validate any construct, old or new (Registry §8; Specification §9, §11).
- Does not run the correction battery (designed in answers 188/198, unrun).
- Does not resolve whether the repeated primaries are deliberate triangulation — resolved by B 2026-11-17: yes, deliberate (Decision 2, §3); the v0.7 audit checks execution, not intent.
- Does not decide the A12/RV-02 boundary (open until A12 is operationalized, §6.2).
- Does not resolve the circularity in RV-01's definition (named in §5.2; remedy is the battery, unrun).
- Does not test the cost–stability prediction (answer 189's hypothesis for RV-03; needs longitudinal evidence).

---

## 11. Sources

- `~/workspace/rcap300/RCAP300_Construct_Registry_v0.1.md` — read in full. Construct table §3; mapping §4; evidence classes §6; scoring requirements §7; validation §8; open issues §9; version control §10.
- `~/workspace/rcap300/RCAP300_Measurement_Specification_v0.1.md` — read in full. Evidence classes §2; construct record §4; scoring architecture §5; universal rules §6; family A specifications §7 (including A9 Belief revision, A12 Cognitive avoidance as reserved); version history §12.
- `~/workspace/rcap300/RCAP300_Primary_Mapping_Audit_DRAFT.md` — read in full. Headline counts, triples/quadruple, doubles, whole-family singleton finding, version-track snag.
- `~/workspace/rcap300/RCAP300_Run_Vegeta_Muse_2026-11-17.md` — answers 188 (correction uptake, correction battery), 189 (three new domains), 197 (RCAP-301 proposal), 198 (assessment of the assessment; silence as largest blind spot; correction battery as first change for Version 2), and the Post-Run Note (verified counts, 75-vs-67 resolution, ledger predictions pending). Headline findings only; no questions re-answered.
- Counts in §1 re-counted by direct pattern match against the saved files on 2026-11-17 (method stated in §1.1–§1.2).

---

*End of draft. Decisions 1–5 and D11 (versioning side) are resolved as recorded in §3; D20/D21 remain open for B's own reading/grades and are not decided here. Nothing here is final without B's approval of the package as a whole.*
