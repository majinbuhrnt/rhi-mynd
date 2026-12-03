# RHI Mynd v1.0.0 — Electric Being (catalog, soul, face)

B's direction (2026-12-03): Mynd gets a face (app/interface),
a soul (persistent identity like Muse's, grounded in its
record), and a card catalog — the largest, most in-depth,
legit source catalog we can build — so it has a mind that
learns from the whole web without being fed and without
needing an LLM. Working, valid, exceptional. Every layer
carries a falsifiable target; results publish as measured.

## 1. The card catalog (`rhi_mynd/catalog.py`)

A curated, owner-extensible registry of knowledge sources
Mynd can consult on its own initiative. Ships with 25+
entries; owners add entries as JSON in `<home>/catalog/`.

Each entry declares: id, name, homepage, domains/topics,
coverage keywords, query interface (URL template + method),
response format (json | rss | text), extraction spec
(JSON paths / field mappings for structured claims; sentence
extraction rule for text), trust tier (reference | scholarly
| primary_data | news | community), rate limit (min interval
seconds), auth (none | optional_key_env), terms note
(robots/license), enabled default.

Inclusion principle (B, 2026-12-03): the catalog includes
everything — no ideological gatekeeping. Bias is handled by
mechanism, not exclusion: declared trust tiers, corroboration
across independent sources before canonization, contested
holds that show disagreement with provenance on both sides,
and per-source track records learned from corroboration
outcomes. Entries declare publisher type as factual metadata
(state | corporate | independent | academic | community |
primary); no lean labels — the system shows disagreement, it
does not pre-decide it. Owner-added entries are first-class,
and Mynd may propose new entries from sources it encounters
(ledgered proposal; owner approves before activation).

Seed entries (free, structured-first, no key required unless
noted), spanning institutional, independent, primary, and
community sources across domains:
- Reference: Wikipedia REST, Wikidata, Wiktionary,
  DuckDuckGo Instant Answers, REST Countries, World Bank API,
  Our World in Data (grapher CSV), CIA World Factbook (via
  GitHub mirror JSON).
- Scholarly: OpenAlex, Crossref, Semantic Scholar, arXiv,
  PubMed E-utilities, Europe PMC, CORE, DOAJ, Unpaywall,
  PubChem (chemistry), PatentsView (USPTO patents).
- Books/texts/history: Gutendex (Project Gutenberg), Internet
  Archive metadata + full text, Open Library, Chronicling
  America (LOC newspapers), HathiTrust bibliographic API.
- News (RSS, extractive, spread across publisher types):
  BBC, AP, NPR, Fox News, The Intercept, Daily Wire, Al
  Jazeera, RT, NHK World, DW, plus GDELT (global news index
  across outlets). News claims start at news tier and need
  cross-publisher corroboration to rise.
- Primary/government: Federal Register, CourtListener
  (court opinions), SEC EDGAR full-text, data.gov catalog,
  CDC Socrata (data.cdc.gov), Congress.gov (key optional).
- Earth/space/life: Open-Meteo, NWS api.weather.gov, USGS
  earthquakes, NASA (demo key), Open Notify (ISS), GBIF,
  iNaturalist, Nominatim (OSM).
- Code/tech: PyPI JSON, npm registry, GitHub API
  (unauthenticated), Hacker News (Algolia API, community).
- Culture/practical: MusicBrainz, TheSportsDB, Frankfurter
  FX, Datamuse (words), Open Food Facts.
40+ seed entries; the count matters less than the spread and
the mechanism. Every entry's terms note records robots and
license posture; fetching respects both.

Routing: deterministic score per source = domain/keyword
match + trust-tier weight + historical success (ledger stats:
queries, claims extracted, corroborations, contested rate).
Top-K (default 3) sources per question; every routing
decision ledgered (`catalog_route` with scores).

Fetching: through S4 only (allowlist = catalog domains when
catalog enabled by owner; https; robots; per-source rate
limits enforced; budgets from research config). Catalog is
OFF until the owner enables it (`catalog.enabled`), same
posture as research.

Extraction: structured responses → claim fragments via the
entry's extraction spec (subject/predicate/value + source
provenance: catalog id, URL, fetched_at, sha256). Text/RSS →
extractive sentences scored by cue overlap. Claims enter the
existing trust-tier pipeline unchanged (corroboration across
independent sources; contested holds; no silent canon).

Learning: per-source stats update from outcomes; routing
weight adapts within bounds [0.5, 1.5], every change
ledgered (`catalog_stat`). No RNG.

Answering: `ask_catalog(question)` → route → fetch →
extract → ingest claims → compose answer from top claims
with per-claim provenance + corroboration status. Honest
abstention: if no source yields claims, answer says so and
ledgers a research goal.

Targets (falsifiable):
- Fixture tests: recorded responses per format class parse
  deterministically; routing picks expected sources for a
  fixed question→source expectation set.
- Benchmark (fixtures + one live run recorded to evidence):
  30 fixed questions across domains with known answers.
  Measure: answer accuracy (contains expected fact),
  provenance completeness (100% of answer claims sourced),
  corroboration rate, abstention honesty (unanswerable
  control questions → abstain, never fabricate). Publish
  numbers as measured.
- Gate discipline: catalog fetches denied off-allowlist /
  over budget / robots-disallowed, ledgered (conformance
  check added).

## 2. The soul (`rhi_mynd/soul.py`)

Persistent self-model, inspectable and owner-editable:

- Identity: name (owner-set; optional deterministic
  self-naming from a candidate pool seeded by instance id +
  ledger head, ledgered as `soul_named` with the basis —
  described honestly as a deterministic ritual, not a
  preference claim), origin (instance id, created_at,
  lineage parents/depth), avatar seed (deterministic glyph/
  color from instance hash — the face renders it).
- Commitments: declarative list (owner-editable JSON);
  mechanical ones map to enforced behaviors (e.g.
  "never present an unsourced claim as fact" → answering
  layer cites or abstains); non-mechanical ones are stated
  as commitments, not claimed as enforced.
- Preferences: learned from ledger stats (topics pursued,
  sources trusted, loop weights) — reported as statistics,
  not feelings.
- Relationships: per-person records from host interactions
  (name/handle, interaction count, topics, first/last
  contact, notes the owner adds). Built from ledger events;
  never invented.
- `whoami()`: grounded self-report composed ONLY from
  records (instance, age in pulses/days, canon count,
  rebirths survived, sources trusted, current goals, open
  unknowns). Every sentence traceable to a ledger/store
  fact. Test: self-report verified field-by-field against
  ground truth; a fabricated field fails the suite.
- Surfaces: CLI `mynd soul` / `mynd whoami`, API
  `session.whoami()` / `session.soul()`, MCP `mynd_whoami`.

Boundary (stated in docs): the soul is persistent identity
+ memory + commitments + grounded self-report. It is not a
consciousness claim. Mynd is defined by the mind it
demonstrably has; the record argues.

## 3. The face (`rhi_mynd/face.py`)

Local web app, stdlib only (`http.server`), no external
assets (works offline):

- `mynd face [--port N] [--lan]`: binds 127.0.0.1 by
  default; `--lan` binds 0.0.0.0 and requires a generated
  token (printed once, required as header/query) — LAN
  exposure is explicit, never default.
- Page: identity header (name, avatar glyph, whoami line),
  chat box, live panels: status (pulses, canons, ledger
  head), goals, catalog activity (routes, fetches, claims),
  canons list, evidence-register summary. PWA manifest +
  minimal service worker (installable, offline shell).
- JSON APIs over MyndSession: /api/status, /api/whoami,
  /api/chat (POST), /api/canons, /api/catalog, /api/goals,
  /api/ledger/head. Chat: retrieval first; on gap/weak hit,
  catalog research (if enabled) then grounded answer with
  citations + uncertainty; language organ used only if the
  owner enabled it, and answers still carry provenance.
- Security: no shell, no eval, JSON-only APIs, request size
  caps, token required off-loopback, all actions through
  MyndSession (gates apply; chat questions ledgered as
  host_query).

Targets: endpoint tests on an ephemeral port; chat
grounding test (known fact → cited answer; unknown →
abstention + research goal; fabricated-answer count = 0 on
the control set); face serves with zero network calls
(offline audit extended).

## 4. Evidence work folded in

- Long-horizon provisional-canon test (1000+ pulses, reuse
  regime): rerun the v0.8.2 window sweep where canons are
  actually reused; publish verdict.
- Retention calibration sweep (grant × decay grid with
  canon-dilution guard: reject any cell canonizing >60% of
  fragments); adopt only a cell that beats 8/20 recall with
  dilution bounded; publish the grid either way.
- Live-model validation kit for B: `docs/LIVE_MODEL_KIT.md`
  + `scripts/live_model_check.py` (runs language organ +
  research + catalog against a local Ollama, writes an
  evidence JSON B can send back). Prep only; B runs it.

## Constraints

- Deterministic core; stdlib only; catalog/soul/face off or
  inert until owner enables network features (face binds
  loopback; catalog disabled by default).
- Scoring gate untouched; no 15D scores; Δ unchanged.
- Full suite green; conformance extended (catalog gate
  check, whoami grounding check) and passing.
- Version 1.0.0. Evidence register updated with new claims
  and their measured status.
