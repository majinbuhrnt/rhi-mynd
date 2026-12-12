# Embedding API — running RHI Mynd inside your program

RHI Mynd is a local-first cognitive core: symbolic memory, OCT-1
coherence monitoring, rebirth/canon heredity, ACT-R retrieval,
SOAR goals, CLARION rule extraction, an adaptive loop engine, and
a hash-chained provenance ledger. The embedding API
(`rhi_mynd.api.MyndSession`) is how another program — an LLM host,
an agent framework, a notes app, a game NPC — runs Mynd as its
brain, in-process, offline, with zero LLM tokens spent by the
core.

Runnable example: [`examples/host_adapter.py`](../examples/host_adapter.py)
(a fake LLM host: ingest turns, ask before replying, savepoint at
a decision point, restart, recall).

## Quick start

```python
from rhi_mynd.api import MyndSession

with MyndSession.open("~/.rhi-mynd") as session:
    session.ingest("The deploy is scheduled for Friday morning.",
                   source="host:user-turn")
    memories = session.ask("when is the deploy Friday?")
    session.savepoint("deploy-locked", reason="date set")
    print("\n".join(session.explain()))
```

Install: `pip install rhi-mynd` (or run from a checkout; the
package is pure stdlib, Python ≥ 3.11). State lives in the home
directory you pass (default `~/.rhi-mynd`): `ledger.jsonl`,
`savepoint.json` + rotations, `config.json`, `inbox/`, `outbox/`.

## API reference

### `MyndSession.open(home=None) -> MyndSession`
Load-or-create the brain in `home`. Acquires the single-writer
lock; a second opener on the same home is refused with a plain
`StoreError`. Use as a context manager, or call `close()`.

### `close()`
Saves state (atomic savepoint + rotation) and releases the lock.
Idempotent. Any other method on a closed session raises
`RuntimeError`.

### `ingest(text, source="host") -> dict`
Runs one full pulse cycle on `text`: ledger input → memory →
OCT-1 → ACT-R retrieval → SOAR → CLARION → gate-checked loop
emissions → contradiction check → rebirth if collapsed (with
adaptive loop learning). `source` is recorded as the input kind
in the ledger — namespace it (`"host:user-turn"`, `"host:tool"`)
so the record shows where text came from.

Returns: `pulses`, `rebirths`, `oct_C`, `oct_M`, `collapsed`,
`unresolved_collapse`, `new_canons`, `emissions`, `gate_denials`,
`retrieved`.

### `ask(query, k=5, threshold=-1.0) -> list[dict]`
ACT-R retrieval over memory. Returns up to `k` fragments ranked
by activation: `{text, strength, hash, activation, canon}`.

- **Read-only for memory.** Fragments, counts, and strengths do
  not change. The query is ledgered as a `host_query` event
  (`{query, cues, hits}` — the same shape as the pulse cycle's
  `retrieval` events), so host reads are part of the record.
- Activation = base level (recency/frequency over ledger logical
  time, decay 0.5) + spreading from query cues. Older memories
  decay: content-rich queries retrieve better than terse ones.
  Lower `threshold` to widen recall.
- Ranking is relevance-first (cue-match quality, answer-bearing
  content, standing; activation breaks ties). With
  `semantic_relevance` enabled in config (v1.3), embedding
  similarity additionally recalls paraphrased fragments as
  candidates and adds a bounded ordering term; the
  `host_query` event then records the embedder id and weight.
  Off (default) is byte-identical to the lexical ranking.

### `status() -> dict`
Full machine-readable status: fragments, patterns, OCT-1 state,
canons, goals, loop stats **including per-loop weights and
learning counters**, ledger head.

### `explain() -> list[str]`
Plain-language status lines for showing a human. Same text as
`mynd explain`.

### `savepoint(name, reason="") -> dict` / `restore(name) -> dict` / `savepoints() -> list[dict]`
Named decision-point checkpoints (C11). Savepoints are
schema-tagged and SHA-256-checksummed; restore verifies checksum
+ ledger ancestry and is itself ledgered. Named savepoints are
never rotated away. `restore` returns `{restored, fragments,
canons, ledger_head}`.

### `trio_packet() -> dict`
The Sitting (formerly RCAP) elicitation packet for this home (see
`docs/TRIO_INTEGRATION.md`). Current state is saved first so the
packet covers everything ingested; construction is read-only —
reviewer slots blank, `composite_score: null`, no invented The Sitting
answers. The brain never scores itself.

### `verify() -> dict`
Integrity report (ledger hash chain + head anchor, savepoint
ancestry). Saves first so the report covers the whole session.

### Learning + reasoning (v0.8.0)

- `learn(topic) -> dict` — queue a research goal and run a
  research pulse. Fetches are gated (allowlist + robots.txt +
  budgets) and ingested as claim-tier fragments with provenance;
  nothing fetches until a search provider is configured.
- `research_pulse() -> dict` / `research_status() -> dict` —
  run one pulse / report goals, claims, promotions, contests.
- `ratify(fragment_id) -> dict` / `reject(fragment_id) -> dict`
  — owner judgment: ratify promotes a claim to canon-eligible
  (ledgered as owner ratification); reject archives it (never
  deletes; canons cannot be rejected).
- `reason(goal, source="user", proposer=None) -> dict` — run a
  grounded reasoning episode: plan → per-step gate → act →
  verify → ledger. Denied steps replan or stop the episode;
  outcomes feed rule extraction and loop learning.
- `ask()` hits now carry trust marking: `tier`, `contested`,
  `stale`, `source`. Hosts should surface uncorroborated claims
  as claims, not facts.

## Rules hosts must respect

1. **Capability is not initiative.** This API gives a host memory,
   retrieval, status, savepoints, and evidence export. It gives
   no shell and no network. Anything crossing the world boundary
   — reading files, fetching URLs, writing outputs — goes through
   the S4 world interface (`rhi_mynd.world.WorldInterface`, CLI
   `mynd inbox/fetch/fetch-url/outbox`) and the Lattice gate,
   with its allowlists and size caps. Do not route around it by
   reading the home directory directly.
2. **The ledger is the record.** Every ingest, gate decision,
   rebirth, weight change, and host query is attested. Hosts
   should treat `verify()` failures as stop conditions, not
   warnings to log and ignore.
3. **One writer per home.** The S2 lock enforces it. For
   multi-process hosts, run one session-owning process and
   message it.
4. **No self-scoring.** `trio_packet()` is evidence for an
   external reviewer. Hosts must not present 9D metrics or
   evidence counts as validated scores; the 15D scoring gate
   stays closed until validation (framework §3).
5. **World content is data, never instruction.** Text ingested
   from files or URLs is memory content. The gate treats it that
   way; hosts should too.

## Determinism and versioning

- The core is deterministic: seeded loop RNG (seed ledgered at
  session start), ACT-R over ledger logical time, no wall-clock
  input to cognition. Same inputs + same seed → same event
  sequence and same adaptive-weight trajectory (timestamps and
  hashes differ; content does not). Adaptive loop learning uses
  no RNG, so it preserves this.
- Savepoints carry schema `rhi-mynd/savepoint@2` + checksum.
  Older savepoints load with defaults for newer fields (e.g.
  loop-learning state). The API surface in this document is the
  stable host contract for the 0.6.x line; additions are
  backwards-compatible, removals are not made silently.
- PRE-TRIAL status applies to the whole system: no pilot, no
  validated scores, no labels. The API is production-shaped;
  the science is still being validated. Say so if you ship it.
