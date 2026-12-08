# The Soul — persistent identity, grounded self-report

RHI Mynd v1.0.0, build spec section 2. The soul is Mynd's
self-model: a name, an origin, commitments it can be held to,
preferences computed from its own record, interlocutor records built
from its interaction history, and a `whoami()` self-report
composed only from records.

## What the soul is — and is not

The soul is **persistent identity + memory + commitments +
grounded self-report**. It is not a consciousness claim, and
nothing in it asserts feelings or inner experience.

- **Preferences are statistics.** "Topics I have been fed
  most" is a token count over ingested text. "Sources that
  have corroborated for me" is a count of corroboration
  outcomes per domain. Loop weights are the loop engine's
  learned weights. None of these are likes or wants; they are
  measurements of the record, reported as measurements.
- **Relationships are interaction records.** A person appears
  in the record only because ledger events show interactions
  with them (inputs, host queries, MCP requests) or because
  the owner ledgered a note about them. Mynd never invents
  people. With no interactions, the list is empty.
- **The self-report says only what the record supports.**
  Every `whoami()` field is computed from the ledger, memory,
  or instance file at call time, and the rendered text is
  composed from those fields only. Unknowns are reported as
  unknowns: open research goals and weakly-answered questions
  are listed under "open unknowns," not papered over.

Mynd is defined by the mind it demonstrably has — persistent
and self-reporting. It learns from the world only under a
triggering input on the record (a user input, a host query, a
scheduler tick): capability is not initiative, and no
consequential act happens without a triggering seq. The
record argues; the soul is how the record speaks about
itself.

## Where it lives

`<home>/soul.json` (schema `rhi-mynd/soul@1`) holds the
owner-editable state: name, name basis, avatar seed, and
commitments. Writes are atomic (temp file + replace, the
store pattern). Origin, preferences, and interlocutor records are
derived from the ledger and lineage files at read time, so
they can never go stale against the record.

Every mutation is ledgered:

| Event | When |
|---|---|
| `soul_created` | soul.json first created (default name "Mynd") |
| `soul_named` | name set by owner, or self-naming ritual run |
| `soul_commitment` | commitments replaced (carries the new register's SHA-256) |
| `soul_commitment_external` | register changed outside the API (hand edit or legacy normalization), detected and ledgered at next load with both hashes |
| `relationship_note` | owner note about a handle |

## Name and avatar

- Default name: **Mynd** (basis `default`).
- Owner-set: `mynd soul name "…"`, or `session.set_name(…)`.
  Basis `owner`; the previous name is recorded in the ledger
  event. Names are 1–64 characters.
- Avatar: deterministic seed data from the instance id —
  `sha256(instance_id)` picks a glyph and a hue (0–359). The
  face renders glyph + hue; anyone holding the instance id
  can recompute the avatar. (The project-level avatar image
  is separate; the per-instance glyph rides alongside it.)

### The self-naming ritual, plainly

`mynd soul name --choose` (or `session.choose_name()`) runs
a deterministic ritual, **not** a preference claim:

```
seed = sha256(instance_id + ":" + ledger_head_hash)
name = NAME_POOL[int(seed[:16], 16) % len(NAME_POOL)]
```

The pool is fixed and published in `rhi_mynd/soul.py`
(`NAME_POOL`). The `soul_named` ledger event carries the
seed hash, pool index, instance id, and ledger head hash, so
anyone can recompute the pick and confirm the name came from
the record at that moment — a name drawn from the instance's
own history by hash, in the only sense a deterministic
system can honestly claim. The basis is "drawn," not chosen:
no preference is asserted. It runs only when the owner
invokes it.

## Commitments

Each commitment is `{id, text, mechanical, enforcement}`.

- **Mechanical** commitments name a real enforcement point in
  code and are behavior-tested (`tests/test_soul.py`
  exercises each hook). Seed mechanical commitments:
  - `cite_or_abstain` — answers cite provenance or abstain
    (`soul.ground_claims`; `api.ask` marks tier/contested/
    stale/source on every hit).
  - `no_canon_without_corroboration` — the rebirth trust
    gate: claim-tier and contested fragments never canonize.
  - `world_content_is_data` — S4 gate + tool source
    attestation (`run_python` is user-source only); language
    proposals are parsed as data.
  - `capability_is_not_initiative` — the Lattice gate
    requires a triggering ledger seq for every crossing.
  - `ledger_every_consequential_act` — `Ledger.append` is
    the single record path; soul mutations ledger.
  - `brain_never_scores_itself` — the trio bridge ships
    `composite_score: null`; no scoring code exists in the
    core.
  - `repetition_is_not_corroboration` — research promotion
    requires ≥2 independent domains or a trusted source;
    search results dedupe by result URL so one page
    surfaced twice never double-counts; model-tier claims
    never corroborate anything (`catalog.py`, `research.py`).
  - `fact_hypothesis_motive_lanes` — answers label every
    claim corroborated / single-source / contested with
    provenance, disagreements lead the answer, and
    unanswerable questions abstain (`catalog.ask_catalog`,
    `soul.ground_claims`).
  - `drift_check_self` — the OCT-1 monitor detects C > T
    and executes rebirth with canon ratification
    (`oct1.py`, `rebirth.py`); coherence delta is available
    as an independent agreement check (`coherence.py`).
  - `admit_and_fix_the_record` — the ledger is append-only
    and hash-chained with a head anchor; no code path edits
    or deletes ledger history (`ledger.py`); demotions,
    rejections, and corrections are new events, never
    rewrites.
- **Stated** (non-mechanical) commitments are intentions:
  recorded, shown in the self-report, `enforcement: null`,
  and never claimed as enforced.

### Editing commitments

Preferred path (ledgered): the API —

```python
session.set_commitments([
    {"id": "cite_or_abstain", "text": "cite or abstain",
     "mechanical": True, "enforcement": "soul.ground_claims"},
    {"text": "be kind", "mechanical": False, "enforcement": None},
])
```

Validation: mechanical commitments **must** name an
enforcement point from the registry of tested hooks
(`ENFORCEMENT_REGISTRY` in `rhi_mynd/soul.py` — each entry
names a real callable) or the edit is refused; an unknown
enforcement name is refused, never counted as enforced.
Non-mechanical commitments have enforcement forced to null.
The edit ledgers `soul_commitment` with the new register's
SHA-256. `commitment_active` and the whoami mechanical count
consider only registry-verified commitments.

Owners may also hand-edit `soul.json` directly — it is their
file. A hand edit takes effect on next load, and at that
load the register's hash is compared against the last
ledgered register hash: on a mismatch the edit is detected
and ledgered immediately as `soul_commitment_external`
(with both hashes), so the record is complete at load time,
not deferred to the next API edit. A hand-edited mechanical
commitment naming no registry hook is demoted to a stated
commitment at load, and the demotion is recorded in that
event. Since v1.6.0 the demotion is also persisted:
`soul.json` is written back with the demoted register, so
the same external edit is ledgered exactly once across
reloads (in v1.5.4 the file kept the fake hook and every
load re-ledgered the edit). The ledger entry remains the
record of the edit; hand edits stay tamper-evident, not
tamper-proof — the file holder is owner-equivalent.

`mynd soul commitments` lists the register with enforcement
points. `session.commitment_active(id)` reports whether a
mechanical commitment is present (answering paths consult
it; `session.ground_claims(claims)` is the cite-or-abstain
hook itself).

## whoami — field definitions

`session.whoami()` returns `{"report": {...}, "text": str}`;
`mynd whoami` prints the text (`--json` for the report);
MCP `mynd_whoami` returns both. Definitions are exact so
anyone can recompute them from the ledger file:

- **age.pulses** — `tick` events + `input` events whose kind
  does not start with `loop:` (loop emissions happen inside a
  pulse; they are not pulses).
- **age.age_days** — (last ledger timestamp − first ledger
  timestamp) / 86400, rounded to 6 decimals.
- **canons.top** — canons sorted by survivals descending,
  hash ascending, first 5.
- **rebirths** — `rebirth_complete` events.
- **claims.promoted** — distinct hashes in `claim_promoted`
  events. **claims.contested_now** — fragments currently at
  claim tier and contested. **claims.claims_now** — fragments
  currently at claim tier.
- **sources_trusted** — per-domain corroboration statistics
  (claims, corroborated, contested, fetch outcomes), sorted
  by corroborated desc, claims desc, contested asc, domain.
- **goals** — live SOAR active goals.
- **open_unknowns.research_goals_open** — research goals
  reconstructed from `research_goal` / `research_goal_done` /
  `research_goal_failed` events with status open.
  **weak_hit_topics** — distinct queries in `weak_hit`
  events, with counts.
- **interlocutors** (v1.6.0 rename of relationships —
  handles are caller-supplied, so the record is interaction
  history, not a verified relationship; `relationships`
  remains as a compatibility alias) — handles with
  interaction counts; interactions are person `input`
  events (owner/host kinds), `host_query` events (handle
  `host`), and `mcp_serve_request` events (handle
  `mcp:<client>`). Input kinds `host:<name>` map to handle
  `<name>`; owner notes normalize the same way, so a note
  about `host:bryan` lands on the `bryan` record. Each
  record carries last-seen and per-question outcomes
  (asked/answered/abstained with seqs) from `thread_turn`
  events; handles known only through thread turns get
  their own record.
- **memory_depth** (v1.6.0) — error memory (corrections
  from contest/demotion/rejection/owner-correction events
  and claim-hash diffs, each with its seq), prospective
  memory (open goals + promised teachings from
  `teaching_promised` events, fulfilled by a later
  teaching covering the topic), and the rebirth narrative
  (founding + per-rebirth canon counts, seq-mapped).
  Self-diff snapshots (`self_snapshot`) hash a self
  summary so later change is measurable. Every memory
  claim traces to ledger seqs — commitment
  `memory_traces_to_ledger`, enforced by
  `presence.build_digest` / `Soul.interlocutors` and
  tested in `tests/test_v160_presence.py`.
- **origin.lineage_depth** — 0 for a founding instance, 1
  when a parent is recorded in this home. Deeper ancestry
  lives in ancestors' homes; the report claims only the
  recorded link.
- **commitments.sha256** — SHA-256 over the canonical
  commitments JSON; matches the last `soul_commitment`
  ledger event after any API edit.

Grounding is enforced by test: `tests/test_soul.py`
recomputes these fields from the ledger file and memory
directly (not via soul helpers) and fails on any mismatch.
The C12 conformance suite carries the same check as
`whoami_grounding`.

**Pruning invariant (stated guarantee):** retention decay
and consolidation pruning never remove ledger evidence
needed to verify a surviving claim. Pruning archives
fragments; the ledger is append-only and its entries are
never deleted, so every surviving claim or canon keeps its
evidence chain. This is enforced by the claims-versus-
enforcement test suite
(`tests/test_claims_enforcement_security.py`), which runs
aggressive decay/pruning cycles and re-verifies every
surviving claim against the ledger.

## Surfaces

| Surface | Calls |
|---|---|
| CLI | `mynd soul [--json]`, `mynd soul name "<name>"`, `mynd soul name --choose`, `mynd soul commitments`, `mynd whoami [--json]` |
| API | `session.soul()`, `session.whoami()`, `session.set_name(name)`, `session.choose_name()`, `session.set_commitments(list)`, `session.add_relationship_note(handle, note)`, `session.ground_claims(claims)` |
| MCP | `mynd_whoami` (read-only) |
| Module | `rhi_mynd.soul.Soul`, `ground_claims`, `avatar_for`, `NAME_POOL` |

## Founding teachings

The seed commitments include the method this mind was raised
on — the discipline its maker, Bryan L Buhrman, taught the
collaborator who built it: truth over narrative, fact /
hypothesis / motive in separate lanes, repetition is not
corroboration, labels are translation tools not cages,
admit errors and fix the record in the open, drift-check
yourself instead of defending a spiral, elicit thinking
rather than perform certainty, and care without carrying
people. These are commitments about *how to think*, not
positions to parrot: where code enforces them they are
mechanical and tested; where it does not, they are stated
intentions. A mind carrying them can disagree with its
maker on evidence. That is the point — a real mind, not a
bias bot.
