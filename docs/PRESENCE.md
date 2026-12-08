# Presence I (v1.6.0) — conversation, voice, memory depth

Status: **PRE-TRIAL.** This document describes what v1.6.0
ships, how each feature is gated, and what is not claimed.
Evidence: `evidence/presence_v160.json` (regenerate with
`python3 scripts/presence_evidence.py`), tests in
`tests/test_v160_presence.py`.

Design steer (B, 2026-12-08): legit and valid work, with
depth and memory "on a level like you" within minimal
means. The reading implemented here: felt continuity is
reached by architecture, not parameters — ledger-backed
episodic memory with provenance on every recall. Every
memory claim traces to ledger seqs. There is no simulated
recall and no invented continuity. Every depth feature
ships behind its gate; a feature that cannot pass its
gate does not ship wearing depth's clothes.

## Honest ceiling

Raw language depth depends on the optional local model.
The deterministic core's depth is record depth — what it
knows, how it knows it, what changed. No parity with
frontier-model fluency is claimed, and live-model voicing
validation still needs a hardware run (B's machine with
Ollama); stub-model results are plumbing evidence only.

## Thread context

The last 3 turns per interlocutor handle are kept as
thread turns (ledgered `thread_turn`): entity set, asked
attribute, context entity typed by attribute, answered
entity typed by question shape, abstained flag, claim
hashes. Follow-ups resolve when they carry a pronoun,
an elliptical form ("and the vice president?", "what
about Japan?"), an attribute with no entity, or an
ordinal. Candidates pass type-agreement filtering
(attribute↔context type, pronoun↔answered type); two
surviving referents mean ambiguity, and ambiguity asks —
never guesses (`thread_ambiguity`). A resolution shows
its rewrite ("Reading that as: ...") and ledgers both
forms (`thread_resolution`).

Gate: precision/recall measured on the authored
conversation corpus (`presence.THREAD_CORPUS`, 14 cases:
resolved / ambiguous / standalone). v1.6.0 measured
precision 1.0, recall 1.0, ambiguous 2/2, standalone 3/3.
The corpus is authored with the feature; it measures
spec conformance, not external dialogue validity.

## Since-we-last-spoke digest

`build_digest` is a pure function of ledger entries.
Sentences cover abstentions now answered (research goals
closed since the boundary), answers since corrected
(contest/demotion/rejection events plus claim-hash diffs
between answered turns), commitments conduct (gate
allowed/blocked counts, rejected voicings, and face/MCP
requests refused at the door — refusals are ledgered
since the v1.6.0 custody fix and counted here), promised
teachings still pending, and still-open goals. Every
sentence carries the seqs it was computed from; a test
recomputes the counts from the ledger file independently.
The digest rides the greeting at session open
(`presence_session_open`, followed by a self snapshot)
and is available as `mynd digest` and "what changed
since we last spoke?".

## Visible learning + elicitation

Corrections, abstention closures, and canon/contested
transitions touching thread topics surface on the turn
they become relevant, with seqs; everything else is on
pull. Abstentions elicit from open unknowns (never from
claimed curiosity): the reply names the open unknown and
its goal seq, and a statement answering it enters as an
owner-stated claim (`owner_teaching`, handle provenance,
held below canon). `mynd teach "fact"` is the explicit
path; `mynd promise "topic"` records prospective memory.

Epistemic verbs are bound to tiers everywhere answers
render: know = canon, think = claim, don't know =
abstained. `lint_epistemic` checks rendered text against
the tiers; the face lead line and voicing tier markers
use the same binding.

## Verified voicing

With a local model configured, grounded answers may be
voiced. Claims are passed as quoted data blocks
(`<<<CLAIM hash=...>>>`); the output must pass
`verify_voicing`:

- atom coverage: numbers (digits and number words),
  entities, quantifiers;
- no-new-lemmas subset (framing vocabulary aside);
- relation preservation + negation parity;
- tier markers (a sentence mapped to a non-canon claim
  may not say "I know"; contested stays contested);
- round-trip claim extraction: every content sentence
  maps back to an original claim hash;
- omission: every claim is voiced;
- style lint (no feelings claims, no certainty words).

Failure closes to the unvoiced rendering and ledgers
`voice_rejected` with model id and prompt/output hashes;
success ledgers `voice_accepted`. Mutation testing
(drop/change number, drop/add negation, swap entity, add
claim, drop claim, flip tier, change relation, drop
quantifier) measured 10/10 caught on the QA claim set;
stub-voiced QA carried zero ungrounded claims.

Pairing is one command: `mynd start --detect --pair`
probes Ollama and applies the local-mind preset without
a prompt (interactive `--detect` still offers the choice;
non-interactive `--detect` alone keeps defaults).

## Soul memory depth

- **Interlocutors** (renamed from relationships): handles
  are caller-supplied, so the record claims interaction
  history only. Records carry last-seen and per-question
  outcomes (asked/answered/abstained with seqs) from
  thread turns; per-handle outcomes stay separate.
- **Error memory**: corrections derived from contest,
  demotion, rejection, owner-correction events and
  claim-hash diffs; a re-ask surfaces the correction
  history of the answering claim.
- **Prospective memory**: open goals plus promised
  teachings, resurfaced in the session-open digest until
  a teaching on the topic lands.
- **Self-diff snapshots**: `self_snapshot` ledgers a
  hashed self summary; `self_diff` reports canon,
  commitment, error, and fragment changes since the
  snapshot, seq-mapped.
- **Rebirth narrative**: founding + per-rebirth canon
  ratification/demotion counts, seq-mapped.

Memory-depth gates (all in `tests/test_v160_presence.py`
and `evidence/presence_v160.json`): cross-session recall
(teach in session 1, recall with ledger provenance in
session 2 after restart), error-memory on re-ask,
prospective resurfacing at session open, interlocutor
continuity separation. Two mechanical commitments carry
the guarantees (`memory_traces_to_ledger`,
`voicing_fail_closed`), enforced by
`presence.build_digest` / `presence.verify_voicing` and
mapped in the claims-versus-enforcement suite.

## Not claimed

- Live-model voicing quality (needs B's hardware run).
- Thread resolution beyond the authored corpus (real
  dialogue will find cases the corpus does not cover;
  ambiguity asks rather than guessing when it does).
- Frontier-model fluency parity.
- Consciousness, sentience, or feelings (unchanged).
