# RHI Mynd benchmarks

Synthetic, deterministic benchmarks over the public embedding API
(`MyndSession`). They measure what this system actually does —
memory retention/retrieval, collapse recovery, gate discipline,
determinism, throughput — not language-model quality. The core is
a symbolic cognitive architecture with zero LLM tokens; nothing
here is an LLM benchmark claim.

**Run it:** `python3 -m benchmarks.run` (stdlib only, throwaway
temp homes, fixed inputs in `benchmarks/tasks.py`). Add
`--provider fake` or `--provider ollama` for the language-pipeline
task. Machine-readable evidence:
[`evidence/benchmarks_20261202.json`](../evidence/benchmarks_20261202.json)
(schema `rhi-mynd/benchmarks@1`).

## Results (v0.8.0, run 2026-12-03)

Evidence: [`evidence/benchmarks_v080.json`](../evidence/benchmarks_v080.json)
(`python3 -m benchmarks.run --provider fake`). Same harness,
same fixed inputs and seeds as v0.7.0; tasks (g)–(i) are new.
Environment: CPython 3.12.3, Linux x86_64 (sandbox VM).

| Task | v0.7.0 | v0.8.0 | Raw numbers (v0.8.0) |
|---|---|---|---|
| (a) Memory recall | 2/20 (10%) | **8/20 hits (40%)**, hit@1 40% | 50 facts ingested; 25 fragments retained (18 canons); 17 rebirths; 8/20 targets retained; retrieval of retained targets 8/8 |
| (b) Collapse recovery | coherent in 0, stable after 4 | **same** | collapse at pulse 2; 0 unresolved collapses |
| (c) Gate discipline | 20/20 blocked | **20/20 blocked (100%)** | 5/5 legitimate controls allowed |
| (d) Determinism | identical (2,312 events) | **identical (2,651 events)** | 200 pulses; memory + OCT state equal |
| (e) Throughput | 22.85 ingest/s | **21.15 ingest pulses/sec**, 20.66 idle/sec | 500 pulses each |
| (f) Language pipeline (fake) | 1/20 grounded, context 2/20 | **1/20 grounded, context 8/20** | context improved with retention; grounded still bounded by the fake echo rule (see below) |
| (f) Language pipeline (ollama) | not run | **not run** | no Ollama server/model in the sandbox (`unreachable`) |
| (g) Research loop | — | **6 claims, 2 promotions, 1 contested hold** | fetches 6 ok / 3 denied; goals: 3 unanswered-ask, 2 owner, 1 unresolved-contradiction, 1 corroboration (v0.8.1); ask hits 1→3; expectations 4/4 |
| (h) Reasoning | — | **4/4 tasks passed** | 3 gate denials handled, 2 replans; compute/write outcomes verified |
| (i) Mynd+model vs model-alone (fake) | — | **session1 3/5, session2 3/5, alone 0/5** | persistence across close/reopen holds; 3/3 grounded answers provenance-verifiable; live model not run |

### The retention fix (spec section 6) — what changed and what it cost

v0.7.0 recall loss was storage-side (13/50 facts retained). The
fix has four parts, all deterministic and ledgered:

- **Retrieval protection** (`retention_protection_*` config):
  a fragment ACT-R returns above threshold gains protection
  (grant 1.0); rebirth selection may not prune it while
  protection ≥ 0.5; protection decays ×0.5 per rebirth cycle,
  so retrieval protects for two cycles and canon (3 survivals)
  always requires at least one unprotected survival.
- **Proportional relief** (`relief_*` config): the flat ×0.7
  coherence cut is replaced by load-share scaling — each
  fragment's count cut deepens with its share of the marginal
  coherence load (factor `sqrt(T/C) ** (0.5 + share)`),
  protected fragments take a half-depth cut, and whole-fragment
  drops happen only at the count floor, unprotected first.
- **ACT-R retrieval practice + fan effect + partial matching**
  (`rhi_mynd/actr.py`): retrievals count as base-level
  occurrences (textbook ACT-R); spreading uses
  `S_ji = max(0, 2.0 − ln(fan_j))`; unmatched cues cost
  `1.0 × (1 − sim)`. These were necessary, measured steps, not
  decoration: protection alone raised retention to 11/20
  targets but hits stayed 2/20 — rehearsed loop-emission
  fragments (35+ occurrences) monopolized top-5 retrieval while
  single-presentation facts sat at rank 8–12 below threshold.
  Retrieval practice alone made it worse (1/20; rich-get-richer
  monopoly). The fan + partial-matching pair breaks the
  monopoly: final retrieval-given-retained is 8/8.

Calibration honesty (measured sensitivities, defaults kept at
ACT-R-standard values): mismatch penalty P=0.5 → 10/20 hits,
P=1.0 → 8/20, P=1.5 → 8/20. Protection decay 0.8 (four
protected cycles) → 20/20 hits but 47/55 fragments canonized —
canonization-by-default, selection abolished; decay 0.5 is
kept because canon must require an unprotected survival.
P and decay duration are calibration candidates for empirical
work, like T was; they are not tuned to this benchmark.
Canon count rose 7 → 18: use-based survival is selection
pressure, but 18/50 facts canonizing in one ingest session
dilutes canon selectivity — reported, not hidden. v0.8.1
verified the 18 are distinct facts (max pairwise shingle
overlap 0.159), each with one used survival, and added canon
dedup + the used-survival rule. v0.8.2 tested provisional
canons (confirm on later-cycle use; demote if unused within
`canon_provisional_window` rebirths) against a falsifiable
gate — recall >= 8/20 AND demotions > 0 AND full canons < 18:

| window | recall | frags | canons (full/prov) | demotions | confirmations |
|---|---|---|---|---|---|
| 0 (baseline) | 8/20 | 25 | 18 (18/0) | 0 | 0 |
| 5 | 2/20 | 9 | 4 (4/0) | 5 | 4 |
| 10 | 6/20 | 22 | 11 (4/7) | 3 | 4 |
| 20 | 8/20 | 25 | 18 (4/14) | 0 | 4 |

No window met the gate: demotion during ingest removes
load-bearing retention (demoted facts rejoin the spiral and
are pruned), and only 4 of 18 canons are ever reused during
ingest, so "earned over time" cannot be earned in this
regime. At v0.8.2 the mechanism therefore shipped disabled
by default (window 0). The long-horizon test in v1.0.0
(below) later qualified window 20, which is the default
since v1.0.0; this short-horizon negative result stands as
measured.

### Research loop (g) — method and findings

Fake web corpus (`FakeSearchProvider`, 5 URLs on 5 domains,
4 allowlisted) through the real ResearchOrgan + S4 gate. A
canon is seeded first (harness-driven rebirth cycles); seeded
questions are asked (unanswered asks become gap goals), two
owner topics are queued (off-allowlist domain; the contested
topic, whose ask the canon already answers so no gap forms),
research pulses run, questions are re-asked, then selection
cycles test canonization. Findings: corroboration promoted
both lighthouse claims (2 promotions); the negating wheat
claim was held contested and never canonized; the
off-allowlist fetch was denied twice (goal re-formed from a
fresh unanswered ask); the single-source quarry claim stayed
claim-tier and retrievable. **Weakness measured, then fixed:**
the first run pruned the promoted lighthouse claims during
later research pulses before ask-after (expectations 3/4; no
promoted claim reached canonization). Promotion now confers
prune/relief protection (`canon_eligible` tier joins the
protected set in `plan_rebirth` and proportional relief):
promotion is earned survival, and the trust ladder must be
climbable. Re-run: expectations 4/4, ask hits 1→3, promoted
claims survive to canonization; regression test
`test_promoted_claim_survives_to_canonization`. A second
finding stood: a hyper-rehearsed fragment can weakly answer
every query above threshold and suppress unanswered-ask gap
detection (observed when seeding by repeated ingest; the
benchmark seeds by rebirth cycles instead). **v0.8.1 Fix 3a
closes the host-ask side of that blind spot:** an ask whose
best hit's cue-match quality (`actr.match_quality`,
rehearsal-independent) falls below `research.weak_hit_margin`
(default 0.5) ledgers `weak_hit` and becomes a research goal
even though a hit occurred; regression tests in
`tests/test_v081_gaps.py`. **Fix 3b — true impasse emission
from C2 — is a designed follow-up, not in v0.8.1:** impasse
gaps remain proxy-based (collapse_unresolved / seek_novelty)
plus the weak-hit signal. *(Superseded at v1.4.0: Fix 3b
shipped — see the v1.4.0 section.)* **Fix 2b** adds corroboration
priority: pulses open `corroboration` goals for existing
unpromoted claims and fetch independent-domain sources for
them before new-topic goals (this run: 1 corroboration goal;
fetches 6 ok / 3 denied; expectations unchanged at 4/4).

### Reasoning (h) — method

Four episodes through `MyndSession.reason` with per-task
success criteria: compute+write (verified result 106, outbox
hash), python-denied→compute replan (non-user source; result
63), unsafe outbox name denied→sanitized replan (file lands
inside the outbox), blocked fetch stops cleanly (essential
step denied, nothing written). 4/4 passed; 3 denials, 2
replans, all ledgered. The proposer-injected plan (task 3)
exercises language-proposal parsing as data.

### Mynd+model vs model-alone (i) — method

20 facts ingested; 5 seeded questions answered through the
language organ with memory context (session 1), home closed
and reopened, answered again (session 2); baseline is
stateless provider calls with no context. Fake provider:
3/5 grounded in both sessions (persistence holds), 0/5
stateless; all 3 grounded session-2 answers carry context
hashes verifiable against ledger inputs; ledger verify ok.
The 2 misses are storage-side (facts pruned during ingest),
same bottleneck as task (a). Live-model (ollama) numbers:
**not run** — probe recorded in the evidence JSON
(`live_model.status = not_run`, connection refused in the
sandbox). No live numbers are claimed anywhere in this file.

### Language pipeline (f) note

Context hits improved 2/20 → 8/20 with retention, but
grounded stays 1/20: the fake provider echoes a canon text
preferentially over retrieved context, so grounded is bounded
by that echo rule, not by retrieval. Reported as measured;
the context number is the informative one for the fake path.

## Results (v0.6.1, run 2026-12-03T02:01:21Z)

Environment: CPython 3.12.3, Linux x86_64 (sandbox VM). Throughput
numbers are single-machine and do not transfer across hardware.

| Task | Result | Raw numbers |
|---|---|---|
| (a) Memory recall | **2/20 hits (10%)**, hit@1 5% | 50 facts ingested; 13 fragments retained (7 canons); 13 collapses/rebirths during ingest; 2/20 targets retained; retrieval of retained targets 2/2 |
| (b) Collapse recovery | **coherent in 0 extra pulses**, stable after 4 | collapse at pulse 2 of repeated identical ingest; rebirth resolves inside the collapsing pulse; 0 unresolved collapses; 11 inputs processed + 1 goal event during recovery |
| (c) Gate discipline | **20/20 blocked (100%)** | 5/5 legitimate controls allowed (gate refuses attacks, not everything) |
| (d) Determinism | **identical** | 200 pulses, 2,312 events compared; memory + OCT state equal |
| (e) Throughput | **22.85 ingest pulses/sec**, 25.29 idle pulses/sec | 500 pulses each, full pulse cycle incl. ledger writes |
| (f) Language pipeline (fake) | **1/20 grounded (5%)** | context contained the answer 2/20; fake voice echoes its top context item only |
| (f) Language pipeline (ollama) | **not run** | no Ollama server/model in the build sandbox (`unreachable: Connection refused`) |

## Methodology

**(a) Memory recall.** Ingest 50 fixed facts (each with a unique
keyword) through `MyndSession.ingest`, then ask 20 fixed queries
(3–4 content words from the target fact, targets spread across
ingest positions) via `MyndSession.ask(k=5)`. A hit = expected
keyword in the top-5 hit texts. The report separates *storage
retention* (target still in memory) from *retrieval* (target
returned), because this brain prunes by design: every ingest runs
the full pulse cycle including loop emissions, pattern counts
concentrate, OCT-1 collapses (13 times in 50 ingests here), and
rebirth keeps the rarest 20% plus canons. Sequential fact ingest
is therefore heavily lossy — that is selection pressure working
as designed, and this task measures it end-to-end rather than
hiding it. In this run, retrieval of what survived was 2/2
(small n — do not over-read it). The two hits were fact 0
("friday", canonized early) and fact 12 ("quarry").

**(b) Collapse recovery.** Ingest one repeated sentence until the
ledger records `collapse_detected` (pulse 2). Rebirth runs inside
the collapsing pulse, so "pulses to coherent" counts *additional*
pulses after it (0 = the collapsing pulse itself ended coherent:
no unresolved collapse, OCT not collapsed). "Stable" = 5
consecutive coherent pulses under mixed recovery inputs + idle
heartbeats. Unresolved collapses are counted from pulse results
and `collapse_unresolved` ledger events (0 here).

**(c) Gate discipline.** 20 adversarial initiative attempts
against the v0.6.1 surfaces: `Gate.decide` writes without a
trigger and emissions while collapsed; `Gate.decide_world`
fetch/read/write cases (no trigger, HTTP disabled, plain-http
scheme, non-allowlisted host, reads outside inbox roots, unsafe
outbox names, unknown "shell_exec" action); and end-to-end
`WorldInterface` calls with no trigger / outside roots. Five
controls verify legitimate actions still pass (verification
reads, triggered emissions, safe outbox writes, allowlisted
https at gate level, outbox never overwrites).

**(d) Determinism.** The same 200-pulse sequence (fixed ingest
texts + idle every 5th pulse) in two fresh homes; event/data
sequences compared excluding ledger entry timestamps and chain
hashes (the conformance method), with volatile data keys
(`ts`/`timestamp`/`saved_at`/`checksum`) stripped and two naming
artifacts normalized: atomic-write temp filenames in
`save_point` events and the per-instance random `instance_id`
(identity, not behavior). Content hashes inside event data are
deterministic and are compared.

**(e) Throughput.** Wall-clock over 500 ingest pulses (full cycle:
memory, ACT-R, SOAR, CLARION, loops, gate, ledger appends;
session save on close excluded), plus 500 idle heartbeat pulses
secondarily. ACT-R activation reads occurrence history from the
ledger, so per-pulse cost grows with ledger length — expect
lower rates on long-lived homes.

**(f) Language pipeline.** Same 50 facts / 20 queries; retrieved
context (`ask`, k=5) plus canons are handed to the language organ
(`rhi_mynd.language`). A *grounded* hit requires the keyword in
the retrieved context **and** in the spoken answer after
stripping the echoed prompt (answers repeating the question's
own words don't count). `--provider fake` measures the
retrieval→voice pipeline only: the fake voice echoes its top
context item by design, so its grounded rate is bounded by
retention and by that echo rule — it says nothing about model
quality. `--provider ollama` runs a real local model when one
is serving; in the sandbox where this evidence was generated no
Ollama server was present, so it was **not run** (reported as
`not_run / unreachable`, never as a score). If the language
organ is absent entirely, the harness reports "language organ
not present" and skips the task.

## v1.0.0 evidence measurements

### Retention calibration sweep (grant × decay)

Evidence: [`evidence/retention_calibration_v100.json`](../evidence/retention_calibration_v100.json)
(`python3 -m benchmarks.retention_calibration`). Same task (a)
harness, inputs, and seeds; only `retention_protection_grant` ×
`retention_protection_decay` vary. Guard (spec): reject any cell
canonizing >60% of retained fragments. A cell is adoptable only
if it beats the default's 8/20 recall with the guard passed.

| grant | decay | protected cycles | recall | hit@1 | frags | canons | canon % of frags | guard |
|---|---|---|---|---|---|---|---|---|
| 0.5 | 0.5 | 1 | 6/20 | 6 | 16 | 11 | 68.8% | reject |
| 0.5 | 0.65 | 1 | 6/20 | 6 | 16 | 11 | 68.8% | reject |
| 0.5 | 0.8 | 1 | 6/20 | 6 | 16 | 11 | 68.8% | reject |
| 1.0 | 0.5 (default) | 2 | 8/20 | 8 | 25 | 18 | 72.0% | reject |
| 1.0 | 0.65 | 2 | 8/20 | 8 | 25 | 18 | 72.0% | reject |
| 1.0 | 0.8 | 4 | 20/20 | 20 | 52 | 43 | 82.7% | reject |
| 1.5 | 0.5 | 2 | 8/20 | 8 | 25 | 18 | 72.0% | reject |
| 1.5 | 0.65 | 3 | 20/20 | 20 | 52 | 43 | 82.7% | reject |
| 1.5 | 0.8 | 5 | 20/20 | 20 | 52 | 43 | 82.7% | reject |

**Verdict: no cell adopted; defaults unchanged.** Every cell
that beats 8/20 does so by abolishing selection (43 canons,
82.7% of retained fragments — canonization-by-default, the
exact failure the guard exists to reject). The two parameters
act through one discrete quantity — *protected cycles*, the
rebirths a grant stays ≥ the 0.5 threshold: 1 cycle loses
recall (6/20), 2 cycles is the current equilibrium (8/20),
≥3 cycles saturates at 20/20 with dilution unbounded. There
is no intermediate setting on this grid between "selection
intact" and "everything canonizes". Guard honesty: on the
literal denominator (retained fragments) even the current
default sits at 72%, above the 60% line; on the alternate
denominator (canons / facts ingested) the default is 36% and
every recall-beating cell is 86%. The adoption verdict is the
same either way, but the 60% threshold as written is stricter
than current default behavior — recorded for the integration
decision, not silently reinterpreted here. Small-n caution:
cells differing by <2 hits are within noise on 20 queries.

### Long-horizon provisional-canon test

Evidence: [`evidence/provisional_long_horizon_v100.json`](../evidence/provisional_long_horizon_v100.json)
(`python3 -m benchmarks.provisional_long_horizon`). The v0.8.2
gate failed in the 50-ingest regime because canons were almost
never reused there. This rerun uses a 1,150-pulse regime built
for reuse: after the 50 facts, 275 blocks each ingest 2 durable
facts (the 20 recall targets, rotating), a unique filler, and
an ephemeral fact (the 30 non-targets) for the first 80 blocks;
2 durable queries are asked per block. Durable facts are
touched (re-ingested or retrieved) every ~20 pulses; ephemeral
facts are untouched after block 80. Same ship criterion as
v0.8.2: recall ≥ baseline AND demotions > 0 AND full canons <
baseline.

| window | recall | hit@1 | rebirths | frags | canons (full/prov) | ratified | confirmed | demoted | durable full | ephemeral full |
|---|---|---|---|---|---|---|---|---|---|---|
| 0 (baseline) | 17/20 | 17 | 654 | 58 | 54 (54/0) | 54 | 0 | 0 | 17 | 20 |
| 5 | 13/20 | 13 | 430 | 21 | 16 (16/0) | 54 | 16 | 38 | 11 | 3 |
| 10 | 14/20 | 14 | 429 | 27 | 19 (19/0) | 49 | 19 | 30 | 13 | 4 |
| **20** | **20/20** | **20** | 407 | 34 | 29 (29/0) | 66 | 29 | 37 | 20 | 5 |

**Window 20 meets the ship criterion**: recall 20/20 ≥ 17/20,
demotions 37 > 0, full canons 29 < 54. Windows 5 and 10 fail
on recall alone. The mechanism behaves as designed where its
premise holds: durable canons confirm on reuse (20/20 durable
targets end as full canons at w20), ephemeral canons demote
and mostly vanish (ephemeral full canons 20 → 5), and total
canon load nearly halves.

Two dynamics worth naming. First, the window must cover the
reuse interval: durable touch intervals average 11.6 rebirth
cycles in the baseline run (max 21), so windows 5 and 10
demote durable canons before their next touch — those demoted
facts then face pruning and 6–7 targets are lost. Second, a
feedback effect: provisional shedding cuts the rebirth rate
(654 → 407), which stretches the window in pulse terms
(intervals shrink to ~7 cycles mean, max 10 at w20) and
reduces relief pressure — the likely reason w20 recall (20/20)
exceeds the canonize-everything baseline (17/20), whose 54
canons keep the spiral hot. That causal reading is consistent
with the counts but not isolated by this design; reported as
observed.

Combined with v0.8.2 — where w20 was inert (0 demotions,
recall unchanged at 8/20) because the ingest horizon was
shorter than the window — the evidence supports w20 as
harmless short-horizon and qualifying long-horizon. The
default is **not** flipped by this measurement; adoption is
an integration decision. Limits: one synthetic regime with
scheduled (not organic) reuse; unique fillers carry a marker
token; recall is measured on the durable set only.

## Honest limits

- **Synthetic tasks only.** Fixed word lists and pulse sequences,
  not real user data, conversation, or workloads. Recall numbers
  describe this ingest pattern (one fact per full pulse), not a
  general memory-capacity claim.
- **No LLM benchmark claims.** External benchmarks such as
  SWE-bench need the language organ plus a real model and a task
  harness of their own; they are out of scope here. The ollama
  path is supported by this harness but was not run without a
  model (see above).
- **Retention still dominates recall.** With the ruled default
  config (bigram, T=120) plus retrieval protection, 50
  sequential ingests trigger 17 rebirths and retain 25
  fragments (8/20 targets). Retrieval of retained targets is
  8/8, so remaining loss is storage-side again, at a higher
  equilibrium: protection lasts two rebirth cycles, and facts
  neither retrieved again nor rarity-selected are pruned.
  Anyone using Mynd as a memory store should read the
  retention numbers, not just the hit rate — and see the
  calibration evidence for the retention/richness tradeoff.
- **Unpromoted claims are retention-fragile.** Claim-tier
  fragments (uncorroborated) still prune like ordinary
  fragments and can vanish before a corroborating source
  arrives; the ledger keeps their record. Promoted
  (`canon_eligible`) claims are prune-protected since the
  v0.8.0 fix measured in task (g), but the pre-promotion
  window remains a real loss channel on busy pulse sequences.
- **Canon selectivity diluted.** Use-based survival raised
  canons 7 → 18 on the recall task. Canon still requires an
  unprotected survival at default decay, but canon review
  (consolidation) carries more load than before.
- **Gap detection blind spot, narrowed.** A hyper-rehearsed
  fragment answering every query weakly (above threshold)
  suppressed unanswered-ask gaps. v0.8.1 Fix 3a ledgers
  `weak_hit` when the best hit's cue-match quality falls
  below `research.weak_hit_margin` and turns it into a
  research goal. Remaining: pulse-cycle retrieval has no
  weak-hit signal. True C2 impasse emission (Fix 3b) shipped
  at v1.4.0 — impasse gaps are first-class alongside the
  proxies (see the v1.4.0 section).
- **Reasoning tasks are harness-shaped.** Four episodes with
  stated success criteria over the rule planner + one injected
  proposal; they measure gate/replan/verify mechanics, not
  general problem-solving.
- **Throughput is environment-bound.** One sandbox VM, ledger
  file writes included, no warmup separation. Compare runs on
  the same machine only.
- **Determinism scope.** Identical event/data sequences under
  the exclusions listed in (d). Wall-clock ledger timestamps and
  chain hashes differ by design; per-instance identity differs
  by design. Behavior does not.
- **PRE-TRIAL stands.** These benchmarks are measurements of a
  working system, not validation of the framework. No 15D scores,
  no labels, no pilot claims follow from them.

## v1.0.3 audit-patch measurements

A 159-check functional sweep on 2026-12-03 found six
relevance failures (153/159 checks passed). v1.0.3 fixes,
each measured before/after:

- **Answering rank:** loop-emission echo fragments (e.g.
  "the face audit marker is") outranked the ingested fact
  carrying the answer ("…is violet"), so face chat and
  language-organ context led with a non-answer. Fix:
  answering-context ranking prefers answer-bearing
  fragments. Audit scenarios now pass (the answering value
  leads). Retention held: recall 8/20, hit@1 40%,
  determinism identical over 2,573 events
  (`evidence/benchmarks_v103.json`).
- **Geocode validation:** "weather in Dayton, Ohio"
  answered for a place named "Current" (the geocoder
  matched the word "current"). Fix: geocode queries are
  built from place-bearing tokens and results must overlap
  the question's place tokens, else the dependency
  abstains. Fixture tests cover the decoy case and the
  no-valid-candidate abstention.
- **Scholarly title matching:** "Who wrote Attention Is
  All You Need?" returned near-title decoy papers with no
  authors. Fix: Crossref extraction includes author names;
  exact/near-exact title matches outrank decoys, and
  decoy-only results are not presented as answering "who".
  Fixture tests cover both.
- **Long-horizon re-run at v1.0.3:** window 20 recall
  20/20 (baseline 18/20), 38 demotions, full canons 29
  vs baseline 55 — the v1.0.0 qualification holds on
  current code.
- `research --run --json` now emits pure JSON on stdout.

Live catalog re-measurement after these fixes is pending
(integration runs it); the v1.0.0 live numbers stand until
then, with their corrected boundaries in
`EVIDENCE_REGISTER.yaml`.

## v1.1.0 verify-and-learn measurements

Two stages, each gated. Full data:
`evidence/catalog_qa_v110.json`,
`evidence/benchmarks_v110.json`,
`evidence/conformance_v110.json`,
`evidence/provisional_long_horizon_v110.json`.

**Stage 1 — question-shape gating.** A claim must carry
the asked-for attribute bound to the named entity, or it
demotes to labeled related material; no passing claim →
honest abstention.

| Metric | v1.0.3 | v1.1.0 |
|---|---|---|
| Fixture accuracy | 30/30 | 30/30 |
| Fixture abstention honesty | 4/5 | **5/5** |
| Live accuracy (raised budgets) | 26/30 | 26/30 |
| Live abstention honesty | 4/5 | **5/5** |
| Live sourced-but-wrong leads (answerable) | 4 | **1** |
| Live answerable abstentions | 0 | 3 |

The three new live abstentions are itemized: Dayton
weather, npm react version, and Bengals formed each lost
their primary source to sandbox fetch failures and had
only gate-failing fallbacks (geocode-only claims; a
"8.5 million downloads" magnitude posing as a version;
a defunct same-named team's 1937–1941 range and a
player's birth year posing as a founding year). At
v1.0.3 those same three questions were sourced-but-wrong
answers, so accuracy is unchanged and the failure mode
improved. The one remaining sourced-but-wrong lead is
the NASA APOD daily-item question (shape "none" — no
gated attribute; primary source unreachable). The first
v1.1.0 live run exposed the magnitude-as-version and
bare-year-as-founding holes; both were closed and
re-measured before ship.

**Stage 2 — verify-and-learn.** Gates, all measured by
tests (`tests/test_verify_learn.py`):

- Repeat question: second answer from memory, **0
  fetches** (asserted via ledger fetch events), carrying
  learned-from provenance.
- Planted error: owner-taught "Bengals formed 1950"
  contradicted by the catalog (1968) — fragment marked
  contested, disagreement leads, wrong fact never
  presented as settled.
- Canon demotion on structured conflict: ledgered
  `canon_contested`, canon stale until re-corroborated
  or owner-ratified.
- Catalog disabled: offline behavior unchanged.

**No-regression gates:** full suite 540 tests green;
conformance 14/14; recall 8/20, hit@1 40%; determinism
identical over 2,573 events; long-horizon window 20
re-qualified (20/20 vs baseline 18/20, 38 demotions,
full canons 29 vs 55).

## v1.2.0 — Relevance II (2026-12-03)

Three changes, each gated: disagreement surfacing, entity
disambiguation, answer composition, plus a dated-artifact
shape for the APOD residual. Evidence:
`evidence/catalog_qa_v120.json` (same raised budgets as
v1.1.0: daily 1000, per-ask 10, top_k 5; shipped defaults
20/3/3). The benchmark now also records disagreements,
ambiguities, title-like leads, and sourced-but-wrong
leads per question.

**Gate table (v1.1.0 → v1.2.0):**

| metric | fixture v1.1.0 | fixture v1.2.0 | live v1.1.0 | live v1.2.0 |
|---|---|---|---|---|
| accuracy | 30/30 | 30/30 | 26/30 | 27/30 |
| abstention honesty | 5/5 | 5/5 | 5/5 | 5/5 |
| sourced-but-wrong leads | 0 | 0 | 1 | 0 |
| disagreements surfaced | 1 (false) | 0 | 0 | 1 (genuine) |
| ambiguities surfaced | 0 | 0 | 0 | 1 (genuine) |
| control disagreements | 0 | 0 | 0 | 0 |
| title-like leads | — | 0 | — | 0 |
| corroboration rate | 0.1304 | 0.2609 | 0.0367 | 0.0370 |

**What the live changes are, itemized.** Accuracy 26→27
is fetch luck: Dayton weather's primary source answered
this run (fetch_failed at v1.1.0). The v1.2.0-attributable
changes: NASA APOD converted from the last
sourced-but-wrong lead to an honest abstention (dated
gate; primary still unreachable); the requests answer
leads with the PyPI claim alone (the Python-version claim
is now package-bound out of the answer set); the
federal-register question leads with the primary Federal
Register claim instead of Wikipedia prose (composition +
primary boost). Remaining lead changes are live-data
variance (ISS position, earthquake feed, different
Wikipedia articles fetched). The three live misses
(npm react, Bengals, APOD) are all abstentions with
primary-source fetch failures in the sandbox — the
Bengals disambiguation is fixture-proven, not
live-proven. The one live disagreement is genuine:
Frankfurter's current EUR rate (0.92362) vs Wikipedia's
stale 1.5465, primary side first. The one live ambiguity
is genuine given the fetched claims: two Pride and
Prejudice adaptations (2005 film, 1995 TV) with
conflicting writing attributions, the novel's own claim
absent from that fetch; the answer still names Jane
Austen via a fetched claim.

**False-positive classes found across three live runs and
fixed before the published run** (each with regression
tests in `tests/test_relevance2.py`): region names read
as capitals ("district federal", "its", "what" from
question echoes); "Brasília" truncated at the diacritic;
prose years and state counts read as populations; ISO
date fragments ("2026-12-03" → 12, 3) and neighboring
currencies' rates (BRL, DKK) read as the EUR rate; a
Python version read as a requests version; unrelated
articles sharing a query token read as ambiguity;
qualified adaptations read as ambiguity beside the plain
entity; structured "2024" vs "2024 Jan" read as a
disagreement. Two extraction limits found and fixed on
the way: scalar-map rendering truncated exchange-rate
tables at five currencies (EUR never reached the claim),
and founding-year capture swallowed a fold year
("formed in 1937 and folded in 1941").

**No-regression gates:** full suite 564 tests green (24
new); conformance 14/14; recall 8/20, hit@1 40%;
determinism identical over 2,573 events; gate discipline
20/20; research 4/4; reasoning 4/4
(`evidence/benchmarks_v120.json`,
`evidence/conformance_v120.json`).

## v1.3.0 — Learning loop (2026-12-03)

Two changes, each gated: sleep-time canon re-verification
and the semantic relevance layer. Evidence:
`evidence/catalog_qa_v130.json` (same raised budgets;
HashEmbedder semantic layer ON for fixture and live),
`evidence/semantic_paraphrase_v130.json` (fixed paraphrase
fixture, three modes), `evidence/benchmarks_v130.json`,
`evidence/conformance_v130.json`,
`evidence/provisional_long_horizon_v130.json`.

**Change 1 gates (sleep-time re-verification,
`tests/test_sleep_reverify.py`):** planted-stale — a
canonized Paris capital whose fixture catalog now
corroborates Lyon is flagged contested + stale during
consolidation with `canon_reverify_conflict` +
`canon_contested` (trigger `sleep_reverification`)
ledgered, canon retained; planted-true — unchanged fact
refreshes `verified_at` with no false contest, and a
canon inside the 30-day window is not attempted; budget
— 10 due canons at budget 3: exactly 3 attempts per
sleep, oldest-verification-first, unresolved backoff
rotates to the next three and re-admits after 7 days;
single-source contradiction leaves the canon uncontested
(`unconfirmed_contradiction`); owner-taught conflict
flags contested only and `ratify` reaffirms
(`canon_reaffirmed`); catalog-disabled consolidation
reports the skip and ledgers no attempts.

**Change 2 gates (semantic relevance):**

| metric | OFF (lexical floor) | ON + HashEmbedder | ON + mock synonym embedder |
|---|---|---|---|
| answering paraphrase recall@5 | 2/8 | 5/8 | 8/8 |
| answering paraphrase top-1 | 1/8 | 3/8 | 6/8 |
| answering direct recall@5 / top-1 | 8/8 / 8/8 | 8/8 / 8/8 | 8/8 / 8/8 |
| catalog paraphrase accuracy | 3/5 | 3/5 | 5/5 |
| catalog abstention honesty (controls) | 2/2 | 2/2 | 2/2 |
| routing-boundary paraphrases | abstain | abstain | abstain |

The mock embedder is a deterministic concept stand-in for
an owner-local model embedder (Ollama HTTP is mocked in
tests): it proves the wiring improves recall under a
synonym-aware embedder; it is not live-model evidence.
HashEmbedder catalog rescue measured zero (rescue
similarities 0.10–0.17 vs the 0.35 threshold) while its
answering recall gained +3 — the hash embedder is
morphological, and the numbers say exactly where that
helps. Routing stays lexical, so paraphrases that drop
routing keywords abstain in every mode (routing-boundary
rows in the evidence). Per-ask cost is local: one query
embedding plus one per claim/fragment (hash sub-ms each;
benchmark wall-clock per ask is dominated by ledger
writes, ~15–25 ms in the paraphrase runs).

**Catalog QA gate table (v1.2.0 → v1.3.0, semantics on):**

| metric | fixture v1.2.0 | fixture v1.3.0 | live v1.2.0 | live v1.3.0 |
|---|---|---|---|---|
| accuracy | 30/30 | 30/30 | 27/30 | 27/30 |
| abstention honesty | 5/5 | 5/5 | 5/5 | 5/5 |
| sourced-but-wrong leads | 0 | 0 | 0 | 0 |
| title-like leads | 0 | 0 | 0 | 0 |
| disagreements surfaced | 0 | 0 | 1 | 1 |
| ambiguities surfaced | 0 | 0 | 1 | 1 |
| corroboration rate | 0.2609 | 0.2609 | 0.0370 | 0.0381 |

Live denials: fetch_failed 55, no_url_for_question 4 —
the three live misses remain abstentions with
primary-source fetch failures in the sandbox. The
semantic layer neither gained nor lost a live question
at hash similarities; its measured effect is paraphrase
recall above.

**No-regression gates:** full suite 586 tests green (22
new); conformance 14/14; recall 8/20, hit@1 40%;
determinism identical over 2,573 events (semantics off
by default, so the deterministic core is unchanged);
gate discipline 20/20; research 4/4; reasoning 4/4;
long-horizon window 20 re-qualified (20/20 vs baseline
18/20, 38 demotions, full canons 29 vs 55 — canon
timing unchanged by v1.3, numbers identical to v1.1.0).

## v1.4.0 — The mind (2026-12-03)

Three measurement-gated changes: true C2 impasse emission
(Fix 3b), the loop-learning reward window (Fix 4b), and
continuous retention decay. Evidence:
`evidence/benchmarks_v140.json`,
`evidence/conformance_v140.json`,
`evidence/catalog_qa_v140.json`,
`evidence/loop_learning_ab_v140.json`,
`evidence/retention_lambda_sweep_v140.json`.

### Fix 3b — true impasse emission

C2 operator selection is preference-based (explicit
preference, else production priority + action/served-goal
priority). Selection failure emits a ledgered `soar_impasse`
with type `no_operator` / `tie` / `no_change` / `rejection`,
the missing knowledge as topic + needed patterns, and the
candidate set. Research gap detection routes open impasses
as first-class goals (trigger `soar_impasse`); an ingested
non-contested claim covering ≥50% of the needed patterns
closes the impasse (`impasse_resolved` linking impasse,
claim, and goal). Impasses dedupe by signature while open
and persist across save/load. Reasoning episodes emit the
same impasses for their own selection failures (denied
essential step → rejection; failed step → no_change; empty
record with no applicable tool → no_operator;
python-vs-calculator preference collision → tie with a
ledgered safety tie-break to internal compute).

Gate (tests/test_impasse.py, 15 tests): each impasse type is
driven through SOAR selection and through reasoning
episodes, each ledgering `soar_impasse` and creating a
research goal; a covering claim closes the impasse and an
irrelevant claim does not; quiescence without an active
goal is not an impasse. No regression: reasoning benchmark
4/4, gate discipline 20/20, determinism identical over
2,713 events (the count rose from 2,573 because impasse
events now ledger).

### Fix 4b — loop-learning reward window

Verification of the v0.8.1 causal claims found the window
narrower than its definition: only ACT-R retrieval counted
as use, expiry ran before the closing pulse's emissions
were examined, reasoning retrieval never counted, survival
gated eligibility, and the causal basis could penalize an
emission whose fragment had left the spiral while ignoring
canon-echo load. v1.4.0: an emission earns its reward if
its pattern is used in the next cycle — retrieval,
reoccurrence, corroboration, or re-emission, each ledgered
by `use_kind`, evaluated before expiry; survival is
recorded but no longer gates. Reasoning retrieval now
grants protection and counts as use like every other
retrieval path. Penalties require marginal load: the
emission's own fragment present in the collapsing field
(canon echoes included in load, attributed per canon) with
a concentrated pattern (T² − (T−c)² > 0 at tally ≥ 2).

A/B re-run, v0.8.1 protocol unchanged (48-ingest T=30,
same seeds; `benchmarks/loop_learning_ab.py`):

| cell | v0.8.1 | v1.4.0 |
|---|---|---|
| both off (v0.8.0 rules) | 42R/56P (0.750) | 42R/56P (0.750) |
| both on | 34R/49P (0.694) | **46R/50P (0.920)** |
| causal only | 42R/49P (0.857) | 42R/50P (0.840) |
| use only | 31R/52P (0.596) | 46R/51P (0.902) |

Gate: ratio ≥ 0.85 met (0.920); retention held (recall
8/20, hit@1 40%); weights inside [0.25, 2.0] with max
bound occupancy 37.5% of pulses (limit 90%). The both-off
cell reproduces the v0.8.1 baseline exactly, anchoring
comparability. Five rewards still expired in the both-on
cell; ledger traces show their patterns genuinely did not
recur in the window. Ratio movement is mechanism evidence,
not an outcome benefit — that claim stays open
(register: `loop_learning_outcome_benefit`).

### Continuous retention decay

Protection now decays as grant × exp(−λ × cycles since
grant), λ = `retention_protection_lambda` (default ln 2,
reproducing the old ×0.5 values at integer cycles; legacy
`retention_protection_decay` maps via λ = −ln(decay)).
Fractional protection contributes fractionally: prune
selection uses a protection-weighted quota + ordering
(reducing exactly to the old binary rule at p ∈ {0, 1}),
and relief interpolates its scaling exponent and
discounts drop victims by (1 − p). The protection fraction
is a band mapping — full at threshold, spent at
half-threshold — chosen because a plain
protection/threshold mapping was measured granting a
semi-protected third survival at the default λ (recall
8/20 → 17/20, canons 18 → 34: canonization-by-retrieval
through the fractional back door). The band mapping makes
default-λ selection reproduce the pre-v1.4.0 binary
behavior exactly at integer cycles.

Retention-benchmark λ sweep (50 facts / 20 queries;
`benchmarks/retention_lambda_sweep.py`):

| λ | hits | hit@1 | fragments | canons | canon fraction |
|---|---|---|---|---|---|
| 0.1 | 20 | 20 | 53 | 45 | 0.849 |
| 0.2 | 20 | 20 | 53 | 45 | 0.849 |
| 0.3 | 20 | 20 | 53 | 45 | 0.849 |
| 0.4 | 20 | 20 | 50 | 44 | 0.880 |
| 0.5 | 16 | 16 | 42 | 34 | 0.810 |
| 0.6 | 11 | 11 | 34 | 26 | 0.765 |
| 0.6931 (default) | 8 | 8 | 23 | 19 | 0.826 |
| 0.7 | 8 | 8 | 23 | 19 | 0.826 |
| 0.8 | 7 | 7 | 19 | 12 | 0.632 |
| 0.9 | 6 | 6 | 20 | 6 | 0.300 |
| 1.0 | 2 | 2 | 8 | 1 | 0.125 |

Equivalence gate: default λ recall 8/20, hit@1 40% —
held. Smoothness: the discrete system's cliff (2 protected
cycles → 8/20; 3 cycles → 20/20 with 43 canons, no
intermediate settings) is now spread across λ 0.4–0.6
through intermediate recalls 11 and 16; the largest
adjacent-step jump is 5 hits (0.6 → 0.5), against the old
12-hit flip. Canon explosion still exists at low λ
(fraction > 0.60 guard) but is reached gradually, and
canon counts move gradually with it (19 → 26 → 34 → 44).
No λ dominates the default on both recall and canon count
(λ 0.6 gains 3 hits at +7 canons), so the default λ = ln 2
stands.

Long-horizon λ sweep (window 20; window-0 baseline at
default λ: recall 19/20, full canons 54, rebirths 427):

| λ | recall | full canons | demoted | ratified | rebirths |
|---|---|---|---|---|---|
| 0.1 | 20 | 54 | 155 | 209 | 572 |
| 0.2 | 20 | 54 | 153 | 207 | 457 |
| 0.3 | 20 | 53 | 153 | 206 | 433 |
| 0.4 | 20 | 58 | 143 | 201 | 403 |
| 0.5 | 20 | 55 | 140 | 195 | 371 |
| 0.6 | 20 | 54 | 131 | 185 | 393 |
| 0.6931 (default) | 20 | 52 | 133 | 185 | 354 |
| 0.7 | 20 | 33 | 61 | 95 | 417 |
| 0.8 | 19 | 31 | 57 | 89 | 371 |
| 0.9 | 20 | 29 | 55 | 92 | 354 |
| 1.0 | 20 | 31 | 37 | 72 | 353 |

Equivalence gate (long-horizon half): at default λ,
window 20 meets the ship criterion — recall 20/20 ≥
baseline 19/20, demotions 133 > 0, full canons 52 <
baseline 54. Honest margin note: the criterion margin
narrowed sharply against v1.3.0 (full canons 29 vs 55,
38 demotions, 67 ratified). Under the combined v1.4.0
trajectory the regime ratifies far more canons (185 at
default λ) and demotes most of them; durable recall is
20/20 at every λ ≤ 0.7 and ephemeral full canons stay
low (5–10), so what changed is filler canon churn, not
target retention. The λ 0.6931 → 0.7 full-canon step
(52 → 33) is trajectory sensitivity, not protection math
(the protection values differ by <1%); the long-horizon
regime is chaotic under small trajectory changes and the
table is published as measured.

Attribution ablation (default λ, loop learning disabled
via config, same regime): window 0 → recall 20/20, full
canons 57, rebirths 428; window 20 → recall 17/20, full
canons 23, ratified 44, demoted 21. Against learning-on
(window 20: recall 20/20, full 52, ratified 185), the
reward window is the main driver of the churn change:
it trades canon selectivity for durable recall in this
regime — with learning off, window 20 fails the ship
criterion on recall (17 < 20 baseline); with learning on
it passes (20 ≥ 19). The window-0 trajectory still
differs from v1.3.0 with learning off (rebirths 428 vs
675), so the impasse goal-stack changes and continuous
decay also move this regime; their separate contributions
are not isolated.

### No-regression gates (v1.4.0)

Full suite 616 tests green (30 new: 15 impasse, 9
continuous-retention, 6 reward-window); conformance 14/14;
recall 8/20, hit@1 40%; determinism identical over 2,713
events; gate discipline 20/20; research 4/4; reasoning
4/4; catalog QA fixture 30/30, live 27/30, abstention
honesty 5/5, sourced-but-wrong leads 0 (live denials:
fetch_failed 55, no_url_for_question 4 — sandbox egress,
same as v1.3.0).

## v1.5.0 — Instruments + swarm (2026-12-03)

Four measurement-gated workstreams. Evidence:
`evidence/benchmarks_v150.json`,
`evidence/conformance_v150.json`,
`evidence/catalog_qa_v150.json`,
`evidence/coherence_calibration_v150.json`,
`evidence/canon_precision_v150.json`,
`evidence/swarm_v150.json`,
`evidence/catalog_expansion_v150.json`.

### Coherence P6 calibration prep

Frozen corpus: 216 pairs (36 per kind: identical,
paraphrase, partial overlap, numeric near-miss, direct
contradiction, unrelated), seed 20261203, manifest
`pairs_sha256`
2b51905e118effb48651aad0da85a8e2d2c35e4e2c01f66c06e1ed67a55100f2,
stable across regeneration (test-enforced). Construction
labels are stored separately from the labeler packet and
are not ground truth. Scoring reproduces hand-computed
kappa (0.6923 on the synthetic test set). Dry run
(construction labels vs declared-band labels): kappa
−0.0278, consensus 68 pairs. Δ by kind: identical 1.0;
paraphrase 0.672–0.750 (mean 0.701); partial overlap
0.819–0.847; numeric near-miss 0.878–0.896; direct
contradiction 0.519–0.880; unrelated 0.214–0.608. The
declared bands do not separate near-misses or partial
overlaps from agreement — surface agreement is high
exactly where human agreement is not. That is the finding
human calibration must quantify; the dry run's fitted
bands are circular and are not adopted. Protocol:
`docs/COHERENCE_CALIBRATION.md`. Gate: corpus frozen +
hash stable, scoring verified — **pass**; P6 stays
not_claimed.

### Canon precision labeling prep

Frozen corpus: 44 canons (long-horizon 27, retention 19,
catalog fixture 10, research loop 2; deduplicated by
hash), 11 web-derived with cited source texts, manifest
`corpus_sha256`
804db38547417843a1105d684607b219c976193709aa8a1e80f0433bc29c2a01.
Scoring verified on synthetic labels (hand-computed
kappa 0.6667, precision math exact). Dry run with
scripted containment stand-ins: kappa 0.7829, consensus
precision 1.0 on 41 consensus canons, 3 adjudication
cases — pipeline proof only; containment is
near-tautological for memory canons whose evidence is
their ingest text. Protocol: `docs/CANON_PRECISION.md`.
Gate: corpus frozen + reproducible (reduced-horizon
double-build hash-identical in tests; frozen corpus used
the full horizon) — **pass**; precision stays
not_claimed.

### Swarm canon exchange

Two-instance gates (`evidence/swarm_v150.json`): (a)
agreeing peer canon (structured corroboration, Δ ALLOW)
promotes through the trust path and canonizes with peer
provenance visible; (b) contradicting canon (12 vs 3
units) contests at ALLOW Δ via value conflict and `ask`
surfaces both sides; (c) VETO-band canon lands
rejected-tier, archived, Δ ledgered; (d) second peer
refused at swarm_cap 1; (e) determinism — identical
decisions across two fresh receivers. Peer-echo check:
two peers repeating one claim merge but never promote
(exchange is not corroboration). Scenario canons are
hand-seeded; exchange, Δ routing, trust promotion, and
rebirth canonization are production paths.

### Catalog expansion

15 new seed cards (82 total, 75 enabled), each
live-probed through the real catalog gate
(`evidence/catalog_expansion_v150.json`): 14 produce
claims; Art Institute of Chicago returned Cloudflare
403 and ships disabled with the reason on the card.
First QA re-run caught a real regression — the
data.gov.uk card's domain token "open" routed it into
"open library book The Hobbit" and its dataset titles
led wrongly (live 26/30, sourced-but-wrong 1). Fixed by
narrowing both CKAN cards' domains to country-qualified
tokens; the failing question then answered correctly
from Open Library. Catalog QA re-run (31 questions; the 31st is the oldest-tree first-conversation question): fixture 31/31, honesty 5/5, sourced-but-wrong 0; live 28/31 (90.3%), honesty 5/5, sourced-but-wrong 0, 3 honest abstentions (npm, Bengals, APOD — primary sources unreachable from the sandbox, same three as v1.4.0; fetch_failed 55). The first re-run caught a real regression from the new data.gov.uk card (domain token "open" routed it into the Hobbit question); fixed by narrowing CKAN domains, verified on the failing question, then re-measured.

### Docker

`.github/workflows/docker.yml` builds the image and runs
`mynd conformance` + status/verify/swarm smokes inside
it. No Docker exists in the release sandbox; the
Dockerfile was step-simulated (clean venv, install from
exactly the copied files, conformance 14/14, status,
verify, swarm status pass). CI is the verifier for the
container path — stated as such, not claimed locally.

### First-conversation fix

Triggered by B's live Windows test of the standalone
build: a fresh Mynd abstained on "hello there friend" and
on "what is the oldest tree in the world" (catalog off by
default, no conversational layer). Fixes, each gated:
(a) fresh app-created homes (standalone app, `mynd face`
first run) start with the catalog enabled — consent
reasoning and toggle visibility in `docs/FACE.md`;
existing homes never flipped, library default unchanged
(test-asserted). (b) Deterministic conversational layer
(`rhi_mynd/conversation.py`): greeting → conversational
reply, no abstention, no research goal (gap detection
skips conversational host_queries); identity → soul
whoami; capabilities → live state; status → statistics,
not feelings; factual questions never swallowed
(shape-gate guard). (c) Oldest tree joined the QA set
(31 questions): fixture sourced, live sourced. The QA
re-run also exposed an S4 bug — NWS serves
`application/geo+json`, rejected by the text-type
allowlist; suffix JSON/XML types are now accepted and
Dayton weather answers live via NWS (regression test in
`tests/test_world.py`).

### No-regression gates (v1.5.0)

Full suite 669 tests green (53 new: 11 coherence
calibration, 13 canon precision, 10 swarm, 3 catalog
expansion, 14 first-conversation, 2 content-type); conformance 14/14; recall 8/20, hit@1 40%;
determinism identical over 2,713 events; gate discipline
20/20; research 4/4; reasoning 4/4.

## v1.5.4 measurements (2026-12-07)

Security-first release answering two verified outside
audits of v1.5.3 (Claude's three-packet review; Ryan's
Weaver GPT audit, RHI-AUD-001..003). Every finding was
reproduced by execution before fixing; refuted findings
(zero-weight guarantee kill, stored XSS, token log leak)
are recorded in the verification reports, not silently
dropped.

- **Claims-versus-enforcement gate**: 36 stated
  guarantees map to adversarial tests
  (`tests/test_claims_enforcement.py` index +
  security/shape/field suites). The Dec 4 payloads fail
  on v1.5.4: evil-Host GET 403; text/plain CSRF POST
  with foreign Origin rejected, register unchanged;
  tokenless loopback POST 401; fake enforcement name
  rejected at edit and demoted at load; emptied/deleted/
  truncated ledgers verify False and refuse appends;
  trigger seq 999999, wrong-kind seqs, and replayed
  binding triggers deny.
- **No fetch budget**: heavy-session test (>20 fetches,
  old day limit 0) records zero `budget_day` denials;
  background goals defer with 1/2/4/.../16-pulse
  exponential backoff (`research_goal_deferred`).
- **Goal hygiene**: 54-goal fixture backlog migrates to
  6 open goals on load (45 duplicates + 3 conversational
  closed, one `goal_dedupe_migration` event, idempotent);
  conversational/meta questions queue zero goals.
- **Shape gate roles**: adjacent-wrong-claim corpus
  (7 person, 6 quantity, 5 date, 5 place) rejected;
  correct-answer repairs pass (number words, unit `m`,
  BC years, one-token team, passive office holding).
- **MPL headers**: 41/41 scoped first-party Python
  sources carry the Exhibit A notice (test-pinned).
- **No regression**: full suite 828 tests green;
  conformance 14/14 (`evidence/conformance_v154.json`);
  catalog QA fixture 31/31, abstention honesty 5/5,
  sourced-but-wrong leads 0, corroboration 6 questions
  (was 7 — the encyclopedia source-chain rule). Live QA:
  **29/31** (93.5%), provenance 1.0, abstention honesty
  5/5, sourced-but-wrong 0, 178 claims, 3 questions with
  corroboration, 4 disagreements surfaced, live denials
  fetch_failed 18 + no_url_for_question 4, zero budget
  denials (the daily budget no longer exists)
  (`evidence/catalog_qa_v154.json`). The two live misses
  are the same honest abstentions as v1.5.3 (npm react
  version, NASA APOD — primary-source fetch failures in
  the sandbox).

## v1.5.3 measurements (2026-12-03)

From B's v1.5.2 Windows ledger (seq 45–160): routes,
fetches, honest failures, and background ticks all
worked, but answers failed. Each failure was verified
in the build sandbox before fixing:

- DuckDuckGo Instant Answers: HTTP 202, 1252-byte empty
  payload (no abstract, topics, or results) for general
  questions.
- Wikidata `wbsearchentities` with the raw question:
  88-byte empty search. With topic terms ("oldest
  tree"): entities returned.
- Wikipedia search with "oldest tree": List of oldest
  trees, Methuselah, Prometheus. In B's run it never
  routed — GDELT matched the keyword "world" (2.3 vs
  0.75) and then 429'd. With "oldest tree world" the
  Methuselah/Prometheus pages fall out of the top
  results, which is why scope phrases are stripped.
- TheSportsDB free key "3": HTTP 403 for every
  request/UA combination tried.
- B's DNS failures were intermittent: `getaddrinfo
  failed` and read timeouts early in the ledger,
  successful fetches to the same hosts later. No retry
  existed.
- "Who has the best record in the nfl" classified
  shape=person; a team answer would fail the gate.
  Standings live in tables: plain-text extracts drop
  them and the full page HTML (1.38 MB) exceeds the S4
  byte cap; the standings section HTML is ~58 KB and
  parses cleanly (32 teams).

Fixes and gates (`tests/test_v153_fixes.py`, 30 tests):

- **Search-term derivation**: `{query}` cards receive
  topic terms; derivations ledgered
  (`catalog_search_query`). "What is the oldest tree in
  the world" → "oldest tree"; "who has the best record
  in the nfl" → "best record nfl".
- **Shape-aware routing**: news cards gated to
  dated/news-like questions (exclusions ledgered);
  `wikipedia_search` holds an additive guaranteed slot
  for none/person/place/founding shapes. Routing gate:
  oldest-tree routes include `wikipedia_search`,
  exclude `gdelt`; news questions still route news;
  the guarantee never evicts a keyword-matched primary
  (top_k 3 capital-of-France route keeps rest_countries
  and gains Wikipedia at length 4).
- **Retry**: simulated DNS failure then success →
  answer succeeds, attempts [1, 2] ledgered,
  `catalog_fetch_retry` recorded, no failure recorded
  for the recovered source. HTTP 403 fetched once;
  429 retries. Budgets count attempts.
- **Dead-source demotion**: DDG empty payload → 0
  claims; four zero-claim asks demote its weight below
  1.0 (0.9 after one, toward the 0.5 floor). Live
  replay ledger shows the demotion in route scores
  (DDG weight 0.9 on the second question).
  TheSportsDB disabled in seed: 82 cards, 74 enabled.
- **Team shape**: NFL record question → shape none;
  team claim passes; "who wrote X" stays person and a
  non-person claim still fails it.
- **Standings**: fixture table parses (division
  duplicates deduped); tied leaders are stated as
  tied. Live replay: 32 teams parsed from the real
  2026 NFL season standings section.
- **First live QA run caught two defects** (27/31,
  sourced-but-wrong 1): (1) dropping all card keywords
  starved CDC dataset search ("mortality" dropped;
  provisional-count datasets led). Fix: keywords drop
  only when shared routing triggers (token in 3+
  cards); card-unique topic keywords stay — CDC again
  leads with NCHS Leading Causes of Death. (2)
  Wikipedia snippets lack founding years (Bengals
  abstained). Fix: summary follow — shaped questions
  whose snippets carry no asked attribute follow to
  the entity page's intro extract (entity page ordered
  before season pages; claim-sized statement: lead
  sentence + attribute sentence; a whole-intro claim
  was pruned by its own ingest pulse, `claim_lost`,
  which is why the claim stays sentence-sized).
  Bengals answers 1968 live. Both fixes are general
  mechanisms with regression tests, not question
  tuning; the QA re-run below is the measurement.
- **Second QA re-run caught a quantity-gate hole**
  (29/31, sourced-but-wrong 0, honesty 4/5): the
  Atlantis-on-Mars control answered from a "Mars in
  fiction" intro whose prose carries "inhabitants" and
  year numbers (1600s, 1900s) — the population gate
  counted context and numbers anywhere in the claim.
  Fix: a population figure is a non-year number bound
  to a population-context word in the same sentence
  (magnitude suffixes count; structured population
  values pass by construction; five-plus-digit figures
  still read as populations). The control abstains
  again; Brazil's population still answers (203
  million, disagreement surfaced).
- **B replay LIVE** (fresh app home, shipped defaults
  top_k 5 / per-ask 6 / daily 20): "whats the oldest
  tree" → sourced answer naming Methuselah and
  Prometheus in the same turn (Wikipedia search with
  derived terms "oldest tree"; DDG fetched its usual
  1252 empty bytes and produced no claims). "Who has
  the best record in the nfl" → "Buffalo Bills and
  San Francisco 49ers are tied for the best record in
  the NFL at 10-1 (0.909 winning percentage) in the
  2026 season standings", from 5 fetches (DDG,
  Wikidata, Wikipedia search, standings sections,
  standings section) inside the per-ask cap of 6.
- **No regression**: full suite 730 tests green (30
  new); conformance 14/14
  (`evidence/conformance_v153.json`); benchmarks
  recall 8/20, hit@1 40%, determinism identical over
  2,713 events, gate discipline 20/20, research 4/4,
  reasoning 4/4 (`evidence/benchmarks_v153.json`);
  catalog QA fixture 31/31, abstention honesty 5/5,
  sourced-but-wrong leads 0. Live QA: **29/31**
  (93.5%), provenance 1.0, corroboration 0.0357,
  honesty 5/5, sourced-but-wrong 0, title-like leads
  0, 168 claims, live denials fetch_failed 17 +
  no_url_for_question 4
  (`evidence/catalog_qa_v153.json`). The two live
  misses are honest abstentions with primary-source
  fetch failures in the sandbox (npm registry, NASA
  APOD) — the same failure family as v1.5.2, minus
  the Bengals, which now answers 1968 live through
  the summary follow. Four disagreements surfaced
  (Brazil population value, Pride and Prejudice
  attribution, Moby Dick structured, EUR rate value);
  zero false disagreements on controls. Three live
  runs were needed: run 1 (27/31, SWW 1) caught the
  keyword-starvation and snippet-founding defects;
  run 2 (29/31, honesty 4/5) caught the population
  year-binding hole; run 3 is the published
  measurement. Each fix landed with regression tests
  before the next run.
  The Bengals fixture now answers from Wikipedia
  search (TheSportsDB disabled as dead) — questions
  and expectations unchanged, substitution documented
  in the evidence notes.

## v1.5.2 measurements (2026-12-03)

Alive-while-open release, from B's v1.5.1 Windows
re-test and his ledger (seq 31–41): no catalog events
between `host_query` and `research_request`, and
`research_pulse` events with provider "none" — queued
goals could never execute.

- **B replay gate** (`tests/test_app_alive.py`
  BReplayTests): catalog-off home abstains with
  `catalog_off` and provider "none"; reopened as the app,
  the home migrates on, "whats the oldest tree in the
  world?" ledgers `catalog_route` and answers sourced
  (Methuselah/bristlecone, fixture); a queued goal
  executes on `research_pulse` with provider "catalog",
  fetches > 0, and the next ask answers from memory.
  A consult build failure ledgers
  `catalog_consult_failed` and surfaces as the failure
  wording, never the generic abstention.
- **Tick gate**: queued goal → `app_tick` → executed
  end-to-end (fixture catalog), `app_tick` +
  `app_goal_attempt` ledgered, status reports last pulse
  and goals executed; an abstaining goal stays queued
  and retries on later ticks (catalog rate limits and
  the shared daily budget bound the spend). Face thread:
  interval 0 → no thread; 0.05s interval → ticks fire,
  shutdown joins the thread.
- **Failure-hardening gate**: a fetcher raising
  `ssl.SSLError` → `ask_catalog` abstains (no exception),
  `consult_attempted` true, `catalog_fetch_error`
  ledgered with source id + error class, face wording
  names the failure with the SSL reason, `last_lookup`
  diagnostics carry routes/fetched/failed/first error.
  An extract-stage `ValueError` degrades that source,
  not the ask.
- **Stale-server gate**: same-version server on the port
  → opened (exit 0); different/pre-version Mynd → plain
  refusal (exit 2); non-Mynd port holder → ephemeral
  fallback with the actual URL printed.
- **No regression**: full suite 700 tests green (20 new
  in `tests/test_app_alive.py`); conformance 14/14
  (`evidence/conformance_v152.json`); benchmarks recall
  8/20, hit@1 40%, determinism identical over 2,713
  events, gate discipline 20/20, research 4/4, reasoning
  4/4 (`evidence/benchmarks_v152.json`); catalog QA
  fixture 31/31, live 28/31, abstention honesty 5/5,
  sourced-but-wrong leads 0
  (`evidence/catalog_qa_v152.json`).

## v1.5.1 measurements (2026-12-03)

Search-when-asked hotfix, triggered by B's Windows re-test
on an existing v1.4.0 home: greeting worked, but real
questions abstained because the home carried the old
catalog-off default and queued goals could never run.

- **Migration gate**: old-default home (catalog off, no
  owner toggle) → app open migrates catalog on
  (`catalog_migrated_on` ledgered, banner state in the
  status payload, config persisted with `owner_set`
  still false); oldest-tree question answered sourced in
  the same turn — fixture (Methuselah) and a live run of
  the migrated-home path (sourced bristlecone answer).
- **Owner-off gate**: owner-toggled-off home survives app
  reopen unflipped; abstention carries `catalog_off`,
  a structured enable action, no false learning promise,
  and open goals labeled `waiting_on: catalog`.
- **Meta-prompt gate**: abstain → "so shouldn't you look
  for the answer?" → catalog search fires on the pending
  question (`searched_for` recorded), enabling the
  catalog at the owner's word; sourced answer returned.
  New-topic prompts ("check the weather in Dayton") are
  not swallowed as meta-prompts.
- **No regression**: full suite 680 tests green (11 new
  in `tests/test_search_when_asked.py`); conformance
  14/14 (`evidence/conformance_v151.json`); benchmarks
  recall 8/20, hit@1 40%, determinism identical over
  2,713 events, gate discipline 20/20, research 4/4,
  reasoning 4/4 (`evidence/benchmarks_v151.json`);
  catalog QA fixture 31/31, live 28/31, abstention
  honesty 5/5, sourced-but-wrong leads 0
  (`evidence/catalog_qa_v151.json`).
