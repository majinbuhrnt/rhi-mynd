# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
"""Research organ — impasse-driven learning from the net (v0.8).

Framework: RHI Mynd Working Framework, v0.8 build spec sections
1-3. The organ closes the curiosity loop: gaps in the brain's own
record become research goals; goals fetch through the S4 world
gate under budget; fetched content is ingested as *claims* —
retrievable, clearly marked uncorroborated — and only earns its
way toward canon through corroboration or owner ratification.

Trust tiers (spec section 2):

- Source tiers from config: ``trusted`` (owner-listed domains),
  ``standard`` (domains seen before), ``unknown`` (first-seen
  search-result domains). The owner opts domains into trusted;
  the default trusted list is empty.
- Corroboration: a claim becomes canon-eligible when a second
  independent domain carries near-duplicate content (word-shingle
  Jaccard overlap >= threshold), when it agrees with existing
  canon, or when its source is trusted. Promotion is ledgered
  (``claim_promoted``) with the corroborating sources.
- Contradiction gate: a claim that negates canon content (the C1
  negation check SOAR already runs) is held at claim tier and
  ledgered (``claim_contested``). It can be promoted only by
  owner ratification or by trusted-source corroboration, which
  also ledgers a canon-review entry. Canon is never silently
  overwritten by web content: rebirth ratifies only
  canon-eligible fragments (rebirth.py trust gate).
- Owner ratification (``mynd ratify`` / ``mynd reject``) is a
  first-class corroboration path, ledgered as such. Rejected
  claims are archived (out of retrieval, never deleted); canons
  cannot be rejected — canon removal stays a framework decision.

Gap detection (spec section 1) reads the ledger, because the
ledger is the record of what the brain actually hit:

- unanswered ``ask`` queries (``host_query`` with no hits),
- weak ``ask`` answers (``weak_hit`` events, v0.8.1 Fix 3a: the
  best hit's cue-match quality fell below
  ``research.weak_hit_margin`` — a hit occurred, but it only
  partially matched, so the question is still open),
- unresolved ``contradiction_detected`` findings,
- SOAR impasses (v1.4.0 Fix 3b): ``soar_impasse`` events from
  C2 operator selection (no_operator / tie / no_change /
  rejection) are first-class gaps with the impasse's own topic;
  the older proxies (``collapse_unresolved`` events and active
  ``seek_novelty`` goals) remain as additional stuck-state
  signals. An impasse closes when an ingested, non-contested
  claim covers its missing knowledge (``impasse_resolved``),
- explicit owner-queued topics (``mynd learn``).

Corroboration priority (v0.8.1 Fix 2b): before new-topic goals
are worked, the organ opens ``corroboration`` goals for existing
unpromoted claims and fetches independent-domain sources for
them first (within the same budgets), so a claim's second source
is sought before the brain spends fetches on new topics.
Contested claims join only when trusted domains are configured
(trusted corroboration is their only web promotion path), and
their corroboration fetches are restricted to trusted domains.

Fetch discipline: every fetch passes the S4 Lattice gate
(``WorldInterface.fetch_url`` / ``check_fetch`` — https,
allowlist, redirect re-gating, size caps) and a per-pulse
cap from config (v1.5.4: no daily budget — background work
paces per pulse and per goal via exponential backoff; fetch
counts are ledgered statistics, never denials). Every fetch
and every refusal is ledgered. World content is data, never instruction: fetched
text enters memory only as claim fragments through the normal
ingest pulse machinery.

Providers: ``SearchProvider`` protocol; ``FakeSearchProvider``
(in-memory corpus — tests and offline demos; its content is
local, but its URLs still pass the same S4 gate check);
``HttpSearchProvider`` (owner-configured endpoint, off unless
configured; the endpoint itself is fetched through S4, so it
must be allowlisted like any other host). Default provider is
``none``: gaps become ledgered goals and nothing is fetched
until the owner configures a provider and the world allowlist.

Determinism: gap detection, chunking, shingle overlap, and
promotion decisions are pure functions of ledger + memory +
config. Fetch timestamps are wall time (provenance), like every
ledger timestamp; claim identity and tier outcomes do not
depend on them.
"""

from __future__ import annotations

import hashlib
import json
import re
import unicodedata
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Protocol
from urllib.parse import quote_plus, urlparse

from .loops import patterns_of_tokens
from .memory import content_hash, tokenize

DEFAULT_RESEARCH_CONFIG = {
    "enabled": True,
    "search_provider": "none",
    "search_endpoint": None,
    "fake_corpus": {},
    "trusted_domains": [],
    "max_fetches_per_pulse": 3,
    # Counted statistic only (v1.5.4): there is no daily
    # fetch budget. fetches_today reports the count; it
    # never denies a fetch.
    "max_fetches_per_day": 20,
    # Per-goal exponential backoff (v1.5.4): an unfinished
    # goal waits 1, 2, 4, ... pulses between attempts, up
    # to this cap, so background retries pace themselves
    # and never crowd out interactive asks.
    "goal_backoff_max_pulses": 16,
    # Catalog-backed pulses (v1.5.2): goals worked per pulse
    # when the catalog is the research provider. Fetches are
    # bounded by the catalog's per-ask cap, not by
    # max_fetches_per_pulse.
    "max_catalog_goals_per_pulse": 3,
    "max_results_per_goal": 5,
    "max_chunks_per_fetch": 20,
    "chunk_max_chars": 800,
    "corroboration_threshold": 0.5,
    "staleness_days": 180,
    "stale_retrieval_factor": 0.5,
    # Weak-hit gap (v0.8.1 Fix 3a): minimum acceptable ACT-R
    # cue-match quality for a host ask's best hit. Below it, the
    # ask ledgers `weak_hit` and becomes a research goal even
    # though a hit occurred. <= 0 disables weak-hit gaps.
    "weak_hit_margin": 0.5,
    # Sleep-time canon re-verification (v1.3): during
    # consolidation, canons whose last verification is older
    # than canon_reverify_days are re-checked against the card
    # catalog, at most canon_reverify_max per sleep. An
    # unresolved attempt backs off for
    # canon_reverify_backoff_days so a canon the catalog
    # cannot currently settle is not retried every sleep.
    # canon_reverify_days <= 0 or canon_reverify_max <= 0
    # disables the pass. See consolidation.py.
    "canon_reverify_days": 30,
    "canon_reverify_max": 3,
    "canon_reverify_backoff_days": 7,
}

SHINGLE_SIZE = 3

# Encyclopedia domains (v1.5.4 source-chain rule): these
# republish and cite other sources, so agreement between
# an encyclopedia claim and another claim is one source
# chain, not independent corroboration.
_ENCYCLOPEDIA_DOMAINS = {"wikipedia.org", "wikidata.org",
                         "wiktionary.org", "wikimedia.org"}


class ResearchError(Exception):
    """Plain-language research failure (shown to the user as-is)."""


@dataclass
class SearchResult:
    url: str
    title: str = ""
    snippet: str = ""
    # Inline content for local-corpus providers (fake). Real
    # providers leave this None and the organ fetches the URL
    # through the S4 world interface.
    content: str | None = None


class SearchProvider(Protocol):
    """Search abstraction. Implementations return candidate URLs;
    fetching is always the organ's job, through the S4 gate."""

    name: str

    def search(self, query: str,
               triggered_by: int | None = None) -> list[SearchResult]:
        ...


class FakeSearchProvider:
    """In-memory corpus provider: tests and offline demos.

    Corpus maps URL -> text, or URL -> {"title": ..., "text": ...}.
    Search ranks by query-token overlap with title+text
    (deterministic: score desc, then URL). Results carry inline
    content; the organ still gate-checks every URL through S4
    before ingesting, so allowlist discipline is identical to a
    real fetch. No network is touched.
    """

    name = "fake"

    def __init__(self, corpus: dict | None = None):
        self.corpus: dict[str, dict] = {}
        for url, entry in (corpus or {}).items():
            if isinstance(entry, dict):
                self.corpus[url] = {
                    "title": str(entry.get("title", "")),
                    "text": str(entry.get("text", "")),
                }
            else:
                self.corpus[url] = {"title": "", "text": str(entry)}

    def search(self, query: str,
               triggered_by: int | None = None) -> list[SearchResult]:
        query_tokens = set(tokenize(query))
        scored: list[tuple[int, str]] = []
        for url, entry in self.corpus.items():
            haystack = set(tokenize(entry["title"] + " " + entry["text"]))
            score = len(query_tokens & haystack)
            if score > 0:
                scored.append((-score, url))
        scored.sort()
        return [
            SearchResult(url=url, title=self.corpus[url]["title"],
                         content=self.corpus[url]["text"])
            for _neg_score, url in scored
        ]


class HttpSearchProvider:
    """Owner-configured search endpoint (off unless configured).

    The endpoint is a URL template containing ``{query}`` (or a
    base URL; ``?q=`` is appended). It is fetched through the S4
    world interface — so the endpoint host must be on the world
    allowlist and world HTTP must be enabled, exactly like any
    other fetch. Expected response: JSON, either a list of
    {"url", "title", "snippet"} objects or {"results": [...]}.
    """

    name = "http"

    def __init__(self, endpoint: str | None, world):
        self.endpoint = endpoint
        self.world = world

    def search(self, query: str,
               triggered_by: int | None = None) -> list[SearchResult]:
        if not self.endpoint:
            raise ResearchError(
                "http search provider has no search_endpoint configured")
        if "{query}" in self.endpoint:
            url = self.endpoint.replace("{query}", quote_plus(query))
        else:
            sep = "&" if "?" in self.endpoint else "?"
            url = f"{self.endpoint}{sep}q={quote_plus(query)}"
        result = self.world.fetch_url(url, triggered_by)
        if not result.ok or result.text is None:
            raise ResearchError(f"search endpoint fetch denied/failed: {result.reason}")
        try:
            payload = json.loads(result.text)
        except json.JSONDecodeError as exc:
            raise ResearchError(f"search endpoint returned non-JSON: {exc}") from exc
        items = payload.get("results") if isinstance(payload, dict) else payload
        if not isinstance(items, list):
            raise ResearchError("search endpoint JSON has no results list")
        results: list[SearchResult] = []
        for item in items:
            if isinstance(item, dict) and isinstance(item.get("url"), str):
                results.append(SearchResult(
                    url=item["url"],
                    title=str(item.get("title", "")),
                    snippet=str(item.get("snippet", "")),
                ))
        return results


# -- helpers -------------------------------------------------------------------


def host_of(url: str) -> str:
    return (urlparse(url).hostname or "").lower()


def registrable_domain(url_or_host: str) -> str:
    """Naive registrable domain: last two hostname labels.

    ``www.example.com`` -> ``example.com``. Public-suffix cases
    (``example.co.uk``) collapse to ``co.uk`` under this rule —
    a documented simplification; independence checks err on the
    side of treating such hosts as one source, never two.
    Localhost and IP literals are their own domain."""
    host = host_of(url_or_host) or url_or_host.lower()
    if host == "localhost" or all(c.isdigit() or c == "." for c in host):
        return host
    parts = [p for p in host.split(".") if p]
    if len(parts) >= 2:
        return ".".join(parts[-2:])
    return host


def shingles(tokens: tuple[str, ...]) -> set[tuple[str, ...]]:
    if len(tokens) < SHINGLE_SIZE:
        return {tuple(tokens)} if tokens else set()
    return {tuple(tokens[i:i + SHINGLE_SIZE])
            for i in range(len(tokens) - SHINGLE_SIZE + 1)}


def shingle_overlap(a_tokens: tuple[str, ...], b_tokens: tuple[str, ...]) -> float:
    """Jaccard overlap of word-shingle sets (near-duplicate test)."""
    a, b = shingles(a_tokens), shingles(b_tokens)
    if not a or not b:
        return 0.0
    return len(a & b) / len(a | b)


def chunk_text(text: str, max_chars: int = 800, max_chunks: int = 20) -> list[str]:
    """Split fetched text into ingest-sized chunks (deterministic).

    Paragraphs first; long paragraphs split on sentence
    boundaries; over-long sentences hard-split. Whitespace is
    collapsed so chunk identity (content hash) is stable."""
    chunks: list[str] = []
    for para in text.split("\n\n"):
        para = " ".join(para.split())
        if not para:
            continue
        if len(para) <= max_chars:
            chunks.append(para)
            continue
        current = ""
        for sentence in re.split(r"(?<=[.!?])\s+", para):
            if len(sentence) > max_chars:
                if current:
                    chunks.append(current)
                    current = ""
                for i in range(0, len(sentence), max_chars):
                    chunks.append(sentence[i:i + max_chars])
                continue
            if current and len(current) + 1 + len(sentence) > max_chars:
                chunks.append(current)
                current = sentence
            else:
                current = f"{current} {sentence}".strip()
        if current:
            chunks.append(current)
    return chunks[:max_chunks]


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def research_config_from(store_config: dict | None) -> dict:
    merged = dict(DEFAULT_RESEARCH_CONFIG)
    merged.update((store_config or {}).get("research") or {})
    return merged


def make_provider(config: dict, world):
    kind = str(config.get("search_provider") or "none").lower()
    if kind == "fake":
        return FakeSearchProvider(config.get("fake_corpus") or {})
    if kind == "http":
        return HttpSearchProvider(config.get("search_endpoint"), world)
    return None


def organ_from_config(mind, world, store_config: dict | None) -> "ResearchOrgan":
    config = research_config_from(store_config)
    return ResearchOrgan(mind, world, config=config,
                         provider=make_provider(config, world))


# -- the organ -------------------------------------------------------------------


class ResearchOrgan:
    """Gap -> goal -> gated fetch -> claim -> corroboration."""

    def __init__(self, mind, world, config: dict | None = None, provider=None):
        self.mind = mind
        self.world = world
        merged = dict(DEFAULT_RESEARCH_CONFIG)
        merged.update(config or {})
        self.config = merged
        self.provider = provider
        self._pulse_fetches = 0
        self._pulse_deadline = None
        self._seen_domains: set[str] | None = None
        # Catalog-backed research (v1.5.2): when no search
        # provider is configured but the card catalog is
        # enabled, pulses work goals through the catalog
        # (route + gated fetch + structured claims, same
        # budgets) instead of queueing goals that can never
        # execute. Injected by the session (the catalog
        # wraps this organ, so the consult is a callback,
        # like consolidation's catalog_ask). catalog_enabled
        # is a zero-arg check read at pulse time.
        self.catalog_consult = None
        self.catalog_enabled = None

    # -- config views ----------------------------------------------------------

    @property
    def enabled(self) -> bool:
        return bool(self.config.get("enabled", True))

    @property
    def provider_name(self) -> str:
        if self.provider:
            return getattr(self.provider, "name", "none")
        if self._catalog_active():
            return "catalog"
        return "none"

    def _catalog_active(self) -> bool:
        if self.catalog_consult is None:
            return False
        if self.catalog_enabled is None:
            return True
        try:
            return bool(self.catalog_enabled())
        except Exception:
            return False

    def _trusted_domains(self) -> set[str]:
        return {registrable_domain(str(d))
                for d in (self.config.get("trusted_domains") or [])}

    # -- goals: ledger reconstruction -------------------------------------------

    def goals(self) -> list[dict]:
        """Research goals reconstructed from the ledger (the record)."""
        goals: dict[int, dict] = {}
        for entry in self.mind.ledger.entries():
            data = entry["data"]
            if entry["event"] == "research_goal":
                goals[int(entry["seq"])] = {
                    "id": int(entry["seq"]),
                    "topic": data.get("topic", ""),
                    "trigger": data.get("trigger", ""),
                    "trigger_seq": data.get("trigger_seq"),
                    "status": "open",
                }
                # Corroboration goals (Fix 2b) name their claim.
                if data.get("claim_hash"):
                    goals[int(entry["seq"])]["claim_hash"] = data["claim_hash"]
                    goals[int(entry["seq"])]["claim_domain"] = (
                        data.get("claim_domain", ""))
            elif entry["event"] in ("research_goal_done", "research_goal_failed"):
                goal = goals.get(int(data.get("goal_id", -1)))
                if goal is not None:
                    goal["status"] = ("done" if entry["event"] == "research_goal_done"
                                      else "failed")
                    goal["outcome"] = {k: v for k, v in data.items()
                                       if k != "goal_id"}
        return [goals[k] for k in sorted(goals)]

    def _create_goal(self, topic: str, trigger: str,
                     trigger_seq: int | None,
                     claim_hash: str | None = None,
                     claim_domain: str | None = None) -> dict:
        data = {"topic": topic, "trigger": trigger,
                "trigger_seq": trigger_seq}
        goal = {"topic": topic, "trigger": trigger,
                "trigger_seq": trigger_seq, "status": "open"}
        if claim_hash:
            data["claim_hash"] = claim_hash
            data["claim_domain"] = claim_domain or ""
            goal["claim_hash"] = claim_hash
            goal["claim_domain"] = claim_domain or ""
        entry = self.mind.ledger.append("research_goal", data)
        goal["id"] = int(entry["seq"])
        return goal

    # -- gap detection -------------------------------------------------------------

    def detect_gaps(self) -> list[dict]:
        """Knowledge gaps from the ledger, deduped against goals.

        A gap is skipped when an open goal already covers its
        topic, or when its exact triggering event already produced
        a finished goal (a *new* unanswered ask re-opens the
        question; the same one does not)."""
        entries = self.mind.ledger.entries()
        goals = self.goals()
        open_topics = {" ".join(g["topic"].lower().split())
                       for g in goals if g["status"] == "open"}
        finished_trigger_seqs = {g["trigger_seq"] for g in goals
                                 if g["status"] != "open"
                                 and g["trigger_seq"] is not None}
        gaps: list[dict] = []
        seen_topics: set[str] = set()

        def add(topic: str, trigger: str, trigger_seq: int) -> None:
            norm = " ".join(topic.lower().split())
            if not norm or norm in open_topics or norm in seen_topics:
                return
            if trigger_seq in finished_trigger_seqs:
                return
            seen_topics.add(norm)
            gaps.append({"topic": topic, "trigger": trigger,
                         "trigger_seq": trigger_seq})

        resolved_fragments = {
            e["data"].get("fragment") for e in entries
            if e["event"] == "contradiction_resolved"
        }
        resolved_impasses = {
            e["data"].get("impasse_seq") for e in entries
            if e["event"] == "impasse_resolved"
        }
        for entry in entries:
            data = entry["data"]
            seq = int(entry["seq"])
            if entry["event"] == "soar_impasse":
                # Fix 3b (v1.4.0): a real C2 impasse is a
                # first-class gap. Resolved impasses stay closed;
                # the impasse's own topic is the research topic.
                if seq in resolved_impasses:
                    continue
                add(str(data.get("topic", "")), "soar_impasse", seq)
            elif entry["event"] == "host_query" and not data.get("hits"):
                # Conversational queries (v1.5) are not
                # knowledge gaps: a greeting must never queue
                # research.
                if data.get("conversational"):
                    continue
                add(str(data.get("query", "")), "unanswered_ask", seq)
            elif entry["event"] == "weak_hit":
                # Fix 3a: a hit occurred but matched poorly; the
                # question stays open. Dedupes exactly like an
                # unanswered ask (open topic / finished trigger).
                add(str(data.get("query", "")), "weak_hit", seq)
            elif entry["event"] == "contradiction_detected":
                if data.get("fragment") in resolved_fragments:
                    continue
                frag = self.mind.memory.get(str(data.get("fragment", "")))
                if frag is None:
                    continue
                add(f"resolve contradiction about {data.get('token', '')}",
                    "unresolved_contradiction", seq)
            elif entry["event"] == "collapse_unresolved":
                top = self._top_token()
                if top:
                    add(f"understand {top}", "soar_impasse", seq)
        for goal in self.mind.soar.active_goals():
            if goal.kind == "seek_novelty":
                top = self._top_token()
                if top:
                    add(f"understand {top}", "soar_impasse",
                        self.mind.ledger.head()["seq"])
        return gaps

    def _top_token(self) -> str | None:
        counts = self.mind.memory.pattern_counts()
        if not counts:
            return None
        return max(counts, key=lambda t: (counts[t], t))

    # -- corroboration priority (v0.8.1 Fix 2b) --------------------------------

    def _claim_trigger_seqs(self) -> dict[str, int]:
        """Claim hash -> latest `research_claim` ledger seq.

        The trigger identity for corroboration-goal dedup: one
        corroboration attempt per claim ingest record. A later
        re-fetch of the claim's chunk ledgers a fresh
        `research_claim` (existing_claim merge), which re-arms
        one further attempt."""
        seqs: dict[str, int] = {}
        for entry in self.mind.ledger.entries():
            if entry["event"] == "research_claim":
                h = entry["data"].get("hash")
                if h:
                    seqs[str(h)] = int(entry["seq"])
        return seqs

    def _ensure_corroboration_goals(self, summary: dict) -> None:
        """Open corroboration goals for unpromoted claims (Fix 2b).

        Called once at pulse start: claims that exist when the
        pulse begins get their corroboration sought before
        new-topic goals are worked. (Claims created mid-pulse
        wait for the next pulse — "existing" claims are the
        priority, and mid-pulse spawning churned goals and
        double-fetched URLs in testing.) Eligible: claim-tier
        fragments awaiting corroboration. Contested claims are
        eligible only when trusted domains are configured
        (trusted corroboration is their only web promotion path;
        ordinary corroboration cannot promote them, so fetching
        it would burn budget for nothing). Dedup: no goal when a
        corroboration goal already exists for the claim's current
        ingest record (any status), so a failed attempt does not
        re-open every pulse."""
        goals = self.goals()
        attempted = {g["trigger_seq"] for g in goals
                     if g["trigger"] == "corroboration"}
        trigger_seqs = self._claim_trigger_seqs()
        trusted = self._trusted_domains()
        claims = sorted(
            (f for f in self.mind.memory.fragments()
             if f.tier == "claim" and f.provenance),
            key=lambda f: f.hash)
        for frag in claims:
            if frag.contested and not trusted:
                continue
            trigger_seq = trigger_seqs.get(frag.hash)
            if trigger_seq is None or trigger_seq in attempted:
                continue
            domain = registrable_domain(
                str((frag.provenance or {}).get("url", "")))
            goal = self._create_goal(
                frag.text, "corroboration", trigger_seq,
                claim_hash=frag.hash, claim_domain=domain)
            summary["goals_created"].append(goal["id"])
            attempted.add(trigger_seq)


    # -- budgets ---------------------------------------------------------------------

    def _fetches_today(self) -> int:
        today = datetime.now(timezone.utc).date().isoformat()
        return sum(
            1 for e in self.mind.ledger.entries()
            if e["event"] == "research_fetch" and str(e["ts"])[:10] == today
        )

    def _budget_check(self, url: str, goal_id: int) -> bool:
        """True if a fetch may proceed; refusals are ledgered.

        Only the per-pulse cap refuses (v1.5.4): background
        work paces itself per pulse and per goal (backoff),
        and there is NO daily fetch budget (B, 2026-12-04:
        "shouldnt be a budget"). max_fetches_per_day stays
        in config as a counted statistic (fetches_today),
        never a denial. Interactive asks never pass through
        this check, so background work cannot starve them."""
        per_pulse = int(self.config.get("max_fetches_per_pulse", 3))
        if self._pulse_fetches >= per_pulse:
            self.mind.ledger.append("research_budget_refused", {
                "scope": "pulse", "url": url, "goal_id": goal_id,
                "limit": per_pulse, "used": self._pulse_fetches,
            })
            return False
        return True

    # -- per-goal backoff (v1.5.4) ---------------------------------------------

    def _pulse_index(self) -> int:
        """Pulses completed so far (ledger research_pulse
        events): the clock backoff delays are measured in."""
        return sum(1 for e in self.mind.ledger.entries()
                   if e["event"] == "research_pulse")

    def _goal_deferrals(self) -> dict:
        """goal_id -> (attempts, eligible_pulse) from the
        latest research_goal_deferred event per goal."""
        out: dict = {}
        for entry in self.mind.ledger.entries():
            if entry["event"] != "research_goal_deferred":
                continue
            data = entry["data"]
            out[int(data.get("goal_id", -1))] = (
                int(data.get("attempts", 0)),
                int(data.get("eligible_pulse", 0)))
        return out

    def _defer_goal(self, goal_id: int, summary: dict,
                    reason: str) -> None:
        """Exponential per-goal backoff: a goal that could
        not finish waits 1, 2, 4, 8, ... pulses (capped)
        before its next attempt, ledgered. One stuck goal
        can never monopolize every pulse or crowd out
        interactive asks (which never wait on pulses)."""
        attempts, _eligible = self._goal_deferrals().get(
            goal_id, (0, 0))
        attempts += 1
        try:
            cap = int(self.config.get("goal_backoff_max_pulses", 16))
        except (TypeError, ValueError):
            cap = 16
        delay = min(2 ** (attempts - 1), max(cap, 1))
        eligible = self._pulse_index() + delay
        self.mind.ledger.append("research_goal_deferred", {
            "goal_id": goal_id, "attempts": attempts,
            "delay_pulses": delay, "eligible_pulse": eligible,
            "reason": reason,
        })
        summary.setdefault("goals_deferred", []).append(goal_id)

    def _eligible_goals(self, open_goals: list,
                        summary: dict) -> list:
        """Open goals whose backoff has elapsed, in priority
        order (corroboration first, then ledger order).
        Deferred goals are skipped this pulse, never
        blocking eligible ones."""
        pulse_index = self._pulse_index()
        deferrals = self._goal_deferrals()
        eligible = []
        for goal in open_goals:
            _attempts, eligible_pulse = deferrals.get(
                goal["id"], (0, 0))
            if eligible_pulse > pulse_index:
                summary.setdefault("goals_deferred", []).append(
                    goal["id"])
                continue
            eligible.append(goal)
        return eligible

    # -- fetch --------------------------------------------------------------------------

    def _source_tier(self, url: str) -> str:
        domain = registrable_domain(url)
        if domain in self._trusted_domains():
            return "trusted"
        if domain in self._known_domains():
            return "standard"
        return "unknown"

    def _known_domains(self) -> set[str]:
        if self._seen_domains is None:
            domains: set[str] = set()
            for entry in self.mind.ledger.entries():
                if entry["event"] == "research_fetch" and entry["data"].get("ok"):
                    domains.add(registrable_domain(str(entry["data"].get("url", ""))))
            for frag in self.mind.memory.fragments(include_archived=True):
                if frag.provenance and frag.provenance.get("url"):
                    domains.add(registrable_domain(str(frag.provenance["url"])))
            self._seen_domains = domains
        return self._seen_domains

    def _fetch(self, result: SearchResult, goal_id: int,
               triggered_by: int | None) -> tuple[str | None, str, str]:
        """One gated fetch. Returns (text, status, source_tier) with
        status in ok | denied | failed | budget. The tier is judged
        before the fetch makes the domain "seen". Every outcome is
        ledgered."""
        ledger = self.mind.ledger
        domain = registrable_domain(result.url)
        tier = self._source_tier(result.url)
        if not self._budget_check(result.url, goal_id):
            return None, "budget", tier
        self._pulse_fetches += 1
        if result.content is not None:
            # Local corpus (fake provider): content never leaves
            # the machine, but the URL still passes the S4 gate.
            allowed, reason = self.world.check_fetch(result.url, triggered_by)
            if not allowed:
                ledger.append("research_fetch", {
                    "url": result.url, "ok": False, "reason": reason,
                    "goal_id": goal_id, "via": "fake_corpus",
                    "domain": domain, "source_tier": tier,
                })
                return None, "denied", tier
            text = result.content
            sha = hashlib.sha256(text.encode("utf-8")).hexdigest()
            ledger.append("research_fetch", {
                "url": result.url, "ok": True, "sha256": sha,
                "bytes": len(text.encode("utf-8")), "goal_id": goal_id,
                "via": "fake_corpus", "domain": domain, "source_tier": tier,
            })
        else:
            world_result = self.world.fetch_url(result.url, triggered_by)
            ledger.append("research_fetch", {
                "url": result.url, "ok": world_result.ok,
                "reason": world_result.reason, "sha256": world_result.sha256,
                "bytes": world_result.nbytes, "goal_id": goal_id,
                "via": "world", "domain": domain, "source_tier": tier,
            })
            if not world_result.ok or world_result.text is None:
                return None, ("denied" if "allowlist" in world_result.reason
                              or "disabled" in world_result.reason
                              else "failed"), tier
            text = world_result.text
        self._known_domains().add(domain)
        return text, "ok", tier

    # -- claim ingest ---------------------------------------------------------------------

    def ingest_claim_text(self, text: str, url: str, goal_id: int,
                          source_tier: str | None = None,
                          extra_provenance: dict | None = None) -> list[dict]:
        """Ingest one pre-extracted claim text (catalog path).

        Same trust pipeline as fetched chunks — claim tier,
        provenance, corroboration, contest — without re-chunking:
        the caller (the card catalog) already extracted a
        claim-sized statement. `extra_provenance` merges into the
        fragment provenance (catalog id/tier, structured
        subject/predicate/value used by structured corroboration).
        """
        tier = source_tier or self._source_tier(url)
        provenance = {
            "url": url,
            "domain": registrable_domain(url),
            "fetched_at": _utc_now_iso(),
            "fetched_seq": self.mind.ledger.head()["seq"],
            "sha256": hashlib.sha256(text.encode("utf-8")).hexdigest(),
            "source_tier": tier,
        }
        provenance.update(extra_provenance or {})
        return self._ingest_chunks([text], url, goal_id, tier, provenance)

    def _ingest_claims(self, text: str, url: str, goal_id: int,
                       source_tier: str | None = None) -> list[dict]:
        domain = registrable_domain(url)
        tier = source_tier or self._source_tier(url)
        provenance = {
            "url": url,
            "domain": domain,
            "fetched_at": _utc_now_iso(),
            "fetched_seq": self.mind.ledger.head()["seq"],
            "sha256": hashlib.sha256(text.encode("utf-8")).hexdigest(),
            "source_tier": tier,
        }
        chunks = chunk_text(
            text,
            max_chars=int(self.config.get("chunk_max_chars", 800)),
            max_chunks=int(self.config.get("max_chunks_per_fetch", 20)),
        )
        return self._ingest_chunks(chunks, url, goal_id, tier, provenance)

    def _ingest_chunks(self, chunks: list[str], url: str, goal_id: int,
                       tier: str, provenance: dict) -> list[dict]:
        ledger = self.mind.ledger
        domain = registrable_domain(url)
        claims: list[dict] = []
        for index, chunk in enumerate(chunks):
            chunk_hash = content_hash(chunk)
            before = self.mind.memory.get(chunk_hash)
            self.mind.ingest(chunk, kind="research:claim")
            frag = self.mind.memory.get(chunk_hash)
            if frag is None:
                ledger.append("claim_lost", {
                    "hash": chunk_hash, "url": url, "goal_id": goal_id,
                    "reason": "pruned during ingest pulse",
                })
                # A claim pruned by its own ingest pulse has
                # not been evaluated yet — losing it here
                # loses the answer the fetch just bought
                # (v1.5.4 live gate: the Bengals founding
                # claim pruned itself and the question
                # abstained). Re-add it once with retrieval
                # protection so it survives to evaluation;
                # ordinary retention governs it after that.
                frag = self.mind.memory.add(
                    chunk, kind="research:claim")
                self.mind.memory.grant_protection(
                    [frag.hash], 1.0)
                ledger.append("research_claim", {
                    "hash": frag.hash, "url": url,
                    "domain": domain, "source_tier": tier,
                    "goal_id": goal_id, "chunk_index": index,
                    "readded_after_prune": True,
                })
                frag.tier = "claim"
                frag.provenance = dict(provenance)
                claims.append({"hash": frag.hash,
                               "merged": "readded_after_prune"})
                continue
            if before is not None and before.canon:
                self._recorroborate_canon(frag, url, domain, tier)
                claims.append({"hash": frag.hash, "merged": "canon"})
                continue
            if frag.tier == "rejected":
                ledger.append("research_claim", {
                    "hash": frag.hash, "url": url, "domain": domain,
                    "source_tier": tier, "goal_id": goal_id,
                    "merged": "rejected_held",
                })
                claims.append({"hash": frag.hash, "merged": "rejected_held"})
                continue
            if before is not None and frag.tier == "memory":
                if frag.provenance is None:
                    frag.provenance = dict(provenance)
                ledger.append("research_claim", {
                    "hash": frag.hash, "url": url, "domain": domain,
                    "source_tier": tier, "goal_id": goal_id,
                    "merged": "existing_memory",
                })
                claims.append({"hash": frag.hash, "merged": "existing_memory"})
                continue
            if before is not None:
                ledger.append("research_claim", {
                    "hash": frag.hash, "url": url, "domain": domain,
                    "source_tier": tier, "goal_id": goal_id,
                    "merged": "existing_claim",
                })
                claims.append({"hash": frag.hash, "merged": "existing_claim"})
                continue
            frag.tier = "claim"
            frag.provenance = dict(provenance)
            ledger.append("research_claim", {
                "hash": frag.hash, "url": url, "domain": domain,
                "source_tier": tier, "goal_id": goal_id,
                "chunk_index": index,
            })
            claims.append({"hash": frag.hash, "merged": None})
        return claims

    def _recorroborate_canon(self, canon, url: str, domain: str, tier: str) -> None:
        # Re-corroboration is a use event (v0.8.2): it counts
        # toward provisional-canon confirmation at the next
        # rebirth (strict later-cycle guard applies there).
        self.mind.memory.mark_used([canon.hash], basis="corroboration")
        cleared = False
        if canon.provenance is not None:
            canon.provenance["fetched_at"] = _utc_now_iso()
            canon.provenance["fetched_seq"] = self.mind.ledger.head()["seq"]
            canon.provenance["last_corroborated_by"] = url
        if canon.stale:
            canon.stale = False
            cleared = True
        self.mind.ledger.append("canon_recorroborated", {
            "hash": canon.hash, "url": url, "domain": domain,
            "source_tier": tier, "cleared_stale": cleared,
        })

    # -- corroboration / contest --------------------------------------------------------------

    def _canon_conflicts(self, frag) -> list[dict]:
        """Canon fragments this claim negates (C1 negation rule)."""
        canon_tokens: dict[str, list[str]] = {}
        for other in self.mind.memory.fragments():
            if other.canon:
                for tok in other.tokens:
                    canon_tokens.setdefault(tok, []).append(other.hash)
        conflicts: list[dict] = []
        tokens = frag.tokens
        for i in range(len(tokens) - 1):
            if tokens[i] == "not" and tokens[i + 1] in canon_tokens:
                conflicts.append({
                    "token": tokens[i + 1],
                    "canon_hashes": sorted(set(canon_tokens[tokens[i + 1]])),
                })
                break
        return conflicts

    def _norm_catalog_value(self, value) -> str:
        """Normalize a structured catalog value for comparison
        (shared by match and conflict checks)."""
        text = " ".join(str(value).lower().split()).strip(" .,;:")
        text = "".join(
            ch for ch in unicodedata.normalize("NFKD", text)
            if not unicodedata.combining(ch))
        try:
            number = float(text.replace(",", ""))
            return str(int(number)) if number == int(number) else repr(number)
        except ValueError:
            pass
        tokens = tokenize(text)
        if 1 < len(tokens) <= 4:
            return " ".join(sorted(tokens))
        return text

    def _structured_conflict(self, frag, other) -> bool:
        """Two catalog-structured claims about the same
        subject+predicate carrying different values: a
        contradiction, not corroboration (v1.1)."""
        a = frag.provenance or {}
        b = other.provenance or {}
        for key in ("catalog_subject", "catalog_predicate",
                    "catalog_value"):
            if not a.get(key) or not b.get(key):
                return False
        if " ".join(sorted(set(tokenize(str(a["catalog_subject"]))))) != \
                " ".join(sorted(set(tokenize(str(b["catalog_subject"]))))):
            return False
        if str(a["catalog_predicate"]).strip().lower() != \
                str(b["catalog_predicate"]).strip().lower():
            return False
        return self._norm_catalog_value(a["catalog_value"]) != \
            self._norm_catalog_value(b["catalog_value"])

    def _structured_match(self, frag, other) -> bool:
        """Catalog structured corroboration (v1.0): two claims from
        independent sources whose extracted subject/predicate/value
        agree corroborate each other even when their prose differs
        too much for shingle overlap. Subject comparison is
        token-set based; value comparison normalizes case,
        whitespace, and numeric formatting. Only fragments whose
        provenance carries catalog fields participate — ordinary
        research claims are unaffected."""
        a = frag.provenance or {}
        b = other.provenance or {}
        for key in ("catalog_subject", "catalog_predicate", "catalog_value"):
            if not a.get(key) or not b.get(key):
                return False
        if " ".join(sorted(set(tokenize(str(a["catalog_subject"]))))) != \
                " ".join(sorted(set(tokenize(str(b["catalog_subject"]))))):
            return False
        if str(a["catalog_predicate"]).strip().lower() != \
                str(b["catalog_predicate"]).strip().lower():
            return False

        def norm(value) -> str:
            return self._norm_catalog_value(value)

        return norm(a["catalog_value"]) == norm(b["catalog_value"])

    def _is_model_claim(self, frag) -> bool:
        """Model-tier claims come from ai_service catalog entries
        (another AI answering). Hard rule (B, v1.0): an AI is a
        source, not an oracle — model claims never corroborate
        anything, and a model claim promotes only on corroboration
        from non-model independent sources."""
        return str((frag.provenance or {}).get("catalog_tier", "")) == "model"

    def _is_peer_claim(self, frag) -> bool:
        """Peer claims arrive via swarm canon exchange (v1.5).
        Exchange is not corroboration: a peer's canon is a claim
        with peer provenance, and peer claims never corroborate
        other claims or re-corroborate canons — the same
        exclusion model-tier claims get. A peer claim promotes
        only through the normal trust path on non-peer evidence
        (canon agreement, trusted source, independent domains).
        """
        return bool((frag.provenance or {}).get("peer_instance"))

    def _corroborators(self, frag) -> list[dict]:
        """Independent sources carrying near-duplicate content.

        A corroborator is a different fragment from a different
        registrable domain (canons without web provenance count
        as their own source: ratified knowledge agreeing with a
        claim is corroboration) whose shingle overlap with the
        claim meets the configured threshold — or, for catalog
        claims, whose structured subject/predicate/value matches
        (`_structured_match`). Model-tier fragments are never
        corroborators: AI agreement corroborates nothing.
        Peer (swarm) fragments are never corroborators either:
        exchange is not corroboration (v1.5)."""
        threshold = float(self.config.get("corroboration_threshold", 0.5))
        own_domain = registrable_domain(
            str((frag.provenance or {}).get("url", "")))
        out: list[dict] = []
        for other in self.mind.memory.fragments():
            if other.hash == frag.hash or other.tier == "rejected":
                continue
            if self._is_model_claim(other):
                continue
            if self._is_peer_claim(other):
                continue
            if other.provenance and other.provenance.get("url"):
                domain = registrable_domain(str(other.provenance["url"]))
                tier = str(other.provenance.get("source_tier", "standard"))
                url = str(other.provenance["url"])
            elif other.canon:
                domain = f"canon:{other.hash[:8]}"
                tier = "canon"
                url = ""
            else:
                continue
            if domain == own_domain:
                continue
            if shingle_overlap(frag.tokens, other.tokens) >= threshold \
                    or self._structured_match(frag, other):
                out.append({"hash": other.hash, "url": url,
                            "domain": domain, "source_tier": tier,
                            "catalog_tier": str(
                                (other.provenance or {}).get(
                                    "catalog_tier", "")),
                            "canon": bool(other.canon)})
        out.sort(key=lambda c: (c["domain"], c["hash"]))
        return out

    def _evaluate_claim(self, frag) -> dict:
        """Contest check + promotion decision for one claim."""
        ledger = self.mind.ledger
        outcome = {"hash": frag.hash, "promoted": False, "contested": False}
        conflicts = self._canon_conflicts(frag)
        if conflicts and not frag.contested:
            frag.contested = True
            ledger.append("claim_contested", {
                "hash": frag.hash,
                "url": (frag.provenance or {}).get("url", ""),
                "conflicts": conflicts,
            })
        outcome["contested"] = bool(frag.contested)

        corroborators = self._corroborators(frag)
        frag_model = self._is_model_claim(frag)
        # Agreement with canon re-corroborates the canon (and
        # clears staleness) whether or not the claim promotes.
        # Model-tier agreement does not: an AI echoing canon is
        # not evidence the canon still holds. Peer agreement
        # does not either: swarm exchange is not corroboration
        # (v1.5), so a peer echo never refreshes a canon.
        frag_peer = self._is_peer_claim(frag)
        for corr in corroborators:
            if corr["canon"] and not frag_model and not frag_peer:
                canon = self.mind.memory.get(corr["hash"])
                if canon is not None:
                    prov = frag.provenance or {}
                    self._recorroborate_canon(
                        canon, str(prov.get("url", "")),
                        registrable_domain(str(prov.get("url", ""))),
                        str(prov.get("source_tier", "standard")))

        own_tier = str((frag.provenance or {}).get("source_tier", "standard"))
        # For model claims, "trusted" can only come from a trusted
        # non-model corroborator — the model endpoint being on the
        # owner's trusted list never promotes its own output.
        trusted = (own_tier == "trusted" and not frag_model) or any(
            c["source_tier"] == "trusted" for c in corroborators)
        # Source-chain rule (v1.5.4): an encyclopedia claim
        # and the primary page it cites are one source
        # chain, not two independent sources — agreement
        # between them is not corroboration. The mechanism
        # is the citation chain (encyclopedia domains
        # republish and cite other sources), so encyclopedia
        # domains never count toward independent-domain
        # corroboration, on either side of the pair. A
        # reference-tier data API is not a citing reference
        # work and still corroborates normally.
        own_domain = registrable_domain(
            str((frag.provenance or {}).get("url", "")))
        independent = [c for c in corroborators
                       if c["domain"] not in _ENCYCLOPEDIA_DOMAINS]
        domains = {c["domain"] for c in independent}
        if own_domain not in _ENCYCLOPEDIA_DOMAINS:
            domains.add(own_domain)

        promote = False
        via = None
        if frag.contested:
            if trusted:
                promote = True
                via = "trusted_source" if own_tier == "trusted" \
                    and not frag_model else "trusted_corroboration"
        elif frag_model:
            # Promotion requires corroboration from non-model
            # independent sources: a trusted non-model source, or
            # two independent non-model, non-encyclopedia
            # domains agreeing. The model's own domain never
            # counts toward independence.
            non_model_domains = {c["domain"] for c in independent}
            if trusted:
                promote, via = True, "trusted_corroboration"
            elif len(non_model_domains) >= 2:
                promote, via = True, "corroboration"
        elif own_tier == "trusted":
            promote, via = True, "trusted_source"
        elif independent and len(domains) >= 2:
            promote, via = True, "corroboration"

        if promote:
            was_contested = bool(frag.contested)
            frag.tier = "canon_eligible"
            frag.contested = False
            from .propagation import clear_propagation_flag
            clear_propagation_flag(frag)
            merged = {c["url"] or c["hash"]: c for c in frag.corroborated_by}
            for corr in corroborators:
                merged[corr["url"] or corr["hash"]] = {
                    "hash": corr["hash"], "url": corr["url"],
                    "domain": corr["domain"], "source_tier": corr["source_tier"],
                }
            frag.corroborated_by = [merged[k] for k in sorted(merged)]
            # Learn-on-verify (v1.1): a corroborated claim becomes
            # durable knowledge with its learning provenance
            # attached, and gains retrieval protection so it can
            # complete the canon ladder (3 survivals) without
            # owner ratification. Owner ratify/reject still
            # overrides. Repeat questions then answer from memory
            # instead of re-fetching.
            learned_from = sorted({
                str((frag.provenance or {}).get("url", "")),
                *(c["url"] for c in corroborators if c["url"]),
            } - {""})
            if frag.provenance is not None:
                frag.provenance["learned_from"] = learned_from
                frag.provenance["learned_at"] = _utc_now_iso()
                frag.provenance["learned_via"] = via
            self.mind.grant_retrieval_protection(
                [frag.hash], "learn_on_verify")
            ledger.append("claim_promoted", {
                "hash": frag.hash, "via": via,
                "sources": frag.corroborated_by,
                "was_contested": was_contested,
                "learned_from": learned_from,
            })
            # Contradiction demotion (v1.1): a corroborated claim
            # that structured-conflicts with an existing canon
            # flags that canon contested + stale — it leaves
            # unqualified answers until re-corroborated or
            # owner-ratified. The canon is never deleted.
            for other in self.mind.memory.fragments():
                if other.canon and other.hash != frag.hash \
                        and self._structured_conflict(frag, other):
                    other.contested = True
                    other.stale = True
                    ledger.append("canon_contested", {
                        "canon_hash": other.hash,
                        "claim_hash": frag.hash,
                        "subject": (frag.provenance or {}).get(
                            "catalog_subject", ""),
                        "predicate": (frag.provenance or {}).get(
                            "catalog_predicate", ""),
                        "canon_value": (other.provenance or {}).get(
                            "catalog_value", ""),
                        "claim_value": (frag.provenance or {}).get(
                            "catalog_value", ""),
                        "trigger": "corroborated_catalog_claim",
                    })
                    outcome.setdefault("canons_contested", []).append(
                        other.hash)
                    from .propagation import propagate_correction
                    propagate_correction(
                        self.mind, other.hash,
                        correcting_hash=frag.hash,
                        trigger="corroborated_catalog_claim")
            if was_contested:
                for conflict in conflicts:
                    for canon_hash in conflict["canon_hashes"]:
                        ledger.append("canon_review", {
                            "canon_hash": canon_hash, "present": True,
                            "trigger": "trusted_corroboration",
                            "claim": frag.hash,
                        })
            outcome["promoted"] = True
            outcome["via"] = via
            outcome["contested"] = False
        elif corroborators:
            merged = {c["url"] or c["hash"]: c for c in frag.corroborated_by}
            for corr in corroborators:
                merged[corr["url"] or corr["hash"]] = {
                    "hash": corr["hash"], "url": corr["url"],
                    "domain": corr["domain"], "source_tier": corr["source_tier"],
                }
            frag.corroborated_by = [merged[k] for k in sorted(merged)]
        resolved = self._resolve_impasses_for_claim(frag)
        if resolved:
            outcome["impasses_resolved"] = resolved
        return outcome

    def _resolve_impasses_for_claim(self, frag) -> list[int]:
        """Close open impasses this claim resolves (v1.4.0 Fix 3b).

        A claim resolves an impasse when it covers the impasse's
        missing knowledge: at least half of the impasse's needed
        patterns appear in the claim (patterns under the memory's
        pattern mode, plus raw tokens), or — when the impasse
        names no patterns — at least half its topic tokens do.
        Contested claims never resolve: disputed knowledge does
        not close a knowledge gap. Resolution ledgers
        impasse_resolved linking impasse seq, claim hash, and the
        research goal that ingested the claim.
        """
        if frag.contested or not self.mind.soar.impasses:
            return []
        claim_patterns = set(patterns_of_tokens(
            frag.tokens, self.mind.memory.pattern_mode)) | set(frag.tokens)
        goal_id = None
        for entry in self.mind.ledger.entries():
            if entry["event"] == "research_claim" \
                    and entry["data"].get("hash") == frag.hash:
                goal_id = entry["data"].get("goal_id")
        resolved: list[int] = []
        for record in list(self.mind.soar.impasses):
            needed = [str(p) for p in record.get("needed_patterns", [])]
            if needed:
                matched = sorted(set(needed) & claim_patterns)
                coverage = len(matched) / len(set(needed))
            else:
                topic_tokens = set(tokenize(str(record.get("topic", ""))))
                matched = sorted(topic_tokens & set(frag.tokens))
                coverage = (len(matched) / len(topic_tokens)
                            if topic_tokens else 0.0)
            if coverage < 0.5:
                continue
            if self.mind.soar.resolve_impasse(
                    self.mind.ledger, int(record["seq"]), {
                        "claim_hash": frag.hash,
                        "goal_id": goal_id,
                        "matched_patterns": matched[:8],
                        "coverage": round(coverage, 4),
                        "basis": "claim_ingest",
                    }):
                resolved.append(int(record["seq"]))
        return resolved

    def evaluate_claims(self) -> list[dict]:
        """Public wrapper: contest + promotion pass over all
        claim-tier fragments (used by the catalog organ after
        ingesting catalog claims)."""
        return self._evaluate_claims()

    def _evaluate_claims(self) -> list[dict]:
        outcomes = []
        claims = sorted(
            (f for f in self.mind.memory.fragments() if f.tier == "claim"),
            key=lambda f: f.hash)
        for frag in claims:
            outcomes.append(self._evaluate_claim(frag))
        return outcomes

    # -- goal processing ---------------------------------------------------------------------------

    def _process_goal(self, goal: dict, triggered_by: int | None,
                      summary: dict) -> str:
        """Run one goal. Returns done | failed | budget | error."""
        ledger = self.mind.ledger
        # Corroboration goals (Fix 2b) target one claim: if it
        # already promoted (another goal's fetch corroborated
        # it), the goal is satisfied without spending budget.
        claim = None
        if goal.get("trigger") == "corroboration":
            claim = self.mind.memory.get(str(goal.get("claim_hash", "")))
            if claim is None or claim.tier != "claim":
                ledger.append("research_goal_done", {
                    "goal_id": goal["id"], "fetches_ok": 0,
                    "claims": [], "reason": "claim already resolved",
                })
                summary["goals_done"].append(goal["id"])
                return "done"
        try:
            results = self.provider.search(goal["topic"], triggered_by)
        except ResearchError as exc:
            ledger.append("research_search_failed", {
                "goal_id": goal["id"], "topic": goal["topic"],
                "reason": str(exc),
            })
            summary["errors"].append({"goal_id": goal["id"], "reason": str(exc)})
            self._defer_goal(goal["id"], summary, "search_error")
            return "error"
        if claim is not None:
            # Corroboration must be independent and new: never
            # the claim's own domain, never a source already
            # counted for it, and never a URL already fetched
            # successfully — its content is in memory and was
            # already evaluated, so re-fetching it cannot
            # corroborate anything new (and re-fetch ping-pong
            # between claims' corroboration goals burned budget
            # in testing). Contested claims accept trusted
            # domains only.
            own_domain = str(goal.get("claim_domain") or
                             registrable_domain(
                                 str((claim.provenance or {}).get("url", ""))))
            counted_urls = {str(c.get("url", ""))
                            for c in claim.corroborated_by}
            known_urls = {
                str(e["data"].get("url", ""))
                for e in ledger.entries()
                if e["event"] == "research_fetch" and e["data"].get("ok")
            }
            trusted = self._trusted_domains()
            filtered = []
            for result in results:
                domain = registrable_domain(result.url)
                if (domain == own_domain or result.url in counted_urls
                        or result.url in known_urls):
                    continue
                if claim.contested and domain not in trusted:
                    continue
                filtered.append(result)
            results = filtered
            if not results:
                ledger.append("research_goal_failed", {
                    "goal_id": goal["id"],
                    "reason": "no independent corroboration source found",
                })
                summary["goals_failed"].append(goal["id"])
                return "failed"
        if not results:
            ledger.append("research_goal_failed", {
                "goal_id": goal["id"], "reason": "no search results",
            })
            summary["goals_failed"].append(goal["id"])
            return "failed"
        max_results = int(self.config.get("max_results_per_goal", 5))
        fetched_ok = 0
        goal_claims: list[dict] = []
        denial_reasons: list[str] = []
        # URLs already fetched successfully for this goal are not
        # re-fetched (a budget-limited goal resumes where it left
        # off instead of burning its budget on repeats). A *new*
        # goal may re-fetch the same URL: that is re-corroboration.
        # Fix 2b credit: fetches a corroboration goal made for a
        # claim this goal produced also count — the content was
        # ingested and evaluated, so this goal's fetch plan for
        # that URL is substantively complete.
        produced_claims = {
            str(e["data"].get("hash", ""))
            for e in ledger.entries()
            if e["event"] == "research_claim"
            and int(e["data"].get("goal_id", -1)) == goal["id"]
        }
        credited_goal_ids = {goal["id"]} | {
            g["id"] for g in self.goals()
            if g.get("claim_hash") in produced_claims
        }
        already_fetched = {
            str(e["data"].get("url", ""))
            for e in ledger.entries()
            if e["event"] == "research_fetch"
            and e["data"].get("ok")
            and int(e["data"].get("goal_id", -1)) in credited_goal_ids
        }
        for result in results[:max_results]:
            if result.url in already_fetched:
                fetched_ok += 1
                continue
            text, status, fetch_tier = self._fetch(result, goal["id"], triggered_by)
            if status == "budget":
                summary["budget_exhausted"] = True
                self._defer_goal(goal["id"], summary, "pulse_budget")
                return "budget"
            summary["fetches"] += 1
            if status != "ok" or text is None:
                denial_reasons.append(status)
                continue
            fetched_ok += 1
            goal_claims.extend(self._ingest_claims(
                text, result.url, goal["id"], source_tier=fetch_tier))
            for outcome in self._evaluate_claims():
                if outcome["promoted"]:
                    summary["promotions"].append(outcome["hash"])
                if outcome["contested"]:
                    summary["contested"].append(outcome["hash"])
            if claim is not None and claim.tier != "claim":
                # Corroboration achieved: stop spending budget.
                break
        summary["claims"].extend(c["hash"] for c in goal_claims)
        if fetched_ok == 0:
            ledger.append("research_goal_failed", {
                "goal_id": goal["id"],
                "reason": "all fetches denied or failed",
                "fetch_outcomes": denial_reasons,
            })
            summary["goals_failed"].append(goal["id"])
            return "failed"
        ledger.append("research_goal_done", {
            "goal_id": goal["id"], "fetches_ok": fetched_ok,
            "claims": [c["hash"] for c in goal_claims],
        })
        summary["goals_done"].append(goal["id"])
        return "done"

    def _process_goal_catalog(self, goal: dict, summary: dict) -> str:
        """Work one goal through the card catalog (v1.5.2).

        The consult reuses this goal (no duplicate minting),
        ingests structured claims through the same trust
        pipeline, and marks the goal done when it answers.
        An abstaining consult leaves the goal open — the
        catalog looked and could not ground an answer yet;
        that is not a failure, and a later pulse may retry
        within budget. Returns done | open | error."""
        ledger = self.mind.ledger
        claim = None
        if goal.get("trigger") == "corroboration":
            claim = self.mind.memory.get(str(goal.get("claim_hash", "")))
            if claim is None or claim.tier != "claim":
                ledger.append("research_goal_done", {
                    "goal_id": goal["id"], "fetches_ok": 0,
                    "claims": [], "reason": "claim already resolved",
                })
                summary["goals_done"].append(goal["id"])
                return "done"
        try:
            result = self.catalog_consult(goal["topic"], goal["id"])
        except Exception as exc:
            ledger.append("research_search_failed", {
                "goal_id": goal["id"], "topic": goal["topic"],
                "reason": f"catalog consult failed: "
                          f"{type(exc).__name__}: {exc}"[:200],
            })
            summary["errors"].append({
                "goal_id": goal["id"],
                "reason": f"{type(exc).__name__}: {exc}"[:200]})
            self._defer_goal(goal["id"], summary, "catalog_error")
            return "error"
        if not isinstance(result, dict):
            summary["errors"].append({
                "goal_id": goal["id"],
                "reason": "catalog consult returned no result"})
            self._defer_goal(goal["id"], summary, "catalog_error")
            return "error"
        failures = result.get("failures") or {}
        summary["fetches"] += (int(failures.get("fetches_ok", 0))
                                + int(failures.get("fetches_failed", 0)))
        claim_hashes = [str(c.get("hash")) for c in result.get("claims") or []
                        if c.get("hash")]
        summary["claims"].extend(claim_hashes)
        for claim_hash in claim_hashes:
            frag = self.mind.memory.get(claim_hash)
            if frag is not None and frag.tier == "canon_eligible":
                summary["promotions"].append(claim_hash)
            if frag is not None and frag.contested:
                summary["contested"].append(claim_hash)
        if claim is not None and claim.tier != "claim":
            ledger.append("research_goal_done", {
                "goal_id": goal["id"],
                "fetches_ok": int(failures.get("fetches_ok", 0)),
                "claims": claim_hashes,
                "reason": "corroborated via catalog",
            })
            summary["goals_done"].append(goal["id"])
            return "done"
        if not result.get("abstained"):
            # The catalog consult ledgered research_goal_done
            # for this goal; mirror it in the pulse summary.
            summary["goals_done"].append(goal["id"])
            return "done"
        if int(failures.get("fetches_failed", 0)) > 0:
            summary["errors"].append({
                "goal_id": goal["id"],
                "reason": str(failures.get("first_error") or
                              "catalog lookups failed")[:200]})
        # Still open: back off exponentially so an
        # unanswerable goal retries at widening intervals
        # instead of every pulse (v1.5.4).
        self._defer_goal(goal["id"], summary, "catalog_abstained")
        return "open"

    # -- public operations ----------------------------------------------------------------------------

    def run_pulse(self, triggered_by: int | None,
                  deadline_s: float | None = None) -> dict:
        """One research pulse: detect gaps, create goals, work them."""
        self._pulse_fetches = 0
        import time as _time
        deadline = (_time.monotonic() + deadline_s
                    if deadline_s else None)
        self._pulse_deadline = deadline
        summary: dict = {
            "enabled": self.enabled,
            "provider": self.provider_name,
            "goals_created": [], "goals_done": [], "goals_failed": [],
            "goals_attempted": [], "goals_deferred": [],
            "fetches": 0, "claims": [], "promotions": [], "contested": [],
            "errors": [], "budget_exhausted": False,
        }
        if not self.enabled:
            self.mind.ledger.append("research_pulse", {
                "skipped": "research organ disabled in config",
            })
            return summary
        # Fix 2b: corroboration goals for existing unpromoted
        # claims open before new-topic (gap) goals, and are
        # worked first within the same budgets.
        self._ensure_corroboration_goals(summary)
        for gap in self.detect_gaps():
            goal = self._create_goal(gap["topic"], gap["trigger"],
                                     gap["trigger_seq"])
            summary["goals_created"].append(goal["id"])
        if self.provider is None and self._catalog_active():
            # Catalog-backed research (v1.5.2): queued goals
            # execute through the card catalog — route, gated
            # fetch, structured claims — under the catalog's
            # per-ask cap (v1.5.4: no daily budget; goals
            # pace via per-goal backoff).
            # Provider "none" now means the catalog is off;
            # goals then wait, labeled waiting-on-catalog.
            open_goals = [g for g in self.goals() if g["status"] == "open"]
            open_goals.sort(key=lambda g: (
                0 if g["trigger"] == "corroboration" else 1, g["id"]))
            open_goals = self._eligible_goals(open_goals, summary)
            max_goals = int(self.config.get(
                "max_catalog_goals_per_pulse", 3))
            for goal in open_goals[:max_goals]:
                if deadline is not None and \
                        _time.monotonic() >= deadline:
                    summary["goals_deferred"].append(goal["id"])
                    summary["deadline_deferred"] = True
                    continue
                summary["goals_attempted"].append(goal["id"])
                self._process_goal_catalog(goal, summary)
        elif self.provider is None:
            summary["note"] = ("no search provider configured; goals are "
                               "queued in the ledger")
        else:
            # Priority order (Fix 2b): corroboration goals first
            # (oldest first among them), then new-topic goals in
            # ledger order.
            open_goals = [g for g in self.goals() if g["status"] == "open"]
            open_goals.sort(key=lambda g: (
                0 if g["trigger"] == "corroboration" else 1, g["id"]))
            for goal in self._eligible_goals(open_goals, summary):
                outcome = self._process_goal(goal, triggered_by, summary)
                if outcome == "budget":
                    break
        summary["promotions"] = sorted(set(summary["promotions"]))
        summary["contested"] = sorted(set(summary["contested"]))
        summary["claims"] = sorted(set(summary["claims"]))
        self.mind.ledger.append("research_pulse", {
            "provider": summary["provider"],
            "goals_created": summary["goals_created"],
            "goals_done": summary["goals_done"],
            "goals_failed": summary["goals_failed"],
            "goals_attempted": summary["goals_attempted"],
            "goals_deferred": sorted(set(summary["goals_deferred"])),
            "fetches": summary["fetches"],
            "claims": summary["claims"],
            "promotions": summary["promotions"],
            "contested": summary["contested"],
            "budget_exhausted": summary["budget_exhausted"],
        })
        return summary

    def learn(self, topic: str, triggered_by: int | None) -> dict:
        """Owner-queued topic: create the goal, run a pulse now."""
        topic = " ".join(str(topic).split())
        if not topic:
            raise ResearchError("learn requires a non-empty topic")
        goal = self._create_goal(topic, "owner", triggered_by)
        summary = self.run_pulse(triggered_by)
        goal_now = next((g for g in self.goals() if g["id"] == goal["id"]), goal)
        claim_details = []
        for claim_hash in summary["claims"]:
            frag = self.mind.memory.get(claim_hash)
            if frag is not None:
                claim_details.append({
                    "hash": frag.hash, "tier": frag.tier,
                    "contested": frag.contested, "canon": frag.canon,
                })
        return {
            "ok": True,
            "goal_id": goal["id"],
            "topic": topic,
            "goal_status": goal_now["status"],
            "provider": summary["provider"],
            "fetches": summary["fetches"],
            "claims": summary["claims"],
            "claim_details": claim_details,
            "promotions": summary["promotions"],
            "contested": summary["contested"],
            "budget_exhausted": summary["budget_exhausted"],
            "note": summary.get("note"),
        }

    def status(self) -> dict:
        fragments = self.mind.memory.fragments(include_archived=True)
        claims = [f for f in fragments if f.tier == "claim"]
        return {
            "enabled": self.enabled,
            "provider": self.provider_name,
            "trusted_domains": sorted(self._trusted_domains()),
            "budgets": {
                "max_fetches_per_pulse": int(self.config.get("max_fetches_per_pulse", 3)),
                "max_fetches_per_day": int(self.config.get("max_fetches_per_day", 20)),
                "fetches_today": self._fetches_today(),
            },
            "goals": self.goals(),
            "claims": {
                "uncorroborated": len(claims),
                "contested": sum(1 for f in claims if f.contested),
                "canon_eligible": sum(1 for f in fragments
                                      if f.tier == "canon_eligible"),
                "rejected": sum(1 for f in fragments if f.tier == "rejected"),
            },
            "stale_canons": sorted(f.hash for f in fragments
                                   if f.canon and f.stale),
        }

    # -- owner ratification -------------------------------------------------------------------------------

    def _resolve_fragment(self, fragment_id: str):
        fragment_id = str(fragment_id).strip().lower()
        if not fragment_id:
            raise ResearchError("a fragment id (hash or unique prefix) is required")
        fragments = self.mind.memory.fragments(include_archived=True)
        exact = [f for f in fragments if f.hash == fragment_id]
        if exact:
            return exact[0]
        matches = [f for f in fragments if f.hash.startswith(fragment_id)]
        if not matches:
            raise ResearchError(f"no fragment matches id {fragment_id!r}")
        if len(matches) > 1:
            raise ResearchError(
                f"fragment id {fragment_id!r} is ambiguous "
                f"({len(matches)} matches); use a longer prefix")
        return matches[0]

    def ratify(self, fragment_id: str) -> dict:
        """Owner ratification: claim -> canon-eligible, ledgered."""
        frag = self._resolve_fragment(fragment_id)
        ledger = self.mind.ledger
        if frag.canon:
            # Owner ratification of an existing canon is a
            # reaffirmation (v1.3): it wins over a sleep-time
            # re-verification contest — contested/stale clear
            # and the verification clock refreshes. The canon
            # itself is untouched (removal stays a framework
            # decision); the owner's word settles its standing.
            was_contested = bool(frag.contested)
            was_stale = bool(frag.stale)
            if was_contested or was_stale:
                frag.contested = False
                frag.stale = False
                from .propagation import clear_propagation_flag
                clear_propagation_flag(frag)
                if frag.provenance is None:
                    frag.provenance = {}
                frag.provenance["verified_at"] = _utc_now_iso()
                frag.provenance["verified_by"] = "owner_ratification"
                ledger.append("owner_ratification", {
                    "hash": frag.hash, "ok": True,
                    "effect": "canon_reaffirmed",
                    "was_contested": was_contested,
                    "was_stale": was_stale,
                })
                return {"ok": True, "hash": frag.hash, "tier": frag.tier,
                        "effect": "canon_reaffirmed",
                        "was_contested": was_contested,
                        "was_stale": was_stale}
            ledger.append("owner_ratification", {
                "hash": frag.hash, "ok": True, "effect": "already_canon",
            })
            return {"ok": True, "hash": frag.hash, "tier": frag.tier,
                    "effect": "already_canon"}
        if frag.tier == "memory" and frag.provenance is None:
            ledger.append("owner_ratification", {
                "hash": frag.hash, "ok": True, "effect": "not_a_claim",
            })
            return {"ok": True, "hash": frag.hash, "tier": frag.tier,
                    "effect": "not_a_claim"}
        if frag.archived:
            self.mind.memory.restore_fragment(frag.hash)
        was_contested = bool(frag.contested)
        frag.tier = "canon_eligible"
        frag.contested = False
        from .propagation import clear_propagation_flag
        clear_propagation_flag(frag)
        ledger.append("claim_promoted", {
            "hash": frag.hash, "via": "owner_ratification",
            "sources": frag.corroborated_by, "was_contested": was_contested,
        })
        ledger.append("owner_ratification", {
            "hash": frag.hash, "ok": True, "effect": "promoted",
            "was_contested": was_contested,
        })
        return {"ok": True, "hash": frag.hash, "tier": frag.tier,
                "effect": "promoted", "was_contested": was_contested}

    def reject(self, fragment_id: str) -> dict:
        """Owner rejection: claim archived (never deleted), ledgered.

        Canons cannot be rejected: canon removal is a framework
        decision, not housekeeping."""
        frag = self._resolve_fragment(fragment_id)
        ledger = self.mind.ledger
        if frag.canon:
            reason = ("canon fragments cannot be rejected; canon removal "
                      "is a framework decision")
            ledger.append("owner_rejection", {
                "hash": frag.hash, "ok": False, "reason": reason,
            })
            return {"ok": False, "hash": frag.hash, "reason": reason}
        frag.tier = "rejected"
        frag.contested = False
        self.mind.memory.archive_fragment(frag.hash)
        ledger.append("claim_rejected", {
            "hash": frag.hash,
            "url": (frag.provenance or {}).get("url", ""),
        })
        ledger.append("owner_rejection", {
            "hash": frag.hash, "ok": True, "effect": "archived",
        })
        return {"ok": True, "hash": frag.hash, "tier": frag.tier,
                "effect": "archived"}
