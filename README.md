# RHI Mynd — standalone (brain + shell S1–S4)

<p align="center"><img src="assets/avatar.png" alt="RHI Mynd — a brain built link by link from a chain" width="220"></p>

[![License: MPL-2.0](https://img.shields.io/badge/license-MPL--2.0-blue.svg)](LICENSE)
[![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-blue.svg)](https://www.python.org/downloads/)
[![Version 2.0.7](https://img.shields.io/badge/version-2.0.7-informational.svg)](CHANGELOG.md)
[![DOI](https://img.shields.io/badge/DOI-10.5281%2Fzenodo.25191990-blue.svg)](https://doi.org/10.5281/zenodo.25191990)
[![Tests](https://img.shields.io/badge/tests-1164%20passing-brightgreen.svg)](#run-it)
[![PyPI](https://img.shields.io/pypi/v/rhi-mynd.svg)](https://pypi.org/project/rhi-mynd/)

## 60-second quickstart

```bash
pip install git+https://github.com/majinbuhrnt/rhi-mynd.git
# …or from a local clone:  git clone https://github.com/majinbuhrnt/rhi-mynd.git && cd rhi-mynd && pip install .

mynd start     # guided first run in plain language — creates your local brain and reads your first text
mynd explain   # what your Mynd has learned so far, in plain language (no jargon)
mynd verify    # check the tamper-evident ledger + savepoints are intact
```

That's it: no account, no API key, no internet needed. State lives in
`~/.rhi-mynd` on your machine. Full guide: [USER_GUIDE.md](USER_GUIDE.md);
benchmarks: [docs/BENCHMARKS.md](docs/BENCHMARKS.md).

The brain of the trio. **RHI Mynd produces the record, The Sitting (formerly RCAP) elicits it,
15D scores it** (B's architecture, restated 2026-12-02). Stage D makes
the brain a thing anyone can run: a local, offline, zero-dependency
shell around the Stage C core. Free for everyone, average-user
defaults, zero LLM tokens (pure stdlib Python).

Status: **PRE-TRIAL.** Working code, 1164 tests, real run logs, measured
calibration — and honest limits below. Nothing is validated, and no
15D score ships.

> **Provenance first, measured outside our own walls (v2.0.7).** On
> LongMemEval-S (500 questions, external dataset, bar frozen before each
> run), Mynd matches a plain BM25 baseline on external retrieval while
> every hit carries verifiable provenance: Hit@5 0.954 vs BM25 0.970
> (delta −0.016, inside the pre-registered −0.02 margin), provenance
> 100% — 4,983 of 4,983 hits resolved to a session chunk with receipt,
> ledger verified on all 500 homes. It took three attempts and the
> first two failed on record: attempt 1 retrieved poorly (0.664),
> attempt 2 missed provenance at 99.90%. The fixes were developed on
> synthetic data only, each rerun under a new pre-registration, same
> bar. Evidence: `evidence/external_benchmark_bars_attempt3.json`,
> `evidence/external_benchmark_longmemeval_s_cleaned_attempt3.json`
> (attempts 1–2 packets beside them).

**Relevance is a trust feature (v1.1–v1.3).** A sourced-but-wrong
answer is worse than "I don't know" — it wears receipts while
misleading. So Mynd gates answers by question shape: a claim must
carry the attribute asked for (a figure for population, a
temperature for weather, a founding year for "formed", a fresh
date for a daily item), bound to the entity asked about, or it is
labeled related material and the answer abstains. It verifies
before answering: doubtful memory is cross-checked against the
catalog, contradictions lead with both sides, and corroborated
answers are learned so repeat questions cost zero fetches. And
when sources themselves split — Bell vs Reis on the telephone —
the disagreement leads the answer with provenance on both sides;
same-name entities (the 1937 Bengals vs the 1968 Bengals) are
disambiguated or named ambiguous, never silently merged. Answers
lead with the strongest substantive claim, not a title fragment.
v1.3 closes the loop in sleep: canons older than 30 days are
re-verified against the catalog during consolidation —
corroborated canons refresh, contradicted ones are flagged
contested (never deleted; owner ratification reaffirms), and
unresolved checks back off instead of retrying every sleep. An
optional semantic layer (embeddings, owner-enabled, bounded
weight) recalls paraphrased memories and claims the lexical
gate drops, while the shape gate stays hard: paraphrase
recall@5 measured 2/8 → 5/8 (hash embedder) → 8/8 (mock
synonym embedder), direct questions 8/8 in every mode.
Measured per release in `evidence/catalog_qa_v130.json` and
`evidence/semantic_paraphrase_v130.json`.

**The mind learns from its own stuck states (v1.4).** When C2
cannot select an operator — nothing matches, preferences tie,
every candidate is rejected, or the operator changes nothing —
it emits a structured impasse naming the missing knowledge, and
research turns that into a goal; a claim that resolves it closes
the impasse on the record. Loop learning now pays for next-cycle
pattern use (retrieval, reoccurrence, corroboration, re-emission)
instead of mere survival, and penalizes only emissions whose
patterns carried marginal load in the collapse — reward:penalty
ratio 0.69 → 0.92 on the v0.8.1 A/B protocol, retention held.
Retention protection decays continuously (exp(−λt), λ = ln 2 by
default): the old discrete protected-cycles cliff (8/20 or
20/20-with-canon-explosion, nothing between) now passes through
intermediate settings (11, 16) on the λ sweep, with the default
reproducing prior behavior exactly at integer cycles.

**Instruments + swarm (v1.5).** The two unmeasured numbers now
have frozen corpora and predeclared protocols ready for human
labelers: coherence Δ band calibration (216 pairs across the
agreement spectrum; the dry run is honest that declared bands
do not yet separate numeric near-misses from agreement) and
canon precision (44 canons with provenance and cited evidence;
precision = correct/(correct+incorrect), unverifiable reported
separately). Both are prep, not results — P6 and precision stay
`not_claimed` until humans label. Minds can also exchange
canons: a peer's canon arrives as a claim with peer provenance,
Δ routes it, and only the receiving mind's own trust path can
canonize it — two peers repeating a claim cannot canonize it
between them. The catalog grows to 82 sources (15 new primary
and archive cards, each live-probed; one ships disabled after
a Cloudflare 403), and a Docker CI job builds the image and
runs conformance inside it. And the first conversation works:
a fresh app install starts with the catalog on (toggle in the
face and CLI), greets back instead of abstaining, answers
"who are you" from its own ledger-grounded self-report, and
takes real questions from the first minute.

**Answers from the field ledger (v1.5.3).** B's v1.5.2
Windows ledger showed the machinery working and the
answers failing, and every failure had a mechanical
cause: search cards received raw question sentences
(Wikidata entity search returned empty), GDELT news
displaced Wikipedia on the keyword "world" and then
429'd, DuckDuckGo Instant Answers returns an empty
payload that kept its routing weight, TheSportsDB's free
key now 403s, transient DNS failures had no retry, and a
team-record question classified as person-shaped. v1.5.3
fixes each: search cards get derived topic terms
(ledgered), news cards route only for dated/news-like
questions while Wikipedia search holds an additive
guaranteed slot, transient failures retry once with
ledgered attempts, zero-claim fetches demote routing
weight, TheSportsDB ships disabled with the reason on
the card, team-context questions are not person-gated,
and league record questions follow to the season
standings table (ties stated as ties). B's two failing
questions answer sourced live in the build sandbox:
Methuselah/Prometheus for the oldest tree, and the tied
10-1 NFL leaders from the parsed 2026 standings.

**Security first (v1.5.4).** Two independent outside
audits of v1.5.3 — Claude's three-packet review and a
external GPT audit run from the shipped zip — were verified
claim by claim by execution, and the confirmed defects are
fixed: the face no longer accepts writes from foreign web
pages (Host allowlist, Origin + JSON content-type checks,
token on every mutation including loopback; the CSRF and
DNS-rebinding payloads that rewrote soul commitments in
v1.5.3 now fail), mechanical commitments must name a
tested enforcement hook from a registry, an emptied or
deleted ledger verifies False instead of valid, and a
made-up trigger reference no longer authorizes a write.
The organizing fix is a claims-versus-enforcement test
suite as a release gate: every stated guarantee maps to an
adversarial test the mechanism must pass. B's field
failures are fixed in the same build: the daily fetch
budget is deleted (questions are never budget-denied;
background goals back off instead), conversational
questions no longer queue research goals, the duplicate
goal backlog dedupes on first load (back up your home
first — the backup is the undo), office-holder answers
bind person+office+currency and lead, and the evidence
register ships inside the frozen app. MPL-2.0 Exhibit A
headers now ride on every first-party Python source file.
828 tests, conformance 14/14, QA fixture 31/31. PRE-TRIAL
stands, and the Python executor remains a documented
non-sandbox (host-user privileges) until the
restricted-worker hardening lands.

**Presence I (v1.6.0): conversation + voice, memory depth
first.** Mynd now follows a conversation thread: follow-ups
("and the vice president?", "what about Japan?", "how many
moons does it have?") resolve against the last three turns
with type-agreement filtering, the rewrite is shown
("Reading that as: ...") and both forms are ledgered, and
an ambiguous follow-up gets a question back — never a
guess. At session open a "since we last spoke" digest
recomputes from the ledger: abstentions now answered,
answers since corrected (claim-hash diffs), commitments
conduct (gate allowed/blocked counts), still-open goals,
and promised teachings — every sentence carrying its
ledger seqs. Corrections, abstention closures, and
canon/contested transitions on thread topics surface as
they happen; "what changed since we last spoke?" pulls
the rest. When Mynd abstains it elicits from its open
unknowns, and your answer enters as an owner-stated claim
with your handle as provenance (`mynd teach`). Epistemic
verbs are bound to tiers — know = canon, think = claim,
don't know = abstained — and lint-tested. With a local
model paired (`mynd start --detect --pair`, one command),
grounded answers may be voiced only after verification:
atom coverage (number words, negations, quantifiers),
no-new-lemmas subset, relation preservation and negation
parity, tier markers, round-trip extraction back to the
claim hashes, omission and style checks; a failed voicing
is rejected, ledgered (`voice_rejected`), and never shown.
Memory depth is ledger-backed, not simulated: episodic
interlocutor records with per-question outcomes (the old
"relationships", renamed — handles are caller-supplied),
error memory that surfaces a claim's correction history
on re-ask, prospective memory for promised teachings,
self-diff snapshots, and a rebirth narrative from lineage
data. Every memory claim traces to ledger seqs. Two
custody defects found by scoring shipped v1.5.4 against
Chaum's convening test are fixed here: face and MCP
denials are now ledgered (`face_denied`/`mcp_denied`,
route + reason class, no secret material — v1.5.4
ledgered 0/9), and a hand-edited fake enforcement hook's
demotion persists to `soul.json` so the edit ledgers
exactly once. Gates:
thread precision/recall 1.0/1.0 on the authored
conversation corpus (14 cases; spec conformance, not
external dialogue validity), voicing mutation catch
10/10, zero ungrounded claims in stub-voiced QA, digest
sentences all seq-mapped and recomputed by test,
cross-session recall with provenance, conformance 14/14,
QA fixture 31/31, honesty 5/5, sourced-but-wrong 0, 851
tests. Honest ceiling: raw language depth depends on the
optional local model — live-model voicing validation
still needs a hardware run and is not claimed. The
deterministic core's depth is record depth: what it
knows, how it knows it, what changed. No parity with
frontier-model fluency is claimed. Evidence:
`evidence/presence_v160.json`; design:
[docs/PRESENCE.md](docs/PRESENCE.md). PRE-TRIAL stands.

**Hybrid retrieval (v1.7.0–v1.12.0):** host-facing answering is
a candidate union with provenance — lexical (BM25 + TF-IDF +
exact-coverage widening), ACT-R, settled, protection (exact
rare anchors), dense-organ (owner-configured local embedder,
loopback protocol; absent/down degrades cleanly), and
successor-representation channels — ordered by bounded,
ablatable gate terms, then deterministic post-rank truth
gates (exception/false-gist, contradiction, echo, stale,
correction, protection floor). Correction propagation
(v1.10.0): correcting a claim flags its dependents —
corroborated-by, explicit depends-on, canon-merge, and loop
echoes — contested until re-verified, ledgered, with a gate
penalty so the corrected-away claim stops winning asks
through its dependents (pre-registered 20-scenario probe bar
passed 20/20; evidence/correction_propagation_v1100.json). Retention (v1.12.0): rebirth prune archives instead of deleting, and an archive recall channel admits archived fragments flagged and penalized (truth gates still apply; owner-rejected stays hidden) — retention benchmark recall 8/20 to 20/20 with selection intact (evidence/retention_consolidation_v1120.json). SR occupancy is learned from experienced
ledger transitions only; its score term and continuation
promotion gate fire on successor queries ("what follows X"),
while channel admission aids recall on every ask. Selective
reranking ships shadow/off (its pre-registered bar missed;
owner opt-in only). Every phase was judged on a frozen
synthetic corpus against a pre-registered held-out bar —
mechanisms proven, external validity not claimed. Evidence:
`evidence/hybrid_retrieval_phase4_v190.json` and predecessors.

**2.0: a face you can live in, a mind you can take with you
(v2.0.0).** The face is conversation-first: a "since we last
spoke" digest hero with visible learning moments above the
chat, chat as the primary column, secondary panels collapsed
one tap away, warm dark aesthetic with serif display type —
auth semantics unchanged (token per start, query-token root
exchange only, POST header/cookie, LAN URLs, Host allowlist;
denial ledgering rate-capped with a suppressed-count summary
so unauthenticated floods cannot grow the ledger). Compaction
compresses and never silently erases: ledger checkpointing
moves old spans to gzip cold storage under a hash-chained
anchor (chain verifiable across checkpoints, reversal
byte-identical, dry-run by default, refuses under a live
session lock), consolidation summaries cluster archived
fragments extractively with provenance naming every source
(sources stay archived and reachable), and a tiered
owner-policy plan keeps canon/corrected/owner-standing out of
the compact-first tier. Self-diff says how Mynd changed in
plain words derived only from ledger events, each change
seq-sourced (`mynd self-diff`, face panel). Uncertainty
elicitation asks one resolving question when genuinely unsure
(contested/contradicted leader; margin/confidence triggers
when trace scores are attached), rate-limited, deduped,
dismissible — answers enter through owner teaching and show
as visible learning. Portability is the anti-cage proof:
`mynd export-home` packs the whole home as a plain zip with a
per-file sha256 manifest, `mynd import-home` verifies every
hash before writing anything and rejects tampered/traversal
archives (including Windows path spellings) writing nothing;
round-trip answers are identical. Bars were pre-registered
before building (evidence/v200_bars.json); the full audit
fixed its mediums before release, and B's Windows live test
follows. PRE-TRIAL stands; the DOI below is the v2.0.7
archived release.

**Author:** Bryan L Buhrman.

**Zenodo:** RHI Mynd v2.0.7, DOI
[10.5281/zenodo.25191990](https://doi.org/10.5281/zenodo.25191990)
(all versions: 10.5281/zenodo.24762731).

**Academia.edu:** [Bryan Buhrman profile](https://independent.academia.edu/BuhrmanBryan)
— 15D v3, RCAP300, RHI Mynd Working Framework, and the trio overview.
Zenodo DOIs remain canonical.

**Framework:** [docs/RHI_Mynd_Working_Framework.md](docs/RHI_Mynd_Working_Framework.md).
**Trio roadmap:** [docs/TRIO_ROADMAP.md](docs/TRIO_ROADMAP.md) and
[docs/TRIO_INTEGRATION.md](docs/TRIO_INTEGRATION.md). The v0.5.0 tag is
the RHI Mynd brain package; `main` now also carries the trio source
folders: [rcap/](rcap/) and [15d/](15d/).

**New users:** start with [USER_GUIDE.md](USER_GUIDE.md). Requirements:
Python 3.11+, no packages, no internet. Try
`python -m rhi_mynd ingest examples/sample_notes.txt`, then
`python -m rhi_mynd status`.

Copyright (c) 2026 Bryan L Buhrman. **License:** MPL-2.0. See [LICENSE](LICENSE) and [NOTICE](NOTICE). In plain terms: people
can use RHI Mynd in their own projects, including paid products, and
combine it with other code; changes to RHI Mynd's own files that are
shared must stay under MPL-2.0. The catalog seed data
(`rhi_mynd/catalog_seed.json`) is CC0 — use the map however you
like. The RHI Mynd name and chain-brain avatar are brand assets,
not licensed under MPL-2.0 (see NOTICE).

## Quickstart

**No Python?** Download the standalone app for your system
from the [latest release](https://github.com/majinbuhrnt/rhi-mynd/releases)
(`mynd-windows.exe`, `mynd-macos`, or `mynd-linux`), run it,
and your Mynd opens in your browser. That's it — no install,
no accounts, everything stays on your machine.

**First-run warnings (normal for a new indie app):** the
standalone apps are not code-signed yet, so your system may
warn you the first time. On **Windows**, SmartScreen shows
"Windows protected your PC" — click **More info**, then
**Run anyway**. On **macOS**, right-click the app and choose
**Open** (or allow it under System Settings → Privacy &
Security). On **Linux**, make it executable first:
`chmod +x mynd-linux`. The warning means "this publisher
hasn't built up download reputation yet," not "this file is
malicious" — every release page publishes SHA-256 digests
so you can verify your download matches the official build
byte for byte. Code signing is on the roadmap.

**With Python:**

```
pip install -e .          # or just run from this folder
mynd run                   # interactive session (type, it pulses)
mynd ingest notes.txt      # batch-ingest a text file
mynd idle 10               # heartbeat pulses (autonomous metabolism)
mynd inbox                 # scan the world inbox (gate + ingest new files)
mynd daemon --watch        # heartbeat + inbox watch
mynd status                # state + 9D metrics
mynd verify                # ledger + savepoint integrity
mynd export brain.md       # export canons/status/metrics
mynd world                 # show world-interface policy
```

The installed command is `mynd`; `rhi` remains as an alias.

Without installing: `python -m rhi_mynd <command>` (Windows:
`py -m rhi_mynd` if `python` doesn't respond — see USER_GUIDE.md). State lives in
`~/.rhi-mynd` (override with `--home` or `$RHI_HOME`): `ledger.jsonl`
(the provenance record), `savepoint.json` + rotated backups,
`config.json`, plus `inbox/` and `outbox/` for the world interface.
Everything is local files; nothing phones home. Core cognition is
offline. The network-capable code paths are: the S4 HTTP fetch
(**off by default**; explicit config enable + host allowlist +
robots.txt respected), card-catalog fetches (through S4, off by
default), the optional language/embedder HTTP calls to
owner-configured endpoints (off by default, host allowlist), and
the face HTTP server (loopback by default; LAN mode is
token-gated). Every network path is owner-enabled and ledgered;
the offline core is audited by test.

## Components

| Component | File | What it does |
|---|---|---|
| C1 Symbolic memory | `rhi_mynd/memory.py` | Fragments keyed by content hash; token or bigram pattern tallies; archive/spiral separation + canon echoes; JSON persistence, no pickle. |
| C2 SOAR | `rhi_mynd/soar.py` | Productions over real working memory (the chain checked contradictions against an empty memory — fixed), goal stack, contradiction detection/resolution. |
| C3 ACT-R | `rhi_mynd/actr.py` | Declarative chunks = fragments; base-level activation from ledger occurrence history (logical time, deterministic), spreading via C8 similarity, fan effect + partial-matching penalty, retrieval-as-occurrence (retrieval practice), thresholded retrieval. Successful retrievals grant prune protection (v0.8.0 retention fix). |
| C4 CLARION | `rhi_mynd/clarion.py` | Implicit pattern field + explicit productions; bottom-up rule extraction from ledger exposure history; implicit diversity / explicit coverage. |
| C5 Loop engine | `rhi_mynd/loops.py` | 5 core loops (identity, mirror, spiral, mythic, break) + sub-loop registry (cap 125); weighted seeded pulse; derived emissions; weight jitter x0.7-1.3 on rebirth; adaptive loop learning — emissions whose patterns survive a rebirth earn weight, emissions preceding a collapse pay it (clamped [0.25, 2.0], every change ledgered). |
| C6 OCT-1 monitor | `rhi_mynd/oct1.py` | C = sum of squared pattern counts, M = unique patterns, drag = M/C, collapse at C > T. Optional require_drag variant (calibration). |
| C7 Rebirth + canon | `rhi_mynd/rebirth.py` | Keep rarest 20% of the unprotected pool (retrieval-protected and canon-eligible fragments exempt), proportional coherence relief by load share, canon at 3 selection survivals, dedup by content hash. Ledger before action. |
| C8 Embedding | `rhi_mynd/embed.py` | Hashed n-gram 64-dim embeddings by default (deterministic, zero-dep); optional local Ollama embeddings behind config + host allowlist, same-embedder comparison, hash fallback ledgered. v1.3 wires embeddings into relevance as a bounded additive signal (owner-enabled `semantic_relevance`): paraphrase recall for answering candidates and catalog claims, shape gate stays hard. |
| C9 Orchestrator | `rhi_mynd/mynd.py` | Adapter registry + pulse cycle: input -> ACT-R -> SOAR -> CLARION -> loop emissions (gate-checked) -> contradiction check -> rebirth. |
| C10 Provenance ledger | `rhi_mynd/ledger.py` | Append-only hash-chained JSONL + head anchor (tail truncation detected). Gate decisions and emissions are ledgered as they happen; the conformance suite checks the discipline. |
| Lattice gate | `rhi_mynd/lattice.py` | Deterministic checks: initiative gate (writes need a trigger; verification carve-out), minimum-complete-answer, capability-isn't-initiative. Gate failure halts; loop failure degrades. |
| 9D metrics | `rhi_mynd/metrics9d.py` | Full doc 18 set from real state, incl. emergence = entropy x divergence x implicit diversity x (1 + goal_strength/10) x (1 + activation variance). |
| S2 Persistence | `rhi_mynd/store.py` | Local home: atomic saves, 5 rotated savepoints, crash recovery (ledgered), single-writer lock, ledger-continuity verification on load. |
| S3 Scheduler | `rhi_mynd/scheduler.py` | Input pulses + idle heartbeat (ledgered ticks, gate-governed), autosave per pulse, foreground daemon with graceful shutdown. |
| S1 I/O shell | `rhi_mynd/cli.py` | `mynd run/ingest/idle/daemon/status/verify/export` + S4 commands. Thin pipe: carries signals, does not judge them. |
| S4 World interface | `rhi_mynd/world.py` | Narrow gated crossings: inbox folder (new/changed files gate-checked, hashed, ingested as data), user-named file fetch, HTTP fetch (off by default; enable + host allowlist + https + size cap + re-gated redirects), outbox writes (sanitized names, never overwrites). No shell execution; reads confined to inbox roots or user-named paths; every crossing ledgered. |
| C11 Save-point store | `rhi_mynd/savepoints.py` | Schema-tagged, SHA-256-checksummed savepoints (tamper refused, legacy v1 still loads); named decision-point savepoints with index + checked restore; Anti-Drift SAVE POINT text (LIST / WORK / SAVE / SHRINK) from real state; audit of every savepoint on disk. |
| C12 Conformance | `rhi_mynd/conformance.py` | Runnable suite (21 checks at v2.0.0, extended each release): determinism, restart continuity, ledger tamper/truncation evidence, savepoint-corruption recovery, gate discipline, trio gates, offline core, stability smoke, tool gate discipline, MCP gate discipline, reasoning gate discipline, research gate discipline, whoami grounding, catalog gate discipline. JSON report with its own SHA-256 (`mynd conformance`). |
| Embedding API | `rhi_mynd/api.py` | `MyndSession` for devs/AI hosts: open/ingest/ask/status/explain/savepoint/restore/trio_packet/verify + speak/call_tool/consolidate/lineage/learn/research_status/ratify/reject/reason. World crossings go through S4 + the Lattice gate. See `docs/EMBEDDING_API.md`. |
| Language organ | `rhi_mynd/language.py` | LLM adapter behind the gate: fake (deterministic, tests/demos), local Ollama, OpenAI-compatible (key from env var named in config, never ledgered). Off by default; host allowlist; every call ledgered by hash. The LLM is voice/translator, never memory or judge. |
| MCP | `rhi_mynd/mcp.py` | Model Context Protocol both ways: stdio JSON-RPC server (`mynd mcp-serve`, 11 mynd_* tools + 3 resources) and an allowlist-only client whose every call is gate-checked and ledgered. |
| Tools/skills | `rhi_mynd/tools.py` | Gate-checked tools (read_file, write_outbox, http_get, run_python — user-supplied code only, sandboxed temp dir, timeout, secret-free env, hash-attested). Skill JSON files map names to built-in handlers only; no code loading. |
| Consolidation | `rhi_mynd/consolidation.py` | Sleep-time pass: canon review, CLARION rule retirement/confidence, fragment archiving (never deletion), staleness pass for web-derived canons (flag + retrieval down-weight until re-corroborated), and sleep-time canon re-verification (v1.3: due canons re-checked against the catalog within a per-sleep attempt cap; contradicted canons flagged contested, owner ratification reaffirms). Deterministic given ledger state; fully ledgered. |
| Lineage | `rhi_mynd/lineage.py` | Instance identity, hash-sealed canon export/import between homes, spawn with swarm cap (default 1). Heredity with provenance. |
| Research organ | `rhi_mynd/research.py` | Impasse-driven autonomous learning: gaps (unanswered asks, contradictions, stuck states, owner topics) become ledgered research goals; gated fetch (allowlist + robots.txt, per-ask caps, no daily budget since v1.5.4); content ingested as claim-tier fragments with provenance; promotion to canon-eligible requires corroboration (2+ independent domains), a trusted source, canon agreement, or owner ratification; contested claims held, never canonized. Search provider off ("none") until the owner configures one. |
| Reasoning loop | `rhi_mynd/reason.py` | Grounded episodes: plan (SOAR-style productions; language organ may propose steps as data) -> Lattice gate per step -> act via tools -> verify outcome -> ledger; denials replan or stop; outcomes feed CLARION/loop learning. |
| Local-mind preset | `rhi_mynd/preset.py` | `mynd start --detect` finds a local Ollama and, on owner acceptance, wires language + embeddings to it and enables research — a self-owned mind unit on local hardware. |
| Card catalog | `rhi_mynd/catalog.py` | 82-source seed catalog (reference, scholarly, news, primary data, search, AI services): deterministic routing, fetches only through S4, claims corroborated across independent sources or labeled single-source/contested; model-tier (AI) claims never corroborate. Owner add/remove/enable; every change ledgered. |
| Question-shape gate | `rhi_mynd/shape.py` | Deterministic relevance layer (v1.1–v1.2): an answer claim must carry the asked-for attribute bound to the asked-about entity — a person for "who", a figure for "population", a temperature for weather, a fresh date for a daily item — or it is demoted to labeled related material and the answer abstains. Token overlap is not answering. |
| Disagreement + disambiguation | `rhi_mynd/catalog.py` | v1.2: attribute conflicts across independent sources (competing attributions included) lead the answer with provenance on both sides; same-name entities are disambiguated (defunct namesakes demote) or named ambiguous; answers order by corroboration x relevance with title fragments sunk below substantive claims. |
| Verify-and-learn | `rhi_mynd/api.py` (`ask_verified`), `rhi_mynd/research.py` | Doubtful memory (single-source, contested, stale, unverified) is cross-checked against the catalog before answering; corroborated claims are learned with provenance and protection so repeat questions answer from memory with zero fetches; contradictions mark memory contested and demote conflicting canons. Settled knowledge skips the check. |
| Soul | `rhi_mynd/soul.py` | Persistent self-model: name (owner-set or self-naming ritual), origin from lineage, commitments (mechanical ones name their enforcement point), preferences as record statistics, relationships from interaction history, and a whoami self-report recomputable from the ledger. |
| Face | `rhi_mynd/face.py` | Local web face (`mynd face`): conversation-first page (v2.0 digest hero + learning moments, chat primary, panels collapsed), grounded chat with citations, soul + memory editing, self-diff panel, elicitation card. Loopback by default; LAN requires a token; denial ledgering rate-capped with summary. Stdlib http.server only. |
| Compaction | `rhi_mynd/compaction.py` | Compresses, never silently erases (v2.0): ledger checkpointing to gzip cold storage under a hash-chained anchor (verify across checkpoints, byte-identical reversal, dry-run default, live-lock refusal), consolidation summaries with full source provenance, tiered owner-policy plan (canon/corrected/owner-standing never compact-first). `mynd compact plan|checkpoint|restore|consolidate|verify`. |
| Self-diff + elicitation | `rhi_mynd/selfdiff.py`, `rhi_mynd/elicitation.py` | Plain-words how-I've-changed lines from ledger events only, seq-sourced (`mynd self-diff`); uncertainty elicitation — one resolving question on genuine uncertainty, rate-limited/deduped/dismissible, answers taught via the owner path and ledgered. |
| Portability | `rhi_mynd/portability.py` | Whole-home export/import (v2.0): plain zip + per-file sha256 manifest, hashes verified before any write, tampered/traversal/Windows-spelling archives rejected writing nothing, lock excluded. `mynd export-home|import-home|verify-export`. |
| Coherence Δ | `rhi_mynd/coherence.py` | Agreement measure over declared versioned surfaces (MVS-1 properties P1–P5 proven by tests; bands declared, calibration prepped — frozen 216-pair corpus + predeclared fitting protocol in `docs/COHERENCE_CALIBRATION.md`, human labeling pending). |
| Swarm exchange | `rhi_mynd/swarm.py` | Two instances exchange hash-sealed canon bundles; Δ routes each peer canon (eligible → trust path, contested → disagreement surfaced, VETO → rejected-tier ledgered), exchange is not corroboration, swarm cap default 1. `mynd swarm export/import/status` (`docs/SWARM.md`). |
| Standalone app | `rhi_mynd/app.py` | Download-and-run entry for the one-file builds: opens the session, starts the face, opens the browser. No Python needed. |
| Benchmarks | `benchmarks/` | Runnable harness (`python3 -m benchmarks.run`): memory recall, collapse recovery, gate discipline, determinism, throughput, language pipeline, research loop, reasoning, Mynd+model vs model-alone. Results + honest limits in `docs/BENCHMARKS.md`. |

All twelve framework components (C1–C12) and the standalone shell
(S1–S4) are built. PRE-TRIAL still applies: no pilot, no validated
scores, no labels.

## Run it

On Windows, use `py` in place of `python` if `python` doesn't respond
(see USER_GUIDE.md).

```
python -m unittest discover -s tests -v   # 1164 tests
python demo_rebirth.py                    # Stage B core demo
python demo_stage_c.py                    # full brain, calibrated vs chain config
python demo_stage_d.py                    # standalone shell acceptance (restart + crash recovery)
python demo_s4.py                         # world interface acceptance (inbox, denials, outbox)
python calibrate.py                       # OCT-1 calibration grid (80 cells)
python confirm.py                         # multi-seed confirmation
```

Logs, ledgers, save points, and calibration reports land in `runs/`.

## The trio seams

- **RHI Mynd -> The Sitting:** the ledger is the elicitable record — every
  input, retrieval, goal, emission, gate decision, collapse, rebirth,
  and canon, hash-chained. The Sitting reads evidence, not
  self-report. `mynd trio sitting-export` (alias `rcap-export`) writes the evidence packet with
  ledger pointers and blank reviewer slots.
- **RHI Mynd -> 15D:** OCT Stability reads OCT-1 history; Rebirth Rate
  and Memory Efficiency have ledger sources; ACT-R activation and
  loop divergence feed Pattern Entropy / Loop Chaos candidates. **No
  15D composite is computed.** `mynd trio 15d-map` builds an evidence
  map only: dimension evidence pointers, `no_evidence` where the
  ledger has no direct source, and `composite_score: null`. Scoring
  stays gated until rubrics and validation exist (framework section
  4). The brain never scores itself.
- **9D vs 15D:** resolved by B (2026-12-02) — 9D came before 15D and
  evolved into it. 9D is doc 18's ancestor metric set from the RHI Mynd
  chain; 15D v3 is the published scoring scale. Stage C computes the
  full 9D set from real runs as candidate operational inputs; the
  dimension-by-dimension mapping and validation remain future work.
  Note: "15D-∞" A/B in the archive are historical chain variants,
  not the scale — published 15D v3 (DOI 10.5281/zenodo.24496719)
  is the only scoring scale this framework uses. 9D metrics read
  Mynd's internals and are diagnostic for this brain; they are not
  yet a general ruler for other architectures.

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

- **Termination held across the measured grid:** zero unresolved
  collapses in every cell of the 80-cell calibration grid and every
  confirmation seed. (Scoped to that grid; longer horizons are
  future work.)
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

The checkable register for these limits and the positive claims is [EVIDENCE_REGISTER.yaml](EVIDENCE_REGISTER.yaml).

- **9D emergence is a final-state snapshot** in calibration cells —
  noisy (0.0-0.855 across cells). Time-averaged 9D is implemented
  (`summarize_series`, evidence in `evidence/9d_time_averaged_20261202.json`)
  but not yet the calibration default.
- **SOAR subset:** preference-based operator selection with
  impasse emission (v1.4.0), but no chunking — impasses route to
  research goals, they do not compile into new productions.
  **ACT-R subset:**
  declarative activation only, logical (seq) time, no latency model.
  **CLARION subset:** extraction threshold/streak are parameters, not
  calibrated constants; stopwords can still extract at high T.
- **Embeddings default to a toy** (hashed n-grams). Optional local
  embedder organ (v1.8.0, owner-configured loopback HTTP) feeds
  the dense recall channel; absent/down it degrades to lexical
  exactly. Hash embedder remains the zero-config default.
- **Language organ is unvalidated with live models:** Ollama/OpenAI
  paths are covered by mocked-HTTP tests; no live provider run is
  claimed. The fake provider is a deterministic stand-in, not a model.
- **run_python is not a security sandbox:** user-supplied code runs
  with user privileges; protections are the gate, the user-source
  rule, timeout, env stripping, and hash attestation.
- **Benchmarks are synthetic:** memory recall on the fixed
  50-fact task was 8/20 through v1.11.0 (storage-side loss:
  prune deleted fragments); v1.12.0 prune-to-archive + archive
  recall measured 20/20 with selection intact
  (evidence/retention_consolidation_v1120.json). Canon count rose with retention (7→18);
  v0.8.1 verified the 18 are distinct facts (max pairwise overlap
  0.159), each with a used survival — canon dedup and the
  used-survival rule now structurally prevent near-duplicate and
  purely passive canons. v0.8.2 tested provisional canons
  (confirm on later use, demote if unused): no window preserved
  recall while demoting (w=5: 2/20, w=10: 6/20, w=20: 8/20 with
  zero demotions) — canon status during ingest is load-bearing.
  Since v1.0.0 the default window is 20: the long-horizon test
  met the ship criterion (recall 20/20 vs 17/20 baseline, 37
  demotions, full canons 29 vs 54), while the short-horizon
  negative result above stands as measured. Measurements in
  docs/BENCHMARKS.md. Research-loop and reasoning benchmarks run
  on fake corpora/providers; live-model numbers are reported as
  not run. No external benchmark (SWE-bench etc.) has been run;
  that needs a real model.
- **Gap detection:** true SOAR impasses from C2 operator
  selection (v1.4.0: no_operator / tie / no_change / rejection,
  ledgered `soar_impasse`, closed by resolving claims) alongside
  unanswered asks, contradictions, stuck-state proxies, owner
  topics, and weak hits. Whether impasse-triggered goals beat
  proxy triggers on precision/recall is unmeasured.
- **Autonomous learning is gated, not open:** the research organ
  fetches only allowlisted hosts (robots.txt respected), within
  per-ask caps (no daily budget since v1.5.4), and only after
  the owner configures a search provider.
  Web claims cannot canonize without corroboration or owner
  ratification. v0.8.1 gives unpromoted claims a bounded grace
  window (5 rebirths) awaiting corroboration, with corroboration
  fetches prioritized; claims that never corroborate expire out
  of grace and face normal retention.
- **Loop semantics are Stage C's interpretation** of the chain's 5-loop
  core: derived emissions, starter set of 8 sub-loops. The 125-loop
  population grows by registration. Loop learning is outcome-driven
  **weight adaptation** (±0.05, clamped), not gradient learning.
  v0.8.1 made it causal: penalties only for emissions whose
  patterns carried load into the collapse; rewards only for
  survivals that were actually retrieved afterward. Every change
  ledgers its basis. Whether adapted weights improve any measured
  outcome is still unvalidated.
- **Shell scope:** single-writer (one process per home, lock-enforced);
  daemon is a foreground loop, not a system service. S4 world access
  is narrow by design: top-level inbox files only, text only, size
  caps; HTTP fetch is GET-only and off by default. Idle heartbeat
  metabolism is real but simple (loop rehearsal + goal cycles).
- **Deterministic core:** seeded RNG (seed ledgered), logical time.
  Same inputs + seed -> same run (verified by replay in the demo).

## What would make this legit (falsification path)

The public break-it challenge is [CHALLENGE.md](CHALLENGE.md)
— five attack classes with runnable reproduction commands.

The [2026-12-03 full-stack audit](docs/AUDIT_2026-12-03.md)
re-proved every register claim, found the relevance layer wanting,
and records the fixes and the re-test — failures at full size.


- T/granularity ruled (bigram T=120, multi-seed confirmed); longer-horizon
  calibration (1000+ pulses, real conversational input) before treating
  T as settled for good.
- C11/C12 built and run (v0.6.0): savepoint checksums/named
  checkpoints/audit + conformance suite with machine-readable
  evidence. Longer-horizon stability runs (1000+ pulses, real
  conversational input) remain future work.
- 15D dimension scores computed from real ledger records with evidence
  per dimension and uncertainty stated; weights stay uncalibrated
  priors until calibration data exists.
- RCAP300 pilot with a second rater at kappa >= 0.60 before any
  validated-agreement claim.
- OCT-1's falsification standard stands: a high-C, low-M system that
  remains stable without rebirth would break it. The ledger makes that
  checkable on every run — and calibration shows collapse pressure is
  real in every regime tested.
