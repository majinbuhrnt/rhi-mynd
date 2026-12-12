# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
"""Hybrid retrieval phase 3 — selective reranker organ.

Spec: mynd-hybrid-retrieval-sr-spec-2026-12-11.md sections 6, 10,
11, 12 decision 2. The reranker is an organ, not the ranker: it
only reorders inside the gate-ranked shortlist pool when a
selective trigger fires (retrieval.py owns the trigger), it never
admits candidates, and the protection floor + post-rank truth
gates outrank it. No torch in core, ever: organs plug in behind
the `Reranker` protocol (id + score(query, texts)) as an
owner-configured loopback HTTP service, the same shape as the
dense embedder organ (embed.py).

Protocol (Rome mechanisms, same as embed.py): every organ call
returns a single-status OrganEnvelope — ok / domain_error /
pending_approval / pending_interaction. Infrastructure failure
(unreachable, timeout, HTTP error, deadline exceeded) throws
OrganUnavailable instead of returning ok-with-failure-payload.
Every ledgered organ execution carries ambient actor attribution
(owner / host / loop / routine), resolved once from primary
session material; forwarded actor chains are refused.

HTTP organ wire format (owner-run local service, e.g. a small
sidecar wrapping a cross-encoder the owner fetched themselves;
weights are never redistributed by Mynd):

  POST {base_url}/rerank
  {"model": "<model>", "query": "...", "texts": ["...", ...]}
  -> 200 {"scores": [float, ...]}   (one per text, same order)

Scores are raw model scores (logits for Qwen3-Reranker /
BGE-style cross-encoders). The service normalizes with a sigmoid
to [0, 1] for the blend term; normalization is monotonic, so it
never changes the organ's own ordering, only the blend weight's
meaning. Cache: (query_hash, fragment_hash, reranker_id) ->
raw score, bounded, oldest evict first. Cache hits are ledgered
as one count event per ask (`rerank_cache_hit`), never per pair.
Fallbacks (absent / down / deadline) ledger `rerank_fallback`
once per session per reason class.
"""

from __future__ import annotations

import hashlib
import inspect
import json
import math
import time
import urllib.error
import urllib.request
from typing import Protocol

from .embed import (DEFAULT_ALLOWED_HOSTS, EmbedError, OrganEnvelope,
                    OrganUnavailable, gated_urlopen,
                    is_redirect_denied, model_host_allowed,
                    validate_actor)

NULL_RERANKER_ID = "null"
_INFRA_REASONS = frozenset({"unreachable", "timeout", "http_error"})


class Reranker(Protocol):
    """Anything that scores query/fragment pairs, with an id.

    `score(query, texts)` returns one raw float per text, higher
    is more relevant. Implementations raise EmbedError with a
    stable reason_class on failure."""

    @property
    def id(self) -> str: ...

    def score(self, query: str, texts: list[str]) -> list[float]: ...


class NullReranker:
    """No organ configured. The default; answering is exactly
    phase 2. Scoring is a domain decision (no_organ), not an
    outage, so the service envelopes it instead of throwing."""

    @property
    def id(self) -> str:
        return NULL_RERANKER_ID

    def score(self, query: str, texts: list[str]) -> list[float]:
        raise EmbedError("no_organ", "no reranker organ configured")


class HttpReranker:
    """Rerank scores from an owner-run local HTTP organ.

    Config-gated like the embedder organ: host allowlist
    (loopback by default), https required for non-loopback
    hosts, timeout-bounded. The per-call timeout is the ask's
    rerank deadline, passed by the service."""

    def __init__(self, model: str, base_url: str,
                 allowed_hosts=None, timeout_s: float = 3.0,
                 revision: str = ""):
        self.model = model
        self.revision = str(revision or "")
        self.base_url = (base_url or "").rstrip("/")
        self.allowed_hosts = list(allowed_hosts) \
            if allowed_hosts is not None \
            else list(DEFAULT_ALLOWED_HOSTS)
        self.timeout_s = float(timeout_s)

    @property
    def id(self) -> str:
        # Reranker ids carry model revision when known: cached
        # scores from different revisions are not comparable.
        base = f"http:{self.model}"
        return f"{base}@{self.revision}" if self.revision else base

    def score(self, query: str, texts: list[str],
              timeout_s: float | None = None) -> list[float]:
        if not texts:
            return []
        allowed, reason = model_host_allowed(self.base_url,
                                             self.allowed_hosts)
        if not allowed:
            raise EmbedError("gate_denied",
                             f"reranker organ denied: {reason}")
        request = urllib.request.Request(
            f"{self.base_url}/rerank",
            data=json.dumps({"model": self.model, "query": query,
                             "texts": list(texts)}).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST")
        try:
            with gated_urlopen(
                    request,
                    timeout=self.timeout_s if timeout_s is None
                    else float(timeout_s),
                    allowed_hosts=self.allowed_hosts) as resp:
                body = resp.read()
        except urllib.error.HTTPError as exc:
            if is_redirect_denied(exc):
                raise EmbedError(
                    "gate_denied",
                    f"reranker organ denied: {exc.msg}") from exc
            raise EmbedError("http_error",
                             f"reranker organ HTTP {exc.code}") from exc
        except (TimeoutError, urllib.error.URLError) as exc:
            reason_obj = getattr(exc, "reason", exc)
            if isinstance(reason_obj, TimeoutError) or \
                    isinstance(exc, TimeoutError):
                raise EmbedError("timeout",
                                 "reranker organ timed out") from exc
            raise EmbedError(
                "unreachable",
                f"reranker organ unreachable: {reason_obj}") from exc
        except OSError as exc:
            raise EmbedError(
                "unreachable",
                f"reranker organ unreachable: {exc}") from exc
        try:
            data = json.loads(body.decode("utf-8"))
            scores = [float(v) for v in data["scores"]]
        except (ValueError, UnicodeDecodeError, KeyError,
                TypeError) as exc:
            raise EmbedError(
                "bad_response",
                "reranker organ returned no usable scores") from exc
        if len(scores) != len(texts) or \
                any(not math.isfinite(s) for s in scores):
            raise EmbedError(
                "bad_response",
                "reranker organ score count mismatch")
        return scores


def normalize_score(raw: float) -> float:
    """Sigmoid-normalize a raw reranker score to [0, 1]."""
    if raw >= 0:
        return 1.0 / (1.0 + math.exp(-raw))
    exp_raw = math.exp(raw)
    return exp_raw / (1.0 + exp_raw)


class RerankService:
    """Cache + deadline + fallback ledgering over one reranker.

    - `score_pool` returns an OrganEnvelope; ok value is
      {"scores": {fragment_hash: raw}, "normalized": {...},
       "ms": float, "cache_hits": int, "cache_misses": int}.
    - Absent organ (NullReranker) and gate denials / unusable
      responses are domain_error envelopes. Infrastructure
      failure and deadline expiry throw OrganUnavailable after
      ledgering the fallback once per session per reason class.
    - The deadline is enforced twice: as the HTTP timeout for
      organ adapters that accept one, and as an elapsed-time
      check on return (an in-process organ that overruns the
      deadline has its scores discarded, never blended late).
    """

    def __init__(self, reranker: Reranker, ledger_getter=None,
                 actor: str = "host", cache_cap: int = 8192):
        self.reranker = reranker
        self._ledger_getter = ledger_getter
        self._fallback_seen: set[str] = set()
        self.actor = validate_actor(actor)
        self._cache: dict[tuple[str, str, str], float] = {}
        self._cache_cap = max(0, int(cache_cap))
        self.cache_hits = 0
        self.cache_misses = 0

    @property
    def active_id(self) -> str:
        return self.reranker.id

    @property
    def is_null(self) -> bool:
        return isinstance(self.reranker, NullReranker)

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
            ledger.append("rerank_fallback", {
                "reranker_id": self.active_id,
                "reason_class": reason_class,
                "fallback": "gate_ranking",
                "actor": self.actor,
            })

    def _note_cache_hits(self, hits: int, pool: int) -> None:
        # Counts, not per-pair spam (spec section 6.2): one event
        # per ask that served any score from cache.
        if hits <= 0:
            return
        ledger = self._ledger()
        if ledger is not None:
            ledger.append("rerank_cache_hit", {
                "reranker_id": self.active_id,
                "cache_hits": hits,
                "pool": pool,
                "actor": self.actor,
            })

    def score_pool(self, query_text: str,
                   pool: list[tuple[str, str]],
                   deadline_ms: float = 3000.0) -> OrganEnvelope:
        """Score a shortlist pool [(fragment_hash, text), ...].

        Cache hits never call the organ; only misses are scored,
        in one batch. A fully cached pool answers even if the
        organ is down — the scores are already on record."""
        query_hash = hashlib.sha256(
            query_text.encode("utf-8")).hexdigest()
        scores: dict[str, float] = {}
        misses: list[tuple[str, str]] = []
        hits = 0
        for frag_hash, text in pool:
            cached = self._cache.get(
                (query_hash, frag_hash, self.active_id))
            if cached is not None:
                scores[frag_hash] = cached
                hits += 1
            else:
                misses.append((frag_hash, text))
        self.cache_hits += hits
        ms = 0.0
        if misses:
            if self.is_null:
                self._note_fallback("no_organ")
                return OrganEnvelope(
                    "domain_error", reason_class="no_organ",
                    actor=self.actor, organ_id=self.active_id)
            self.cache_misses += len(misses)
            t0 = time.perf_counter()
            try:
                score_fn = self.reranker.score
                texts = [t for _h, t in misses]
                if "timeout_s" in inspect.signature(
                        score_fn).parameters:
                    raw = score_fn(
                        query_text, texts,
                        timeout_s=max(0.001, deadline_ms / 1000.0))
                else:
                    raw = score_fn(query_text, texts)
            except EmbedError as exc:
                self._note_fallback(exc.reason_class)
                if exc.reason_class in _INFRA_REASONS:
                    raise OrganUnavailable(
                        exc.reason_class,
                        f"reranker organ {self.active_id} "
                        f"unavailable: {exc}") from exc
                return OrganEnvelope(
                    "domain_error", reason_class=exc.reason_class,
                    actor=self.actor, organ_id=self.active_id)
            except Exception as exc:
                self._note_fallback("error")
                raise OrganUnavailable(
                    "unreachable",
                    f"reranker organ {self.active_id} failed: "
                    f"{type(exc).__name__}") from exc
            ms = (time.perf_counter() - t0) * 1000.0
            if ms > deadline_ms:
                # Deadline expiry: scores discarded, gate ranking
                # stands, fallback ledgered once per reason.
                self._note_fallback("timeout")
                raise OrganUnavailable(
                    "timeout",
                    f"reranker organ {self.active_id} exceeded "
                    f"deadline {deadline_ms:.0f} ms "
                    f"({ms:.0f} ms); scores discarded")
            try:
                raw = [float(v) for v in raw]
            except (TypeError, ValueError):
                raw = []
            if len(raw) != len(misses) or \
                    any(not math.isfinite(v) for v in raw):
                self._note_fallback("bad_response")
                return OrganEnvelope(
                    "domain_error", reason_class="bad_response",
                    actor=self.actor, organ_id=self.active_id)
            for (frag_hash, _text), value in zip(misses, raw):
                scores[frag_hash] = value
                if self._cache_cap > 0:
                    key = (query_hash, frag_hash, self.active_id)
                    if key not in self._cache and \
                            len(self._cache) >= self._cache_cap:
                        self._cache.pop(next(iter(self._cache)),
                                        None)
                    self._cache[key] = value
        self._note_cache_hits(hits, len(pool))
        return OrganEnvelope("ok", value={
            "scores": scores,
            "normalized": {h: normalize_score(s)
                           for h, s in scores.items()},
            "ms": round(ms, 2),
            "cache_hits": hits,
            "cache_misses": len(misses),
        }, actor=self.actor, organ_id=self.active_id)


# -- config -------------------------------------------------------------------

RERANK_DEFAULTS = {
    "reranker": "null",
    "rerank_model": "",
    "rerank_model_revision": "",
    "rerank_base_url": "",
    "rerank_allowed_hosts": list(DEFAULT_ALLOWED_HOSTS),
    "rerank_timeout_s": 3.0,
}


def reranker_config_from(store_cfg: dict | None) -> dict:
    """Effective reranker organ config from a store config dict.

    Keys: ``reranker`` ("null" | "http"), ``rerank_model``,
    ``rerank_base_url``, ``rerank_allowed_hosts``,
    ``rerank_timeout_s``. Trigger/blend/pool/deadline keys live
    in retrieval.hybrid_config_from (spec section 10)."""
    cfg = dict(RERANK_DEFAULTS)
    if store_cfg:
        for key in RERANK_DEFAULTS:
            if store_cfg.get(key) is not None:
                cfg[key] = store_cfg[key]
    cfg["reranker"] = str(cfg["reranker"]).lower()
    cfg["rerank_allowed_hosts"] = list(
        cfg["rerank_allowed_hosts"] or [])
    return cfg


def make_rerank_service(store_cfg: dict | None,
                        ledger_getter=None) -> RerankService:
    """Build the session's rerank service from store config."""
    cfg = reranker_config_from(store_cfg)
    if cfg["reranker"] == "http":
        reranker: Reranker = HttpReranker(
            model=str(cfg["rerank_model"] or ""),
            base_url=str(cfg["rerank_base_url"] or ""),
            allowed_hosts=cfg["rerank_allowed_hosts"],
            timeout_s=float(cfg["rerank_timeout_s"]),
            revision=str(cfg.get("rerank_model_revision") or ""),
        )
    else:
        reranker = NullReranker()
    return RerankService(reranker, ledger_getter=ledger_getter)


def reranker_status(store_cfg: dict | None) -> dict:
    """Config/status summary for display. No network, no secrets."""
    cfg = reranker_config_from(store_cfg)
    if cfg["reranker"] == "http":
        model = str(cfg["rerank_model"] or "")
        allowed, reason = model_host_allowed(
            str(cfg["rerank_base_url"] or ""),
            cfg["rerank_allowed_hosts"])
        return {
            "reranker": "http",
            "rerank_model": model,
            "reranker_id": f"http:{model}" + (
                f"@{cfg['rerank_model_revision']}"
                if cfg.get("rerank_model_revision") else ""),
            "base_url": str(cfg["rerank_base_url"] or ""),
            "allowed_hosts": cfg["rerank_allowed_hosts"],
            "host_allowed": allowed,
            "host_reason": reason,
        }
    return {
        "reranker": "null",
        "rerank_model": "",
        "reranker_id": NULL_RERANKER_ID,
        "base_url": "",
        "allowed_hosts": cfg["rerank_allowed_hosts"],
        "host_allowed": True,
        "host_reason": "no reranker organ configured; "
                       "phase-2 gate ranking stands",
    }
