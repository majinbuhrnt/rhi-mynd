# The face — RHI Mynd's local web app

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
- **Evidence register** — claim counts by status
  (demonstrated / planned / open defect / not claimed) from
  `EVIDENCE_REGISTER.yaml` when it sits beside the install.

Panels poll the JSON APIs every five seconds. Errors are shown
in a banner at the top of the page, never swallowed.

## APIs

All JSON. GET: `/api/status`, `/api/whoami`, `/api/canons`,
`/api/goals`, `/api/catalog`, `/api/ledger/head`,
`/api/evidence`. POST: `/api/chat` `{question}`,
`/api/catalog/add`, `/api/catalog/remove` `{id}`,
`/api/catalog/enabled` `{id, enabled}`. Static: `/`,
`/avatar.png`, `/icon.svg`, `/manifest.webmanifest`, `/sw.js`
(the page is installable as a PWA; the service worker caches
the shell only, never API data).

Embedders: `session.face_server(port=0)` returns a started
`FaceServer`; call `.shutdown()` when done.

## Security posture

- **Loopback by default.** The server binds `127.0.0.1` and
  needs no token from your own machine. Nothing is reachable
  from the network until you ask for it.
- **LAN is explicit.** `--lan` binds all interfaces and
  generates a token (printed once at startup; open
  `/?token=...` or send the `X-Mynd-Token` header). API calls
  from non-loopback addresses without the token get `401`.
  The token is never written to the ledger. Treat it like a
  password for this Mynd: anyone holding it can talk to the
  face and manage the catalog.
- **Same gates as everything else.** Every action goes through
  `MyndSession`: chat questions ledger as `host_query`,
  abstentions queue real research goals, catalog mutations
  ledger through the catalog, and world crossings still obey
  S4 + the Lattice. The face adds no new powers; it is a
  window and a doorbell, not a side entrance.
- **Small surface.** JSON-only APIs, 64 KiB request-body cap,
  no shell, no eval, no external assets, API calls serialized
  behind one lock (one writer per home, as everywhere).
  Face start/stop are ledgered (`face_started`/`face_stopped`)
  without the token.

## Honest limits

- Without a language model, answers are extractive: quoted
  fragments with citations, not fluent prose. That is a
  feature of the grounding discipline, and it reads like one.
- Retrieval is ACT-R over memory: content-rich questions find
  more than terse ones, and old memories fade by design.
- The catalog only learns when the owner has enabled it and
  its sources are allowlisted through S4; the face cannot
  widen that. A queued research goal with no provider
  configured stays queued — the panel shows it as open, which
  is the truth.
- The face is a local app, not a hosted service: no accounts,
  no cloud sync, no telemetry. Close the terminal and it is
  gone; the ledger keeps the record of what was asked.
