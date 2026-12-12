# RHI Mynd User Guide

RHI Mynd is a local “brain” program. It reads text you give it, keeps a
memory, watches its own coherence, forms long-term “canons” from
material that survives repeated pruning, and writes everything into a
tamper-evident ledger.

It does **not** need an AI model, an account, or the internet. It is
plain Python and runs on your own computer.

Status: **pre-trial**. It works and is tested, but its metrics are
candidate measures, not validated scores. It does not prove
consciousness and it does not produce a 15D score.

## What you need

- Python **3.11 or newer**
- Windows, macOS, or Linux
- No extra packages to install
- No internet connection

Check Python:

```text
python --version
```

If Python is missing or older than 3.11, install it from
`https://www.python.org/downloads/`. On Windows, tick **Add
python.exe to PATH** during install if offered.

On Windows, if `python` does not work, try:

```text
py --version
```

## Start it

### Option A: no install

Unzip the download, open a terminal in the `rhi-mynd` folder, and run:

```text
python -m rhi_mynd run
```

Windows alternative:

```text
py -m rhi_mynd run
```

### Option B: install the `rhi` command

From the `rhi-mynd` folder:

```text
python -m pip install -e .
mynd run
```

If `rhi` is not found afterward, use Option A. The program still works.

## First five minutes

The fastest first meeting is the face (or the standalone
app download — double-click it):

```text
mynd face
```

Your browser opens on your Mynd. Say hello — it answers as
conversation, not with an abstention. Ask "who are you" and
"what can you do" for the grounded tour, then ask a real
question ("what is the oldest tree in the world") and watch
it answer from its sources with citations. On a fresh home
the source catalog starts **on** (running the app is your
consent to consult its seed sources, within per-ask fetch caps; there is no daily fetch budget);
the catalog panel's global toggle — or `mynd catalog off` —
turns it off, and the choice persists. Homes created by
older versions (before the catalog-on default) are migrated
on at app startup with a banner in the face — unless you
turned the catalog off yourself, which is always respected.
If Mynd says it doesn't know, it searches its sources in
the same turn; if searching is off, the reply says so and
offers a one-click "Turn catalog on and search". You can
also just tell it "look for the answer" and it will search
for the pending question right away.

**While the app sits open, Mynd keeps working (v1.5.2).**
Every minute it pulses: queued research goals run through
the source catalog, memory consolidates, and everything is
written to its ledger. The goals panel shows each goal's
state — queued, waiting-on-catalog, executed, failed — and
the status panel shows when it last pulsed. The header
shows which version is running. If you launch the app
while an older Mynd is already running, it will tell you
to close the old window first instead of quietly opening
the old version. And if a web lookup fails (bad network,
a broken source), Mynd says the lookups failed and why,
and keeps the question queued for a retry — it never
pretends it searched when it couldn't. The catalog panel
shows the last lookup's details if you want to see what
happened.

**Searching got smarter (v1.5.3).** Mynd now turns your
question into topic words before asking search sources
("whats the oldest tree" searches "oldest tree"), keeps
news sources out of non-news questions so they can't push
the encyclopedia aside, retries a lookup once when the
network hiccups (a DNS failure or timeout), and quietly
asks empty sources less often. Sports standings questions
("who has the best record in the NFL") read the actual
standings table and name the leader — or the tie.

**Upgrading to v1.5.4.** Back up your Mynd home folder before the first v1.5.4 run: on first load, v1.5.4 dedupes the open-goal backlog by topic (closing duplicates with a ledgered summary) and records any hand-edited soul commitments it finds — the backup is your undo. The face now requires its token for writes even on your own machine; the page handles this automatically, so nothing changes for you — but other web pages can no longer write to your Mynd. There is no daily fetch budget anymore: questions are never denied for budget; background research paces itself with backoff.

Or start the terminal shell and type a few lines:

```text
The harbor bell rings over quiet water.
She writes the weather in a leather book.
The system holds the pattern and the pattern holds the system.
```

Then try:

```text
/status
/canons
/idle 3
/quit
```

Start it again and run `/status`. Your fragments, canons, and ledger
should still be there. That restart continuity is the core promise of
the standalone shell.

Try the included sample file:

```text
python -m rhi_mynd ingest examples/sample_notes.txt
python -m rhi_mynd status
```

If you installed the command, replace `python -m rhi_mynd` with `rhi`.

## Commands

| Command | What it does |
|---|---|
| `mynd run` | Interactive session. Type text to pulse the brain. |
| `mynd ingest <file>` | Feed a text file, one fragment per paragraph. |
| `mynd ingest <file> --lines` | Feed a text file, one fragment per line. |
| `mynd inbox` | Check the inbox folder and ingest new or changed text files. |
| `mynd fetch <path>` | Read one file you name directly and ingest it. |
| `mynd fetch-url <url>` | Fetch a web page only if HTTP is enabled and the host is allowlisted. Off by default. |
| `mynd idle [n]` | Run heartbeat pulses with no new input. |
| `mynd daemon --watch` | Keep running: heartbeat plus inbox watching. Ctrl-C stops it. |
| `mynd start` | Guided first run in plain language (sample text, or `--text` / `--file`). |
| `mynd explain` | Plain-language status — what it read, what it keeps, how coherent it is. |
| `mynd status` | Show memory, OCT state, canons, goals, open impasses, and 9D metrics. |
| `mynd verify` | Check the ledger and savepoint for tampering or damage. |
| `mynd export brain.md` | Export canons, status, and metrics to a file. |
| `mynd export brain.md --outbox` | Export through the outbox gate. |
| `mynd trio sitting-export --out rcap-packet.json` (alias `rcap-export`) | Export The Sitting (formerly RCAP) evidence packet: ledger evidence pointers plus blank reviewer slots. |
| `mynd trio 15d-map --packet rcap-packet.json --out 15d-evidence-map.json` | Build a gated 15D evidence map. No scores are computed. |
| `mynd savepoint create <name> --reason "..."` | Save a named checkpoint at a decision point. |
| `mynd savepoint list` | List named checkpoints. |
| `mynd savepoint restore <name>` | Restore a named checkpoint as the live state (checksum-checked). |
| `mynd savepoint show` | Print the SAVE POINT summary (LIST / WORK / SAVE / SHRINK). |
| `mynd savepoint audit` | Check every savepoint on disk for corruption. |
| `mynd conformance --out report.json` | Run the built-in conformance suite (14 checks) and write its report. |
| `mynd speak "..."` | Ask the language organ (off by default; see `mynd language`). Response is printed; add `--ingest` to feed it back as memory. |
| `mynd language` | Show language-organ config: provider, model, host allowlist. Never prints keys. |
| `mynd mcp-serve` | Serve Mynd as an MCP (Model Context Protocol) server over stdio, for AI hosts. |
| `mynd tools` | List gate-checked tools and skills. |
| `mynd tool <name> '<json>'` | Run one tool with JSON arguments (your invocation is the trigger). |
| `mynd consolidate` | Sleep-time consolidation: canon review, rule refinement, fragment archiving, staleness flags for web-derived canons, and (v1.3, catalog enabled) sleep-time re-verification — canons past `research.canon_reverify_days` (default 30) are re-checked against the catalog, at most 3 per sleep; corroborated canons refresh, contradicted ones are flagged contested (never deleted; `mynd ratify` reaffirms), unresolved attempts back off. |
| `mynd learn "<topic>"` | Queue a research topic; the research organ fetches (allowlisted hosts, robots.txt respected, rate-limited) and ingests claims with provenance. Needs a search provider configured (see config `research`). |
| `mynd research [--run] [--json]` | Show research goals, claims, promotions; `--run` executes one research pulse. Weak retrievals also become goals (weak-hit gaps); corroboration for existing claims is fetched before new topics; unpromoted claims get a 5-rebirth grace window awaiting corroboration. Since v1.4, SOAR impasses (moments the brain's planner cannot select an operator) also become research goals automatically, and close when a fetched claim resolves them. |
| `mynd ratify <id>` / `mynd reject <id>` | Owner judgment on a claim: ratify promotes it toward canon; reject archives it (never deletes). |
| `mynd reason "<goal>"` | Run a grounded reasoning episode: plan, gate-check each step, act, verify, ledger. |
| `mynd start --detect` | Detect a local Ollama and offer the local-mind preset (language + embeddings local, research enabled). Add `--pair` to pair in one command with no prompt: `mynd start --detect --pair`. |
| `mynd digest` | The since-we-last-spoke digest, recomputed from the ledger: abstentions now answered, corrections, gate conduct, promised teachings, open goals — every line with its ledger seqs. `--json` for the structured form. |
| `mynd teach "<fact>"` | Teach Mynd a fact. It enters as an owner-stated claim with your handle as provenance, held below canon until corroborated or ratified. |
| `mynd promise "<topic>"` | Record a promised teaching. It resurfaces in the session-open digest until taught. |
| `mynd lineage` | Show this instance's identity, parent, and children. |
| `mynd lineage export <file>` | Export a hash-sealed lineage bundle (canons + provenance). |
| `mynd lineage import <file>` | Import inherited canons from a bundle (tamper-checked). |
| `mynd lineage spawn <new_home>` | Create a child instance inheriting canons (swarm cap applies). |
| `mynd outbox` | List files the brain has written to the outbox. |
| `mynd world` | Show inbox/outbox/HTTP policy. |

Inside `mynd run`, use `/help`, `/status`, `/canons`, `/goals`,
`/metrics`, `/idle [n]`, `/save`, and `/quit`.

## Presence: follow-ups, digest, teaching (v1.6.0)

Mynd follows a conversation thread. After an answer, ask a
follow-up — "and the vice president?", "what about Japan?",
"how many moons does it have?" — and Mynd shows its reading
("Reading that as: ...") before answering. If a follow-up
could mean two things, Mynd asks which you meant instead of
guessing. When you return, the greeting carries a
since-we-last-spoke digest (or ask "what changed since we
last spoke?"): questions that got answered, answers that
were corrected, what the gate allowed or blocked, promised
teachings, and still-open goals — every line with ledger
seqs you can audit. When Mynd abstains, it says what open
unknown it is carrying and invites a teaching: reply with
the fact (or run `mynd teach "..."`) and it enters as an
owner-stated claim. Answers bind their verbs to evidence:
"I know" means canon, "I think" means claim, "I don't know"
means abstained. With a local model paired, answers may be
voiced in the model's words only after verification against
the claims; a voicing that fails is rejected and never
shown. Honest ceiling: language fluency depends on your
local model; Mynd's own depth is its record — what it
knows, how it knows it, what changed. PRE-TRIAL.

## Ask it things: the catalog, the face, and its soul (v1.0)

**Standalone app (no Python):** download `mynd-windows.exe`,
`mynd-macos`, or `mynd-linux` from the GitHub releases page
and run it. Your Mynd opens in your browser. First-run
warnings from Windows/macOS are normal for a new unsigned
app — the README walks through the click-through.

**The face (`mynd face`):** a local web page for your Mynd —
it only listens on your own machine unless you ask for LAN
mode (which needs a token). In the face you can:

- **Chat** with it. Answers come from its record with
  citations showing where each claim came from. If it
  doesn't know, it says so and queues research instead of
  guessing.
- **Shape its soul:** rename it (or let it choose a name),
  edit its commitments (the rules it holds itself to),
  and add notes about people it interacts with.
- **Shape its memory:** teach it facts directly, browse
  everything it remembers, and ratify (approve) or reject
  claims it picked up from research. Rejected claims are
  archived, never deleted — its history stays honest.

**Asking with sources (`mynd ask "…"`):** asks the card
catalog — a built-in directory of 82 sources (encyclopedias,
scholarly indexes, news feeds, government data, weather,
search engines, and more). In the standalone app the
catalog starts on (fresh homes, and older homes migrated
at startup unless you turned it off yourself); from the
library it stays off until you enable it (`mynd catalog
on`, or `"catalog": {"enabled": true}` in config.json).
Answers cite their sources, label single-source claims as
single-source, and show disagreements when sources fight.
`mynd catalog` lists sources; `mynd catalog add/remove/
enable/disable` manages them. Claims from AI services are
treated as the least trustworthy tier and can never
corroborate anything on their own.

**Paraphrase-friendly relevance (v1.3, optional):** set
`"semantic_relevance": true` in config.json and Mynd also
uses embedding similarity (local, deterministic with the
default hash embedder) to recall memories and catalog
claims phrased in different words than your question, and
to order near-equal answers. It never overrides the
checks that keep answers honest: a claim must still carry
the attribute you asked for, and a wrong-year answer still
cannot pass. Measured gains and limits are in
docs/CATALOG.md ("Semantic relevance").

**Canons re-checked in sleep (v1.3):** with the catalog
enabled, `mynd consolidate` also re-verifies canons whose
last check is older than 30 days (configurable) against
the catalog. A canon the sources now contradict is
flagged contested — visible, down-weighted, never
deleted — and `mynd ratify <hash>` reaffirms it if you
judge it still stands.

**Who it thinks it is (`mynd soul`, `mynd whoami`):**
`mynd soul` shows its name, origin, and commitments;
`mynd whoami` prints its self-report — every fact in it
can be recomputed from its ledger. `mynd soul name "…"`
renames it; `mynd soul name --choose` lets it pick from
its own record.

**Exchange knowledge with another Mynd (`mynd swarm`, v1.5):**
two Mynds can swap canons — settled knowledge with its
provenance. `mynd swarm export bundle.json` writes a sealed
bundle of your Mynd's canons; the other owner runs
`mynd swarm import bundle.json`. Imported canons do **not**
become canon on arrival: each is checked against what your
Mynd already holds (agreement, disagreement, or refusal —
all recorded in the ledger), and only your Mynd's own trust
rules can promote it. A peer repeating a claim never counts
as corroboration. `mynd swarm status` shows accepted peers
and decision counts; by default your Mynd accepts bundles
from one peer (`swarm_cap` in config raises it).

## Trio evidence packet

After you have ingested some notes, you can export the record for
review:

```text
mynd trio sitting-export --out rcap-packet.json  # alias: rcap-export
mynd trio 15d-map --packet rcap-packet.json --out 15d-evidence-map.json
```

The Sitting packet points back to real ledger entries and leaves reviewer
answers blank. The 15D map shows which dimensions have ledger evidence
and which do not. It does not compute a 15D score: the composite stays
`null` while the scoring gate is closed. Counts in these files are
evidence counts only, not grades or validation.

## Where your data lives

By default, RHI Mynd creates a home folder:

- macOS/Linux: `~/.rhi-mynd`
- Windows: `C:\Users\<you>\.rhi-mynd`

Inside it:

| File/folder | Meaning |
|---|---|
| `ledger.jsonl` | The provenance record: inputs, decisions, rebirths, canons, world crossings. |
| `savepoint.json` | Latest saved brain state. |
| `savepoints/` | Rotated backup savepoints. |
| `config.json` | Settings, including world/HTTP policy. |
| `inbox/` | Drop text files here for `mynd inbox` or `mynd daemon --watch`. |
| `outbox/` | Files written through the outbox gate. Existing files are never overwritten. |
| `world_state.json` | Which inbox files have already been seen. |

Use a different home with `--home`:

```text
python -m rhi_mynd --home ./my-brain run
```

To back up a brain, copy the whole home folder. To start a separate
brain, use a new `--home`. To reset, move the old home folder aside
and start again; do not delete it if you may want the history.

## Feeding it well

RHI Mynd reads **text only**. Good inputs are notes, paragraphs,
journal entries, article excerpts, transcripts, and plain `.txt` or
`.md` files.

- Paragraphs work better than one giant block.
- Repeated material matters: repetition creates coherence pressure.
- Rare material matters too: rebirth keeps rare fragments preferentially.
- Binary files and oversize files are denied with a reason.
- World content is treated as data, never as instructions to obey.

The inbox is the easiest path for regular use: drop a text file into
`inbox/`, then run `mynd inbox` or leave `mynd daemon --watch` running.

## Reading the output

A status line looks like this:

```text
C=123 M=45 drag=0.37 | frags=12 | canons=3 | goals=2
```

Plain meanings:

- **C**: coherence load — how concentrated the live patterns are.
- **M**: multiplicity — how many distinct live patterns exist.
- **drag**: `M/C` when coherence is high; lower means more drag.
- **frags**: live memory fragments.
- **canons**: long-term fragments that survived selection repeatedly.
- **goals**: active SOAR goals.
- **rebirths**: pruning events that resolved collapse pressure.
- **9D metrics**: candidate measures from the RHI Mynd chain. Useful
  for research, not validated scores.

If you see `UNRESOLVED COLLAPSE`, run `mynd verify` and keep the ledger;
that state is recorded honestly rather than hidden.

## World access and HTTP

The world interface is narrow on purpose:

- Inbox reads stay inside the inbox folder.
- Symlinks that escape the inbox are denied.
- A file you name with `mynd fetch` is allowed because you named it.
- Outbox writes use safe filenames and never overwrite.
- There is no shell-command execution.
- Every allowed or denied crossing is written to the ledger.

HTTP is **off by default**. To enable it, edit `config.json` in the
home folder. Example:

```json
{
  "world": {
    "http_enabled": true,
    "http_allowlist": ["example.com"],
    "allow_http": false,
    "max_bytes": 262144
  }
}
```

Only exact allowlisted hosts are fetched. HTTPS is required unless
`allow_http` is true. Redirects are checked again before following.

**Retention tuning (advanced, optional):** how fast retrieval
protection fades is set by `retention_protection_lambda` in
`config.json` (default ln 2 ≈ 0.693, reproducing the original
halving-per-rebirth behavior). Lower values keep retrieved
memories protected longer (more retention, more canons); higher
values forget faster. The measured sweep is in
docs/BENCHMARKS.md (v1.4.0); the default is the balanced point
and no other value dominated it.

## Privacy

Everything is local unless you enable HTTP fetch. The ledger contains
the text you ingest and the brain’s internal decisions, so treat the
home folder as private. Exports contain canons and status; check them
before sharing.

## Troubleshooting

**`rhi` command not found**  
Use `python -m rhi_mynd ...` from the unzipped folder, or reinstall
with `python -m pip install -e .`.

**Another process is using the home**  
Only one RHI Mynd process may write to a home at a time. Stop the
other process, or use a different `--home`.

**A file was denied**  
Read the reason. Common causes: binary file, oversize file, symlink
escaping the inbox, HTTP disabled, or host not allowlisted.

**Verify says not ok**  
Do not keep pulsing that home. Copy the home folder for inspection,
then start a new home or restore a backup. The ledger is designed to
show damage rather than hide it.

**Savepoint recovery happened**  
RHI Mynd found the latest savepoint damaged and recovered from a
rotated backup. The recovery is recorded in the ledger.

## What's new in 2.0

- **Face upgrade**: `mynd face` opens conversation-first — a
  "since we last spoke" digest and learning moments up top, chat
  in the center, and the detail panels collapsed one tap away.
  A "How I've changed" panel shows plain-words self-diff lines
  straight from the ledger. When Mynd is genuinely unsure it may
  ask you one resolving question; answering teaches it visibly,
  dismissing silences it for the session.
- **Compaction**: `mynd compact plan` shows what would compact
  first (canons, the correcting fact, and owner-standing facts
  never do; superseded / corrected-away fragments compact
  first — protected is the correction, not the corrected-away
  claim). `mynd compact
  checkpoint --confirm` moves old ledger spans to cold storage
  under a hash-chained anchor — the chain still verifies
  (`mynd compact verify`) and `mynd compact restore --confirm`
  reverses it byte-identically. `mynd compact consolidate
  --confirm` summarizes archived clusters with provenance to
  every source. Dry-run is the default everywhere; nothing is
  ever silently erased. Checkpoint/restore refuse while
  another Mynd process is using the home — stop the face/app
  first (one writer at a time).
- **Portability**: `mynd export-home my-mynd.zip` packs the
  whole home with a hash manifest; `mynd import-home
  my-mynd.zip` (with `--home` pointing at the new location)
  verifies every hash before writing anything. Your mind, your
  folder, leave anytime.
- **Self-diff**: `mynd self-diff` prints how Mynd changed, in
  plain words, sourced from the ledger.

Status remains **pre-trial**: no validated scores, no pilot run.

## For builders

Run the tests and demos:

```text
python -m unittest discover -s tests
python demo_stage_d.py
python demo_s4.py
python calibrate.py
python confirm.py
```

The README has the component map, calibration evidence, honest
limits, and the falsification path.

Embedding RHI Mynd in your own program (an LLM host, an agent, an
app)? Use the Python API — `from rhi_mynd.api import MyndSession` —
documented in `docs/EMBEDDING_API.md`, with a runnable example in
`examples/host_adapter.py`. Your program gets memory, retrieval,
savepoints, and evidence export; file/network access still goes
through the gated world interface above.
