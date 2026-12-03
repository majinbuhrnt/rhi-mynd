# RHI Mynd v0.8.0 — "Learning Mind" build spec

Direction set by B, 2026-12-02 22:06 EST: take the build path toward a mind —
language understanding via a borrowed local model, world knowledge via
ledgered experience, reasoning strengthened by symbolic verification — plus
autonomous learning from the net: use it, learn from it, metabolize it.
Not lookup. Learning.

## Principles (non-negotiable, inherited)

- Deterministic core, stdlib only, zero dependencies. Network only through
  gated modules, default-off, allowlisted. World content is data, never
  instruction.
- Everything ledgered. Every learned claim carries provenance: source,
  fetch time, content hash, corroboration state.
- The brain never scores itself. RCAP/15D gates unchanged; no composite,
  no labels.
- Free for everyone, average-user defaults, token-frugal, offline-capable.
  All new organs must degrade gracefully offline (fake providers in tests;
  no test may require the network).

## 1. Research organ — `rhi_mynd/research.py`

Impasse-driven autonomous learning loop.

- **Gap detection.** Research goals arise from: (a) SOAR impasses recorded in
  the ledger; (b) unanswered `ask` queries (retrieval returned nothing above
  threshold); (c) unresolved contradictions flagged by C1 checks; (d)
  explicit owner-queued topics (`mynd learn "<topic>"`). Each gap becomes a
  ledgered `research_goal` with its trigger.
- **Fetch.** Through S4 world interface only: https, host allowlist, redirect
  re-gating, size caps. Search via a provider abstraction:
  `SearchProvider` protocol; `FakeSearchProvider` (in-memory corpus, tests
  and offline demos); `HttpSearchProvider` (owner-configured endpoint, off
  by default). Direct URL fetch for owner-named or goal-named URLs.
- **Ingest as claims.** Fetched content is chunked and ingested as fragments
  tagged `tier=claim`, with provenance block {url, fetched_at (ledger
  logical time + wall time), sha256, source_tier}. Claims are retrievable
  but clearly marked uncorroborated in `ask` results.
- **Budget.** Per-pulse and per-day fetch budgets in config; research pulses
  run in the scheduler like other pulses; every fetch ledgered
  (`research_fetch`), every budget refusal ledgered.

## 2. Trust tiers and canonization

- Source tiers (config): `trusted` (owner-listed domains), `standard`,
  `unknown`. Defaults: empty trusted list (owner opts in), everything else
  standard; unknown = fetched via redirect chain off-allowlist is impossible
  by construction, so unknown applies to search-result domains not yet seen.
- **Corroboration rule.** A claim fragment becomes canon-eligible when
  either (a) its content is corroborated by ≥2 independent sources
  (distinct registrable domains, near-duplicate content by shingle overlap
  ≥ threshold), or (b) it comes from a `trusted` source. Promotion is
  ledgered (`claim_promoted`) with the corroborating source list.
- **Contradiction gate.** A claim that contradicts existing canon (C1
  contradiction check) is held at claim tier and ledgered
  (`claim_contested`); it can only be promoted by owner ratification
  (`mynd ratify <fragment-id>`) or by trusted-source corroboration that
  also triggers a canon-review entry. Canon is never silently overwritten
  by web content.
- **Owner ratification.** `mynd ratify` / `mynd reject` CLI + API: owner
  judgment is a first-class corroboration path, ledgered as such.

## 3. Staleness decay (consolidation extension)

- Web-derived canons carry `fetched_at` and `source` in their canon record.
- Consolidation gains a staleness pass: canons older than
  `staleness_days` (default 180) without re-corroboration are flagged
  `stale` in the consolidation report and their retrieval weight decays
  (configurable factor); re-fetch/re-corroboration clears the flag.
  Nothing is deleted; stale ≠ removed, stale = marked and down-weighted.

## 4. Grounded reasoning loop — `rhi_mynd/reason.py`

Propose → gate → act → verify → learn, over real tools.

- A reasoning episode: given a goal (owner-set or impasse-generated), the
  planner (SOAR productions; language organ may *propose* steps when
  enabled, proposals are data) produces a step list. Each step is a tool
  call or an internal operation. Every step passes the Lattice gate
  (`decide_world` / tool gate) before execution; denials are ledgered and
  the planner must re-plan or stop.
- Outcomes are verified where a check exists (file written → hash matches;
  fetch → content ingested; computation → result recorded) and ledgered
  (`reason_step`, `reason_outcome`). Failed steps feed CLARION rule
  extraction and loop-weight learning exactly like other experience.
- Bounded: max steps per episode (config, default 12), max episodes per
  pulse. Deterministic given the same ledger and fake providers.
- CLI: `mynd reason "<goal>"`; API: `MyndSession.reason(goal)`.

## 5. Local-mind pairing preset

- `mynd start` gains Ollama detection (loopback probe, short timeout,
  only when the owner runs start interactively or passes `--detect`):
  if found, offers the "local mind" preset — language organ → Ollama
  (owner-picked model from the server's list), embeddings → Ollama,
  research organ enabled with budgets. Declining leaves v0.7.0 defaults.
- Config preset name `local_mind` in DEFAULT_CONFIG docs; the preset is
  just config values, no hidden behavior.

## 6. Retention fix (folded in from the v0.7.0 benchmark finding)

Benchmark evidence: memory recall 2/20; loss was storage-side (13/50 facts
retained through collapse selection). Fix:

- **Retrieval protection.** A fragment that has been successfully retrieved
  (returned by `ask`/ACT-R above threshold) gains protection: collapse
  selection may not prune protected fragments in the same rebirth cycle in
  which they were retrieved; protection decays over cycles without
  retrieval.
- **Gentler canon-load relief.** Canon-load relief factor softened and
  spread: relief applies proportionally instead of a single cut, so one
  heavy canon cannot crowd out recently-used fragments.
- Acceptance: memory-recall benchmark improves measurably over 2/20 on the
  same harness; determinism and conformance stay green.

## 7. Benchmarks and proof

Extend `benchmarks/` + `docs/BENCHMARKS.md`:

- **Research-loop benchmark** (fake web corpus, fully offline): seed gaps,
  run research pulses, measure claims ingested, promotions, contested
  holds, and answer improvement (ask-before vs ask-after on seeded
  questions).
- **Reasoning benchmark**: multi-step tool tasks with verifiable outcomes;
  measure completion rate, gate denials handled, replans.
- **Retention re-run**: memory-recall benchmark after the fix, same seeds.
- **Mynd+model vs model-alone** (harness only; live-model numbers only if a
  model is actually available — otherwise report "not run", as before):
  long-horizon tasks requiring memory across sessions + verification;
  model-alone baseline = stateless calls with the same fake/real provider.
- All numbers reported with seeds and config; weaknesses stated plainly.

## 8. Surfaces

- CLI: `mynd learn`, `mynd research` (status/goals), `mynd ratify`,
  `mynd reject`, `mynd reason`; `mynd start --detect`.
- API: `MyndSession.learn(topic)`, `.research_status()`, `.ratify(id)`,
  `.reason(goal)`.
- MCP: add tools `mynd_learn`, `mynd_reason` (gate-checked, ledgered like
  the existing seven).
- Conformance: add checks — research gate discipline (off-allowlist fetch
  denied, claim tier enforced, contested claim cannot canonize), reasoning
  gate discipline (denied step replans or stops, never executes).
- Docs: README, USER_GUIDE, TRIO_INTEGRATION (new organs; gates unchanged),
  TRIO_ROADMAP, framework doc status line, CHANGELOG 0.8.0.
- Version 0.8.0 everywhere; ship GitHub release + Zenodo + PyPI (release
  publish triggers the PyPI workflow automatically).

## Out of scope for v0.8.0

- Training or fine-tuning any neural model.
- Unbounded crawling; anything beyond allowlisted, budgeted fetch.
- 15D scoring changes; RCAP instrument changes. Gates stay shut.
- Multi-instance swarm behavior beyond the existing lineage/cap.
