# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
"""C8 — Embedding layer: hash toy by default, optional real embeddings.

Framework: RHI Mynd Working Framework v0.2, section 2 (C8). The chain's
embed toy (Batch 4 docs 21/25/26) is the most real ML in the archive:
hashed character n-grams into 64 dimensions with cosine similarity.
This module keeps that honest core, stdlib-only and deterministic:

- Features: word unigrams + character 3-grams of the normalized text.
- Each feature hashes (SHA-256) to a bucket in [0, 64) with a sign.
- Vectors are L2-normalized; similarity is cosine.

Item 5 adds an embedder protocol around that core:

- `HashEmbedder` (id ``hash-v1``) is the default and the fallback. The
  module-level `embed`/`similarity`/`nearest`/`farthest_pair` keep
  their exact pre-item-5 hash behavior, so the deterministic core
  (ACT-R spreading, break-loop novelty) is byte-identical with the
  default config.
- `OllamaEmbedder` (id ``ollama:<model>``) POSTs to a local Ollama
  ``/api/embeddings`` endpoint. It is config-gated like the S4 HTTP
  crossing: off unless selected, host allowlist (loopback by
  default), https required for non-loopback hosts, timeout-bounded.
- `EmbeddingService` owns the same-embedder rule: vectors are only
  compared when their embedder ids match. A fragment without a
  matching-embedder stored vector falls back to hash comparison. Any
  Ollama failure falls back to hash and is ledgered as
  ``embed_fallback`` — once per session per reason class, so a down
  Ollama cannot spam the ledger. Successful vector storage is
  ledgered as ``embedding_attached`` (hash + embedder id + dimension;
  never the vector itself).

Stored vectors live on fragments (`Fragment.embedding` /
`Fragment.embedder_id`). Hash vectors are never stored — they are
cheap to recompute live, and omitting them keeps default-config
savepoints byte-identical.

Honest scope: the hash embedder is a toy and says so. Ollama
embeddings are real model embeddings, but their quality is the
model's, not validated here (PRE-TRIAL: no live Ollama was available
in the build environment; the HTTP path is covered by mocked-urllib
tests only).
"""

from __future__ import annotations

import hashlib
import json
import math
import urllib.error
import urllib.request
from typing import Protocol
from urllib.parse import urlparse

from .memory import normalize, tokenize

DIM = 64
HASH_EMBEDDER_ID = "hash-v1"
DEFAULT_OLLAMA_BASE_URL = "http://localhost:11434"
DEFAULT_OLLAMA_EMBED_MODEL = "nomic-embed-text"
DEFAULT_ALLOWED_HOSTS = ("localhost", "127.0.0.1")
_LOOPBACK_HOSTS = {"localhost", "127.0.0.1", "::1"}


class EmbedError(Exception):
    """Embedding failure with a stable reason class.

    `reason_class` is one of: gate_denied, unreachable, http_error,
    timeout, bad_response. The message is for humans; ledgers record
    the class only.
    """

    def __init__(self, reason_class: str, message: str):
        super().__init__(message)
        self.reason_class = reason_class


# -- organ result envelope + actor attribution (Rome mechanisms) ------
#
# Code Read 04 (Rome, MIT; reimplemented in stdlib, not copied):
# every organ call returns a single-status envelope — exactly one
# of ok / domain_error / pending_approval / pending_interaction.
# Infrastructure failure (unreachable, timeout, HTTP error) throws
# OrganUnavailable instead of returning ok-with-failure-payload, so
# a caller can never mistake a dead organ for a result. Domain
# errors (gate denial, unusable response, forged actor) come back
# as envelopes because they are decisions, not outages.
#
# Ambient actor attribution: every ledgered organ execution carries
# its accountable origin (owner / host / loop / routine), resolved
# from primary session material only. A forwarded actor chain
# (comma/space-joined claims, the header-forgery shape) is refused:
# attribution is inherited from the session, never asserted by the
# caller of a nested or detached call.

ACTORS = ("owner", "host", "loop", "routine")
ENVELOPE_STATUSES = ("ok", "domain_error", "pending_approval",
                     "pending_interaction")
_INFRA_REASONS = frozenset({"unreachable", "timeout", "http_error"})


class OrganUnavailable(EmbedError):
    """Infrastructure failure at an organ boundary. Thrown, never
    enveloped: the organ did not answer, so there is no result."""


def validate_actor(actor) -> str:
    """Resolve an actor claim to an accountable origin or raise
    EmbedError('actor_forgery'). Only the four primary origins are
    valid; chains, blanks, and unknown names are refused."""
    if not isinstance(actor, str) or actor not in ACTORS:
        raise EmbedError(
            "actor_forgery",
            f"actor claim refused: {actor!r} is not a primary origin "
            f"(one of {', '.join(ACTORS)}); forwarded chains are "
            "never honored")
    return actor


class OrganEnvelope:
    """Single-status organ result. Invariant: status is exactly
    one of ENVELOPE_STATUSES; ok carries a value and no reason;
    every other status carries a reason_class and no value."""

    __slots__ = ("status", "value", "reason_class", "actor",
                 "organ_id")

    def __init__(self, status: str, value=None,
                 reason_class: str | None = None,
                 actor: str = "host", organ_id: str = ""):
        if status not in ENVELOPE_STATUSES:
            raise ValueError(f"unknown envelope status: {status!r}")
        if status == "ok" and reason_class is not None:
            raise ValueError("ok envelope cannot carry a reason")
        if status != "ok" and not reason_class:
            raise ValueError(f"{status} envelope requires a reason")
        if status != "ok" and value is not None:
            raise ValueError(f"{status} envelope cannot carry a value")
        self.status = status
        self.value = value
        self.reason_class = reason_class
        self.actor = validate_actor(actor)
        self.organ_id = organ_id

    @property
    def ok(self) -> bool:
        return self.status == "ok"

    def ledger_dict(self) -> dict:
        """Ledger-safe summary: status + attribution, never payload."""
        return {"status": self.status,
                "reason_class": self.reason_class,
                "actor": self.actor,
                "organ_id": self.organ_id}


def model_host_allowed(url: str, allowed_hosts) -> tuple[bool, str]:
    """Gate for model-service URLs (shared by embed + language organs).

    Mirrors the S4 fetch rule: https is required, except plain http
    to a loopback host (the local-Ollama case). The host must be on
    the allowlist either way. Returns (allowed, plain-language reason).
    """
    parsed = urlparse(url or "")
    host = (parsed.hostname or "").lower()
    allowed = {str(h).lower() for h in (allowed_hosts or [])}
    if parsed.scheme == "https":
        pass
    elif parsed.scheme == "http" and host in _LOOPBACK_HOSTS:
        pass
    elif parsed.scheme == "http":
        return False, "plain http is only allowed to a loopback host (https required otherwise)"
    else:
        return False, f"scheme not allowed: {parsed.scheme or '(none)'}"
    if host not in allowed:
        return False, f"host not allowlisted: {host or '(none)'}"
    return True, "allowlisted host"


REDIRECT_DENIED_PREFIX = "redirect denied by gate"


class _ModelRedirectHandler(urllib.request.HTTPRedirectHandler):
    """Re-gate every redirect hop (mirrors world._GatedRedirectHandler).

    Gating only the initial organ URL is not enough: plain
    urlopen follows redirects ungated, so an allowlisted (or
    compromised / DNS-rebound) endpoint could 302 the request —
    prompt text and, for openai-compatible, the Authorization
    header — to any host. Each hop must pass model_host_allowed
    against the same allowlist; a denied hop raises HTTPError
    with REDIRECT_DENIED_PREFIX so callers map it to gate_denied.
    Cross-host hops also drop the Authorization header."""

    def __init__(self, allowed_hosts):
        super().__init__()
        self._allowed_hosts = list(allowed_hosts or [])

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        allowed, reason = model_host_allowed(newurl,
                                             self._allowed_hosts)
        if not allowed:
            try:
                fp.close()
            except Exception:
                pass
            raise urllib.error.HTTPError(
                newurl, code,
                f"{REDIRECT_DENIED_PREFIX}: {reason}", headers, None)
        new_req = super().redirect_request(req, fp, code, msg,
                                           headers, newurl)
        if new_req is not None and (
                (urlparse(newurl).hostname or "").lower()
                != (urlparse(req.full_url).hostname or "").lower()):
            new_req.remove_header("Authorization")
        return new_req


def gated_urlopen(request, timeout=None, allowed_hosts=None):
    """urlopen for organ calls: redirects re-gated per hop.

    `allowed_hosts=None` refuses every redirect (the detect probe:
    the owner named one endpoint, a redirect elsewhere is never
    followed). Returns the response like urllib.request.urlopen."""
    opener = urllib.request.build_opener(
        _ModelRedirectHandler(allowed_hosts))
    return opener.open(request, timeout=timeout)


def is_redirect_denied(exc) -> bool:
    return str(getattr(exc, "msg", "") or "").startswith(
        REDIRECT_DENIED_PREFIX)


def _features(text: str) -> list[str]:
    norm = normalize(text)
    feats = [f"w:{tok}" for tok in tokenize(text)]
    padded = f"  {norm}  "
    feats.extend(f"c:{padded[i:i + 3]}" for i in range(len(padded) - 2))
    return feats


def _l2_normalize(vec: list[float]) -> list[float]:
    norm = math.sqrt(sum(v * v for v in vec))
    if norm == 0.0:
        return list(vec)
    return [v / norm for v in vec]


class Embedder(Protocol):
    """Anything that turns text into a normalized vector, with an id."""

    @property
    def id(self) -> str: ...

    def embed(self, text: str) -> list[float]: ...


class HashEmbedder:
    """The C8 hash toy: deterministic, offline, the default + fallback."""

    def __init__(self, dim: int = DIM):
        self.dim = dim

    @property
    def id(self) -> str:
        return HASH_EMBEDDER_ID if self.dim == DIM else f"{HASH_EMBEDDER_ID}:{self.dim}"

    def embed(self, text: str) -> list[float]:
        vec = [0.0] * self.dim
        for feat in _features(text):
            digest = hashlib.sha256(feat.encode("utf-8")).digest()
            bucket = int.from_bytes(digest[:4], "big") % self.dim
            sign = 1.0 if digest[4] % 2 == 0 else -1.0
            vec[bucket] += sign
        return _l2_normalize(vec)

    def embed_batch(self, texts: list[str]) -> list[list[float]]:
        return [self.embed(t) for t in texts]


_HASH = HashEmbedder()


class OllamaEmbedder:
    """Real embeddings from a local Ollama server (config-gated).

    POST {base_url}/api/embeddings {"model": ..., "prompt": text}.
    The returned vector is L2-normalized here so `cosine` (a dot
    product) stays valid. Raises EmbedError on any failure; callers
    that must not break (EmbeddingService) fall back to hash.
    """

    def __init__(self, model: str, base_url: str = DEFAULT_OLLAMA_BASE_URL,
                 allowed_hosts=None, timeout_s: float = 30.0,
                 revision: str = ""):
        self.model = model
        self.revision = str(revision or "")
        self.base_url = (base_url or DEFAULT_OLLAMA_BASE_URL).rstrip("/")
        self.allowed_hosts = list(allowed_hosts) if allowed_hosts is not None \
            else list(DEFAULT_ALLOWED_HOSTS)
        self.timeout_s = float(timeout_s)

    @property
    def id(self) -> str:
        # Embedder ids carry model revision when known (spec
        # section 3): vectors from different revisions of the same
        # model name are not comparable, and the same-embedder rule
        # must be able to tell them apart.
        base = f"ollama:{self.model}"
        return f"{base}@{self.revision}" if self.revision else base

    def _post(self, path: str, payload: dict) -> dict:
        allowed, reason = model_host_allowed(self.base_url,
                                             self.allowed_hosts)
        if not allowed:
            raise EmbedError("gate_denied",
                             f"ollama embeddings denied: {reason}")
        request = urllib.request.Request(
            f"{self.base_url}{path}",
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json"}, method="POST")
        try:
            with gated_urlopen(request, timeout=self.timeout_s,
                               allowed_hosts=self.allowed_hosts) as resp:
                body = resp.read()
        except urllib.error.HTTPError as exc:
            if is_redirect_denied(exc):
                raise EmbedError(
                    "gate_denied",
                    f"ollama embeddings denied: {exc.msg}") from exc
            raise EmbedError("http_error",
                             f"ollama embeddings HTTP {exc.code}") from exc
        except (TimeoutError, urllib.error.URLError) as exc:
            reason_obj = getattr(exc, "reason", exc)
            if isinstance(reason_obj, TimeoutError) or \
                    isinstance(exc, TimeoutError):
                raise EmbedError("timeout",
                                 "ollama embeddings timed out") from exc
            raise EmbedError(
                "unreachable",
                f"ollama embeddings unreachable: {reason_obj}") from exc
        except OSError as exc:
            raise EmbedError(
                "unreachable",
                f"ollama embeddings unreachable: {exc}") from exc
        try:
            return json.loads(body.decode("utf-8"))
        except (ValueError, UnicodeDecodeError) as exc:
            raise EmbedError(
                "bad_response",
                "ollama embeddings returned unparseable JSON") from exc

    def embed(self, text: str) -> list[float]:
        data = self._post("/api/embeddings",
                          {"model": self.model, "prompt": text})
        try:
            vec = [float(v) for v in data["embedding"]]
        except (KeyError, TypeError, ValueError) as exc:
            raise EmbedError(
                "bad_response",
                "ollama embeddings returned no usable vector") from exc
        if not vec:
            raise EmbedError("bad_response",
                             "ollama embeddings returned an empty vector")
        return _l2_normalize(vec)

    def embed_batch(self, texts: list[str]) -> list[list[float]]:
        """Batch encode via Ollama /api/embed (input list). Servers
        too old for /api/embed answer 404; that surfaces as
        http_error and the service falls back per-text."""
        if not texts:
            return []
        data = self._post("/api/embed",
                          {"model": self.model, "input": list(texts)})
        try:
            vecs = [[float(v) for v in vec]
                    for vec in data["embeddings"]]
        except (KeyError, TypeError, ValueError) as exc:
            raise EmbedError(
                "bad_response",
                "ollama batch embeddings returned no usable vectors"
            ) from exc
        if len(vecs) != len(texts) or any(not v for v in vecs):
            raise EmbedError(
                "bad_response",
                "ollama batch embeddings count mismatch")
        return [_l2_normalize(v) for v in vecs]


class EmbeddingService:
    """Same-embedder similarity + storage over one active embedder.

    - `embed_text` never raises for embedder failures: Ollama errors
      fall back to hash (ledgered once per session per reason class).
    - `similarity`/`rank` compare a query vector only against stored
      fragment vectors from the same embedder; fragments without a
      matching vector fall back to hash comparison.
    - `attach` stores a real (non-hash) vector on a fragment and
      ledgers it. Hash vectors are not stored (recomputed live).
    """

    def __init__(self, embedder: Embedder, ledger_getter=None,
                 actor: str = "host", cache_cap: int = 8192):
        self.embedder = embedder
        self._hash = HashEmbedder()
        self._ledger_getter = ledger_getter
        self._fallback_seen: set[str] = set()
        # Ambient actor: resolved once from primary session
        # material at construction; nested/detached calls inherit
        # it and cannot assert a different origin.
        self.actor = validate_actor(actor)
        # Vector cache keyed (embedder_id, content_hash) — spec
        # section 3. Bounded; oldest entries evict first.
        self._cache: dict[tuple[str, str], list[float]] = {}
        self._cache_cap = max(0, int(cache_cap))
        self.cache_hits = 0
        self.cache_misses = 0

    @property
    def active_id(self) -> str:
        return self.embedder.id

    @property
    def is_hash(self) -> bool:
        return isinstance(self.embedder, HashEmbedder)

    def _ledger(self):
        if self._ledger_getter is None:
            return None
        try:
            return self._ledger_getter()
        except Exception:
            return None

    def _note_fallback(self, reason_class: str) -> None:
        if reason_class in self._fallback_seen:
            return
        self._fallback_seen.add(reason_class)
        ledger = self._ledger()
        if ledger is not None:
            ledger.append("embed_fallback", {
                "embedder_id": self.active_id,
                "reason_class": reason_class,
                "fallback": HASH_EMBEDDER_ID,
                "actor": self.actor,
            })

    def _cache_key(self, text: str) -> tuple[str, str]:
        digest = hashlib.sha256(text.encode("utf-8")).hexdigest()
        return (self.active_id, digest)

    def _cache_put(self, text: str, vec: list[float]) -> None:
        if self._cache_cap <= 0:
            return
        key = self._cache_key(text)
        if key not in self._cache and \
                len(self._cache) >= self._cache_cap:
            self._cache.pop(next(iter(self._cache)), None)
        self._cache[key] = list(vec)

    def embed_text(self, text: str) -> tuple[list[float], str]:
        """(vector, embedder_id_used); falls back to hash on failure.
        Query text is encoded once per ask and then served from the
        (embedder_id, content_hash) cache."""
        if self.is_hash:
            return self._hash.embed(text), HASH_EMBEDDER_ID
        key = self._cache_key(text)
        cached = self._cache.get(key)
        if cached is not None:
            self.cache_hits += 1
            return list(cached), self.active_id
        self.cache_misses += 1
        try:
            vec = self.embedder.embed(text)
        except EmbedError as exc:
            self._note_fallback(exc.reason_class)
        except Exception:
            # Embedding is an enhancement; it must never break the core.
            self._note_fallback("error")
        else:
            self._cache_put(text, vec)
            return vec, self.active_id
        return self._hash.embed(text), HASH_EMBEDDER_ID

    def embed_batch(self, texts: list[str]
                    ) -> tuple[list[list[float]], str]:
        """Batch encode with cache. Returns (vectors, id_used);
        on organ failure every vector falls back to hash and the
        id says so — a batch never mixes embedders silently."""
        if self.is_hash:
            return [self._hash.embed(t) for t in texts], HASH_EMBEDDER_ID
        out: list[list[float] | None] = [None] * len(texts)
        missing: list[int] = []
        for i, text in enumerate(texts):
            cached = self._cache.get(self._cache_key(text))
            if cached is not None:
                self.cache_hits += 1
                out[i] = list(cached)
            else:
                missing.append(i)
        if missing:
            self.cache_misses += len(missing)
            batch_fn = getattr(self.embedder, "embed_batch", None)
            try:
                if batch_fn is not None:
                    vecs = batch_fn([texts[i] for i in missing])
                else:
                    vecs = [self.embedder.embed(texts[i])
                            for i in missing]
            except EmbedError as exc:
                self._note_fallback(exc.reason_class)
                return ([self._hash.embed(t) for t in texts],
                        HASH_EMBEDDER_ID)
            except Exception:
                self._note_fallback("error")
                return ([self._hash.embed(t) for t in texts],
                        HASH_EMBEDDER_ID)
            for i, vec in zip(missing, vecs):
                self._cache_put(texts[i], vec)
                out[i] = list(vec)
        return [v for v in out if v is not None], self.active_id

    def attach(self, fragment) -> bool:
        """Store the active embedder's vector on `fragment`.

        Returns True when a vector was stored. Hash mode stores
        nothing (returns False). A fallback during attach stores
        nothing either — the fragment keeps no vector and retrieval
        hash-compares it, which is the honest state.
        """
        if self.is_hash:
            return False
        vec, used_id = self.embed_text(fragment.text)
        if used_id != self.active_id:
            return False
        fragment.set_embedding(vec, used_id)
        ledger = self._ledger()
        if ledger is not None:
            ledger.append("embedding_attached", {
                "hash": fragment.hash,
                "embedder_id": used_id,
                "dim": len(vec),
                "actor": self.actor,
            })
        return True

    def attach_batch(self, fragments) -> int:
        """Backfill stored vectors for fragments missing a
        same-embedder vector, one batch encode. Returns how many
        were attached. Hash mode attaches nothing; organ failure
        attaches nothing (fallback ledgered once per reason)."""
        if self.is_hash:
            return 0
        missing = [f for f in fragments
                   if getattr(f, "embedding", None) is None
                   or getattr(f, "embedder_id", None) != self.active_id]
        if not missing:
            return 0
        vecs, used_id = self.embed_batch([f.text for f in missing])
        if used_id != self.active_id:
            return 0
        ledger = self._ledger()
        for frag, vec in zip(missing, vecs):
            frag.set_embedding(vec, used_id)
            if ledger is not None:
                ledger.append("embedding_attached", {
                    "hash": frag.hash,
                    "embedder_id": used_id,
                    "dim": len(vec),
                    "actor": self.actor,
                })
        return len(missing)

    def dense_scores(self, query_text: str, fragments,
                     backfill_cap: int = 512) -> OrganEnvelope:
        """Dense channel scores for one ask, as a Rome envelope.

        ok value: {fragment_hash: cosine} for fragments carrying a
        same-embedder vector (missing vectors backfilled in one
        batch, capped per ask). Hash mode is a domain_error
        (no_organ): the hash toy never impersonates a dense organ.
        Infrastructure failure throws OrganUnavailable after
        ledgering the fallback — the caller decides the degraded
        path, and the trace records it."""
        if self.is_hash:
            return OrganEnvelope(
                "domain_error", reason_class="no_organ",
                actor=self.actor, organ_id=self.active_id)
        frags = list(fragments)
        missing = [f for f in frags
                   if getattr(f, "embedding", None) is None
                   or getattr(f, "embedder_id", None) != self.active_id]
        if missing:
            self.attach_batch(missing[:max(0, int(backfill_cap))])
        qvec, qid = self.embed_text(query_text)
        if qid != self.active_id:
            # embed_text already ledgered embed_fallback once per
            # reason class; surface the outage as a throw so the
            # retrieval layer records dense fallback in its trace
            # instead of silently ranking without the channel.
            raise OrganUnavailable(
                "unreachable",
                f"dense organ {self.active_id} unavailable; "
                "query fell back to hash")
        scores: dict[str, float] = {}
        for frag in frags:
            vec = getattr(frag, "embedding", None)
            if vec is not None and \
                    getattr(frag, "embedder_id", None) == qid and \
                    len(vec) == len(qvec):
                scores[frag.hash] = cosine(qvec, list(vec))
        return OrganEnvelope("ok", value=scores, actor=self.actor,
                             organ_id=self.active_id)

    def _score(self, query_text: str, qvec: list[float], qid: str, fragment) -> float:
        frag_vec = getattr(fragment, "embedding", None)
        frag_id = getattr(fragment, "embedder_id", HASH_EMBEDDER_ID)
        if frag_vec is not None and frag_id == qid and len(frag_vec) == len(qvec):
            return cosine(qvec, list(frag_vec))
        if qid == HASH_EMBEDDER_ID:
            return cosine(qvec, self._hash.embed(fragment.text))
        # Query embedded by a real model, fragment has no matching
        # vector: fall back to hash comparison (same-embedder rule).
        return cosine(self._hash.embed(query_text), self._hash.embed(fragment.text))

    def similarity(self, query_text: str, fragment) -> float:
        """Query-vs-fragment similarity under the same-embedder rule."""
        qvec, qid = self.embed_text(query_text)
        return self._score(query_text, qvec, qid, fragment)

    def rank(self, query_text: str, fragments, k: int | None = None):
        """Rank fragments by similarity to the query, best first.

        Ties break by fragment hash, so ranking is deterministic.
        Returns [(fragment, score), ...].
        """
        qvec, qid = self.embed_text(query_text)
        scored = [(f, self._score(query_text, qvec, qid, f)) for f in fragments]
        scored.sort(key=lambda pair: (-pair[1], pair[0].hash))
        return scored[:k] if k is not None else scored

    def similarity_texts(self, text_a: str, text_b: str) -> float:
        """Text-vs-text similarity; pair-consistent fallback to hash."""
        vec_a, id_a = self.embed_text(text_a)
        vec_b, id_b = self.embed_text(text_b)
        if id_a == id_b and len(vec_a) == len(vec_b):
            return cosine(vec_a, vec_b)
        return cosine(self._hash.embed(text_a), self._hash.embed(text_b))


# -- semantic relevance layer (v1.3) -----------------------------------------
#
# Embeddings as an additive relevance signal: catalog claim
# ordering/recall and answering-rank candidate scoring may
# blend a bounded semantic term when the owner enables it.
# The shape gate stays a hard gate; lexical relevance stays
# the floor. With the layer off (default), every ranking is
# byte-identical to the pre-v1.3 behavior. The weight is
# clamped so semantics can reorder near-equals and recall
# paraphrased candidates, never outvote corroboration or
# the shape gate. HashEmbedder similarities are
# deterministic; an owner-local model embedder (Ollama) is
# deterministic only for a fixed model version — vectors
# from different model versions are not comparable, and the
# same-embedder rule above keeps comparisons honest.

DEFAULT_SEMANTIC_WEIGHT = 0.15
MAX_SEMANTIC_WEIGHT = 0.5
DEFAULT_SEMANTIC_RECALL_THRESHOLD = 0.35


def semantic_config_from(config: dict | None) -> dict:
    """Owner semantic-layer config from a store config dict.

    Keys: semantic_relevance (bool, default False),
    semantic_weight (bounded [0, 0.5], default 0.15),
    semantic_recall_threshold (default 0.35)."""
    cfg = config or {}
    try:
        weight = float(cfg.get("semantic_weight",
                               DEFAULT_SEMANTIC_WEIGHT))
    except (TypeError, ValueError):
        weight = DEFAULT_SEMANTIC_WEIGHT
    weight = max(0.0, min(MAX_SEMANTIC_WEIGHT, weight))
    try:
        threshold = float(cfg.get("semantic_recall_threshold",
                                  DEFAULT_SEMANTIC_RECALL_THRESHOLD))
    except (TypeError, ValueError):
        threshold = DEFAULT_SEMANTIC_RECALL_THRESHOLD
    return {
        "enabled": bool(cfg.get("semantic_relevance", False)),
        "weight": weight,
        "recall_threshold": threshold,
    }


# -- module-level API (pre-item-5 behavior preserved) -------------------------

def embed(text: str, dim: int = DIM) -> list[float]:
    """Hash embedding (the C8 core). Unchanged by item 5."""
    if dim == DIM:
        return _HASH.embed(text)
    return HashEmbedder(dim).embed(text)


def cosine(a: list[float], b: list[float]) -> float:
    if len(a) != len(b):
        raise ValueError("vector dimension mismatch")
    return sum(x * y for x, y in zip(a, b))


def _as_service(embedder) -> EmbeddingService:
    if isinstance(embedder, EmbeddingService):
        return embedder
    return EmbeddingService(embedder)


def similarity(text_a: str, text_b: str, embedder=None) -> float:
    """Cosine similarity. Default: hash (unchanged). With an embedder
    or EmbeddingService: same-embedder pair, hash fallback."""
    if embedder is None:
        return cosine(embed(text_a), embed(text_b))
    return _as_service(embedder).similarity_texts(text_a, text_b)


def nearest(text: str, candidates: list[str], k: int = 3, embedder=None) -> list[tuple[str, float]]:
    """Rank candidate texts by cosine similarity to text, best first."""
    if embedder is None:
        query = embed(text)
        scored = [(cand, cosine(query, embed(cand))) for cand in candidates]
    else:
        service = _as_service(embedder)
        scored = [(cand, service.similarity_texts(text, cand)) for cand in candidates]
    scored.sort(key=lambda pair: (-pair[1], pair[0]))
    return scored[:k]


def farthest_pair(texts: list[str], embedder=None) -> tuple[str, str] | None:
    """The two texts with lowest mutual similarity (break-loop novelty).

    With a real embedder, vectors are pair-consistent: any embedder
    failure falls back to hashing the whole set.
    """
    if len(texts) < 2:
        return None
    if embedder is None:
        vecs = [(t, embed(t)) for t in texts]
    else:
        service = _as_service(embedder)
        embedded = [service.embed_text(t) for t in texts]
        ids = {used_id for _, used_id in embedded}
        if len(ids) == 1:
            vecs = [(t, vec) for t, (vec, _) in zip(texts, embedded)]
        else:
            vecs = [(t, embed(t)) for t in texts]
    best: tuple[str, str] | None = None
    best_sim = float("inf")
    for i in range(len(vecs)):
        for j in range(i + 1, len(vecs)):
            sim = cosine(vecs[i][1], vecs[j][1])
            if sim < best_sim:
                best_sim = sim
                best = (vecs[i][0], vecs[j][0])
    return best


# -- config -------------------------------------------------------------------

EMBED_DEFAULTS = {
    "embedder": "hash",
    "embed_model": "",
    "embed_model_revision": "",
    "embed_base_url": DEFAULT_OLLAMA_BASE_URL,
    "embed_allowed_hosts": list(DEFAULT_ALLOWED_HOSTS),
    "embed_timeout_s": 30.0,
}


def embedder_config_from(store_cfg: dict | None) -> dict:
    """Effective embedder config from a store config dict.

    Top-level keys (following the store's pass-through merge):
    ``embedder`` ("hash" | "ollama"), ``embed_model``,
    ``embed_base_url``, ``embed_allowed_hosts``, ``embed_timeout_s``.
    """
    cfg = dict(EMBED_DEFAULTS)
    if store_cfg:
        for key in EMBED_DEFAULTS:
            if store_cfg.get(key) is not None:
                cfg[key] = store_cfg[key]
    cfg["embedder"] = str(cfg["embedder"]).lower()
    cfg["embed_allowed_hosts"] = list(cfg["embed_allowed_hosts"] or [])
    return cfg


def make_embedding_service(store_cfg: dict | None, ledger_getter=None) -> EmbeddingService:
    """Build the session's embedding service from store config."""
    cfg = embedder_config_from(store_cfg)
    if cfg["embedder"] == "ollama":
        embedder: Embedder = OllamaEmbedder(
            model=str(cfg["embed_model"]) or DEFAULT_OLLAMA_EMBED_MODEL,
            base_url=str(cfg["embed_base_url"]),
            allowed_hosts=cfg["embed_allowed_hosts"],
            timeout_s=float(cfg["embed_timeout_s"]),
            revision=str(cfg.get("embed_model_revision") or ""),
        )
    else:
        embedder = HashEmbedder()
    return EmbeddingService(embedder, ledger_getter=ledger_getter)


def embedder_status(store_cfg: dict | None) -> dict:
    """Config/status summary for display. No network, no secrets."""
    cfg = embedder_config_from(store_cfg)
    if cfg["embedder"] == "ollama":
        model = str(cfg["embed_model"]) or DEFAULT_OLLAMA_EMBED_MODEL
        allowed, reason = model_host_allowed(str(cfg["embed_base_url"]),
                                             cfg["embed_allowed_hosts"])
        return {
            "embedder": "ollama",
            "embed_model": model,
            "embedder_id": f"ollama:{model}" + (f"@{cfg['embed_model_revision']}" if cfg.get("embed_model_revision") else ""),
            "base_url": str(cfg["embed_base_url"]),
            "allowed_hosts": cfg["embed_allowed_hosts"],
            "host_allowed": allowed,
            "host_reason": reason,
        }
    return {
        "embedder": "hash",
        "embed_model": "",
        "embedder_id": HASH_EMBEDDER_ID,
        "base_url": "",
        "allowed_hosts": cfg["embed_allowed_hosts"],
        "host_allowed": True,
        "host_reason": "hash embedder is local computation; no host involved",
    }
