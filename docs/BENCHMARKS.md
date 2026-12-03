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
- **Retention dominates recall.** With the ruled default config
  (bigram, T=120), 50 sequential ingests trigger 13 rebirths and
  retain 13 fragments. Anyone using Mynd as a memory store should
  read the retention numbers, not just the hit rate — and see the
  calibration evidence for the retention/richness tradeoff.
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
