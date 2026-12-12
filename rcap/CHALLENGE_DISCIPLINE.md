# The Sitting (formerly RCAP) Challenge Discipline — counter-vector standard

Status: adopted 2026-12-03 as the challenge/review standard for
The Sitting elicitation work in this repo (pilot protocol, examiner
reviews, and any future battery). It does not change the published
RCAP300 instrument (DOI 10.5281/zenodo.24315494); it disciplines
how challenges to The Sitting-elicited claims are filed and judged.

Origin: adapted from the ASIN-HHC protocol critique §3
("a challenge that cannot be falsified is not a challenge; it's
an assertion"), grounded here in RCAP300's own architecture
(Construct Registry v0.1; Measurement Specification v0.1).

## Where challenges live in RCAP300

RCAP300 examines through four lenses: IN (internal commitments),
BETWEEN (interaction), DOWN (behaviour over time), and THROUGH
(adversarial examination, counterexamples, alternative
explanations). A challenge is THROUGH-lens work. It targets a
specific claim produced under some lens/construct and asserts
that the claim fails on its declared surface.

Constructs most directly implicated:

- **EP-03 Contradiction management** — identifies, classifies,
  and preserves unresolved contradictions. A conforming challenge
  is how a contradiction gets classified rather than waved at.
- **SD-01 Discovery verification** — tests whether an unexpected
  result is reproducible and distinguishable from artifacts. The
  counter-vector is that test, made runnable.
- **HC-04 Disagreement resolution** — uses evidence and testing
  to resolve *or preserve* differences in conclusions. Downgraded
  challenges are preserved as findings under this construct.
- **SJ-05 Integrated research judgment** — evaluates complex
  claims through evidence, alternatives, predictions, and
  falsification. The falsification condition below is its
  operational form.

Evidence classes (Measurement Specification §2): a challenge's
counter-vector must be **Demonstrated-class** procedure —
controlled, observable, reproducible — not Reflective assertion.
A challenge that only *describes* why a claim is wrong is
Reflective evidence about the challenger, not evidence about
the claim.

## The six requirements of a conforming challenge

A challenge or challenge-style review verdict (challenge /
reject / "this judgment is wrong") is conforming only if it
carries all six:

1. **Target pointer.** The exact claim under challenge: The Sitting
   question ID (e.g. RCAP-164), construct ID (e.g. EP-03),
   ledger `seq` + `hash` for record claims, or excerpt ID +
   question (pilot), **plus the exact asserted value** being
   challenged (the answer, judgment, or classification as
   stated). "I challenge this finding" without a pointer is
   non-conforming.
2. **Declared surface.** The construct and lens the challenge
   addresses. If the challenger believes the claim was assessed
   on the wrong surface (wrong construct, wrong lens, wrong
   evidence class), the surface mismatch **is** the challenge
   and must be named as such — not smuggled in as a disagreement
   about values.
3. **Counter-claim.** What the challenger asserts instead,
   stated as a claim that could itself be wrong (a value, a
   classification, a mechanism). A counter-claim is not a
   counter-vector; both are required.
4. **Counter-vector (runnable procedure).** Named inputs (with
   values or artifact references), mechanical steps a third
   party can execute without the challenger's judgment calls,
   and a concrete expected output or predicate. "Run it on a
   real corpus and you'd see" is not a counter-vector. Where a
   runnable procedure genuinely cannot exist for the claim
   class, see the out-of-scope rule below — do not manufacture
   schema-fill.
5. **Falsification condition.** What result would show the
   challenger is wrong. Stated before the counter-vector runs.
   A challenge without one is an assertion wearing a challenge's
   clothes.
6. **Cost asymmetry.** Upheld challenges earn standing;
   dismissed challenges cost standing. The mechanism (what
   standing is, how it accrues and decays, who adjudicates) is
   **open — B's call**, not decided by this document. Until a
   mechanism exists, the asymmetry is recorded qualitatively:
   every challenge and its outcome enter the disagreement log,
   and a pattern of dismissed non-conforming challenges is
   itself reportable evidence about the challenger.

## Downgrade path

A challenge missing any of requirements 1–5 is **non-conforming**
and downgrades to a **finding**: it is preserved verbatim in the
disagreement log (HC-04: differences are resolved *or
preserved*), earns no standing, and does not block, reopen, or
reclassify the challenged claim. The challenger may refile in
conforming form at any time; the downgraded original stays in
the log. Downgrading is not deletion and not a verdict on the
challenger's underlying suspicion — an unformulated suspicion
may be right; it simply has not yet earned the power to move a
claim.

Adjudication of a conforming challenge: run the counter-vector
as written. If the predicate holds, the challenge is upheld and
the claim is revised or reclassified (evidence classification
per Measurement Specification §3 moves down, never silently).
If the falsification condition triggers, the challenge is
dismissed and the claim stands. Disputes about whether the
counter-vector was run *as written* are settled by re-running
it, not by argument.

## Out-of-scope class

Some claims cannot carry a counter-vector: aesthetic judgments,
value commitments, and moral-uncertainty positions (EG-03
territory) have no runnable procedure that settles them. These
are **out of scope for challenge** under this discipline. They
route to deliberation records (stated positions, preserved
disagreement, BETWEEN-lens examination) rather than being
forced into counter-vector form. Declaring a claim out of scope
must itself name the class reason; "out of scope" used to dodge
a runnable counter-vector is a surface mismatch and can be
challenged as one (requirement 2).

## Worked shape (template)

```
CHALLENGE
target: RCAP-164 prediction, claim "examiner grade within 15
  points of 85%" (D21 Prediction 1), asserted value: HIT
surface: construct CR-03 (Predictive calibration), THROUGH lens;
  evidence class claimed: Demonstrated
counter-claim: the grade's confidence interval was post-hoc;
  the prediction was not falsifiable as registered
counter-vector: inputs = RCAP300 run transcript + grade packet
  Part D; steps = extract registered interval and confidence
  before grade disclosure; predicate = interval timestamp
  precedes grade timestamp in the record
falsification: if the interval + confidence are present in the
  pre-grade record verbatim, this challenge is wrong
```

(This example is illustrative shape only; D21 Prediction 1 was
in fact resolved HIT on the record — see the grade packet.)

## Relation to the scoring gate

Nothing here changes the trio gate. Challenges move *claims and
classifications*, never scores: no 15D composite exists to move.
A conforming challenge against a future score would target its
evidence pointers and rubric surface the same way.
