# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
"""S2 — Persistence store: the brain's home on disk.

Framework: RHI Mynd Working Framework v0.3, section 2 (standalone
shell, Q16 order: S2 persistence first). B's product constraints
(2026-12-02): free for everyone, average-user defaults, token-frugal,
offline-capable. This store is local files only — no network, no
accounts, no services.

Home layout (default ~/.rhi-mynd, override with --home / RHI_HOME):
    config.json          calibrated defaults (threshold, pattern mode, ...)
    ledger.jsonl         provenance ledger (C10) + ledger.jsonl.head anchor
    savepoint.json       latest save point (atomic writes)
    savepoints/          rotated previous save points (last 5 kept)
    .lock                single-writer lock (pid); stale locks recovered

Guarantees:
- Atomic saves (temp file + os.replace): a crash mid-save never leaves
  a torn savepoint.
- Crash recovery: a corrupt latest savepoint falls back to the newest
  valid rotated savepoint; the recovery is ledgered.
- Continuity: loading verifies the ledger chain and that the
  savepoint's ledger head is an ancestor of the ledger on disk.
- Single writer: a live lock refuses a second opener with a plain
  message; a dead pid's lock is taken over and ledgered.
"""

from __future__ import annotations

import json
import os
import tempfile

from .mynd import RhiMynd

DEFAULT_CONFIG = {
    "threshold": 120.0,
    "pattern_mode": "bigram",
    "require_drag": False,
    "emissions_per_pulse": 2,
    "idle_interval_s": 60,
    # S4 world interface. Offline-safe defaults: HTTP off, no
    # allowlisted hosts; inbox/outbox default inside the home.
    "world": {
        "inbox_dir": None,
        "outbox_dir": None,
        "http_enabled": False,
        "http_allowlist": [],
        "allow_http": False,
        "max_bytes": 262144,
        "respect_robots": True,
    },
    # Language organ (item 1). Off by default; when enabled, the
    # provider is "fake" unless the user configures a local/API
    # model. Hosts default to loopback only.
    "language": {
        "enabled": False,
        "provider": "fake",
        "model": None,
        "base_url": None,
        "api_key_env": None,
        "allowed_hosts": ["localhost", "127.0.0.1"],
    },
    # Embeddings (item 5): hash by default (zero-dep, deterministic).
    "embedder": "hash",
    "embed_model": None,
    # Semantic relevance (v1.3): embeddings as an additive,
    # bounded relevance signal (catalog claim recall/ordering
    # + answering-rank candidates). Off by default — with it
    # off, ranking is byte-identical to pre-v1.3. The weight
    # is clamped to [0, 0.5] so semantics orders near-equals
    # and recalls paraphrases but never outvotes corroboration
    # or the shape gate. Hash similarities are deterministic;
    # an owner-local model embedder is deterministic only for
    # a fixed model version. See docs/CATALOG.md.
    "semantic_relevance": False,
    "semantic_weight": 0.15,
    "semantic_recall_threshold": 0.35,
    # Hybrid retrieval (spec 2026-12-11): phase 1 (v1.7.0)
    # lexical union (BM25/TF-IDF/widen) + ACT-R + settled +
    # protection channels, gate ranking, post-rank truth gates —
    # on by default, passed its pre-registered held-out bar
    # (Hit@1 TF-IDF +0.089, lure 0.000, exact 1.000). Phase 2
    # adds the dense organ channel: it fires only when the owner
    # configured a model embedder (embedder=ollama); hash default
    # means no organ and phase-1 behavior exactly. Phase 3 adds
    # selective reranking, SHADOW/OFF: the phase-3 held-out bar
    # missed (2026-12-12), so rerank_enabled defaults false.
    # Opting in fires only on a spec section 6.1 trigger and
    # only with an owner-configured reranker organ
    # (reranker=http + rerank_base_url/model); the null organ
    # default means phase-2 behavior exactly. Phase 4 adds the
    # SR layer (sr.py): successor occupancy from experienced
    # ledger transitions, cross-ask context on. Set
    # hybrid_retrieval false to restore the pre-1.7 rank;
    # dense_retrieval false disables only the dense channel;
    # rerank_enabled false disables only reranking; sr_enabled
    # false disables only SR (phase-2 ordering exactly).
    # Weight overrides are hybrid_<name> keys (see
    # retrieval.py).
    "hybrid_retrieval": True,
    "dense_retrieval": True,
    "dense_recall_topn": 20,
    "dense_recall_floor": 0.25,
    "reranker": "null",
    "rerank_model": None,
    "rerank_base_url": None,
    "rerank_enabled": False,
    "rerank_pool": 8,
    "rerank_blend": 0.35,
    "rerank_margin": 0.08,
    "rerank_confidence_floor": 0.55,
    "rerank_deadline_ms": 3000,
    "sr_enabled": True,
    "sr_mode": "intact",
    "sr_gamma": 0.85,
    "sr_weight": 0.15,
    "sr_cross_ask": True,
    # Retention/consolidation (v1.12.0): rebirth prune archives
    # instead of deleting; archive_recall admits archived
    # fragments as penalized cold storage in hybrid retrieval.
    # False restores active-only retrieval exactly.
    "archive_recall": True,
    "retrieval_trace": True,
    # MCP client (item 2): no servers callable until allowlisted.
    "mcp_servers": {},
    # Consolidation + lineage (items 4+6).
    "consolidate_strength_floor": 1.5,
    "swarm_cap": 1,
    # Retention fix (v0.8.0, spec section 6): fragments returned
    # by ACT-R retrieval gain pruning protection (grant), which
    # decays per rebirth cycle; protected = protection >=
    # threshold. Grant 0.0 disables protection. Relief scales
    # counts proportionally to coherence-load share for up to
    # relief_max_passes passes; protected fragments take a
    # half-depth cut (factor ** relief_protected_exponent).
    # v1.4.0: decay is continuous — protection(t) = grant *
    # exp(-lambda * cycles_since_grant) — and fractional
    # protection contributes fractionally to selection/relief.
    # lambda = ln(2) reproduces the old x0.5 values at integer
    # cycles. The legacy retention_protection_decay factor is
    # still honored when lambda is absent (-ln(decay)).
    "retention_protection_grant": 1.0,
    # retention_protection_lambda has no default entry here: when
    # absent it derives from retention_protection_decay, so a
    # config that sets only the legacy decay factor keeps working.
    "retention_protection_decay": 0.5,
    "retention_protection_threshold": 0.5,
    "relief_max_passes": 8,
    "relief_protected_exponent": 0.5,
    # v0.8.1 hardening (rebirth.py): uncorroborated claims hold a
    # protection floor for claim_grace_rebirths rebirths after
    # ingest (0 disables grace); a canon candidate whose word-
    # 3-gram Jaccard overlap with an existing canon reaches
    # canon_dedup_threshold merges into that canon instead of
    # becoming a second canon (>1.0 disables dedup); canonization
    # requires canon_min_used_survivals used survivals — survivals
    # in cycles where the fragment was retrieved or re-occurred
    # (0 restores passive canonization).
    "claim_grace_rebirths": 5,
    "canon_dedup_threshold": 0.5,
    "canon_min_used_survivals": 1,
    # Provisional canon (v0.8.2): ratification grants provisional
    # canon status (full canon behavior); full canon is earned by
    # use in a strictly later rebirth cycle, else the canon
    # demotes back to an ordinary fragment after this many
    # rebirths. 0 disables (immediate full canon). Default 0:
    # the retention-benchmark measurement gate found no window
    # meeting the ship criterion (see rebirth.py).
    "canon_provisional_window": 20,
    # Loop-learning Fix 4 (v0.8.1): collapse penalties require
    # load-bearing patterns in the collapsing spiral (causal
    # penalty), and survival rewards require retrieval of an
    # emitted pattern in the cycle after the rebirth (use reward).
    # Setting either to False restores the v0.8.0 presence/survival
    # rule for A/B measurement.
    "loop_learning_causal_penalty": True,
    "loop_learning_use_reward": True,
    # Grounded reasoning loop (v0.8.0 section 4): bounded episodes.
    "reason": {
        "max_steps_per_episode": 12,
        "max_replans": 2,
        "language_proposals": True,
    },
    # Research organ (v0.8.0 sections 1-3): impasse-driven learning
    # from the net. The organ is present by default, but fetching
    # still requires the S4 world gate: world.http_enabled plus a
    # host allowlist. No search provider is configured by default
    # ("none"): gaps become ledgered research goals, and nothing
    # is fetched until the owner picks a provider — "fake" (local
    # in-memory corpus in fake_corpus, for offline demos/tests) or
    # "http" (owner-configured search endpoint, itself fetched
    # through the S4 gate). Budgets are conservative: at most 3
    # fetches per research pulse and 20 per UTC day. Claims from
    # trusted_domains (owner-listed registrable domains) are
    # canon-eligible on arrival; everything else needs
    # corroboration from a second independent domain (shingle
    # overlap >= corroboration_threshold). Web-derived canons
    # older than staleness_days without re-corroboration are
    # flagged stale and down-weighted by stale_retrieval_factor.
    "research": {
        "enabled": True,
        "search_provider": "none",
        "search_endpoint": None,
        "fake_corpus": {},
        "trusted_domains": [],
        "max_fetches_per_pulse": 3,
        "max_fetches_per_day": 20,
        "max_results_per_goal": 5,
        "max_chunks_per_fetch": 20,
        "chunk_max_chars": 800,
        "corroboration_threshold": 0.5,
        "staleness_days": 180,
        "stale_retrieval_factor": 0.5,
        # Weak-hit gap (v0.8.1 Fix 3a): a host ask whose best
        # hit's cue-match quality falls below this floor ledgers
        # `weak_hit` and becomes a research goal. <= 0 disables.
        "weak_hit_margin": 0.5,
        # Sleep-time canon re-verification (v1.3): canons past
        # canon_reverify_days since last verification are
        # re-checked against the catalog during consolidation,
        # at most canon_reverify_max per sleep; unresolved
        # attempts back off canon_reverify_backoff_days.
        # <= 0 on days or max disables. See consolidation.py.
        "canon_reverify_days": 30,
        "canon_reverify_max": 3,
        "canon_reverify_backoff_days": 7,
    },
    # Local-mind pairing preset (v0.8.0 section 5): name of the
    # applied config preset, or None for plain defaults.
    "preset": None,
    # Card catalog (v1.0): Mynd's map of where knowledge lives.
    # Off by default. Enabling it makes catalog domains the S4
    # fetch allowlist (https, robots, and per-host rate-limit
    # politeness apply; there is no daily fetch budget — v1.5.4).
    # Owner entries live in
    # <home>/catalog/*.json. See docs/CATALOG.md.
    # Standalone-app background life (v1.5.2): while the app
    # or face server runs, a background tick pulses the mind
    # every pulse_interval_s seconds so queued research goals
    # execute, consolidation runs, and learning happens while
    # the app sits open. 0 disables the tick. All tick work
    # goes through the normal ledgered, gated, budgeted paths.
    "app": {
        "pulse_interval_s": 60,
        "goals_per_tick": 2,
        "goal_retry_ticks": 10,
        "consolidate_every_ticks": 10,
    },
    "catalog": {
        "enabled": False,
        # Provenance of the switch (v1.5.1): True once the
        # owner has explicitly toggled the catalog (face, CLI,
        # or API). Homes created before v1.5.1 carry no marker
        # — their `enabled: false` is the old default, not an
        # owner decision, so the standalone app migrates them
        # on (ledgered) instead of leaving them unable to
        # search. Owner-set homes are never flipped.
        "owner_set": False,
        "top_k": 5,
        "max_fetches_per_ask": 6,
        "max_claims_per_source": 5,
        "approved_proposals": [],
    },
}
KEEP_ROTATED = 5


class StoreError(Exception):
    """Plain-language store failure (shown to the user as-is)."""


def default_home() -> str:
    env = os.environ.get("RHI_HOME")
    if env:
        return env
    return os.path.join(os.path.expanduser("~"), ".rhi-mynd")


class Store:
    def __init__(self, home: str | None = None):
        self.home = home or default_home()
        self.ledger_path = os.path.join(self.home, "ledger.jsonl")
        self.savepoint_path = os.path.join(self.home, "savepoint.json")
        self.rotated_dir = os.path.join(self.home, "savepoints")
        self.config_path = os.path.join(self.home, "config.json")
        self.lock_path = os.path.join(self.home, ".lock")
        self._locked = False

    # -- setup ----------------------------------------------------------------

    def _ensure_dirs(self) -> None:
        os.makedirs(self.rotated_dir, exist_ok=True)

    def config(self) -> dict:
        if os.path.exists(self.config_path):
            try:
                with open(self.config_path, "r", encoding="utf-8") as fh:
                    cfg = json.load(fh)
                merged = dict(DEFAULT_CONFIG)
                merged.update(cfg)
                world = dict(DEFAULT_CONFIG["world"])
                world.update(cfg.get("world") or {})
                merged["world"] = world
                research = dict(DEFAULT_CONFIG["research"])
                research.update(cfg.get("research") or {})
                merged["research"] = research
                catalog = dict(DEFAULT_CONFIG["catalog"])
                catalog.update(cfg.get("catalog") or {})
                merged["catalog"] = catalog
                app = dict(DEFAULT_CONFIG["app"])
                app.update(cfg.get("app") or {})
                merged["app"] = app
                return merged
            except (json.JSONDecodeError, OSError):
                pass
        return dict(DEFAULT_CONFIG)

    def world_policy(self):
        """S4 policy from config; inbox/outbox default inside the home."""
        from .lattice import WorldPolicy

        w = self.config()["world"]
        inbox = w.get("inbox_dir") or os.path.join(self.home, "inbox")
        outbox = w.get("outbox_dir") or os.path.join(self.home, "outbox")
        return WorldPolicy(
            inbox_roots=[inbox],
            outbox_dir=outbox,
            http_enabled=bool(w.get("http_enabled")),
            http_allowlist=list(w.get("http_allowlist") or []),
            allow_http=bool(w.get("allow_http")),
            max_bytes=int(w.get("max_bytes") or 262144),
            respect_robots=bool(w.get("respect_robots", True)),
        )

    def open_world(self, mind):
        """Build the S4 interface bound to this store's mind."""
        from .world import WorldInterface

        world = WorldInterface(self.home, self.world_policy(), mind.gate, mind.ledger)
        world.ensure_dirs()
        return world

    def _write_config(self, cfg: dict) -> None:
        self._atomic_write(self.config_path, json.dumps(cfg, indent=2, sort_keys=True))

    def set_catalog_enabled(self, enabled: bool,
                            owner: bool = False) -> dict:
        """Persist the global catalog switch (catalog.enabled).

        `owner=True` records toggle provenance
        (catalog.owner_set): the owner explicitly chose this
        state, so app-startup migration must never override
        it. App defaults/migrations pass owner=False.
        Writes the merged config so every other setting is
        preserved. Returns the merged config."""
        cfg = self.config()
        catalog = dict(cfg.get("catalog") or {})
        catalog["enabled"] = bool(enabled)
        if owner:
            catalog["owner_set"] = True
        cfg["catalog"] = catalog
        self._write_config(cfg)
        return cfg

    def catalog_owner_set(self) -> bool:
        """True when the owner has explicitly toggled the
        catalog switch (provenance marker, v1.5.1)."""
        catalog = self.config().get("catalog") or {}
        return bool(catalog.get("owner_set"))

    # -- locking ----------------------------------------------------------------

    def _acquire_lock(self) -> None:
        self._ensure_dirs()
        if os.path.exists(self.lock_path):
            try:
                with open(self.lock_path, "r", encoding="utf-8") as fh:
                    pid = int(fh.read().strip())
            except (ValueError, OSError):
                pid = None
            if pid is not None and pid != os.getpid() and _pid_alive(pid):
                raise StoreError(
                    f"Another RHI Mynd process (pid {pid}) is using {self.home}. "
                    "Stop it first, or use a different --home."
                )
        with open(self.lock_path, "w", encoding="utf-8") as fh:
            fh.write(str(os.getpid()))
        self._locked = True

    def release_lock(self) -> None:
        if self._locked and os.path.exists(self.lock_path):
            try:
                os.remove(self.lock_path)
            except OSError:
                pass
        self._locked = False

    # -- atomic writes -------------------------------------------------------------

    @staticmethod
    def _atomic_write(path: str, text: str) -> None:
        directory = os.path.dirname(path) or "."
        fd, tmp = tempfile.mkstemp(dir=directory, suffix=".tmp")
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as fh:
                fh.write(text)
                fh.flush()
                os.fsync(fh.fileno())
            os.replace(tmp, path)
        except BaseException:
            try:
                os.remove(tmp)
            except OSError:
                pass
            raise

    # -- open / save ------------------------------------------------------------

    def open(self) -> RhiMynd:
        """Load-or-create the mind in this home. Crash-safe."""
        self._acquire_lock()
        cfg = self.config()
        if not os.path.exists(self.config_path):
            self._write_config(cfg)

        candidates = []
        if os.path.exists(self.savepoint_path):
            candidates.append(self.savepoint_path)
        candidates.extend(self._rotated_paths())

        last_error: Exception | None = None
        for i, path in enumerate(candidates):
            try:
                mind = RhiMynd.load(path, self.ledger_path)
            except Exception as exc:  # corrupt savepoint or continuity break
                last_error = exc
                continue
            if i > 0:
                mind.ledger.append("store_recovery", {
                    "recovered_from": os.path.basename(path),
                    "failed_latest": os.path.basename(candidates[0]),
                    "error": repr(last_error),
                })
            return mind

        if candidates and os.path.exists(self.ledger_path):
            # Savepoints exist but none load: refuse rather than silently
            # starting over on top of a real history.
            self.release_lock()
            raise StoreError(
                f"Save points in {self.home} could not be loaded ({last_error!r}). "
                "Your ledger is untouched. Restore a savepoint backup or "
                "start a new home with --home."
            )

        mind = RhiMynd(
            self.ledger_path,
            threshold=float(cfg["threshold"]),
            pattern_mode=str(cfg["pattern_mode"]),
            require_drag=bool(cfg["require_drag"]),
            emissions_per_pulse=int(cfg["emissions_per_pulse"]),
            retention_protection_grant=float(cfg.get("retention_protection_grant", 1.0)),
            retention_protection_decay=float(cfg.get("retention_protection_decay", 0.5)),
            retention_protection_lambda=(
                float(cfg["retention_protection_lambda"])
                if cfg.get("retention_protection_lambda") is not None else None),
            retention_protection_threshold=float(cfg.get("retention_protection_threshold", 0.5)),
            relief_max_passes=int(cfg.get("relief_max_passes", 8)),
            relief_protected_exponent=float(cfg.get("relief_protected_exponent", 0.5)),
            claim_grace_rebirths=int(cfg.get("claim_grace_rebirths", 5)),
            canon_dedup_threshold=float(cfg.get("canon_dedup_threshold", 0.5)),
            canon_min_used_survivals=int(cfg.get("canon_min_used_survivals", 1)),
            canon_provisional_window=int(cfg.get("canon_provisional_window", 0)),
            loop_learning_causal_penalty=bool(cfg.get("loop_learning_causal_penalty", True)),
            loop_learning_use_reward=bool(cfg.get("loop_learning_use_reward", True)),
        )
        self.save(mind)
        return mind

    def _rotated_paths(self) -> list[str]:
        if not os.path.isdir(self.rotated_dir):
            return []
        names = sorted(
            (n for n in os.listdir(self.rotated_dir) if n.endswith(".json")),
            reverse=True,
        )
        return [os.path.join(self.rotated_dir, n) for n in names]

    def save(self, mind: RhiMynd) -> None:
        """Atomic save with rotation of the previous savepoint."""
        self._ensure_dirs()
        if os.path.exists(self.savepoint_path):
            rotated = self._rotated_paths()
            seq = 1
            if rotated:
                base = os.path.basename(rotated[0])
                try:
                    seq = int(base.split("_")[1].split(".")[0]) + 1
                except (IndexError, ValueError):
                    seq = len(rotated) + 1
            target = os.path.join(self.rotated_dir, f"savepoint_{seq:06d}.json")
            os.replace(self.savepoint_path, target)
            for old in self._rotated_paths()[KEEP_ROTATED:]:
                try:
                    os.remove(old)
                except OSError:
                    pass
        # RhiMynd.save_point writes the file and ledgers the event; write
        # via temp+replace by saving to a temp path in the same dir.
        fd, tmp = tempfile.mkstemp(dir=self.home, suffix=".tmp")
        os.close(fd)
        try:
            mind.save_point(tmp)
            os.replace(tmp, self.savepoint_path)
        except BaseException:
            try:
                os.remove(tmp)
            except OSError:
                pass
            raise

    # -- verify -------------------------------------------------------------------

    def verify(self) -> dict:
        """Integrity report without opening a session."""
        from .ledger import Ledger

        report: dict = {"home": self.home}
        if not os.path.exists(self.ledger_path):
            report["ledger"] = "missing (no sessions yet)"
            report["ok"] = False
            return report
        ledger = Ledger(self.ledger_path)
        ok, bad = ledger.verify()
        report["ledger_entries"] = len(ledger.entries())
        report["ledger_ok"] = ok
        if not ok:
            report["ledger_first_bad"] = bad
        save_ok = False
        if os.path.exists(self.savepoint_path):
            try:
                with open(self.savepoint_path, "r", encoding="utf-8") as fh:
                    snap = json.load(fh)
                head = snap["ledger_head"]
                entries = ledger.all_entries()
                seq = int(head["seq"])
                by_seq = {int(e["seq"]): e.get("hash")
                          for e in entries
                          if isinstance(e, dict) and "seq" in e}
                save_ok = seq < 0 or by_seq.get(seq) == head["hash"]
                report["savepoint_saved_at"] = snap.get("saved_at")
            except Exception as exc:
                report["savepoint_error"] = repr(exc)
        report["savepoint_ok"] = save_ok
        report["rotated_savepoints"] = len(self._rotated_paths())
        report["ok"] = bool(ok and save_ok)
        return report


def _pid_alive(pid: int) -> bool:
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    except OSError:
        return False
    return True
