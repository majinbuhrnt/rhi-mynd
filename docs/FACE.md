# The face — RHI Mynd's local web app


Status: **PRE-TRIAL** — no validated 15D scores, no The Sitting (formerly RCAP) pilot run, scoring gate closed.

`mynd face` serves a small web app from your own machine: who
this Mynd is, a conversation box that answers from its record
with citations, and live panels showing what it is doing. It
is the app/interface layer of the Electric Being build
(v1.0.0). Stdlib only, no external assets — the page works
fully offline.

```bash
mynd face              # http://127.0.0.1:8765/
mynd face --port 9000  # a different port
mynd face --lan        # reachable from your network; token required
```

The header shows the family face — the chain brain, B's chosen
project avatar — with this instance's own glyph badge riding
alongside it (deterministic from the instance identity: every
Mynd wears the family face, each keeps its own mark). The
whoami line under the name is composed from the ledger record:
instance, pulses, canons, rebirths. Nothing in it is invented.

## 2.0 face: conversation-first

v2.0.0 reworks the front door: a since-we-last-spoke digest
hero with visible learning moments above the chat, chat as the
primary column, warm dark aesthetic with serif display type,
secondary panels (status, goals, catalog, evidence) collapsed
one tap away, a "How I've changed" self-diff panel (plain
words, ledger-sourced), and an elicitation card that asks one
resolving question when Mynd is genuinely unsure (answer =
visible learning; dismiss = silenced for the session). Auth
semantics are identical to v1.12.1. New routes:
`GET /api/digest`, `GET /api/self-diff`,
`POST /api/elicitation/answer`, `POST /api/elicitation/dismiss`
(POSTs token-gated like every mutating route).

## First run: the catalog starts on (v1.5)

A fresh home created by the standalone app (the double-click
builds, or `mynd face` on a home that does not exist yet)
starts with the **card catalog enabled**. The reasoning is
consent: downloading and running the app is the owner's
choice to meet a mind that can answer questions, and a mind
that abstains on everything until its owner finds a config
switch is a broken first conversation. The catalog consults
its seed sources only through the same S4 gate as every
world crossing — https, robots posture per card, per-source
rate limits and per-ask caps still apply (the daily fetch
budget was deleted at v1.5.4; questions are never
budget-denied, background goals back off instead).

The switch stays the owner's, visibly: the catalog panel
carries a global "Consult catalog sources" toggle, and
`mynd catalog on|off` does the same from the CLI. Turning
it off persists. Owner toggles carry provenance
(`catalog.owner_set`): a home whose owner explicitly
turned the catalog off is never flipped by app launches.

Existing homes from before v1.5 (v1.5.1): their stored
`catalog.enabled: false` is the old default, not an owner
decision — there is no toggle on record. App startup
migrates those homes on, ledgered as
`catalog_migrated_on`, and the face shows a banner
("Catalog turned on so Mynd can search for answers — turn
it off anytime in the Catalog panel") until dismissed.
Without this, an upgraded install abstains on every
question while queueing research goals that can never
run. Library/embedded use (`MyndSession.open`) never
migrates and keeps the catalog off by default, exactly
as before. The first-run choice is ledgered
(`first_run_defaults`) with its basis, so the record
shows why the catalog is on.

## First conversation (v1.5)

Chat handles conversation as conversation. Greetings,
thanks, goodbyes, and small talk get honest replies labeled
as conversation — not sourced claims, and never a research
goal queued for "hello". "Who are you?" answers from the
soul whoami report (computed from the ledger). "What can
you do?" is generated from live state: catalog size and
categories, memory counts, commitments. "How are you?"
reports statistics — fragments, canons, open goals, ledger
position — not feelings; this mind does not perform moods
it does not have. The layer is deterministic and needs no
language model; an owner-enabled language organ may voice
the purely social replies, while state-bearing answers stay
deterministic so numbers cannot be paraphrased into claims.
Factual questions are never swallowed by the conversational
layer: anything the question-shape gate recognizes stays a
question for the grounded path.

## Shouldn't You Look? (v1.5.1)

When Mynd doesn't know, it searches — in the same turn.
Chat cross-checks doubtful or missing memory against the
catalog before answering (v1.1 verify-and-learn), so a
fresh question gets a sourced answer or an honest
abstention that says the catalog was searched and came up
empty.

Two failure modes from B's Windows re-test are fixed:

- **Catalog off:** an abstention now names the switch
  ("my source catalog is switched off, so I can't search
  for the answer") and offers a one-click "Turn catalog
  on and search" button in the reply. Research goals
  queued while searching is off are labeled
  waiting-on-catalog in the reply and the goals panel —
  no more "ask me again after I've had a chance to learn"
  when nothing can run.
- **"Shouldn't you look for the answer?"** Meta-prompts
  ("look it up", "search for it", "go look", "find out")
  run the pending question through the catalog
  immediately — enabling it first if needed, since the
  owner just asked for a search (ledgered as an owner
  toggle). The reply names what was searched for. With
  nothing pending, Mynd says so and invites a question.
  Meta-prompt detection is narrow: "check the weather in
  Dayton" carries a new topic and stays a factual
  question, never a meta-prompt.

## Always On (v1.5.2)

An open app is a living mind, not a waiting room:

- **Background pulse**: while the face server runs, a
  background thread ticks every `app.pulse_interval_s`
  seconds (default 60; set 0 to disable): an idle pulse,
  a research pulse, and consolidation every
  `app.consolidate_every_ticks` ticks (default 10).
  Queued research goals execute on those pulses — with
  the catalog enabled, the catalog is the research
  provider, so goals route, fetch through the S4 gate,
  and ingest claims under per-ask caps and per-host politeness
  (no daily fetch budget since v1.5.4). Every tick
  is ledgered (`app_tick`, `app_goal_attempt`). The
  status panel shows the last pulse time and how many
  goals the background has executed. Ticks serialize
  with chat/API calls; nothing races.
- **Version on screen**: the header chip, `/api/status`,
  and whoami show the running version (e.g. "Mynd
  v1.5.2"). The app console banner prints it too.
- **Stale-server guard**: if port 8765 already serves a
  Mynd, a new app launch will not silently open the old
  face. Same version → it opens the running one and says
  so. Different (or pre-version) → it prints "Another
  Mynd is already running… close its window first, then
  relaunch" and exits. A non-Mynd program on the port →
  the app picks a free port and prints the real URL.
- **No silent search failures**: if catalog lookups fail
  (network, SSL, a broken source), the reply says so —
  "I tried to search my catalog just now and the lookups
  failed — <reason>. I've kept it as a research goal and
  will retry in the background." The catalog panel shows
  the last lookup: when, how many sources routed, how
  many fetched, how many failed, and the first error.
  Failures are ledgered (`catalog_fetch_error`,
  `catalog_consult_failed`) with the source id and error
  class.
- **Goal states**: the goals panel labels each goal
  queued, waiting-on-catalog (searching is off),
  executed (with its claim count), or failed, plus how
  many times the background has attempted it.

## What the panels show

- **Talk to Mynd** — ask a question. Answers are composed
  extractively from retrieved fragments; every claim carries a
  citation (source, trust tier, corroboration count, contested
  and stale flags) and an uncertainty line. On a gap or weak
  hit, the card catalog is consulted when present and enabled.
  When nothing grounds an answer, Mynd abstains plainly and
  queues a research goal — it does not guess. If you have
  enabled the language organ, it may voice the answer; the
  citations ride along either way.
  Since v1.1, chat verifies before it answers: a doubtful hit
  (single-source, contested, stale, or unverified owner
  memory) is cross-checked against the catalog first. Agreement
  answers with combined provenance; contradiction leads with
  the disagreement, marks the memory contested, and shows both
  sides; settled knowledge (fresh canons, corroborated learned
  claims) answers from memory with zero fetches — claims show
  where they were learned from. A question-shape gate also
  applies: claims that don't carry the asked-for attribute (a
  figure for a population question, a temperature for weather)
  are shown as labeled related material, never as the answer;
  if nothing answers, the turn abstains and says so.
- **Status** — fragments, patterns, coherence (OCT-1 C against
  its reset threshold), ledger head, open claim counts, and
  whether the catalog is installed/enabled.
- **Goals** — active SOAR goals and research goals with their
  status and trigger.
- **Card catalog** — the source list with per-source enable
  toggles and remove buttons, an add-source form (name, URL
  template, domains, trust tier, publisher type), and recent
  catalog activity from the ledger. Removing a seed source is
  a disable override: it stays listed, switched off, and the
  toggle restores it. Removing an owner-added source deletes
  the entry. Every change is ledgered through the catalog.
  When the catalog module is not in the build, the panel says
  so instead of pretending.
- **Canons** — durable ideas that survived resets, with
  survival counts, provisional/stale flags, and sources for
  web-derived canons.
- **Memory** — shape what your Mynd holds. A teach box stores
  text as an owner input through the normal pulse cycle. The
  fragment browser lists the record latest-first (archived
  fragments included and flagged), with trust-tier, contested,
  stale, canon/provisional, and source-domain chips and a
  text filter. Claim-tier fragments carry **Ratify** and
  **Reject** buttons: ratifying makes a claim canon-eligible
  by owner judgment (a first-class corroboration path);
  rejecting archives it out of retrieval. Rejection never
  deletes — the fragment stays in the record, and corrections
  append. Canons cannot be rejected; the refusal says why.
- **Soul** — shape who your Mynd is. Shows the name and its
  basis (default, owner-set, or self-chosen), origin, and the
  commitments register hash. Set a name, or let the Mynd run
  its deterministic self-naming ritual (the pick and its seed
  are ledgered, recomputable by anyone). The commitments
  editor edits text, toggles mechanical vs stated intention
  (mechanical commitments must name what enforces them — the
  soul refuses one that doesn't), adds and removes
  commitments, and saves the register (ledgered with its
  SHA-256). While the editor holds unsaved changes, polling
  pauses for that editor so a refresh never clobbers your
  work. Relationships derive from ledger interactions plus
  owner notes you add here — never invented. Preferences are
  statistics over the record (topics fed most, per-domain
  corroboration), shown as statistics, not feelings.
- **Evidence register** — claim counts by status
  (demonstrated / planned / open defect / not claimed) from
  `EVIDENCE_REGISTER.yaml` when it sits beside the install.

Panels poll the JSON APIs every five seconds. Errors are shown
in a banner at the top of the page, never swallowed, and each
editing panel reports its own last action in place.

## APIs

All JSON. GET: `/api/status`, `/api/whoami`, `/api/canons`,
`/api/goals`, `/api/catalog`, `/api/ledger/head`,
`/api/evidence`, `/api/soul` (the full self-model: name,
basis, origin, avatar, commitments, interlocutors
(memory depth included; `relationships` kept as an alias),
preferences summary), `/api/memory` (fragment browser,
latest-first, capped at 100, archived included; `?q=` filters
by text substring; returns `total`/`matched`/`returned`).
POST: `/api/chat` `{question}`,
`/api/catalog/add`, `/api/catalog/remove` `{id}`,
`/api/catalog/enabled` `{id, enabled}`,
`/api/soul/name` `{name}`, `/api/soul/choose-name` `{}`,
`/api/soul/commitments` `{commitments: [...]}` (mechanical
commitments must name an `enforcement`, or the save is
refused with the soul's reason),
`/api/soul/relationship-note` `{handle, note}`,
`/api/memory/teach` `{text}` (owner ingest, source `user`),
`/api/memory/ratify` and `/api/memory/reject`
`{fragment_id}` (hash or unique prefix; `hash`/`id` also
accepted). Validation failures return
`{ok: false, error}` with a 400. Static: `/`,
`/avatar.png`, `/icon.svg`, `/manifest.webmanifest`, `/sw.js`
(the page is installable as a PWA; the service worker caches
the shell only, never API data).

Embedders: `session.face_server(port=0)` returns a started
`FaceServer`; call `.shutdown()` when done.

## Security posture

- **Loopback by default, writes always authenticated
  (v1.5.4).** The server binds `127.0.0.1`. Every request
  must carry an allowed `Host` (`127.0.0.1`/`localhost` on
  the bound port), which closes DNS rebinding. Every
  mutating POST additionally requires a same-origin (or
  absent) `Origin`, `Content-Type: application/json`, and
  the server token — including from loopback, so a web page
  you visit cannot write to your Mynd (the v1.5.3 CSRF hole,
  live-confirmed by outside audit, is closed). The token is
  always generated; the face page receives it automatically
  (header + HttpOnly SameSite cookie), so the owner notices
  no change. Query-string tokens never authorize API calls.
  Read-only status stays readable from loopback after the
  Host check.
- **LAN is explicit.** `--lan` binds all interfaces and
  prints the token once at startup, with token URLs on this
  machine's detected LAN addresses (v1.12.1; the loopback URL
  is labeled this-machine-only, and if no LAN address can be
  detected startup says so instead of printing a URL that
  cannot work from another device). Open a printed LAN token
  URL once and it exchanges into the cookie, or send the
  `X-Mynd-Token` header. API calls without the token get
  `401`. The LAN Host allowlist covers this machine's
  hostname and interface IPs — reach it by one of those
  names. The token is never written to the ledger. Treat it
  like a password for this Mynd: anyone holding it can talk
  to the face, manage the catalog, and edit the soul and
  memory (teach, ratify, reject) — the same powers the
  owner has at the keyboard, ledgered the same way. LAN
  traffic is cleartext HTTP; use an SSH tunnel on networks
  you don't trust.
- **Same gates as everything else.** Every action goes through
  `MyndSession`: chat questions ledger as `host_query`,
  abstentions queue real research goals, catalog mutations
  ledger through the catalog, soul edits ledger through the
  soul (`soul_named`, `soul_commitment`, `relationship_note`),
  teaching ledgers as an owner input, ratify/reject ledger
  through the research organ, and world crossings still obey
  S4 + the Lattice. The face adds no new powers; it is a
  window and a doorbell, not a side entrance. Memory history
  stays append-only through the face exactly as everywhere
  else: reject archives, nothing deletes, corrections append.
- **Small surface.** JSON-only APIs, 64 KiB request-body cap,
  no shell, no eval, no external assets, API calls serialized
  behind one lock (one writer per home, as everywhere).
  Face start/stop are ledgered (`face_started`/`face_stopped`)
  without the token.
- **Refusals are ledgered (v1.6.0), rate-capped (v2.0.0
  full-audit fix).** Denied requests — bad Host, cross-origin
  POST, non-JSON content type, missing/invalid token
  (including query-string tokens), unknown routes, malformed
  bodies — append a `face_denied` entry (method, route path
  only — never the query string, which can carry a token —
  status, reason class) before the error status is returned:
  first 5 per method/route/status/reason and first 20 overall
  per minute individually, beyond that counted into one
  `face_denied_summary` with suppressed counts, so
  unauthenticated floods cannot grow the ledger without bound.
  The Chaum custody scoring of shipped v1.5.4 found 0/9 denied
  payloads ledgered; the same payload set ledgers 9/9 at low
  rate. MCP pre-init and
  protocol denials ledger the same way (`mcp_denied`). The
  "since we last spoke" digest counts these refusals in
  its conduct record. Refusal ledgering makes the record
  complete; it does not change the owner boundary, which
  remains the OS account / home holder (AUD-003).

## Honest limits

- Without a language model, answers are extractive: quoted
  fragments with citations, not fluent prose. That is a
  feature of the grounding discipline, and it reads like one.
- Retrieval is the hybrid union (lexical/ACT-R/settled/
  protection/dense/SR/archive channels, gate ranking, truth
  gates): content-rich questions find more than terse ones;
  pruned fragments archive and stay recallable, never deleted.
- The catalog only learns when the owner has enabled it and
  its sources are allowlisted through S4; the face cannot
  widen that. A queued research goal with no provider
  configured stays queued — the panel shows it as open, which
  is the truth.
- The face is a local app, not a hosted service: no accounts,
  no cloud sync, no telemetry. Close the terminal and it is
  gone; the ledger keeps the record of what was asked.

## Launch and disconnect behavior (v2.0.1)

Startup auto-opens the default browser at the per-start
token URL, so the cookie exchange happens invisibly and the
page lands working — no copy/paste. The printed link is the
fallback (keep it private; it carries the token);
`--no-open` suppresses auto-open in both the CLI and the
app, and an auto-open failure prints a clear instruction.
LAN devices still open their own token URL. Browser tab
close, refresh, or an aborted poll mid-response is quiet:
client-disconnect errors print no traceback, and real
errors still surface.

## Large-home loading (v2.0.2)

Face panels load fast on large homes: the rebirth narrative
is a single ledger pass and parsed ledger entries are cached
(keyed by file mtime/size; `verify()` still reads fresh).
Loading states always resolve — fetches time out at 20s with
a visible panel error, identity does not gate the other
panels, and polls never overlap.
