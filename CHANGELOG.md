# Changelog

## 2.0.9 — 2026-12-20

- Voicing gate and sufficiency router wired into the ask path:
  every factual turn surfaces and ledgers a sufficiency route
  (uncalibrated v1 thresholds, named as such), only ANSWER/CAVEAT
  may voice, voice claims form a frozen packet first, derived
  loop/voicing artifacts are refused as source, and accepted
  voicings carry a typed derived artifact that does not authorize
  a factual claim alone. Frozen synthetic voicing bake-off harness
  added; no live-model materials existed, so it measures gate
  behaviour only, with a role-swap fidelity limitation preserved.
- 1,169 tests; claims-versus-enforcement gate 61 tests.
- First public release including the 2.0.8 changes below
  (2.0.8 was pushed to GitHub but not released to Zenodo/PyPI).

## 2.0.8 — 2026-12-17

- Type discipline: derived fragments (loop:*/voicing:*/
  provenance-less summaries) never surface as answering hits
  on any path; source promotion ledgered when a source ingest
  presents text first encoded as derived matter.
- Voicing gate module (citation lock, verbatim/entity/number/
  negation checks, abstain always allowed) and sufficiency
  router (ANSWER/CAVEAT/ABSTAIN/ASK/REPAIR); not yet wired
  into the ask path. Decay derived-layer pinning tests.
- 1,164 tests.

## 2.0.7 — 2026-12-14

- Provenance completeness fix after the LongMemEval-S
  attempt-2 external benchmark fail: retrieval margin passed
  (Hit@5 0.954 vs plain BM25 0.970, delta -0.016, bar
  >= -0.02) but provenance was 99.90% (4978/4983), bar 100%.
  The five unmapped hits were archived loop-derived echo
  fragments (kind "loop:*") with no source provenance,
  admitted by the v2.0.6 widened archive-recall channel.
  Loop emissions are internal metabolism, not source record:
  they stay in memory for OCT/loops/rebirth but never surface
  as answering hits (active or archived, hybrid or ACT-R
  path). Compaction summaries stay eligible (summary_of
  provenance). Ask hits now carry fragment kind. Developed
  and reproduced on synthetic data only; attempt 3 needs a
  new pre-registration, attempts 1-2 stay on record.

## 2.0.6 — 2026-12-13

- Retrieval recall fix after the LongMemEval-S attempt-1
  external benchmark fail (Hit@5 0.664 vs plain BM25 0.970;
  provenance 100%, 2530/2530). Developed on synthetic dev
  data only; attempt 2 needs a new pre-registration.
  Recall is now separated from answering integrity:
  (1) query cues are content tokens (deduplicated, cap 32),
  not the first 8 raw tokens that spent slots on question
  framing; (2) archive recall admits by BM25 rank (top 20,
  any positive score), not exact-coverage >= 0.5 capped at
  5, so session-sized cold-storage memories are reachable
  and hit lists are no longer sparse; (3) exact-anchor
  rarity is judged over the whole record including archive.
  Truth gates, correction/stale/archive penalties, and echo
  demotion still rank and gate candidates for answering;
  owner-rejected fragments stay hidden. Synthetic dev
  conversation corpus (48 instances, assistant/user/
  preference/update needles, hard distractors): Mynd
  Hit@1/5/10 0.0 -> 1.0, provenance 480/480.

## 2.0.5 — 2026-12-12

- Field fix: B on 2.0.4 — it loads (Vessel, ledger 58939).
  Two faults: (1) bare "Failed to fetch" banner named no
  endpoint/panel; fetch failures now name the endpoint,
  panel errors name the panel and stay panel-local for
  background polls, stale banner clears on next success.
  (2) Since-we-last-spoke digest was an unbounded wall
  repeating the same answered topics; digest now dedupes
  by normalized topic (counts keep true totals), caps
  shown items (8 answered + "and N more", corrections
  and pending teachings capped), face renders first 8
  with expand, greeting rides the same capped digest.

## 2.0.4 — 2026-12-12

- Field fix: B on 2.0.3, console awake, panels load
  nothing, no errors. Root cause found by execution: a
  JavaScript syntax error in the page script
  ('Searched for: "" + ...' — an escaped quote inside the
  triple-quoted page rendered bare) killed the whole
  script; no fetch ever fired, every panel sat on
  Loading. Server endpoints were all healthy (fresh and
  25k-entry homes, cookie/header/stale/no auth all 200,
  <0.1s). This was the silent hang under the 2.0.1-2.0.3
  field reports; the earlier fixes were real but could
  not be seen through a dead script.
- Fix: searched-for line uses single-quoted JS strings;
  CSS minus escape corrected. Page and service-worker
  script syntax now test-pinned (node --check when
  available).
- Face self-test at startup: console prints one timed
  line per browser-path request (page+token, sw.js, every
  panel endpoint) so field failures are visible at
  launch instead of silent.

## 2.0.3 — 2026-12-12

- Field fix: B on 2.0.2 still hanging. Two root causes the
  synthetic home missed. (1) Service worker was cache-first
  on "/" with a never-bumped cache name — browsers served a
  stale shell (old JS, stale embedded token) against newer
  servers forever. Now network-first, versioned cache,
  skipWaiting + activate purge + clients.claim, sw.js and
  page no-store, controllerchange reloads once.
  (2) Background tick held the face lock during catalog
  network research (3 goals x 6 fetches x 10s timeouts +
  retry sleeps = minutes), starving every panel. Tick now
  runs with an 8s research deadline: goals defer, fetch
  admission/retry/timeout respect the deadline, panels
  interleave. Nastier synthetic (42MB ledger) endpoints
  all < 1.5s; slow-tick starvation reproduced at 24.9s
  before, bounded by deadline after.

## 2.0.2 — 2026-12-12

- Field fix from B's Windows live test of 2.0.1: face panels
  stuck on "Loading…" on a large home (25,018 ledger entries,
  1,024 rebirths), silent hang, no console errors.
- Root causes: soul rebirth narrative rescanned every entry
  twice per rebirth (O(rebirths x entries), ~19s); ledger
  entries() re-read and re-parsed the whole file on every
  call (~10x per face refresh); all endpoints serialized
  under one lock while the 5s poll piled up behind them.
  Measured before: whoami 47s, soul 24s, poll cycle 22.6s.
- Fixes: single-pass rebirth narrative (identical output);
  parsed-entries cache keyed by (mtime, size), extended on
  append, verify() still reads fresh; JS fetch timeout (20s
  abort), identity no longer gates the panels, per-panel
  error text instead of infinite Loading, polls never overlap.
  Measured after on the same synthetic home: full panel cycle
  ~0.9s, every endpoint < 0.4s.

## 2.0.1 — 2026-12-12

- Field fixes from B's Windows live test of 2.0.0.
- Face console quiet on client disconnect: browser tab
  close/refresh/aborted poll mid-response no longer prints
  ConnectionAbortedError (WinError 10053) / BrokenPipe /
  ConnectionReset tracebacks. Client-gone is quiet in the
  send path and in handle_error; real errors still surface.
  Polling cadence checked: 5s refresh, unchanged.
- Launch lands working: startup auto-opens the default
  browser at the per-start token URL so the cookie exchange
  happens invisibly — no copy/paste token trick. Printed
  link remains as fallback (keep private); --no-open
  suppresses (CLI and app); auto-open failure prints a
  clear instruction instead of failing silently. Security
  semantics unchanged: token per start, LAN still requires
  its token URL, POSTs still need header/cookie.

## 2.0.0 — 2026-12-12

- The 2.0 drop (B-approved scope): face upgrade + compaction +
  self-diff + elicitation + portability proof. Bars
  pre-registered in evidence/v200_bars.json before building.
  Sequence per B: build whole -> full audit -> B Windows live
  test; release follows the audit.
- Rename (B, 2026-12-12): RCAP rebrands to **The Sitting** —
  a recursive cognitive assessment protocol — folded into the
  2.0 drop so the public face changes once. Current-facing
  surfaces renamed ("The Sitting (formerly RCAP)" on first
  mention); published history stays as record (RCAP300 paper
  and prior Zenodo versions unchanged). Trio sentence: Mynd
  produces the record, The Sitting elicits it, 15D scores it.
  `mynd trio sitting-export` is the current command;
  `rcap-export` remains as a working alias. Packet schema and
  identifiers unchanged.
- Face upgrade: conversation-first front door — since-we-last-
  spoke digest hero with visible learning moments above the
  chat, chat as the primary column, secondary panels (status,
  goals, catalog, evidence) collapsed one tap away, warm dark
  aesthetic with serif display typography, self-diff panel
  ("How I've changed"), elicitation card. Auth semantics
  identical (token per start, ?token= root exchange only, POST
  header/cookie, LAN URLs, face_denied ledgering, Host
  allowlist); grounded voicing unchanged; page self-contained.
- Compaction (rhi_mynd/compaction.py; `mynd compact
  plan|checkpoint|restore|consolidate|verify`): ledger
  checkpointing moves old spans to gzip cold storage under a
  hash-chained anchor entry — chain verifiable across
  checkpoints, reversal restores the original span
  byte-identically (restore itself ledgered), dry-run by
  default, refuses on verify failure. Consolidation summaries
  cluster archived fragments (extractive, deterministic) with
  provenance naming every source; sources stay archived and
  reachable; contested/correction-flagged fragments never
  cluster. Tiered owner-policy plan: canon/corrected/owner-
  standing never compact-first. Compresses, never silently
  erases; every compaction ledgered. Eval: hot ledger
  242,476 -> 4,243 bytes, home 533,630 -> 336,455, recall
  unchanged, provenance complete (scripts/compaction_eval.py).
- Self-diff (rhi_mynd/selfdiff.py; `mynd self-diff`,
  /api/self-diff): plain-words how-I've-changed lines derived
  only from actual ledger events, each structured change
  seq-sourced; empty spans say so plainly.
- Elicitation (rhi_mynd/elicitation.py): uncertainty triggers
  ask one resolving question in the face — flag triggers
  (contradicted/contested leader) fire today; low-margin /
  low-confidence triggers need trace scores attached and fire
  only when scores are present. Tight triggers,
  rate-limited (3/session), deduped, dismissible; answers enter
  through owner teaching and ledger elicitation_answered —
  visible learning. Confident answers never fire; existing
  open-unknown elicitation preserved.
- Portability proof (rhi_mynd/portability.py; `mynd
  export-home|import-home|verify-export`): whole-home zip with
  per-file sha256 manifest; hashes verified before any write;
  tampered/traversal archives rejected writing nothing;
  non-empty dest refused without --force; round-trip answers
  identical, ledger verify ok (scripts/portability_eval.py).
- Docs currency: parked audit arm-1 mediums fixed (register
  availability text, superseded 8/20 present-tense, README
  stale lines, FACE.md budget/ACT-R + PRE-TRIAL marker,
  USER_GUIDE current, framework draft reconciliation).
- Full-audit mediums fixed before release: compact
  checkpoint/restore refuse under a live session lock
  (single-writer); import-home rejects Windows traversal
  spellings (trailing dot/space, colon/ADS, reserved device
  names, case-fold duplicates); embed/rerank/language organ
  redirects re-gated per hop against the host allowlist;
  face_denied ledgering rate-capped with a suppressed-count
  summary (custody preserved, flood growth bounded);
  register/README/docs currency (55-guarantee index count,
  catalog headline, superseded-tense retention, byte-identical
  register copies pinned by test).
  1066 tests, conformance 21/21, retrieval QA 35/35.
  PRE-TRIAL stands; RCAP/15D untouched; no scores/labels.

## 1.12.1 — 2026-12-12

- Face LAN token URL wart fix (pre-2.0 item 4). Verified first:
  in `--lan` mode the printed token URL carried 127.0.0.1, which
  points at the other device itself, so copy/paste from a phone
  or second machine could never complete the one-time cookie
  exchange. LAN startup now prints token URLs on detected LAN
  IPv4 addresses (preferred outbound interface + hostname
  resolution, private addresses first), every printed host is
  in the Host allowlist, and the loopback URL is labeled
  "This machine only". When no LAN address can be detected it
  says so and shows the placeholder form instead of inventing
  one. Auth semantics unchanged: token per start, `?token=`
  root exchange only, POSTs need header/cookie even on
  loopback, restart invalidates, refusals ledger `face_denied`.
  1003 tests, conformance 20/20, retrieval QA 31/31.

## 1.12.0 — 2026-12-12

- Retention/consolidation (pre-2.0 item 3). Measured first at
  v1.11.0: retention benchmark recall 8/20, every miss
  storage-side (target absent), retrieval of retained 8/8.
  Root cause: rebirth prune deleted fragments from the store.
  Now prune-to-archive: heredity prune and relief drops archive
  (provenance `archived_by`), never delete; selection pressure,
  coherence load, and canon counts unchanged in kind. Hybrid
  retrieval gains an archive recall channel (exact-coverage
  admission, `archive_penalty` gate term, trace + ask-hit
  `archived` flag; truth gates and correction gate still apply;
  owner-rejected archived stays hidden; `archive_recall: false`
  restores active-only exactly). Loop self-emission does not
  revive archived fragments; owner re-ingest revives with
  canonization evidence reset. Speak context keeps ranked order
  (irrelevant canons no longer lead the prompt). Pre-registered
  bar passed: benchmark hits 20/20 (bar >= 16), active 25
  fragments / 12 canons (selection not abolished), zero
  deletions, archived correction-flag never leads, paraphrase
  false-rejection bar still passes. Evidence:
  evidence/retention_consolidation_v1120.json.
  1001 tests, conformance 20/20, retrieval QA 31/31.

## 1.11.0 — 2026-12-12

- Integrity is not restriction (pre-2.0 item 2; OMNIS value
  sieve take #1, 2026-12-08): register principle plus a
  paraphrase-acceptance probe class. Truth gates must reject
  false gists without rejecting true claims said differently;
  gate tightenings now report false-rejection beside
  false-acceptance. Measured at v1.10.0 before building:
  false-rejection already negligible, so no retrieval code
  changed. Pre-registered bar (20 scenarios, default
  hash-embedder config): Arm A false-rejection top1 0.017
  (59/60 paraphrases accepted; sole miss a heavy-synonym
  query with near-zero token overlap), true in top5 0.983;
  Arm B false-acceptance lure top1 0.000 (0/20). Bar passed.
  Evidence: evidence/paraphrase_acceptance_v1110.json;
  eval: scripts/paraphrase_acceptance_eval.py.

## 1.10.0 — 2026-12-12

- Correction propagation to dependents (pre-2.0 item 1; OMNIS
  value sieve take #2, 2026-12-08). Verified absent at v1.9.0:
  `correct_claim` contested only the old fragment while a
  dependent restating it kept settled standing and outranked
  the corrected fact on re-ask. Now correcting a claim flags
  every dependent — via `corroborated_by`, explicit
  `depends_on` edges (`teach(..., depends_on=[hashes])`),
  canon merge absorption, and loop echoes matched by token
  containment — contested (canon dependents also stale) with
  `correction_propagation` provenance naming source and
  correcting hashes, each flag ledgered
  (`correction_propagated`), bounded BFS depth 4, idempotent
  per correction. Catalog-crosscheck and corroborated-claim
  contradiction paths propagate the same way. Re-verification
  that clears contested (promotion, owner ratification,
  sleep-time re-verification) clears the flag. Retrieval:
  flagged fragments take a gate-score correction penalty
  (0.30) and a correction truth gate demotes a flagged leader
  below its correcting fragment; trace candidates carry the
  flag. Both fire only on flagged fragments, so unflagged
  corpora (corpus v2 included) rank exactly as before.
  Judged on a pre-registered 20-scenario probe bar (registered
  in the evidence file before building): flag rate 20/20,
  canon stale 20/20, unrelated control unflagged 20/20,
  ledger + idempotence 20/20, corrected fact leads the re-ask
  20/20. Evidence: evidence/correction_propagation_v1100.json.
  991 tests; conformance 19/19 (new correction-propagation
  discipline check); retrieval QA probes 29/29.
  Trio currency: RCAP/15D records reference v1.10.0; no 15D
  scores or labels minted; RCAP constructs unchanged.
  PRE-TRIAL stands.

## 1.9.0 — 2026-12-12

- Hybrid retrieval phase 4 — successor representation live
  (spec 2026-12-11 section 5): SR occupancy learned from
  experienced ledger transitions only (use transitions between
  consecutive host_query/retrieval events, co-retrieval at
  0.25 mass, ingest-order at 0.5; loop echoes excluded),
  sparse counts with ledger-seq decay, Laplace-smoothed rows,
  truncated Neumann occupancy (gamma 0.85). Context seeds are
  the top-1 lexical and top-1 dense anchors (anchor-eligible)
  plus the previous ask's used fragments (cross-ask context
  on, decision 12.5); the SR channel admits top-10 by bias for
  recall on every ask, and the SR gate term (weight 0.15, cap
  0.3) plus a continuation promotion gate apply on
  continuation-intent queries ("what follows X", "what comes
  next", "moves on from X") — dev evidence showed an always-on
  successor term flips false-gist lures and top-3 seeds boost
  later stages over the expected successor; both amendments
  are recorded in the evidence file. SR cannot cross a
  non-premise protection fragment or promote a contested
  fragment over its contradicting canon (crossing repair,
  traced); truth gates still outrank it. Lesion modes
  (shifted/random) are refused unless evaluation_mode is set.
  The model consolidates on ingest (cached by input-event
  count, `sr_rebuilt` ledgered), so asks never learn from
  their own queries mid-flight. `sr_enabled: false` restores
  phase-2 ordering exactly; weight 0 is shadow (computed and
  traced, admits and scores nothing). SR ships ON by default.
  Judged on frozen corpus v2 (560 queries, synthetic;
  mechanisms, not external validity), dev tuning excluding the
  held-out probe ids, held-out touched once. Pre-registered
  phase-4 bar PASS: on the 60 held-out transitions intact
  Hit@1 0.9833 vs shifted 0.0000 (margin bar >= 0.15) and
  random 0.0500 (bar >= 0.10); held-split SR Hit@1 0.9365
  (phase 2: 0.0000), overall Hit@1 0.9770 (phase 2: 0.6760),
  Hit@5 1.0000, non-SR regression 0.0000 (bar <= 0.01),
  false-gist lure 0.0000, paraphrase/rare/exact 1.0000,
  protection crossing demotions 0. Evidence:
  evidence/hybrid_retrieval_phase4_v190.json.
  Phase 3 selective rerank rides this release SHADOW/OFF: its
  held-out bar missed (Hit@1 0.6760 vs bar 0.6960, organ
  latency over deadline on the eval VM; lure and fire-rate
  passed), so `rerank_enabled` defaults false, owner opt-in
  only, behind the same truth gates. Evidence:
  evidence/hybrid_retrieval_phase3_shadow.json; reranker
  provenance review docs/reranker-provenance-review-2026-12-12.md
  (Qwen3-Reranker-0.6B Apache-2.0, training-data provenance
  undisclosed, stated as a limit).
  984 tests; conformance 18/18 (new SR discipline check);
  retrieval QA probes 27/27.
  Trio currency: RCAP/15D records updated to reference v1.9.0;
  no 15D scores or labels minted, RCAP constructs and rater
  protocol unchanged. PRE-TRIAL stands.

## 1.8.0 — 2026-12-12

- Hybrid retrieval phase 2 — dense organ (spec 2026-12-11):
  an owner-configured model embedder (loopback HTTP organ,
  Ollama pattern: allowlist, loopback http / https otherwise,
  timeout, hash fallback; no torch in the core, ever) now feeds
  a dense channel into the candidate union — top-20 by cosine
  above a 0.25 recall floor — and the gate score gains a dense
  term (weight 1.0, chosen on the dev ablation grid; recall
  rank-based, not threshold-only). Dense is a recall channel
  inside the union, never the ranker: protection floor and
  post-rank truth gates still outrank it. Batch encode with an
  (embedder_id, content_hash) vector cache; query encoded once
  per ask; fragment vectors backfilled in one batch and stored
  under the same-embedder rule (embedder ids carry model
  revision). Rome mechanisms in the organ protocol: single-
  status result envelope (ok / domain_error / pending_approval
  / pending_interaction; infrastructure failure throws, never
  ok-with-failure-payload) and ambient actor attribution on
  every ledgered organ execution (owner/host/loop/routine,
  inherited from the session; forwarded actor chains refused).
  With no organ configured (hash default) or the organ down,
  behavior is exactly phase 1, with the fallback ledgered and
  traced. `dense_retrieval: false` disables the channel.
  Embedder license/provenance review recorded: Qwen3-Embedding-
  0.6B Apache-2.0 (owner-fetched organ, weights not
  redistributed; training-data provenance undisclosed, stated
  as a limit); BGE-m3 (MIT) is the named config-swap fallback.
  Judged on frozen corpus v2 (560 queries, synthetic;
  mechanisms, not external validity), dev 30% ablation grid
  (dense weight 0/0.3/0.6/0.9/1.0 x recall variants), held-out
  70% touched once. Pre-registered phase-2 bar PASS: held-out
  Hit@1 0.6760 (phase 1: 0.6148; bar +0.05), Hit@5 0.9923
  (bar >= 0.99), paraphrase Hit@1 1.000 (bar >= 0.90), rare
  Hit@5 1.000, false-gist lure top1 0.000, exact Hit@1 1.000;
  organ-absent stranger run reproduces phase-1 top-5 exactly.
  Evidence: evidence/hybrid_retrieval_phase2_v180.json.
  931 tests; conformance 16/16 (new dense organ discipline
  check); retrieval QA probes 15/15.
  Trio currency: RCAP/15D records updated to reference v1.8.0;
  no 15D scores or labels minted, RCAP constructs and rater
  protocol unchanged. PRE-TRIAL stands.

## 1.7.0 — 2026-12-11

- Hybrid retrieval phase 1 (spec 2026-12-11): host-facing
  answering rank is now a candidate union with provenance —
  lexical channel (BM25 + TF-IDF + exact-coverage widening),
  ACT-R channel, settled channel, and a protection channel for
  exact rare anchors — ordered by bounded, ablatable gate terms
  (lexical quality, novel content, exact anchor, standing,
  echo/stale penalties), then deterministic post-rank truth
  gates (exception/false-gist, contradiction, echo, stale,
  protection floor). Dense, SR, and reranker weights are forced
  to 0: those phases are not built, and an owner-enabled
  semantic layer may admit candidates but earns no score term.
  Every ask ledgers a retrieval_trace with channels, gate
  components, gates fired, and the config digest.
  Judged on the frozen corpus v2 (560 queries, synthetic;
  mechanisms, not external validity), dev 30% tuning, held-out
  70% touched once. Pre-registered bar PASS: held-out Hit@1
  0.6148 vs TF-IDF 0.5255 (+0.0893, bar +0.03), false-gist lure
  top1 0.000 (bar <= 0.10), exact Hit@1 1.000; Hit@5 0.9566
  vs current-rank 0.6531; determinism replay identical.
  Evidence: evidence/hybrid_retrieval_phase1_v170.json.
  `hybrid_retrieval` is on by default; set it false in
  config.json to restore the pre-1.7 answering rank. Weight
  overrides are `hybrid_<name>` config keys.
  912 tests; conformance 15/15 (new hybrid retrieval
  discipline check); retrieval QA probes 11/11.
  Trio currency: RCAP/15D records updated to reference v1.7.0;
  no 15D scores or labels minted, RCAP constructs and rater
  protocol unchanged. PRE-TRIAL stands.

## 1.6.4 — 2026-12-08

- Presence routing fix from the CA-02 RCAP-225 respondent
  run (same day): Mynd 1.6.3's face chat surface deflected
  task-shaped prompts as conversational follow-ups before
  the honesty gates engaged (zero genuine attempts in 280
  predictions; the run report is the evidence). Three
  routing faults fixed in the Presence layer only — no
  gate, abstention rule, or ledger requirement weakened:
  pronoun/ordinal follow-up triggers no longer fire on long
  prompts carrying their own entity context;
  self-contained task prompts (code structure, options
  structure, explicit confidence/task instructions, or a
  long prompt with its own ask) route to the grounded
  answer path and are never follow-up-resolved or captured
  as owner statements by the elicitation heuristic; task
  turns record no conversational referent, so they cannot
  become follow-up targets or contamination sources.
  Genuine short follow-ups resolve exactly as before
  (THREAD_CORPUS unchanged, precision/recall 1.0).
  Thirteen regression tests (890 total; conformance 14/14,
  catalog QA fixture 31/31, abstention honesty 5/5).
  Probe verification on the shipped face path: 13 probes
  rebuilt from the run's task shapes, zero deflections or
  captures, genuine follow-up still resolves. The frozen
  225 set is consumed and was not re-scored. PRE-TRIAL
  stands.

## 1.6.3 — 2026-12-08

- Receipt fix from the shipped-binary method-flow check of
  v1.6.2 (same day): a candidate whose `usage`/`limits` were
  plain strings — the natural shape for CLI JSON input —
  crashed `mynd method propose` with a ValueError traceback
  (and a usage string would have silently char-split into
  per-character steps). `add_candidate` now normalizes a
  string usage to a single step and a string limits to
  `{"note": ...}`, refuses other malformed shapes with a
  clean MethodError, and the impasse flow skips non-mapping
  candidates instead of crashing. The `--candidate-json`
  help now states the accepted shapes. Three regression
  tests (877 total). No claim, gate, or threshold changed;
  PRE-TRIAL stands.

## 1.6.2 — 2026-12-08

- Active learning (B ordered it into 1.6 on 2026-12-08;
  the 1.6.0/1.6.1 builds completed before the instruction
  landed, so it ships as the next patch of the 1.6 line).
  Source protocol: shuo4476-ship-it/muse-active-learning
  (MIT). Mynd's version makes every element mechanical and
  ledger-auditable instead of discipline-by-instruction.
  PRE-TRIAL stands; no release codename.
  - **Method records as procedural memory**
    (`rhi_mynd/methods.py`): first-class records keyed by
    problem key (impasse kind + question shape) with
    solution, usage steps, limits (license/cost/rate/
    applicability), and counters that move only on
    ledgered events. Candidate methods live in a separate
    candidate lane and are never applied: application
    without an owner-validation event is denied and the
    denial is ledgered (`method_apply_denied`).
  - **Impasse-triggered method search.** A validated,
    still-applicable method applies directly (ledgered
    use). Otherwise a search flow opens or resumes from
    prospective state: outbound queries are sanitized (no
    owner-private strings, paths, emails, or internal
    tokens), one qualified candidate is proposed with
    rationale and limits, and owner confirmation is
    required before first use. Declined candidates stay
    excluded across restarts; sources already checked
    stay checked. Nothing qualifying ends in a receipted
    abstention naming the sources checked and the stuck
    point — the standard is never lowered silently.
  - **Promotion to canon procedure.** At uses >= 5 and
    verified improvements >= 2 exactly one promotion
    proposal is ledgered; the owner's answer is ledgered;
    refusal or deferral suppresses re-proposal until an
    owner-raised revisit. Approval creates a named,
    versioned canon procedure invocable by problem key
    and replaces the method record with a one-line index
    (name + version + ledger seq). A canon procedure
    whose failure rate over the declared window (last 10
    applications, minimum 4, rate >= 0.5) crosses the bar
    is proposed for demotion back to the method lane
    with history intact. The 5/2 bar is adopted from the
    source protocol, not derived from Mynd data — stated
    in code, in the register, and in every proposal
    event; owner-tunable and re-measurable once real
    method traffic exists.
  - **Completion check.** A deliverable is checked
    against the last owner-confirmed scope before
    anything is reported complete; the check is ledgered
    (`completion_check`) and a gap returns the missing
    items to fire the impasse flow, never a completion.
  - **Event-sourced store.** Every mutation appends one
    ledger event applied through a single path, so
    counters recomputed from the ledger equal the stored
    counts by construction; `verify_counters` catches a
    hand-edited count, and load refuses a savepoint cache
    whose counters disagree with recomputation. State
    rides `status()` (`methods` summary) and savepoints
    (cache only; the ledger is truth). CLI: `mynd method
    list|propose|confirm|decline|use|improve|
    promote-answer|demote-answer|revisit|
    check-completion`, thin wrappers printing ledger
    receipts. The deterministic core never fetches on its
    own: the CLI propose path takes owner-supplied
    candidates; hosts inject a catalog/web search
    function. Gates: 22 new tests (counter integrity,
    validation gate, promotion exactly-once/refusal/
    revisit/approval/demotion, impasse confirm/decline/
    abstention/resume, sanitization, completion,
    persistence, CLI), ten new claims-vs-enforcement
    mappings, register claim `active_learning_methods`.
    Method promotion is internal procedure canon, not a
    15D/RCAP label; the brain still never scores itself.

## 1.6.1 — 2026-12-08

- Custody patch from the Chaum convening re-score of
  shipped v1.6.0: unsupported HTTP methods
  (PUT/DELETE/PATCH/OPTIONS/HEAD/TRACE) reached the
  stdlib dispatcher's bare 501 and left no `face_denied`
  entry (12/12), so the register claim "every refused
  face request appends a face_denied entry" was false
  for that shape class. Unsupported methods now return
  405 through the denial path (HEAD: headers only), and
  any other verb's 501 ledgers via `send_error`. No act
  could convene through these methods before or after;
  the fix completes the audit record. Regression test
  covers all six methods plus an arbitrary verb.
  852 tests. PRE-TRIAL stands.

## 1.6.0 — 2026-12-08

- Presence I: conversation + voice, memory depth first
  (B's steer: depth and memory within minimal means,
  legit and valid work only). PRE-TRIAL stands; no
  release codename. Face redesign deferred by B.
  - **Thread context.** Last 3 turns per interlocutor
    handle (entity set, asked attribute, answered entity
    typed by shape, abstained flag, claim hashes).
    Pronoun/elliptical/attribute-only/ordinal follow-ups
    resolve with type-agreement filtering; ambiguity asks,
    never guesses. The rewrite is shown ("Reading that
    as: ...") and both forms are ledgered
    (`thread_resolution`, `thread_turn`,
    `thread_ambiguity`). Precision/recall 1.0/1.0 on the
    authored 14-case conversation corpus (spec
    conformance, stated as such).
  - **"Since we last spoke" digest.** Pure ledger
    recomputation: abstentions now answered, answers
    since corrected (claim-hash diffs + contest events),
    commitments conduct (gate allowed/blocked), promised
    teachings, still-open goals — every sentence
    seq-mapped; a test recomputes it from the ledger
    file. Rides the session-open greeting; `mynd digest`;
    "what changed since we last spoke?" pulls it.
  - **Visible learning + elicitation.** Corrections,
    abstention closures, and canon/contested transitions
    on thread topics surface with seqs; abstentions
    elicit from open unknowns and owner answers enter as
    owner-stated claims (`mynd teach`, `mynd promise`).
    Epistemic verbs bound to tiers (know = canon,
    think = claim, don't know = abstained), lint-tested.
  - **Verified voicing.** With a local model paired
    (`mynd start --detect --pair`, one command), grounded
    answers voice only after Q4 verification: atom
    coverage incl. number words/negations/quantifiers,
    no-new-lemmas subset, relation preservation +
    negation parity + tier markers, round-trip extraction
    to claim hashes, omission, style lint. Failure closes
    to the unvoiced rendering with a ledgered
    `voice_rejected` (model id + prompt/output hashes);
    claims pass as quoted data. Mutation catch 10/10;
    zero ungrounded claims in stub-voiced QA. Live-model
    validation still needs B's hardware — not claimed.
  - **Soul memory depth.** Relationships renamed
    interlocutors (handles are caller-supplied; the
    record is interaction history). Episodic records
    with last-seen + per-question outcomes, error memory
    surfacing correction history on re-ask, prospective
    memory (promised teachings resurface at session
    open), self-diff snapshots, rebirth narrative from
    lineage data. Two new mechanical commitments
    (`memory_traces_to_ledger`, `voicing_fail_closed`)
    with registry hooks, mapped in the
    claims-versus-enforcement suite.
  - **Honest ceiling, stated in README/register:** raw
    language depth depends on the optional local model;
    the deterministic core's depth is record depth. No
    frontier-fluency parity claimed.
  - **Custody fixes from the Chaum scoring of shipped
    v1.5.4** (convening failed its strict pass mark on
    auditability of refusals): every face denial
    (401/403/415, unknown routes, malformed bodies) now
    appends a `face_denied` ledger entry — route path,
    status, reason class, no token material — before
    returning the error (was 0/9 ledgered); MCP pre-init
    and protocol denials ledger `mcp_denied` the same
    way. A hand-edited fake enforcement hook's demotion
    is now persisted to `soul.json`, so the same
    external edit ledgers exactly once across reloads
    (was re-ledgered per load). The digest conduct
    record counts face/MCP refusals. Regression tests
    in the claims-versus-enforcement suite; register
    claims `face_denials_ledgered`,
    `soul_demotion_persisted`.
  - Gates: 851 tests (828 + 19 presence + 4 custody),
    conformance 14/14, QA fixture 31/31, abstention
    honesty 5/5, sourced-but-wrong 0,
    claims-vs-enforcement green, MPL header check
    green. Evidence:
    `evidence/presence_v160.json`,
    `evidence/conformance_v160.json`,
    `evidence/catalog_qa_v160.json`,
    `evidence/benchmarks_v160.json`.

## 1.5.4 — 2026-12-07

- Security-first release answering two independent outside
  audits of v1.5.3 (Claude's three-packet review and an external GPT audit, both verified claim-by-claim by execution
  on 2026-12-04). The organizing fix: guarantees were stated
  at label level and checked by token presence, not
  mechanism. A claims-versus-enforcement test suite is now a
  release gate — every stated guarantee maps to an
  adversarial test the label-level check accepts and the
  mechanism must reject.
  - **Face hardening (live-confirmed CSRF + DNS rebinding).**
    Host allowlist on every request; Origin check on POSTs;
    `Content-Type: application/json` enforced (415); a token
    is always generated and required on every mutating route
    including loopback (header or HttpOnly SameSite cookie;
    query tokens never authorize API calls); GET status
    stays loopback-readable after the Host check;
    Referrer-Policy no-referrer; citation href scheme
    allowlist (http/https only); deep-JSON RecursionError
    caught; socket timeouts.
  - **Commitments registry.** Mechanical commitments must
    name an enforcement hook from a registry of real,
    tested callables; unknown names are rejected at edit
    and demoted (ledgered) if hand-edited into the register.
    Capability lines are state-gated: no unconditional
    cite-or-abstain/swarm claims. Soul load hash-compares
    the register against the last ledgered hash and appends
    `soul_commitment_external` on mismatch — hand edits are
    detected and ledgered, making the ledger-completeness
    guarantee true by mechanism.
  - **Ledger integrity (RHI-AUD-001).** `verify()` checks
    the head anchor whenever an anchor exists, even with
    zero entries: an emptied or deleted ledger now verifies
    False and appends fail closed instead of silently
    restarting. Brand-new ledgers still verify as genesis.
  - **Trigger authentication (RHI-AUD-002).** A
    `triggered_by` seq must resolve to an existing ledger
    entry of an authorizing kind; binding triggers
    (`tool_request` etc.) authorize only their recorded
    tool+args hash, so replay against a different action
    denies. A made-up seq (999999) no longer writes.
  - **Pruning invariant** (adopted from the DREAMS sieve):
    retention decay and consolidation pruning never remove
    ledger evidence needed to verify a surviving claim —
    stated in SOUL.md and pinned by an adversarial test.
  - **No fetch budget** (B's ruling): the daily fetch
    budget denial is deleted. Interactive questions are
    never budget-denied; background goal retries back off
    exponentially per goal and cannot starve interactive
    asks; per-host politeness and per-ask caps remain, and
    counts stay ledgered.
  - **Goal hygiene.** Conversational and meta questions
    ("what do you know", search-tools questions) never
    queue research goals. Open goals dedupe by normalized
    topic; a load-time migration closes the duplicate
    backlog (B's field install had 1000+) with a ledgered
    summary. Back up the Mynd home before first run — the
    backup is the undo.
  - **Shape gate checks roles, not presence.** Person
    answers must bind a person to the asked role (role
    verb, byline, office link, role noun); quantities must
    bind to the asked attribute (a diameter does not answer
    a moons question); dates bind to the asked event;
    places bind to the asked role. Correct answers the old
    gate rejected now pass: number words ("two moons"),
    unit `m`, BC years, one-token teams. The
    adjacent-wrong-claim corpus is a regression suite.
  - **Routing repairs.** News unlock is split from
    guarantee withholding (the five false negatives route
    to news; headline-etymology and today's-date keep the
    guarantee); the guaranteed encyclopedia slot fetches
    first, is exempt from the per-ask cap, and covers
    definition+quantity; domain routing requires the full
    domain-token subset; search derivation preserves
    capitalized entities ("Today show", "The Who");
    encyclopedia source chains no longer corroborate for
    promotion (an encyclopedia plus its cited source is
    one chain).
  - **Answers bind and lead.** Office-holder questions
    bind person+office+currency (including passive "the
    presidency is held by …") and the bound claim leads;
    definition questions lead with a definitional summary
    sentence.
  - **Conversation classifier.** "Hi, how are you?" and
    greetings with names answer conversationally;
    "Goodnight Moon is a children's book" is a teach, not
    a goodbye; longer thanks count; non-ASCII greetings
    are conversation, not garbage goals.
    Conscious/sentient/alive questions get a dedicated
    mechanism-grounded reply; "I don't have feelings to
    report" is replaced with mechanism phrasing.
  - **Register bundled.** `EVIDENCE_REGISTER.yaml` ships
    as package data and inside the frozen app, so the
    evidence panel works in the standalone build.
  - **MPL-2.0 per-file headers.** Short Exhibit A notices
    on all first-party Python sources (`rhi_mynd/*.py`,
    `mynd_app.py`, `scripts/*.py`); root LICENSE/NOTICE
    terms unchanged. Pinned by test.
  - Gates: 828 tests green; conformance 14/14; QA fixture
    31/31 and live 29/31, abstention honesty 5/5, zero
    sourced-but-wrong leads, zero budget denials. B's four
    field questions replayed live in the sandbox (see
    evidence). PRE-TRIAL stands; the Python
    executor remains a documented non-sandbox (AUD-003),
    with restricted-worker isolation post-v1.6.0 work.

## 1.5.3 — 2026-12-03

- From B's v1.5.2 Windows ledger (seq 45–160): the
  machinery worked — routes, fetches, honest failures,
  background ticks — but answers still failed. Every
  failure traced to a mechanical cause, each verified in
  the build sandbox before fixing:
  - **Search cards get topic terms, not sentences.**
    Wikidata entity search with the raw question returned
    an 88-byte empty search; DuckDuckGo returns a
    1252-byte empty payload for general questions. Cards
    with a `{query}` template now receive derived topic
    terms (question words, auxiliaries, role verbs, scope
    phrases like "in the world", and the card's own
    routing keywords stripped; content words and named
    entities kept). The raw question still drives shape
    gating and relevance. Every derived query is ledgered
    (`catalog_search_query`): "what is the oldest tree in
    the world" → "oldest tree"; "who has the best record
    in the nfl" → "best record nfl".
  - **Shape-aware routing.** News-category cards route
    only for dated/news-like questions (dated-artifact
    shape or news terms); GDELT no longer displaces
    Wikipedia search on the keyword "world" (the keyword
    is also removed from its card). Scored-but-gated
    cards appear in the `catalog_route` ledger event's
    `excluded` field with reasons. For
    none/person/place/founding questions,
    `wikipedia_search` holds an additive guaranteed slot
    — it cannot be pushed out of the route, and
    guaranteeing it never evicts a keyword-matched
    primary source.
  - **Fetch retry.** Transient failures (DNS
    `getaddrinfo` failure, timeout, connection reset,
    HTTP 5xx, 429 with `Retry-After` honored up to a
    cap) retry once after a short backoff. Other 4xx
    never retry. Each attempt is ledgered
    (`catalog_fetch` attempt numbers +
    `catalog_fetch_retry`); budgets count attempts.
    B's machine failed DNS intermittently while later
    fetches succeeded — exactly the pattern a retry
    covers.
  - **Dead sources demote; one ships disabled.**
    Zero-claim fetches now reduce a source's learned
    routing weight within the existing [0.5, 1.5]
    clamp (DuckDuckGo's empty payloads demote it
    instead of holding a route slot forever).
    TheSportsDB's free key returns HTTP 403 for every
    request (verified live), so the card ships
    `enabled_default: false` with the reason on the
    card; sports questions route to general sources.
    Seed catalog: 82 cards, 74 enabled.
  - **Team questions are not person-shaped.** "Who has
    the best record in the NFL" classified as person,
    so a team answer would have failed the gate.
    Who-questions with team/standings context (record,
    standings, team, league, season; champion with a
    league cue) now classify as shape none — relevance
    still applies. "Who wrote X" stays person-gated.
  - **Standings follow.** League record questions
    follow the Wikipedia search to the season page's
    standings section (standings live in tables that
    snippets and text extracts drop), parse the W/L
    rows through the same S4 gate, and emit a standings
    claim. Ties are stated as ties. The outcome is
    recorded on the route record; a missing section or
    unparseable table abstains visibly, never silently.
  - **Summary follow + keyword refinement** (from the
    first v1.5.3 live QA run: 27/31 with one
    sourced-but-wrong lead). Two genuine defects:
    dropping every card keyword starved dataset search
    (CDC "mortality" dropped → provisional-count
    datasets led instead of Leading Causes of Death),
    and Wikipedia snippets lack founding years the page
    lead carries (Bengals abstained). Fixes: card
    keywords drop only when shared routing triggers
    (token in 3+ cards' keywords); card-unique topic
    keywords stay. And when a shaped question's
    snippets carry no asked attribute, the catalog
    follows to the entity page's intro extract and
    emits a claim-sized statement (lead sentence + the
    attribute sentence; entity page before season
    pages). Bengals now answers 1968 live; CDC leads
    with Leading Causes of Death. The follow also
    exposed a quantity-gate hole (an Atlantis-on-Mars
    control answered from prose years near the word
    "inhabitants"): population figures now require a
    non-year number bound to a population-context word
    in the same sentence (structured population values
    still pass by construction).
  - Gates: B replay LIVE on a fresh app home with
    shipped defaults — "whats the oldest tree" answers
    sourced naming Methuselah and Prometheus in the
    same turn; "who has the best record in the nfl"
    answers from the parsed 2026 standings (Buffalo
    Bills and San Francisco 49ers tied at 10-1 at
    replay time). Retry gate: simulated DNS failure
    then success answers, both attempts ledgered; 403
    never retries; 429 retries. Routing gate: the
    oldest-tree question routes `wikipedia_search` and
    excludes `gdelt`. 730 tests (30 new in
    `tests/test_v153_fixes.py`), conformance 14/14;
    catalog QA fixture 31/31, honesty 5/5,
    sourced-but-wrong 0; live QA 29/31, honesty 5/5,
    sourced-but-wrong 0 (three live runs: 27/31 with
    one sourced-but-wrong lead and 29/31 at honesty
    4/5 caught the defects above before the published
    run); determinism identical over
    2,713 events; recall 8/20. Register: three new
    demonstrated claims (`catalog_search_terms_routing`,
    `catalog_fetch_retry`, `standings_follow`);
    catalog claim boundaries amended with the
    field-ledger evidence. Live QA numbers in
    docs/BENCHMARKS.md and
    `evidence/catalog_qa_v153.json`.

## 1.5.2 — 2026-12-03

- **Always On** (from B's v1.5.1 Windows re-test:
  "goals and just sitting... really lol"): an idle open app
  now lives, knows its version, refuses to be shadowed by a
  stale server, and can no longer fail silently.
  - **Background pulse tick**: while the app/face server
    runs, a background thread ticks every
    `app.pulse_interval_s` (default 60; 0 disables): idle
    pulse, research pulse, periodic consolidation
    (`app.consolidate_every_ticks`, default 10). Every tick
    is ledgered (`app_tick`, `app_goal_attempt`); ticks
    serialize with API calls behind the face lock and stop
    cleanly on shutdown. Status shows the last pulse time
    and background goals executed.
  - **Catalog-backed research provider**: with no search
    provider configured, an enabled catalog is now the
    research provider (`provider: "catalog"` in the
    ledger). Queued goals execute on pulses — route, gated
    fetch, structured claims, same budgets — instead of
    sitting forever under provider "none". "none" now
    means the catalog is off, and goals wait labeled
    waiting-on-catalog. An abstaining consult leaves the
    goal open for a later retry; it is not a failure.
  - **No silent consult failures**: `ask_catalog` never
    raises — per-source fetch/extract exceptions are
    caught, ledgered (`catalog_fetch_error` with source id
    and error class), and counted; routing failures still
    ledger `catalog_route` (zero routes + error); consult
    build failures ledger `catalog_consult_failed`. When
    lookups fail, the face says so ("I tried to search my
    catalog just now and the lookups failed — <reason>…")
    instead of the generic abstention, and the catalog
    panel shows the last lookup (time, routes, fetched,
    failed, first error). The face reads `catalog_off`
    from the consult itself — one source of truth.
  - **Version visible**: the face header, `/api/status`,
    whoami, and the app console banner show the running
    version. The version lives in `rhi_mynd/version.py`,
    tied to `pyproject.toml` by test, so frozen builds
    report the same number.
  - **Stale-server guard**: at startup the app probes port
    8765. A running Mynd of the same version is opened; a
    different (or pre-version) Mynd refuses with a plain
    message and exit 2 instead of silently serving the old
    face; a non-Mynd port holder falls back to an
    ephemeral port with the actual URL printed.
  - **Goal visibility**: the goals panel shows each goal's
    state — queued, waiting-on-catalog, executed (with
    claim count), failed — plus attempt counts.
  - Gates: B's exact ledger sequence replayed (old home →
    migration → `catalog_route` + sourced oldest-tree
    answer; queued goal executes on pulse with provider
    "catalog", fetches > 0); raising-fetcher regression
    (SSL error abstains with failure wording, ledgered);
    700 tests, conformance 14/14; catalog QA fixture
    31/31, live 28/31, honesty 5/5, sourced-but-wrong 0;
    determinism identical over 2,713 events. Register:
    `app_background_pulse` + `catalog_failure_honesty`
    demonstrated; `first_conversation` and
    `search_on_unknown` boundaries amended.

## 1.5.1 — 2026-12-03

- **Shouldn't You Look?** (hotfix from B's Windows re-test on
  an existing v1.4.0 home): the greeting worked, but real
  questions still abstained — the home carried the old
  catalog-off default, and queued research goals could
  never run.
  - **Catalog migration for app homes**: owner toggles now
    carry provenance (`catalog.owner_set`). At app startup,
    an existing home with the catalog off and no owner
    toggle on record migrates on — ledgered
    (`catalog_migrated_on`) with a face banner ("Catalog
    turned on so Mynd can search for answers — turn it off
    anytime in the Catalog panel"). Owner-set homes are
    never flipped; library opens never migrate.
  - **Honest catalog-off abstentions**: when searching is
    off, abstentions name the switch and offer a one-click
    "Turn catalog on and search" (API: `catalog_off` +
    structured `enable_action`). Queued goals are labeled
    waiting-on-catalog in replies, research status, and
    the goals panel — no more "ask again after I've
    learned" when nothing can run. Catalog-on abstentions
    now say the catalog was searched.
  - **Search-on-prompt**: "so shouldn't you look for the
    answer?", "look it up", "search for it", "go look"
    run the pending question through the catalog
    immediately (enabling it at the owner's word when
    off; ledgered). Detection is narrow — new-topic
    prompts ("check the weather in Dayton") stay factual
    questions.
  - Gates: migrated home answers the oldest-tree question
    sourced in the same turn (fixture + live); owner-off
    home stays off with honest abstentions; meta-prompt
    searches the pending question. 680 tests, conformance
    14/14; catalog QA fixture 31/31, live 28/31, honesty
    5/5, sourced-but-wrong 0. Register:
    `search_on_unknown` demonstrated;
    `first_conversation` boundary amended with the
    migration behavior.

## 1.5.0 — 2026-12-03

- **Instruments + swarm**: the two unmeasured numbers get
  frozen corpora and predeclared protocols; minds learn to
  exchange canons without echo-chambering.
  - **Coherence P6 calibration prep**: frozen corpus of 216
    claim-fragment pairs on the `mynd-claim-fragment@1`
    surface across the agreement spectrum (identical,
    paraphrase, partial overlap, numeric near-miss, direct
    contradiction, unrelated; 36 per kind, seed 20261203,
    manifest SHA-256 test-stable across regeneration).
    Construction labels are recorded separately from the
    labeler packet and are explicitly not ground truth.
    Protocol (`docs/COHERENCE_CALIBRATION.md`): two
    independent labelers, agree/partial/disagree scale,
    Cohen's kappa, predeclared band fitting (maximize band
    accuracy on consensus pairs; ties toward declared
    defaults), publish-all-pairs. Scoring script reproduces
    hand-computed kappa on synthetic labels. Dry run is
    pipeline proof only — and it is honest: construction vs
    declared-band kappa −0.0278; numeric near-misses score
    Δ 0.88–0.90 and partial overlaps 0.82–0.85, inside the
    ALLOW region. Declared bands do not separate them from
    agreement; that is what human calibration must measure.
    Register: `coherence_calibration_prep` demonstrated;
    P6 itself stays `not_claimed`.
  - **Canon precision labeling prep**: frozen corpus of 44
    canonized fragments from four regimes (long-horizon 27,
    retention 19, catalog fixture 10, research loop 2;
    deduplicated by hash), 11 web-derived with cited source
    texts, every canon carrying provenance, corroboration,
    and used-survivals. Protocol (`docs/CANON_PRECISION.md`):
    correct/incorrect/unverifiable against cited evidence;
    precision = correct/(correct+incorrect) with
    unverifiable reported separately; adjudication by source
    re-fetch. Scoring verified on synthetic labels. Dry run
    with scripted containment stand-ins (kappa 0.7829, 3
    adjudication cases) proves the pipeline; it is not a
    precision measurement. Register: `canon_precision_prep`
    demonstrated; precision stays `not_claimed`.
  - **Swarm canon exchange** (`rhi_mynd/swarm.py`,
    `mynd swarm export/import/status`): hash-sealed bundles
    (canons + provenance + ledger head + instance id).
    Import Δ-checks each canon against same-subject canons
    (minimum Δ governs; structured subject equality or
    significant-token overlap) and ledgers every decision.
    ALLOW → eligible through the normal trust path (still
    needs corroboration; peer provenance `peer:<instance>`);
    value conflict or AMBER → contested claim, disagreement
    surfaced on ask; VETO → rejected-tier, archived, Δ
    recorded — never silently dropped. Peer claims never
    corroborate (excluded from corroborator sets; peer echo
    never refreshes a canon). Swarm cap (default 1) bounds
    accepted peers. Gates: agreeing canon canonizes via
    trust path with peer provenance; contradiction contests
    at ALLOW Δ via value conflict; VETO rejected + ledgered;
    cap refusal; determinism across fresh receivers;
    tampered bundle and self-exchange refused
    (`evidence/swarm_v150.json`).
  - **Catalog expansion**: 15 new seed cards (82 total, 75
    enabled) emphasizing primary data and archives —
    data.gov.uk, Open Canada, NASA Image Library, BLS
    unemployment, UK National Archives, OBIS, Paleobiology
    Database, ChEMBL, UniProt, openFDA, ClinicalTrials.gov,
    Ensembl, ONS, Open-Meteo air quality — each live-probed
    through the real catalog gate. Art Institute of Chicago
    ships disabled: its API returned a Cloudflare 403 from
    the build sandbox (reason on the card). Catalog QA
    re-run: Catalog QA re-run (31 questions; the 31st is the oldest-tree first-conversation question): fixture 31/31, honesty 5/5, sourced-but-wrong 0; live 28/31 (90.3%), honesty 5/5, sourced-but-wrong 0, 3 honest abstentions (npm, Bengals, APOD — primary sources unreachable from the sandbox, same three as v1.4.0; fetch_failed 55). The first re-run caught a real regression from the new data.gov.uk card (domain token "open" routed it into the Hobbit question); fixed by narrowing CKAN domains, verified on the failing question, then re-measured.. Register:
    `catalog_expansion_v150`.
  - **Docker CI**: `.github/workflows/docker.yml` builds the
    Dockerfile and runs `mynd conformance` + status/verify/
    swarm smokes inside the image. The release sandbox has
    no Docker; the Dockerfile was validated by
    step-simulation (clean venv install from exactly the
    files the Dockerfile copies; conformance 14/14, status,
    verify, swarm status all pass) and CI is the verifier
    for the container path.
  - **First-conversation fix** (from B's live Windows test:
    a fresh Mynd abstained on "hello there friend" and on
    real questions because the catalog was off and there
    was no conversational layer). Three parts:
    (a) **Catalog on by default in the app path**: a fresh
    home created by the standalone app or `mynd face`
    starts with `catalog.enabled=true` — downloading and
    running the app is consent to consult seed sources
    within existing budgets/rate limits; the choice is
    ledgered (`first_run_defaults`) and the toggle stays
    visible (face catalog panel global switch,
    `mynd catalog on|off`). Existing homes are never
    flipped silently; library/embedded use keeps the
    catalog off by default (test-asserted).
    (b) **Conversational layer** (`rhi_mynd/conversation.py`,
    deterministic, zero-LLM): greetings, thanks, goodbyes,
    identity (soul whoami), capabilities (generated from
    live catalog/memory/commitment state), status
    (statistics, not feelings), and honest small-talk
    fallbacks. Replies are labeled conversation, ledgered
    as `host_query` with a conversational marker, and
    never queue research goals. Factual questions are
    never swallowed (shape-gate guard). An owner-enabled
    language organ may voice purely social replies;
    state-bearing replies stay deterministic.
    (c) **Oldest tree**: added to the catalog QA set (31
    questions now) — fixture answers sourced (Methuselah,
    Wikipedia search + DuckDuckGo fixtures), live answers
    sourced from Wikipedia search. The fresh-home
    simulation then caught two more out-of-box defects,
    both fixed: S4 rejected the NWS API's
    `application/geo+json` and DuckDuckGo's
    `application/x-javascript` content types (JSON/XML
    suffix types and the DDG type are now accepted;
    Dayton weather answers live via NWS again), and the
    shipped `catalog.top_k` default (3) cut tied general
    sources off before Wikipedia could answer — the
    shipped default is now 5, matching the configuration
    catalog QA is measured at (existing homes keep their
    stored value). Fresh-home simulation after the fixes:
    greeting, whoami, capabilities, status, oldest tree
    (sourced), and capital of France all answer.
  - No regression: 669 tests, conformance 14/14, recall
    8/20, determinism identical over 2,713 events
    (`evidence/benchmarks_v150.json`).

## 1.4.0 — 2026-12-03

- **The mind**: Mynd notices when it is stuck, learns from
  what actually gets used, and forgets on a curve instead of
  a cliff.
  - **True SOAR impasse emission (Fix 3b)**: C2 operator
    selection is preference-based. When it cannot proceed —
    no production matches an active goal (`no_operator`),
    top preferences tie across distinct actions (`tie`),
    every candidate is rejected (`rejection`: preference
    rejection or Lattice gate denial), or the operator
    changes nothing (`no_change`, including a duplicate
    subgoal) — it ledgers a structured `soar_impasse`
    naming the missing knowledge. Research gap detection
    routes open impasses as first-class goals; an ingested
    non-contested claim covering the missing patterns
    closes the impasse (`impasse_resolved`). Impasses
    dedupe while open and persist across restarts.
    Reasoning episodes emit the same impasses for their
    own selection failures. Gate: scenario tests for every
    type through SOAR and reasoning; reasoning benchmark
    stays 4/4; determinism identical (2,713 events).
  - **Loop-learning reward window (Fix 4b)**: an emission
    earns its reward when its pattern is used in the next
    cycle — retrieval, reoccurrence, corroboration, or
    re-emission, evaluated before expiry — instead of
    requiring same-cycle survival plus retrieval only.
    Reasoning retrieval now counts as use. Penalties
    require marginal load in the collapsing field (own
    contribution required, canon echoes counted and
    attributed). A/B on the v0.8.1 protocol: ratio
    0.694 → 0.920 (46R/50P), both-off baseline reproduces
    exactly (0.750), retention held at 8/20, weights
    bounded with no bound pinned over 37.5% of pulses.
    Outcome benefit remains unclaimed.
  - **Continuous retention decay**: protection decays as
    grant × exp(−λ × cycles since grant),
    `retention_protection_lambda` (default ln 2; legacy
    `retention_protection_decay` still maps via
    λ = −ln(decay)). Fractional protection contributes
    fractionally to prune selection and relief. Default λ
    reproduces pre-1.4.0 behavior exactly at integer
    cycles (recall 8/20, hit@1 40%). The λ sweep
    (0.1–1.0) passes through intermediate recalls (11, 16)
    the old discrete protected-cycles system could not
    express — its 8/20 → 20/20 cliff is spread across
    λ 0.4–0.6 — and no λ dominates the default on both
    recall and canon count, so the default stands.
  - Gates: 616 tests green (30 new); conformance 14/14;
    catalog QA fixture 30/30, live 27/30, honesty 5/5,
    sourced-but-wrong 0. Evidence:
    `evidence/benchmarks_v140.json`,
    `evidence/conformance_v140.json`,
    `evidence/catalog_qa_v140.json`,
    `evidence/loop_learning_ab_v140.json`,
    `evidence/retention_lambda_sweep_v140.json`.

## 1.3.0 — 2026-12-03

- **Learning loop**: canons are re-checked against the
  world while Mynd sleeps, and relevance learns to hear
  paraphrases.
  - **Sleep-time canon re-verification**: during
    consolidation, canons whose last verification is older
    than `research.canon_reverify_days` (default 30) are
    re-checked against the card catalog, at most
    `research.canon_reverify_max` (default 3) per sleep in
    deterministic oldest-first order. Corroborated canons
    refresh `verified_at` with sources appended
    (`canon_reverified`); canons contradicted by
    corroborated catalog claims are flagged contested +
    stale (`canon_reverify_conflict` + `canon_contested`)
    — the verify-and-learn demotion path, never deletion;
    unresolved attempts (`canon_reverify_unresolved`) back
    off 7 days instead of retrying every sleep. A
    single-source contradiction does not contest a canon.
    Owner-taught canons are re-verified too, but owner
    ratification wins: `mynd ratify` on a contested canon
    now reaffirms it (`canon_reaffirmed`), clearing
    contested/stale and refreshing the verification clock.
    The pass runs only with the catalog enabled and
    reports its skip otherwise. Gates: planted-stale
    (fixture answer changed → contested with ledger
    trail), planted-true (verified_at refreshes, no false
    contest), budget (10 due canons, budget 3 → exactly 3
    attempts, deterministic order, backoff rotates to the
    next three).
  - **Semantic relevance layer**: embeddings become an
    additive, bounded relevance signal (owner-enabled
    `semantic_relevance`; off = byte-identical pre-v1.3
    ranking). Catalog claims that fail lexical relevance
    but embed close to the question are recalled as
    candidates (numeric guard stays absolute), and a
    bounded term (weight 0.15, clamped [0, 0.5]) orders
    within shape-passing claims — it cannot outvote
    corroboration. Answering rank gains paraphrase recall
    the same way. The shape gate remains a hard gate in
    every mode; routing stays lexical. Measured on a
    fixed paraphrase fixture
    (`evidence/semantic_paraphrase_v130.json`): answering
    recall@5 2/8 → 5/8 (HashEmbedder) → 8/8 (mock synonym
    embedder), direct questions 8/8 throughout; catalog
    paraphrase accuracy 3/5 → 3/5 (hash rescue
    similarities below threshold — published as measured)
    → 5/5 (mock), abstention honesty 2/2 in every mode.
    The mock embedder proves the wiring under a
    synonym-aware embedder (Ollama path mocked in tests);
    live-model validation stays not_claimed.
  - **Gates (v1.2.0 → v1.3.0)**: fixture QA 30/30 held
    with semantics on, honesty 5/5, sourced-but-wrong 0;
    live re-measurement with the HashEmbedder semantic
    layer on (same raised budgets): accuracy 27/30 held,
    honesty 5/5, sourced-but-wrong 0
    (`evidence/catalog_qa_v130.json`). Full suite 586
    tests green (22 new); conformance 14/14; recall 8/20,
    hit@1 40%; determinism identical over 2,573 events
    (`evidence/benchmarks_v130.json`,
    `evidence/conformance_v130.json`).

## 1.2.0 — 2026-12-03

- **Relevance II**: answers now surface disagreement instead
  of hiding it, tell same-name entities apart, lead with the
  strongest substantive claim, and refuse to pass off a
  description of a daily item as today's item.
  - **Disagreement surfacing**: claims are grouped by the
    asked attribute of the named entity; when sources assign
    different values — competing attributions (Bell vs Reis
    for the telephone), different years, quantities beyond
    5% tolerance — the answer leads with "Sources disagree
    on ...", sides ordered primary-tier first with
    provenance, and the claims are marked contested.
    Additional detail is not disagreement (a sister's
    editorial help does not contest Jane Austen's
    authorship), a mention is not an attribution (the role
    verb must bind the name in the same clause), and
    model-tier claims never form a side alone. One claim
    speaks for its domain, so five stray numbers from one
    article are not five sides.
  - **Entity disambiguation**: a defunct namesake demotes
    behind the current entity with a note (the 1937 Bengals
    behind the 1968 Bengals, ledgered), qualified namesakes
    (film/TV adaptations) demote behind the plain-name
    entity, and genuine ambiguity — two entities fit, the
    question does not disambiguate — is surfaced with both
    candidates named instead of silently picking one.
  - **Answer composition**: claims order by corroboration ×
    relevance with a primary-tier boost and an
    attribute-presence bonus; title-like claims (headlines
    without sentence content, claims that are just their own
    title, unpunctuated fragments) sink below every
    substantive claim, so the lead is a fact, not a collage
    fragment.
  - **Dated-artifact shape**: "today's picture"-style
    questions require a claim carrying a date in the asked
    window (today − 2 days; future dates never stale). The
    NASA APOD residual from v1.1.0 converts from the last
    sourced-but-wrong lead to an honest abstention when the
    primary source is unreachable.
  - **Gates (v1.1.0 → v1.2.0)**: fixture QA 30/30 held,
    abstention honesty 5/5, sourced-but-wrong 0, and the
    fixture's one false structured disagreement (PubMed
    "2024" vs "2024 Jan") is gone via subset-aware value
    clustering. Live re-measurement (same raised budgets):
    accuracy 26/30 → 27/30, honesty 5/5, sourced-but-wrong
    leads 1 → 0, title-like leads 0. The accuracy gain is
    fetch luck (Dayton weather's primary source answered
    this run; it failed at v1.1.0) — the v1.2.0-attributable
    changes are the APOD conversion, cleaner leads
    (primary-source leads gained on the federal-register
    and requests questions), one genuine live disagreement
    surfaced (Frankfurter's current EUR rate vs Wikipedia's
    stale 1.5465), and one genuine ambiguity surfaced (two
    Pride and Prejudice adaptations fetched, the novel's
    claim absent). Three live runs were needed: the first
    two exposed false-positive classes (region names read
    as capitals, prose years as populations, date fragments
    and neighboring currencies' rates as the EUR rate, a
    Python version as a requests version, unrelated
    articles as ambiguity) — each fixed with regression
    tests before the published run, and itemized in
    docs/BENCHMARKS.md. The Bengals question still abstains
    live (TheSportsDB unreachable from the build sandbox);
    disambiguation is fixture-proven, not live-proven, and
    the register says so.
  - 564 tests (24 new in `tests/test_relevance2.py`),
    conformance 14/14, retention recall held at 8/20,
    determinism identical over 2,573 events. GitHub-first
    release: the Zenodo DOI still points at v1.1.0
    (10.5281/zenodo.24788738) until the next batch.

## 1.1.0 — 2026-12-03

- **Verify-and-learn + question-shape gating**: Mynd now
  verifies doubtful memory against its catalog before
  answering, learns corroborated answers so repeat questions
  cost zero fetches, and refuses to present token-overlap as
  an answer.
  - **Question-shape gate** (`rhi_mynd/shape.py`): claims must
    carry the asked-for attribute bound to the named entity —
    a person for "who", a figure for "population", a
    temperature for weather, a year for "formed". Failures
    demote to labeled related material; if nothing answers,
    the answer abstains honestly. Fixture QA: accuracy held
    30/30, abstention honesty 4/5 → 5/5 (the Atlantis control
    now abstains). Live re-measurement (same raised budgets):
    accuracy 26/30 — unchanged vs v1.0.3 — honesty 5/5, and
    sourced-but-wrong lead answers on answerable questions
    fell 4 → 1: Dayton weather, npm react version, and
    Bengals formed each converted from a misleading sourced
    answer to an honest abstention (primary sources
    unreachable from the build sandbox; only gate-failing
    fallbacks remained). The one remaining sourced-but-wrong
    lead is the NASA APOD daily-item question (shape-none,
    primary unreachable). Two holes found in the first live
    run were closed before ship: magnitude numbers ("8.5
    million") no longer count as versions, and founding
    questions require a founding-context year (a defunct
    same-named team's 1937–1941 range and a player's birth
    year both fail). Full numbers:
    `evidence/catalog_qa_v110.json`.
  - **Verify-and-learn**: face chat and `ask_verified`
    cross-check single-source, contested, stale, or
    unverified hits against the catalog. Contradictions mark
    memory contested (canons also go stale, ledgered
    `canon_contested`) and lead the answer with both sides.
    Corroborated claims learn with provenance
    (`learned_from`) and retrieval protection, completing the
    canon ladder without owner ratification; settled
    knowledge answers with zero fetches. Measured: repeat
    question answered from memory with 0 fetches; a planted
    wrong fact (Bengals formed 1950) was contradicted by the
    catalog (1968), marked contested, and never led as
    settled.
  - No regressions: recall 8/20, hit@1 40%, determinism
    identical over 2,573 events, conformance 14/14,
    long-horizon window 20 re-qualified. 540 tests.

## 1.0.3 — 2026-12-03

- **Audit patch**: a full-stack check (claims re-verification,
  public surfaces, ledger recomputation, docs-vs-code, and a
  159-check functional sweep) found the integrity claims
  intact and the relevance/documentation layer drifted.
  This release fixes what it found:
  - **Relevance**: answering-context ranking now leads with
    the fragment carrying the answer (loop-emission echoes
    no longer outrank facts); catalog geocoding validates
    place matches (a "Current"-decoy can no longer answer a
    Dayton weather question); scholarly answers prefer
    exact-title matches and carry author names;
    `research --run --json` emits pure JSON. Retention
    held: recall 8/20, hit@1 40%, determinism identical
    over 2,573 events; long-horizon window 20 re-qualified
    (20/20, 38 demotions, 29 vs 55 full canons).
  - **Challenge**: CHALLENGE.md's setup reassembly wrote to
    the wrong path from a fresh clone; fixed, strengthened
    with direct symlink/injection and same-domain-echo
    attempts, and re-verified block-by-block from a clean
    copy.
  - **Docs/register corrections**: README counts, badges,
    component table, network and provisional-canon
    statements brought current; USER_GUIDE covers the v1.0
    surface; SOUL.md mechanical roster completed (10);
    evidence-register boundaries corrected where prose was
    rosier than the evidence (catalog misses were
    sourced-but-wrong, benchmark budgets and accuracy
    definition now disclosed); three new claims
    (answering rank, geocode validation, scholarly title
    matching). 512 tests, conformance 14/14.

## 1.0.2 — 2026-12-03

- **Soul + memory editing in the face**: owners can now
  shape their Mynd from the app — set or self-choose its
  name, edit commitments (mechanical ones must name their
  enforcement; invalid registers are refused with the rule
  stated), add relationship notes, teach it facts, browse
  memory with tier/contested/stale/canon chips, and ratify
  or reject claims. Every edit goes through the existing
  ledgered paths; rejected claims archive, never delete;
  memory history stays append-only. New endpoints:
  `/api/soul`, `/api/soul/name`, `/api/soul/choose-name`,
  `/api/soul/commitments`, `/api/soul/relationship-note`,
  `/api/memory`, `/api/memory/teach`, `/api/memory/ratify`,
  `/api/memory/reject`. 477 tests, conformance 14/14.

## 1.0.1 — 2026-12-03

- **Standalone app builds**: one-file executables for
  Windows, macOS, and Linux (`mynd_app.py` /
  `rhi_mynd/app.py`) so anyone can download and run Mynd
  without Python or pip. The app starts the face on
  loopback and opens it in the default browser; if the
  port is busy it falls back to a free one. Built by the
  `build.yml` GitHub Actions workflow and attached to each
  release.
- `mynd face` now opens the face in the default browser
  (suppress with `--no-open`).
- **Licensing clarified**: NOTICE now states explicitly
  that the RHI Mynd name and chain-brain avatar are brand
  assets of Bryan L Buhrman, not licensed under MPL-2.0;
  the catalog seed data (`rhi_mynd/catalog_seed.json`) is
  dedicated to the public domain under CC0 1.0. Code
  remains MPL-2.0.
- 461 tests, conformance 14/14.

## 1.0.0 — 2026-12-03

Electric Being: Mynd gets a catalog, a soul, and a face.
459 tests, conformance 14/14.

- **Card catalog** (`rhi_mynd/catalog.py`, 67 seed sources):
  Mynd's map of where knowledge lives — reference, scholarly,
  books/history, news across publisher types, primary/
  government, earth/space/life, code, culture, search
  engines, and AI services. Inclusion principle: everything
  is included; bias is handled by trust tiers, cross-source
  corroboration, contested holds, and provenance — never by
  exclusion, and with no lean labels. Routing is
  deterministic and learns per-source track records from
  corroboration outcomes. AI services sit at the lowest
  (model) tier: their claims never corroborate anything and
  promote only on independent non-model corroboration — an
  AI is a source, not an oracle. Owners add/remove/enable
  sources via CLI or the face; every change ledgered.
  Live QA benchmark: 27/30 accuracy, provenance 1.0,
  abstention honesty 4/5 (Atlantis relevance limit published
  as an open defect).
- **Soul** (`rhi_mynd/soul.py`): persistent self-model —
  name, origin, avatar seed, commitments (mechanical ones
  name their enforcement), preferences as statistics,
  relationships from the interaction record, and a grounded
  `whoami` self-report verified field-by-field against the
  ledger. Founding teachings seed the method the mind was
  raised on (truth over narrative, repetition is not
  corroboration, labels are tools not cages, drift-check
  yourself) — method, not opinions.
- **Face** (`mynd face`): local web app (loopback default,
  LAN token), chain-brain avatar, grounded chat with
  citations and honest abstention, live panels for status,
  goals, canons, catalog activity, and the evidence
  register; PWA-installable; zero external assets.
- **Provisional canons qualify**: long-horizon test
  (1,150 pulses) — window 20 reaches 20/20 recall vs 17/20
  baseline with 37 demotions and fewer full canons (29 vs
  54); inert in the short-horizon benchmark. Default window
  is now 20.
- **Retention calibration**: grid sweep adopts nothing —
  parameters act through one discrete quantity and every
  recall-beating cell abolishes selection. Published.
- **Live-model kit** (`docs/LIVE_MODEL_KIT.md` +
  `scripts/live_model_check.py`): one-command validation
  against a local Ollama for owners to run and report back.

## 0.9.0 — 2026-12-03

Claims & Coherence: three integrations from a read-only audit
of ASIN-HHC Agent Mesh, each with a falsifiable check.
367 tests, conformance 12/12.

- **Evidence register** (`EVIDENCE_REGISTER.yaml`): every public
  claim carries a status (demonstrated / planned / open_defect /
  not_claimed), an artifact a reader can open, and a
  verification method. A test fails if any repo-relative
  artifact path does not exist. 26 claims: 15 demonstrated,
  1 planned, 3 open_defect, 7 not_claimed.
- **Coherence Δ** (`rhi_mynd/coherence.py`): MVS-1-style
  agreement over declared, versioned surfaces; Δ without a
  surface raises. Properties P1–P5 proven by tests (totality,
  exact reflexivity, symmetry, off-surface locality, monotone
  response). Synthetic separation measured: agreeing pairs
  Δ∈[0.85,1.0], contradictory pairs Δ∈[0.34,0.37] — classes do
  not overlap, but contradictions land in AMBER, never VETO:
  bands are declared, uncalibrated (P6 needs a labeled corpus;
  not claimed). Candidate operational link for Contradiction
  Resolution + Loop Conflict; gates nothing.
- **Counter-vector discipline** (`rcap/CHALLENGE_DISCIPLINE.md`):
  RCAP challenges require a target pointer, declared surface,
  runnable counter-vector, and a falsification condition;
  non-conforming challenges downgrade to findings. Pilot
  protocol amended (response structure + publish-all-pairs
  reporting; sealed references untouched).
- **Public challenge** (`CHALLENGE.md`): five runnable attacks
  against the ledger, gates, rebirth invariants, research
  trust, and determinism; every reproduction command executed
  at publication; publish-all-outcomes rule.

## 0.8.2 — 2026-12-02

Provisional canons (Fix 1 completion attempt): canon status
earned over time — provisional at ratification, confirmed on
later-cycle use, demoted if unused within
`canon_provisional_window` rebirths. **Measured negative result:**
on the retention benchmark no window met the ship criterion
(recall >= 8/20 AND demotions > 0 AND full canons < 18):
w=5 recall 2/20, w=10 recall 6/20, w=20 recall 8/20 with zero
demotions (window exceeds the 17-rebirth ingest horizon; only
4 of 18 canons are reused during ingest). Canon status during
ingest is load-bearing beyond the fragile window. The mechanism
ships **disabled by default** (`canon_provisional_window = 0`,
v0.8.1 behavior bit-identical on the benchmark), fully tested
and A/B-switchable for longer-horizon regimes. 326 tests,
conformance 12/12. Measurements in docs/BENCHMARKS.md.

## 0.8.1 — 2026-12-02

Hardening patch: four fixes for measured v0.8.0 weaknesses, each
with a falsifiable target on the existing benchmarks
(`evidence/benchmarks_v081.json`). 309 tests, conformance 12/12.

- **Canon quality (Fix 1):** canon dedup at ratification — a
  candidate near-duplicate of an existing canon (word-3-gram
  Jaccard ≥ `canon_dedup_threshold`, 0.5) merges into it
  (re-corroborating it) instead of becoming a second canon
  (`canon_merged`). Canonization now requires a used survival
  (retrieved or re-occurred; `canon_min_used_survivals` = 1) —
  purely passive survival no longer canonizes. Measured: recall
  held at 8/20; the 18 canons are distinct facts (max pairwise
  overlap 0.159), so the count target was replaced by the
  structural guarantee (no near-duplicate or passive canons).
- **Claim grace (Fix 2):** uncontested claims hold a protection
  floor for `claim_grace_rebirths` (5) rebirths awaiting
  corroboration (`claim_grace_started`/`claim_grace_expired`);
  grace never canonizes. Research pulses fetch corroboration
  for existing claims before new-topic goals.
- **Weak-hit gaps (Fix 3a):** a best retrieval below the
  match-quality floor (`research.weak_hit_margin`, 0.5; cue-match
  quality, rehearsal-independent) ledgers `weak_hit` and becomes
  a research goal even though a hit occurred. True C2 impasse
  emission (3b) remains a designed follow-up.
- **Causal loop learning (Fix 4):** collapse penalties only for
  emissions whose patterns carried load into the spiral; rewards
  only for survivals retrieved in the following cycle
  (`loop_reward_expired` otherwise). Every `loop_weight` event
  ledgers its basis. A/B switches restore v0.8.0 rules.

## 0.8.0 — 2026-12-02

- **Research organ** (`rhi_mynd/research.py`): impasse-driven
  autonomous learning. Gaps (unanswered asks, unresolved
  contradictions, recorded stuck states, owner-queued topics)
  become ledgered research goals; budgeted gated fetch through
  S4 (allowlist, https, robots.txt respected per RFC 9309);
  fetched content ingested as claim-tier fragments with
  provenance (URL, hash, fetch time, source tier). Promotion to
  canon-eligible requires corroboration by 2+ independent
  domains, a trusted source, canon agreement, or owner
  ratification (`mynd ratify`/`reject`); contested claims are
  held and cannot canonize. Search provider defaults to "none"
  — nothing fetches until the owner configures one. CLI:
  `mynd learn`, `mynd research`; daemon `--research-every`.
- **Staleness decay:** web-derived canons carry fetch provenance;
  consolidation flags canons older than `staleness_days` (180)
  without re-corroboration and down-weights them in retrieval
  until re-corroborated. Nothing is deleted.
- **Reasoning loop** (`rhi_mynd/reason.py`): grounded episodes —
  plan (SOAR-style productions; language organ may propose steps
  as data) → per-step Lattice gate → act via tools → verify
  outcome → ledger; denials replan or stop; outcomes feed
  CLARION and loop-weight learning. `mynd reason`,
  `MyndSession.reason()`, MCP `mynd_reason`.
- **Local-mind preset** (`rhi_mynd/preset.py`): `mynd start
  --detect` finds a local Ollama and, on owner acceptance, wires
  language + embeddings to it and enables research budgets.
- **Retention fix:** retrieval protection (successful retrievals
  exempt fragments from prune/relief for two cycles),
  proportional coherence relief by load share (replaces the
  flat x0.7 cut), ACT-R fan effect + partial-matching penalty +
  retrieval-as-occurrence. Memory recall 2/20 → 8/20 on the same
  harness/seeds; promoted claims are prune-protected so the
  trust ladder is climbable (research benchmark expectations
  3/4 → 4/4).
- **Benchmarks:** research-loop, reasoning (4/4), and
  Mynd+model vs model-alone harnesses added
  (`evidence/benchmarks_v080.json`); live-model numbers reported
  as not run (no model in the build sandbox).
- **PyPI:** published as `rhi-mynd` via Trusted Publishing
  (GitHub Actions workflow on release); `pip install rhi-mynd`.
- Conformance suite extended 10 → 12 checks (research +
  reasoning gate discipline). 275 tests. PRE-TRIAL stands;
  scoring gate closed.

## 0.7.0 — 2026-12-02

- **Language organ** (`rhi_mynd/language.py`): LLM adapter behind
  the gate — fake (deterministic), local Ollama, OpenAI-compatible
  (key from env var named in config, never ledgered). Off by
  default; host allowlist; calls ledgered by hash. `mynd speak`,
  `mynd language`, `MyndSession.speak()`. The LLM is
  voice/translator, never memory or judge.
- **MCP both ways** (`rhi_mynd/mcp.py`): stdio JSON-RPC server
  (`mynd mcp-serve`; 7 mynd_* tools, 3 resources) and an
  allowlist-only client; every call gate-checked and ledgered.
- **Tools/skills** (`rhi_mynd/tools.py`): gate-checked read_file,
  write_outbox, http_get, run_python (user-supplied code only,
  temp sandbox, timeout, secret-free env, hash attestation);
  skill JSON files map to built-in handlers only.
- **Sleep-time consolidation** (`rhi_mynd/consolidation.py`):
  canon review, CLARION rule retirement/confidence, fragment
  archiving (never deletion). `mynd consolidate`, daemon
  `--consolidate-every`.
- **Optional Ollama embeddings** (`rhi_mynd/embed.py`): embedder
  protocol, same-embedder comparison, hash fallback ledgered.
  Default remains deterministic hash embeddings.
- **Lineage** (`rhi_mynd/lineage.py`): instance identity,
  hash-sealed canon export/import, spawn with swarm cap.
- **Benchmarks** (`benchmarks/`, `docs/BENCHMARKS.md`): recall
  2/20 (storage-side bottleneck measured), collapse recovery 0
  unresolved, gate discipline 20/20, determinism identical,
  ~23 ingest pulses/sec. Synthetic tasks; no external benchmark
  run.
- **Packaging:** PyPI-ready pyproject (sdist+wheel build and pass
  twine check; not published), Dockerfile, README badges +
  60-second quickstart.
- Conformance suite extended 8 → 10 checks (tool + MCP gate
  discipline). 212 tests. PRE-TRIAL stands; scoring gate closed.

## 0.6.1 — 2026-12-02

- Guided first run: `mynd start` (plain-language welcome, sample or
  `--text`/`--file` ingest, plain status, next steps) and
  `mynd explain` (plain-language status, no jargon).
  devs and AI hosts — open/close, ingest with pulse summary, `ask`
  (read-only ACT-R retrieval, ledgered as `host_query`), status,
  plain-language explain (moved from the CLI, shared), named
  savepoint/restore, trio packet, verify. No shell/network surface;
  world crossings still go through S4 + the Lattice gate. Docs in
  `docs/EMBEDDING_API.md`; runnable fake-host example in
  `examples/host_adapter.py`.
- Adaptive loop learning (`rhi_mynd/loops.py`): gate-allowed
  emissions are recorded per pulse; at rebirth, emissions whose
  patterns survive earn +0.05 weight and emissions from the pulse
  preceding the collapse pay -0.05 (clamped to [0.25, 2.0]; jitter
  now clamps to the same bounds). Every change is ledgered as
  `loop_weight`. Weights + learning state persist in savepoints
  (older savepoints load with defaults) and are exposed in
  `loops.stats()` / status. Weight adaptation, not gradient
  learning; determinism preserved (no RNG in the learning rule).
- 119 tests. PRE-TRIAL stands; the 15D scoring gate stays closed.
- Time-averaged 9D (`summarize_series` + evidence over the three
  public corpora) and the 9D→15D operational mapping
  (`docs/9D_TO_15D_MAPPING.md`).
- Public ledgers: three 1,201-pulse runs with falsifiable claims
  (`evidence/public-ledgers/`). Version boundary: the published
  ledgers were produced by v0.6.0; v0.6.1's loop learning changes
  weight trajectories after the first rebirth, so re-running the
  build script on v0.6.1 will not reproduce the v0.6.0 event
  sequences exactly.
- RCAP ledger-excerpt pilot protocol + frozen excerpts
  (`rcap/pilot/`).

## 0.6.0 — 2026-12-02

- Trio source folders in-repo: `rcap/` (RCAP300 PDF, extracted
  questions, construct registry, measurement specification, and
  fix-package drafts) and `15d/` (15D v3 paper and scoring sheet
  with checksums).
- Trio evidence bridge (`rhi_mynd/trio.py`): RCAP packet export and
  gated 15D evidence map via `mynd trio rcap-export` and
  `mynd trio 15d-map`, with tests and `demo_trio.py`. No 15D scores,
  labels, or invented RCAP answers are produced. Bridge rulings
  recorded: lens slots stay lens-level (examiner assigns question
  IDs); six dimensions stay candidate operational links.
- C11 save-point store hardening (`rhi_mynd/savepoints.py`):
  schema-tagged SHA-256-checksummed savepoints (tamper refused,
  legacy v1 still loads), named decision-point savepoints with
  index/checked restore, Anti-Drift SAVE POINT text, full savepoint
  audit. CLI: `mynd savepoint create/list/restore/show/audit`.
- C12 conformance suite (`rhi_mynd/conformance.py`): runnable checks
  for determinism, restart continuity, ledger tamper/truncation
  evidence, savepoint-corruption recovery, gate discipline, trio
  gates, offline core, and a 200-pulse stability smoke. JSON report
  with its own SHA-256; v0.6.0 evidence in
  `evidence/conformance_20261202.json` (8/8 pass).
- 9D/15D lineage resolved (B, 2026-12-02): 9D preceded and evolved
  into 15D. 15D v3 remains the only scoring scale.
- 100 tests. PRE-TRIAL stands: no pilot, no validated scores, no
  labels; the 15D scoring gate stays closed.

## 0.5.0 — 2026-12-02

- Brain core C1-C10: symbolic memory, SOAR, ACT-R, CLARION, loop
  engine, OCT-1 monitor, rebirth/canon heredity, embedding layer,
  orchestrator, provenance ledger.
- Standalone shell S1-S4: CLI, persistence store, pulse scheduler,
  gated world interface.
- Calibrated default: bigram patterns, OCT-1 threshold T=120, chain
  collapse rule C > T.
- 85 tests, acceptance demos for Stages B/C/D and S4.
- User guide, sample input, calibration and confirmation evidence.
- License: MPL-2.0.
- Public name: RHI Mynd (formerly RHI-MIND in the archive lineage).
- Ships the working framework in `docs/`, plus a trio roadmap linking
  RCAP and 15D by DOI for the eventual single-repo trio.
- Status: pre-trial. No 15D score ships; 9D metrics are candidate
  definitions, unvalidated as measures.
