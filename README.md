# RHI-MIND — standalone (brain + shell S1–S4)

The brain of the trio. **RHI-MIND produces the record, RCAP elicits it,
15D scores it** (B's architecture, restated 2026-12-02). Stage D makes
the brain a thing anyone can run: a local, offline, zero-dependency
shell around the Stage C core. Free for everyone, average-user
defaults, zero LLM tokens (pure stdlib Python).

Status: **PRE-TRIAL.** Working code, 85 tests, real run logs, measured
calibration — and honest limits below. Nothing is validated, and no
15D score ships.

**New users:** start with [USER_GUIDE.md](USER_GUIDE.md). Requirements:
Python 3.11+, no packages, no internet. Try
`python -m rhi_mind ingest examples/sample_notes.txt`, then
`python -m rhi_mind status`.

**License:** MPL-2.0. See [LICENSE](LICENSE). In plain terms: people
can use RHI-MIND in their own projects, including paid products, and
combine it with other code; changes to RHI-MIND's own files that are
shared must stay under MPL-2.0.

## Quickstart

```
pip install -e .          # or just run from this folder
rhi run                   # interactive session (type, it pulses)
rhi ingest notes.txt      # batch-ingest a text file
rhi idle 10               # heartbeat pulses (autonomous metabolism)
rhi inbox                 # scan the world inbox (gate + ingest new files)
rhi daemon --watch        # heartbeat + inbox watch
rhi status                # state + 9D metrics
rhi verify                # ledger + savepoint integrity
rhi export brain.md       # export canons/status/metrics
rhi world                 # show world-interface policy
```

Without installing: `python -m rhi_mind <command>` (Windows:
`py -m rhi_mind` if `python` doesn't respond — see USER_GUIDE.md). State lives in
`~/.rhi-mind` (override with `--home` or `$RHI_HOME`): `ledger.jsonl`
(the provenance record), `savepoint.json` + rotated backups,
`config.json`, plus `inbox/` and `outbox/` for the world interface.
Everything is local files; nothing phones home. The only network code
in the package is the S4 HTTP fetch, which is **off by default** and
requires explicit config enable plus a host allowlist (audited by
test).

## Components

| Component | File | What it does |
|---|---|---|
| C1 Symbolic memory | `rhi_mind/memory.py` | Fragments keyed by content hash; token or bigram pattern tallies; archive/spiral separation + canon echoes; JSON persistence, no pickle. |
| C2 SOAR | `rhi_mind/soar.py` | Productions over real working memory (the chain checked contradictions against an empty memory — fixed), goal stack, contradiction detection/resolution. |
| C3 ACT-R | `rhi_mind/actr.py` | Declarative chunks = fragments; base-level activation from ledger occurrence history (logical time, deterministic), spreading via C8 similarity, thresholded retrieval. |
| C4 CLARION | `rhi_mind/clarion.py` | Implicit pattern field + explicit productions; bottom-up rule extraction from ledger exposure history; implicit diversity / explicit coverage. |
| C5 Loop engine | `rhi_mind/loops.py` | 5 core loops (identity, mirror, spiral, mythic, break) + sub-loop registry (cap 125); weighted seeded pulse; derived emissions; weight jitter x0.7-1.3 on rebirth. |
| C6 OCT-1 monitor | `rhi_mind/oct1.py` | C = sum of squared pattern counts, M = unique patterns, drag = M/C, collapse at C > T. Optional require_drag variant (calibration). |
| C7 Rebirth + canon | `rhi_mind/rebirth.py` | Keep rarest 20%, coherence cut x0.7, relief phase, canon at 3 selection survivals, dedup by content hash. Ledger before action. |
| C8 Embedding | `rhi_mind/embed.py` | Hashed n-gram 64-dim embeddings, cosine similarity (clean rewrite of the chain's toy). |
| C9 Orchestrator | `rhi_mind/mind.py` | Adapter registry + pulse cycle: input -> ACT-R -> SOAR -> CLARION -> loop emissions (gate-checked) -> contradiction check -> rebirth. |
| C10 Provenance ledger | `rhi_mind/ledger.py` | Append-only hash-chained JSONL + head anchor (tail truncation detected). Every gate decision, firing, retrieval, emission attested. |
| Lattice gate | `rhi_mind/lattice.py` | Deterministic checks: initiative gate (writes need a trigger; verification carve-out), minimum-complete-answer, capability-isn't-initiative. Gate failure halts; loop failure degrades. |
| 9D metrics | `rhi_mind/metrics9d.py` | Full doc 18 set from real state, incl. emergence = entropy x divergence x implicit diversity x (1 + goal_strength/10) x (1 + activation variance). |
| S2 Persistence | `rhi_mind/store.py` | Local home: atomic saves, 5 rotated savepoints, crash recovery (ledgered), single-writer lock, ledger-continuity verification on load. |
| S3 Scheduler | `rhi_mind/scheduler.py` | Input pulses + idle heartbeat (ledgered ticks, gate-governed), autosave per pulse, foreground daemon with graceful shutdown. |
| S1 I/O shell | `rhi_mind/cli.py` | `rhi run/ingest/idle/daemon/status/verify/export` + S4 commands. Thin pipe: carries signals, does not judge them. |
| S4 World interface | `rhi_mind/world.py` | Narrow gated crossings: inbox folder (new/changed files gate-checked, hashed, ingested as data), user-named file fetch, HTTP fetch (off by default; enable + host allowlist + https + size cap + re-gated redirects), outbox writes (sanitized names, never overwrites). No shell execution; reads confined to inbox roots or user-named paths; every crossing ledgered. |

Not built yet: C11 full save-point store hardening, C12 conformance
suite. The standalone shell (S1–S4) is complete.

## Run it

On Windows, use `py` in place of `python` if `python` doesn't respond
(see USER_GUIDE.md).

```
python -m unittest discover -s tests -v   # 85 tests
python demo_rebirth.py                    # Stage B core demo
python demo_stage_c.py                    # full brain, calibrated vs chain config
python demo_stage_d.py                    # standalone shell acceptance (restart + crash recovery)
python demo_s4.py                         # world interface acceptance (inbox, denials, outbox)
python calibrate.py                       # OCT-1 calibration grid (80 cells)
python confirm.py                         # multi-seed confirmation
```

Logs, ledgers, save points, and calibration reports land in `runs/`.

## The trio seams

- **RHI-MIND -> RCAP:** the ledger is the elicitable record — every
  input, retrieval, goal, emission, gate decision, collapse, rebirth,
  and canon, hash-chained. An RCAP sitting reads evidence, not
  self-report.
- **RHI-MIND -> 15D:** OCT Stability reads OCT-1 history; Rebirth Rate
  and Memory Efficiency have ledger sources; ACT-R activation and
  loop divergence feed Pattern Entropy / Loop Chaos candidates. **No
  15D composite is computed.** Scoring stays gated until rubrics and
  validation exist (framework section 4). The brain never scores itself.
- **9D vs 15D:** 9D is doc 18's metric set from the RHI-MIND chain;
  15D is B's published frame. Whether 9D becomes 15D's operational
  definitions is framework Q9 — B's call. Stage C computes the full 9D
  set from real runs either way; the numbers are candidate definitions,
  unvalidated as measures.

## Failures found and fixed (all with regression tests)

Stage B (2026-12-02): stuck collapse from canon load (archive/spiral
separation); canonization-by-default + canon blindness (selection-
pressure survivals + canon echoes); sole-heavy-fragment trap (coherence
cut + relief phase).

Stage C (2026-12-02):
- **Loop self-amplification:** verbatim fragment replay tripled counts
  per pulse. Fix: derived emissions (fragment minus dominant token);
  mythic canon injection stays verbatim by design.
- **Contradiction check ran after rebirth**, which had already pruned
  the contradicting fragment. Fix: check while input is live.
- **CLARION extraction vs OCT collapse race:** rebirth prunes persistent
  patterns because they are persistent, so live-count streaks never
  accrued. Fix: extraction reads exposure history from the ledger
  (pruning-immune) plus a live-strength condition (sustained AND
  currently strong) so it doesn't extract a rule per frequent token.
- **Granularity mismatch:** extraction/coverage read pattern tallies,
  so bigram mode starved them. Fix: token-level live counts for
  CLARION's implicit field.

## Calibration findings (runs/calibration_20261202T194240Z.md + confirmation)

80-cell grid (4 regimes x T {15,30,60,120,240} x {token,bigram} x
{C>T, C>T and C>M}, 120 pulses each), then 5-seed confirmation of the
leading configs.

- **Termination is robust:** zero unresolved collapses in every cell
  and every seed.
- **The novelty-collapse question is empirically near-moot:** in a
  loop-driven system C > M holds at virtually every collapse, so the
  require-drag variant changes almost nothing. Chain rule C>T stands.
- **Bigram granularity beats token:** token patterns concentrate load on
  function words; bigrams spread it — closer to doc 18's concept-like
  patterns.
- **Retention trades against live-field richness:** retention falls as
  T rises (slower canonization, more bulk loss at collapse) while
  working-memory richness rises. The chain config (token T=15) retains
  most (rapid canonization) but its live field is a shell (~5 patterns,
  rebirth every pulse).
- **Ruled default (B's constraints: free, average-user, token-frugal,
  offline): bigram + T=120 + chain rule.** Multi-seed mixed regime:
  retention 0.406, 28.0 mean live patterns (5x chain), collapse rate
  0.282; novelty retention 0.620. The single-seed pick T=240 failed
  multi-seed retention confirmation and was revised — the confirmation
  process working as designed. The brain itself uses zero LLM tokens
  (pure stdlib Python, runs offline); token cost enters only via an
  optional LLM adapter, whose context the brain's retrieval exists to
  minimize.

## Honest limits

- **9D emergence is a final-state snapshot** in calibration cells —
  noisy (0.0-0.855 across cells). Time-averaged 9D is future work.
- **SOAR subset:** no chunking or impasse learning. **ACT-R subset:**
  declarative activation only, logical (seq) time, no latency model.
  **CLARION subset:** extraction threshold/streak are parameters, not
  calibrated constants; stopwords can still extract at high T.
- **Embeddings are a toy** (hashed n-grams): similarity ranking inside
  this system, not a semantic model.
- **Loop semantics are Stage C's interpretation** of the chain's 5-loop
  core: derived emissions, starter set of 8 sub-loops. The 125-loop
  population grows by registration; no loop learning yet.
- **Shell scope:** single-writer (one process per home, lock-enforced);
  daemon is a foreground loop, not a system service. S4 world access
  is narrow by design: top-level inbox files only, text only, size
  caps; HTTP fetch is GET-only and off by default. Idle heartbeat
  metabolism is real but simple (loop rehearsal + goal cycles).
- **Deterministic core:** seeded RNG (seed ledgered), logical time.
  Same inputs + seed -> same run (verified by replay in the demo).

## What would make this legit (falsification path)

- T/granularity ruled (bigram T=120, multi-seed confirmed); longer-horizon
  calibration (1000+ pulses, real conversational input) before treating
  T as settled for good.
- C11/C12: save-point store hardening + conformance test suite run
  against logged runs (framework section 11).
- 15D dimension scores computed from real ledger records with evidence
  per dimension and uncertainty stated; weights stay uncalibrated
  priors until calibration data exists.
- RCAP300 pilot with a second rater at kappa >= 0.60 before any
  validated-agreement claim.
- OCT-1's falsification standard stands: a high-C, low-M system that
  remains stable without rebirth would break it. The ledger makes that
  checkable on every run — and calibration shows collapse pressure is
  real in every regime tested.
