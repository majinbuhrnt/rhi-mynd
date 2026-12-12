# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
"""Card catalog — Mynd's map of where knowledge lives (v1.0).

The catalog is a registry of knowledge sources Mynd can consult
on its own initiative: reference works, scholarly indexes, news
feeds across publisher types, primary government data, earth/
space/life data, code registries, culture. It ships with 60
seed entries (`catalog_seed.json`); owners add their own as JSON
in `<home>/catalog/`, and Mynd may propose new entries from
sources it encounters (ledgered proposals; owner approval
activates them).

Inclusion principle (B, 2026-12-03): the catalog includes
everything — no ideological gatekeeping. Bias is handled by
mechanism, not exclusion:

- declared trust tiers (reference | scholarly | primary_data |
  news | community) weight routing and answer ordering;
- claims earn canon only through corroboration across
  independent sources (the research organ's trust pipeline,
  reused unchanged — catalog claims are research claims with
  richer provenance);
- disagreement between sources is shown with provenance on
  both sides (`catalog_disagreement`), never silently resolved;
- per-source track records are learned from corroboration
  outcomes and feed routing weights within [0.5, 1.5].

Entries declare `publisher_type` as factual metadata (state |
corporate | independent | academic | community | primary).
There are no lean labels: the system shows disagreement, it
does not pre-decide it.

Fetching goes through the S4 world interface only. When the
owner enables the catalog (`catalog.enabled`, default off),
catalog domains form the fetch allowlist; https, robots.txt,
per-source rate limits, and the per-ask fetch cap are all
enforced, and every denial is ledgered. There is no daily
fetch budget (B, 2026-12-04): counts are ledgered statistics,
never denials. Extraction is deterministic:
JSON-path specs for structured APIs, extractive sentence
selection for RSS/text, CSV row claims for grapher data. No
LLM is involved at any step.

Answering (`ask_catalog`): route the question to the top-K
sources, fetch, extract claims, ingest them through the
research trust pipeline, then compose an answer from relevant
claims with per-claim provenance and corroboration status.
When no source yields a relevant claim, Mynd abstains plainly
and the question stays open as a research goal.
"""

from __future__ import annotations

import csv
import hashlib
import html
import io
import json
import os
import re
import time
import unicodedata
import xml.etree.ElementTree as ET
from dataclasses import dataclass, field
from datetime import datetime, timezone
from urllib.parse import quote, quote_plus, urlparse

from .memory import tokenize
from .research import registrable_domain, shingle_overlap
from .world import _classify_fetch_error
from .shape import ATTRIBUTE_LABELS, classify as classify_shape
from .shape import claim_answers_shape
from .shape import gate_claims as shape_gate_claims
from .shape import (
    attribute_values as shape_attribute_values,
    attribution_persons,
    claim_date_stale,
    founding_years,
    incumbent_bound,
    is_definitional,
    lifespan_kind,
    numbers_agree,
    office_tokens,
    persons_match,
    quantity_values as shape_quantity_values,
)

TRUST_TIERS = ("reference", "scholarly", "primary_data", "news", "community",
               "model")
PUBLISHER_TYPES = ("state", "corporate", "independent", "academic",
                   "community", "primary")
RESPONSE_FORMATS = ("json", "rss", "text")
CATEGORIES = ("reference", "scholarly", "books_history", "news",
              "primary_government", "earth_space_life", "code_tech",
              "culture_practical", "search", "ai_services")
ENTRY_TYPES = ("source", "ai_service")

# Routing trust weights. "model" (another AI answering) is the
# lowest tier by design: an AI is a source, not an oracle.
TRUST_WEIGHTS = {"reference": 0.6, "scholarly": 0.6, "primary_data": 0.7,
                 "news": 0.3, "community": 0.2, "model": 0.1}

PLACEHOLDERS = ("query", "query_path", "query_title", "query_map",
                "api_key", "lat", "lon")

DEFAULT_CATALOG_CONFIG = {
    "enabled": False,
    # top_k 5 (v1.5): the shipped default now matches the
    # configuration catalog QA is measured at. At top_k 3,
    # tied general sources (search/Wikidata/Wikipedia) cut
    # each other off and a fresh mind abstained on questions
    # its sources could answer (B's Windows test).
    "top_k": 5,
    "max_fetches_per_ask": 6,
    "max_claims_per_source": 5,
    "approved_proposals": [],
    # Question-shape gating (v1.1): claims must carry the
    # asked-for attribute (a person, a number, a temperature),
    # not merely share tokens with the question.
    "shape_gating": True,
    # Semantic relevance (v1.3): embeddings as an additive,
    # bounded signal — recall of paraphrased claims that miss
    # the lexical gate, plus a small ordering term within
    # shape-passing claims. The shape gate stays a hard gate
    # and the numeric guard is never bypassed semantically.
    # Off by default; the owner enables it (top-level
    # semantic_relevance feeds these keys via the session).
    "semantic_relevance": False,
    "semantic_weight": 0.15,
    "semantic_recall_threshold": 0.35,
    # Fetch retry (v1.5.3): one retry on transient failures
    # (DNS, timeout, connection reset, HTTP 5xx, 429 with
    # Retry-After respected up to the cap). Attempts count
    # against the per-ask budget; 4xx (except 429) never
    # retries. B's Windows ledger showed intermittent DNS
    # failures with later fetches succeeding — no retry
    # existed, so one transient failure sank the source.
    "fetch_retries": 1,
    "fetch_retry_backoff_s": 2.0,
    "fetch_retry_after_cap_s": 10.0,
}

_ID_RE = re.compile(r"^[a-z0-9][a-z0-9_-]*$")
_PLACEHOLDER_RE = re.compile(r"\{([A-Za-z_][A-Za-z0-9_]*)\}")
_STOPWORDS = {
    "what", "who", "whom", "whose", "when", "where", "which", "why",
    "how", "is", "are", "was", "were", "the", "a", "an", "of", "in",
    "on", "at", "to", "for", "and", "or", "did", "does", "do", "tell",
    "me", "about", "please", "give", "show", "find",
}
_TITLE_STOP = {"what", "who", "where", "when", "tell", "me", "about",
               "the", "is", "are", "a", "an", "please"}

# -- search-query derivation (v1.5.3) -------------------------------------
#
# B's v1.5.2 Windows ledger: search-type cards received the
# raw question sentence. Wikidata entity search with "what
# is the oldest tree in the world" returns empty (88 bytes);
# Wikipedia search with topic terms ("oldest tree") returns
# List of oldest trees, Methuselah, Prometheus. Search APIs
# index topics, not sentences, so {query} fills for search
# cards derive topic terms: question words, auxiliaries,
# role verbs, generic scope phrases, and shared routing-
# trigger keywords drop out; content words, numbers,
# named entities, and card-unique topic keywords stay.
# The raw question still drives shape
# gating and relevance — only the outbound query changes,
# and the derived query is ledgered per fetch.

_SEARCH_DROP = _STOPWORDS | {
    "whats", "what's", "whos", "who's", "be", "been", "being",
    "has", "have", "had", "can", "could", "will", "would",
    "shall", "should", "may", "might", "must", "am",
    "wrote", "written", "author", "authored", "invented",
    "discovered", "founded", "formed", "created", "painted",
    "composed", "directed", "won", "leads", "led", "sang",
    "sings", "starred", "acted", "plays", "played",
    "define", "definition", "meaning", "called", "named",
    "right", "now", "currently", "current", "today",
}
_SEARCH_SCOPE_PHRASES = (
    "in the world", "on earth", "in the universe",
    "of all time", "ever recorded",
)
_SEARCH_WORD_RE = re.compile(r"[A-Za-z0-9][A-Za-z0-9._'-]*")


def _protected_search_tokens(tokens: list) -> set:
    """Indices of tokens forming capitalized entity spans
    (v1.5.4): a capitalized span survives derivation even
    when its words look like stopwords ("Today show",
    "The Who"). A span is a run of capitalized tokens not
    starting the question (or starting it with a second
    capitalized token), plus one trailing lowercase token
    when the span's head is itself a drop word ("Today"
    + "show")."""
    protected: set = set()

    def capitalized(tok: str) -> bool:
        return bool(tok) and tok[0].isupper()

    i = 0
    while i < len(tokens):
        tok = tokens[i]
        starts_span = capitalized(tok) and (
            i > 0
            or (i + 1 < len(tokens) and capitalized(tokens[i + 1])))
        if not starts_span:
            i += 1
            continue
        j = i
        while j < len(tokens) and capitalized(tokens[j]):
            protected.add(j)
            j += 1
        # "Today show": the entity continues into a
        # lowercase tail word when the head word alone
        # would be dropped as a stopword.
        if j < len(tokens) and tokens[i].lower() in _SEARCH_DROP:
            tail = tokens[j].lower()
            if tail.isalpha() and len(tail) >= 2:
                protected.add(j)
                j += 1
        i = j
    return protected


def search_query(question: str, drop_keywords=()) -> str:
    """Derive search topic terms from a question.

    Deterministic: scope phrases removed first ("in the
    world" is scope, not topic — it displaced Methuselah
    from Wikipedia's top results live), then question/
    auxiliary/role words and the card's own routing
    keywords drop; remaining content tokens keep order and
    casing, deduped, capped at 12. Capitalized entity
    spans are protected from the drop (v1.5.4): "Today
    show" and "The Who" are entities, not stopwords.
    Falls back to the raw question when nothing survives."""
    text = str(question or "")
    tokens = _SEARCH_WORD_RE.findall(text)
    protected = _protected_search_tokens(tokens)
    # Scope-phrase token sequences drop unless protected.
    scope_drop: set = set()
    lowered_tokens = [t.lower() for t in tokens]
    for phrase in _SEARCH_SCOPE_PHRASES:
        phrase_tokens = phrase.split()
        span = len(phrase_tokens)
        for i in range(len(tokens) - span + 1):
            if lowered_tokens[i:i + span] == phrase_tokens:
                scope_drop.update(range(i, i + span))
    drop = set(_SEARCH_DROP)
    for keyword in drop_keywords or ():
        drop |= set(tokenize(keyword))
    kept: list[str] = []
    seen: set = set()
    for i, tok in enumerate(tokens):
        low = tok.lower()
        if i in scope_drop and i not in protected:
            continue
        if low in seen:
            continue
        if low in drop and i not in protected:
            continue
        if len(low) < 2 and not any(ch.isdigit() for ch in low):
            continue
        seen.add(low)
        kept.append(tok)
        if len(kept) >= 12:
            break
    if not kept:
        return " ".join(text.split())
    return " ".join(kept)


_SEED_KEYWORD_DF: dict | None = None


def _seed_keyword_df() -> dict:
    """Document frequency of keyword tokens across seed
    cards: how many cards list the token as a routing
    keyword. Shared tokens are routing triggers; unique
    tokens are topic terms (see search_query_for)."""
    global _SEED_KEYWORD_DF
    if _SEED_KEYWORD_DF is None:
        df: dict = {}
        for entry in load_seed_entries():
            tokens = set()
            for keyword in entry.keywords:
                tokens |= set(tokenize(keyword))
            for tok in tokens:
                df[tok] = df.get(tok, 0) + 1
        _SEED_KEYWORD_DF = df
    return _SEED_KEYWORD_DF


class CatalogError(Exception):
    """Plain-language catalog failure (shown to the user as-is)."""


def catalog_config_from(store_config: dict | None) -> dict:
    merged = dict(DEFAULT_CATALOG_CONFIG)
    merged.update((store_config or {}).get("catalog") or {})
    return merged


def build_catalog_organ(store, mind, research, embed_service=None):
    """Build the catalog organ for a store home: the shared
    wiring for the session API, the CLI, and the daemon.

    The catalog's S4 world carries an augmented policy: when
    the owner enables the catalog, catalog domains join the
    fetch allowlist and HTTP is on for those hosts. The
    Lattice gate, https rule, and robots checks are the same
    as every other world crossing. The top-level semantic
    switch feeds the catalog semantic keys; an explicit
    catalog.semantic_* setting overrides it."""
    from .embed import semantic_config_from
    from .world import WorldInterface

    raw_config = store.config()
    config = catalog_config_from(raw_config)
    policy = store.world_policy()
    if config.get("enabled"):
        catalog = Catalog(store.home)
        policy.http_enabled = True
        policy.http_allowlist = sorted(
            set(policy.http_allowlist) | set(catalog.domains()))
        # Plain http only for loopback ai_service endpoints
        # (a local model server); every other host stays https.
        if any(e.entry_type == "ai_service" and e.enabled
               and e.host in ("localhost", "127.0.0.1", "::1")
               for e in catalog.entries.values()):
            policy.allow_http_loopback = True
    world = WorldInterface(store.home, policy, mind.gate, mind.ledger)
    world.ensure_dirs()
    sem_cfg = semantic_config_from(raw_config)
    catalog_raw = raw_config.get("catalog") or {}
    config["semantic_relevance"] = bool(
        catalog_raw.get("semantic_relevance", sem_cfg["enabled"]))
    config["semantic_weight"] = catalog_raw.get(
        "semantic_weight", sem_cfg["weight"])
    config["semantic_recall_threshold"] = catalog_raw.get(
        "semantic_recall_threshold", sem_cfg["recall_threshold"])
    return CatalogOrgan(mind, world, research, store.home,
                        config=config, embed_service=embed_service)


# -- entry schema ---------------------------------------------------------------


def _path_syntax_ok(path: str) -> bool:
    if path == "":
        return True
    for seg in path.split("."):
        if seg == "":
            return False
        if seg == "*":
            continue
        if seg.isdigit():
            continue
        if not re.match(r"^[A-Za-z0-9_ -]+$", seg):
            return False
    return True


def validate_entry(entry) -> list[str]:
    """Schema validation. Returns plain-language errors ([] = valid)."""
    errors: list[str] = []
    if not isinstance(entry, dict):
        return ["entry must be a JSON object"]
    eid = entry.get("id")
    if not isinstance(eid, str) or not _ID_RE.match(eid or ""):
        errors.append("id: must match [a-z0-9][a-z0-9_-]* (lowercase slug)")
    for name in ("name", "homepage", "url_template", "terms_note"):
        if not isinstance(entry.get(name), str) or not entry[name].strip():
            errors.append(f"{name}: required non-empty string")
    if entry.get("category") not in CATEGORIES:
        errors.append(f"category: must be one of {', '.join(CATEGORIES)}")
    if entry.get("trust_tier") not in TRUST_TIERS:
        errors.append(f"trust_tier: must be one of {', '.join(TRUST_TIERS)}")
    if entry.get("publisher_type") not in PUBLISHER_TYPES:
        errors.append(
            f"publisher_type: must be one of {', '.join(PUBLISHER_TYPES)}")
    if entry.get("response_format") not in RESPONSE_FORMATS:
        errors.append(
            f"response_format: must be one of {', '.join(RESPONSE_FORMATS)}")
    if entry.get("method", "GET") != "GET":
        errors.append("method: only GET is supported")
    for name in ("domains", "keywords"):
        value = entry.get(name)
        if (not isinstance(value, list) or not value
                or not all(isinstance(v, str) and v.strip() for v in value)):
            errors.append(f"{name}: required non-empty list of strings")
    rate = entry.get("rate_limit_s", 0.5)
    if not isinstance(rate, (int, float)) or isinstance(rate, bool) or rate < 0:
        errors.append("rate_limit_s: must be a number >= 0")
    auth = entry.get("auth", "none")
    if auth not in ("none", "optional_key_env"):
        errors.append("auth: must be 'none' or 'optional_key_env'")
    if auth == "optional_key_env" and not entry.get("auth_env"):
        errors.append("auth_env: required when auth is optional_key_env")
    auth_header = entry.get("auth_header")
    if auth_header is not None and (
            not isinstance(auth_header, str) or not auth_header.strip()):
        errors.append("auth_header: must be a non-empty header name")
    env_params = entry.get("env_params") or {}
    if not isinstance(env_params, dict) or not all(
            isinstance(k, str) and isinstance(v, str) and v.strip()
            for k, v in env_params.items()):
        errors.append("env_params: must map placeholder names to "
                      "environment variable names")
        env_params = {}
    entry_type = entry.get("entry_type", "source")
    if entry_type not in ENTRY_TYPES:
        errors.append(f"entry_type: must be one of {', '.join(ENTRY_TYPES)}")
    if entry.get("robots", "respect") not in ("respect", "api_terms"):
        errors.append("robots: must be 'respect' or 'api_terms'")
    if entry_type == "ai_service":
        if entry.get("trust_tier") != "model":
            errors.append("trust_tier: ai_service entries must use the "
                          "'model' tier")
        if entry.get("category") != "ai_services":
            errors.append("category: ai_service entries use 'ai_services'")
        for name in ("base_url", "model", "auth_env"):
            if not isinstance(entry.get(name), str) \
                    or not entry[name].strip():
                errors.append(f"{name}: required for ai_service entries")
        if entry.get("response_format") != "json":
            errors.append("response_format: ai_service entries use 'json'")
        base = urlparse(str(entry.get("base_url") or ""))
        loopback = base.hostname in ("localhost", "127.0.0.1", "::1")
        if base.scheme != "https" and not (base.scheme == "http" and loopback):
            errors.append("base_url: must be https (http allowed only "
                          "for loopback model servers)")
        if entry.get("url_template") != str(
                entry.get("base_url") or "").rstrip("/") + "/chat/completions":
            errors.append("url_template: ai_service entries use "
                          "<base_url>/chat/completions")

    template = entry.get("url_template") or ""
    placeholders = _PLACEHOLDER_RE.findall(template)
    allowed_placeholders = list(PLACEHOLDERS) + sorted(env_params)
    unknown = [p for p in placeholders if p not in allowed_placeholders]
    if unknown:
        errors.append(
            f"url_template: unknown placeholder(s) {unknown}; "
            f"allowed: {', '.join(allowed_placeholders)}")
    probe = _PLACEHOLDER_RE.sub("x", template)
    parts = urlparse(probe)
    loopback = parts.hostname in ("localhost", "127.0.0.1", "::1")
    if parts.scheme != "https" and not (
            entry_type == "ai_service" and parts.scheme == "http" and loopback):
        errors.append("url_template: scheme must be https")
    if not parts.netloc or ("." not in parts.netloc and not loopback):
        errors.append("url_template: must contain a valid host")
    if "query_map" in placeholders:
        qmap = entry.get("query_map")
        if not isinstance(qmap, dict) or not qmap:
            errors.append("query_map: required non-empty object when "
                          "url_template uses {query_map}")
    depends = entry.get("depends_on")
    if depends is not None:
        if not isinstance(depends, dict) or not depends.get("entry") \
                or not isinstance(depends.get("fills"), dict):
            errors.append("depends_on: must be {entry, fills{placeholder: path}}")
        else:
            for ph, path in depends["fills"].items():
                if not re.match(r"^[A-Za-z_][A-Za-z0-9_]*$", str(ph)):
                    errors.append(f"depends_on.fills: bad placeholder name {ph!r}")
                if not _path_syntax_ok(str(path)):
                    errors.append(f"depends_on.fills[{ph}]: bad JSON path")
            if "place_query" in depends \
                    and not isinstance(depends["place_query"], bool):
                errors.append("depends_on.place_query: must be a boolean")

    extraction = entry.get("extraction")
    if not isinstance(extraction, dict):
        errors.append("extraction: required object")
        return errors
    kind = extraction.get("kind")
    fmt = entry.get("response_format")
    if kind not in ("json", "rss", "text", "csv", "search_results", "ai_chat"):
        errors.append("extraction.kind: must be json, rss, text, csv, "
                      "search_results, or ai_chat")
    if fmt == "json" and kind not in ("json", "search_results", "ai_chat"):
        errors.append("extraction.kind: json responses need kind 'json', "
                      "'search_results', or 'ai_chat'")
    if fmt == "rss" and kind != "rss":
        errors.append("extraction.kind: rss responses need kind 'rss'")
    if entry_type == "ai_service" and kind != "ai_chat":
        errors.append("extraction.kind: ai_service entries use 'ai_chat'")
    if kind == "search_results":
        if extraction.get("items_path") is not None and not _path_syntax_ok(
                str(extraction["items_path"])):
            errors.append("extraction.items_path: bad JSON path")
        for name in ("title_field", "snippet_field", "url_field"):
            value = extraction.get(name)
            if not isinstance(value, str) or not value.strip() \
                    or not _path_syntax_ok(value) or "*" in value:
                errors.append(f"extraction.{name}: required JSON path "
                              "(wildcards not allowed)")
    if kind == "json":
        items_path = extraction.get("items_path")
        if items_path is not None and not _path_syntax_ok(str(items_path)):
            errors.append("extraction.items_path: bad JSON path")
        fields = extraction.get("fields")
        if not isinstance(fields, dict) or not fields:
            errors.append("extraction.fields: required non-empty object "
                          "of name -> JSON path")
            fields = {}
        for fname, fpath in fields.items():
            if isinstance(fpath, dict):
                # Formatted field: {"path": ..., "format": ...}.
                # person_names renders an author list as readable
                # names (Crossref/OpenAlex/Semantic Scholar shapes).
                if set(fpath) - {"path", "format"} \
                        or fpath.get("format") != "person_names" \
                        or not _path_syntax_ok(str(fpath.get("path", ""))) \
                        or "*" in str(fpath.get("path", "")):
                    errors.append(
                        f"extraction.fields[{fname}]: formatted fields "
                        "must be {path, format: 'person_names'} with a "
                        "wildcard-free JSON path")
            elif not _path_syntax_ok(str(fpath)) or "*" in str(fpath):
                errors.append(f"extraction.fields[{fname}]: bad JSON path "
                              "(wildcards not allowed in field paths)")
        template_text = extraction.get("claim_template")
        if not isinstance(template_text, str) or not template_text.strip():
            errors.append("extraction.claim_template: required string")
        else:
            allowed = set(fields) | {"query", "lat", "lon", "joined"}
            if isinstance(entry.get("depends_on"), dict):
                allowed |= set((entry["depends_on"].get("fills") or {}).keys())
            used = set(_PLACEHOLDER_RE.findall(template_text))
            bad = used - allowed
            if bad:
                errors.append(
                    f"extraction.claim_template: unknown field(s) {sorted(bad)}; "
                    f"fields are {sorted(fields)} plus query/lat/lon/joined")
        for name in ("subject_field", "value_field", "join_field",
                     "title_field"):
            value = extraction.get(name)
            if value is not None and value not in fields:
                errors.append(f"extraction.{name}: {value!r} is not a field")
        required = extraction.get("required") or []
        for name in required:
            if name not in fields:
                errors.append(f"extraction.required: {name!r} is not a field")
        if not isinstance(extraction.get("predicate"), str) \
                or not extraction["predicate"].strip():
            errors.append("extraction.predicate: required string")
        if extraction.get("follow_template") and not extraction.get(
                "follow_field"):
            fph = _PLACEHOLDER_RE.findall(str(extraction["follow_template"]))
            if set(fph) - {"ids"}:
                errors.append("extraction.follow_template: only {ids} "
                              "placeholder is supported")
            if not extraction.get("ids_path") or not _path_syntax_ok(
                    str(extraction["ids_path"])):
                errors.append("extraction.ids_path: required with follow_template")
        if extraction.get("follow_path") and not _path_syntax_ok(
                str(extraction["follow_path"])):
            errors.append("extraction.follow_path: bad JSON path")
        if extraction.get("follow_field"):
            if extraction["follow_field"] not in fields:
                errors.append("extraction.follow_field: must name a field")
            ft = str(extraction.get("follow_template") or "")
            if "{id}" not in ft or not ft.startswith("https://"):
                errors.append("extraction.follow_template: with "
                              "follow_field it must be an https URL "
                              "containing {id}")
            if extraction.get("follow_kind") not in (None, "text", "json"):
                errors.append("extraction.follow_kind: must be 'text' "
                              "or 'json'")
    if kind in ("rss", "text", "ai_chat"):
        ms = extraction.get("max_sentences", 3)
        if not isinstance(ms, int) or isinstance(ms, bool) or ms < 1:
            errors.append("extraction.max_sentences: must be an integer >= 1")
    if kind == "csv":
        if not isinstance(extraction.get("claim_template"), str):
            errors.append("extraction.claim_template: required string")
    return errors


@dataclass
class CatalogEntry:
    id: str
    name: str
    homepage: str
    category: str
    domains: list
    keywords: list
    url_template: str
    response_format: str
    extraction: dict
    trust_tier: str
    publisher_type: str
    terms_note: str
    method: str = "GET"
    rate_limit_s: float = 0.5
    auth: str = "none"
    auth_env: str | None = None
    auth_default: str | None = None
    auth_header: str | None = None     # send key as this header, not URL
    env_params: dict | None = None     # placeholder -> env var name
    entry_type: str = "source"         # source | ai_service
    base_url: str | None = None        # ai_service: OpenAI-compatible base
    model: str | None = None           # ai_service: model name
    # robots posture: "respect" (S4 robots.txt check applies) or
    # "api_terms" (documented public API; the card's terms and
    # rate limit govern, robots.txt — written for web crawlers —
    # is not consulted; the skip is ledgered).
    robots: str = "respect"
    # Admit subdomains of this card's registrable domain to the
    # fetch allowlist (sources serving from CDN shard hosts).
    allow_subdomains: bool = False
    enabled_default: bool = True
    general: bool = False
    query_map: dict | None = None
    depends_on: dict | None = None
    origin: str = "seed"          # seed | owner
    enabled: bool = True          # resolved (default + overrides)

    @classmethod
    def from_dict(cls, data: dict, origin: str = "seed") -> "CatalogEntry":
        entry = cls(
            id=data["id"], name=data["name"], homepage=data["homepage"],
            category=data["category"], domains=list(data["domains"]),
            keywords=list(data["keywords"]),
            url_template=data["url_template"],
            response_format=data["response_format"],
            extraction=dict(data["extraction"]),
            trust_tier=data["trust_tier"],
            publisher_type=data["publisher_type"],
            terms_note=data["terms_note"],
            method=data.get("method", "GET"),
            rate_limit_s=float(data.get("rate_limit_s", 0.5)),
            auth=data.get("auth", "none"),
            auth_env=data.get("auth_env"),
            auth_default=data.get("auth_default"),
            auth_header=data.get("auth_header"),
            env_params=data.get("env_params"),
            entry_type=data.get("entry_type", "source"),
            base_url=data.get("base_url"),
            model=data.get("model"),
            robots=data.get("robots", "respect"),
            allow_subdomains=bool(data.get("allow_subdomains", False)),
            enabled_default=bool(data.get("enabled_default", True)),
            general=bool(data.get("general", False)),
            query_map=data.get("query_map"),
            depends_on=data.get("depends_on"),
            origin=origin,
        )
        entry.enabled = entry.enabled_default
        return entry

    def to_dict(self) -> dict:
        data = {
            "id": self.id, "name": self.name, "homepage": self.homepage,
            "category": self.category, "domains": list(self.domains),
            "keywords": list(self.keywords),
            "url_template": self.url_template, "method": self.method,
            "response_format": self.response_format,
            "extraction": dict(self.extraction),
            "trust_tier": self.trust_tier, "rate_limit_s": self.rate_limit_s,
            "auth": self.auth, "auth_env": self.auth_env,
            "publisher_type": self.publisher_type,
            "terms_note": self.terms_note,
            "enabled_default": self.enabled_default,
        }
        if self.auth_default is not None:
            data["auth_default"] = self.auth_default
        if self.auth_header:
            data["auth_header"] = self.auth_header
        if self.env_params:
            data["env_params"] = dict(self.env_params)
        if self.entry_type != "source":
            data["entry_type"] = self.entry_type
            data["base_url"] = self.base_url
            data["model"] = self.model
        if self.robots != "respect":
            data["robots"] = self.robots
        if self.allow_subdomains:
            data["allow_subdomains"] = True
        if self.general:
            data["general"] = True
        if self.query_map:
            data["query_map"] = self.query_map
        if self.depends_on:
            data["depends_on"] = self.depends_on
        return data

    @property
    def host(self) -> str:
        probe = _PLACEHOLDER_RE.sub("x", self.url_template)
        return (urlparse(probe).hostname or "").lower()

    def build_url(self, question: str, fills: dict | None = None,
                  api_key: str | None = None) -> str | None:
        """Fill the URL template. None when a needed fill is missing
        (query_map has no match, dependency fill absent, an
        env_params variable unset)."""
        fills = fills or {}
        url = self.url_template
        for placeholder, env_name in (self.env_params or {}).items():
            token = "{" + placeholder + "}"
            if token in url:
                value = os.environ.get(env_name)
                if not value:
                    return None
                url = url.replace(token, quote(str(value), safe=""))
        if "{query_map}" in url:
            mapped = None
            for map_key, map_value in (self.query_map or {}).items():
                if set(tokenize(map_key)) <= set(tokenize(question)):
                    mapped = map_value
                    break
            if mapped is None:
                return None
            url = url.replace("{query_map}", str(mapped))
        url = url.replace("{query_title}", _title_query(question))
        url = url.replace("{query_path}",
                          quote(self._entity_query(question), safe=""))
        url = url.replace("{query}", quote_plus(
            self.search_query_for(question) or question.strip()))
        if "{api_key}" in url:
            if api_key is None:
                return None
            url = url.replace("{api_key}", quote(str(api_key), safe=""))
        for name in ("lat", "lon"):
            if "{" + name + "}" in url:
                if name not in fills:
                    return None
                url = url.replace("{" + name + "}", quote(str(fills[name]), safe=""))
        if _PLACEHOLDER_RE.search(url):
            return None
        return url

    def search_query_for(self, question: str) -> str | None:
        """Derived topic terms for this entry's {query} fill,
        or None when the entry does not use {query}. Every
        seed {query} card is a search API (entity, title,
        dataset, or web search); all of them index topics,
        not question sentences (v1.5.3).

        Card keywords drop only when they are shared routing
        triggers (the token appears in the keywords of 3+
        seed cards: paper, study, dataset, news...). A
        card-unique keyword is a topic term, not a trigger:
        dropping "mortality" from a CDC dataset search
        starved the query and returned provisional-count
        datasets instead of Leading Causes of Death (live
        QA regression, fixed here)."""
        if "{query}" not in self.url_template:
            return None
        df = _seed_keyword_df()
        drop = [tok for keyword in self.keywords
                for tok in tokenize(keyword) if df.get(tok, 0) >= 3]
        return search_query(question, drop_keywords=drop)

    def _entity_query(self, question: str) -> str:
        """Reduce a question to the entity a path-style API expects.

        Path APIs (country name, package name, compound name)
        404 on full questions. Deterministic reduction: drop
        question stopwords and this entry's own routing keywords
        (the words that selected the source are not the entity),
        keep original casing. DOIs pass through untouched."""
        stripped = question.strip()
        if re.match(r"^10\.\d{4,9}/\S+$", stripped):
            return stripped
        drop = set(_STOPWORDS)
        for keyword in list(self.keywords) + list(self.domains):
            drop |= set(tokenize(keyword))
        kept = [tok for tok in re.findall(r"[A-Za-z0-9][A-Za-z0-9._-]*",
                                          question)
                if tok.lower() not in drop]
        return " ".join(kept) if kept else stripped


def _title_query(question: str) -> str:
    tokens = [t for t in tokenize(question)]
    while tokens and tokens[0] in _TITLE_STOP:
        tokens.pop(0)
    if not tokens:
        tokens = list(tokenize(question))
    return "_".join(t.capitalize() for t in tokens)


# -- place queries + title relevance (v1.0.3 audit fix, cluster 2) -------------
#
# The 2026-12-03 functional audit found two relevance failures in
# the catalog: a weather question geocoded to "Current" (Bahamas)
# because the geocoding query carried the word "current" and the
# dependency fills blindly took results[0]; and a scholarly
# "who wrote" question answered with near-title decoy papers
# because extraction carried no authors and no title matching.
# Place dependencies now query by place-bearing tokens and
# validate the chosen result against them; title-bearing entries
# prefer exact title matches and abstain on title queries that
# only decoys match.

_PLACE_DROP = _STOPWORDS | {
    "today", "tomorrow", "now", "right", "current", "currently",
    "weather", "forecast", "temperature", "outside", "like",
}
_WORD_RE = re.compile(r"[A-Za-z0-9][A-Za-z0-9._'-]*")


def _capitalized_runs(question: str) -> list[list[str]]:
    """Runs of consecutive capitalized word tokens.

    The sentence-initial token is skipped when it is a stopword
    ("What..."), so question words do not start a run."""
    tokens = _WORD_RE.findall(question)
    runs: list[list[str]] = []
    current: list[str] = []
    for i, tok in enumerate(tokens):
        capitalized = tok[:1].isupper() and not tok.isupper()
        if i == 0 and tok.lower() in _STOPWORDS:
            capitalized = False
        if capitalized:
            current.append(tok)
        elif current:
            runs.append(current)
            current = []
    if current:
        runs.append(current)
    return runs


def _place_query(question: str) -> str:
    """Reduce a question to its place phrase, or "" if none found.

    Prefers the tokens after the last in/at/near ("weather in
    Dayton, Ohio" -> "Dayton Ohio"), then the longest
    capitalized run. Generic weather/time words are dropped so
    "current" can never become the place."""
    matches = list(re.finditer(r"\b(?:in|at|near)\b", question,
                               re.IGNORECASE))
    if matches:
        tail = question[matches[-1].end():]
        kept = [tok for tok in _WORD_RE.findall(tail)
                if tok.lower() not in _PLACE_DROP]
        if kept:
            return " ".join(kept)
    runs = _capitalized_runs(question)
    if runs:
        best = max(runs, key=len)
        kept = [tok for tok in best if tok.lower() not in _PLACE_DROP]
        if kept:
            return " ".join(kept)
    return ""


def _looks_like_title_query(question: str) -> bool:
    """True when the question names a work by a capitalized
    multi-word title ("Attention Is All You Need")."""
    return any(len(run) >= 3 for run in _capitalized_runs(question))


def _title_coverage(title: str, question: str) -> float:
    """Fraction of the title's content tokens named in the question."""
    title_tokens = _content_tokens(title)
    if not title_tokens:
        return 0.0
    return len(title_tokens & _content_tokens(question)) / len(title_tokens)


TITLE_MATCH_COVERAGE = 0.8
TITLE_QUERY_COVERAGE = 0.65


def _contiguous(needle: tuple, haystack: tuple) -> bool:
    """True when `needle` appears as a contiguous run in `haystack`."""
    if not needle or len(needle) > len(haystack):
        return False
    n = len(needle)
    return any(haystack[i:i + n] == needle
               for i in range(len(haystack) - n + 1))


def _title_filter(items: list, titles: list, question: str,
                  abstain_on_half_match: bool = True) -> list:
    """Keep title-matched items; abstain on decoy-only title queries.

    `items` and `titles` are parallel. Matching is two-tier:

    Tier 1 (exact): the title's token sequence appears
    contiguously in the question, and — when the question names
    a capitalized title — that named sequence appears in the
    title. Contiguity is what separates "Attention Is All You
    Need" from the subset decoy "Is Attention All You Need?",
    whose content tokens are identical but whose word order the
    question never said.

    Tier 2 (coverage): at least 0.8 of the title's content
    tokens are named in the question. Tier 2 applies only when
    the question does not name a capitalized title; on a named-
    title query a coverage match can still be a subset decoy.

    When the question is a title query (a capitalized title, or
    — for work-search APIs — some item covering >= 0.65) but
    nothing matches, the entry abstains: presenting a decoy as
    the answer to "who wrote X" is a sourced falsehood. Topic
    searches (no title named) keep every item. News feeds pass
    abstain_on_half_match=False: a headline half-matching a
    question is ordinary news relevance, not a decoy work."""
    if not items:
        return items
    q_seq = tokenize(question)
    runs = _capitalized_runs(question)
    named_seq = tuple(tokenize(" ".join(max(runs, key=len)))) if runs else ()
    coverages = [_title_coverage(t, question) for t in titles]
    tier1 = []
    tier2 = []
    for item, title, cov in zip(items, titles, coverages):
        t_seq = tokenize(title)
        if len(t_seq) >= 2 and _contiguous(t_seq, q_seq) and (
                not named_seq or _contiguous(named_seq, t_seq)):
            tier1.append(item)
        elif cov >= TITLE_MATCH_COVERAGE:
            tier2.append(item)
    if tier1:
        return tier1
    named_title_query = bool(named_seq) and len(named_seq) >= 3
    if tier2 and not named_title_query:
        return tier2
    if named_title_query or (
            abstain_on_half_match
            and max(coverages, default=0.0) >= TITLE_QUERY_COVERAGE):
        return []
    return items


def _person_names(value) -> str:
    """Render an author list as readable names.

    Handles the scholarly API shapes: Crossref
    [{given, family}], Semantic Scholar/DOAJ [{name}], OpenAlex
    [{author: {display_name}}]. Caps at six names + et al."""
    if not isinstance(value, list):
        return coerce(value)
    names = []
    for item in value:
        name = ""
        if isinstance(item, dict):
            name = str(item.get("name") or item.get("literal") or "")
            if not name:
                given = str(item.get("given") or "")
                family = str(item.get("family") or "")
                name = f"{given} {family}".strip()
            if not name and isinstance(item.get("author"), dict):
                name = str(item["author"].get("display_name")
                           or item["author"].get("name") or "")
            if not name:
                name = str(item.get("display_name") or "")
        else:
            name = coerce(item)
        name = " ".join(name.split())
        if name:
            names.append(name)
    if len(names) > 6:
        return ", ".join(names[:6]) + ", et al."
    return ", ".join(names)


_PLACE_NAME_FIELDS = ("name", "display_name", "city")
_PLACE_ADMIN_FIELDS = ("admin1", "admin2", "admin3", "state", "region",
                       "country", "country_code")


def _indexed_list_prefix(paths: dict):
    """(prefix, index) when every fill path indexes one list.

    "results.0.latitude" + "results.0.name" -> ("results", 0).
    Returns None when paths do not share an indexed prefix."""
    prefix = None
    index = None
    for path in paths.values():
        segs = str(path).split(".")
        digit_at = next((i for i, s in enumerate(segs) if s.isdigit()),
                        None)
        if digit_at is None or digit_at == 0:
            return None
        this_prefix = ".".join(segs[:digit_at])
        if prefix is None:
            prefix, index = this_prefix, int(segs[digit_at])
        elif this_prefix != prefix or int(segs[digit_at]) != index:
            return None
    if prefix is None:
        return None
    return prefix, index


def _validated_place_index(results, place_tokens: set):
    """Index of the geocode result that matches the place tokens.

    A candidate validates when its name shares a place token, or
    its name+admin+country fields share two. Highest score wins;
    ties keep provider order. None when nothing validates."""
    if not isinstance(results, list) or not results:
        return None
    best_index = None
    best_score = 0
    for i, item in enumerate(results):
        if not isinstance(item, dict):
            continue
        name_tokens = set()
        for field_name in _PLACE_NAME_FIELDS:
            name_tokens |= set(tokenize(str(item.get(field_name) or "")))
        admin_tokens = set()
        for field_name in _PLACE_ADMIN_FIELDS:
            admin_tokens |= set(tokenize(str(item.get(field_name) or "")))
        name_overlap = len(place_tokens & name_tokens)
        total_overlap = len(place_tokens & (name_tokens | admin_tokens))
        if name_overlap < 1 and total_overlap < 2:
            continue
        score = total_overlap * 2 + name_overlap
        if score > best_score:
            best_score = score
            best_index = i
    return best_index


# -- JSON path + coercion ---------------------------------------------------------


def resolve_items(obj, path):
    """Resolve an items_path to a list of items (dicts expected)."""
    if path is None:
        return [obj] if isinstance(obj, dict) else []
    if path == "":
        return obj if isinstance(obj, list) else [obj]
    current = [obj]
    for seg in str(path).split("."):
        nxt = []
        for node in current:
            if seg == "*":
                if isinstance(node, dict):
                    nxt.extend(node[k] for k in sorted(node)
                               if isinstance(node[k], dict))
                elif isinstance(node, list):
                    nxt.extend(node)
            elif seg.isdigit():
                if isinstance(node, list) and int(seg) < len(node):
                    nxt.append(node[int(seg)])
            elif isinstance(node, dict) and seg in node:
                nxt.append(node[seg])
        current = nxt
        if not current:
            break
    out = []
    for node in current:
        if isinstance(node, list):
            out.extend(c for c in node if isinstance(c, dict))
        elif isinstance(node, dict):
            out.append(node)
    return out


def resolve_value(obj, path):
    """Resolve a single field path; None when absent."""
    if path is None:
        return None
    current = obj
    for seg in str(path).split("."):
        if seg.isdigit():
            if isinstance(current, list) and int(seg) < len(current):
                current = current[int(seg)]
            else:
                return None
        elif isinstance(current, dict) and seg in current:
            current = current[seg]
        else:
            return None
    return current


def coerce(value, cap: int = 500) -> str:
    if value is None:
        return ""
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, float):
        text = str(int(value)) if value == int(value) else repr(value)
    elif isinstance(value, int):
        text = str(value)
    elif isinstance(value, list):
        text = ", ".join(coerce(v, cap) for v in value[:6] if coerce(v, cap))
    elif isinstance(value, dict):
        # Scalar maps (exchange-rate tables) render in full up
        # to the char cap: truncating at 5 keys silently cut
        # EUR out of the Frankfurter claim (v1.2 live run).
        text = ", ".join(f"{k} {coerce(value[k], cap)}"
                         for k in sorted(value)[:40])
    else:
        text = str(value)
    # Some sources embed HTML markup/entities in text fields
    # (the CIA Factbook mirror does); claims carry words, not
    # tags — "Bras&iacute;lia" must read "Brasília".
    text = html.unescape(text)
    text = re.sub(r"<[^>]+>", " ", text)
    text = " ".join(text.split())
    return text[:cap]


def _normalize_value(value: str) -> str:
    text = " ".join(str(value).lower().split()).strip(" .,;:")
    # Diacritic-insensitive: "Brasília" and "Brasilia" are the
    # same value, not a disagreement.
    text = "".join(ch for ch in unicodedata.normalize("NFKD", text)
                   if not unicodedata.combining(ch))
    try:
        number = float(text.replace(",", ""))
        return str(int(number)) if number == int(number) else repr(number)
    except ValueError:
        pass
    # Short values compare as token sets: "Austen, Jane" and
    # "Jane Austen" are the same value in different name order,
    # not a disagreement. Longer values keep word order.
    tokens = tokenize(text)
    if 1 < len(tokens) <= 4:
        return " ".join(sorted(tokens))
    return text


def _normalize_subject(subject: str) -> str:
    return " ".join(sorted(set(tokenize(subject or ""))))


# -- extraction ---------------------------------------------------------------------


@dataclass
class ExtractResult:
    claims: list = field(default_factory=list)
    follow_url: str | None = None
    follow_ids: list | None = None
    follow_subject: str = ""       # subject for follow-hop claims


def _claim(entry: CatalogEntry, text: str, subject: str, predicate: str,
           value: str, url: str, tier: str | None = None,
           publisher_type: str | None = None) -> dict:
    return {
        "text": text[:800],
        "subject": subject or "",
        "predicate": predicate or "",
        "value": value or "",
        "catalog_id": entry.id,
        "source_name": entry.name,
        "tier": tier or entry.trust_tier,
        "publisher_type": publisher_type or entry.publisher_type,
        "url": url,
    }


def _fill_template(template: str, values: dict) -> str:
    # Drop ", "-separated segments whose placeholders all resolved
    # empty, so optional fields (authors, population) leave no
    # dangling label ("..., authors: , published by ...").
    segments = []
    for segment in template.split(", "):
        placeholders = _PLACEHOLDER_RE.findall(segment)
        if placeholders and all(not values.get(p) for p in placeholders):
            continue
        segments.append(segment)
    out = ", ".join(segments)
    for name in _PLACEHOLDER_RE.findall(out):
        out = out.replace("{" + name + "}", values.get(name, ""))
    out = re.sub(r"\s+([,;:])", r"\1", out)
    out = re.sub(r",\s*,", ",", out)
    out = re.sub(r":\s*,", ",", out)
    return " ".join(out.split()).strip(" ,;:")


def extract_claims(entry: CatalogEntry, text: str, question: str,
                   url: str, fills: dict | None = None,
                   publisher_map: dict | None = None) -> ExtractResult:
    """Deterministic extraction from one fetched response."""
    spec = entry.extraction
    kind = spec.get("kind")
    fills = fills or {}
    if kind == "json":
        return _extract_json(entry, spec, text, question, url, fills)
    if kind == "search_results":
        return _extract_search_results(
            entry, spec, text, question, url, publisher_map)
    if kind == "ai_chat":
        return _extract_ai_chat(entry, spec, text, question, url)
    if kind == "rss":
        return _extract_rss(entry, spec, text, question, url)
    if kind == "csv":
        return _extract_csv(entry, spec, text, question, url)
    return _extract_text(entry, spec, text, question, url)


def _extract_json(entry, spec, text, question, url, fills) -> ExtractResult:
    result = ExtractResult()
    try:
        payload = json.loads(text)
    except json.JSONDecodeError:
        return result
    if spec.get("follow_template") and spec.get("ids_path"):
        ids = resolve_value(payload, spec["ids_path"])
        if isinstance(ids, list) and ids:
            result.follow_ids = [str(i) for i in ids][:10]
            return result
    if spec.get("follow_path"):
        follow = resolve_value(payload, spec["follow_path"])
        if isinstance(follow, str) and follow.startswith("https://"):
            result.follow_url = follow
            return result
    items = resolve_items(payload, spec.get("items_path"))
    fields = spec.get("fields") or {}
    if spec.get("follow_field") and spec.get("follow_template") and items:
        first = items[0]
        follow_spec = fields[spec["follow_field"]]
        follow_path = follow_spec.get("path") \
            if isinstance(follow_spec, dict) else follow_spec
        ident = coerce(resolve_value(first, follow_path))
        if ident:
            result.follow_url = spec["follow_template"].replace(
                "{id}", quote(ident, safe=""))
            subject_field = spec.get("subject_field")
            if subject_field:
                subject_spec = fields[subject_field]
                subject_path = subject_spec.get("path") \
                    if isinstance(subject_spec, dict) else subject_spec
                result.follow_subject = coerce(
                    resolve_value(first, subject_path))
            return result
    required = spec.get("required") or []
    max_items = int(spec.get("max_items", 5))
    if spec.get("join_field"):
        join_spec = fields[spec["join_field"]]
        join_path = join_spec.get("path") if isinstance(join_spec, dict) \
            else join_spec
        joined = ", ".join(
            coerce(resolve_value(item, join_path))
            for item in items[:12]
            if coerce(resolve_value(item, join_path)))
        if joined:
            values = {"query": question, "joined": joined}
            values.update({k: str(v) for k, v in fills.items()})
            text_out = _fill_template(spec["claim_template"], values)
            result.claims.append(_claim(
                entry, text_out, question, spec.get("predicate", ""),
                joined, url))
        return result
    # Resolve every item's fields first so title relevance can
    # filter decoys before claims are built (cluster 2b).
    resolved = []
    for item in items[:max_items]:
        values = {"query": question}
        values.update({k: str(v) for k, v in fills.items()})
        for fname, fpath in fields.items():
            if isinstance(fpath, dict):
                raw = resolve_value(item, fpath.get("path"))
                values[fname] = _person_names(raw)
            else:
                values[fname] = coerce(resolve_value(item, fpath))
        if any(not values.get(name) for name in required):
            continue
        resolved.append(values)
    title_field = spec.get("title_field")
    if title_field:
        resolved = _title_filter(
            resolved, [v.get(title_field, "") for v in resolved], question)
    for values in resolved:
        text_out = _fill_template(spec["claim_template"], values)
        if len(text_out) < 8:
            continue
        subject = values.get(spec.get("subject_field") or "", "")
        value = values.get(spec.get("value_field") or "", "")
        result.claims.append(_claim(
            entry, text_out, subject, spec.get("predicate", ""), value, url))
    return result


def _sentences(text: str) -> list[str]:
    cleaned = html.unescape(text or "")
    cleaned = re.sub(r"<[^>]+>", " ", cleaned)
    cleaned = " ".join(cleaned.split())
    return [s.strip() for s in re.split(r"(?<=[.!?])\s+", cleaned)
            if len(s.strip()) >= 25]


def _content_tokens(question: str) -> set:
    return {t for t in tokenize(question)
            if t not in _STOPWORDS and len(t) >= 3}


def _score_sentence(sentence: str, q_tokens: set) -> int:
    return len(set(tokenize(sentence)) & q_tokens)


def _extract_text(entry, spec, text, question, url) -> ExtractResult:
    result = ExtractResult()
    q_tokens = _content_tokens(question)
    scored = sorted(
        ((-_score_sentence(s, q_tokens), i, s)
         for i, s in enumerate(_sentences(text))),
    )
    max_sentences = int(spec.get("max_sentences", 3))
    for neg_score, _i, sentence in scored[:max_sentences]:
        if neg_score == 0 and q_tokens:
            continue
        result.claims.append(_claim(
            entry, sentence, "", "statement", sentence, url))
    return result


def _localname(tag: str) -> str:
    return tag.rsplit("}", 1)[-1].lower()


def _extract_rss(entry, spec, text, question, url) -> ExtractResult:
    result = ExtractResult()
    try:
        root = ET.fromstring(text)
    except ET.ParseError:
        return _extract_text(entry, spec, text, question, url)
    items = []
    for elem in root.iter():
        if _localname(elem.tag) in ("item", "entry"):
            fields = {}
            authors = []
            for child in elem:
                name = _localname(child.tag)
                if name == "link" and child.get("href"):
                    fields["link"] = child.get("href")
                elif name == "author":
                    # Atom nests <author><name>; RSS puts text
                    # directly in <author>/<dc:creator>.
                    nested = [c.text.strip() for c in child
                              if _localname(c.tag) == "name"
                              and c.text and c.text.strip()]
                    if nested:
                        authors.extend(nested)
                    elif child.text and child.text.strip():
                        authors.append(child.text.strip())
                elif name == "creator" and child.text and child.text.strip():
                    authors.append(child.text.strip())
                elif child.text and child.text.strip():
                    fields[name] = child.text.strip()
            if authors:
                fields["authors"] = _person_names(
                    [{"name": a} for a in authors])
            if fields.get("title"):
                items.append(fields)
    # Title relevance: a question naming a work keeps only that
    # work's items (arXiv decoys); news topic searches keep all.
    items = _title_filter(items, [it["title"] for it in items], question,
                          abstain_on_half_match=False)
    q_tokens = _content_tokens(question)
    candidates = []
    for idx, item in enumerate(items):
        title = " ".join(item["title"].split())
        body = item.get("description") or item.get("summary") or ""
        link = item.get("link") or url
        sentences = _sentences(body) or [title]
        for sentence in sentences:
            score = _score_sentence(title + " " + sentence, q_tokens)
            candidates.append((-score, idx, title, sentence, link,
                               item.get("authors", "")))
    candidates.sort(key=lambda c: (c[0], c[1], c[3]))
    max_sentences = int(spec.get("max_sentences", 3))
    seen_titles = set()
    for neg_score, _idx, title, sentence, link, authors in candidates:
        if len(result.claims) >= max_sentences:
            break
        if title in seen_titles:
            continue
        if neg_score == 0 and q_tokens:
            continue
        seen_titles.add(title)
        byline = f" by {authors}" if authors else ""
        claim_text = f"{title}{byline}" if sentence == title \
            else f"{title}{byline}: {sentence}"
        result.claims.append(_claim(
            entry, claim_text, title, "headline", sentence, link))
    return result


def _extract_csv(entry, spec, text, question, url) -> ExtractResult:
    result = ExtractResult()
    try:
        rows = list(csv.DictReader(io.StringIO(text)))
    except csv.Error:
        return result
    if not rows:
        return result
    q_tokens = _content_tokens(question)
    entity_col = spec.get("entity_column")
    matched = []
    for row in rows:
        entity = str(row.get(entity_col, "")) if entity_col else ""
        if entity and set(tokenize(entity)) & q_tokens:
            matched.append(row)
    pool = matched or rows
    def year_key(row):
        try:
            return -int(float(str(row.get("Year", 0))))
        except ValueError:
            return 0
    pool = sorted(pool, key=year_key)
    max_items = int(spec.get("max_items", 3))
    headers = list(rows[0].keys())
    for row in pool[:max_items]:
        values = {h: coerce(row.get(h)) for h in headers}
        values["value"] = coerce(row.get(headers[-1]))
        values["query"] = question
        text_out = _fill_template(spec["claim_template"], values)
        subject = values.get(entity_col or "", "")
        result.claims.append(_claim(
            entry, text_out, subject, spec.get("predicate", "data point"),
            values["value"], url))
    return result


# -- search-result tier determination ------------------------------------------
#
# A search engine is an aggregator, not a publisher: each result
# claim carries the tier of the RESULT's publisher where that is
# determinable, else community. Determination is factual metadata
# only (who publishes it), never a lean label: first the owner's
# own catalog (a result on a cataloged source's domain inherits
# that source's tier/publisher), then a small built-in map of
# well-known domains, then TLD rules (.gov/.mil primary data,
# .edu scholarly). Anything else is community tier.

_KNOWN_RESULT_PUBLISHERS = {
    "wikipedia.org": ("reference", "community"),
    "wikidata.org": ("reference", "community"),
    "wiktionary.org": ("reference", "community"),
    "bbc.com": ("news", "state"), "bbc.co.uk": ("news", "state"),
    "npr.org": ("news", "independent"),
    "theguardian.com": ("news", "independent"),
    "aljazeera.com": ("news", "state"),
    "rt.com": ("news", "state"), "dw.com": ("news", "state"),
    "nhk.or.jp": ("news", "state"),
    "foxnews.com": ("news", "corporate"),
    "nytimes.com": ("news", "corporate"),
    "washingtonpost.com": ("news", "corporate"),
    "reuters.com": ("news", "corporate"),
    "apnews.com": ("news", "independent"),
    "breitbart.com": ("news", "independent"),
    "dailywire.com": ("news", "independent"),
    "theintercept.com": ("news", "independent"),
    "cnn.com": ("news", "corporate"), "msnbc.com": ("news", "corporate"),
    "wsj.com": ("news", "corporate"),
    "arxiv.org": ("scholarly", "academic"),
    "nature.com": ("scholarly", "corporate"),
    "science.org": ("scholarly", "academic"),
    "github.com": ("community", "corporate"),
}


def result_tier_for_url(url: str, publisher_map: dict | None = None
                        ) -> tuple[str, str]:
    """(trust_tier, publisher_type) for a search result's URL."""
    host = (urlparse(url).hostname or "").lower()
    domain = registrable_domain(url)
    if publisher_map and domain in publisher_map:
        return publisher_map[domain]
    if "pubmed" in host:
        return ("scholarly", "primary")
    if domain in _KNOWN_RESULT_PUBLISHERS:
        return _KNOWN_RESULT_PUBLISHERS[domain]
    if host.endswith((".gov", ".mil")):
        return ("primary_data", "primary")
    if host.endswith(".edu"):
        return ("scholarly", "academic")
    return ("community", "community")


def _extract_search_results(entry, spec, text, question, url,
                            publisher_map=None) -> ExtractResult:
    """Search-engine JSON -> snippet claims, tiered per result."""
    result = ExtractResult()
    try:
        payload = json.loads(text)
    except json.JSONDecodeError:
        return result
    items = resolve_items(payload, spec.get("items_path"))
    q_tokens = _content_tokens(question)
    max_items = int(spec.get("max_items", 5))
    for item in items[:max_items]:
        title = coerce(resolve_value(item, spec["title_field"]))
        snippet = coerce(resolve_value(item, spec["snippet_field"]))
        link = coerce(resolve_value(item, spec["url_field"]))
        if not snippet or not link.startswith(("https://", "http://")):
            continue
        tier, publisher = result_tier_for_url(link, publisher_map)
        sentences = _sentences(snippet) or [snippet]
        scored = sorted(
            ((-_score_sentence(s, q_tokens), i, s)
             for i, s in enumerate(sentences)))
        for neg_score, _i, sentence in scored[:2]:
            if neg_score == 0 and q_tokens and len(sentences) > 1:
                continue
            claim_text = f"{title}: {sentence}" if title else sentence
            result.claims.append(_claim(
                entry, claim_text, title, "search result", sentence,
                link, tier=tier, publisher_type=publisher))
    return result


def _parse_standings_rows(section_html: str) -> list:
    """Parse W/L standings rows from rendered table HTML.

    A standings row is a table row whose second and third
    cells are integers (wins, losses) with an optional
    integer ties cell and an optional winning-percentage
    cell (.909 style). Team names dedupe across division
    and conference tables (first occurrence wins). Returns
    [{team, wins, losses, ties, pct}] — empty when the
    HTML carries no standings table."""
    from html.parser import HTMLParser

    class _Rows(HTMLParser):
        def __init__(self):
            super().__init__(convert_charrefs=True)
            self.rows: list = []
            self._row: list | None = None
            self._cell: list | None = None

        def handle_starttag(self, tag, attrs):
            if tag == "tr":
                self._row = []
            elif tag in ("td", "th") and self._row is not None:
                self._cell = []

        def handle_endtag(self, tag):
            if tag in ("td", "th") and self._cell is not None \
                    and self._row is not None:
                self._row.append(" ".join(
                    "".join(self._cell).split()))
                self._cell = None
            elif tag == "tr" and self._row is not None:
                if self._row:
                    self.rows.append(self._row)
                self._row = None

        def handle_data(self, data):
            if self._cell is not None:
                self._cell.append(data)

    parser = _Rows()
    try:
        parser.feed(section_html or "")
    except Exception:
        return []
    out: list = []
    seen: set = set()
    for cells in parser.rows:
        if len(cells) < 4:
            continue
        team = cells[0].strip()
        if not team or team.lower() in ("team", "teams"):
            continue
        if not (cells[1].isdigit() and cells[2].isdigit()):
            continue
        wins, losses = int(cells[1]), int(cells[2])
        ties = int(cells[3]) if cells[3].isdigit() else 0
        pct = None
        for cell in cells[3:7]:
            m = re.fullmatch(r"\d*\.\d+", cell.strip())
            if m:
                try:
                    pct = float(cell.strip())
                except ValueError:
                    pct = None
                break
        if pct is None:
            played = wins + losses + ties
            pct = (wins + 0.5 * ties) / played if played else 0.0
        key = " ".join(sorted(set(tokenize(team))))
        if key in seen:
            continue
        seen.add(key)
        out.append({"team": team, "wins": wins, "losses": losses,
                    "ties": ties, "pct": round(pct, 4)})
    return out


def _extract_ai_chat(entry, spec, text, question, url) -> ExtractResult:
    """OpenAI-compatible chat response -> model-tier claims.

    The answer's sentences become claims at tier 'model' with no
    structured subject/predicate/value: a model's prose cannot be
    reliably structured without another model, and pretending
    otherwise would fake precision. Corroboration therefore runs
    through the ordinary shingle path against non-model sources."""
    result = ExtractResult()
    try:
        payload = json.loads(text)
        content = payload["choices"][0]["message"]["content"]
    except (json.JSONDecodeError, KeyError, IndexError, TypeError):
        return result
    if not isinstance(content, str) or not content.strip():
        return result
    q_tokens = _content_tokens(question)
    scored = sorted(
        ((-_score_sentence(s, q_tokens), i, s)
         for i, s in enumerate(_sentences(content))))
    max_sentences = int(spec.get("max_sentences", 3))
    for neg_score, _i, sentence in scored[:max_sentences]:
        if neg_score == 0 and q_tokens:
            continue
        result.claims.append(_claim(
            entry, sentence, "", "model answer", sentence, url,
            tier="model", publisher_type=entry.publisher_type))
    return result


# -- routing -------------------------------------------------------------------------
#
# Shape-aware routing (v1.5.3): B's ledger showed GDELT news
# (keyword "world", score 2.3) displacing Wikipedia search
# (0.75) on "what is the oldest tree in the world", then
# 429ing. News-category cards now route only for dated /
# news-like questions; general reference search
# (wikipedia_search) holds a guaranteed slot for
# none/person/place/founding shapes so a keyword accident
# cannot push the encyclopedia out of the route.

_NEWS_TERMS = {"today", "latest", "news", "breaking",
               "headline", "headlines", "tonight", "yesterday"}
_GUARANTEED_SHAPES = {"none", "person", "place",
                      "definition", "quantity"}


def _stem(token: str) -> str:
    """Light stemming for news-intent matching: strip
    possessives and common verb suffixes."""
    tok = token.lower().rstrip("'")
    if tok.endswith("'s"):
        tok = tok[:-2]
    for suffix in ("ing", "edly", "ed", "s", "es"):
        if tok.endswith(suffix) and len(tok) > len(suffix) + 2:
            return tok[:-len(suffix)]
    return tok


def _news_stems(question: str) -> set:
    return {_stem(t) for t in tokenize(question)}


def _asks_date_or_time(question: str) -> bool:
    q = " ".join(str(question or "").lower().split())
    return bool(re.search(
        r"\btoday'?s date\b|\bwhat (?:day|date|time) is\b"
        r"|\bdate today\b|\bwhat time is it\b", q))


def _asks_etymology(question: str) -> bool:
    q = " ".join(str(question or "").lower().split())
    return bool(re.search(
        r"\bword\b[^.]{0,40}\b(?:come from|origin|mean)"
        r"|\betymology\b|\borigin of the word\b"
        r"|\bwhere does the word\b", q))


def _news_unlock(question: str, shape_info: dict) -> bool:
    """News sources may route (v1.5.4 split): dated items
    and current-events intent — happening/updates/right
    now/last night/event-state/rate-action patterns with
    light stemming. Etymology and date-asking questions
    never unlock news on a stray "headline"/"today"."""
    if _asks_date_or_time(question) or _asks_etymology(question):
        return False
    if shape_info.get("shape") == "dated_artifact":
        return True
    q = " ".join(str(question or "").lower().split())
    tokens = set(tokenize(question))
    stems = _news_stems(question)
    phrases = ("right now", "going on", "last night",
               "what happened", "updates on", "any updates",
               "breaking news", "latest news", "rate cut",
               "cut rates", "raised rates", "rate hike")
    if any(p in q for p in phrases):
        return True
    if stems & {"happen", "update", "break"}:
        return True
    if tokens & {"latest", "tonight", "yesterday",
                 "headline", "headlines"}:
        return True
    if "today" in tokens:
        return True
    if "news" in tokens and not _news_proper_noun(question):
        return True
    # Event-state: "is the port strike over", "has the
    # shutdown ended".
    if tokens & {"over", "ended", "finished"} and tokens & {
            "is", "has", "did", "was"}:
        return True
    # Policy/rate actions: "did the Fed cut rates".
    if tokens & {"cut", "raise", "raised", "hike", "hiked",
                 "lower", "lowered"} and tokens & {
            "rate", "rates", "interest"}:
        return True
    return False


def _news_proper_noun(question: str) -> bool:
    """ "Fox News" is a proper noun, not a news request:
    "News" capitalized after another capitalized word."""
    tokens = _SEARCH_WORD_RE.findall(str(question or ""))
    for i, tok in enumerate(tokens):
        if tok == "News" and i > 0 and tokens[i - 1][:1].isupper():
            return True
    return False


def _withhold_guarantee(question: str, shape_info: dict) -> bool:
    """The encyclopedia guarantee yields only to genuine
    current-events intent (v1.5.4 split): dated items and
    strong news phrasing. A stray news-adjacent token
    (etymology "headline", "today's date") never revokes
    the guaranteed reference slot."""
    if _asks_date_or_time(question) or _asks_etymology(question):
        return False
    if shape_info.get("shape") == "dated_artifact":
        return True
    return _news_unlock(question, shape_info)


def _news_eligible(question: str, shape_info: dict) -> bool:
    """Compatibility alias: news routing eligibility is
    the unlock test. Guarantee withholding uses
    _withhold_guarantee."""
    return _news_unlock(question, shape_info)


def route_score(entry: CatalogEntry, question: str, weight: float,
                shape_info: dict | None = None) -> dict:
    if shape_info is None:
        shape_info = classify_shape(question)
    q_tokens = set(tokenize(question))
    keyword_hits = []
    for keyword in entry.keywords:
        if set(tokenize(keyword)) <= q_tokens:
            keyword_hits.append(keyword)
    domain_hits = []
    for domain in entry.domains:
        # Full domain-token subset (v1.5.4): a single shared
        # token ("world", "computer") never fires a domain.
        domain_tokens = set(tokenize(domain))
        if domain_tokens and domain_tokens <= q_tokens:
            domain_hits.append(domain)
    base = 2.0 * len(keyword_hits) + 1.0 * len(domain_hits)
    if entry.general:
        base += 0.15
    score = 0.0
    if base > 0:
        score = base + TRUST_WEIGHTS.get(entry.trust_tier, 0.3)
        score = round(score * weight, 4)
    eligible = True
    reason = ""
    if entry.category == "news" \
            and not _news_unlock(question, shape_info):
        eligible = False
        reason = "news_gated: not a dated/news-like question"
    return {"catalog_id": entry.id, "score": score,
            "keyword_hits": keyword_hits, "domain_hits": domain_hits,
            "weight": round(weight, 4), "eligible": eligible,
            "reason": reason}


def route(question: str, entries: list, weights: dict, top_k: int,
          shape_info: dict | None = None) -> list:
    if shape_info is None:
        shape_info = classify_shape(question)
    scored = [route_score(e, question, weights.get(e.id, 1.0),
                          shape_info=shape_info)
              for e in entries if e.enabled]
    scored = [s for s in scored if s["score"] > 0 and s["eligible"]]
    scored.sort(key=lambda s: (-s["score"], s["catalog_id"]))
    top = scored[:top_k]
    # Guaranteed reference-search slot: wikipedia_search (or
    # the first general reference search entry) cannot be
    # displaced on guaranteed-shape questions (none/person/
    # place/definition/quantity/founding). The slot is
    # additive: guaranteeing the encyclopedia must never
    # evict a keyword-matched primary source. Genuine
    # current-events questions skip the guarantee: their
    # route belongs to news sources. The guaranteed slot
    # fetches FIRST (v1.5.4) and is exempt from the per-ask
    # fetch cap, so retries among other sources can never
    # starve it.
    shape = shape_info.get("shape", "none")
    founding = shape == "date" \
        and shape_info.get("attribute") == "founding"
    if top_k >= 1 and (shape in _GUARANTEED_SHAPES or founding) \
            and not _withhold_guarantee(question, shape_info):
        guarantee = None
        for s in scored:
            if s["catalog_id"] == "wikipedia_search":
                guarantee = s
                break
        if guarantee is None:
            by_id = {e.id: e for e in entries}
            for s in scored:
                entry = by_id.get(s["catalog_id"])
                if entry is not None and entry.general \
                        and entry.category == "reference" \
                        and "{query}" in entry.url_template:
                    guarantee = s
                    break
        if guarantee is not None:
            marked = dict(guarantee)
            marked["guaranteed"] = True
            marked["reason"] = (
                "shape_guaranteed_reference: encyclopedia "
                "search slot for this question shape")
            top = [marked if s["catalog_id"] == marked["catalog_id"]
                   else s for s in top]
            if all(s["catalog_id"] != marked["catalog_id"]
                   for s in top):
                top = top + [marked]
            top.sort(key=lambda s: (
                0 if s.get("guaranteed") else 1,
                -s["score"], s["catalog_id"]))
    return top


def route_exclusions(question: str, entries: list, weights: dict,
                     shape_info: dict | None = None) -> list:
    """Entries that scored but were gated out (news gating),
    for the catalog_route ledger event: exclusions are
    visible in the record, never silent."""
    if shape_info is None:
        shape_info = classify_shape(question)
    out = []
    for entry in entries:
        if not entry.enabled:
            continue
        row = route_score(entry, question,
                          weights.get(entry.id, 1.0),
                          shape_info=shape_info)
        if row["score"] > 0 and not row["eligible"]:
            out.append({"catalog_id": row["catalog_id"],
                        "score": row["score"],
                        "reason": row["reason"]})
    out.sort(key=lambda r: r["catalog_id"])
    return out


_GENERIC_TOKENS = {
    "weather", "news", "latest", "today", "capital", "population",
    "country", "price", "version", "current", "what", "when",
    "stock", "won", "winner", "many", "much",
}


def _numeric_guard_ok(claim_text: str, question: str) -> bool:
    """The numeric half of the relevance gate: numeric tokens
    in the question must appear in the claim, and when the
    question also carries specific (entity) tokens, at least
    one of those must appear too. This guard is absolute —
    the semantic layer (v1.3) may recall a paraphrased claim
    past the lexical-overlap rule, never past this one: a
    2026 answer to a 2099 question stays a fabrication by
    substitution however similar it embeds."""
    q_tokens = _content_tokens(question)
    numeric = {t for t in q_tokens if any(ch.isdigit() for ch in t)}
    if not numeric:
        return True
    c_tokens = set(tokenize(claim_text))
    if not (numeric & c_tokens):
        return False
    specific_q = {t for t in q_tokens
                  if t not in _GENERIC_TOKENS and len(t) >= 3
                  and not any(ch.isdigit() for ch in t)}
    if specific_q and not (specific_q & c_tokens):
        return False
    return True


def claim_relevant(claim_text: str, question: str) -> bool:
    """Relevance gate: an answer claim must actually address the
    question. Numeric tokens in the question (years, quantities)
    must appear in the claim — a 2026 answer to a 2099 question
    is a fabrication by substitution — and when the question
    also carries specific (entity) tokens, at least one of those
    must appear too: a stray "2099" inside an ISBN is not an
    answer about the 2099 World Cup. A single shared *specific*
    token (a place, a name, an entity) is otherwise enough;
    sharing only a generic word ("weather", "news", "stock")
    is not."""
    q_tokens = _content_tokens(question)
    if not q_tokens:
        return True
    c_tokens = set(tokenize(claim_text))
    overlap = q_tokens & c_tokens
    if not overlap:
        return False
    if not _numeric_guard_ok(claim_text, question):
        return False
    if len(overlap) >= 2:
        return True
    specific = {t for t in overlap if t not in _GENERIC_TOKENS and len(t) >= 3}
    return bool(specific)


# -- answer composition + disagreement surfacing (v1.2) ---------------------------
#
# v1.1 gated *whether* a claim answers; v1.2 governs *how*
# passing claims compose: disagreements between sources on
# the asked attribute are surfaced (competing attributions
# included), same-name different entities are disambiguated
# or named as ambiguous, and answers lead with the strongest
# substantive claim instead of a title fragment.

# Encyclopedia domains (v1.5.4 source-chain rule, mirrors
# research._ENCYCLOPEDIA_DOMAINS): agreement with an
# encyclopedia claim is one source chain, not independent
# corroboration.
_ENCYCLOPEDIA_DOMAINS = {"wikipedia.org", "wikidata.org",
                         "wiktionary.org", "wikimedia.org"}

TIER_RANK = {"primary_data": 0, "reference": 1, "scholarly": 1,
             "news": 2, "community": 3, "model": 4}
_PROSE_PREDICATES = {"statement", "headline", "search result",
                     "model answer", "full text", "summary", ""}


def _title_like(claim: dict) -> bool:
    """True when a claim is a title/fragment, not a substantive
    assertion: the claim text is just its subject/title, a
    headline with no sentence content beyond the title, a
    short unpunctuated fragment, or a title-case string with
    no sentence punctuation. Structured field renderings
    (capital Paris, formed 1968) are substantive by
    construction and never title-like."""
    text = str(claim.get("text") or "").strip()
    if not text:
        return True
    predicate = str(claim.get("predicate") or "").lower()
    if predicate not in _PROSE_PREDICATES:
        return False
    subject = str(claim.get("subject") or "").strip()
    if subject:
        if _normalize_value(text) == _normalize_value(subject):
            return True
        if text.lower().startswith(subject.lower()):
            remainder = text[len(subject):]
            content = {t for t in tokenize(remainder)
                       if t not in _STOPWORDS and len(t) >= 3}
            if len(content) < 3:
                return True
    words = re.findall(r"[A-Za-z][A-Za-z'-]*", text)
    punctuated = text.endswith((".", "!", "?"))
    if len(words) < 4 and not punctuated:
        return True
    if words and not punctuated and len(words) <= 14:
        body = words[1:] if len(words) > 1 else words
        caps = sum(1 for w in body if w[:1].isupper()) / len(body)
        if caps >= 0.6:
            return True
    return False


_SEED_TERM_DF: dict | None = None


def _seed_term_df() -> dict:
    """Document frequency of terms across seed catalog
    entry text (name, domains, keywords): the catalog's
    own vocabulary, used as the rarity reference for
    query-term relevance in _order_claims."""
    global _SEED_TERM_DF
    if _SEED_TERM_DF is None:
        df: dict = {}
        try:
            entries = load_seed_entries()
        except Exception:
            entries = []
        for entry in entries:
            text = " ".join([
                str(getattr(entry, "name", "") or ""),
                " ".join(getattr(entry, "domains", []) or []),
                " ".join(getattr(entry, "keywords", []) or []),
                str(getattr(entry, "category", "") or ""),
            ])
            for tok in set(tokenize(text)):
                df[tok] = df.get(tok, 0) + 1
        _SEED_TERM_DF = df
    return _SEED_TERM_DF


def _order_claims(composed: list, question: str,
                  shape_info: dict | None = None,
                  semantic_sims: dict | None = None,
                  semantic_weight: float = 0.0) -> list:
    """Order composed claims by corroboration x relevance with
    a primary-tier boost; title-like claims sink below every
    substantive claim, so the lead is the strongest
    substantive assertion. Claims carrying the asked
    attribute value (the formula, the figure) outrank claims
    that merely discuss the topic. Deterministic tie-breaks.

    The semantic term (v1.3) is additive and bounded
    (semantic_weight x floored similarity, weight clamped to
    [0, 0.5] by config): it orders within shape-passing
    claims and can lift a paraphrased answer above
    topic-discussion claims, but it cannot outvote the
    corroboration gap (2.0 vs 1.0) or the title-like sink.
    Shape gating happens before ordering and is untouched."""
    q_specific = {t for t in _content_tokens(question)
                  if t not in _GENERIC_TOKENS and len(t) >= 3}
    # Rarest-term relevance (v1.5.4 live gate): the query
    # term rarest across the seed catalog's own vocabulary
    # is the discriminating topic term ("climate" in
    # "government dataset climate data" — no seed entry
    # description carries it, while "data" is everywhere).
    # A lead missing the rarest term is off-topic even
    # when it overlaps common terms, so claims carrying a
    # rarest term rank ahead. Rarity is measured on the
    # catalog corpus, not the composed set, where common
    # terms can tie by accident.
    _seed_df = _seed_term_df()
    _rarest: set = set()
    if q_specific:
        _min_df = min(_seed_df.get(t, 0) for t in q_specific)
        _rarest = {t for t in q_specific
                   if _seed_df.get(t, 0) == _min_df}
        if not any(set(tokenize(c["text"])) & _rarest
                   for c in composed):
            _rarest = set()
    status_weight = {"corroborated": 2.0, "single_source": 1.0,
                     "contested": 0.0}
    tier_weight = {0: 0.5, 1: 0.35, 2: 0.15, 3: 0.05, 4: 0.0}

    def score(claim):
        tokens = set(tokenize(claim["text"]))
        overlap = len(q_specific & tokens)
        novel = len({t for t in tokens if len(t) >= 3} - q_specific)
        value = (status_weight.get(claim["corroboration"], 0.0)
                 + 0.3 * overlap + 0.02 * min(novel, 5)
                 + tier_weight.get(TIER_RANK.get(claim["tier"], 3), 0.0))
        if _rarest and (tokens & _rarest):
            value += 0.75
        # Structured field renderings (a capital, a figure, a
        # formula from a data API) are denser answers than
        # prose that discusses the topic.
        if str(claim.get("predicate") or "").lower() \
                not in _PROSE_PREDICATES:
            value += 0.3
        if shape_info is not None and _shape_assignment(
                shape_info, claim):
            value += 0.75
        # Incumbent binding (v1.5.4): a claim binding
        # person + office + currency ("the 47th and
        # current president") is the answer to an
        # office-holder question and leads, ahead of
        # generic office descriptions.
        if shape_info is not None \
                and shape_info.get("shape") == "person" \
                and incumbent_bound(shape_info, claim["text"]):
            value += 1.5
        # Definition summary (v1.5.4): a definition answer
        # leads with its one-sentence definition ("X is a
        # measure of ..."), ahead of topical discussion.
        # An exact-subject definition outranks a list or
        # index page defining its own scope ("List of
        # national birds" led over the definition of
        # national bird, v1.5.4 live gate).
        if shape_info is not None \
                and shape_info.get("shape") == "definition":
            _entity = set(shape_info.get("entity_tokens") or [])
            _subject = set(tokenize(
                claim.get("subject", "") or ""))
            if _entity and _subject == _entity:
                value += 2.0
            elif is_definitional(shape_info, claim["text"]):
                value += 1.0
        if semantic_weight and semantic_sims:
            value += semantic_weight * max(
                0.0, semantic_sims.get(claim["hash"], 0.0))
        if claim.get("_title_like"):
            value -= 10.0
        return value

    return sorted(composed, key=lambda c: (
        -score(c), c["source"], c["text"], c["hash"]))


def _role_label(question: str) -> str:
    """Human label for a person-attribute disagreement."""
    q = (question or "").lower()
    for word, label in (("invent", "inventor"), ("wrote", "author"),
                        ("author", "author"), ("founded", "founder"),
                        ("discover", "discoverer"), ("created", "creator"),
                        ("painted", "painter"), ("composed", "composer"),
                        ("directed", "director")):
        if word in q:
            return label
    return "person"


def _shape_assignment(shape_info: dict, claim: dict):
    """The attribute value(s) a claim asserts for the asked
    shape: person records for person questions, value sets
    otherwise. Empty when the claim asserts nothing
    comparable."""
    shape = shape_info.get("shape", "none")
    text = claim.get("text", "")
    subject = claim.get("subject", "")
    predicate = claim.get("predicate", "")
    value = claim.get("value", "")
    if shape == "person":
        return attribution_persons(shape_info, text, subject,
                                   predicate, value)
    if shape == "date":
        if shape_info.get("attribute") == "founding":
            return founding_years(text, predicate, value)
        return {v for v in shape_attribute_values(shape_info, text)
                if re.fullmatch(r"-?\d{1,4}(-\d\d-\d\d)?", v)}
    if shape == "quantity":
        return shape_quantity_values(shape_info, text, value,
                                     predicate, subject)
    if shape in ("place", "color", "formula"):
        if shape == "place":
            return _place_assignment(shape_info, claim)
        return shape_attribute_values(shape_info, text)
    return set()


def _place_assignment(shape_info: dict, claim: dict) -> set:
    """Place values a claim asserts for the asked place
    attribute. A structured capital/place value is the
    assertion. For capital questions, prose must bind the
    place to the capital role ("capital is X", "X is the
    capital", "capital: X") — a region the capital sits in
    ("in the Federal District") is detail, not a competing
    capital. Other place questions use cue-bound spans."""
    text = claim.get("text", "")
    predicate = str(claim.get("predicate") or "").lower()
    value = claim.get("value", "")
    if value and any(k in predicate for k in
                     ("capital", "place", "location", "city",
                      "country", "region")):
        return {_normalize_value(value)}
    entity = set(shape_info.get("entity_tokens") or [])
    span_re = r"[A-Z][^\W\d_]+(?:\s+(?:[A-Z]\.?\s+)?[A-Z][^\W\d_]+)*"
    stop_spans = {"its", "the", "this", "that", "it", "a", "an",
                  "what", "who", "where", "which"}
    values = set()
    if shape_info.get("attribute") == "capital":
        patterns = (
            rf"\bcapital(?:\s+city)?\s*(?:is|:|,)\s*({span_re})",
            rf"\b({span_re})\s+(?:is|was)\s+(?:the\s+)?"
            rf"(?:federal\s+)?capital\b",
            rf"\bcapital\s+of\s+\w+(?:\s+\w+)?\s+is\s+({span_re})",
            # Appositive form: "Its capital, largest city and
            # main cultural centre is Paris."
            rf"\bcapital\b[^.]{{0,60}}?\bis\s+({span_re})",
            # Negated form asserts the but-value: "the
            # capital is not Paris but Lyon" assigns Lyon.
            rf"\bcapital\b[^.]{{0,80}}?\bis\s+not\s+"
            rf"(?:{span_re})\s+but\s+({span_re})",
        )
        for pattern in patterns:
            for m in re.finditer(pattern, text):
                span_tokens = set(tokenize(
                    _normalize_value(m.group(1))))
                if span_tokens - entity \
                        and not span_tokens <= stop_spans:
                    values.add(" ".join(sorted(span_tokens - entity)))
        return values
    lowered = text.lower()
    cue_positions = []
    for cue in ("capital", "located", "city of", "situated"):
        start = 0
        while True:
            idx = lowered.find(cue, start)
            if idx < 0:
                break
            cue_positions.append(idx)
            start = idx + len(cue)
    stop_spans = {"its", "the", "this", "that", "it", "a", "an"}
    for m in re.finditer(rf"\b({span_re})\b", text):
        span = m.group(1)
        span_tokens = set(tokenize(span))
        if not (span_tokens - entity) or span_tokens <= stop_spans:
            continue
        near_cue = any(abs(m.start() - cp) <= 45
                       or abs(m.end() - cp) <= 45
                       for cp in cue_positions)
        after = lowered[m.end():m.end() + 24]
        copula_cue = bool(re.match(
            r"\s+(?:is|was)\s+(?:the\s+)?(?:capital|located|"
            r"situated)\b", after))
        if near_cue or copula_cue:
            values.add(" ".join(sorted(span_tokens - entity)))
    return values


def _non_model_domain(claim: dict):
    if claim.get("tier") == "model":
        return None
    return registrable_domain(claim.get("url") or "")


def _values_disjoint(shape: str, a, b) -> bool:
    """Two claims' assignments conflict (no shared value)."""
    if not a or not b:
        return False
    if shape == "person":
        return not any(persons_match(x, y) for x in a for y in b)
    if shape == "quantity":
        return not any(numbers_agree(float(x), float(y))
                       if isinstance(x, (int, float))
                       and isinstance(y, (int, float)) else x == y
                       for x in a for y in b)
    return set(a).isdisjoint(set(b))


def _shape_disagreement(shape_info: dict, claims: list,
                        question: str):
    """Detect a disagreement on the asked attribute across
    claims. Returns (disagreement|None, contested_hashes).

    A disagreement needs a conflicting pair: two claims from
    different non-model domains assigning disjoint values to
    the same attribute of the same entity. Additional detail
    (one claim's values containing the other's, a person
    mentioned but not attributed) never conflicts. Sides are
    ordered primary-tier first."""
    shape = shape_info.get("shape", "none")
    if shape not in ("person", "date", "quantity", "place",
                     "color", "formula"):
        return None, set()
    assignments = []
    for claim in claims:
        values = _shape_assignment(shape_info, claim)
        if values:
            assignments.append((claim, values))
    conflicting: set = set()
    for i in range(len(assignments)):
        for j in range(i + 1, len(assignments)):
            claim_a, values_a = assignments[i]
            claim_b, values_b = assignments[j]
            domain_a = _non_model_domain(claim_a)
            domain_b = _non_model_domain(claim_b)
            if not domain_a or not domain_b or domain_a == domain_b:
                continue
            if _values_disjoint(shape, values_a, values_b):
                conflicting.add(claim_a["hash"])
                conflicting.add(claim_b["hash"])
    if not conflicting:
        return None, set()
    # Build sides: one per distinct value among conflicting
    # claims, representative = best-tier claim asserting it.
    sides = []
    if shape == "person":
        clusters: list = []  # (record, [claims])
        for claim, records in assignments:
            if claim["hash"] not in conflicting:
                continue
            for record in records:
                for entry in clusters:
                    if persons_match(entry[0], record):
                        entry[1].append(claim)
                        if len(record["display"]) > len(
                                entry[0]["display"]):
                            entry[0] = record
                        break
                else:
                    clusters.append([record, [claim]])
        for record, supporters in clusters:
            rep = sorted(supporters, key=lambda c: (
                TIER_RANK.get(c["tier"], 3), c["catalog_id"]))[0]
            sides.append({"value": record["display"],
                          "source_name": rep["source_name"],
                          "catalog_id": rep["catalog_id"],
                          "url": rep["url"], "tier": rep["tier"]})
        predicate_label = _role_label(question)
    else:
        by_value: dict = {}
        seen_domains: set = set()
        for claim, values in assignments:
            if claim["hash"] not in conflicting:
                continue
            if shape == "quantity":
                # One claim speaks for its domain: five stray
                # numbers from one article are not five sides.
                domain = _non_model_domain(claim)
                if domain in seen_domains:
                    continue
                seen_domains.add(domain)
            for value in values:
                key = value
                if shape == "quantity" and isinstance(value, float):
                    # Cluster agreeing numbers under one side.
                    key = next((k for k in by_value
                                if isinstance(k, float)
                                and numbers_agree(k, value)), value)
                by_value.setdefault(key, []).append(claim)
        for value, supporters in by_value.items():
            rep = sorted(supporters, key=lambda c: (
                TIER_RANK.get(c["tier"], 3), c["catalog_id"]))[0]
            display = (str(int(value)) if isinstance(value, float)
                       and value == int(value) else str(value))
            sides.append({"value": display,
                          "source_name": rep["source_name"],
                          "catalog_id": rep["catalog_id"],
                          "url": rep["url"], "tier": rep["tier"]})
        predicate_label = shape_info.get("attribute") or shape
        if shape == "date" and predicate_label == "founding":
            predicate_label = "founding year"
    if len(sides) < 2:
        return None, set()
    sides.sort(key=lambda s: (TIER_RANK.get(s["tier"], 3),
                              s["catalog_id"], s["value"]))
    entity = " ".join(shape_info.get("entity_tokens") or [])
    subject = entity or next(
        (c["subject"] for c, _ in assignments if c.get("subject")), "")
    disagreement = {
        "subject": subject,
        "predicate": predicate_label,
        "sides": sides,
        "catalog_ids": sorted({c["catalog_id"]
                               for c, _ in assignments
                               if c["hash"] in conflicting}),
        "kind": "attribution" if shape == "person" else "value",
        "attribute": shape_info.get("attribute") or shape,
    }
    return disagreement, conflicting


_STRUCTURED_COVERAGE = {
    "person": {"author", "inventor", "founder", "creator", "artist",
               "writer", "composer", "director", "person"},
    "founding": {"inception", "founded", "formed", "established",
                 "founding", "creation"},
    "place": {"capital", "place", "location", "city", "country",
              "region"},
    "color": {"color", "colour"},
    "formula": {"formula"},
}


def _structured_covers(disagreements: list, shape_info: dict) -> bool:
    """True when a structured (subject+predicate) disagreement
    already covers the asked attribute — the shape pass must
    not double-report it."""
    shape = shape_info.get("shape", "none")
    attribute = shape_info.get("attribute") or shape
    keywords = _STRUCTURED_COVERAGE.get(attribute) \
        or _STRUCTURED_COVERAGE.get(shape) or set()
    for disagreement in disagreements:
        predicate = str(disagreement.get("predicate") or "").lower()
        if shape == "quantity":
            if attribute and attribute in predicate:
                return True
            if all(re.fullmatch(r"[\d.,]+", str(s.get("value", "")))
                   for s in disagreement.get("sides") or []):
                return True
        elif shape == "date":
            if any(re.fullmatch(r"\d{4}.*", str(s.get("value", "")))
                   for s in disagreement.get("sides") or []):
                return True
        elif any(k in predicate for k in keywords):
            return True
    return False


# -- catalog storage -------------------------------------------------------------------


def seed_path() -> str:
    return os.path.join(os.path.dirname(os.path.abspath(__file__)),
                        "catalog_seed.json")


def load_seed_entries() -> list:
    with open(seed_path(), "r", encoding="utf-8") as fh:
        doc = json.load(fh)
    entries = []
    for data in doc["entries"]:
        errors = validate_entry(data)
        if errors:
            raise CatalogError(
                f"seed entry {data.get('id')!r} invalid: {errors}")
        entries.append(CatalogEntry.from_dict(data, origin="seed"))
    return entries


class Catalog:
    """Seed + owner entries with overrides applied."""

    def __init__(self, home: str):
        self.home = home
        self.dir = os.path.join(home, "catalog")
        self.entries: dict[str, CatalogEntry] = {}
        self.load_errors: list[str] = []
        self.reload()

    def reload(self) -> None:
        self.entries = {}
        self.load_errors = []
        for entry in load_seed_entries():
            self.entries[entry.id] = entry
        if os.path.isdir(self.dir):
            for name in sorted(os.listdir(self.dir)):
                if not name.endswith(".json") or name.endswith(".override.json"):
                    continue
                path = os.path.join(self.dir, name)
                try:
                    with open(path, "r", encoding="utf-8") as fh:
                        data = json.load(fh)
                except (OSError, json.JSONDecodeError) as exc:
                    self.load_errors.append(f"{name}: unreadable ({exc})")
                    continue
                errors = validate_entry(data)
                if errors:
                    self.load_errors.append(f"{name}: {'; '.join(errors)}")
                    continue
                entry = CatalogEntry.from_dict(data, origin="owner")
                self.entries[entry.id] = entry
            for name in sorted(os.listdir(self.dir)):
                if not name.endswith(".override.json"):
                    continue
                path = os.path.join(self.dir, name)
                try:
                    with open(path, "r", encoding="utf-8") as fh:
                        override = json.load(fh)
                except (OSError, json.JSONDecodeError) as exc:
                    self.load_errors.append(f"{name}: unreadable ({exc})")
                    continue
                entry = self.entries.get(str(override.get("id", "")))
                if entry is not None:
                    entry.enabled = bool(override.get("enabled", entry.enabled))

    def active(self) -> list:
        return [self.entries[k] for k in sorted(self.entries)]

    def domains(self) -> list:
        """Fetch allowlist hosts: enabled entries' URL hosts,
        plus each host's apex/www sibling. Sources routinely
        redirect between apex and www forms of the same
        registrable domain; the redirect re-gate should not
        deny the owner's own vetted source for that. Sibling
        expansion stays inside the same registrable domain —
        no other subdomains are admitted."""
        hosts = set()
        for entry in self.entries.values():
            if not entry.enabled or not entry.host:
                continue
            hosts.add(entry.host)
            domain = registrable_domain(f"https://{entry.host}/")
            if domain:
                hosts.add(domain)
                hosts.add(f"www.{domain}")
                if entry.allow_subdomains:
                    hosts.add(f"*.{domain}")
        return sorted(hosts)

    def _write_override(self, entry_id: str, enabled: bool,
                        removed: bool = False) -> None:
        os.makedirs(self.dir, exist_ok=True)
        path = os.path.join(self.dir, f"{entry_id}.override.json")
        with open(path, "w", encoding="utf-8") as fh:
            json.dump({"id": entry_id, "enabled": enabled,
                       "removed": removed}, fh, indent=2)

    def _clear_override(self, entry_id: str) -> None:
        path = os.path.join(self.dir, f"{entry_id}.override.json")
        if os.path.exists(path):
            os.remove(path)


# -- the organ -------------------------------------------------------------------------


class CatalogOrgan:
    """Route -> gated fetch -> extract -> trust pipeline -> answer."""

    def __init__(self, mind, world, research, home: str,
                 config: dict | None = None, fetcher=None, now_fn=None,
                 ai_fetcher=None, embed_service=None, sleep_fn=None):
        self.mind = mind
        self.world = world
        self.research = research
        self.home = home
        merged = dict(DEFAULT_CATALOG_CONFIG)
        merged.update(config or {})
        self.config = merged
        # Semantic relevance (v1.3): active only with an
        # embed service AND the owner switch. Weight clamped
        # so semantics orders/recalls, never outvotes.
        self.embed_service = embed_service
        try:
            sem_weight = float(merged.get("semantic_weight", 0.15))
        except (TypeError, ValueError):
            sem_weight = 0.15
        try:
            sem_threshold = float(
                merged.get("semantic_recall_threshold", 0.35))
        except (TypeError, ValueError):
            sem_threshold = 0.35
        self.semantic = {
            "enabled": bool(merged.get("semantic_relevance", False))
            and embed_service is not None,
            "weight": max(0.0, min(0.5, sem_weight)),
            "recall_threshold": sem_threshold,
        }
        self.fetcher = fetcher
        # ai_fetcher(url, payload, headers, triggered_by)
        #   -> (ok, text, reason); tests inject it, production
        #   uses world.post_json through the same gate.
        self.ai_fetcher = ai_fetcher
        self._now = now_fn or time.time
        self._sleep = sleep_fn or time.sleep
        self.catalog = Catalog(home)
        for error in self.catalog.load_errors:
            self.mind.ledger.append("catalog_load_error", {"error": error})
        self._last_fetch: dict[str, float] = {}
        self.deadline: float | None = None  # monotonic, v2.0.3
        self._seed_rate_limits()

    @property
    def enabled(self) -> bool:
        return bool(self.config.get("enabled", False))

    def _seed_rate_limits(self) -> None:
        for entry in self.mind.ledger.entries():
            if entry["event"] == "catalog_fetch" and entry["data"].get("ok"):
                cid = entry["data"].get("catalog_id")
                try:
                    ts = datetime.fromisoformat(str(entry["ts"])).timestamp()
                except ValueError:
                    continue
                if cid:
                    self._last_fetch[cid] = max(
                        ts, self._last_fetch.get(cid, 0.0))

    # -- stats / learning -------------------------------------------------------

    def stats(self) -> dict:
        """Per-source track records reconstructed from the ledger."""
        per: dict[str, dict] = {}
        hash_to_catalog: dict[str, str] = {}

        def bucket(cid):
            return per.setdefault(cid, {"queries": 0, "claims": 0,
                                        "corroborations": 0, "contested": 0})
        for entry in self.mind.ledger.entries():
            data = entry["data"]
            if entry["event"] == "catalog_fetch" and data.get("ok"):
                bucket(str(data.get("catalog_id")))["queries"] += 1
            elif entry["event"] == "catalog_claim":
                cid = str(data.get("catalog_id"))
                bucket(cid)["claims"] += 1
                if data.get("hash"):
                    hash_to_catalog[str(data["hash"])] = cid
            elif entry["event"] == "claim_promoted":
                cid = hash_to_catalog.get(str(data.get("hash")))
                if cid:
                    bucket(cid)["corroborations"] += 1
            elif entry["event"] == "claim_contested":
                cid = hash_to_catalog.get(str(data.get("hash")))
                if cid:
                    bucket(cid)["contested"] += 1
            elif entry["event"] == "catalog_disagreement":
                for cid in data.get("catalog_ids") or []:
                    bucket(str(cid))["contested"] += 1
        for cid, row in per.items():
            base = 0.5 + (row["corroborations"] + 1) / (row["claims"] + 2)
            # Zero-claim demotion (v1.5.3): the corroboration
            # term alone never demotes a source that fetches
            # successfully but yields nothing (DuckDuckGo
            # Instant Answers returns HTTP 202 with an empty
            # payload for general questions — fetched, zero
            # claims, weight stuck at 1.0). Net zero-claim
            # queries (successful fetches beyond claims
            # produced) subtract 0.1 each, capped at 0.5, so
            # repeated empty fetches sink the source toward
            # the 0.5 floor within the existing clamp.
            zero_claim = max(0, row["queries"] - row["claims"])
            penalty = 0.1 * min(zero_claim, 5)
            row["weight"] = round(min(1.5, max(
                0.5, base - penalty)), 4)
        return per

    def weights(self) -> dict:
        return {cid: row["weight"] for cid, row in self.stats().items()}

    # -- budgets / rate limits ------------------------------------------------------

    def _fetches_today(self) -> int:
        today = datetime.now(timezone.utc).date().isoformat()
        count = 0
        for entry in self.mind.ledger.entries():
            if str(entry["ts"])[:10] != today:
                continue
            # Catalog fetches count per attempt (v1.5.3 retry:
            # a failed attempt still spent a fetch); research
            # fetches keep their ok-only counting.
            if entry["event"] == "catalog_fetch":
                count += 1
            elif entry["event"] == "research_fetch" \
                    and entry["data"].get("ok"):
                count += 1
        return count

    def _deny(self, entry: CatalogEntry, url: str, reason: str,
              triggered_by: int | None) -> None:
        self.mind.ledger.append("catalog_fetch_denied", {
            "catalog_id": entry.id, "url": url, "reason": reason,
            "triggered_by": triggered_by,
        })

    # -- fetch -------------------------------------------------------------------------

    def _admit_fetch(self, entry: CatalogEntry, url: str,
                     triggered_by: int | None, ask_state: dict) -> str | None:
        """Per-ask cap + rate-limit admission shared by GET
        fetches and ai_service POSTs. Returns a denial
        reason or None.

        There is NO daily fetch budget (B, 2026-12-04:
        "shouldnt be a budget"): interactive questions are
        never denied for a day count. Fetch counts stay
        ledgered (fetches_today is a statistic, not a
        gate); background pacing lives in the research
        pulse's per-pulse cap and per-goal backoff. The
        guaranteed reference slot is exempt from the
        per-ask cap (v1.5.4): it fetches first and retries
        elsewhere cannot starve it."""
        if self.deadline is not None and \
                time.monotonic() >= self.deadline:
            return "tick_deadline"
        is_guaranteed = entry.id == ask_state.get("guaranteed_id")
        if not is_guaranteed and ask_state["fetches"] >= int(
                self.config.get("max_fetches_per_ask", 6)):
            self._deny(entry, url, "budget_ask", triggered_by)
            return "budget_ask"
        last = self._last_fetch.get(entry.id)
        # Hops of one logical query (dependency, follow) share the
        # entry's rate-limit slot: the limit spaces separate
        # queries, it does not block a query's own second hop.
        if last is not None and entry.id not in ask_state.get("entries_fetched", set()) \
                and (self._now() - last) < entry.rate_limit_s:
            self._deny(entry, url, "rate_limit", triggered_by)
            return "rate_limit"
        ask_state["fetches"] += 1
        ask_state.setdefault("entries_fetched", set()).add(entry.id)
        self._last_fetch[entry.id] = self._now()
        return None

    def _record_fetch_failure(self, ask_state: dict, entry,
                              url: str | None, error_class: str,
                              error: str) -> None:
        """Ledger one per-source fetch/extract failure
        (v1.5.2): a broken source is data, never a crash.
        The ask continues with the remaining sources and
        reports the failure summary honestly."""
        record = {"catalog_id": getattr(entry, "id", None),
                  "error_class": error_class,
                  "error": str(error)[:200]}
        ask_state.setdefault("failures", []).append(record)
        self.mind.ledger.append("catalog_fetch_error", {
            **record, "url": url,
        })

    @staticmethod
    def _is_transient(error_kind, status, reason: str) -> bool:
        """Transient fetch failures worth one retry (v1.5.3):
        DNS, timeout, connection reset, HTTP 5xx, HTTP 429.
        Other 4xx are answers, not transients — never retried."""
        if error_kind in ("dns", "timeout", "reset"):
            return True
        if status is not None:
            return status == 429 or status >= 500
        text = str(reason or "").lower()
        if "getaddrinfo" in text or "timed out" in text \
                or "timeout" in text or "connection reset" in text \
                or "broken pipe" in text \
                or "name or service not known" in text \
                or "temporary failure in name resolution" in text:
            return True
        m = re.search(r"http error (\d{3})", text)
        if m:
            code = int(m.group(1))
            return code == 429 or code >= 500
        return False

    def _fetch_once(self, entry: CatalogEntry, url: str,
                    triggered_by: int | None, ask_state: dict,
                    headers: dict | None = None):
        """One logical gated fetch, with one retry on
        transient failures (v1.5.3). Returns
        (text|None, denial_reason|None).

        Each attempt is admitted separately (the per-ask
        cap counts attempts honestly; there is no daily
        budget) and ledgered as its own catalog_fetch with
        an attempt number.
        Retry-After on 429 is respected up to the configured
        cap; other transients wait the configured backoff.
        Never raises (v1.5.2): fetch-layer exceptions are
        caught, ledgered, and returned as fetch_failed."""
        try:
            retries = int(self.config.get("fetch_retries", 1))
        except (TypeError, ValueError):
            retries = 1
        try:
            backoff = float(self.config.get(
                "fetch_retry_backoff_s", 2.0))
        except (TypeError, ValueError):
            backoff = 2.0
        try:
            cap = float(self.config.get(
                "fetch_retry_after_cap_s", 10.0))
        except (TypeError, ValueError):
            cap = 10.0
        attempt = 0
        while True:
            attempt += 1
            denial = self._admit_fetch(
                entry, url, triggered_by, ask_state)
            if denial:
                return None, denial
            text, denial, failure = self._fetch_attempt(
                entry, url, triggered_by, ask_state, headers,
                attempt)
            if text is not None:
                return text, None
            if denial != "fetch_failed" or failure is None:
                return None, denial
            error_class, error, error_kind, status, retry_after = failure
            transient = self._is_transient(error_kind, status, error)
            if not transient or attempt > retries:
                self._record_fetch_failure(
                    ask_state, entry, url, error_class, error)
                return None, "fetch_failed"
            delay = backoff
            if retry_after is not None:
                delay = min(max(retry_after, 0.0), cap)
            self.mind.ledger.append("catalog_fetch_retry", {
                "catalog_id": entry.id, "url": url,
                "attempt": attempt, "next_attempt": attempt + 1,
                "error_class": error_class,
                "error": str(error)[:200],
                "error_kind": error_kind, "status": status,
                "delay_s": delay,
            })
            if self.deadline is not None:
                remaining = self.deadline - time.monotonic()
                if remaining <= 0:
                    return None, "tick_deadline"
                delay = min(delay, remaining)
            if delay > 0:
                self._sleep(delay)

    def _fetch_attempt(self, entry: CatalogEntry, url: str,
                       triggered_by: int | None, ask_state: dict,
                       headers: dict | None, attempt: int):
        """One fetch attempt. Returns (text, denial, failure)
        where failure is (error_class, error, error_kind,
        status, retry_after) for fetch_failed, else None.
        Ledgers catalog_fetch for the attempt; failure
        recording is the caller's (final attempt only)."""
        ledger = self.mind.ledger
        if self.fetcher is not None:
            allowed, reason = self.world.check_fetch(url, triggered_by)
            if not allowed:
                ledger.append("catalog_fetch", {
                    "catalog_id": entry.id, "url": url, "ok": False,
                    "reason": reason, "via": "injected_fetcher",
                    "attempt": attempt,
                })
                return None, "gate", None
            try:
                ok, text, reason = self.fetcher(url, triggered_by)
            except Exception as exc:
                kind, status, retry_after = _classify_fetch_error(exc)
                ledger.append("catalog_fetch", {
                    "catalog_id": entry.id, "url": url, "ok": False,
                    "reason": f"fetch failed: {exc}",
                    "via": "injected_fetcher", "attempt": attempt,
                })
                return None, "fetch_failed", (
                    type(exc).__name__, str(exc), kind, status,
                    retry_after)
            sha = hashlib.sha256(text.encode("utf-8")).hexdigest() if ok and text else None
            ledger.append("catalog_fetch", {
                "catalog_id": entry.id, "url": url, "ok": bool(ok),
                "reason": reason, "sha256": sha,
                "bytes": len(text.encode("utf-8")) if ok and text else 0,
                "via": "injected_fetcher",
                "header_names": sorted(headers or {}),
                "attempt": attempt,
            })
            if not ok or text is None:
                reason_text = str(reason or "fetcher returned no text")
                kind, status, retry_after = _classify_fetch_error(
                    Exception(reason_text))
                return None, "fetch_failed", (
                    "fetch_failed", reason_text, kind, status,
                    retry_after)
            ask_state["fetches_ok"] = ask_state.get("fetches_ok", 0) + 1
            return text, None, None
        try:
            timeout = 10.0
            if self.deadline is not None:
                timeout = max(1.0, min(
                    10.0, self.deadline - time.monotonic()))
            result = self.world.fetch_url(
                url, triggered_by, headers=headers, timeout=timeout,
                respect_robots=False if entry.robots == "api_terms" else None)
        except Exception as exc:
            kind, status, retry_after = _classify_fetch_error(exc)
            ledger.append("catalog_fetch", {
                "catalog_id": entry.id, "url": url, "ok": False,
                "reason": f"fetch failed: {exc}", "via": "world",
                "attempt": attempt,
            })
            return None, "fetch_failed", (
                type(exc).__name__, str(exc), kind, status, retry_after)
        ledger.append("catalog_fetch", {
            "catalog_id": entry.id, "url": url, "ok": result.ok,
            "reason": result.reason, "sha256": result.sha256,
            "bytes": result.nbytes, "via": "world",
            "attempt": attempt,
        })
        if not result.ok or result.text is None:
            reason = result.reason or ""
            if "robots" in reason:
                return None, "robots", None
            if "allowlist" in reason or "disabled" in reason:
                return None, "gate", None
            return None, "fetch_failed", (
                "fetch_failed", reason,
                getattr(result, "error_kind", None),
                getattr(result, "status", None),
                getattr(result, "retry_after", None))
        ask_state["fetches_ok"] = ask_state.get("fetches_ok", 0) + 1
        return result.text, None, None

    def _api_key_for(self, entry: CatalogEntry) -> str | None:
        needs_key = ("{api_key}" in entry.url_template
                     or entry.auth_header
                     or entry.entry_type == "ai_service")
        if not needs_key:
            return None
        if entry.auth_env:
            value = os.environ.get(entry.auth_env)
            if value:
                return value
        return entry.auth_default

    def _entry_configured(self, entry: CatalogEntry) -> bool:
        """Keyed entries (search engines, ai_service) stay out of
        routing until the owner supplies the key: disabled until
        configured, never silently fetched without one."""
        if entry.auth == "optional_key_env" and self._api_key_for(entry) is None:
            return False
        for env_name in (entry.env_params or {}).values():
            if not os.environ.get(env_name):
                return False
        return True

    def _headers_for(self, entry: CatalogEntry) -> dict:
        if entry.auth_header:
            key = self._api_key_for(entry)
            if key:
                return {entry.auth_header: key}
        return {}

    def _publisher_map(self) -> dict:
        """Registrable domain -> (tier, publisher) from the catalog
        itself, for tiering search results by their publisher."""
        out = {}
        for entry in self.catalog.active():
            domain = registrable_domain(f"https://{entry.host}/")
            if domain:
                out[domain] = (entry.trust_tier, entry.publisher_type)
        return out

    def _fetch_entry(self, entry: CatalogEntry, question: str,
                     triggered_by: int | None, ask_state: dict,
                     goal_id: int, depth: int = 0):
        """Fetch one entry (with dependency/follow hops), extract,
        ingest claims. Returns (claims, route_record)."""
        record = {"catalog_id": entry.id, "fetched": False,
                  "claims": 0, "denial": None}
        fills: dict = {}
        claims: list = []
        if entry.depends_on and depth == 0:
            dep_id = entry.depends_on.get("entry")
            dep = self.catalog.entries.get(dep_id)
            if dep is None or not dep.enabled:
                record["denial"] = "dependency_unavailable"
                self._deny(entry, entry.url_template,
                           "dependency_unavailable", triggered_by)
                return claims, record
            # Place dependencies (geocoding) query by the place
            # phrase, never by the whole question: "current
            # weather in Dayton, Ohio" must not geocode the word
            # "current" (v1.0.3 audit fix, cluster 2a).
            dep_question = question
            if entry.depends_on.get("place_query"):
                place = _place_query(question)
                if place:
                    dep_question = place
                    record["place_query"] = place
            dep_cache = ask_state.setdefault("dep_cache", {})
            if dep_id in dep_cache:
                dep_claims, dep_record, dep_text = dep_cache[dep_id]
                dep_record = dict(dep_record, cached=True)
            else:
                dep_claims, dep_record, dep_text = self._fetch_entry_raw(
                    dep, dep_question, triggered_by, ask_state, goal_id)
                dep_cache[dep_id] = (dep_claims, dep_record, dep_text)
            claims.extend(dep_claims)
            record["dependency"] = dep_record
            if dep_text is None:
                record["denial"] = "dependency_failed"
                return claims, record
            fills, place_name = self._dependency_fills(
                entry, dep_text, question)
            if place_name:
                record["dependency_place"] = place_name
            if fills is None:
                # Place-style dependencies (geocoding) often need
                # the bare entity, not "Dayton Ohio": retry once
                # with the first token of the place/entity phrase.
                entity = dep_question if dep_question != question \
                    else dep._entity_query(question)
                first = entity.split()[0] if entity.split() else ""
                if first and first.lower() != entity.lower():
                    dep_claims2, dep_record2, dep_text2 = \
                        self._fetch_entry_raw(
                            dep, first, triggered_by, ask_state, goal_id)
                    claims.extend(dep_claims2)
                    record["dependency_retry"] = dep_record2
                    if dep_text2 is not None:
                        fills, place_name = self._dependency_fills(
                            entry, dep_text2, question)
                        if place_name:
                            record["dependency_place"] = place_name
            if fills is None:
                record["denial"] = "dependency_no_fill"
                self._deny(entry, entry.url_template,
                           "dependency_no_fill", triggered_by)
                return claims, record
        entry_claims, entry_record, _text = self._fetch_entry_raw(
            entry, question, triggered_by, ask_state, goal_id, fills=fills)
        claims.extend(entry_claims)
        record.update(entry_record)
        return claims, record

    @staticmethod
    def _dependency_fills(entry, dep_text, question=""):
        """Resolve dependency fills; returns (fills, place_name).

        When every fill path indexes the same result list
        ("results.0.latitude", ...) and the question carries
        place tokens, the list index is chosen by validation,
        not blindly 0: a candidate must share a place token with
        its name (or two across name/admin/country fields).
        No validating candidate -> (None, "") and the dependent
        entry abstains instead of answering for the wrong place
        (v1.0.3 audit fix, cluster 2a)."""
        try:
            payload = json.loads(dep_text)
        except json.JSONDecodeError:
            return None, ""
        spec = entry.depends_on.get("fills") or {}
        paths = dict(spec)
        place_name = ""
        indexed = _indexed_list_prefix(paths)
        if indexed is not None and question:
            prefix, index = indexed
            place_tokens = set(tokenize(_place_query(question)))
            if place_tokens:
                results = resolve_value(payload, prefix)
                chosen = _validated_place_index(results, place_tokens)
                if chosen is None:
                    return None, ""
                if chosen != index:
                    paths = {
                        ph: ".".join(
                            [prefix, str(chosen)]
                            + str(path).split(".")[len(prefix.split(".")) + 1:])
                        for ph, path in paths.items()}
                item = results[chosen] if isinstance(results, list) else {}
                if isinstance(item, dict):
                    place_name = str(item.get("name")
                                     or item.get("display_name") or "")
        fills = {}
        for ph, path in paths.items():
            value = resolve_value(payload, path)
            if value is None:
                return None, ""
            fills[ph] = value
        return fills, place_name

    def _fetch_ai(self, entry, question, triggered_by, ask_state):
        """One ai_service query: gated POST, same budgets/rate
        limits as any fetch. The prompt contains ONLY the question
        — no ledger contents, no memory, no personal data — by
        construction: messages is exactly one user message whose
        content is the question string. Returns (text, denial)."""
        url = entry.url_template
        key = self._api_key_for(entry)
        if key is None:
            self._deny(entry, url, "key_missing", triggered_by)
            return None, "key_missing"
        denial = self._admit_fetch(entry, url, triggered_by, ask_state)
        if denial:
            return None, denial
        payload = {
            "model": entry.model,
            "messages": [{"role": "user", "content": question}],
            "temperature": 0,
        }
        headers = {"Authorization": f"Bearer {key}"}
        ledger = self.mind.ledger
        if self.ai_fetcher is not None:
            allowed, reason = self.world.check_fetch(url, triggered_by)
            if not allowed:
                ledger.append("catalog_fetch", {
                    "catalog_id": entry.id, "url": url, "ok": False,
                    "reason": reason, "via": "injected_ai_fetcher",
                })
                return None, "gate"
            try:
                ok, text, reason = self.ai_fetcher(
                    url, payload, headers, triggered_by)
            except Exception as exc:
                self._record_fetch_failure(
                    ask_state, entry, url,
                    type(exc).__name__, str(exc))
                return None, "fetch_failed"
            sha = hashlib.sha256(text.encode("utf-8")).hexdigest() \
                if ok and text else None
            ledger.append("catalog_fetch", {
                "catalog_id": entry.id, "url": url, "ok": bool(ok),
                "reason": reason, "sha256": sha,
                "bytes": len(text.encode("utf-8")) if ok and text else 0,
                "via": "injected_ai_fetcher", "model": entry.model,
            })
            if not ok or text is None:
                return None, "fetch_failed"
            return text, None
        try:
            result = self.world.post_json(url, payload, triggered_by,
                                          headers=headers)
        except Exception as exc:
            self._record_fetch_failure(
                ask_state, entry, url, type(exc).__name__, str(exc))
            return None, "fetch_failed"
        ledger.append("catalog_fetch", {
            "catalog_id": entry.id, "url": url, "ok": result.ok,
            "reason": result.reason, "sha256": result.sha256,
            "bytes": result.nbytes, "via": "world_post",
            "model": entry.model,
        })
        if not result.ok or result.text is None:
            reason = result.reason or ""
            if "allowlist" in reason or "disabled" in reason:
                return None, "gate"
            return None, "fetch_failed"
        return result.text, None

    def _fetch_entry_raw(self, entry, question, triggered_by, ask_state,
                         goal_id, fills=None):
        """Per-source fetch+extract, never raising (v1.5.2):
        extract/ingest exceptions (malformed payloads,
        platform quirks) ledger as catalog_fetch_error and
        degrade this source to a denial; other sources in
        the same ask still run."""
        try:
            return self._fetch_entry_raw_inner(
                entry, question, triggered_by, ask_state, goal_id,
                fills=fills)
        except Exception as exc:
            self._record_fetch_failure(
                ask_state, entry, getattr(entry, "url_template", None),
                type(exc).__name__, str(exc))
            record = {"catalog_id": entry.id, "fetched": False,
                      "claims": 0, "denial": "fetch_error"}
            return [], record, None

    def _fetch_entry_raw_inner(self, entry, question, triggered_by,
                               ask_state, goal_id, fills=None):
        record = {"catalog_id": entry.id, "fetched": False,
                  "claims": 0, "denial": None}
        if entry.entry_type == "ai_service":
            text, denial = self._fetch_ai(
                entry, question, triggered_by, ask_state)
            if text is None:
                record["denial"] = denial
                return [], record, None
            record["fetched"] = True
            extracted = extract_claims(
                entry, text, question, entry.url_template)
            claims = extracted.claims[:int(
                self.config.get("max_claims_per_source", 5))]
            ingested = self._ingest_claims(
                claims, entry, entry.url_template, goal_id)
            record["claims"] = len(ingested)
            return ingested, record, text
        api_key = self._api_key_for(entry)
        url_question = question
        standings_ctx = None
        if entry.id == "wikipedia_search":
            standings_ctx = self._standings_context(question)
            if standings_ctx:
                url_question = standings_ctx["search_query"]
        url = entry.build_url(url_question, fills=fills, api_key=api_key)
        derived_query = entry.search_query_for(url_question)
        if derived_query is not None:
            record["search_query"] = derived_query
            self.mind.ledger.append("catalog_search_query", {
                "catalog_id": entry.id, "question": question,
                "search_query": derived_query,
                "standings": bool(standings_ctx),
            })
        if url is None:
            missing_env = any(
                not os.environ.get(name)
                for name in (entry.env_params or {}).values())
            reason = "key_missing" if (
                ("{api_key}" in entry.url_template and api_key is None)
                or missing_env) else "no_url_for_question"
            record["denial"] = reason
            self._deny(entry, entry.url_template, reason, triggered_by)
            return [], record, None
        headers = self._headers_for(entry)
        text, denial = self._fetch_once(
            entry, url, triggered_by, ask_state, headers=headers)
        if text is None:
            record["denial"] = denial
            return [], record, None
        record["fetched"] = True
        publisher_map = self._publisher_map()
        extracted = extract_claims(entry, text, question, url, fills=fills,
                                   publisher_map=publisher_map)
        if extracted.follow_ids:
            spec = entry.extraction
            follow_url = spec["follow_template"].replace(
                "{ids}", ",".join(extracted.follow_ids))
            ftext, fdenial = self._fetch_once(
                entry, follow_url, triggered_by, ask_state, headers=headers)
            if ftext is None:
                record["denial"] = fdenial
                return [], record, text
            extracted = extract_claims(entry, ftext, question, follow_url,
                                       fills=fills,
                                       publisher_map=publisher_map)
            text = ftext
            url = follow_url
        elif extracted.follow_url:
            follow_url = extracted.follow_url
            follow_subject = extracted.follow_subject
            ftext, fdenial = self._fetch_once(
                entry, follow_url, triggered_by, ask_state, headers=headers)
            if ftext is None:
                record["denial"] = fdenial
                return [], record, text
            if entry.extraction.get("follow_kind") == "text":
                extracted = _extract_text(
                    entry, entry.extraction, ftext, question, follow_url)
                for claim in extracted.claims:
                    claim["subject"] = follow_subject
                    claim["predicate"] = "full text"
            else:
                extracted = extract_claims(
                    entry, ftext, question, follow_url, fills=fills,
                    publisher_map=publisher_map)
            text = ftext
            url = follow_url
        claims = extracted.claims[:int(
            self.config.get("max_claims_per_source", 5))]
        if entry.id == "wikipedia_search" and not standings_ctx:
            summary_claims, summary_info = self._wiki_summary_follow(
                entry, question, triggered_by, ask_state, extracted)
            if summary_info.get("outcome") != "shape_none":
                record["summary_follow"] = summary_info
            if summary_claims:
                # A summary claim supersedes the snippet claim
                # for the same page (fuller text, same source);
                # keeping both lets ingest dedup drop the
                # fuller one against the snippet.
                summary_subjects = {
                    c.get("subject", "") for c in summary_claims}
                claims = summary_claims + [
                    c for c in claims
                    if c.get("subject", "") not in summary_subjects]
        if standings_ctx:
            standings_claims, standings_info = self._standings_follow(
                entry, question, triggered_by, ask_state,
                extracted, standings_ctx)
            record["standings"] = standings_info
            if standings_claims:
                claims = standings_claims + claims
        # Ingest shape-answering claims last (v1.5.4 live
        # gate): every ingest runs a pulse that can prune,
        # so the claims that answer the question should
        # face the fewest subsequent pulses before
        # evaluation. Stable within each group.
        try:
            _shape = classify_shape(question)
            if _shape.get("shape") != "none":
                claims = sorted(
                    claims,
                    key=lambda c: claim_answers_shape(
                        _shape, c.get("text", ""),
                        subject=c.get("subject", ""),
                        predicate=c.get("predicate", ""),
                        value=c.get("value", "")))
        except Exception:
            pass
        ingested = self._ingest_claims(claims, entry, url, goal_id)
        record["claims"] = len(ingested)
        return ingested, record, text

    # -- Wikipedia summary follow (v1.5.3) ---------------------------------------
    #
    # Search snippets are fragments: the Cincinnati Bengals
    # snippet carries no founding year, so a founding
    # question abstained live even though the page's lead
    # paragraph states "founded in 1968". When the question
    # has a shape (date/person/quantity/...) and no search
    # snippet carries the asked attribute, follow to the
    # page summary (lead paragraph) for up to two result
    # titles, through the same S4 gate and budgets. Shape-
    # none questions never pay the extra fetch: snippets
    # already answer them. Outcome recorded on the route
    # record; failures abstain visibly, never silently.

    def _wiki_summary_follow(self, entry, question, triggered_by,
                             ask_state, extracted):
        try:
            today_iso = datetime.fromtimestamp(
                self._now(), timezone.utc).date().isoformat()
        except (OverflowError, OSError, ValueError):
            today_iso = None
        shape_info = classify_shape(question, today=today_iso)
        if shape_info.get("shape") == "none":
            return [], {"outcome": "shape_none"}
        info = {"outcome": "not_attempted",
                "shape": shape_info.get("shape")}

        def _answers(claim):
            if not claim_answers_shape(
                    shape_info, claim.get("text", ""),
                    subject=claim.get("subject", ""),
                    predicate=claim.get("predicate", ""),
                    value=claim.get("value", "")):
                return False
            # Definition summary follow (v1.5.4): a topical
            # snippet is not a definition. The follow runs
            # until a definitional sentence is in hand, so
            # the answer can lead with the summary.
            if shape_info.get("shape") == "definition":
                return is_definitional(
                    shape_info, claim.get("text", ""))
            # Office-holder currency (v1.5.4 gate): a
            # "current president" question is not answered
            # by an office description that happens to bind
            # a person somewhere. The follow runs until a
            # claim binds person + office + currency.
            if shape_info.get("shape") == "person" \
                    and office_tokens(shape_info):
                q_low = str(shape_info.get(
                    "question", "")).lower()
                if "current" in q_low or "incumbent" in q_low:
                    return incumbent_bound(
                        shape_info, claim.get("text", ""))
            return True

        if any(_answers(c) for c in extracted.claims):
            info["outcome"] = "snippet_answers"
            return [], info
        titles = []
        for claim in extracted.claims:
            subject = claim.get("subject", "")
            if subject and subject not in titles:
                titles.append(subject)
        if not titles:
            info["outcome"] = "no_titles"
            return [], info
        # Entity page first: "Cincinnati Bengals" before
        # "2026 Cincinnati Bengals season" — the entity page
        # carries the founding attribute; season pages do
        # not, and ingest dedup can merge near-duplicate
        # same-entity claims, so the answering claim must
        # be fetched and ingested first.
        entity_tokens = set(shape_info.get("entity_tokens") or [])

        def _title_key(title):
            overlap = len(set(tokenize(title)) & entity_tokens)
            return (-overlap, len(title), title)

        titles.sort(key=_title_key)
        # Office-holder questions (v1.5.4 gate): the office
        # page ("President of the United States") carries
        # the incumbent sentence; the bare office word
        # ("President") and parenthetical namesakes
        # ("President (band)") do not. Rank office-of-place
        # titles first in search order, skip parenthetical
        # titles while office titles exist, and try up to
        # three so the incumbent page is reached.
        max_titles = 2
        offices = office_tokens(shape_info)
        if shape_info.get("shape") == "person" and offices:
            def _office_rank(title):
                low = title.lower()
                for office in offices:
                    if low.startswith(office + " of "):
                        return 0
                if low in offices:
                    return 1
                if "(" in title:
                    return 3
                return 2
            search_order = {t: i for i, t in enumerate(
                [c.get("subject", "")
                 for c in extracted.claims])}
            titles.sort(key=lambda t: (
                _office_rank(t),
                search_order.get(t, len(search_order))))
            if any(_office_rank(t) == 0 for t in titles):
                titles = [t for t in titles
                          if _office_rank(t) < 3]
            max_titles = 3
        claims = []
        for title in titles[:max_titles]:
            # Full intro extract, not the REST summary: the
            # summary truncates to the first sentences and
            # drops the founding sentence this follow exists
            # to find (verified live on Cincinnati Bengals).
            summary_url = (
                "https://en.wikipedia.org/w/api.php?action=query"
                "&prop=extracts&exintro=1&explaintext=1"
                "&format=json&titles="
                + quote(title, safe=""))
            text, denial = self._fetch_once(
                entry, summary_url, triggered_by, ask_state)
            if text is None:
                info["outcome"] = f"summary_fetch_{denial}"
                break
            try:
                pages = json.loads(text)["query"]["pages"]
                extract = next(iter(pages.values())).get(
                    "extract", "")
            except (json.JSONDecodeError, KeyError, TypeError,
                    StopIteration, AttributeError):
                info["outcome"] = "summary_unparseable"
                break
            if not extract:
                continue
            page_url = ("https://en.wikipedia.org/wiki/"
                        + quote(title.replace(" ", "_"), safe=""))
            # Claim-sized, not page-sized: the catalog
            # contract is one statement per claim, and a
            # whole-intro claim can be pruned by its own
            # ingest pulse (claim_lost). Keep the lead
            # sentence plus the sentence(s) carrying the
            # asked attribute.
            sentences = _sentences(extract)
            answering = [
                s for s in sentences
                if claim_answers_shape(
                    shape_info, f"{title}: {s}", subject=title,
                    predicate="summary", value=s)]
            # Office+currency: the incumbent-binding
            # sentence is the answer; an earlier sentence
            # that merely passes the person gate (a
            # historical aside) must not be chosen over it.
            if shape_info.get("shape") == "person" \
                    and office_tokens(shape_info):
                answering.sort(key=lambda s: not incumbent_bound(
                    shape_info, f"{title}: {s}"))
            if shape_info.get("shape") == "definition":
                answering.sort(key=lambda s: not is_definitional(
                    shape_info, s))
            chosen = []
            if shape_info.get("shape") == "definition" and answering:
                # The summary is the strongest definitional
                # sentence (most novel content), not a weak
                # opener ("X is a scientific concept").
                entity = set(shape_info.get("entity_tokens") or [])
                definitional = [s for s in answering
                                if is_definitional(shape_info, s)]
                pool = definitional or answering
                best = max(pool, key=lambda s: (
                    len({t for t in tokenize(s)
                         if t not in entity and len(t) >= 3}),
                    -pool.index(s)))
                chosen = [best]
            else:
                # The answering sentence alone (the claim
                # text carries the page title as its prefix,
                # binding the entity): lead+answering pairs
                # are longer, and a longer claim can be
                # pruned by its own ingest pulse before it
                # ever answers (claim_lost, found at the
                # v1.5.4 gate on the US president follow).
                if answering:
                    chosen = answering[:1]
                elif sentences:
                    chosen = sentences[:1]
            if not chosen:
                chosen = sentences[:2]
            claim_text = f"{title}: " + " ".join(chosen)
            claim = _claim(entry, claim_text, title,
                           "summary", " ".join(chosen), page_url)
            claims.append(claim)
            info["outcome"] = "parsed"
            info["title"] = title
            if _answers(claim):
                # Office+currency questions fetch every
                # office title even after the first binds:
                # with no country named, several incumbents
                # may bind, and the ambiguity must be
                # surfaced, not settled by fetch order.
                q_low = str(shape_info.get(
                    "question", "")).lower()
                if not (shape_info.get("shape") == "person"
                        and office_tokens(shape_info)
                        and ("current" in q_low
                             or "incumbent" in q_low)):
                    break
        if claims and info["outcome"] == "not_attempted":
            info["outcome"] = "parsed"
        if not claims and info["outcome"] == "not_attempted":
            info["outcome"] = "no_summary_claim"
        claims.sort(key=lambda c: not _answers(c))
        return claims, info

    # -- standings follow (v1.5.3) -------------------------------------------------
    #
    # "Who has the best record in the NFL" cannot be answered
    # from search snippets: the standings live in tables on
    # the season page, transcluded as templates. The follow
    # hop fetches the season page's standings section through
    # the Wikipedia parse API (section HTML fits the S4 size
    # cap where the full page does not), parses W/L rows
    # deterministically, and emits a standings claim naming
    # the best record. No table, no claim — the honest
    # abstention path remains.

    _LEAGUE_NAMES = {
        "nfl": "NFL", "nba": "NBA", "mlb": "MLB", "nhl": "NHL",
        "wnba": "WNBA", "mls": "MLS",
    }

    def _standings_context(self, question: str) -> dict | None:
        tokens = set(tokenize(question))
        league = None
        for cue, name in self._LEAGUE_NAMES.items():
            if cue in tokens:
                league = name
                break
        if league is None:
            lowered = str(question or "").lower()
            for phrase, name in (
                    ("national football league", "NFL"),
                    ("national basketball association", "NBA"),
                    ("major league baseball", "MLB"),
                    ("national hockey league", "NHL")):
                if phrase in lowered:
                    league = name
                    break
        if league is None:
            return None
        if not (tokens & {"record", "standings"}):
            return None
        try:
            today = datetime.fromtimestamp(
                self._now(), timezone.utc).date()
        except (OverflowError, OSError, ValueError):
            today = datetime.now(timezone.utc).date()
        year = today.year
        # Seasons spanning the new year: Jan/Feb belong to
        # the season that started the previous calendar year.
        if league in ("NFL", "NBA", "NHL", "WNBA") \
                and today.month in (1, 2):
            year -= 1
        return {"league": league, "season_year": year,
                "search_query": f"{year} {league} season"}

    def _standings_follow(self, entry, question, triggered_by,
                          ask_state, extracted, ctx):
        """Fetch + parse the season page standings section.
        Returns (claims, info); claims empty on any failure,
        with the reason in info — never raises."""
        info = {"league": ctx["league"],
                "season_year": ctx["season_year"],
                "outcome": "not_attempted"}
        titles = [c.get("subject", "") for c in extracted.claims
                  if c.get("subject")]
        title = ""
        for candidate in titles:
            low = candidate.lower()
            if str(ctx["season_year"]) in candidate \
                    and "season" in low:
                title = candidate
                break
        if not title:
            for candidate in titles:
                if "season" in candidate.lower():
                    title = candidate
                    break
        if not title:
            title = ctx["search_query"]
        info["page"] = title
        page_q = quote_plus(title)
        sections_url = (
            "https://en.wikipedia.org/w/api.php?action=parse"
            f"&page={page_q}&prop=sections&format=json")
        text, denial = self._fetch_once(
            entry, sections_url, triggered_by, ask_state)
        if text is None:
            info["outcome"] = f"sections_fetch_{denial}"
            return [], info
        try:
            sections = json.loads(text)["parse"]["sections"]
        except (json.JSONDecodeError, KeyError, TypeError):
            info["outcome"] = "sections_unparseable"
            return [], info
        section_index = None
        for section in sections:
            line = str(section.get("line", "")).lower()
            if "standings" in line:
                section_index = section.get("index")
                if "regular" in line:
                    break
        if section_index is None:
            info["outcome"] = "no_standings_section"
            return [], info
        section_url = (
            "https://en.wikipedia.org/w/api.php?action=parse"
            f"&page={page_q}&prop=text&section={section_index}"
            "&format=json")
        text, denial = self._fetch_once(
            entry, section_url, triggered_by, ask_state)
        if text is None:
            info["outcome"] = f"section_fetch_{denial}"
            return [], info
        try:
            section_html = json.loads(text)["parse"]["text"]["*"]
        except (json.JSONDecodeError, KeyError, TypeError):
            info["outcome"] = "section_unparseable"
            return [], info
        rows = _parse_standings_rows(section_html)
        if not rows:
            info["outcome"] = "no_standings_rows"
            return [], info
        best = max(rows, key=lambda r: (r["pct"], r["wins"],
                                        -r["losses"], r["team"]))
        info["outcome"] = "parsed"
        info["teams"] = len(rows)
        info["best_team"] = best["team"]
        # Ties are stated as ties: crowning one of several
        # equal records would be a sourced-but-wrong lead.
        tied = [r for r in rows
                if abs(r["pct"] - best["pct"]) < 0.0005]
        tied.sort(key=lambda r: (-r["wins"], r["losses"],
                                 r["team"]))
        info["tied_teams"] = [r["team"] for r in tied]

        def _record(row):
            text = f"{row['wins']}-{row['losses']}"
            if row["ties"]:
                text += f"-{row['ties']}"
            return text

        record_text = _record(best)
        if len(tied) == 1:
            claim_text = (
                f"{best['team']} has the best record in the "
                f"{ctx['league']} at {record_text} "
                f"({best['pct']:.3f} winning percentage) in the "
                f"{ctx['season_year']} season standings.")
            subject = best["team"]
        else:
            records = {_record(r) for r in tied}
            names = " and ".join(r["team"] for r in tied)
            if len(records) == 1:
                claim_text = (
                    f"{names} are tied for the best record in "
                    f"the {ctx['league']} at {record_text} "
                    f"({best['pct']:.3f} winning percentage) in "
                    f"the {ctx['season_year']} season standings.")
            else:
                named = ", ".join(
                    f"{r['team']} ({_record(r)})" for r in tied)
                claim_text = (
                    f"{named} are tied for the best winning "
                    f"percentage ({best['pct']:.3f}) in the "
                    f"{ctx['league']} in the "
                    f"{ctx['season_year']} season standings.")
            subject = tied[0]["team"]
            record_text = _record(tied[0])
        page_url = ("https://en.wikipedia.org/wiki/"
                    + quote(title.replace(" ", "_"), safe=""))
        claim = _claim(entry, claim_text, subject,
                       "standings", record_text, page_url)
        return [claim], info

    def _ingest_claims(self, claims, entry, fetch_url, goal_id) -> list:
        out = []
        for claim in claims:
            url = claim["url"] or fetch_url
            tier = self.research._source_tier(url)
            extra = {
                "catalog_id": entry.id,
                "catalog_tier": claim.get("tier") or entry.trust_tier,
                "publisher_type": claim.get("publisher_type")
                or entry.publisher_type,
                "catalog_subject": claim["subject"],
                "catalog_predicate": claim["predicate"],
                "catalog_value": claim["value"],
            }
            ingested = self.research.ingest_claim_text(
                claim["text"], url, goal_id, source_tier=tier,
                extra_provenance=extra)
            for row in ingested:
                claim = dict(claim)
                claim["hash"] = row["hash"]
                claim["merged"] = row.get("merged")
                self.mind.ledger.append("catalog_claim", {
                    "catalog_id": entry.id, "hash": row["hash"],
                    "url": url, "subject": claim["subject"],
                    "predicate": claim["predicate"],
                    "value": claim["value"],
                })
                out.append(claim)
        return out

    # -- answering ------------------------------------------------------------------------

    def ask_catalog(self, question: str,
                    goal_id: int | None = None) -> dict:
        question = " ".join(str(question).split())
        if not question:
            raise CatalogError("ask_catalog requires a non-empty question")
        ledger = self.mind.ledger
        query_entry = ledger.append("catalog_query", {"question": question})
        triggered_by = int(query_entry["seq"])
        if goal_id is None:
            goal = self.research._create_goal(question, "catalog", triggered_by)
            goal_id = goal["id"]
        # else: work an existing open goal (v1.5.2 background
        # tick) instead of minting a duplicate for the topic;
        # research_goal_done below closes that goal.
        if not self.enabled:
            ledger.append("catalog_fetch_denied", {
                "catalog_id": None, "url": None, "reason": "catalog_disabled",
                "triggered_by": triggered_by,
            })
            return {
                "question": question, "answer": (
                    "The card catalog is disabled, so I can't look this "
                    "up. Enable catalog.enabled in config.json to let "
                    "Mynd consult its sources."),
                "claims": [], "abstained": True, "routes": [],
                "goal_id": goal_id, "catalog_enabled": False,
                "consult_attempted": False,
                "failures": {"fetches_ok": 0, "fetches_failed": 0,
                             "first_error": None, "errors": []},
                "disagreements": [], "ambiguities": [],
                "entity_notes": [],
                "shape_gate": {"shape": "none", "attribute": "",
                               "passed": 0, "failed": 0,
                               "enabled": False, "dated_stale": 0},
                "related_claims": [],
            }
        ask_state = {"fetches": 0, "fetches_ok": 0, "failures": []}
        try:
            today_iso = datetime.fromtimestamp(
                self._now(), timezone.utc).date().isoformat()
        except (OverflowError, OSError, ValueError):
            today_iso = None
        shape_info = classify_shape(question, today=today_iso)
        try:
            weights = self.weights()
            top_k = int(self.config.get("top_k", 5))
            routable = [e for e in self.catalog.active()
                        if self._entry_configured(e)]
            routes = route(question, routable, weights, top_k,
                           shape_info=shape_info)
            exclusions = route_exclusions(
                question, routable, weights, shape_info=shape_info)
        except Exception as exc:
            # Routing itself failed: still ledger the route
            # event (zero routes + error) so the consult is
            # visible in the record (v1.5.2 — B's ledger
            # showed a consult that left no trace at all).
            self._record_fetch_failure(
                ask_state, None, None, type(exc).__name__, str(exc))
            routes = []
            ledger.append("catalog_route", {
                "question": question, "routes": routes,
                "triggered_by": triggered_by,
                "error_class": type(exc).__name__,
                "error": str(exc)[:200],
            })
        else:
            ledger.append("catalog_route", {
                "question": question, "routes": routes,
                "excluded": exclusions,
                "shape": shape_info["shape"],
                "triggered_by": triggered_by,
            })
        # Guaranteed slot first (route() orders it first):
        # mark it so _admit_fetch exempts it from the
        # per-ask cap.
        ask_state["guaranteed_id"] = next(
            (r["catalog_id"] for r in routes if r.get("guaranteed")),
            None)
        all_claims: list = []
        route_records = []
        for route_row in routes:
            entry = self.catalog.entries[route_row["catalog_id"]]
            try:
                claims, record = self._fetch_entry(
                    entry, question, triggered_by, ask_state, goal_id)
            except Exception as exc:
                # Belt over the per-source catches: one source
                # must never sink the consult (v1.5.2).
                self._record_fetch_failure(
                    ask_state, entry, None,
                    type(exc).__name__, str(exc))
                claims, record = [], {
                    "catalog_id": entry.id, "fetched": False,
                    "claims": 0, "denial": "fetch_error"}
            record["score"] = route_row["score"]
            route_records.append(record)
            all_claims.extend(claims)
        try:
            outcomes = self.research.evaluate_claims()
        except Exception as exc:
            self._record_fetch_failure(
                ask_state, None, None, type(exc).__name__, str(exc))
            outcomes = []
        promoted = {o["hash"] for o in outcomes if o.get("promoted")}
        seen_hashes = set()
        deduped = []
        for claim in all_claims:
            if claim["hash"] not in seen_hashes:
                seen_hashes.add(claim["hash"])
                deduped.append(claim)
        all_claims = deduped
        # Semantic relevance (v1.3): embedding similarity is
        # computed once per claim when the owner enabled the
        # layer. It may recall a paraphrased claim past the
        # lexical-overlap rule (never past the numeric guard)
        # and later orders within shape-passing claims with a
        # bounded weight. The shape gate below is unchanged
        # and remains a hard gate.
        semantic_sims: dict[str, float] = {}
        semantic_rescued = 0
        if self.semantic["enabled"]:
            for claim in all_claims:
                semantic_sims[claim["hash"]] = \
                    self.embed_service.similarity_texts(
                        question, claim["text"])
        relevant = []
        for claim in all_claims:
            if claim_relevant(claim["text"], question):
                relevant.append(claim)
            elif semantic_sims.get(claim["hash"], 0.0) \
                    >= self.semantic["recall_threshold"] \
                    and _numeric_guard_ok(claim["text"], question):
                relevant.append(claim)
                semantic_rescued += 1
        # Question-shape gate (v1.1): token overlap is not
        # answering. Claims must carry the asked-for attribute
        # bound to the asked-about entity; failures are demoted
        # to a labeled related set, and if nothing passes the
        # answer abstains with the goal left open. Dated
        # artifacts (v1.2) additionally require a fresh date.
        shape_gate = {"shape": shape_info["shape"],
                      "attribute": shape_info["attribute"],
                      "passed": len(relevant), "failed": 0,
                      "enabled": bool(self.config.get(
                          "shape_gating", True)),
                      "dated_stale": 0}
        related_claims = []
        if shape_gate["enabled"] and shape_info["shape"] != "none":
            passed, failed = shape_gate_claims(shape_info, relevant)
            shape_gate["passed"] = len(passed)
            shape_gate["failed"] = len(failed)
            if shape_info["shape"] == "dated_artifact":
                shape_gate["dated_stale"] = sum(
                    1 for c in failed
                    if claim_date_stale(shape_info, c["text"],
                                        c.get("value", "")))
            related_claims = [{
                "text": c["text"], "source": c["catalog_id"],
                "source_name": c["source_name"], "tier": c["tier"],
                "url": c["url"], "hash": c["hash"],
                "answers_question": False,
            } for c in failed]
            relevant = passed
        gate_event = {
            "question": question, "shape": shape_gate["shape"],
            "attribute": shape_gate["attribute"],
            "claims_passed": shape_gate["passed"],
            "claims_failed": shape_gate["failed"],
            "dated_stale": shape_gate["dated_stale"],
            "enabled": shape_gate["enabled"],
            "triggered_by": triggered_by,
        }
        if self.semantic["enabled"]:
            gate_event["semantic"] = {
                "rescued": semantic_rescued,
                "weight": self.semantic["weight"],
                "recall_threshold": self.semantic["recall_threshold"],
                "embedder_id": self.embed_service.active_id,
            }
        ledger.append("catalog_shape_gate", gate_event)
        # Entity disambiguation (v1.2): a defunct namesake's
        # claims demote to related material when the current
        # entity is identifiable; genuine same-name ambiguity
        # is surfaced, never silently resolved.
        try:
            (relevant, demoted, ambiguities, entity_notes,
             ambiguity_attributes, contested_hashes) = \
                self._disambiguate_entities(
                    shape_info, relevant, question, triggered_by)
        except Exception as exc:
            self._record_fetch_failure(
                ask_state, None, None, type(exc).__name__, str(exc))
            demoted, ambiguities, entity_notes = [], [], []
            ambiguity_attributes, contested_hashes = set(), set()
        for claim, note in demoted:
            related_claims.append({
                "text": claim["text"], "source": claim["catalog_id"],
                "source_name": claim["source_name"],
                "tier": claim["tier"], "url": claim["url"],
                "hash": claim["hash"], "answers_question": False,
                "note": note,
            })
        try:
            answer_claims, disagreements = self._compose(
                relevant, promoted, question, shape_info=shape_info,
                ambiguity_attributes=ambiguity_attributes,
                contested_hashes=contested_hashes,
                semantic_sims=semantic_sims if self.semantic["enabled"]
                else None,
                semantic_weight=self.semantic["weight"]
                if self.semantic["enabled"] else 0.0)
        except Exception as exc:
            self._record_fetch_failure(
                ask_state, None, None, type(exc).__name__, str(exc))
            answer_claims, disagreements = [], []
        for disagreement in disagreements:
            ledger.append("catalog_disagreement", disagreement)
        abstained = not answer_claims
        if abstained:
            if related_claims:
                label = ATTRIBUTE_LABELS.get(
                    shape_info["shape"], "attribute asked for")
                answer = (
                    "I found related material, but nothing that "
                    f"answers the {label}. The question stays "
                    "open as a research goal.")
            else:
                answer = ("I don't have a sourced answer for that yet. "
                          "The question stays open as a research goal.")
        else:
            parts = []
            for ambiguity in ambiguities[:1]:
                labels = "; ".join(
                    c["label"] for c in ambiguity["candidates"])
                if ambiguity.get("kind") == "office_unspecified":
                    parts.append(
                        "That depends on the country — the "
                        "question doesn't name one, and more "
                        f"than one office matches: {labels}.")
                else:
                    parts.append(
                        "Two different entities share this "
                        f"name: {labels}.")
            for disagreement in disagreements[:1]:
                sides = "; ".join(
                    f"{s['value']} ({s['source_name']})"
                    for s in disagreement["sides"])
                parts.append(
                    f"Sources disagree on {disagreement['subject']} "
                    f"({disagreement['predicate']}): {sides}.")
            for claim in answer_claims[:3]:
                parts.append(f"{claim['text']} [Source: {claim['source_name']}]")
            parts.extend(entity_notes)
            answer = " ".join(parts)
            ledger.append("research_goal_done", {
                "goal_id": goal_id, "fetches_ok": ask_state["fetches"],
                "claims": [c["hash"] for c in answer_claims],
                "via": "catalog",
            })
        self._ledger_stats(route_records)
        if self.semantic["enabled"]:
            shape_gate = {**shape_gate, "semantic": {
                "rescued": semantic_rescued,
                "weight": self.semantic["weight"],
                "recall_threshold": self.semantic["recall_threshold"],
                "embedder_id": self.embed_service.active_id,
            }}
        failures = ask_state.get("failures") or []
        return {
            "question": question, "answer": answer,
            "claims": answer_claims, "abstained": abstained,
            "routes": route_records, "goal_id": goal_id,
            "catalog_enabled": True,
            "consult_attempted": True,
            "failures": {
                "fetches_ok": int(ask_state.get("fetches_ok", 0)),
                "fetches_failed": len(failures),
                "first_error": (failures[0]["error"]
                                if failures else None),
                "errors": failures[:5],
            },
            "disagreements": disagreements,
            "ambiguities": ambiguities,
            "entity_notes": entity_notes,
            "shape_gate": shape_gate,
            "related_claims": related_claims,
        }

    # -- entity disambiguation (v1.2) ------------------------------------------------

    _LEAGUE_CUES = ("national football league", "nfl",
                    "national basketball association", "nba",
                    "major league baseball", "mlb",
                    "national hockey league", "nhl",
                    "premier league", "wnba", "mls")

    def _disambiguate_entities(self, shape_info, claims, question,
                               triggered_by):
        """Same-name different-entity handling.

        Returns (kept, demoted, ambiguities, entity_notes,
        ambiguity_attributes, contested_hashes). demoted is a
        list of (claim, note) for claims about a defunct
        namesake when a current entity is identifiable.
        Ambiguity (two entities genuinely fit) keeps all
        claims, marks them contested, and suppresses the
        shape-disagreement for that attribute — two entities
        are not one entity disagreed about."""
        demoted: list = []
        ambiguities: list = []
        entity_notes: list = []
        ambiguity_attributes: set = set()
        contested_hashes: set = set()
        shape = shape_info.get("shape", "none")
        if shape == "date" and shape_info.get("attribute") == "founding":
            kept = self._disambiguate_founding(
                shape_info, claims, question, triggered_by,
                demoted, ambiguities, entity_notes,
                ambiguity_attributes, contested_hashes)
            return (kept, demoted, ambiguities, entity_notes,
                    ambiguity_attributes, contested_hashes)
        # Office ambiguity (v1.5.4 gate): "who is the
        # current president" names no country. Incumbent-
        # bound claims for different offices (President of
        # the United States, President of Ireland, ...) are
        # each true of their own office — leading with
        # whichever fetched first would be sourced-but-
        # wrong for the asker's country. Surface the
        # ambiguity with every bound incumbent named; when
        # the question does name the place, prefer that
        # office and demote the others to related material.
        if shape == "person" and office_tokens(shape_info):
            bound = [c for c in claims
                     if incumbent_bound(shape_info,
                                        c.get("text", ""))]
            by_subject: dict = {}
            for claim in bound:
                by_subject.setdefault(
                    claim.get("subject") or "", []).append(claim)
            if len(by_subject) >= 2:
                q_tokens = set(tokenize(question or ""))
                office_words = set()
                for office in office_tokens(shape_info):
                    office_words |= set(tokenize(office))
                matched = []
                for subject in by_subject:
                    distinguishing = (
                        set(tokenize(subject))
                        - office_words
                        - {"the", "of", "and"})
                    if distinguishing and \
                            distinguishing <= q_tokens:
                        matched.append(subject)
                if len(matched) == 1:
                    keep_subject = matched[0]
                    kept = []
                    for claim in claims:
                        if claim in bound and \
                                claim.get("subject") != keep_subject:
                            demoted.append((
                                claim,
                                "a different office than the "
                                f"one asked about "
                                f"({claim.get('subject')})"))
                        else:
                            kept.append(claim)
                    self.mind.ledger.append(
                        "catalog_entity_disambiguation", {
                            "question": question,
                            "action": "prefer_named_office",
                            "kept_subject": keep_subject,
                            "demoted_subjects": sorted(
                                s for s in by_subject
                                if s != keep_subject),
                            "triggered_by": triggered_by,
                        })
                    return (kept, demoted, ambiguities,
                            entity_notes, ambiguity_attributes,
                            contested_hashes)
                candidates = []
                for subject, supporters in by_subject.items():
                    persons = []
                    for claim in supporters:
                        for record in attribution_persons(
                                shape_info,
                                claim.get("text", ""),
                                claim.get("subject", ""),
                                claim.get("predicate", ""),
                                claim.get("value", "")):
                            if record["display"] not in persons:
                                persons.append(record["display"])
                    label = subject
                    if persons:
                        label = f"{subject}: {persons[0]}"
                    candidates.append({
                        "label": label,
                        "sources": sorted(
                            {c["source_name"]
                             for c in supporters}),
                        "catalog_ids": sorted(
                            {c["catalog_id"]
                             for c in supporters}),
                    })
                ambiguities.append({
                    "entity": " ".join(
                        sorted(office_tokens(shape_info))),
                    "attribute": shape_info.get("attribute")
                    or shape,
                    "kind": "office_unspecified",
                    "candidates": candidates,
                })
                ambiguity_attributes.add(
                    shape_info.get("attribute") or shape)
                self.mind.ledger.append("catalog_ambiguity", {
                    "question": question,
                    "entity": ambiguities[-1]["entity"],
                    "attribute": ambiguities[-1]["attribute"],
                    "kind": "office_unspecified",
                    "candidates": candidates,
                    "triggered_by": triggered_by,
                })
                return (claims, demoted, ambiguities,
                        entity_notes, ambiguity_attributes,
                        contested_hashes)
        # General path: same-name entities distinguished only
        # by a parenthetical qualifier ("Pride & Prejudice
        # (2005 film)" vs the unqualified book; "Mercury
        # (planet)" vs "Mercury (element)"). Subjects whose
        # head name is not the asked entity ("Capital
        # punishment in Japan") are ordinary claims, never
        # ambiguity candidates.
        if shape in ("person", "quantity", "place", "date",
                     "color", "formula"):
            role_words = {"invented", "discovered", "created",
                          "painted", "composed", "directed",
                          "founded", "formed", "wrote"}
            head_stop = role_words | {"and", "the", "of", "a", "an"}
            entity = {t for t in (shape_info.get("entity_tokens")
                                  or []) if t not in head_stop}

            def head_tokens(subject: str) -> frozenset:
                head = re.sub(r"\([^)]*\)", " ", subject or "")
                return frozenset(
                    t for t in tokenize(head)
                    if t not in head_stop
                    and not any(ch.isdigit() for ch in t))

            exact, variants = [], []
            for claim in claims:
                subject = claim.get("subject") or ""
                if not subject or head_tokens(subject) != entity:
                    continue
                if "(" in subject:
                    variants.append(claim)
                else:
                    exact.append(claim)
            if exact and variants:
                # The plain-name entity answers; qualified
                # namesakes (adaptations, other senses) are
                # related material, not the answer.
                variant_ids = {id(c) for c in variants}
                kept = [c for c in claims if id(c) not in variant_ids]
                for claim in variants:
                    demoted.append((
                        claim,
                        f"a different entity sharing this name "
                        f"({claim.get('subject')})"))
                self.mind.ledger.append(
                    "catalog_entity_disambiguation", {
                        "question": question,
                        "action": "prefer_exact_subject",
                        "demoted_subjects": sorted(
                            {c.get("subject") for c in variants}),
                        "triggered_by": triggered_by,
                    })
                return (kept, demoted, ambiguities, entity_notes,
                        ambiguity_attributes, contested_hashes)
            if not exact and len(variants) >= 2:
                by_subject: dict = {}
                for claim in variants:
                    by_subject.setdefault(
                        claim.get("subject"), []).append(claim)
                subjects = list(by_subject)
                conflict = False
                for i in range(len(subjects)):
                    for j in range(i + 1, len(subjects)):
                        values_a = [_shape_assignment(shape_info, c)
                                    for c in by_subject[subjects[i]]]
                        values_b = [_shape_assignment(shape_info, c)
                                    for c in by_subject[subjects[j]]]
                        if any(_values_disjoint(shape, va, vb)
                               for va in values_a for vb in values_b):
                            conflict = True
                if conflict:
                    candidates = []
                    for subject in subjects:
                        supporters = by_subject[subject]
                        candidates.append({
                            "label": subject,
                            "sources": sorted({c["source_name"]
                                               for c in supporters}),
                            "catalog_ids": sorted(
                                {c["catalog_id"]
                                 for c in supporters}),
                        })
                        contested_hashes |= {c["hash"]
                                             for c in supporters}
                    ambiguities.append({
                        "entity": " ".join(sorted(entity)),
                        "attribute": shape_info.get("attribute")
                        or shape,
                        "candidates": candidates,
                    })
                    ambiguity_attributes.add(
                        shape_info.get("attribute") or shape)
                    self.mind.ledger.append("catalog_ambiguity", {
                        "question": question,
                        "entity": ambiguities[-1]["entity"],
                        "attribute": ambiguities[-1]["attribute"],
                        "candidates": candidates,
                        "triggered_by": triggered_by,
                    })
        return (claims, demoted, ambiguities, entity_notes,
                ambiguity_attributes, contested_hashes)

    def _disambiguate_founding(self, shape_info, claims, question,
                               triggered_by, demoted, ambiguities,
                               entity_notes, ambiguity_attributes,
                               contested_hashes):
        per_claim = []
        for claim in claims:
            years = founding_years(claim.get("text", ""),
                                   claim.get("predicate", ""),
                                   claim.get("value", ""))
            per_claim.append((claim, years))
        distinct_years = set()
        for _claim, years in per_claim:
            distinct_years |= years
        if len(distinct_years) <= 1:
            return claims
        candidates: dict = {}   # year -> [claims]
        bridging = []
        yearless = []
        for claim, years in per_claim:
            if not years:
                yearless.append(claim)
            elif len(years) > 1:
                bridging.append(claim)  # mentions both eras
            else:
                candidates.setdefault(next(iter(years)), []).append(claim)

        def is_current(claim) -> bool:
            if lifespan_kind(claim.get("text", "")) == "open":
                return True
            if lifespan_kind(claim.get("text", "")) == "closed":
                return False
            predicate = str(claim.get("predicate") or "").lower()
            if any(k in predicate for k in
                   ("inception", "founded", "formed", "established")) \
                    and claim.get("value"):
                return True
            lowered = str(claim.get("text") or "").lower()
            return any(cue in lowered for cue in self._LEAGUE_CUES)

        def is_defunct(claim) -> bool:
            return lifespan_kind(claim.get("text", "")) == "closed"

        current_years = [y for y, cs in candidates.items()
                         if any(is_current(c) for c in cs)]
        defunct_years = [y for y, cs in candidates.items()
                         if all(is_defunct(c) for c in cs)]
        unknown_years = [y for y in candidates
                         if y not in current_years
                         and y not in defunct_years]
        kept = list(bridging) + list(yearless)
        if len(current_years) == 1 and defunct_years \
                and not unknown_years:
            preferred = current_years[0]
            kept.extend(candidates[preferred])
            labels = []
            for year in sorted(defunct_years):
                for claim in candidates[year]:
                    demoted.append((
                        claim,
                        f"a different, defunct entity sharing "
                        f"this name (formed {year})"))
                labels.append(str(year))
            entity_notes.append(
                "A different, defunct entity shares this name "
                f"(formed {', '.join(labels)}); the answer above "
                "is for the current one.")
            self.mind.ledger.append("catalog_entity_disambiguation", {
                "question": question, "action": "prefer_current",
                "preferred_year": preferred,
                "demoted_years": sorted(defunct_years),
                "triggered_by": triggered_by,
            })
            return kept
        # Genuine ambiguity: two or more candidate entities fit
        # and the question does not disambiguate.
        entity = " ".join(shape_info.get("entity_tokens") or [])
        candidate_rows = []
        for year in sorted(candidates):
            supporters = candidates[year]
            subject = next((c.get("subject") for c in supporters
                            if c.get("subject")), entity)
            span = ""
            for claim in supporters:
                m = re.search(r"\b\d{4}\s*[–—-]\s*(?:\d{4}|present)\b",
                              claim.get("text", ""), re.IGNORECASE)
                if m:
                    span = f", {m.group(0)}"
                    break
            candidate_rows.append({
                "label": f"{subject} (formed {year}{span})",
                "year": year,
                "sources": sorted({c["source_name"]
                                   for c in supporters}),
                "catalog_ids": sorted({c["catalog_id"]
                                       for c in supporters}),
            })
            contested_hashes |= {c["hash"] for c in supporters}
            kept.extend(supporters)
        ambiguities.append({
            "entity": entity, "attribute": "founding",
            "candidates": candidate_rows,
        })
        ambiguity_attributes.add("founding")
        self.mind.ledger.append("catalog_ambiguity", {
            "question": question, "entity": entity,
            "attribute": "founding", "candidates": candidate_rows,
            "triggered_by": triggered_by,
        })
        return kept

    def _compose(self, claims, promoted_hashes, question="",
                 shape_info=None, ambiguity_attributes=(),
                 contested_hashes=(), semantic_sims=None,
                 semantic_weight=0.0):
        groups: dict[tuple, list] = {}
        for claim in claims:
            key = (_normalize_subject(claim["subject"] or claim["text"][:40]),
                   claim["predicate"])
            groups.setdefault(key, []).append(claim)
        disagreements = []
        composed = []
        for (subject_norm, predicate), group in groups.items():
            values = {}
            for claim in group:
                values.setdefault(_normalize_value(claim["value"]), []).append(claim)
            # Near-duplicate phrasings of the same value are
            # agreement, not disagreement: cluster values whose
            # texts shingle-overlap >= 0.5 (the research
            # pipeline's near-duplicate threshold), or whose
            # token sets are subset-related ("2024" vs
            # "2024 Jan" is one date at two precisions).
            # Genuinely different values (Paris vs Lyon) stay
            # separate.
            clusters: list[list] = []
            for value_norm in sorted(values):
                rep = values[value_norm][0]
                placed = False
                for cluster in clusters:
                    other = cluster[0]["value"]
                    rep_tokens = set(tokenize(rep["value"]))
                    other_tokens = set(tokenize(other))
                    subset = bool(rep_tokens and other_tokens) and (
                        rep_tokens <= other_tokens
                        or other_tokens <= rep_tokens)
                    if subset or shingle_overlap(
                            tokenize(rep["value"]),
                            tokenize(other)) >= 0.5:
                        cluster.extend(values[value_norm])
                        placed = True
                        break
                if not placed:
                    clusters.append(list(values[value_norm]))
            domains = {registrable_domain(c["url"]) for c in group}
            # AI agreement never corroborates: corroboration at
            # answer level needs two independent NON-model domains.
            # Source-chain rule (v1.5.4): an encyclopedia
            # claim and the source it cites are one chain —
            # agreement between them is not corroboration.
            # Corroboration needs two independent
            # non-encyclopedia, non-model domains.
            non_model_domains = {
                registrable_domain(c["url"]) for c in group
                if c.get("tier") != "model"}
            independent_domains = {
                registrable_domain(c["url"]) for c in group
                if c.get("tier") != "model"
                and registrable_domain(c["url"])
                not in _ENCYCLOPEDIA_DOMAINS}
            corroborated = len(non_model_domains) >= 2 \
                and len(independent_domains) >= 2 \
                and len(clusters) == 1
            # Prose predicates (summary/statement/headline)
            # carry sentences as values: different sentences
            # about one subject are different wording, not a
            # structured disagreement. Prose conflicts are the
            # shape pass's job (attribute comparison), below.
            contested = len(clusters) > 1 and len(domains) >= 2 \
                and predicate not in _PROSE_PREDICATES
            if contested:
                sides = []
                for cluster in clusters:
                    rep = sorted(cluster, key=lambda c: (
                        TIER_RANK.get(c["tier"], 3),
                        c["catalog_id"]))[0]
                    sides.append({"value": rep["value"],
                                  "source_name": rep["source_name"],
                                  "catalog_id": rep["catalog_id"],
                                  "url": rep["url"],
                                  "tier": rep["tier"]})
                sides.sort(key=lambda s: (
                    TIER_RANK.get(s["tier"], 3), s["catalog_id"]))
                disagreements.append({
                    "subject": group[0]["subject"] or subject_norm,
                    "predicate": predicate, "sides": sides,
                    "catalog_ids": sorted({c["catalog_id"] for c in group}),
                    "kind": "structured",
                    "attribute": predicate,
                })
            for claim in group:
                frag = self.mind.memory.get(claim["hash"])
                if contested or claim["hash"] in contested_hashes \
                        or (frag is not None and frag.contested):
                    # A contested fragment (incl. a demoted canon,
                    # v1.1) never presents as corroborated.
                    status = "contested"
                elif corroborated or claim["hash"] in promoted_hashes \
                        or (frag is not None and frag.tier in
                            ("canon_eligible",) or (frag is not None and frag.canon)):
                    status = "corroborated"
                else:
                    status = "single_source"
                composed.append({
                    "text": claim["text"], "source": claim["catalog_id"],
                    "source_name": claim["source_name"],
                    "tier": claim["tier"], "corroboration": status,
                    "url": claim["url"], "hash": claim["hash"],
                    "subject": claim["subject"],
                    "predicate": claim["predicate"],
                    "value": claim["value"],
                    "_title_like": _title_like(claim),
                })
        # Shape-level disagreement surfacing (v1.2): competing
        # attributions and attribute-value conflicts the
        # structured grouping cannot see (prose claims with no
        # shared subject+predicate). Skipped when a structured
        # disagreement already covers the attribute, and when
        # entity disambiguation claimed the attribute as an
        # ambiguity instead.
        if shape_info is not None:
            attribute = shape_info.get("attribute") \
                or shape_info.get("shape")
            if attribute not in set(ambiguity_attributes) \
                    and not _structured_covers(disagreements, shape_info):
                disagreement, shape_contested = _shape_disagreement(
                    shape_info, claims, question)
                if disagreement is not None:
                    disagreements.append(disagreement)
                    for entry in composed:
                        if entry["hash"] in shape_contested:
                            entry["corroboration"] = "contested"
        composed = _order_claims(composed, question,
                                 shape_info=shape_info,
                                 semantic_sims=semantic_sims,
                                 semantic_weight=semantic_weight)
        for claim in composed:
            claim["title_like"] = bool(claim.pop("_title_like", False))
            if semantic_sims is not None:
                claim["semantic_similarity"] = round(
                    semantic_sims.get(claim["hash"], 0.0), 4)
        return composed, disagreements

    def _ledger_stats(self, route_records) -> None:
        stats = self.stats()
        touched = {r["catalog_id"] for r in route_records}
        for cid in sorted(touched):
            row = stats.get(cid, {"queries": 0, "claims": 0,
                                  "corroborations": 0, "contested": 0,
                                  "weight": 1.0})
            self.mind.ledger.append("catalog_stat", {
                "catalog_id": cid, "queries": row["queries"],
                "claims": row["claims"],
                "corroborations": row["corroborations"],
                "contested": row["contested"], "weight": row["weight"],
            })

    # -- status / management -----------------------------------------------------------------

    def last_lookup(self) -> dict | None:
        """Diagnostics for the most recent catalog consult,
        reconstructed from the ledger (v1.5.2): when it was
        attempted, which sources it routed to, how many
        fetches succeeded/failed, and the first error. Makes
        a field failure self-diagnosing instead of silent."""
        entries = self.mind.ledger.entries()
        query = None
        for entry in entries:
            if entry["event"] == "catalog_query":
                query = entry
        if query is None:
            return None
        routes: list = []
        fetches_ok = 0
        failures: list = []
        for entry in entries:
            if int(entry["seq"]) <= int(query["seq"]):
                continue
            data = entry["data"]
            if entry["event"] == "catalog_query":
                break
            if entry["event"] == "catalog_route":
                routes = [r.get("catalog_id")
                          for r in data.get("routes") or []]
            elif entry["event"] == "catalog_fetch" and data.get("ok"):
                fetches_ok += 1
            elif entry["event"] == "catalog_fetch_error":
                failures.append({
                    "catalog_id": data.get("catalog_id"),
                    "error_class": data.get("error_class"),
                    "error": data.get("error"),
                })
        return {
            "attempted_at": query["ts"],
            "question": query["data"].get("question"),
            "routes": routes,
            "fetches_ok": fetches_ok,
            "fetches_failed": len(failures),
            "first_error": (failures[0]["error"]
                            if failures else None),
            "errors": failures[:5],
        }

    def status(self) -> dict:
        stats = self.stats()
        entries = self.list_entries()
        return {
            "enabled": self.enabled,
            "last_lookup": self.last_lookup(),
            "top_k": int(self.config.get("top_k", 5)),
            "entries": len(entries),
            "enabled_entries": sum(1 for e in entries if e["enabled"]),
            "by_category": _count_by(entries, "category"),
            "by_publisher_type": _count_by(entries, "publisher_type"),
            "by_trust_tier": _count_by(entries, "tier"),
            "load_errors": list(self.catalog.load_errors),
            "proposals_pending": len(self.proposals()),
            "budgets": {
                "max_fetches_per_ask": int(self.config.get("max_fetches_per_ask", 6)),
                "max_fetches_per_day": int(self.research.config.get(
                    "max_fetches_per_day", 20)),
                "fetches_today": self._fetches_today(),
            },
            "source_stats": stats,
            "semantic": {
                "enabled": self.semantic["enabled"],
                "weight": self.semantic["weight"],
                "recall_threshold": self.semantic["recall_threshold"],
                "embedder_id": (self.embed_service.active_id
                                if self.embed_service is not None
                                else None),
            },
        }

    def list_entries(self) -> list:
        out = []
        for entry in self.catalog.active():
            out.append({
                "id": entry.id, "name": entry.name, "tier": entry.trust_tier,
                "enabled": entry.enabled, "origin": entry.origin,
                "publisher_type": entry.publisher_type,
                "category": entry.category, "host": entry.host,
                "entry_type": entry.entry_type,
                "key_configured": self._entry_configured(entry),
            })
        return out

    def add_entry(self, entry_dict: dict, test: bool = False,
                  triggered_by: int | None = None) -> dict:
        errors = validate_entry(entry_dict)
        if errors:
            return {"ok": False, "id": (entry_dict or {}).get("id"),
                    "errors": errors}
        entry = CatalogEntry.from_dict(entry_dict, origin="owner")
        os.makedirs(self.catalog.dir, exist_ok=True)
        path = os.path.join(self.catalog.dir, f"{entry.id}.json")
        with open(path, "w", encoding="utf-8") as fh:
            json.dump(entry.to_dict(), fh, indent=2, ensure_ascii=False)
        self.catalog._clear_override(entry.id)
        self.catalog.reload()
        self.mind.ledger.append("catalog_added", {
            "catalog_id": entry.id, "origin": "owner",
            "triggered_by": triggered_by,
        })
        result = {"ok": True, "id": entry.id, "errors": []}
        if test:
            result["test"] = self.test_entry(entry.id, triggered_by)
        return result

    def test_entry(self, entry_id: str,
                   triggered_by: int | None = None) -> dict:
        """One gated fetch to verify the endpoint answers. Extracts
        (counts claims) but ingests nothing — a test must not
        pollute memory."""
        entry = self.catalog.entries.get(entry_id)
        if entry is None:
            return {"ok": False, "reason": f"unknown catalog id {entry_id!r}"}
        if triggered_by is None:
            entry_event = self.mind.ledger.append("catalog_test", {
                "catalog_id": entry_id})
            triggered_by = int(entry_event["seq"])
        sample = "test"
        ask_state = {"fetches": 0}
        if entry.entry_type == "ai_service":
            text, denial = self._fetch_ai(
                entry, "Reply with one short sentence.",
                triggered_by, ask_state)
            if text is None:
                return {"ok": False, "reason": denial,
                        "claims_extracted": 0, "url": entry.url_template}
            extracted = extract_claims(
                entry, text, sample, entry.url_template)
            return {"ok": True, "reason": "endpoint answered",
                    "claims_extracted": len(extracted.claims),
                    "url": entry.url_template}
        api_key = self._api_key_for(entry)
        url = entry.build_url(sample, api_key=api_key)
        if url is None:
            return {"ok": False, "reason": "no test URL (missing key or "
                    "dependency fill)", "claims_extracted": 0}
        text, denial = self._fetch_once(
            entry, url, triggered_by, ask_state,
            headers=self._headers_for(entry))
        if text is None:
            return {"ok": False, "reason": denial, "claims_extracted": 0,
                    "url": url}
        extracted = extract_claims(entry, text, sample, url,
                                   publisher_map=self._publisher_map())
        return {"ok": True, "reason": "endpoint answered",
                "claims_extracted": len(extracted.claims), "url": url}

    def remove_entry(self, entry_id: str) -> dict:
        entry = self.catalog.entries.get(entry_id)
        if entry is None:
            return {"ok": False, "id": entry_id,
                    "errors": [f"unknown catalog id {entry_id!r}"]}
        if entry.origin == "owner":
            path = os.path.join(self.catalog.dir, f"{entry_id}.json")
            if os.path.exists(path):
                os.remove(path)
            self.catalog._clear_override(entry_id)
            effect = "owner entry deleted"
        else:
            self.catalog._write_override(entry_id, enabled=False, removed=True)
            effect = "seed entry disabled via override (restorable with enable)"
        self.catalog.reload()
        self.mind.ledger.append("catalog_removed", {
            "catalog_id": entry_id, "origin": entry.origin, "effect": effect,
        })
        return {"ok": True, "id": entry_id, "origin": entry.origin,
                "effect": effect}

    def set_enabled(self, entry_id: str, enabled: bool) -> dict:
        entry = self.catalog.entries.get(entry_id)
        if entry is None:
            return {"ok": False, "id": entry_id,
                    "errors": [f"unknown catalog id {entry_id!r}"]}
        self.catalog._write_override(entry_id, enabled=enabled, removed=False)
        self.catalog.reload()
        self.mind.ledger.append("catalog_enabled", {
            "catalog_id": entry_id, "enabled": bool(enabled),
            "origin": entry.origin,
        })
        return {"ok": True, "id": entry_id, "enabled": bool(enabled),
                "origin": entry.origin}

    # -- proposals ------------------------------------------------------------------------------

    def propose_entry(self, entry_dict: dict, reason: str = "") -> dict:
        errors = validate_entry(entry_dict)
        if errors:
            return {"ok": False, "errors": errors}
        entry = CatalogEntry.from_dict(entry_dict, origin="owner")
        self.mind.ledger.append("catalog_proposal", {
            "catalog_id": entry.id, "entry": entry.to_dict(),
            "reason": reason, "status": "proposed",
        })
        return {"ok": True, "id": entry.id, "status": "proposed"}

    def proposals(self) -> list:
        pending: dict[str, dict] = {}
        for entry in self.mind.ledger.entries():
            data = entry["data"]
            if entry["event"] == "catalog_proposal":
                pending[str(data.get("catalog_id"))] = {
                    "id": data.get("catalog_id"), "entry": data.get("entry"),
                    "reason": data.get("reason", ""), "seq": int(entry["seq"]),
                    "status": "proposed",
                }
            elif entry["event"] == "catalog_proposal_approved":
                pending.pop(str(data.get("catalog_id")), None)
        return [pending[k] for k in sorted(pending)]

    def approve_proposal(self, entry_id: str,
                         entry_dict: dict | None = None) -> dict:
        pending = {p["id"]: p for p in self.proposals()}
        proposal = pending.get(entry_id)
        if proposal is None and entry_dict is None:
            return {"ok": False, "id": entry_id,
                    "errors": [f"no pending proposal for {entry_id!r}"]}
        data = entry_dict or proposal["entry"]
        result = self.add_entry(data)
        if result["ok"]:
            self.mind.ledger.append("catalog_proposal_approved", {
                "catalog_id": entry_id,
            })
        return result

    def propose_encountered(self) -> list:
        """Propose stub entries for research-fetched domains that
        are not in the catalog. Stubs are incomplete by design —
        the owner completes and approves them (approval validates
        the full schema)."""
        known_hosts = {e.host for e in self.catalog.entries.values()}
        proposed = []
        existing = {p["id"] for p in self.proposals()}
        for entry in self.mind.ledger.entries():
            if entry["event"] != "research_fetch" or not entry["data"].get("ok"):
                continue
            url = str(entry["data"].get("url", ""))
            host = (urlparse(url).hostname or "").lower()
            if not host or host in known_hosts:
                continue
            slug = re.sub(r"[^a-z0-9]+", "_", host).strip("_")
            if slug in existing or slug in self.catalog.entries:
                continue
            stub = {
                "id": slug, "name": host, "homepage": f"https://{host}",
                "category": "reference", "domains": ["encountered"],
                "keywords": [host.split(".")[0]],
                "url_template": f"https://{host}/search?q={{query}}",
                "response_format": "text", "trust_tier": "community",
                "publisher_type": "independent",
                "terms_note": "Encountered during research; owner must "
                              "verify terms before approval.",
                "extraction": {"kind": "text", "max_sentences": 3},
                "rate_limit_s": 1.0, "enabled_default": True,
            }
            result = self.propose_entry(
                stub, reason=f"encountered via research fetch: {url}")
            if result["ok"]:
                proposed.append(slug)
                existing.add(slug)
        return proposed


def _count_by(rows: list, key: str) -> dict:
    counts: dict[str, int] = {}
    for row in rows:
        counts[row[key]] = counts.get(row[key], 0) + 1
    return dict(sorted(counts.items()))
