# The Card Catalog — Mynd's sources for the world

The card catalog is how Mynd knows things it was never told. It is a
directory of knowledge sources — reference works, scholarly indexes,
news feeds, primary government data, weather and earthquake feeds,
package registries, book archives, search engines, and optionally
other AIs — each described by a small JSON "card": where to ask, how
to read the answer, how much to trust it, and what its terms are.

When you ask a question, Mynd routes it to the best-matching cards,
fetches through the same S4 world gate as every other crossing,
extracts claims with provenance, runs them through the research
trust pipeline, and composes an answer whose every claim names its
source — or abstains plainly when no source yields a relevant claim.
Nothing enters memory as fact on one source's say-so.

The catalog is **off by default**. Turning it on is the owner's
explicit choice, because it means questions leave the machine.

## The inclusion principle

**v1.5 expansion:** 15 cards added (82 total, 75 enabled),
emphasizing primary data and archives — data.gov.uk and Open
Canada catalogs, NASA Image Library, BLS unemployment, UK
National Archives, OBIS marine occurrences, Paleobiology
Database, ChEMBL, UniProt, openFDA drug labels,
ClinicalTrials.gov, Ensembl, ONS datasets, Open-Meteo air
quality. Every new card was live-probed through the real
catalog gate before shipping (evidence in
`evidence/catalog_expansion_v150.json`). One card, the Art
Institute of Chicago, ships **disabled**: its API returned a
Cloudflare bot-check (HTTP 403) from the build sandbox; the
reason is on the card, and owners can enable it and test
from their own network.

**Breadth over gatekeeping.** The catalog includes sources across
the whole range of publishers — state broadcasters and independent
outlets, corporate wires and community wikis, primary government
records and aggregators. Bias is handled by *trust tiers,
cross-source corroboration, contested holds, and provenance* —
never by exclusion.

Each card carries a `publisher_type` (`state`, `corporate`,
`independent`, `academic`, `community`, `primary`). That is factual
metadata about *who publishes the source* — the same kind of fact as
its URL. There are no lean labels, no political scores, no
"reliable/unreliable" stamps baked into the catalog. Whether a
claim is believed is decided per claim, by evidence: do independent
sources agree, does canon contradict it, has the owner ratified the
source? A state broadcaster's weather report and an independent
blog's weather report go through exactly the same machinery.

The owner can add any source and remove any source (see
[Add or remove a source](#add-or-remove-a-source)). The seed catalog
is a starting point, not a canon.

## How a question flows

```
question
  -> route      deterministic score per card; top-K selected; ledgered
  -> fetch      S4 gate: allowlist + https + initiative + robots.txt
                + per-source rate limits + budgets; denials ledgered
  -> extract    JSON paths / RSS sentences / text sentences / CSV rows
                -> claims {subject, predicate, value} + provenance
  -> trust      research pipeline: corroboration across independent
                domains promotes; canon conflicts contest; the rest
                stay uncorroborated claims
  -> shape      question-shape gate (v1.1): a claim must carry the
                asked-for attribute bound to the asked-about
                entity, or it is related material, not an answer
  -> entity     same-name disambiguation (v1.2): defunct namesakes
                and qualified variants demote; genuine ambiguity
                is named, never silently resolved
  -> answer     relevant, shape-passing claims ordered by
                corroboration x relevance, disagreements leading,
                each marked corroborated / single-source /
                contested with its source named — or a plain
                abstention
```

### Question-shape gating (v1.1)

Token overlap is not answering. The 2026-12-03 audit found the
catalog's remaining failure family: when primary sources fail to
fetch, fallback claims share tokens with the question and answer
*adjacently* — Atlantis-myth text for a population question,
geocode-only claims (a place name and coordinates) for a weather
question. Sourced, cited, and wrong in substance.

The shape gate (`rhi_mynd/shape.py`, stdlib only, no model)
classifies the asked-for attribute — person, quantity, date,
place, weather, color, formula, definition, or none — and
requires candidate claims to carry it, bound to the entity the
question names:

- **person**: a person-name span distinct from the entity itself
  (the book title is not its author), or a structured
  author/person value.
- **quantity**: a number, with the named context where the
  question names one (population, version, magnitude, price…).
- **date**: a year, full date, weekday, month, or time.
- **place**: a place span distinct from the entity, or a
  structured capital/location value.
- **weather**: a temperature value, or condition content with
  numeric weather data. Geocode-only claims never satisfy.
- **definition**: the entity mentioned with content beyond
  echoing the question.

Unknown shapes impose no gate. Claims failing the gate are
returned as labeled `related_claims` ("related, does not
answer"); if no claim passes, the answer abstains — "I found
related material, but nothing that answers the quantity asked
for" — and the research goal stays open. Every gate decision is
ledgered (`catalog_shape_gate` with shape, attribute, and
passed/failed counts). Config: `catalog.shape_gating` (default
on). Corroboration and disagreement logic are unchanged for
claims that pass.

Daily-item questions ("astronomy picture of the day",
"today's front page") get a **dated-artifact** shape (v1.2):
a claim answers only if it carries a specific calendar date
inside the asked window (today, with a two-day grace for
publication lag; future dates are never stale). An undated
description of the series — the v1.1.0 NASA APOD residual —
is related material, and a dated-but-old item is counted as
stale in the gate ledger. Generic recency words ("latest",
"right now") deliberately do not trigger the dated gate: a
latest-earthquake answer carries a magnitude, not a date
label.

### Disagreement surfacing (v1.2)

Sources that split on the asked attribute now say so in the
answer's first sentence — including *competing attributions*,
which structured value comparison cannot see. The shape layer
extracts each claim's asserted attribute value (attributed
persons, founding years, quantities with tolerance, capitals
bound to the capital role) and compares across independent
non-model domains:

- A disagreement needs a **conflicting pair**: two claims
  from different domains assigning disjoint values. "Bell
  invented the telephone" vs "Reis invented the telephone"
  conflicts; "Bell invented it; Watson built the receiver"
  does not — Watson is mentioned, not attributed, and
  attribution requires the name to bind to the asked role
  (role verb in the same clause, a byline, or a structured
  author value).
- Quantities agree within 5% relative tolerance; years and
  stray counts in prose are not quantity assertions.
- Sides are ordered primary-tier first and every side names
  its source; participating claims are marked contested.
  Model-tier claims never form a disagreement side alone —
  an AI's dissent is not evidence of a split.
- Structured (subject+predicate) disagreements still work as
  before; the shape pass never double-reports an attribute
  the structured pass already covers. Prose predicates
  (summary/statement/headline) no longer produce structured
  disagreements — different sentences are wording, not
  conflict — and structured values that are subset-related
  ("2024" vs "2024 Jan") count as agreement.

### Entity disambiguation (v1.2)

Same name, different entity: the 1937–41 Cincinnati Bengals
are not the 1968 Bengals, and a film adaptation is not the
novel. After the shape gate, claims are checked for
same-name splits:

- **Founding questions**: claims group by asserted founding
  year. When exactly one candidate is the current entity
  (open lifespan, structured inception, league context) and
  the others are defunct (closed lifespan, folded/defunct
  cues), the current entity answers and defunct-namesake
  claims demote to related material with a note — "A
  different, defunct entity shares this name (formed 1937);
  the answer above is for the current one."
- **Qualified namesakes**: subjects distinguished only by a
  parenthetical qualifier ("Pride & Prejudice (2005 film)")
  demote behind the plain-name entity when it answers. When
  only qualified variants answer and they conflict, the
  ambiguity is surfaced instead of resolved: "Two different
  entities share this name: …" with each candidate's
  sources named, claims marked contested.
- Unrelated subjects that merely mention the entity
  ("Capital punishment in Japan") are ordinary claims, never
  ambiguity candidates. Every demotion and ambiguity is
  ledgered (`catalog_entity_disambiguation`,
  `catalog_ambiguity`).

### Answer composition (v1.2)

Passing claims order by corroboration × relevance with a
primary-tier boost: corroborated before single-source before
contested, attribute-bearing claims (the formula, the
figure) above topic discussion, primary-data sources above
community ones on conflict. Title-like claims — a headline
with no sentence content, a claim that is just its own
title, an unpunctuated fragment — sink below every
substantive claim, so the lead sentence is the strongest
substantive assertion, never a collage fragment. Claims
carry a `title_like` flag so hosts can see the judgment.

### Semantic relevance (v1.3)

Embeddings join relevance as an additive, bounded signal —
never a replacement. With `semantic_relevance` on (owner
opt-in; off by default, and off means byte-identical
pre-v1.3 ranking), the session's embedding service scores
each claim against the question, and:

- **Recall**: a claim that fails the lexical relevance
  gate but whose embedding similarity reaches
  `semantic_recall_threshold` (default 0.35) becomes a
  candidate — paraphrased claims ("convert text between
  tongues" answering "translate languages") are no longer
  dropped for missing the question's exact words. The
  numeric guard is absolute: semantics never rescues a
  claim past a numeric mismatch (a 2026 claim still cannot
  answer a 2099 question).
- **Ordering**: within shape-passing claims, a bounded
  term (`semantic_weight`, default 0.15, clamped to
  [0, 0.5], × floored similarity) blends into the
  composition score. It orders near-equals; it cannot
  outvote the corroboration gap or lift a title-like
  claim. Claims carry `semantic_similarity` so hosts can
  see the signal, and the `catalog_shape_gate` ledger
  event records rescues and the embedder id.
- **Answering rank** (memory side): the same signal
  widens answering candidates (paraphrased memories can
  answer) and adds the bounded term to `answer_score`.
  Echo protection is unchanged: at default weight,
  semantics cannot promote a query echo over the fragment
  that answers.

The shape gate remains a hard gate in every mode: a
semantically rescued claim must still carry the asked
attribute bound to the asked entity, or the answer
abstains (the Atlantis control abstains with semantics
on). Routing stays lexical and deterministic — semantics
recalls and orders claims from sources routing already
consulted; a paraphrase that drops every routing keyword
still abstains, and the paraphrase benchmark publishes
that boundary (`routing_boundary` rows).

Measured (evidence/semantic_paraphrase_v130.json, fixed
fixture): answering paraphrase recall@5 goes 2/8 (off) →
5/8 (HashEmbedder) → 8/8 (mock synonym embedder), direct
questions 8/8 in every mode; catalog paraphrase accuracy
3/5 → 3/5 (hash: rescue similarities 0.10–0.17, below
threshold) → 5/5 (mock). The shipped HashEmbedder is
morphological (char n-grams + words), so it buys real
answering recall but little catalog rescue; a
synonym-aware embedder (owner-local Ollama) is where
catalog rescue lands. The mock embedder proves the
wiring; it is not live-model evidence, and live-model
validation stays not_claimed. HashEmbedder similarities
are deterministic; a model embedder is deterministic
only for a fixed model version (vectors across versions
are not comparable — the same-embedder rule keeps
comparisons honest, and the ledger records the embedder
id). Cost is local: one query embedding plus one per
claim/fragment per ask (hash: sub-millisecond each;
Ollama: one local HTTP call per text, bounded by the
claims a single ask extracts).

### Verify-and-learn (v1.1)

The catalog also verifies memory. In face chat (and
`MyndSession.ask_verified`), a doubtful top hit — single-source
claim, contested, stale canon, or unverified owner memory — is
cross-checked against the catalog before answering:

- **Corroborated**: the answer carries combined provenance.
- **Contradicted**: the catalog carries a different attribute
  value for the same entity (compared via the shape layer). The
  memory fragment is marked contested (a canon also goes stale,
  ledgered `canon_contested`), and the disagreement leads the
  answer with both sides visible.
- **Catalog abstains**: the answer rests on memory, labeled
  unverified.
- **Settled knowledge skips the check**: a fresh uncontested
  canon, or a corroborated canon-eligible claim, answers with
  zero fetches.

Learning is the other half. When a catalog claim corroborates
(two independent domains, a trusted source, or canon agreement —
the existing trust rules, model claims still never corroborate),
it promotes to canon-eligible *and* gains retrieval protection
with its learning provenance attached (`learned_from`,
`learned_at` — visible in answer citations and the face memory
panel). It can then complete the canon ladder (3 rebirth
survivals) without owner ratification; owner ratify/reject still
overrides. A corroborated claim that structured-conflicts with
an existing canon demotes that canon to contested + stale —
never deleted, out of unqualified answers until re-corroborated
or owner-ratified. The net effect: ask once with a lookup, ask
again from memory.

### Sleep-time re-verification (v1.3)

Canons age honestly instead of silently. During
consolidation (sleep), a canon whose last verification —
`verified_at`, else its fetch/learn time; never-verified
canons are due immediately — is older than
`research.canon_reverify_days` (default 30) is re-checked
against the catalog, at most `research.canon_reverify_max`
(default 3) per sleep, oldest verification first (hash
tiebreak). The verification query is built from the
canon's structured subject/predicate when present
("what is the capital of France?"), else from its text's
assertion form. Fetches ride the catalog's normal budgets
and gates. Outcomes, all ledgered:

- **Corroborated** (`canon_reverified`): shape-passing
  catalog claims agree on the attribute value and none
  contradict. `verified_at` refreshes, agreeing sources
  append to provenance (`reverify_sources`), stale and
  contested clear, and the re-corroboration counts as
  canon use.
- **Contradicted** (`canon_reverify_conflict` +
  `canon_contested`, trigger `sleep_reverification`):
  corroborated catalog claims (or two independent
  domains) carry a different value. The canon is flagged
  contested + stale — the same demotion path as
  verify-and-learn — and leaves unqualified answers until
  re-corroborated or owner-ratified. Never deleted.
- **Unresolved** (`canon_reverify_unresolved`): the
  catalog abstained, or only an uncorroborated
  single-domain claim disagrees
  (`unconfirmed_contradiction`). The canon stands; the
  attempt is recorded and backs off
  `research.canon_reverify_backoff_days` (default 7) so
  it is not retried every sleep.

Owner-taught canons are re-verified too, but a conflict
only flags them contested: owner ratification wins on the
next owner action (`mynd ratify` reaffirms the canon —
`canon_reaffirmed` — clearing contested/stale and
refreshing `verified_at`). The pass runs only when the
catalog is enabled; otherwise consolidation reports
`reverify_skipped: catalog_unavailable` and ledgers no
attempts. `canon_reverify_days <= 0` or
`canon_reverify_max <= 0` disables it. The catalog
consult's own ledger events (`catalog_query`, fetches,
promotions) appear inside the consolidation span — the
ledger is the record, and the sleep pass shows its work.

### Routing

Routing is deterministic and inspectable. Each card scores:

```
base  = 2.0 * keyword_hits + 1.0 * domain_hits + (0.15 if general)
score = (base + trust_weight) * learned_weight      (if base > 0)
```

Trust weights: `primary_data` 0.7, `reference`/`scholarly` 0.6,
`news` 0.3, `community` 0.2, `model` 0.1. Ties break by card id, so
the same question always routes the same way given the same track
records. Every routing decision is ledgered (`catalog_route`) with
its scores, hits, and weights — you can always see *why* a source
was asked.

Routing is shape-aware (v1.5.3, from a field ledger where GDELT
news displaced Wikipedia search on the keyword "world" and then
429'd). News-category cards route only when the question is
dated/news-like (a dated-artifact shape, or news terms such as
today/latest/news/breaking); scored-but-gated cards are listed in
the `catalog_route` event's `excluded` field with the reason.
For none/person/place/founding questions, `wikipedia_search`
(or the first general reference search card) holds an additive
guaranteed slot: the encyclopedia cannot be pushed out of the
route by a keyword accident, and guaranteeing it never evicts a
keyword-matched primary source (the per-ask fetch budget still
bounds total fetches). News-like questions skip the guarantee —
their route belongs to news sources.

Search cards do not receive the raw question sentence (v1.5.3).
Cards whose `url_template` carries `{query}` are search APIs, and
entity search over a full sentence returns nothing (Wikidata
returned an 88-byte empty search for "what is the oldest tree in
the world"). The catalog derives topic terms instead: question
words, auxiliaries, role verbs, scope phrases ("in the world"),
and shared routing-trigger keywords (tokens listed by 3+ cards,
like "paper" or "dataset") are stripped; content words, named
entities, and card-unique topic keywords ("mortality" for CDC
dataset search) remain ("oldest tree", "best record nfl"). The
raw question still drives shape gating and relevance. Every
derived query is ledgered (`catalog_search_query`) and shown on
the route record as `search_query`.

Snippets are fragments, so Wikipedia search gets a follow hop
(v1.5.3): when a shaped question's snippets carry no asked
attribute (the Bengals snippet has no founding year), the
catalog fetches the entity page's intro extract through the
same gate and emits a claim-sized statement — the lead
sentence plus the sentence carrying the attribute. Shape-none
questions never pay the extra fetch. The outcome is recorded
on the route record (`summary_follow`).

The `learned_weight` is each source's track record, reconstructed
from the ledger: how many claims it produced, how many were
corroborated by independent sources, how many were contested.
Fetches that return no claims count against the source
(v1.5.3): a source whose answers keep coming back empty — the
DuckDuckGo Instant Answers payload is currently an empty shell
for general questions — demotes toward the floor instead of
holding its slot forever. The weight is clamped to **[0.5, 1.5]**
— a source that keeps being corroborated is asked a little more
often; a source that keeps disagreeing or returning nothing is
asked a little less. Learning can tilt routing, it can never
silence or crown a source. Track records are visible in
`mynd catalog status`.

Cards that need an API key the owner hasn't supplied are skipped by
routing entirely (disabled until configured) and marked
`[needs key]` in `mynd catalog list`.

### Fetching: the S4 gate

Catalog fetches go through the existing S4 `WorldInterface` — there
is no side door. When `catalog.enabled` is true, the hosts of
enabled cards join the fetch allowlist; everything else about the
crossing is unchanged:

- **https only** (plain http only for loopback AI servers, below),
  redirects re-gated per hop — a redirect to a host not on the
  allowlist is denied;
- **robots.txt respected** (RFC 9309): a host that disallows
  Mynd's agent, or whose robots.txt can't be read, is not fetched.
  One deliberate exception: cards for *documented public APIs*
  carry `robots: "api_terms"`. robots.txt is written for web
  crawlers, and many API hosts disallow generic crawlers while
  their API terms invite programmatic use with identification and
  rate limits — which Mynd honors (User-Agent + per-card rate
  limits + budgets). For those cards the card's terms govern and
  robots.txt is not consulted; every skip is ledgered
  (`robots_check` with reason "robots not consulted: API
  endpoint, card terms govern"), never silent. Owner-added cards
  default to full robots respect; the posture is per card and
  visible in the card JSON.
- **per-source rate limits** (`rate_limit_s` on each card), seeded
  from the ledger so they survive restarts;
- **fetch caps, no daily budget (v1.5.4)**: at most
  `catalog.max_fetches_per_ask` fetches per question
  (default 6; the guaranteed encyclopedia slot is exempt so
  it can never be starved by ordering). There is no daily
  fetch budget — interactive questions are never
  budget-denied. Background research goals pace themselves
  with per-goal exponential backoff instead. Fetch counts
  stay ledgered as statistics;
- every denial is ledgered (`catalog_fetch_denied`) with its
  reason: `catalog_disabled`, `budget_ask`,
  `rate_limit`, `gate`, `robots`, `key_missing`, `fetch_failed`, …

Transient failures retry once (v1.5.3): a DNS failure, timeout,
connection reset, HTTP 5xx, or 429 is retried after a short
backoff (`catalog.fetch_retry_backoff_s`, default 2s; a
`Retry-After` header is honored up to
`catalog.fetch_retry_after_cap_s`, default 10s). Other 4xx
responses never retry — a 403 is an answer, not a hiccup.
Each attempt is ledgered (`catalog_fetch` with its `attempt`
number, plus `catalog_fetch_retry` naming the failure class
and delay), and budgets count attempts honestly: a retry
spends budget like any fetch. A source that recovers on retry
records no failure; a source that fails twice records one
`catalog_fetch_error`. Field evidence behind this: a Windows
machine whose DNS intermittently failed (`getaddrinfo failed`)
while later fetches to the same hosts succeeded.

League record questions ("who has the best record in the NFL")
get one more follow hop (v1.5.3): standings live in tables that
search snippets and plain-text extracts drop, so after the
Wikipedia search the catalog fetches the season page's
standings section through the same gate, parses the W/L rows,
and emits a standings claim naming the best record — ties
stated as ties. The season year comes from the clock (in
January/February, fall-start leagues still belong to the
previous season year). The route record carries the outcome
(`standings.outcome`), so a missing section or unparseable
table is visible instead of silent. Team-context questions
(record, standings, team, league, champion with a league cue)
are not person-shaped: a team can answer them, while "who
wrote X" stays person-gated.

API keys are read from environment variables named on the card
(`auth_env`) and are never written to the ledger — only header
*names* are recorded, never values.

### Extraction: claims, not pages

Mynd never ingests a page. Each card's extraction spec turns a
response into small claims:

- **JSON** APIs: dot-paths pick fields; a claim template renders
  them (`{name}: capital {capital}, …`) and the card names a
  subject/predicate/value triple for structured corroboration.
  Follow hops are supported (PubMed search → summaries; NWS point
  → forecast; Internet Archive metadata → the item's full-text
  file).
- **RSS/Atom**: headlines and description sentences scored by
  overlap with the question; the claim keeps the article link.
- **Text/CSV**: sentences (or rows) scored the same way.

Every claim carries provenance: catalog id, source name, trust
tier, publisher type, URL, fetch time, content hash. A claim whose
text doesn't actually address the question is filtered out before
answering — including a numeric guard: a 2026 answer to a 2099
question is a fabrication by substitution, and the relevance gate
refuses it.

### Trust: two tier systems, kept separate

Two different tier vocabularies meet here, and they are not merged:

- **Catalog trust tiers** (`reference`, `scholarly`,
  `primary_data`, `news`, `community`, `model`) describe what kind
  of source a card is. They drive routing weight and answer
  ordering/display.
- **Research source tiers** (`trusted`, `standard`, `unknown`)
  drive promotion. `trusted` is owner-granted per domain in config
  (default: none). Promotion happens when independent domains
  corroborate a claim, when a trusted source carries or
  corroborates it, or when the owner ratifies it.

Corroboration is cross-domain by construction: two claims from the
same registrable domain never corroborate each other, however many
cards point at that domain. Catalog claims corroborate two ways —
near-duplicate text (the research pipeline's shingle test) or
*structured agreement*: same subject, same predicate, same value
from independent sources ("France / capital / Paris" from REST
Countries and the World Bank agree even though their prose
differs). Value comparison ignores case, diacritics
(Brasília = Brasilia), numeric formatting, and name order
("Austen, Jane" = "Jane Austen").

When sources genuinely disagree, the answer says so first —
"Sources disagree on Brazil (capital): …" — with each side's
source named, and the disagreement is ledgered
(`catalog_disagreement`). Claims that contradict ratified canon go
**contested** and can only promote on trusted corroboration.

## Search engines

Four search-engine cards ship disabled until the owner supplies a
key: **Brave Search** (`BRAVE_SEARCH_API_KEY`), **Mojeek**
(`MOJEEK_API_KEY`), **Bing Web Search** (`BING_SEARCH_API_KEY`),
and **Google Programmable Search** (`GOOGLE_PSE_API_KEY` plus
`GOOGLE_PSE_CX`). DuckDuckGo Instant Answers needs no key and is
the default general source — with a caveat measured 2026-12-03:
for general questions it currently returns an empty payload
(HTTP 202, no abstract, no topics, no results). The card stays
enabled, its zero-claim fetches demote its routing weight, and
Wikipedia search carries the general-reference load. TheSportsDB
ships disabled since v1.5.3: its free key returns HTTP 403 for
every request (verified live); the reason is on the card, and
sports questions route to general sources.

A search engine is an aggregator, not a publisher, so result
claims are tiered by **each result's publisher**, not by the
engine: a BBC result is `news`/`state`, a `.gov` result is
`primary_data`/`primary`, an `.edu` result is
`scholarly`/`academic`, a result on a domain the catalog itself
carries inherits that card's tier, and anything undeterminable is
`community`. The claim's URL is the result page, so two engines
surfacing the *same page* count as one source — an aggregator echo
is not independent evidence.

Note on Bing: Microsoft retired the standalone Bing Search APIs on
2025-08-11. The card is retained for owners with a legacy key or
their own compatible endpoint; point its `url_template` at your
endpoint.

## AI sources: an AI is a source, not an oracle

A card can point at another AI: entry type `ai_service`, an
OpenAI-compatible endpoint (`base_url` + `model` + key env var).
The seed ships one disabled example (`ai_service_example`); copy
its shape for any hosted or local model server. Loopback servers
(`http://localhost:…`, e.g. a local Ollama) are allowed over plain
http; everything else must be https.

AI answers enter at trust tier **`model`** — the lowest tier — and
a hard rule governs them, enforced in the research pipeline and
covered by tests and conformance:

- **Model claims never corroborate anything.** Two AIs agreeing
  is not evidence; AI agreement does not refresh canon either.
- **A model claim promotes only on non-model corroboration**: a
  trusted non-model source agreeing, or two independent non-model
  domains agreeing. The model's own domain never counts toward
  independence, and listing the AI endpoint as "trusted" does not
  promote its own output.
- **A model claim contradicted by canon goes contested**, like any
  other claim.

AI queries pass the same gates and budgets as any fetch (the POST
goes through S4's gated `post_json`: allowlist, scheme, initiative,
size caps; robots.txt is not consulted because an owner-authorized
API call with the owner's key is not crawling). The prompt contains
**only the question** — one user message whose content is the
question string. No ledger contents, no memory, no personal data
is ever sent; the ledger records payload/response hashes and
header names, never the key.

## Turn it on

In `<home>/config.json`:

```json
{
  "catalog": {"enabled": true, "top_k": 5}
}
```

Then:

```
mynd ask "what is the capital of France?"
mynd catalog status
```

`mynd ask` shows memory retrieval first, then the catalog answer
with its sources. From Python: `session.ask_catalog(question)`
returns `{answer, claims, abstained, routes, disagreements}`, and
`session.catalog_status()` reports counts, budgets, and per-source
track records. The MCP tool `mynd_ask_catalog` exposes the same
ask to MCP hosts.

**Privacy note:** with the catalog enabled, your questions are sent
to the routed sources (that's what asking means). Fetches are
ledgered locally. Nothing else about you is sent — no memory, no
ledger, no identifiers beyond the question text and Mynd's
User-Agent.

## Add or remove a source

You don't need to edit code. Cards you add live in
`<home>/catalog/<id>.json`; disabling or removing a seed card
writes `<home>/catalog/<id>.override.json`. Your cards win over
seed cards with the same id.

### See what's there

```
mynd catalog list
```

```
id                       tier           enabled  origin  name
wikipedia_search         reference      yes      seed    Wikipedia (search)
brave_search             community      no       seed    Brave Search API  [needs key]
my_local_library         reference      yes      owner   My Local Library
```

### Add from a JSON file

Write the card to a file, then add it:

```json
{
  "id": "my_local_library",
  "name": "My Local Library API",
  "homepage": "https://library.example.org/",
  "category": "books_history",
  "domains": ["books", "library"],
  "keywords": ["book", "library", "catalog"],
  "url_template": "https://library.example.org/search?q={query}",
  "response_format": "json",
  "extraction": {
    "kind": "json",
    "items_path": "results",
    "fields": {"title": "title", "author": "author"},
    "claim_template": "{title} by {author}",
    "predicate": "author",
    "subject_field": "title",
    "value_field": "author",
    "required": ["title", "author"]
  },
  "trust_tier": "reference",
  "publisher_type": "independent",
  "terms_note": "My library's public search API; be polite.",
  "rate_limit_s": 1.0
}
```

```
mynd catalog add my_card.json
mynd catalog add my_card.json --test
```

`--test` runs one gated fetch to check the endpoint answers and
reports how many claims it extracted. A network failure doesn't
block the add — only a schema problem does, and schema errors are
reported in plain language ("extraction.fields[title]: bad JSON
path", not a stack trace).

Useful fields:

- `url_template` placeholders: `{query}` (URL-encoded derived
  topic terms — search cards receive topic terms, not the raw
  question sentence; see Routing),
  `{query_path}` (entity-reduced question for path-style APIs),
  `{query_title}`, `{query_map}` (lookup table), `{api_key}`,
  `{lat}`/`{lon}` (from a dependency card), plus any
  `env_params` you declare (placeholder → env var name).
- `auth`: `"none"` or `"optional_key_env"` with `auth_env` naming
  the environment variable holding the key. `auth_header` sends
  the key as a header instead of in the URL. Keys are never
  stored in the card or the ledger.
- `trust_tier`: `reference | scholarly | primary_data | news |
  community | model` (`model` only for `ai_service` cards).
- `publisher_type`: `state | corporate | independent | academic |
  community | primary` — who publishes it, nothing more.
- `extraction.kind`: `json`, `rss`, `text`, `csv`,
  `search_results`, or `ai_chat`.
- `general: true` lets a card compete for any question (small
  base score); leave it off for topical sources.
- `enabled_default: false` ships the card off until enabled.

An AI card looks like:

```json
{
  "id": "my_local_model",
  "name": "Local model (Ollama)",
  "homepage": "http://localhost:11434/",
  "category": "ai_services",
  "domains": ["ai", "model"],
  "keywords": ["ai", "model", "llm"],
  "url_template": "http://localhost:11434/v1/chat/completions",
  "response_format": "json",
  "extraction": {"kind": "ai_chat", "max_sentences": 3},
  "trust_tier": "model",
  "publisher_type": "community",
  "terms_note": "My own local model server.",
  "rate_limit_s": 1.0,
  "auth": "optional_key_env",
  "auth_env": "LOCAL_MODEL_KEY",
  "entry_type": "ai_service",
  "base_url": "http://localhost:11434/v1",
  "model": "llama3.1",
  "enabled_default": false,
  "general": true
}
```

### Add interactively

In a terminal, `mynd catalog add` with no file walks you through
prompts (name, URL template, domains, keywords, tier, publisher,
category, format, and the extraction basics). Same validation,
same file written.

### Enable, disable, remove

```
mynd catalog disable fox_news     # stop asking this source
mynd catalog enable fox_news      # ask it again
mynd catalog remove my_card       # delete your own card
mynd catalog remove fox_news      # seed card: writes a disable
                                  # override instead of deleting
mynd catalog enable fox_news      # ...so a removed seed card
                                  # comes back with enable
```

Every change is ledgered (`catalog_added`, `catalog_removed`,
`catalog_enabled`). The Python API mirrors the CLI:
`session.catalog_add(entry_dict)`, `session.catalog_remove(id)`,
`session.catalog_set_enabled(id, bool)`.

### Proposals

Mynd can *propose* cards — for example when research keeps
fetching a domain the catalog doesn't carry. Proposals are
ledgered (`catalog_proposal`) and stay inactive until you approve
them:

```
mynd catalog proposals
mynd catalog approve <id>
```

Nothing Mynd proposes ever fetches until you say so.

## Honest limits

- **Routing is keyword matching, not understanding.** A question
  phrased without a card's keywords won't route to it. The ledger
  shows every routing decision so misses are diagnosable, and
  cards are easy to edit.
- **Extraction is structured/extractive, not comprehension.**
  Claims are field renderings and cue-scored sentences. A source
  that answers in a shape its card doesn't describe yields no
  claims, and the catalog abstains rather than guessing.
- **News cards yield headlines and snippets**, not full articles.
  A headline claim is evidence a headline ran, with the article
  link attached for the human to read.
- **Relevance is token-based, shape-gated since v1.1,
  disagreement-aware since v1.2, optionally semantic since
  v1.3.** Token overlap alone no longer answers: the shape
  gate requires the asked-for attribute (a figure, a
  person, a temperature, a fresh date) bound to the named
  entity; same-name entities are disambiguated or named
  ambiguous; attribute conflicts across sources surface as
  disagreements. The v1.3 semantic layer (owner-enabled)
  recalls paraphrased claims and memories and orders
  near-equals, but the gate machinery stays lexical —
  attribution binding is verb- and clause-based, quantity
  comparison uses a 5% tolerance, entity binding is
  token-based, and routing is keyword-based, so a
  paraphrase that drops every routing keyword still
  abstains (measured: the paraphrase benchmark's
  routing-boundary rows). A same-named entity with no
  lifespan or qualifier signal can still pass as the asked
  entity. Sourced-but-wrong remains possible; it is
  measured per release in the QA evidence rather than
  assumed away. The first v1.2.0 live run caught three
  false-positive classes (region names read as capitals,
  prose years read as populations, unrelated articles read
  as ambiguity); all three are fixed and
  regression-tested, and the re-measurement is the
  published evidence.
- **Re-verification is only as good as the catalog's
  answer that day.** Sleep-time re-verification compares a
  canon to what the catalog can corroborate at that
  moment: a canon contradicted by a temporarily wrong
  corroborated claim gets flagged (owner ratification
  reaffirms; the next successful re-verification clears
  it), and a canon the catalog cannot settle stays
  unverified-but-standing with backoff. The budget (3 per
  sleep by default) means a large stale canon set takes
  many sleeps to fully re-check — oldest first, so the
  stalest knowledge is checked soonest.
- **Live availability varies.** robots.txt, rate limits, API keys,
  slow networks, and provider outages all produce honest denials,
  ledgered with reasons. Cards marked `robots: "api_terms"` (see
  Fetching) follow their API's terms instead of robots.txt; the
  owner can flip any card back to `"respect"`, or lift the
  restraint globally with `"world": {"respect_robots": false}` in
  config.json — the owner's call and the owner's responsibility
  toward those hosts' terms. The benchmark's live run records
  what actually happened from the build sandbox, including its
  slow egress to some hosts.
- **Corroboration needs independence and agreement.** Many
  questions have exactly one good source; those answers are marked
  single-source and stay unpromoted until corroborated or ratified.
  That is the design working, not failing.
- **Search results are snippets.** Tiering by publisher is factual
  metadata, not a quality judgment about any individual result.

## Evidence

`benchmarks/catalog_qa.py` runs 30 fixed questions plus 5
unanswerable controls against a deterministic fixture transport
and, when the network allows, live. Results are published as
measured in `evidence/catalog_qa_v100.json` (v1.0.0),
`evidence/catalog_qa_v103.json` (v1.0.3 re-measurement),
`evidence/catalog_qa_v110.json` (v1.1.0, shape gating),
`evidence/catalog_qa_v120.json` (v1.2.0, Relevance II), and
`evidence/catalog_qa_v130.json` (v1.3.0, semantic layer
on) — accuracy, provenance completeness, corroboration
rate, abstention honesty, sourced-but-wrong leads,
disagreements and ambiguities surfaced, and per-question
routes/denials. `benchmarks/semantic_paraphrase.py`
measures paraphrase recall three ways (off / hash / mock
synonym embedder) in
`evidence/semantic_paraphrase_v130.json`, including the
routing-boundary abstentions. Sleep-time re-verification
is covered by `tests/test_sleep_reverify.py` (planted
stale/true, budget, backoff, owner reaffirmation).
Gate discipline (disabled fetches nothing, rate limits,
model-tier rules, abstention) is also a conformance check:
`mynd conformance`.
