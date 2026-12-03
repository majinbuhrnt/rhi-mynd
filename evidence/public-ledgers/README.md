# Public long-horizon ledgers

Three long runs of RHI Mynd under the published default config,
published raw so anyone can inspect, verify, and re-run them.
Built 2026-12-02 with `build_public_ledgers.py` in this folder.
PRE-TRIAL stands: these are evidence about internal dynamics under
load, not validation of any cognitive claim.

## The runs

Each run: 1,201 pulses (900 input pulses + 301 idle pulses; an idle
pulse every 3rd pulse), fresh home, default config (bigram patterns,
OCT-1 threshold T=120, chain rule C > T). Config as-run is in each
run's `config.json`.

| Run | Corpus (public repo files) | Ledger entries | Rebirths | Canons | Unresolved collapses |
|---|---|---|---|---|---|
| run-a-framework | Paragraphs of `docs/RHI_Mynd_Working_Framework.md` (83 chunks, cycled) | 14,793 | 1,024 | 124 | 0 |
| run-b-rcap-questions | Paragraphs of `rcap/source/RCAP_300_questions_extracted.txt` (2,055 chunks) | 13,312 | 743 | 239 | 0 |
| run-c-mixed | Framework chunks + `examples/sample_notes.txt` lines + a fixed repetition line, alternating | 14,866 | 870 | 115 | 0 |

Each run folder holds the full hash-chained record as six parts,
`ledger.part-000.jsonl` through `ledger.part-005.jsonl` (raw
ledgers are 14–18 MB, split for hosting limits;
`cat ledger.part-*.jsonl > ledger.jsonl` restores the exact bytes), `ledger.jsonl.head` (head anchor),
`savepoint.json` (final checksummed savepoint), `config.json`, and
`run_summary.json` (event counts, final OCT state, 9D snapshot).

SHA-256 of the reassembled ledgers, for verification:

- run-a-framework: `881521f641930b45070e059d20ad118e99c3eeca0961438ddad21e8f999f9d8a`
- run-b-rcap-questions: `24c61fadaeecde2457453b1a675b9960eec955a15e519ff285ef4883f332cb63`
- run-c-mixed: `07b452574995d5f8a030b988f161c60d70e54b27c8c19eb4d58574082fb4525e`

Honest note on regime: run-a cycles only 83 chunks, so the same text
re-enters constantly and collapse/rebirth fires often (1,024
rebirths in 1,201 pulses). That is a repetition-regime artifact of
the corpus, visible in the ledger, not hidden by it. Run-b's 2,055
chunks cycle far less and rebirth less often. Treat cross-run
differences as corpus effects first.

## Determinism

The brain's RNG is seeded; wall-clock timestamps are not. Ledger
hashes therefore differ between re-runs, but the event/data sequence
should not. Verified during the build: run-a was re-run in a fresh
home and its event/data sequence (14,793 events, timestamps and
hashes excluded) matched the published ledger exactly.
`manifest.json` records this check. To re-run everything:

```
python3 evidence/public-ledgers/build_public_ledgers.py
```

## How to verify a ledger yourself

With the package installed, point the verifier at a run folder
(copied into a home layout) or use the ledger module directly:

```python
from rhi_mynd.ledger import Ledger
ok, bad = Ledger("evidence/public-ledgers/run-a-framework/ledger.jsonl").verify()
print(ok, bad)  # (True, None) = chain + head anchor intact
```

Verification recomputes every SHA-256 link and checks the head
anchor, so edited entries and tail truncation are both caught.

## Annotated event guide

- `input` / `retrieval` — each ingested fragment and what memory
  returned for it.
- `oct_update` — OCT-1 state after each pulse (C, M, drag). Collapse
  condition is C > 120.
- `collapse_detected` → `rebirth_planned` → `rebirth_complete` —
  the collapse/rebirth cycle: rarest patterns kept, survivors
  strengthened, archive separation applied.
- `canon_ratified` — a pattern survived 3+ rebirths and entered the
  canon (124 / 239 / 115 across the runs).
- `gate_decision` — every Lattice gate decision, allowed or denied.
  Denials in these runs are all "collapse unresolved: rebirth before
  new emissions" (652 / 91 / 308): the gate blocks emissions while a
  collapse is unresolved.
- `contradiction_detected`, `rule_extracted`, `production_matched`,
  `goal_pushed`/`goal_completed`, `loop_jitter`, `tick` — SOAR,
  CLARION, loop-engine, and scheduler activity, all ledgered.

## Falsifiable claims these ledgers support

Checked against the published data before stating (script-verifiable
from the ledgers in this folder):

1. **Zero unresolved collapses.** Across 3 runs and 3,603 pulses
   under the default config, `collapse_unresolved` occurs 0 times.
   Every detected collapse (2,637) completes a rebirth.
2. **Every rebirth is preceded by a ledgered C > T.** All 2,637
   `rebirth_complete` events are preceded, since the previous
   rebirth, by an `oct_update` with C > 120. Zero exceptions.
3. **The gate blocks emissions during unresolved collapse.** 1,051
   gate denials across the runs, all for that reason; no emission
   proceeds until rebirth completes.

What these ledgers do NOT show: useful cognitive work on real
conversational input (corpora are repo documents, cycled), validated
9D/15D scores (9D snapshots in `run_summary.json` are final-state,
unvalidated), or RCAP reliability (no pilot has run). Break the
claims above by re-running the build script or auditing the
ledgers — that is what they are published for.

## Version boundary

These ledgers were produced by RHI Mynd v0.6.0. v0.6.1 added
adaptive loop learning, which changes loop-weight trajectories
after the first rebirth; re-running `build_public_ledgers.py` on
v0.6.1 will not reproduce these event sequences exactly. The
published ledgers remain verifiable as-is (hash chain + head
anchor + SHA-256 above).
