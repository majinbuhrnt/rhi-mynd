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
per-source rate limits, and research budgets are all enforced,
and every denial is ledgered. Extraction is deterministic:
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
from .shape import ATTRIBUTE_LABELS, classify as classify_shape
from .shape import gate_claims as shape_gate_claims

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
    "top_k": 3,
    "max_fetches_per_ask": 6,
    "max_claims_per_source": 5,
    "approved_proposals": [],
    # Question-shape gating (v1.1): claims must carry the
    # asked-for attribute (a person, a number, a temperature),
    # not merely share tokens with the question.
    "shape_gating": True,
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


class CatalogError(Exception):
    """Plain-language catalog failure (shown to the user as-is)."""


def catalog_config_from(store_config: dict | None) -> dict:
    merged = dict(DEFAULT_CATALOG_CONFIG)
    merged.update((store_config or {}).get("catalog") or {})
    return merged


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
        url = url.replace("{query}", quote_plus(question.strip()))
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
        text = ", ".join(f"{k} {coerce(value[k], cap)}"
                         for k in sorted(value)[:5])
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


def route_score(entry: CatalogEntry, question: str, weight: float) -> dict:
    q_tokens = set(tokenize(question))
    keyword_hits = []
    for keyword in entry.keywords:
        if set(tokenize(keyword)) <= q_tokens:
            keyword_hits.append(keyword)
    domain_hits = []
    for domain in entry.domains:
        if set(tokenize(domain)) & q_tokens:
            domain_hits.append(domain)
    base = 2.0 * len(keyword_hits) + 1.0 * len(domain_hits)
    if entry.general:
        base += 0.15
    score = 0.0
    if base > 0:
        score = base + TRUST_WEIGHTS.get(entry.trust_tier, 0.3)
        score = round(score * weight, 4)
    return {"catalog_id": entry.id, "score": score,
            "keyword_hits": keyword_hits, "domain_hits": domain_hits,
            "weight": round(weight, 4)}


def route(question: str, entries: list, weights: dict, top_k: int) -> list:
    scored = [route_score(e, question, weights.get(e.id, 1.0))
              for e in entries if e.enabled]
    scored = [s for s in scored if s["score"] > 0]
    scored.sort(key=lambda s: (-s["score"], s["catalog_id"]))
    return scored[:top_k]


_GENERIC_TOKENS = {
    "weather", "news", "latest", "today", "capital", "population",
    "country", "price", "version", "current", "what", "when",
    "stock", "won", "winner", "many", "much",
}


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
    numeric = {t for t in q_tokens if any(ch.isdigit() for ch in t)}
    specific_q = {t for t in q_tokens
                  if t not in _GENERIC_TOKENS and len(t) >= 3
                  and not any(ch.isdigit() for ch in t)}
    if numeric:
        if not (numeric & c_tokens):
            return False
        if specific_q and not (specific_q & c_tokens):
            return False
    if len(overlap) >= 2:
        return True
    specific = {t for t in overlap if t not in _GENERIC_TOKENS and len(t) >= 3}
    return bool(specific)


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
                 ai_fetcher=None):
        self.mind = mind
        self.world = world
        self.research = research
        self.home = home
        merged = dict(DEFAULT_CATALOG_CONFIG)
        merged.update(config or {})
        self.config = merged
        self.fetcher = fetcher
        # ai_fetcher(url, payload, headers, triggered_by)
        #   -> (ok, text, reason); tests inject it, production
        #   uses world.post_json through the same gate.
        self.ai_fetcher = ai_fetcher
        self._now = now_fn or time.time
        self.catalog = Catalog(home)
        for error in self.catalog.load_errors:
            self.mind.ledger.append("catalog_load_error", {"error": error})
        self._last_fetch: dict[str, float] = {}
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
            row["weight"] = round(min(1.5, max(
                0.5, 0.5 + (row["corroborations"] + 1) / (row["claims"] + 2))), 4)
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
            if entry["event"] in ("research_fetch", "catalog_fetch") \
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
        """Budget + rate-limit admission shared by GET fetches and
        ai_service POSTs. Returns a denial reason or None."""
        if ask_state["fetches"] >= int(self.config.get("max_fetches_per_ask", 6)):
            self._deny(entry, url, "budget_ask", triggered_by)
            return "budget_ask"
        day_limit = int(self.research.config.get("max_fetches_per_day", 20))
        if self._fetches_today() >= day_limit:
            self._deny(entry, url, "budget_day", triggered_by)
            return "budget_day"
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

    def _fetch_once(self, entry: CatalogEntry, url: str,
                    triggered_by: int | None, ask_state: dict,
                    headers: dict | None = None):
        """One gated fetch. Returns (text|None, denial_reason|None)."""
        ledger = self.mind.ledger
        denial = self._admit_fetch(entry, url, triggered_by, ask_state)
        if denial:
            return None, denial
        if self.fetcher is not None:
            allowed, reason = self.world.check_fetch(url, triggered_by)
            if not allowed:
                ledger.append("catalog_fetch", {
                    "catalog_id": entry.id, "url": url, "ok": False,
                    "reason": reason, "via": "injected_fetcher",
                })
                return None, "gate"
            ok, text, reason = self.fetcher(url, triggered_by)
            sha = hashlib.sha256(text.encode("utf-8")).hexdigest() if ok and text else None
            ledger.append("catalog_fetch", {
                "catalog_id": entry.id, "url": url, "ok": bool(ok),
                "reason": reason, "sha256": sha,
                "bytes": len(text.encode("utf-8")) if ok and text else 0,
                "via": "injected_fetcher",
                "header_names": sorted(headers or {}),
            })
            if not ok or text is None:
                return None, "fetch_failed"
            return text, None
        result = self.world.fetch_url(
            url, triggered_by, headers=headers,
            respect_robots=False if entry.robots == "api_terms" else None)
        ledger.append("catalog_fetch", {
            "catalog_id": entry.id, "url": url, "ok": result.ok,
            "reason": result.reason, "sha256": result.sha256,
            "bytes": result.nbytes, "via": "world",
        })
        if not result.ok or result.text is None:
            reason = result.reason or ""
            if "robots" in reason:
                return None, "robots"
            if "allowlist" in reason or "disabled" in reason:
                return None, "gate"
            return None, "fetch_failed"
        return result.text, None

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
            ok, text, reason = self.ai_fetcher(
                url, payload, headers, triggered_by)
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
        result = self.world.post_json(url, payload, triggered_by,
                                      headers=headers)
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
        url = entry.build_url(question, fills=fills, api_key=api_key)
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
        ingested = self._ingest_claims(claims, entry, url, goal_id)
        record["claims"] = len(ingested)
        return ingested, record, text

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

    def ask_catalog(self, question: str) -> dict:
        question = " ".join(str(question).split())
        if not question:
            raise CatalogError("ask_catalog requires a non-empty question")
        ledger = self.mind.ledger
        query_entry = ledger.append("catalog_query", {"question": question})
        triggered_by = int(query_entry["seq"])
        goal = self.research._create_goal(question, "catalog", triggered_by)
        goal_id = goal["id"]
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
                "disagreements": [],
                "shape_gate": {"shape": "none", "attribute": "",
                               "passed": 0, "failed": 0,
                               "enabled": False},
                "related_claims": [],
            }
        weights = self.weights()
        top_k = int(self.config.get("top_k", 3))
        routable = [e for e in self.catalog.active()
                    if self._entry_configured(e)]
        routes = route(question, routable, weights, top_k)
        ledger.append("catalog_route", {
            "question": question, "routes": routes,
            "triggered_by": triggered_by,
        })
        ask_state = {"fetches": 0}
        all_claims: list = []
        route_records = []
        for route_row in routes:
            entry = self.catalog.entries[route_row["catalog_id"]]
            claims, record = self._fetch_entry(
                entry, question, triggered_by, ask_state, goal_id)
            record["score"] = route_row["score"]
            route_records.append(record)
            all_claims.extend(claims)
        outcomes = self.research.evaluate_claims()
        promoted = {o["hash"] for o in outcomes if o.get("promoted")}
        seen_hashes = set()
        deduped = []
        for claim in all_claims:
            if claim["hash"] not in seen_hashes:
                seen_hashes.add(claim["hash"])
                deduped.append(claim)
        all_claims = deduped
        relevant = [c for c in all_claims
                    if claim_relevant(c["text"], question)]
        # Question-shape gate (v1.1): token overlap is not
        # answering. Claims must carry the asked-for attribute
        # bound to the asked-about entity; failures are demoted
        # to a labeled related set, and if nothing passes the
        # answer abstains with the goal left open.
        shape_info = classify_shape(question)
        shape_gate = {"shape": shape_info["shape"],
                      "attribute": shape_info["attribute"],
                      "passed": len(relevant), "failed": 0,
                      "enabled": bool(self.config.get(
                          "shape_gating", True))}
        related_claims = []
        if shape_gate["enabled"] and shape_info["shape"] != "none":
            passed, failed = shape_gate_claims(shape_info, relevant)
            shape_gate["passed"] = len(passed)
            shape_gate["failed"] = len(failed)
            related_claims = [{
                "text": c["text"], "source": c["catalog_id"],
                "source_name": c["source_name"], "tier": c["tier"],
                "url": c["url"], "hash": c["hash"],
                "answers_question": False,
            } for c in failed]
            relevant = passed
        ledger.append("catalog_shape_gate", {
            "question": question, "shape": shape_gate["shape"],
            "attribute": shape_gate["attribute"],
            "claims_passed": shape_gate["passed"],
            "claims_failed": shape_gate["failed"],
            "enabled": shape_gate["enabled"],
            "triggered_by": triggered_by,
        })
        answer_claims, disagreements = self._compose(
            relevant, promoted, question)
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
            for disagreement in disagreements[:1]:
                sides = "; ".join(
                    f"{s['value']} ({s['source_name']})"
                    for s in disagreement["sides"])
                parts.append(
                    f"Sources disagree on {disagreement['subject']} "
                    f"({disagreement['predicate']}): {sides}.")
            for claim in answer_claims[:3]:
                parts.append(f"{claim['text']} [Source: {claim['source_name']}]")
            answer = " ".join(parts)
            ledger.append("research_goal_done", {
                "goal_id": goal_id, "fetches_ok": ask_state["fetches"],
                "claims": [c["hash"] for c in answer_claims],
                "via": "catalog",
            })
        self._ledger_stats(route_records)
        return {
            "question": question, "answer": answer,
            "claims": answer_claims, "abstained": abstained,
            "routes": route_records, "goal_id": goal_id,
            "catalog_enabled": True,
            "disagreements": disagreements,
            "shape_gate": shape_gate,
            "related_claims": related_claims,
        }

    def _compose(self, claims, promoted_hashes, question=""):
        q_specific = {t for t in _content_tokens(question)
                      if t not in _GENERIC_TOKENS and len(t) >= 3}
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
            # pipeline's near-duplicate threshold). Genuinely
            # different values (Paris vs Lyon) stay separate.
            clusters: list[list] = []
            for value_norm in sorted(values):
                rep = values[value_norm][0]
                placed = False
                for cluster in clusters:
                    if shingle_overlap(tokenize(rep["value"]),
                                       tokenize(cluster[0]["value"])) >= 0.5:
                        cluster.extend(values[value_norm])
                        placed = True
                        break
                if not placed:
                    clusters.append(list(values[value_norm]))
            domains = {registrable_domain(c["url"]) for c in group}
            # AI agreement never corroborates: corroboration at
            # answer level needs two independent NON-model domains.
            non_model_domains = {
                registrable_domain(c["url"]) for c in group
                if c.get("tier") != "model"}
            corroborated = len(non_model_domains) >= 2 and len(clusters) == 1
            contested = len(clusters) > 1 and len(domains) >= 2
            if contested:
                sides = []
                for cluster in clusters:
                    rep = sorted(cluster, key=lambda c: c["catalog_id"])[0]
                    sides.append({"value": rep["value"],
                                  "source_name": rep["source_name"],
                                  "catalog_id": rep["catalog_id"],
                                  "url": rep["url"]})
                disagreements.append({
                    "subject": group[0]["subject"] or subject_norm,
                    "predicate": predicate, "sides": sides,
                    "catalog_ids": sorted({c["catalog_id"] for c in group}),
                })
            for claim in group:
                frag = self.mind.memory.get(claim["hash"])
                if contested or (frag is not None and frag.contested):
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
                    "_rank": (0 if status == "corroborated" else
                              1 if status == "single_source" else 2,
                              -len(q_specific & set(
                                  tokenize(claim["text"]))),
                              -TRUST_WEIGHTS.get(claim["tier"], 0.3),
                              claim["catalog_id"], claim["text"]),
                })
        composed.sort(key=lambda c: c["_rank"])
        for claim in composed:
            del claim["_rank"]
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

    def status(self) -> dict:
        stats = self.stats()
        entries = self.list_entries()
        return {
            "enabled": self.enabled,
            "top_k": int(self.config.get("top_k", 3)),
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
