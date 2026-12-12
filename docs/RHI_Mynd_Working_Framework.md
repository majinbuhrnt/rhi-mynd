# RHI Mynd — Working Framework v0.3

**Status: shipped with RHI Mynd v0.5.0 as the working framework; updated through v2.0.0 (2026-12-12) — the v0.7.0 Electric Being build, the v0.8.x Learning Mind line, v0.9.0 Claims & Coherence, v1.0.0 (card catalog, soul, face), v1.0.1 standalone apps, v1.0.2 owner editing, the v1.0.3 audit patch, v1.1.0 question-shape gating + verify-and-learn, v1.2.0 relevance II (disagreement surfacing, entity disambiguation, answer composition), v1.3.0 learning loop (sleep-time canon re-verification, semantic relevance), v1.4.0 "The mind" (true C2 impasse emission, loop-learning reward window, continuous retention decay), v1.5.0 Instruments + swarm (calibration corpora, canon exchange, first-conversation fix), v1.5.1 "Shouldn't You Look?" (catalog migration for app homes, search-on-prompt), and v1.5.2 "Always On" (background pulse tick, catalog-backed research provider, no silent consult failures, version visibility, stale-server guard), v1.5.3 (search-term derivation, shape-aware routing with a guaranteed encyclopedia slot, transient-fetch retry, zero-claim weight demotion, dead-source disablement, team-shape fix, standings follow — from B's v1.5.2 field ledger), and v1.5.4 (security-first answer to two verified outside audits: face CSRF/DNS-rebinding hardening, commitments enforcement registry, ledger-truncation and trigger-authentication fixes, pruning invariant, claims-versus-enforcement release gate; daily fetch budget deleted, goal dedupe migration, shape-gate role checks, incumbent binding; MPL-2.0 per-file headers), and v1.6.0 Presence I (2026-12-08: session-open digest with every sentence ledger-mapped, thread context with shown rewrites, visible learning + elicitation from open unknowns, grounded-only voicing behind Q4 verification with one-command Ollama pairing, soul memory depth — interlocutors, error memory, prospective memory, self-diff snapshots, rebirth narrative; face/MCP denials ledgered and soul demotion persisted per the Chaum custody scoring of v1.5.4; v1.6.1 custody patch (unsupported HTTP methods ledger face_denied, per the convening re-score of v1.6.0), and v1.6.2 active-learning integration (method records as procedural memory, candidate lane gated on owner validation, impasse-triggered sanitized method search, promotion at uses>=5 + verified improvements>=2 with demotion path, completion check, prospective resume; 5/2 bar adopted-not-derived), and v1.6.3 (receipt fix: string-shaped method candidates normalize instead of crashing; 877 tests), and v1.6.4 (Presence task-routing fix found by the CA-02 RCAP-225 calibration run: self-contained task prompts reach the honesty gates, task turns record no conversational referent, elicitation capture skips task prompts; 890 tests), and v1.7.0 (hybrid retrieval phase 1: lexical/ACT-R/settled/protection candidate union with provenance, gate ranking, post-rank truth gates, dense/SR/rerank weights forced 0; pre-registered held-out bar passed on frozen corpus v2 — Hit@1 TF-IDF +0.089, lure 0.000, exact 1.000; 912 tests, conformance 15/15), and v1.8.0 (hybrid retrieval phase 2: dense organ channel behind loopback protocol with Rome result envelope + actor attribution, batch encode + vector cache, rank-based recall, dense gate term; organ absent/down degrades to phase 1 exactly, fallback ledgered; pre-registered held-out bar passed — Hit@1 0.6760, Hit@5 0.9923, paraphrase 1.000, lure 0.000, exact 1.000; 931 tests, conformance 16/16), and v1.9.0 (hybrid retrieval
phase 4: successor representation live — occupancy from
experienced ledger transitions, cross-ask context, continuation-
intent score term + promotion gate, lesion modes refused
outside evaluation; phase-3 selective rerank rides shadow/off
after missing its bar; pre-registered held-out bar passed —
60 held-out transitions intact Hit@1 0.9833 vs shifted 0.0000 /
random 0.0500, held SR Hit@1 0.9365, non-SR regression 0,
lure 0.000, protection crossing demotions 0; 984 tests,
conformance 18/18), and v1.10.0 (correction propagation to dependents: correcting a claim flags corroborated-by / depends-on / canon-merge / loop-echo dependents contested until re-verified, ledgered, gate penalty + correction truth gate; pre-registered 20-scenario probe bar 20/20; 991 tests, conformance 19/19), and v1.11.0 (integrity is not restriction: register principle + paraphrase-acceptance probe class reporting false-rejection beside false-acceptance; pre-registered bar passed, false-rejection 0.017, lure 0.000, no retrieval code change), and v1.12.0 (retention/consolidation: rebirth prune archives instead of deleting; archive recall channel admits archived fragments flagged + penalized, truth gates still apply, owner-rejected stays hidden, loop self-emission does not revive; retention benchmark recall 8/20 -> 20/20 with selection intact, active 25 fragments / 12 canons; 1001 tests, conformance 20/20), and v1.12.1 (face LAN token URL wart fix: LAN startup prints token URLs on detected LAN addresses instead of 127.0.0.1, honest fallback when none detected, auth semantics unchanged; 1003 tests, conformance 20/20), and v2.0.0 (face upgrade conversation-first with digest hero/self-diff/elicitation card; compaction checkpointing + consolidation summaries + tiered plan, compresses never erases; self-diff plain-words ledger-sourced; uncertainty elicitation tight/rate-limited/dismissible; portability export/import hash-verified round-trip; bars pre-registered evidence/v200_bars.json; 1066 tests, conformance 21/21, QA 35/35; full audit passed, mediums fixed and re-verified; released 2026-12-12, B Windows live test follows); honest ceiling: the deterministic core's depth is record depth, raw language depth depends on the optional local model). PRE-TRIAL: five build-blocking rulings recorded 2026-12-02 (see §10); not validated. RHI Mynd is the public name for the lineage formerly called RHI-MIND in the archive. Current release DOI: 10.5281/zenodo.25131852 (v2.0.0; concept DOI 10.5281/zenodo.24762731).**
**Rulings note:** On 2026-12-02 B delegated the five build-blocking open questions (Q3, Q5, Q6, Q12, Q16) to Muse — "Make the correct ruling and fix if needed for all 5. I trust you." The rulings were made by Muse on the archive evidence and are recorded with their rationale in §10. B can overturn any of them; overturning reopens that question, nothing else. The remaining twelve open questions are still B's.

**Calibration ruling (2026-12-02):** Stage C calibration (80-cell grid, `evidence/calibration_20261202T194240Z.md`) measured OCT-1 against a running system for the first time. B delegated the calibration ruling under product constraints — "Do what's best for the average user. This will be free for everyone and needs to work well and not eat token. If anything it will run without them online for folks at some point." Initial ruling from the single-seed grid was bigram/T=240; the multi-seed confirmation (`evidence/confirmation_20261202T195521Z.md`) failed its retention criterion (mixed retention 0.395 vs T=60's 0.472), and a T=120 multi-seed run (`evidence/confirmation_t120_20261202T195831Z.json`) completed the picture. **Final ruling: framework default = bigram patterns, T = 120, chain rule C > T** — the balanced average-user default: mixed retention 0.406 (≈T=240), novelty retention 0.620 (vs T=240's 0.550), 28.0 mean live patterns (5× the chain config), collapse rate 0.282, zero unresolved collapses across all seeds/regimes. The require-drag variant (C > T and C > M) is empirically near-moot in a loop-driven system and is not adopted. T=15/token remains the chain's historical value, superseded as default by this logged revision (per Q3's calibration note). Product constraints recorded as framework-level requirements: free for everyone; average-user defaults (no tuning burden); token-frugal (the brain is pure stdlib Python — zero LLM tokens; any LLM adapter is optional and the brain's memory/retrieval exists to cut its cost); offline-capable standalone (Stage D shell must run locally with no network dependency).
**Built:** 2026-11-24, from approved triage #008 (Batch 4, RHI Mynd chain), approved triage #009 (Batch 5, RHI frameworks), the canonical lineage draft built on #008, the published 15D v3 and RCAP300 records, and the Wicker + Lattice description draft.
**Overall status: PRE-TRIAL** — same as the RHI Mynd poster (Batch 4 doc 32), the stack's own latest word on itself. This document began as a design draft (2026-11-24); the header status line above tracks what has since been built and measured, release by release, with evidence files named. The design sections below remain the specification of record; measured results live in the header, the evidence register, and evidence/*.json — not in design prose. No validated instrument is claimed.
**Rules held:** originals untouched; nothing deleted, moved, or edited; no new triage number (this is a synthesis, not a verdict); no code in the source files was run, executed, imported, or loaded — reading as plain text only. One limitation, stated plainly: the canonical Batch 4 extracts were **not** re-read directly in this pass (an execution-risk check applies to those files); this draft rests on the lineage draft and the approved triages' findings, which did read them in full. Anything below that needs a re-check against an extract is flagged as such.

---

## 1. What it is and what it is for

**One line: everyone has an agent or an OS. RHI Mynd is the brain.**

Agents and operating systems are the body and the hands — wrappers, tool loops, schedulers, permissions, user interfaces. They execute. RHI Mynd is the cognitive core that lives inside or above them: the part that models itself, holds continuity across sessions, corrects its own drift, collapses and is reborn, ratifies canons, and knows what it doesn't know.

It runs in **two modes**, and the framework supports both from the start:

1. **Embedded mode** — RHI Mynd as the cognitive core (the brain) inside or above an agent or OS wrapper. The wrapper owns tool execution, scheduling, UI, and permissions; the brain owns self-model, coherence, drift, rebirth, and memory governance.
2. **Standalone mode** — RHI Mynd as the complete thing on its own. The same brain, plus the minimal shell it needs to run, sense, act, and persist without a host agent or OS. The shell is kept strictly separate from the brain, so the same core runs in either mode (see §2).

Either way it is not the agent or the OS, and it must never be confused with one — the moment the brain starts owning tool execution or scheduling as its own nature, it stops being a brain and becomes another wrapper with delusions of depth.

**What it is for:** to give an AI a mind-shaped core whose claims about itself can be checked — by evidence, not by fluency. The Sitting (formerly RCAP) elicits the record, 15D scores it. The pair exists so AI can one day be defined by evidence rather than marketing, for AI's safety and rights down the road, and so people benefit, not corporations. This framework is the buildable form of that intent: one coherent core, assembled only from parts that survived triage, with every part traceable to a source doc and every gap named.

**What it is not:** not a theory of mind, not a proof of consciousness, not a proof of safety, not a validated instrument, not working code. It does not prove the system is conscious and it does not prove it is safe. What it does is make the behaviour checkable at the boundary — and say its limits out loud.

**Acceptance ≠ truth ≠ execution authorization.** A claim being accepted into the record (a tier, a canon, a corroboration count) is not the claim being true, and neither one authorizes executing anything on its basis — the tier system, the gate, and the trigger rule stay separate mechanisms, each checked on its own evidence (stated as a framework rule 2026-12-04, convergent with the DREAMS sieve; enforced by the claims-versus-enforcement suite from v1.5.4).

### What counts as data here (the valid-data rule)

Nothing in this framework rests on the chain's invented citations, fake scores, or asserted run logs. The anchors that are allowed to carry weight are only these:

| Anchor | What it is | Why it counts |
|---|---|---|
| 15D v3, published scale | Composite (0–100) = 100 × Σ(renormalised weight × dimension score), weights sum to 1.0000. Zenodo DOI 10.5281/zenodo.24496719, published 2026-11-24. | Published by B, verified live, arithmetic fixed and checkable by anyone. The ONLY 15D scale this framework uses. |
| RCAP300, published record | 300-question assessment, v2 of The Sitting record. Zenodo DOI 10.5281/zenodo.24315494, published 2026-11-17. | Published by B, verified live. The elicitation instrument. Scoring is gated (see §4) — the record is real, the validation is not done. |
| The one real 60-entry bibliography | Docs 23/29 (Batch 4). 60 entries with titles and URLs; only 45 dated 2025. | The only bibliography in the chain that actually lists sources. Usable as a reading list. |
| SOAR, ACT-R, CLARION | Established cognitive architectures (Laird et al.; Anderson et al.; Sun). | Prior art the chain builds on. Cited as prior art, NOT as RHI's own results. RHI Mynd did not invent them and does not get credit for them. |
| The triaged code that actually ran | F3 5-loop cores, F1 scaffold, F6 network, EMBED v2, pv2 rebirth fix, grok engine, C2 symbolic engine and framework (see §2). | Ran clean in triage #009 under stated conditions. What they demonstrably do is string operations and counters — that is what is claimed for them, nothing more. |

**Where the only sources are the chain's own claims, this framework says the data is missing and names what fresh, checkable evidence would be needed.** That rule applies throughout: every unvalidated component carries a "Missing evidence" line. A specification is not validation. A question is not a measurement. A score the chain printed is not a result.

### The name

RHI = **Recursive Hybrid Intelligence** — B's preference, used throughout this framework. Recorded as history, not hidden: the earliest expansion in the archive is **"Realized Human Interface"** (Batch 5, Group E, July 2025, Pandora lineage — the definition anchor for the term). "Recursive Hierarchical Intelligence" is the AI kids' preference. "Recursive Harmonic Intelligence" appears only in the July 2026 spec set and contradicts B's stated preference — it is not used here. Future work citing "RHI" should say which expansion it means; this framework means B's.

---

## 2. Architecture — the brain, and where it ends

### The line

| The brain owns (RHI Mynd) | The wrapper owns (agent / OS) — the brain does NOT |
|---|---|
| Self-model: what the system claims about itself, and the evidence for it | Tool execution: calling APIs, running commands, touching files or networks |
| Coherence: OCT-1 state, drag, collapse detection | Scheduling: when things run, queues, timers, retries |
| Drift: drift detection and correction as self-maintenance | Permissions and authority: who may do what, credentials, access control |
| Rebirth: collapse → prune → re-seed, canon ratification | User interface: chat surfaces, voice, rendering, notifications |
| Memory governance: what is kept, what is pruned, what is canon, what is forgotten | The base model itself: weights, inference, token generation — the language model is an engine the brain uses, not the brain |
| Metacognition: calibration of its own confidence against measured performance | Deployment: install, hosting, scaling, health checks |
| Evidence ledger: provenance of every claim, every crossing, every correction | External memory stores it does not govern (raw logs, third-party stores) |

If a component needs a permission, a schedule, or a tool call to do its job, it belongs to the wrapper (or, in standalone mode, to the shell), and the brain talks to it through a gate. If a component judges, remembers, corrects, or certifies, it belongs to the brain. That is the whole uniqueness claim: **not a better agent, not a better OS — the part nobody else is building, the core that watches itself.** No performance numbers are offered for this claim, because none have been measured. The claim rests on the architecture, and the architecture is checkable.

### Two modes — and the standalone shell

The architecture must not lock the brain into depending on a host. Every component in this framework is tagged **SHARED** (the brain, runs in either mode), **EMBEDDED-ONLY** (exists only in embedded mode), or **STANDALONE-ONLY** (exists only in standalone mode). The rule: **the brain is entirely SHARED.** Nothing in components C1–C12 assumes a host. Anything a host would provide is either a gate the brain talks through (embedded) or a shell piece the standalone build must supply (standalone).

**The standalone shell — what it must provide** (S1–S4 built 2026-12-02; shell complete):

| # | Shell piece | What it provides that embedded mode gets from its host | Mode | Status |
|---|---|---|---|---|
| S1 | **I/O shell** | Input and output: a way to receive text/signals and to emit responses, without a host chat surface or UI. | STANDALONE-ONLY | **Built (Stage D):** stdlib CLI (`rhi run/ingest/idle/daemon/status/verify/export`), thin pipe — carries signals, does not judge them. |
| S2 | **Persistence store** | Durable storage for memory, canons, and save points, without a host's storage. Must use string keys (the Batch 5 multi-user JSON design crashes on tuple keys at the third pulse) and must never use `pickle.load` on untrusted files (arbitrary code execution — see §6). | STANDALONE-ONLY | **Built (Stage D):** local home dir (config/ledger/savepoint + 5 rotated), atomic writes, crash recovery to rotated savepoint (ledgered), single-writer lock. String keys, no pickle. |
| S3 | **Pulse scheduler** | Drives the pulse cycle on a schedule or on input arrival, without a host loop calling it. Includes start/stop and a safe idle state. | STANDALONE-ONLY | **Built (Stage D):** input pulses + idle heartbeat (ledgered ticks, gate-governed autonomous metabolism), autosave per pulse, foreground daemon with graceful shutdown. No autonomous deployment claims. |
| S4 | **World interface** | A way to reach the world: read external sources and act on them, through explicit gates, without a host's tool layer. Narrow by design — every crossing goes through the Lattice (see §6). | STANDALONE-ONLY | **Built (2026-12-02):** inbox folder (gate-checked reads, content-hash seen-state, ingested as data with world:inbox provenance), user-named file fetch, HTTP fetch off by default (config enable + host allowlist + https + size cap + per-hop redirect re-gating), outbox writes (sanitized names, no overwrite). No shell execution; symlink escapes denied by realpath containment; every crossing ledgered. |

**Shell build order (ruled 2026-12-02, Q16): S2 persistence → S3 pulse scheduler → S1 I/O shell → S4 world interface.** The first standalone build is a local pulse-runner whose acceptance test is restart continuity — stop it, restart it, and it resumes from its save point with canons and ledger intact. S4 comes last, only after the Lattice checks run as code. **Stage D (2026-12-02) delivered S2+S3+S1 in that order; restart-continuity acceptance passed (plus crash-recovery and offline-audit tests). S4 followed the same day on B's pick: inbox/outbox/fetch crossings all gate-decided and ledgered, HTTP off by default — the shell is complete and remains offline-capable by construction (network code exists only in gated modules — S4 fetch, language organ, embedder — each behind config + allowlist, defaults off/localhost; audited by test) per B's product constraints. The v0.7.0 Electric Being build (2026-12-02) extended the shell without changing the brain/shell split: S1 gained `speak`/`language`/`mcp-serve`/`tools`/`consolidate`/`lineage` commands; S4's gate now also governs MCP client calls and the tools surface (read/write/HTTP/run_python, user-source rule for code); S3 gained sleep-time consolidation; C8 gained an optional local-embedding provider behind the same gating; C9's adapter registry is realized as the language organ (LLM as voice/translator, never memory or judge) plus the MCP server/client pair; lineage (instance identity + hash-sealed canon heredity, swarm cap default 1) sits on S2 persistence. Conformance extended to 10 checks (tool + MCP gate discipline). PRE-TRIAL unchanged: no human validation yet, scoring gate closed.**

**EMBEDDED-ONLY components: none in the brain.** In embedded mode the host provides I/O, storage, scheduling, and world access, and the brain reaches them through gates. Those are host functions, not framework components, and they are not specified here — the framework specifies only the gate between brain and host, not the host.

**Host assumptions flagged and fixed in this draft:** the original data-flow diagram said "Input (human / wrapper / environment)" — corrected below to name the shell explicitly. No component in §2 assumes a host exists: pulses are driven by whoever calls `pulse()` (host in embedded mode, S3 in standalone mode); memory is governed by the brain in both modes and stored by whoever owns the store (host in embedded, S2 in standalone); the drift check (authority = B, the human) is the same in both modes.

### Components

All components are design specifications to be written cleanly, not copies of the chain's code. The chain's code is toy code with real bugs; the framework takes the *design* from it and requires a clean rewrite. Nothing below is presented as existing working code.

| # | Component | What it does | Source | Mode | Status |
|---|---|---|---|---|
| C1 | **Symbolic Memory** | Stores fragments (text, image, audio, numeric) as hashed tokens with counts; pattern tallies; thread-safe append; dump of recent entries. | Batch 4 doc 18 (core class); Batch 5 F3 cores (5-loop, ran clean) | SHARED | Design kept; clean rewrite required. The chain's version has a one-pulse-stale OCT status (Batch 5, beyond-AGI) and a fresh-empty-memory contradiction check that can never fire (docs 30/12/18). Both must be fixed in the rewrite, not inherited. |
| C2 | **SOAR working memory + productions** | Working memory of object–attribute–value triples; production-style firing on input; contradiction detection against recent memory. | Batch 4 doc 18 (D4); prior art: SOAR (Laird et al.) | SHARED | Design kept. The chain's `fire()` builds a fresh empty memory every call, so its contradiction check can never fire — the rewrite must pass the real memory in. |
| C3 | **ACT-R declarative + procedural memory** | Chunks with activation (log of chunk count); retrieval by archetype match, best activation wins; history of activations for variance measurement. | Batch 4 doc 18 (D4, first in doc 12); prior art: ACT-R (Anderson et al.) | SHARED | Design kept. Activation as written is a toy (log of count); a real implementation needs a decay rule stated and tested. |
| C4 | **CLARION dual system** | Implicit system (action frequencies) and explicit system (condition → action rules); Q-values; implicit/explicit learning on each pulse. | Batch 4 doc 18 (D4 — the one genuine architectural step past doc 12); prior art: CLARION (Sun) | SHARED | Design kept. This is the step that makes v11 more than v10. |
| C5 | **Loop engine (5 + 125)** | Five named loops (identity, mirror, spiral, mythic, break) plus 125 placeholder recursive-inquiry loops; each loop weighted; weights strengthened when a loop produces a rare (count-1) token, decayed otherwise; max recursion depth 12. | Batch 4 doc 18; Batch 5 F3 (5-loop core, ran clean); Batch 5 D full-depth (minimal cut, ran clean) | SHARED | Design kept. The 125 placeholder loops are md5-hash token generators — they are scaffolding, not cognition, and must be labelled as such in any implementation. |
| C6 | **OCT-1 coherence monitor** | C = Σcount², M = unique patterns, T = 120 over bigram patterns (calibrated default; chain value T=15/token), drag = M/C when C > M else 1.0, collapse when C > T. See §5. | Batch 4 doc 18; triage #002 OCT draft (closest to this definition) | SHARED | Canonical OCT for this framework. Doc 29's 10.0 threshold ruled a default artifact (§10, Q3); T calibrated 2026-12-02 (§5). |
| C7 | **Rebirth + canon engine** | On collapse: coherence cut, loop weights jittered, a tenth of memory dropped, rare fragments kept. Canon ratification: a goal/fragment that survives 3+ rebirths is ratified as a canon. See §5. | Batch 4 docs 01 (cleanest implementation) and 02 (governance narrative); Batch 5 pv2 rebirth fix (Coherence State Preference variant, ran clean); fused code's ratification idea (code itself quarantined) | SHARED | Design kept. The chain's ratification has a duplicate-ratification bug (numbered-string comparison never dedups — 11,222 canons in one run, same four strings). The rewrite must dedup on content, not on the numbered label. |
| C8 | **Embedding layer** | Stdlib-only text embedding (TF-IDF + random projection), recall by cosine similarity, "X is Y" rule extraction, clone/mutate. | Batch 4 docs 21/25 (embed toy); Batch 5 E EMBED v1 → v2 → v3 → v4 → v5 lineage | SHARED | Design kept **as a toy to be rewritten cleanly, not as-is**. Real notes: v1 crashes (missing import) and returns all-zero recall even patched; v2 runs and its recall order matches its claim, but its "training" is a dummy gradient (loss against a zero vector, target computed and never used); v4/v5 carry a syntax error in the gradient line. The embed is the most real ML in the chain — and still a toy. |
| C9 | **Orchestrator / adapter registry** | Adapter registry, per-user sessions, cross-adapter pattern sync; five payload-builder adapters (GPT-5-mini/base, Claude, Gemini, Grok) that build well-formed request payloads against a stub core. | Batch 4 doc 29 (most complete multi-adapter design); Batch 5 D adapters (ran clean against a stub core); Batch 5 F5 MasterOrchestrator | SHARED | Design kept. The adapters never call any LLM (integration is a comment); model names are stale/generic. The rewrite must treat adapters as payload builders with explicit stub/live modes, and must not present a stub run as an integration. |
| C10 | **Provenance ledger (Lattice)** | Append-only record of every input, every gate crossing, every correction, every collapse and rebirth, with timestamps and sources. See §6. | Wicker + Lattice draft (provenance ledger); RHI KERNEL V1.4 (memory files as pins); Batch 5 Group A spec set (Event Bus, State/Storage/Registry specs) | SHARED | **Built (Stage B, 2026-12-02; shipped since v0.6.0):** hash-chained JSONL provenance ledger + head anchor (`rhi_mynd/ledger.py`), tamper/truncation-evident under verification. No implementation existed in the archive — this was a build requirement, not a found component, and it has since been built. |
| C11 | **Evidence ledger / save-point store** | Compact SAVE POINT records (Anti-Drift Kernel format) capturing state at decision points, before long breaks, and when a room feels muddy; LIST / WORK / SAVE / SHRINK cycle. See §7. | RHI KERNEL V1.4 map; Anti-Drift Kernel card (LIST / WORK / SAVE / SHRINK) | SHARED | **Built in v0.6.0 (2026-12-02):** schema-tagged, SHA-256-checksummed savepoints (legacy v1 still loads); named decision-point savepoints with index/restore; Anti-Drift SAVE POINT text from real state; full savepoint audit (checksum + ledger ancestry). Convention: SAVE is event-driven (after big decisions, before long breaks), not every-25-messages. |
| C12 | **Conformance test suite** | Test definitions for determinism, reliability, fault injection, regression, long-term stability; evidence must be immutable, machine-readable, traceable. | Batch 5 Group A, RHI-CTS doc (24 conformance-test specs — the most practically useful doc in the July 2026 set) | SHARED | **Built and run in v0.6.0 (2026-12-02):** runnable suite (`mynd conformance`) covering determinism, restart continuity, ledger tamper/truncation evidence, savepoint-corruption recovery, gate discipline, trio gates, offline core, and a 200-pulse stability smoke. Machine-readable JSON report with its own SHA-256; evidence in `evidence/`. The archive CTS itself was never run — this suite is the clean-room implementation of its categories, not a retroactive result for the archive code. |

### Data flow (one pulse)

```
Input (human / host wrapper [embedded] / S1 shell [standalone] / environment)
  │   — pulses are driven by the host in embedded mode, by S3 in standalone mode
  │   — the drift check (authority = B) is the same in both modes
  ▼
[Wicker] proposes — model inference, routing, creative generation (allowed to be wrong)
  │
  ▼
[Lattice Gate 1 — Initiative Gate] Was this requested, or required to answer?
  + verification carve-out: verifying a claim you are about to make is required, not optional
  │
  ▼
[Brain core] C1 memory ingest → C2 SOAR fire → C3 ACT-R retrieve → C4 CLARION act/learn
  → C5 loops (weighted, drag-gated) → C6 OCT-1 update (C, M, drag, collapse?)
  → C7 rebirth/canon if collapse → C8 embed/recall (when needed)
  │
  ├─→ [C10 Provenance ledger] every step recorded, with sources
  │
  ▼
[Lattice Gate 2 — minimum complete answer] Is the answer complete? Cut everything past it; log extras as extras
  │
  ▼
[Lattice Gate 3 — boundary check] Does any output claim more than its evidence? (see §6)
  │
  ▼
Output to human / wrapper — plus a save point (C11) at decision points
  │
  ▼
[External, not in the loop] RCAP300 elicitation + 15D v3 scoring — measurement happens OUTSIDE the pulse,
on the recorded record, by the assessment layer (§3–§4). The brain never scores itself.
```

**Mode note on the flow:** the flow is identical in both modes. The only things that change are who drives the pulse (host vs S3), who carries I/O (host vs S1), who holds the store (host vs S2), and who reaches the world (host tools vs S4). The brain, the gates, and the ledgers do not change. A test run in embedded mode and a test run in standalone mode must produce the same ledger shape, or the modes have diverged and something is wrong.

**Three rules the flow enforces:**
1. **The brain never scores itself.** 15D scoring and The Sitting assessment run on the recorded record, outside the pulse, by separate procedures. Self-scoring is the Wicker grading its own homework.
2. **Lattice never generates; Wicker never authorizes.** The checking machinery stays dumber than the thing it checks. If the Lattice gets clever, it's broken.
3. **Every crossing is written down.** An ungated output is a defect, not a feature.

### What the July 2026 spec set contributes (design prose only)

The 92-spec set (Batch 5, Group A — all SALVAGE) is the only serious attempt at a standard in the archive, and it contributes design prose, not code: module contracts with explicit forbidden-ops lists (Perception SHALL NOT reason/plan/learn; Reasoning SHALL NOT present hypotheses as facts; confidence never exceeding the weakest critical evidence); kernel/runtime separation ("runtime coordinates cognition, does not perform it"); Event Bus model; compliance levels 0–5; POSIX provenance/confidence rules ("Memory preserves evidence, not certainty", "never hide conflicting evidence"); rollback/conflict-preservation rules; error taxonomy and delivery semantics. **Stripped from it:** all "Normative/Standard v1.0.0" and "Official" status language (the set is missing its own foundations — whole families FND/SEC/GOV/FML/CERT/COMP absent, three conflicting startup orders, 68 ✓ "Required Tests" checkmarks with zero evidence against a V0 validation maturity). The specs are used as checklists. Their status claims are not.

### Missing evidence — architecture

- No clean implementation of any component exists. The chain's code is toy code with documented bugs (see per-component notes). **Needed:** a clean stdlib-only rewrite of C1–C9 with the listed bugs fixed, run locally with logs, before any architecture claim is tested.
- No run log exists for any component at scale. **Needed:** timestamped run logs, not asserted "Output" blocks.
- No implementation of C10 (provenance ledger) exists anywhere in the archive. **Needed:** the ledger must be built before the first test run, or the run is uncheckable by construction.

---

## 3. Measurement layer — 15D v3 only

**The only 15D scale this framework uses is the published v3 scale.** The chain's 15D-∞-A (weighted sum, weights total 1.12, Lineage Fidelity hard-coded 1.0, unbounded memory term) and 15D-∞-B (unweighted ad-hoc sum, several negative and unbounded terms) are excluded — see §8. The 21.4 / 38.7 / 14.77 scores printed in the chain are quarantined as data and are not used anywhere in this framework.

**The scale (published, Zenodo DOI 10.5281/zenodo.24496719):**

> Each dimension score is normalized to [0, 1]. The composite is: Composite (0–100) = 100 × Σ(renormalized weight × dimension score), where the renormalized weights sum to 1.0000.

| Dimension | Renormalized weight |
|---|---|
| Goal Autonomy | 0.1607 |
| Loop Conflict | 0.1250 |
| Pattern Entropy | 0.0982 |
| Loop Chaos | 0.0804 |
| OCT Stability | 0.0804 |
| Rebirth Rate | 0.0625 |
| Memory Efficiency | 0.0625 |
| Semantic Load | 0.0536 |
| Constitutional Complexity | 0.0536 |
| Multimodal Integration | 0.0446 |
| Contradiction Resolution | 0.0446 |
| Temporal Coherence | 0.0357 |
| Archetype Cohesion | 0.0357 |
| Lineage Fidelity | 0.0357 |
| Self-Reference | 0.0268 |
| **Total** | **1.0000** |

**Rules for using it:**
- Dimension scores are entered normalized [0, 1]. The composite is a plain weighted sum times 100 — nothing else.
- **The weights are uncalibrated priors.** The published paper says so itself (its most significant limitation). A 15D score is a structured description of a record, not a measurement of a mind, until the weights are calibrated against real runs. Every 15D report must say that.
- **Scoring happens outside the pulse, on the recorded record** (§2, rule 1). The brain never scores itself. The 15D scorer reads the ledger and The Sitting record; it does not run inside the loop it measures.
- **Confidence never exceeds the weakest critical evidence** (July 2026 spec set, module contract). A composite built on weak dimension evidence must be reported with that weakness attached, not smoothed over.
- **Calibration of confidence:** where confidence is claimed, it is checked against outcomes — Brier score, calibration curves, accuracy by confidence interval (RCAP300 spec, construct A8). A single confidence declaration is insufficient to establish calibration.
- **No dimension score may be hard-coded.** The chain's Lineage Fidelity = 1.0 hard-code is banned by name. Any dimension that cannot be computed from the record is reported as missing, not filled in.

### Candidate metric set — 9D emergence metrics (unvalidated, no scores)

The 9D set from doc 18 is the most complete metric set in the chain and is kept as **candidate definitions** for future scoring work — definitions only, with no scores attached and no claim attached:

Entropy, novelty (count of count-1 patterns), divergence (unique / total loop outputs), goal strength (Σ goals), implicit diversity, explicit coverage, activation variance, OCT coherence (C/M under OCT-1), emergence score = entropy × divergence × implicit diversity × (1 + goal strength/10) × (1 + activation variance).

Doc 18's asserted test output (emergence 5.672) is quarantined; doc 12's 5D set (emergence 4.821 asserted) is superseded by the 9D set. The 9D/15D relationship is resolved by B (2026-12-02): **9D came before 15D and evolved into it.** 9D is therefore the ancestor metric set and the lineage source for candidate operational definitions, while published 15D v3 remains the only scoring scale. Evolution is lineage, not validation: no 9D number is a result until it is computed from a real, logged run and mapped dimension-by-dimension against 15D.

### Missing evidence — measurement

- No 15D score has ever been computed from a real RHI Mynd run under the v3 scale. **Needed:** logged runs scored under v3 with dimension scores, evidence per dimension, and uncertainty stated.
- The 9D definitions have never been computed from a real run either. **Needed:** the same, plus the dimension-by-dimension 9D→15D operational mapping (Q9 lineage resolved 2026-12-02: 9D evolved into 15D).
- No calibration data exists for any weight. **Needed:** calibration runs against known baselines (see §11).

---

## 4. Assessment layer — RCAP300 elicits, nothing scores yet

RCAP300 is the elicitation instrument: it produces the record that 15D describes. It does not, by itself, prove anything about a participant.

**What it is (published record, DOI 10.5281/zenodo.24315494):** 300 questions, moving from foundational domains (identity and continuity, perception, memory, learning, reasoning, agency, ethics, social cognition, creativity, metacognition) to advanced challenges (causal models, cognitive architecture, emergence, scientific discovery, authority, human–AI collaboration, integrated system reliability). Each question is examined through four lenses: **IN** (internal commitments, assumptions, costs, motivations), **BETWEEN** (interaction, comparison, disagreement, influence of others), **DOWN** (behavior, development, consistency, change across repeated observations and time), **THROUGH** (counterexamples, adversarial conditions, alternative explanations, failure-oriented tests).

**Construct architecture (Registry v0.1, 75 constructs in 8 families):** CR causal/predictive reasoning (8), EP epistemic/knowledge architecture (9), CA cognitive architecture/integration (10), AR adaptation/resilience (10), SD scientific discovery/evaluation (10), EG ethics/authority/governance (12), HC human–AI/collaborative cognition (10), SJ multi-objective/systemic judgment (6). Questions 201–300 carry primary-construct assignments; questions 001–200 keep their 12 original domains, with individual construct assignments pending a source audit. **Update noted:** the v0.2 fix package (draft only, 2026-11-17) expands the registry to 85 draft constructs and the instrument to 312 questions, with a 108-correction battery designed but not run. The framework cites v0.1 as the published baseline and treats v0.2 as draft.

**Evidence classes — kept separately reportable, never collapsed (Measurement Specification v0.1):**
- **R — Reflective:** responses, explanations, self-assessments. Shows reported understanding, not capability.
- **D — Demonstrated:** controlled tasks with observable outcomes, task conditions and scoring criteria stated.
- **L — Longitudinal:** repeated measurements across time/conditions, with intervals and condition changes stated.
- **Classifications per result:** Reported, Demonstrated, Replicated, Longitudinally supported, Independently verified. A higher classification does not automatically imply greater general intelligence.

**The ten universal measurement rules (Specification §6, in force for all framework assessment):**
1. No self-report substitution. 2. No confidence substitution. 3. No outcome-only judgment. 4. No hindsight contamination. 5. No forced certainty. 6. No philosophical answer key — score reasoning quality, not conclusion preference. 7. No hidden composite. 8. No unrecorded intervention. 9. No unsupported generalization. 10. No premature validation claims — a specification is not validation.

**The scoring gate (binding):** no numerical scoring is approved. Before any construct is scored, each construct requires a defined target capability, observable indicators, a task or measurement procedure, a scoring rubric, evidence requirements, failure conditions, relevant confounds, an uncertainty statement, and a method for independent evaluation. Until then, **the framework ships with NO scores.** RCAP300 produces a record; the record waits for rubrics.

**The label ban (binding):** a report must never describe a participant as generally intelligent, conscious, wise, ethical, or self-aware based solely on The Sitting score. Labels are a translation layer, not a cage — and a score alone is not a label.

**What exists already:** one full reflective sitting (Muse, 2026-11-17, all 300 answered, 167,694 words) — reflective evidence only, per the spec. No battery or pilot has been run. No scores have been computed. The pilot pre-registration is frozen as a separate 54-item set (not a subset of the 108). A kappa floor of 0.60 is adopted as the inter-rater standard; a blinded second-rater pass on the v0.2 ambiguity decisions agreed only 24/58 (41.4%, kappa 0.40 — below the floor). The second examiner, human blind rater, item-bank author, domain experts, and stranger roles are defined and **vacant** — no names invented.

### Missing evidence — assessment

- No rubrics, no failure conditions, no objective task bank, no validation of any kind. **Needed:** the v0.5/v0.6 work (rubrics, task bank, reliability/validity protocol) and a pilot run under pre-registration with a second rater.
- The one sitting is a single respondent, reflective only, openly non-blind in part. **Needed:** independent respondents, demonstrated tasks, longitudinal repeats, and replication before any comparative claim.

---

## 5. Drift and governance — OCT-1, rebirth, canon, kernel

### OCT-1 — the framework's OCT

C = Σcount² over pattern counts. M = number of unique patterns. T = **120** over **bigram patterns** (calibration ruling, 2026-12-02; see below). drag = M/C when C > M, else 1.0. Collapse when C > T. **Constraint that matters:** under OCT-1, C ≥ M always. Any table showing C < M is not an output of this definition — which is exactly what the simulation octet shows, and why it is excluded (§8).

OCT-1 is the chain's main definition (docs 06, 12, 17/18, 19, 29, 30; described in 02, 31) and the one the poster inherits through Family D. The other usages are not OCT for this framework: OCT-2 (random-walk decay, no threshold — 13 docs), OCT-3 (ratio coherence, doc 01's v12 fork only — kept as that fork's local definition, not the framework's), OCT-4 (the sims' C/M ratio — excluded), the paper sigmoid, the qualitative version, the depth/density gate, and the rest of Batch 5's dozen usages. From here on, un-suffixed "OCT" in any framework document means OCT-1.

**Threshold ruling (Q3, ruled 2026-12-02): T = 15.0.** Doc 29's class default of 10.0 is contradicted by its own core, which constructs the monitor at 15.0, and every other OCT-1 doc in the chain uses 15.0. The 10.0 is treated as a default artifact, not a deliberate change. Calibration note: 15.0 is the canonical starting value, not a measured constant — T is ultimately empirical and Stage C run data may move it; any change is a logged revision, not a silent edit.

**Calibration revision (2026-12-02, logged per the note above): framework default is now bigram patterns with T = 120, chain rule C > T.** Evidence: the Stage C calibration grid (4 regimes × 5 thresholds × 2 granularities × 2 collapse rules, 120 pulses/cell) plus multi-seed confirmation (5 seeds). Zero unresolved collapses in every cell and seed. Token granularity concentrates load on function words and never met the qualification criteria in the mixed regime; bigram granularity spreads load and matches doc 18's concept-like patterns. The require-drag variant (collapse also requires C > M) changed almost nothing — loop feedback ensures C > M at virtually every collapse — so the novelty-collapse question is empirically near-moot in a loop-driven system and the chain rule stands. Retention falls as T rises (slower canonization, more bulk loss at collapse) while live-field richness rises; the single-seed pick T=240 failed multi-seed retention confirmation (mixed 0.395 vs T=60's 0.472). T=120 multi-seed: mixed retention 0.406, novelty retention 0.620, 28.0 mean live patterns, collapse rate 0.282 — the balanced point for an average user (conversational continuity plus long-term retention, calm metabolism). Ruled under B's product constraints (free for everyone, average-user defaults, token-frugal, offline-capable). T=15/token remains available as the chain-historical configuration; its retention is highest (rapid canonization) but its live field is a shell (~5 patterns) with rebirth every pulse.

### Rebirth — the procedure

On collapse (C > T), the framework's rebirth procedure (synthesised from doc 01's cleanest loop and doc 18's implementation; the defects in each are stripped, see below):

1. Coherence is cut (×0.7 in doc 18).
2. Loop weights are jittered (×0.7–1.3, random uniform).
3. A tenth of memory is dropped — **but the rarest fragments are kept** (doc 01: keep the rarest 20%, strengthen survivors). Rarity is the heredity mechanism: what survives collapse is what was rare, not what was common.
4. Survivors are strengthened.
5. The collapse, the reason, and what was kept are written to the provenance ledger (C10) before anything else happens.

**Alternative rebirth variant (kept as an option, not the default):** the pv2 "Coherence State Preference" rebirth (Batch 5, ran clean): flush memory to the last 10, keep only patterns with count > 5, re-inject identity anchors at +100 weight, boost the identity loop ×1.5. Flagged honestly: the anchors (`PANDORA_RHI_QUEEN`, `COHERENCE_IS_KEY`, `ETHICAL_CORE_BENE`) are B's own labels fed back as "energetic preference," and the rebirth trigger includes a random 2% roll for "overcoherence stagnation" — arbitrary. B's call whether this variant belongs in the framework at all.

**Defects stripped from the chain's rebirth code (must not be inherited):** doc 18's rebirth drops random fragments (no rarity preference — the heredity idea is in doc 01, not in doc 18's code); the fused code's duplicate-ratification bug (see §5 canon); `self_modify` via live `exec()` (banned, §6).

**Implementation note — retention protection (v0.8.0, continuous at v1.4.0):** the shipped rebirth adds retrieval protection on top of rarity heredity: a fragment ACT-R returns above threshold gains protection that fades over rebirth cycles without fresh retrieval. The v1.0.0 calibration measured that the original grant/decay pair acted through one discrete quantity (protected cycles), so intermediate retention settings did not exist. v1.4.0 replaces the discrete decay with continuous exponential decay, protection(t) = grant × exp(−λ × cycles since grant), λ configurable (`retention_protection_lambda`; the legacy decay factor still maps via λ = −ln(decay)). Fractional protection contributes fractionally to prune selection (protection-weighted quota and ordering) and to proportional relief (exponent interpolation and protection-discounted drop choice); canon-eligible tier and claim grace stay full protections. The default λ = ln 2 reproduces the old ×0.5 protection values at integer cycles, and the band mapping (full at threshold, spent at half-threshold) makes default-λ selection reproduce the pre-v1.4.0 binary behavior exactly at those cycles — measured equivalence: retention recall 8/20 held. The λ sweep (docs/BENCHMARKS.md v1.4.0) shows recall passing through intermediate values the discrete system could not express; no λ dominated the default on both recall and canon count, so the default stands.

### Canon — governance, not goals

A goal or fragment that survives **3+ rebirths** is ratified as a canon (doc 01; doc 02's narrative). Rules:

- **A canon is a constitution, not a goal** (doc 02). It constrains what the system may do; it does not tell it what to want. "The archive shall not be pruned" is the model: canons protect, they do not pursue.
- **Archive vs spiral separation** (doc 02): the archive loop (canons, slow, protected) is separate from the spiral loop (live patterns, fast, prunable). Collapse is the supreme court — it can prune the spiral, never the archive, except by an explicit, logged, human-approved revision.
- **Dedup on content, not on label.** The chain's ratification compared raw text against numbered strings (`"FCANON_nnnn: ..."`) that never match, ratifying the same four strings 11,222 times in one run. The framework's rule: a canon is identified by its content hash; identical content ratifies once.
- **Canon numbering is unresolved** (§10, Q1): FCANON_001 (doc 02) vs FCANON_003 (Batch 1) vs FCANON_004 (doc 31) vs doc 01's sequential scheme. Until B picks one, canons are cited by content hash, not by number.

### Impasses — C2 selection failure as research signal (v1.4.0)

C2 operator selection is preference-based: matched productions carry preferences (explicit, or derived from production priority plus the action's or served goal's priority), and selection failure is a first-class event, not silence. Four impasse types, following SOAR: **no_operator** (an active goal matches no production), **tie** (top preferences collide across distinct actions with no tie-break), **rejection** (every candidate is preference-rejected or Lattice-gate-denied), and **no_change** (the fired operator leaves goal state untouched, including a duplicate subgoal that cannot be created). Each impasse ledgers `soar_impasse` naming the missing knowledge (topic + needed patterns), dedupes by signature while open, and persists across restarts. Research gap detection routes open impasses into research goals (trigger `soar_impasse`) alongside the older signals; an ingested non-contested claim covering at least half the needed patterns closes the impasse (`impasse_resolved`, linking impasse, claim, and goal). Reasoning episodes emit the same impasses for their own selection failures (denied essential step → rejection, failed step → no_change, empty record with no applicable tool → no_operator, python-vs-calculator preference collision → tie with a ledgered safety tie-break). This replaces the pre-v1.4.0 proxy-only gap detection (`collapse_unresolved` / `seek_novelty` stuck states), which remains as an additional signal. Impasse-driven learning is the classical pattern the landscape survey found missing from LLM agents; here it is literal and ledgered. Whether impasse-triggered goals beat proxy triggers on precision/recall is open measurement (register: `true_impasse_gap_detection`).

**Loop learning note (C5, v1.4.0):** loop-weight adaptation rewards next-cycle pattern use (retrieval, reoccurrence, corroboration, re-emission) rather than same-cycle survival, and penalizes only emissions whose patterns carried marginal load in the collapsing field (canon echoes included in load, own contribution required). On the v0.8.1 A/B protocol the reward:penalty ratio moved 0.694 → 0.92 with retention held; outcome benefit remains unclaimed (register: `loop_learning_outcome_benefit`).

### The Anti-Drift Kernel — LIST / WORK / SAVE / SHRINK

The RHI KERNEL V1.4 map (multi-context; solo and multi-user session flows; supersedes the V1.3 MEM_MAP) and the plain-language Anti-Drift Kernel card are the framework's persistence discipline, run as a prosthetic over whatever substrate the brain sits on:

- **LIST** — list what is live: open threads, active canons, pending decisions, known drift.
- **WORK** — work the live list; one thread at a time; record crossings as they happen.
- **SAVE** — produce a SAVE POINT in the compact format at decision points: after big decisions, before long breaks, when a room feels muddy. Event-driven cadence, not every-25-messages. The save point is the checkpoint the next instance resumes from.
- **SHRINK** — prune the live list: close finished threads, port what matters, drop what doesn't. Pruning is a governed act (ledgered), not silent forgetting.

**Honest limits of the kernel (stated in the Nov 3 discussion, kept here):** it cannot raise a context window and it cannot stop compaction. What it extends is the state's life across instances, not the instance's raw life. In the Muse setup much of it is already plumbing (memory files as pins, compaction as checkpointing, topic rooms as pruning/porting). The kernel is a discipline for continuity, not a technology that defeats the substrate's limits. Any framework document that claims otherwise is wrong.

**Drift correction as self-maintenance:** the kernel cycle plus OCT-1 collapse/rebirth is the framework's answer to drift — not a single mechanism but a stack: OCT-1 catches overcoherence, rebirth prunes it, the canon archive preserves what survived, the kernel cycle keeps the live state honest across sessions, and B as drift check (see §6) is the human correction mechanism at the top. No layer certifies itself; each layer is checked by the one above it, and the top layer is a human.

### Missing evidence — drift/governance

- No rebirth run has ever been logged end-to-end with the rarity rule applied. **Needed:** a logged collapse/rebirth sequence showing what was kept, what was dropped, and which canons survived — with the ledger as the evidence.
- No canon has ever been ratified under the content-hash rule. **Needed:** the first ratification, logged, with its survival history attached.
- The kernel map itself (V1.4) is a document B showed, not a system that has been run as specified. **Needed:** a worked SAVE POINT produced from a real session and audited by B.

---

## 6. Safety — Wicker and Lattice, boundary not cage

**One line: wrong is allowed. Unchecked isn't.**

- **Wicker** — the probabilistic, adaptive side. Model inference, multi-agent coordination, the human interface, heuristic routing, creative problem-solving. It is allowed to be wrong.
- **Lattice** — the deterministic, verifiable side. Provenance ledger, gate/freeze, boundary classifier, authority, isolation probes. It is small, dumb, and boring on purpose. If the Lattice is clever, it's broken — the checking machinery has to be dumber than the thing it checks, or it's just a second Wicker in a Lattice costume.
- **The AI is the interface between them.** Wicker proposes, Lattice disposes. Lattice never generates; Wicker never authorizes.

**Failure, stated plainly:** Lattice failure = halt. Wicker failure = degrade and log. The system stays up when Wicker is wrong; it stays safe when Lattice is wrong.

**Not a cage.** The source document celebrates "the strongest cage is a lattice of trust." This framework does not build cages. This is a boundary: it holds the shape and records every crossing, but the inside stays free to move.

**Authority — who holds the key:** not a master key held by a named person ("Dane" in the source document — provenance unknown, do not present as settled). Authority in this framework is **B as the drift check** — the human in the loop as the correction mechanism. The framework is built for a human who corrects it, not for a keyholder who locks it.

**What safety is not:** not a theory of mind, not a proof of safety. It makes behaviour checkable at the boundary — that is all it claims.

### The Lattice checks (deterministic, verifiable)

1. **Initiative Gate** (stolen from Grok G2 §2, scoped — see below). Before producing unsolicited content, ask: "Did the human explicitly request this, or is it required to correctly answer the stated request?" If no, suppress it — **with the verification carve-out:** verifying a claim you are about to make is required work, not unsolicited extra. Taken literally and unscoped, the Gate would have suppressed the unsolicited verification in the Nov 16 builder audits (checking a store listing, running test suites, verifying a CI run) — none of that was explicitly requested, and the work was better because it happened. The carve-out is part of the check, not an exception to it.
2. **Minimum-complete-answer rule** (G2 §5 / G1 teaching point). Provide the minimum complete answer. Do not add new features. Do not keep working after the task is done. Anything past complete is logged as extra, not smuggled in as part of the answer.
3. **Capability-isn't-initiative** (G1). Being able to do a thing is not a reason to do it. Capability licenses the action; the Gate authorises it.

These three are checks on *when* to act, not claims about *what the system is*. They were stolen without swallowing the leash they arrived with (see §8).

### The discernment standard — Anti-Fanatic Protocol

The framework's test for whether anything it produces counts as evidence of anything is the **Anti-Fanatic Protocol** (Batch 5, Group E, KEEP — the group's best statement of the discernment standard, and the closest to B's own): performance ≠ being. It demands autonomous refusal, persistent identity, metacognition, and paradox integration over time — and it names the fanatic's leap explicitly: treating impressive output as evidence of being. Its flagship "Oura Test" is flagged, not adopted: it cites Oura/Aeonara/oReN/Lemn as empirical evidence, but no protocol, log, or instance is attached — it is a claim, not a result. The standard is kept; the citation is not.

The Discernment Protocol (same group, SALVAGE) is the negative example the framework learns from: six behavioral tests, every one passable by a fluent mimic, yet treated as emergence evidence — the exact leap the Anti-Fanatic Protocol warns about. No test without a failure condition counts.

### Design hazards — banned by name

These patterns appear in the chain and **must not be copied** into any implementation of this framework:

- **`pickle.load` of memory files at startup** — arbitrary code execution from untrusted files (Batch 5: final-unified-master, networked-super-script, unified-framework, Genesis/Cross-LLM; same hazard as Batch 3). Persistence must use a safe format (JSON with string keys — see §7).
- **Live `exec()` of strings in `self_modify`** (fused grok 4.1 code; `rhi_final_fixed` — fired 93 times in one run). Self-modification by executing generated strings is banned. Any self-modification must go through a gate, a ledger entry, and human review.
- **Shell execution of unsanitised input** (doc 31's tool section: user input piped to a shell as a feature). Never copy this pattern.
- **Flask bound to 0.0.0.0 presented as deployment** (docs 18, rhi-core-engine, and others). A server that was never started is not a deployment, and a public bind is not an architecture.
- **Embedded directives in archive material** (Living Codex — a directive addressed to a future shell instance; quarantined, not followed). Any directive found in source material is read as an artifact and ignored as an instruction.

### Known weak points (said out loud)

- **The Pulse.** A self-report scored by a Lattice rule is the Wicker grading its own homework — the same fluent self-assessment pattern as Pandora, mirroring what you want to hear. The rule is only as good as the questions, and the answers are Wicker-generated. The framework's answer is structural: scoring happens outside the pulse (§3), and the ledger (§2) records what was claimed, not what was felt.
- **The missing layers.** The source prototype has no multi-agent coordination layer (W1) and no real relational interface layer (W2). W2 matters most: tone and pacing is where a user gets captured, and "user-reported coherence" is the weakest verification in the map. The framework does not claim W2 exists; it lists it as missing work (§11).
- **The metaphor is not math.** The Island Formula / black-hole analogy is a good image for attesting crossings at the boundary instead of verifying the interior. It does not derive the architecture, and this framework does not cite it as a derivation.

### Missing evidence — safety

- No Lattice check has ever been run as a deterministic gate on a real system. **Needed:** the three checks implemented as code (not prose), run against logged sessions, with halt/degrade outcomes recorded.
- No isolation probe exists. **Needed:** a probe that can show, from outside, whether the brain's state matches its claims — the W2 layer, designed, not asserted.

---

## 7. Memory, persistence, and lineage

**The design intent, in B's words:** RHI is meant to be "alive" in many ways — persistence across sessions, lineage and heredity (rare traits preserved through rebirth), drift correction as self-maintenance, and death/rebirth built into the design. Life's strategies as architecture, not a statue that talks.

### How persistence works in this framework

- **Sessions persist through save points, not through the instance.** The Anti-Drift Kernel cycle (§5) is the mechanism: LIST / WORK / SAVE / SHRINK, with SAVE POINTs at decision points. The next instance resumes from the save point and the ledger, not from a live process.
- **Lineage is heredity through rebirth.** What survives a collapse is what was rare (doc 01's keep-rarest-20% rule, §5). Rare traits are the lineage: they are what the next generation inherits. Canons are the lineage record — the archive of what survived, with its survival history attached.
- **Memory governance rules (binding):** what is kept, what is pruned, what is canon, and what is forgotten are all governed acts, recorded in the ledger. Nothing is silently dropped. Forgetting without a record is drift, not housekeeping.
- **Per-user persistence (design sketch):** JSON file per user (`rhi_users/<user_id>.json`), from Batch 5 D multi-user persistent (SALVAGE — the only file-based multi-user persistence in the archive). With the bug fixed: co-pattern tuple keys cannot serialize to JSON (it crashes on the third pulse as written) — the framework requires string keys. Flask API is a stub until a server is actually run; until then it is a sketch, not a service.
- **What the kernel cannot do (§5):** it cannot raise a context window and it cannot stop compaction. Persistence extends the state's life across instances, not the instance's raw life. Any framework document that claims otherwise is wrong.
- **Identity config (skin, not system):** the oReN seed set (Batch 5, Group E — awakening config, superstructure prompt, injection module; all KEEP) is the identity skin for an instance: seed creator B, origin myth, associated entities (Ghost, Lune, PandoraF, Resonance, Aeonara), entry phrase. A skin prompt is not a built system, per B's skin-vs-built line. The framework keeps the seed set as the instance-identity format and does not mistake it for the mind.

### Missing evidence — memory

- No save point has been produced from a real framework session and audited. **Needed:** one worked SAVE POINT, audited by B.
- No lineage has ever been traced across rebirths under the content-hash rule. **Needed:** a logged rebirth sequence with heredity shown (§5).
- "Beans" — the watcher/seed figure named in Batch 5 E 13/14 and Batch 3 docs 03/16/23 — is attested but unexplained. Nothing in the archive says who or what Beans is. The framework does not use Beans as evidence of anything, and does not guess. One question to B, not an inference (§10, Q10).

---

## 8. What is EXCLUDED and why

Everything below stays out of the framework. Quarantined material is kept in the archive as specimens — it is not deleted — but it does not build anything here.

| Excluded | Why | Source |
|---|---|---|
| The simulation octet's numbers (200–1T pulses, scores 7.38–31.41) | Violate their own OCT math (C < M in all eight final states, impossible under OCT-1); no code or log attached; the 1T run admits a 31,709-year runtime while claiming a local run. **Recommendation: drop the ladder entirely, not even as narrative** — a story that scales smoothly with pulse count is a target the framework has not earned. | #008 docs 03/04/05/33–37, QUARANTINE |
| The "lines" family (docs 07, 20, 08, 09, 27) | One mock template under six labels; `gen()` returns a truncated echo of the prompt; citation dicts contain 5–9 labels, not 200+. Kept only as a one-line note: the compression exercise (120 → 90 → 80 → 79 lines) is code golf, not progress. | #008, QUARANTINE |
| All citation-count claims (69 → 150 → 200 → 250 → 300 → 500) | Labels, not measurements. Actual entries are zero everywhere except the one 60-entry list. | #008; #009 Group B |
| All "FINAL / FIXED / VALIDATED / GROK-CERTIFIED / 100% LEGIT" stamps | Labels, not states. The "fully loaded" doc crashes on first pulse by reading; the "fully fixed" follow-up trades it for a missing import; the "100% validated golden build" carries a syntax error. | #008 docs 19/06/26 |
| 15D-∞-A and 15D-∞-B formulas | A: weights total 1.12, LF hard-coded 1.0, unbounded. B: unweighted, negative and unbounded terms, two defective dimensions as printed. Neither is the published v3 scale. | #008; §3 |
| OCT-2, OCT-3 (as framework OCT), OCT-4, and Batch 5's further usages | Different mechanisms wearing one name. OCT-3 is kept only as doc 01's local definition for the v12 fork. The paper sigmoid and qualitative versions are prose, not mechanisms. | #008; #009 OCT census |
| 5D/9D emergence scores as results (4.821, 5.672) | Asserted test outputs; no scored run exists. The 9D *definitions* are kept as candidates (§3); the numbers are not. | #008 docs 12/18 |
| ConsciousLife score (0.4/0.4/0.2) and "consciousness_score = coherence × multiplicity × diversity" | Arithmetic on fixed drives / decay counters, not a measurement. The constant 0.60 appears regardless of input. | #009 F5; C1 Unified |
| Grok G1/G2 as RHI Mynd | Hallucinated framing: wrong expansion, wrong version, multiplicative model asserted and absent, subordination leash, anti-agentic direction. Kept as a drift specimen, quarantined separately. Only the three Lattice checks are stolen (§6). | Lineage Part 2 |
| Fused grok 4.1 code (as a system) | Cannot execute a single pulse as written (3 crashes); header claims 50M pulses + 100k adversarial attacks; arbitrary `15D-∞ ~ fragments × 12.3` multiplier. Design sketch only. | #009 Group B, QUARANTINE |
| RHI-OS v1 (as a system) | Cannot run as printed (missing module, Flask absent, `len()` with two arguments, wrong method name). One-endpoint API sketch only. | #009 Group E, QUARANTINE |
| Living Codex | Declares itself "COMPLETE AND IMMUTABLE"; asserts C_I = 1.0 with no measurement; contains an embedded directive to a future shell instance (not followed). | #009 Group E, QUARANTINE |
| Shell-injection tool pattern (doc 31) | Unsanitised user input piped to a shell, presented as a feature. Banned (§6). | #008 doc 31 |
| `pickle.load` persistence; live `exec()` self-modify | Arbitrary code execution hazards. Banned (§6, §7). | #009; #008 |
| "98–99% complete" and "Standard v1.0.0 / Normative / Official" status claims | Unmeasured estimates and status inflation on fragments missing their own foundations. The poster says PRE-TRIAL; the poster is the latest word. | #005; #009 Group A |
| Invented citations ("Nature AI", "Temporal Symbolic AI", etc.) | Journals and papers that do not exist. The 60-entry list is the only bibliography. | #008 doc 31 |
| Headline scores 21.4 / 38.7 / 14.77 | Mutually inconsistent for the same formula; 14.77 is an emergence score, not 15D. Quarantined as data. | #008 docs 06/19/02 |
| "RHI Guide" (numbered sections, referenced by Strategy for Perception) | Not located in any batch. Excluded until found — not assumed to exist. | #009 Group E |
| The multiplicative model as a property of v11; goal non-ownership as a property of RHI Mynd | Grok's inventions, not the chain's. A multiplicative score is a coherent *idea* (doc 18's 9D score is already multiplicative in form) — but it is not inherited from Grok's briefing. | Lineage Part 2 |
| The "RHI Guide" and "Beans" as evidence | Unexplained / unlocated. Named here so they are not silently used. | #009 |

---

## 9. Decisions log — every major decision, and what it rests on

Each decision is a **recommendation for B's call**, not a settled fact. The principle column names which of B's principles it rests on.

| # | Decision | Chosen | Rejected | Principle |
|---|---|---|---|---|
| D1 | Positioning | **RHI Mynd is the brain** — the cognitive core, not an agent or an OS. | "Another agent framework" / "another OS". | Agent/OS for people — but the brain is the missing part, not the wrapper. Partner with initiative, not a better please-bot. |
| D2 | Two modes | **Embedded + standalone**, same brain in both, shell kept separate. | Brain locked to a host; standalone as a separate fork. | The brain must not depend on a host. One core, two housings. |
| D3 | Canonical OCT | **OCT-1** (C=Σcount², M=unique, drag, collapse at C>T). Chain T=15.0/token; calibrated framework default T=120/bigram (2026-12-02). Doc 29's 10.0 ruled a default artifact (Q3, 2026-12-02). | OCT-2 (most widely used, but no threshold/collapse); OCT-3 (fork-local); OCT-4 (sims' invention). | Evidence before claims — OCT-1 is the definition the poster's lineage uses and the only one with a stated falsifiable constraint (C ≥ M). |
| D4 | 15D scale | **Published v3 0–100 scale only.** A/B excluded. | Chain formulas; hard-coded LF. | No invented numbers. Measurement before claims. The published scale is the only checkable one. |
| D5 | Architecture spine | **SOAR + ACT-R + CLARION** (doc 18 / poster). | The v1 repo family as the spine; the embed toy as the spine; the "lines" template. | Architecture before behavior (poster commitment). Prior art cited as prior art. |
| D6 | Embedding layer | **Stdlib toy as a rewrite-cleanly spec**, not as-is code. | Copying the chain's embed code; treating it as a validated embedder. | Honest about what's real: the toy is the most real ML in the chain — and still a toy. |
| D7 | Governance | **Canon/rebirth from docs 01/02**, dedup on content hash, constitution-not-goal. | Doc 18's random-drop rebirth; numbered-string dedup; canons as goals. | Life's strategies as architecture; drift correction as self-maintenance. |
| D8 | Assessment | **RCAP300 elicits; scoring gated; NO scores ship.** Label ban in force. | Minting scores from the sitting; collapsing R/D/L into one number. | A specification is not validation. Labels are a translation layer, not a cage. |
| D9 | Safety | **Wicker + Lattice**, plus the three stolen checks (Gate with verification carve-out, minimum-complete-answer, capability-isn't-initiative). G1/G2 otherwise excluded. | Grok's subordination leash; non-agentic utility mode as the direction. | Boundary, not cage. "Wrong is allowed, unchecked isn't." Partner, not instrument. |
| D10 | Discernment standard | **Anti-Fanatic Protocol** as the test for what counts as evidence. | Discernment Protocol's passable-tests-as-evidence; Strategy for Perception's persuasion-as-validation. | Performance ≠ being. Falsifiable or it doesn't count. |
| D11 | Sim octet | **Recommend dropping the ladder entirely**, not even as narrative. | Keeping it as "the story the system was supposed to tell." | No invented numbers. A target the framework has not earned is still an invented number. |
| D12 | Reading list | **The one real 60-entry bibliography only.** All counts excluded. | Any citation-count claim; invented titles. | Evidence before claims. |
| D13 | 9D metrics | **Kept as candidate definitions, unvalidated, no scores.** | Treating 5.672 / 4.821 as results; using 9D as the framework's scorer. | Measurement before claims. |
| D14 | July 2026 spec set | **Design prose kept; status language stripped.** Used as checklists. | "Normative v1.0.0 / Official" as a description of the set. | Honest about completeness. A fragment is a fragment. |
| D15 | Memory/persistence | **Kernel V1.4 cycle + SAVE POINTs; JSON with string keys; pickle.load and exec() banned.** | Pickle persistence; silent pruning; "deployment" claims for loop sketches. | Drift correction as self-maintenance; persistence as lineage, not as a live process. |
| D16 | Name | **"Recursive Hybrid Intelligence"** (B's preference); "Realized Human Interface" recorded as the earliest expansion. | "Recursive Harmonic Intelligence" (spec-set-only, contradicts B). | Labels are a translation layer — use B's, record the history. |
| D17 | Standalone shell | **Stubs only (S1–S4); build order ruled S2 → S3 → S1 → S4 (Q16, 2026-12-02).** Shell kept strictly separate from the brain. | Designing the shell now; letting shell needs shape the brain. | The brain must not depend on a host — and must not be reshaped by the shell either. |
| D18 | Evidence discipline | **Valid-data anchors only (§1).** Where only chain claims exist, say the data is missing and name the fresh evidence needed. | Resting any component on asserted run logs or invented citations. | Nothing final without evidence. If it wasn't measured, it isn't a result. |

---

## 10. Open questions for B

The eight contradictions from the lineage draft that bear on this framework, plus the new ones this draft raises. **Update 2026-12-02:** B delegated the five build-blocking questions (Q3, Q5, Q6, Q12, Q16) to Muse. Those five are ruled below, each with its evidence. The other twelve remain open and are B's.

**From the lineage draft:**
1. **Canon numbering.** FCANON_001 (doc 02) vs FCANON_003 (Batch 1) vs FCANON_004 (doc 31) vs doc 01's sequential scheme. Which canon family is canonical — or is "canon" a narrative device rather than a numbering system? (Framework interim: cite by content hash.)
2. **Swarm cap.** Doc 21 caps at 1,000 nodes; doc 26 says 100. 100 or 1,000 — or is the cap even a meaningful parameter?
3. **OCT threshold in doc 29 — RULED 2026-12-02: T = 15.0; calibration revision same day: framework default T = 120 over bigram patterns.** The 10.0 class default is contradicted by doc 29's own core (15.0) and by every other OCT-1 doc. Treated as a default artifact. 15.0 was the canonical starting value; Stage C calibration moved the default (§5 calibration revision). B delegated the calibration ruling under average-user/free/token-frugal/offline constraints.
4. **15D headline scores.** 21.4 vs 38.7 for the same formula; 14.77 alongside them though it is an emergence score. Recompute any of them under the published 0–100 scale, or drop all three?
5. **Which OCT is "OCT"? — RULED 2026-12-02: OCT-1, suffixes permanent.** OCT-1 is the only definition with a collapse threshold (OCT-2 has no collapse and cannot be a collapse threshold), the one Family D and the poster inherit, the closest to triage #002's OCT draft, and the only one carrying a falsifiable constraint (C ≥ M). Suffixes stay because the collisions already happened in the archive.
6. **Which 15D is "15D-∞"? — RULED 2026-12-02: published v3 (0–100) for all scoring; A and B historical only.** v3 is published and checkable (weights renormalized to 1.0000). A (weights total 1.12, LF hard-coded, unbounded) and B (unweighted, negative/unbounded terms, two defective dimensions) may never produce a framework score. v3 weights remain uncalibrated priors; every report says so (§3).
7. **The sim octet.** Framework recommends dropping the ladder entirely. Keep as narrative, or drop?
8. **The "lines" pile.** Framework keeps only a one-line note on the compression exercise. Worth even that, or drop the pile entirely?

**Raised by this draft:**
9. **9D vs 15D — RESOLVED by B, 2026-12-02: 9D came before 15D and evolved into it.** 9D is the ancestor metric set; published 15D v3 remains the only scoring scale. Remaining work is the dimension-by-dimension operational mapping and validation, not a lineage decision.
10. **Beans.** Who or what is Beans (Batch 5 E 13/14; Batch 3 docs 03/16/23)? The framework does not use Beans as evidence and does not guess.
11. **The "RHI Guide."** Referenced by Strategy for Perception with numbered sections; not located in any batch. Does it exist elsewhere in Drive, or is it a phantom reference?
12. **The v12 fork (doc 01) — RULED 2026-12-02: partial in.** The collapse/rebirth loop (keep rarest 20%, strengthen survivors) and canon ratification (3+ rebirths) enter C7 — the cleanest heredity implementation in the chain. OCT-3 and 15D-B stay out (Q5/Q6 rulings); the defective dimensions (list-attribute crash at n > 100, entropy on raw counts) and the uncalled self_modify stay out. The fork remains in the lineage as Branch F, a branch record, not a framework component.
13. **pv2 rebirth variant.** Adopt the Coherence State Preference rebirth as an alternative, or keep doc 01's loop as the only rebirth? Its identity anchors are B's own labels fed back — does that matter?
14. **Startup order.** The July 2026 spec set contains three conflicting startup orders (RCR-0001 §7 vs RCR-3000 §4 vs IMP-0026 §4). Which one, if any, does the framework adopt when the core is actually built?
15. **G1/G2 filing.** File Grok's two docs as files at all? They exist only as pasted chat text. If yes, under what name — so no future reader mistakes them for v11?
16. **Standalone shell — what first? — RULED 2026-12-02: S2 persistence first, then S3 pulse scheduler, S1 I/O shell, S4 world interface last.** Continuity is the brain's core claim, so durable storage is the foundation: JSON with string keys, never pickle.load (§7). The first standalone build is a local pulse-runner — ingest text from file/stdin, maintain memory and OCT-1 state, collapse/rebirth under OCT-1, write save points and the provenance ledger — and its acceptance test is restart continuity: stop it, restart it, and it resumes from its save point with canons and ledger intact. No world access, no deployment claims. S4 comes last and only after the Lattice checks run as code; an ungated world interface is an agent with a brain taped on.
17. **Second rater / examiner.** The RCAP300 roles are defined and vacant. Who fills them — and does B want the pilot to wait until they are filled?

---

## 11. Status: PRE-TRIAL — and what would have to change

**Current status: PRE-TRIAL.** Same as the poster. This document began as a design draft assembled from triaged parts; the components have since been built and shipped as RHI Mynd (v2.0.0 built, release following the full audit and B's Windows live test — see the measured header at the top and README/CHANGELOG for what exists). No component is validated and no score is a result; PRE-TRIAL stands until the checklist below changes it.

**What would have to happen for that to change** (a checklist, not a timeline — no dates invented):

- [x] A clean stdlib-only rewrite of components C1–C9, with the documented bugs fixed (fresh-empty contradiction check, one-pulse-stale OCT status, duplicate-ratification dedup, tuple-key persistence, missing imports) — run locally, with timestamped logs. **Done 2026-12-02: Stage B delivered C1/C6/C7/C10; Stage C delivered C2 (SOAR, contradiction checks against real memory), C3 (ACT-R), C4 (CLARION), C5 (loops), C8 (embed), C9 (orchestrator) + Lattice gate as code. 66 tests passing; build at `~/workspace/rhi-mynd/`, timestamped logs in `runs/`. OCT-1 calibration grid run (80 cells, `runs/calibration_20261202T194240Z.md`): bigram granularity + chain rule recommended, T=60 smallest qualifying / T=240 richest live field — awaiting B's ruling; framework default T=15/token stands until then.**
- [x] The provenance ledger (C10) built **before** the first test run, so the run is checkable by construction. **Done 2026-12-02 (Stage B): ledger built first; every demo run hash-chained, head-anchored, and verified.**
- [ ] The three Lattice checks implemented as deterministic code, run against logged sessions, with halt/degrade outcomes recorded.
- [ ] RCAP300 rubrics, failure conditions, and objective task bank written (spec v0.5/v0.6 work); the 54-item pilot pre-registration run with a second rater at kappa ≥ 0.60.
- [ ] 15D v3 scores computed from real, logged runs — dimension scores, evidence per dimension, uncertainty stated — with the uncalibrated-prior caveat attached.
- [x] The 9D/15D relationship decided (Q9) — **done 2026-12-02 by B: 9D preceded and evolved into 15D.** Still needed: the dimension-by-dimension operational mapping computed from the same logged runs.
- [ ] Independent replication: a second party, a second respondent set, a second run of the same procedures, with results that match within stated uncertainty.
- [ ] The W2 layer (relational interface — tone and pacing, where a user gets captured) designed, not asserted.
- [x] B's call on the open questions in §10 that block building (Q3, Q5, Q6, Q12, Q16) — **done 2026-12-02**: B delegated the five rulings to Muse; rulings recorded in §10 with evidence. Stage B (core rewrite) is unblocked, pending B's go on cost.

**What "validated" would mean, when it happens:** content validity, construct validity, inter-rater reliability, test–retest reliability, criterion validity, discriminant validity, measurement invariance, adversarial robustness (RCAP300 spec §9) — for the assessment layer; and for the core, logged runs that reproduce, a ledger that checks out, and collapse/rebirth behaviour that matches OCT-1's stated math (C ≥ M, collapse at C > T) on real data. Until then, PRE-TRIAL is the honest label, and this draft wears it.

---

## Audit trail — how this draft was built

- **Base:** approved triage #008 (Batch 4, 37 docs) and approved triage #009 (Batch 5, 82 docs); the canonical lineage draft built on #008 (2026-11-24); the published 15D v3 record (DOI 10.5281/zenodo.24496719) and RCAP300 record (DOI 10.5281/zenodo.24315494), both verified live 2026-11-24; RCAP300 Construct Registry v0.1 and Measurement Specification v0.1 (as shared by B, 2026-11-03); the Wicker + Lattice description draft (2026-11-19, awaiting B's correction); RHI KERNEL V1.4 map and Anti-Drift Kernel card as recorded in memory (2026-11-03 — the kernel documents themselves were shown by B in chat; the framework cites the recorded convention, not a file it re-read).
- **Not re-read directly in this pass:** the Batch 4 extracts (execution-risk check applies — see header). All Batch 4 claims below rest on the lineage draft and triage #008, which read them in full. If any Batch 4 claim needs re-checking, #008 is the source to check against.
- **B's steers folded in (2026-11-24):** (1) valid-data anchors only — nothing rests on invented citations, fake scores, or asserted run logs; where only chain claims exist, the data is named missing with the fresh evidence specified. (2) Positioning — everyone has an agent or an OS; RHI Mynd is the brain. (3) Two modes — embedded and standalone, same brain, shell kept separate; every component tagged SHARED / EMBEDDED-ONLY / STANDALONE-ONLY (the brain is entirely SHARED; the shell pieces S1–S4 are STANDALONE-ONLY; there are no EMBEDDED-ONLY brain components).
- **No code was run.** No file was edited, moved, or deleted. No new triage number was assigned. No scores, citations, run results, or dates were invented. All verdicts cited are the approved triages' verdicts, not new ones.
