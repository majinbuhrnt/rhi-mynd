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


_HASH = HashEmbedder()


class OllamaEmbedder:
    """Real embeddings from a local Ollama server (config-gated).

    POST {base_url}/api/embeddings {"model": ..., "prompt": text}.
    The returned vector is L2-normalized here so `cosine` (a dot
    product) stays valid. Raises EmbedError on any failure; callers
    that must not break (EmbeddingService) fall back to hash.
    """

    def __init__(self, model: str, base_url: str = DEFAULT_OLLAMA_BASE_URL,
                 allowed_hosts=None, timeout_s: float = 30.0):
        self.model = model
        self.base_url = (base_url or DEFAULT_OLLAMA_BASE_URL).rstrip("/")
        self.allowed_hosts = list(allowed_hosts) if allowed_hosts is not None \
            else list(DEFAULT_ALLOWED_HOSTS)
        self.timeout_s = float(timeout_s)

    @property
    def id(self) -> str:
        return f"ollama:{self.model}"

    def embed(self, text: str) -> list[float]:
        allowed, reason = model_host_allowed(self.base_url, self.allowed_hosts)
        if not allowed:
            raise EmbedError("gate_denied", f"ollama embeddings denied: {reason}")
        payload = json.dumps({"model": self.model, "prompt": text}).encode("utf-8")
        request = urllib.request.Request(
            f"{self.base_url}/api/embeddings", data=payload,
            headers={"Content-Type": "application/json"}, method="POST")
        try:
            with urllib.request.urlopen(request, timeout=self.timeout_s) as resp:
                body = resp.read()
        except urllib.error.HTTPError as exc:
            raise EmbedError("http_error",
                             f"ollama embeddings HTTP {exc.code}") from exc
        except (TimeoutError, urllib.error.URLError) as exc:
            reason_obj = getattr(exc, "reason", exc)
            if isinstance(reason_obj, TimeoutError) or isinstance(exc, TimeoutError):
                raise EmbedError("timeout", "ollama embeddings timed out") from exc
            raise EmbedError("unreachable", f"ollama embeddings unreachable: {reason_obj}") from exc
        except OSError as exc:
            raise EmbedError("unreachable", f"ollama embeddings unreachable: {exc}") from exc
        try:
            data = json.loads(body.decode("utf-8"))
            vec = [float(v) for v in data["embedding"]]
        except (ValueError, KeyError, TypeError, UnicodeDecodeError) as exc:
            raise EmbedError("bad_response",
                             "ollama embeddings returned no usable vector") from exc
        if not vec:
            raise EmbedError("bad_response", "ollama embeddings returned an empty vector")
        return _l2_normalize(vec)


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

    def __init__(self, embedder: Embedder, ledger_getter=None):
        self.embedder = embedder
        self._hash = HashEmbedder()
        self._ledger_getter = ledger_getter
        self._fallback_seen: set[str] = set()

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
            })

    def embed_text(self, text: str) -> tuple[list[float], str]:
        """(vector, embedder_id_used); falls back to hash on failure."""
        if self.is_hash:
            return self._hash.embed(text), HASH_EMBEDDER_ID
        try:
            return self.embedder.embed(text), self.active_id
        except EmbedError as exc:
            self._note_fallback(exc.reason_class)
        except Exception:
            # Embedding is an enhancement; it must never break the core.
            self._note_fallback("error")
        return self._hash.embed(text), HASH_EMBEDDER_ID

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
            })
        return True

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
            "embedder_id": f"ollama:{model}",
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
