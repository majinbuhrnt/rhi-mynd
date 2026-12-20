# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
"""Embedding API — the host-facing surface for devs and AI hosts.

RHI Mynd is a local-first cognitive core. This module is how another
program — an LLM host, an agent framework, a notes app — runs Mynd
as its brain without shelling out to the CLI:

    from rhi_mynd.api import MyndSession

    with MyndSession.open("~/.rhi-mynd") as session:
        session.ingest("user said the deploy is Friday", source="host")
        memories = session.ask("when is the deploy?")
        session.savepoint("deploy-decision", reason="date locked")

Design rules (framework sections 6-7, unchanged by this API):

- Capability is not initiative. The API exposes memory, status,
  savepoints, and evidence export. Anything that crosses the
  world boundary (files, HTTP) still goes through the S4 world
  interface and the Lattice gate — hosts use
  `mynd inbox/fetch/fetch-url/outbox`, the S4 classes directly,
  or `call_tool()` below, which is the same gate by another door.
- Tools and MCP (added surfaces, same rules): `call_tool()` runs
  gate-checked tools (S4 read/write/fetch plus `run_python` for
  user-supplied code only — never world/MCP/language content;
  see `rhi_mynd/tools.py` for the honest limits). `mcp_*()`
  methods call allowlisted MCP servers (config `mcp_servers`,
  default none) under the same initiative gate; results ingest
  only on explicit request. `mynd mcp-serve` exposes this
  session to MCP hosts (see `rhi_mynd/mcp.py`).
- Language organ (item 1): `speak()` is the optional voice — an
  LLM adapter (fake / ollama / openai-compatible) that is off by
  default and host-allowlist gated when on. It is translator,
  never memory or judge: output reaches memory only via explicit
  ingest through the normal pulse machinery. Calls ledger prompt/
  response hashes, never raw text or keys. Optional real
  embeddings (item 5, Ollama) follow the same gating and fall back
  to the deterministic hash embedder; the core pulse path is
  unchanged either way.
- Every state change is ledgered. Ingest runs the normal pulse
  cycle; ask() ledgers a `host_query` event (same shape as the
  pulse cycle's `retrieval` events) and never mutates memory.
- The brain never scores itself. trio_packet() returns The Sitting
  elicitation evidence with reviewer slots blank; no 15D scores,
  no labels, no invented answers.
- Deterministic core: same inputs + same seed -> same run. Hosts
  that need reproducibility should treat the ledger as the record
  and `verify()` as the check.
- Single writer: one session per home (S2 lock). Open a second
  session on the same home and the store refuses with a plain
  message. `close()` saves and releases the lock.

Stdlib only. No network. Works offline.
"""

from __future__ import annotations

import os
import sys

from . import actr, lineage, retrieval, swarm
from .embed import (embedder_status, make_embedding_service,
                    semantic_config_from)
from .rerank import make_rerank_service, reranker_status
from . import sr as sr_mod
from .language import LanguageOrgan, language_config_from, language_status
from .mcp import McpClient, configured_servers
from .memory import content_hash, tokenize
from .research import ResearchError, organ_from_config, research_config_from
from .savepoints import SavepointStore
from .soul import Soul, SoulError, ground_claims
from .store import Store
from .tools import ToolRegistry
from .trio import build_rcap_packet

# -- evidence register (v1.5.4: bundled with the package) ----------------------
# EVIDENCE_REGISTER.yaml ships inside the rhi_mynd package
# (pyproject package-data + PyInstaller --add-data) so the
# frozen app's register panel works; the repo-root copy stays
# canonical for the release train and a test pins the two
# copies byte-identical. Resolution order: env override
# (MYND_EVIDENCE_REGISTER), home override, package-bundled
# copy, repo root beside the package, cwd.

EVIDENCE_REGISTER_NAME = "EVIDENCE_REGISTER.yaml"
EVIDENCE_REGISTER_ENV = "MYND_EVIDENCE_REGISTER"


def _register_candidates(home: str | None = None,
                         pkg_dir: str | None = None,
                         environ=None) -> list[tuple[str, str]]:
    """(source_label, path) candidates in resolution order."""
    env = os.environ if environ is None else environ
    candidates: list[tuple[str, str]] = []
    override = env.get(EVIDENCE_REGISTER_ENV)
    if override:
        candidates.append(("env", str(override)))
    if home:
        candidates.append(
            ("home", os.path.join(str(home),
                                  EVIDENCE_REGISTER_NAME)))
    if pkg_dir is not None:
        candidates.append(
            ("bundled", os.path.join(str(pkg_dir),
                                     EVIDENCE_REGISTER_NAME)))
        candidates.append(
            ("repo", os.path.join(str(pkg_dir), "..",
                                  EVIDENCE_REGISTER_NAME)))
    else:
        try:
            from importlib.resources import files
            candidates.append(
                ("bundled", str(files("rhi_mynd")
                                / EVIDENCE_REGISTER_NAME)))
        except Exception:
            pass
        pkg = os.path.dirname(os.path.abspath(__file__))
        candidates.append(
            ("bundled", os.path.join(pkg,
                                     EVIDENCE_REGISTER_NAME)))
        meipass = getattr(sys, "_MEIPASS", None)
        if meipass:
            candidates.append(
                ("bundled", os.path.join(
                    str(meipass), "rhi_mynd",
                    EVIDENCE_REGISTER_NAME)))
            candidates.append(
                ("bundled", os.path.join(str(meipass),
                                         EVIDENCE_REGISTER_NAME)))
        candidates.append(
            ("repo", os.path.join(pkg, "..",
                                  EVIDENCE_REGISTER_NAME)))
    candidates.append(
        ("cwd", os.path.join(os.getcwd(),
                             EVIDENCE_REGISTER_NAME)))
    return candidates


def evidence_register_path(home: str | None = None,
                           pkg_dir: str | None = None,
                           environ=None) -> str | None:
    """First existing EVIDENCE_REGISTER.yaml, or None."""
    for _source, path in _register_candidates(home, pkg_dir,
                                              environ):
        if os.path.isfile(path):
            return path
    return None


def load_evidence_register(home: str | None = None,
                           pkg_dir: str | None = None,
                           environ=None) -> dict:
    """Counts by status from EVIDENCE_REGISTER.yaml.

    Same shape the face panel renders ({available, total,
    by_status, last_reviewed, path}) plus `source` naming
    which candidate resolved. Unavailable is reported
    plainly, never invented numbers."""
    resolved = None
    source = None
    for label, path in _register_candidates(home, pkg_dir,
                                            environ):
        if os.path.isfile(path):
            resolved, source = path, label
            break
    if resolved is None:
        return {"available": False,
                "note": "EVIDENCE_REGISTER.yaml not found "
                        "(env/home/bundled/repo/cwd)"}
    counts = {status: 0 for status in
              ("demonstrated", "planned", "open_defect",
               "not_claimed")}
    total = 0
    last_reviewed = None
    try:
        with open(resolved, encoding="utf-8") as fh:
            for raw in fh:
                line = raw.strip()
                if line.startswith("status:"):
                    status = line.split(":", 1)[1].strip().strip(
                        "\"'")
                    if status in counts:
                        counts[status] += 1
                        total += 1
                elif line.startswith("last_reviewed:"):
                    last_reviewed = line.split(":", 1)[1].strip()
    except OSError as exc:
        return {"available": False,
                "note": f"register unreadable: {exc}"}
    return {"available": True, "total": total,
            "by_status": counts,
            "last_reviewed": last_reviewed,
            "path": os.path.basename(resolved),
            "source": source}


def plain_status(mind) -> list[str]:
    """Plain-language status lines (shared by CLI `explain` and hosts)."""
    status = mind.status()
    octs = status["oct"]
    lines = []
    lines.append(f"Your Mynd has read {status['fragments']} pieces of text "
                 f"and found {status['patterns']} patterns in them.")
    canons = status["canons"]
    if canons:
        lines.append(f"{len(canons)} idea(s) proved durable enough to become "
                     f"canons — the things it keeps through every reset:")
        for c in canons[:5]:
            text = c.get("text", str(c)) if isinstance(c, dict) else str(c)
            lines.append(f"  - {text}")
    else:
        lines.append("No canons yet — canons are ideas that survive resets. "
                     "Feed it more text and some will form.")
    if octs["collapsed"]:
        lines.append("Right now it is in a reset (collapse): coherence got "
                     "too tangled, so it is rebuilding around its canons. "
                     "This is normal and self-correcting.")
    else:
        lines.append(f"Coherence is {octs['C']:.0f} of a {octs['threshold']:.0f} reset "
                     f"threshold — {'calm' if octs['C'] < octs['threshold'] / 2 else 'getting tangled; a reset may come soon'}.")
    rebirths = sum(1 for e in mind.ledger.entries() if e["event"] == "rebirth_complete")
    lines.append(f"It has reset and rebuilt {rebirths} time(s), "
                 f"and every step is recorded in a tamper-evident ledger "
                 f"({status['ledger_head']['seq'] + 1} entries). "
                 f"Run `mynd verify` any time to check the record.")
    lines.append("By default nothing leaves your machine: the core uses "
                 "no AI tokens and is plain local computation. Optional "
                 "language/embedding providers, if you enable them, talk "
                 "only to hosts you allowlist — every call is ledgered.")
    return lines


class MyndSession:
    """One open brain home, host-facing.

    Use `MyndSession.open(home)` (or the context-manager form).
    `close()` saves state and releases the single-writer lock.
    """

    def __init__(self, store: Store, mind):
        self.store = store
        self.mind = mind
        self._closed = False
        # v1.5.1 search-when-asked state: set by open() when
        # app startup migrated an old-default home's catalog
        # on (face banner), and the most recent question the
        # mind could not answer (search meta-prompts target
        # it; open research goals are the persistent fallback).
        self.catalog_migrated_on = False
        self._last_unanswered_question: str | None = None
        self._search_prompt_active = False
        # Presence I (v1.6.0): thread turns per handle
        # (rebuilt from thread_turn ledger events), the
        # session-open digest cache, and pending
        # elicitations awaiting an owner teaching.
        self._thread_turns: dict[str, list[dict]] = {}
        self._digest_cache: dict | None = None
        self._digest_since_seq: int = -1
        self._pending_elicitations: dict[str, dict] = {}
        # 2.0 uncertainty elicitation state (rate limit/dedupe/
        # dismissal), per session; see elicitation.py.
        from .elicitation import new_state as _elic_new_state
        self._elicitation_state: dict = _elic_new_state()
        self._elicitation_pending: dict | None = None
        try:
            self._rebuild_threads()
            self._digest_since_seq = self._session_boundary_seq()
        except Exception:
            pass
        # Language organ + embedding service (items 1+5), configured
        # from the store config at open. Both resolve the ledger
        # through a getter so a savepoint restore (which swaps
        # self.mind) cannot strand them on a stale Ledger object.
        self._store_config = store.config()
        self._language_config = language_config_from(self._store_config)
        self._organ = LanguageOrgan(
            self._language_config, ledger_getter=lambda: self.mind.ledger)
        self._embed_service = make_embedding_service(
            self._store_config, ledger_getter=lambda: self.mind.ledger)
        # Phase 3 selective reranker organ (null by default:
        # phase-2 behavior exactly until the owner configures a
        # loopback HTTP reranker).
        self._rerank_service = make_rerank_service(
            self._store_config, ledger_getter=lambda: self.mind.ledger)
        # Phase 4 SR occupancy model cache: (cache_key, model).
        # Consolidates on ingest — keyed by input-event count +
        # gamma/mode, so a run of asks never learns from its own
        # queries mid-flight; use transitions fold in at the
        # next rebuild after new material arrives.
        self._sr_cache: tuple | None = None
        self._last_host_query_hits: list[str] | None = None

    def set_embedding_service(self, service) -> None:
        """Swap the embedding/dense organ service (embedders and
        evaluation harnesses). The service keeps its own actor
        attribution; ledgering resolves through this session."""
        self._embed_service = service

    def set_rerank_service(self, service) -> None:
        """Swap the selective reranker organ service (rerankers
        and evaluation harnesses). The service keeps its own
        actor attribution; ledgering resolves through this
        session."""
        self._rerank_service = service

    # -- lifecycle -----------------------------------------------------------

    @classmethod
    def open(cls, home: str | None = None,
             app_first_run: bool = False) -> "MyndSession":
        """Load-or-create the brain in `home` (default ~/.rhi-mynd).

        `app_first_run` is the standalone-app path (double-click
        builds and `mynd face`): a *fresh* home created through
        it starts with the card catalog enabled — downloading
        and running the app is the owner's consent to consult
        its seed sources within per-ask caps and per-host
        rate limits, and the toggle stays visible in the face
        and CLI. Existing homes (v1.5.1): a stored
        `catalog.enabled: false` with no owner-toggle marker
        is the pre-v1.5 default, not an owner decision, so
        app startup migrates it on (ledgered
        `catalog_migrated_on`, face banner shown). A home
        whose owner explicitly toggled the catalog
        (catalog.owner_set) is never flipped. Library /
        embedded use never migrates and keeps the catalog
        off by default.
        """
        store = Store(os.path.expanduser(home) if home else None)
        fresh = not os.path.exists(store.config_path) and not (
            os.path.exists(store.savepoint_path))
        mind = store.open()
        # Instance identity: created once on first open (ledgered),
        # stable thereafter. See lineage.py.
        lineage.ensure_instance(store.home, mind.ledger)
        migrated = False
        if app_first_run and fresh:
            store.set_catalog_enabled(True)
            mind.ledger.append("first_run_defaults", {
                "catalog_enabled": True,
                "basis": "standalone app first run: downloading "
                         "and running the app is consent to "
                         "consult seed sources within per-ask "
                         "caps and per-host politeness; "
                         "toggle in face catalog panel or "
                         "`mynd catalog off`",
            })
        elif app_first_run and not fresh:
            catalog_cfg = store.config().get("catalog") or {}
            if not catalog_cfg.get("enabled") \
                    and not store.catalog_owner_set():
                store.set_catalog_enabled(True)
                migrated = True
                mind.ledger.append("catalog_migrated_on", {
                    "catalog_enabled": True,
                    "basis": "existing app home carried the "
                             "pre-v1.5 catalog-off default with "
                             "no owner toggle on record; "
                             "migrated on so Mynd can search "
                             "for answers. Owner toggles "
                             "(catalog.owner_set) are never "
                             "overridden; turn off anytime in "
                             "the face catalog panel or "
                             "`mynd catalog off`",
                })
        session = cls(store, mind)
        session.catalog_migrated_on = migrated
        # Goal hygiene migration (v1.5.4): dedupe the open
        # research-goal backlog by normalized topic (B's
        # v1.5.3 home accumulated 1000+ goals) and close
        # conversational-topic goals. Single pass, ledgered
        # as goal_dedupe_migration only when something
        # closes; never blocks open.
        try:
            session.goal_dedupe_migration = \
                session._dedupe_open_goals(
                    event="goal_dedupe_migration",
                    close_conversational=True)
        except Exception as exc:  # open must not fail on hygiene
            session.goal_dedupe_migration = {
                "error": f"{type(exc).__name__}: {exc}"[:200]}
        try:
            dropped = mind.soar.dedupe_goals()
            if dropped:
                mind.ledger.append("soar_goals_deduped", {
                    "dropped": dropped,
                    "basis": "session-load goal hygiene (v1.5.4)",
                })
        except Exception:
            pass
        return session

    def close(self) -> None:
        """Save state and release the lock. Safe to call twice."""
        if self._closed:
            return
        self.store.save(self.mind)
        self.store.release_lock()
        self._closed = True

    def __enter__(self) -> "MyndSession":
        return self

    def __exit__(self, *exc) -> None:
        self.close()

    def _require_open(self) -> None:
        if self._closed:
            raise RuntimeError("MyndSession is closed; open a new session.")

    @property
    def home(self) -> str:
        return self.store.home

    # -- core operations -------------------------------------------------------

    def ingest(self, text: str, source: str = "host") -> dict:
        """Feed one text fragment through a full pulse cycle.

        `source` is recorded as the input kind in the ledger (e.g.
        "host", "host:user-turn"). Returns a summary dict: pulses
        run, rebirths, post-pulse OCT state, new canons, loop
        emissions, gate denials, retrieved fragment hashes.
        """
        self._require_open()
        result = self.mind.ingest(text, kind=source)
        # Item 5: store a real embedding vector when a non-hash
        # embedder is configured. Enhancement only — it must never
        # break ingest, and a fragment pruned by rebirth simply
        # has nothing to attach to.
        try:
            frag = self.mind.memory.get(content_hash(text))
            if frag is not None:
                self._embed_service.attach(frag)
        except Exception:
            pass
        state = result.oct_state
        return {
            "pulses": 1,
            "rebirths": result.rebirths,
            "oct_C": state.C,
            "oct_M": state.M,
            "collapsed": state.collapsed,
            "unresolved_collapse": result.unresolved_collapse,
            "new_canons": list(result.new_canons),
            "emissions": list(result.emissions),
            "gate_denials": list(result.gate_denials),
            "retrieved": list(result.retrieved),
        }

    def _sr_model_for(self, hybrid: dict):
        """Cached SR model for this ask, or None when SR is off.

        Rebuilds (and ledgers `sr_rebuilt`, spec section 8) when
        the input-event count, gamma, or mode changes."""
        if not hybrid.get("sr_enabled"):
            return None
        key = (self.mind.ledger.input_count,
               hybrid.get("sr_gamma"), hybrid.get("sr_mode"))
        if self._sr_cache is not None and self._sr_cache[0] == key:
            return self._sr_cache[1]
        model = sr_mod.build_sr_model(
            self.mind.ledger.entries(),
            gamma=float(hybrid.get("sr_gamma",
                                   sr_mod.SR_GAMMA_DEFAULT)),
            mode=hybrid.get("sr_mode", "intact"),
            valid_hashes={f.hash
                          for f in self.mind.memory.fragments()})
        self._sr_cache = (key, model)
        self.mind.ledger.append("sr_rebuilt", model.stats())
        return model

    def _previous_use_hashes(self) -> list[str]:
        """Cross-ask SR seeds: previous host_query hits, tracked
        in-session after one ledger scan (restart continuity)."""
        if self._last_host_query_hits is None:
            self._last_host_query_hits = sr_mod.previous_use_hashes(
                self.mind.ledger.entries())
        return list(self._last_host_query_hits)

    def ask(self, query: str, k: int = 5,
            threshold: float = actr.DEFAULT_THRESHOLD) -> list[dict]:
        """Retrieve memories relevant to `query` for answering.

        Returns up to `k` fragments ranked by answering relevance
        (actr.rank_for_answering): cue-match quality first, then
        answer-bearing content, non-derived standing, and canon
        standing, with ACT-R activation as tiebreak. Candidates
        include strong exact matches whose base level decayed
        below `threshold` — an old fact that matches the query
        stays reachable for answering (v1.0.3 audit fix; the pulse
        cycle keeps pure ACT-R retrieval). Each hit still reports
        its true ACT-R activation, which may be below threshold
        for such widened candidates. Memory content is not
        mutated. The query is ledgered as a `host_query` event
        with the same {cues, hits} shape the pulse cycle uses for
        `retrieval` events, so host reads are part of the record.
        Retrieval practice (v0.8.0): hits gain rebirth-pruning
        protection (ledgered as `protection_granted`), so what a
        host actually uses is what the brain keeps.

        Activation decays with ledger time (ACT-R base level), so
        content-rich queries retrieve better than terse ones; lower
        `threshold` to widen the activation-based candidate set.
        """
        self._require_open()
        # Conversational intents (v1.5): greetings, identity,
        # capabilities, status, small talk are answered by the
        # conversational layer, not retrieval. Ledgered as a
        # host_query with the conversational marker (gap
        # detection skips it — a greeting is not a knowledge
        # gap) and returns no hits; hosts that want the reply
        # text use converse()/ask_verified.
        from .conversation import classify_intent
        intent = classify_intent(query)
        if intent is not None:
            self.mind.ledger.append("host_query", {
                "query": query,
                "cues": list(tokenize(query))[:8],
                "hits": [],
                "conversational": True,
                "intent": intent,
            })
            return []
        cues = actr.query_cues(query)
        research_cfg = research_config_from(self.store.config())
        stale_factor = float(
            research_cfg.get("stale_retrieval_factor",
                             actr.DEFAULT_STALE_FACTOR))
        # Semantic relevance (v1.3): owner-enabled additive
        # signal for candidate recall + bounded ranking term.
        semantic = None
        sem_cfg = semantic_config_from(self.store.config())
        if sem_cfg["enabled"]:
            semantic = {"service": self._embed_service,
                        "query_text": query,
                        "weight": sem_cfg["weight"],
                        "recall_threshold": sem_cfg["recall_threshold"]}
        trace: dict = {}
        # Hybrid retrieval (spec 2026-12-11): lexical union +
        # gate ranking + post-rank truth gates (phase 1), dense
        # organ channel (phase 2), selective rerank (phase 3,
        # shadow/off), successor representation (phase 4).
        # Config `hybrid_retrieval` enables.
        hybrid = retrieval.hybrid_config_from(self.store.config())
        if hybrid["enabled"]:
            # Dense organ channel (phase 2): only when the owner
            # configured a model embedder. Hash default means no
            # organ and phase-1 behavior exactly.
            dense = None
            if hybrid.get("dense_enabled", True) and \
                    not self._embed_service.is_hash:
                dense = {"service": self._embed_service,
                         "query_text": query}
            hits = retrieval.answering_candidates_hybrid(
                self.mind.memory, self.mind.ledger, cues,
                query_text=query,
                threshold=threshold, k=k, stale_factor=stale_factor,
                semantic=semantic, hybrid=hybrid, trace=trace,
                dense=dense,
                rerank={"service": self._rerank_service,
                        "query_text": query},
                sr={"model": self._sr_model_for(hybrid),
                    "previous_use": self._previous_use_hashes()})
        else:
            hits = actr.answering_candidates(
                self.mind.memory, self.mind.ledger, cues,
                threshold=threshold, k=k, stale_factor=stale_factor,
                semantic=semantic, trace=trace)
        host_query_data = {
            "query": query,
            "cues": cues,
            "hits": [{"hash": f.hash, "activation": round(a, 4)} for f, a in hits],
        }
        if semantic is not None:
            host_query_data["semantic"] = {
                "embedder_id": self._embed_service.active_id,
                "weight": sem_cfg["weight"],
                "recall_threshold": sem_cfg["recall_threshold"],
            }
        host_query = self.mind.ledger.append("host_query", host_query_data)
        self._last_host_query_hits = [f.hash for f, _a in hits][:3]
        # Retrieval trace (phase 0, hybrid retrieval spec
        # 2026-12-11): the candidate set, score components, and
        # config digest behind this ranking, ledgered after the
        # ranking it describes so tracing never changes the
        # answer. occurrence_times ignores this event type, so
        # base-level learning is unaffected. Config key
        # `retrieval_trace` (default True) disables it.
        if bool(self.store.config().get("retrieval_trace", True)):
            import hashlib as _hashlib
            sem_digest_cfg = None
            if semantic is not None:
                sem_digest_cfg = {
                    "embedder_id": self._embed_service.active_id,
                    "weight": sem_cfg["weight"],
                    "recall_threshold": sem_cfg["recall_threshold"],
                }
            self.mind.ledger.append("retrieval_trace", {
                "query_hash": _hashlib.sha256(
                    query.encode("utf-8")).hexdigest(),
                "host_query_seq": int(host_query["seq"]),
                "config_digest": (
                    retrieval.hybrid_config_digest(
                        threshold, stale_factor, sem_digest_cfg, hybrid)
                    if hybrid["enabled"] else
                    actr.retrieval_config_digest(
                        threshold, stale_factor, sem_digest_cfg)),
                **trace,
            })
        # Weak-hit gap (v0.8.1 Fix 3a): a best hit can clear the
        # activation threshold on rehearsal alone while matching
        # the query poorly — the blind spot that suppressed gap
        # detection. Judge the hit by cue-match quality (actr.
        # match_quality, rehearsal-independent); below the floor
        # the ask ledgers `weak_hit`, which research gap
        # detection turns into a `weak_hit` research goal.
        # weak_hit_margin <= 0 disables the fix (A/B measurement).
        weak_hit_margin = float(research_cfg.get("weak_hit_margin", 0.5))
        if hits and weak_hit_margin > 0:
            best_frag, best_activation = hits[0]
            quality = actr.match_quality(best_frag, cues)
            if quality < weak_hit_margin:
                self.mind.ledger.append("weak_hit", {
                    "query": query,
                    "cues": cues,
                    "hash": best_frag.hash,
                    "activation": round(best_activation, 4),
                    "activation_margin": round(
                        actr.activation_margin(best_activation, threshold), 4),
                    "match_quality": round(quality, 4),
                    "weak_hit_margin": weak_hit_margin,
                    "threshold": threshold,
                    "host_query_seq": int(host_query["seq"]),
                })
        self.mind.grant_retrieval_protection(
            [f.hash for f, _ in hits], "host_query")
        exception_hashes = {
            c["hash"] for c in trace.get("candidates", [])
            if c.get("exception_flag")}
        low_confidence = bool(trace.get("low_confidence"))
        return [
            {
                **({"exception": True} if f.hash in exception_hashes
                   else {}),
                **({"low_confidence": True} if low_confidence else {}),
                "text": f.text,
                "kind": f.kind,
                "strength": f.strength,
                "hash": f.hash,
                "activation": round(a, 4),
                "canon": f.canon,
                # Research trust marking: claims are uncorroborated
                # web knowledge and say so; stale canons are
                # down-weighted and flagged (research.py).
                "tier": f.tier,
                "archived": bool(f.archived),
                "contested": f.contested,
                "stale": f.stale,
                "correction": (f.provenance or {}).get(
                    "correction_propagation"),
                "source": (f.provenance or {}).get("url") if f.provenance else None,
                # Learn-on-verify provenance (v1.1): where a
                # corroborated claim was learned from, so answers
                # can cite it without re-fetching.
                "learned_from": list(
                    (f.provenance or {}).get("learned_from") or []),
                "learned_at": (f.provenance or {}).get("learned_at"),
                "subject": (f.provenance or {}).get("catalog_subject", ""),
                "predicate": (f.provenance or {}).get("catalog_predicate", ""),
                "value": (f.provenance or {}).get("catalog_value", ""),
            }
            for f, a in hits
        ]

    def _hit_settled(self, frag) -> bool:
        """Settled knowledge needs no cross-check: a fresh,
        uncontested canon, or a corroborated canon-eligible
        claim (learned and verified). Everything else — owner
        memory not yet verified, single-source claims, contested
        or stale canons — is doubt (v1.1 verify-and-learn)."""
        if frag is None or frag.contested:
            return False
        if frag.canon and not frag.stale:
            return True
        return frag.tier == "canon_eligible" and bool(frag.corroborated_by)

    def _settled_scan_hits(self, shape_info: dict, hits: list) -> list:
        """Merge settled, shape-answering fragments that ACT-R
        answering candidates missed (v1.1). Verified knowledge
        must be findable by the questions it answers."""
        from .shape import claim_answers_shape
        seen = {h["hash"] for h in hits}
        merged = list(hits)
        for frag in self.mind.memory.fragments():
            if frag.hash in seen or frag.archived:
                continue
            # Derived fragments (loop:*/voicing:*/bare summary)
            # are never answering hits, settled or not: canon
            # standing does not launder internal metabolism into
            # source record (actr.is_internal_derived, v2.0.7).
            if actr.is_internal_derived(frag):
                continue
            if not self._hit_settled(frag):
                continue
            prov = frag.provenance or {}
            if claim_answers_shape(
                    shape_info, frag.text,
                    subject=prov.get("catalog_subject", ""),
                    predicate=prov.get("catalog_predicate", ""),
                    value=prov.get("catalog_value", "")):
                merged.append({
                    "text": frag.text, "strength": frag.strength,
                    "hash": frag.hash, "activation": 0.0,
                    "canon": frag.canon, "tier": frag.tier,
                    "contested": frag.contested, "stale": frag.stale,
                    "source": prov.get("url"),
                    "learned_from": list(prov.get("learned_from") or []),
                    "learned_at": prov.get("learned_at"),
                    "subject": prov.get("catalog_subject", ""),
                    "predicate": prov.get("catalog_predicate", ""),
                    "value": prov.get("catalog_value", ""),
                    "settled_scan": True,
                })
        return merged

    def converse(self, text: str) -> dict | None:
        """Conversational reply for `text`, or None when the
        grounded path should handle it (v1.5).

        Deterministic, zero-LLM: greetings, thanks, goodbyes,
        identity (soul whoami), capabilities (generated from
        live state), status (statistics, not feelings), and
        honest small-talk fallbacks. Ledgered as host_query
        with a conversational marker; never queues a research
        goal. Returns {intent, text, kind, grounded, claims}.
        """
        from .conversation import conversational_reply
        self._require_open()
        reply = conversational_reply(self, text)
        if reply is None:
            return None
        self.mind.ledger.append("host_query", {
            "query": text,
            "cues": list(tokenize(text))[:8],
            "hits": [],
            "conversational": True,
            "intent": reply["intent"],
        })
        return reply

    def _pending_question(self) -> str | None:
        """The most recent question this mind could not
        answer: the session's last unanswered ask, else the
        newest open research goal's topic (persistent across
        restarts — goals live in the ledger)."""
        if self._last_unanswered_question:
            return self._last_unanswered_question
        try:
            goals = self.research_status().get("goals") or []
        except Exception:
            goals = []
        open_goals = [g for g in goals
                      if isinstance(g, dict)
                      and g.get("status") == "open"
                      and str(g.get("topic") or "").strip()]
        if open_goals:
            return str(open_goals[-1]["topic"]).strip()
        return None

    def _search_on_prompt(self, prompt: str, k: int) -> dict:
        """Search-on-prompt (v1.5.1): the owner told Mynd to
        go look ("so shouldn't you look for the answer?").
        Runs the pending question through ask_verified now —
        enabling the catalog first when it is off, because
        the owner just asked for a search (ledgered as an
        owner toggle). With nothing pending, says so."""
        from .shape import classify as classify_shape
        self.mind.ledger.append("host_query", {
            "query": prompt,
            "cues": list(tokenize(prompt))[:8],
            "hits": [],
            "conversational": True,
            "intent": "search_prompt",
        })
        pending = self._pending_question()
        if not pending:
            reply = {
                "intent": "search_prompt",
                "text": ("Nothing is pending — ask me a "
                         "question and I'll search for the "
                         "answer right away."),
                "kind": "conversation",
                "grounded": False,
                "claims": [],
            }
            return {"hits": [], "shape": classify_shape(prompt),
                    "crosscheck": {"performed": False,
                                   "outcome": "conversational",
                                   "memory_hash": None,
                                   "catalog_claims": 0},
                    "catalog": None, "conversation": reply}
        enabled_now = False
        if not self._catalog_organ().enabled:
            self.catalog_set_global(True, origin="owner_search_prompt")
            enabled_now = True
        self._search_prompt_active = True
        try:
            result = self.ask_verified(pending, k=k)
        finally:
            self._search_prompt_active = False
        result["searched_for"] = pending
        result["search_prompt"] = prompt
        result["catalog_enabled_by_prompt"] = enabled_now
        return result

    # -- Presence I (v1.6.0) -----------------------------------------------------

    def _rebuild_threads(self) -> None:
        """Thread turns from the ledger (last turns per handle)."""
        self._thread_turns = {}
        for e in self.mind.ledger.entries():
            if e["event"] != "thread_turn":
                continue
            data = e.get("data") or {}
            handle = str(data.get("handle") or "host")
            turn = {
                "handle": handle, "seq": int(e["seq"]),
                "original": data.get("original", ""),
                "resolved": data.get("resolved", ""),
                "shape": data.get("shape", "none"),
                "attribute": data.get("attribute", ""),
                "entity_tokens": data.get("entity_tokens") or [],
                "context_entity": data.get("context_entity") or {},
                "answered_entity": data.get("answered_entity") or {},
                "answered_entities": data.get("answered_entities") or [],
                "abstained": bool(data.get("abstained")),
                "claim_hashes": data.get("claim_hashes") or [],
            }
            self._thread_turns.setdefault(handle, []).append(turn)
        for handle in self._thread_turns:
            self._thread_turns[handle] = \
                self._thread_turns[handle][-10:]

    def _session_boundary_seq(self) -> int:
        """Seq the session-open digest runs from: the last
        presence_session_open, else the previous session's
        start/resume boundary, else genesis (-1)."""
        entries = self.mind.ledger.entries()
        boundaries = [int(e["seq"]) for e in entries
                      if e["event"] in ("session_start",
                                        "session_resumed")]
        opens = [int(e["seq"]) for e in entries
                 if e["event"] == "presence_session_open"]
        if opens:
            return opens[-1]
        if len(boundaries) >= 2:
            return boundaries[-2]
        return -1

    def digest(self, since_seq: int | None = None) -> dict:
        """The "since we last spoke" digest (pure ledger
        recomputation; every sentence seq-mapped)."""
        from .presence import build_digest
        self._require_open()
        since = self._digest_since_seq if since_seq is None \
            else int(since_seq)
        return build_digest(self.mind.ledger.all_entries(), since)

    def open_digest(self) -> dict:
        """Session-open digest: computed once per session,
        ledgered as `presence_session_open`, followed by a
        self snapshot so the next session can diff."""
        from .presence import build_digest, sha256_text
        self._require_open()
        if self._digest_cache is not None:
            return self._digest_cache
        digest = build_digest(self.mind.ledger.all_entries(),
                              self._digest_since_seq)
        entry = self.mind.ledger.append("presence_session_open", {
            "since_seq": digest["since_seq"],
            "head_seq": digest["head_seq"],
            "sentence_count": len(digest["sentences"]),
            "digest_hash": sha256_text(digest["text"]),
            "counts": digest["counts"],
        })
        digest["open_seq"] = int(entry["seq"])
        try:
            self._soul().snapshot_self()
        except Exception:
            pass
        self._digest_cache = digest
        return digest

    def changes_since(self, since_seq: int | None = None) -> dict:
        """Pull channel: digest + all visible-learning items."""
        from .presence import learning_since
        self._require_open()
        since = self._digest_since_seq if since_seq is None \
            else int(since_seq)
        fragment_texts = {f.hash: f.text for f in
                          self.mind.memory.fragments(
                              include_archived=True)}
        return {
            "digest": self.digest(since),
            "learning": learning_since(
                self.mind.ledger.all_entries(), since,
                topic_tokens=None,
                fragment_texts=fragment_texts),
        }

    def self_diff(self, since_seq: int | None = None) -> dict:
        """2.0 plain-words how-I've-changed view, ledger-sourced."""
        from .selfdiff import build_self_diff
        self._require_open()
        since = self._digest_since_seq if since_seq is None \
            else int(since_seq)
        return build_self_diff(
            self.mind.ledger.all_entries(), since_seq=since,
            memory=self.mind.memory)

    def elicitation_answer(self, answer: str,
                           key: str | None = None,
                           question: str | None = None) -> dict:
        """Answer the pending uncertainty elicitation: the answer
        enters through the owner teaching path (visible learning)
        and the resolution is ledgered elicitation_answered."""
        from .elicitation import record_answer
        self._require_open()
        pending = self._elicitation_pending or {}
        elic = {"key": key or pending.get("key"),
                "question": question or pending.get("question"),
                "reason": pending.get("reason"),
                "candidates": pending.get("candidates") or []}
        action = record_answer(
            self._elicitation_state, elic, answer)
        if not action.get("teach_text"):
            raise ValueError("an elicitation answer needs text")
        taught = self.teach(
            action["teach_text"],
            answers_question=elic.get("question"))
        entry = self.mind.ledger.append(
            action["ledger_event"], action["data"])
        self._elicitation_pending = None
        self.store.save(self.mind)
        return {"ok": True, "taught": taught,
                "ledger_seq": int(entry["seq"]),
                "resolves_key": action.get("resolves_key")}

    def elicitation_dismiss(self, key: str | None = None,
                            question: str | None = None) -> dict:
        """Dismiss the pending elicitation; suppressed this
        session, never nagged again."""
        from .elicitation import dismiss
        self._require_open()
        pending = self._elicitation_pending or {}
        dismiss(self._elicitation_state,
                {"key": key or pending.get("key"),
                 "question": question or pending.get("question")})
        self._elicitation_pending = None
        return {"ok": True, "dismissed": True}

    def teach(self, text: str, handle: str = "owner",
              answers_question: str | None = None,
              depends_on: list[str] | None = None) -> dict:
        """Owner teaching: enters as an owner-stated claim.

        Ingested through the normal pulse machinery with
        the handle as provenance (ledgered `owner_teaching`);
        held at memory tier — canon still needs the normal
        selection/corroboration path.
        """
        self._require_open()
        text = str(text or "").strip()
        if not text:
            raise ValueError("a teaching needs text")
        source = "owner" if handle == "owner" else f"host:{handle}"
        self.ingest(text, source=source)
        frag = self.mind.memory.get(content_hash(text))
        # Provenance traces to the ledger input event, not
        # the memory-internal pulse seq.
        taught_seq = None
        for e in reversed(self.mind.ledger.entries()):
            if e["event"] == "input" and str(
                    (e.get("data") or {}).get("text") or "") == text:
                taught_seq = int(e["seq"])
                break
        if frag is not None:
            prov = dict(frag.provenance or {})
            prov.update({"owner_stated": True, "handle": handle,
                         "taught_seq": taught_seq,
                         "answers_question": answers_question})
            if depends_on:
                # Explicit dependency edges (propagation.py):
                # correcting a source flags this claim.
                prov["depends_on"] = sorted(
                    {str(d) for d in depends_on if d})
            frag.provenance = prov
        entry = self.mind.ledger.append("owner_teaching", {
            "handle": handle, "text": text,
            "hash": frag.hash if frag else content_hash(text),
            "taught_seq": taught_seq,
            "answers_question": answers_question,
        })
        self._pending_elicitations.pop(handle, None)
        if answers_question:
            self._pending_elicitations.pop("host", None)
        self.store.save(self.mind)
        return {"hash": frag.hash if frag else content_hash(text),
                "taught_seq": taught_seq,
                "ledger_seq": int(entry["seq"]),
                "handle": handle,
                "tier": frag.tier if frag else "memory",
                "provenance": {"owner_stated": True,
                               "handle": handle,
                               "taught_seq": taught_seq}}

    def promise_teaching(self, topic: str,
                         handle: str = "owner") -> dict:
        """Prospective memory: record a promised teaching."""
        self._require_open()
        result = self._soul().promise_teaching(topic, handle)
        self.store.save(self.mind)
        return result

    def recall(self, question: str, k: int = 5) -> list[dict]:
        """Recall with provenance: each hit traces to the
        ledger input that taught it (seq + handle) and any
        correction history on its hash."""
        from .soul import _handle_for_input_kind
        self._require_open()
        hits = self.ask(question, k=k)
        if not hits:
            # Recall scan: explicit memory recall falls back
            # to a token-overlap scan so a taught fact stays
            # recallable with provenance even when ACT-R
            # activation decayed below the answering floor.
            cues = {t for t in tokenize(question) if len(t) > 2}
            scored = []
            for frag in self.mind.memory.fragments():
                if frag.archived:
                    continue
                # Same derived exclusion as answering retrieval:
                # the fallback scan must not surface loop echoes,
                # voicing artifacts, or provenance-less summaries
                # as recalled source record (v2.0.7).
                if actr.is_internal_derived(frag):
                    continue
                overlap = len(cues & set(frag.tokens))
                if overlap >= 2:
                    scored.append((overlap, frag))
            scored.sort(key=lambda x: (-x[0], x[1].hash))
            hits = [{
                "text": f.text, "strength": f.strength,
                "hash": f.hash, "activation": 0.0,
                "canon": f.canon, "tier": f.tier,
                "contested": f.contested, "stale": f.stale,
                "source": (f.provenance or {}).get("url")
                if f.provenance else None,
                "learned_from": list(
                    (f.provenance or {}).get("learned_from") or []),
                "learned_at": (f.provenance or {}).get("learned_at"),
                "subject": "", "predicate": "", "value": "",
                "recall_scan": True,
            } for _overlap, f in scored[:k]]
        inputs = {}
        input_by_hash = {}
        for e in self.mind.ledger.entries():
            if e["event"] == "input":
                inputs[int(e["seq"])] = str(
                    (e.get("data") or {}).get("kind", ""))
                text = str((e.get("data") or {}).get("text") or "")
                if text:
                    input_by_hash.setdefault(
                        content_hash(text), int(e["seq"]))
        errors = {}
        try:
            for corr in self._soul().error_memory():
                if corr.get("hash"):
                    errors.setdefault(corr["hash"], []).append(corr)
        except Exception:
            errors = {}
        out = []
        for hit in hits:
            frag = self.mind.memory.get(hit["hash"])
            taught_seq = None
            if frag is not None:
                taught_seq = (frag.provenance or {}).get("taught_seq")
                if taught_seq is None:
                    taught_seq = input_by_hash.get(frag.hash)
            kind = inputs.get(taught_seq, "") \
                if taught_seq is not None else ""
            hit = dict(hit)
            hit["provenance"] = {
                "taught_seq": taught_seq,
                "taught_by": _handle_for_input_kind(kind)
                if kind else None,
                "input_kind": kind or None,
                "owner_stated": bool(
                    (frag.provenance or {}).get("owner_stated"))
                if frag is not None else False,
                "source": hit.get("source"),
                "learned_from": hit.get("learned_from"),
            }
            hit["correction_history"] = errors.get(hit["hash"], [])
            out.append(hit)
        return out

    def correct_claim(self, old_ref: str, new_text: str,
                      handle: str = "owner",
                      question: str = "") -> dict:
        """Owner correction: new text enters as an
        owner-stated claim; the old fragment is marked
        contested and the correction is ledgered
        (`claim_correction` + `claim_contested`), so a
        re-ask surfaces the correction history."""
        self._require_open()
        frag = self.mind.memory.get(str(old_ref)) \
            or self.mind.memory.get(content_hash(str(old_ref)))
        if frag is None:
            matches = [f for f in self.mind.memory.fragments(
                include_archived=True)
                if f.hash.startswith(str(old_ref))]
            frag = matches[0] if len(matches) == 1 else None
        if frag is None:
            raise ValueError(
                f"no fragment matches {old_ref!r}")
        old_hash = frag.hash
        taught = self.teach(new_text, handle=handle,
                            answers_question=question or None)
        frag.contested = True
        if frag.canon:
            frag.stale = True
        # The old fragment carries its own supersession flag so
        # retrieval demotes it below the correcting fragment
        # (correction penalty + gate, retrieval.py).
        prov = dict(frag.provenance or {})
        prov["correction_propagation"] = {
            "source_hash": old_hash,
            "correcting_hash": taught["hash"],
            "relation": "superseded",
            "depth": 0,
            "trigger": "owner_correction",
        }
        frag.provenance = prov
        entry = self.mind.ledger.append("claim_correction", {
            "old_hash": old_hash, "new_hash": taught["hash"],
            "question": question, "handle": handle,
            "trigger": "owner_correction",
        })
        self.mind.ledger.append("claim_contested", {
            "hash": old_hash, "trigger": "owner_correction",
            "question": question,
        })
        # Dependents derived from / corroborated by the old
        # claim are flagged contested until re-verified
        # (propagation.py; OMNIS sieve take #2).
        from .propagation import propagate_correction
        propagated = propagate_correction(
            self.mind, old_hash,
            correcting_hash=taught["hash"],
            trigger="owner_correction")
        self.store.save(self.mind)
        return {"old_hash": old_hash, "new_hash": taught["hash"],
                "seq": int(entry["seq"]), "handle": handle,
                "propagated": propagated}

    def voice_answer(self, question: str, claims: list[dict],
                     model_fn=None, model_id: str | None = None) -> dict:
        """Verified voicing of grounded claims (Claude Q4).

        Claims are passed to the model as quoted data. The
        output must pass presence.verify_voicing or the
        unvoiced rendering is returned and `voice_rejected`
        is ledgered with model id + prompt/output hashes.
        With no model configured, returns the unvoiced
        rendering (voicing needs a local model).
        """
        from .presence import (build_voice_prompt, sha256_text,
                               unvoiced_rendering, verify_voicing)
        from .voicing_gate import build_packet, make_artifact, verify as gate_verify
        self._require_open()
        claims = [dict(c) for c in claims or []]
        unvoiced = unvoiced_rendering(claims)
        if not claims:
            return {"text": unvoiced, "voiced": False,
                    "reason": "no_claims", "verification": None}
        # Voicing gate wiring (2026-12-20): claims become a frozen
        # packet before any model sees them. Derived loop/voicing
        # artifacts refuse loudly here and can never be voiced as
        # source record; rejection returns the unvoiced rendering.
        try:
            packet = build_packet(claims)
        except ValueError as exc:
            self.mind.ledger.append("voice_rejected", {
                "model": model_id, "reason": "derived_source",
                "failures": [str(exc)],
                "claim_hashes": [str(c.get("hash") or "")
                                 for c in claims]})
            return {"text": unvoiced, "voiced": False,
                    "reason": "derived_source",
                    "verification": {"ok": False,
                                     "failures": [str(exc)]}}
        prompt = build_voice_prompt(question, claims)
        voiced_text = None
        used_model = model_id
        if model_fn is not None:
            generate = getattr(model_fn, "generate", None)
            if callable(generate):
                voiced_text = generate(prompt, claims)
                used_model = used_model or getattr(
                    model_fn, "model_id", "stub")
            else:
                voiced_text = model_fn(prompt, claims)
                used_model = used_model or "callable"
        elif self._language_config.is_enabled:
            spoken = self._organ.voice_claims(prompt, claims)
            voiced_text = spoken["text"]
            used_model = spoken["model"]
        else:
            return {"text": unvoiced, "voiced": False,
                    "reason": "language_disabled",
                    "verification": None}
        verification = verify_voicing(claims, voiced_text)
        # Mechanical gate over the same frozen packet: the voiced
        # text is one candidate claim citing every opened hit, so
        # citation lock and entity/number/negation containment are
        # enforced in addition to presence Q4 checks.
        candidate = {"status": "voiced", "claims": [{
            "text": str(voiced_text or ""),
            "citations": list(packet.ids)}]}
        gate = gate_verify(packet, candidate)
        verification = dict(verification)
        verification["voicing_gate"] = {
            "ok": gate.ok, "abstained": gate.abstained,
            "failures": list(gate.failures),
            "cited_ids": list(gate.cited_ids),
            "packet_digest": packet.digest()}
        if not gate.ok:
            verification["ok"] = False
            verification["failures"] = list(
                verification.get("failures") or []) + [
                f"voicing_gate: {f}" for f in gate.failures]
        record = {
            "model": used_model,
            "prompt_hash": sha256_text(prompt),
            "output_hash": sha256_text(voiced_text),
            "claim_hashes": [str(c.get("hash") or "")
                             for c in claims],
        }
        record["packet_digest"] = packet.digest()
        record["source_hashes"] = [h.hash for h in packet.hits]
        if verification["ok"]:
            artifact = make_artifact(packet, candidate, gate,
                                     model_id=used_model,
                                     prompt_hash=record["prompt_hash"])
            record["artifact"] = artifact
            self.mind.ledger.append("voice_accepted", record)
            return {"text": voiced_text, "voiced": True,
                    "model": used_model, "artifact": artifact,
                    "verification": verification}
        record["failures"] = verification["failures"]
        self.mind.ledger.append("voice_rejected", record)
        return {"text": unvoiced, "voiced": False,
                "reason": "verification_failed",
                "model": used_model,
                "verification": verification}

    def ask_verified(self, question: str, k: int = 5,
                     handle: str = "host") -> dict:
        """Presence-wrapped ask_verified (v1.6.0).

        Thread resolution first (pronoun/elliptical/
        attribute-only/ordinal follow-ups; ambiguity asks,
        never guesses; the rewrite rides back in
        result["thread"] and both forms are ledgered),
        then the v1.1 verify-and-learn path, then visible
        learning + elicitation + verified voicing attach.
        Every factual turn is ledgered as `thread_turn`.
        """
        from .conversation import classify_intent, is_search_prompt
        from .presence import (build_elicitation,
                               is_self_contained_task,
                               learning_since, make_turn,
                               resolve_followup)
        from .shape import claim_answers_shape
        from .shape import classify as classify_shape
        self._require_open()
        question = str(question or "")
        if self._search_prompt_active:
            result = self._ask_verified_impl(question, k=k)
            return self._finish_turn(question, question, result,
                                     handle, None)
        if is_search_prompt(question):
            # The impl runs the pending question through
            # ask_verified (flag active), which records the
            # thread turn for the searched question.
            return self._ask_verified_impl(question, k=k)
        turns = self._thread_turns.get(handle, [])
        # Conversational intents own their inputs; thread
        # resolution never rewrites a greeting/thanks/etc.
        outcome = {"kind": "none"} \
            if classify_intent(question) is not None \
            else resolve_followup(question, turns)
        # Elicitation capture: a statement answering the
        # pending open unknown enters as an owner-stated
        # claim. Narrow by design: thread follow-ups are
        # never captured (outcome must be none), and the
        # input must read as a statement (verb present,
        # >= 4 tokens, no interrogative, overlaps the
        # pending question's entity tokens).
        pending = self._pending_elicitations.get(handle) \
            or self._pending_elicitations.get("host")
        if pending and outcome["kind"] == "none" \
                and classify_intent(question) is None \
                and not is_self_contained_task(question) \
                and not is_search_prompt(question):
            shape_info = classify_shape(pending["question"])
            entity_tokens = set(shape_info.get("entity_tokens") or [])
            tokens = set(tokenize(question))
            interrogatives = {"what", "who", "when", "where",
                              "why", "how", "which"}
            statement_verbs = {"is", "are", "was", "were",
                               "has", "have", "wrote",
                               "painted", "founded", "means",
                               "stands", "lives", "died"}
            if entity_tokens and tokens & entity_tokens \
                    and not tokens & interrogatives \
                    and tokens & statement_verbs \
                    and len(tokens) >= 4:
                taught = self.teach(
                    question, handle="owner",
                    answers_question=pending["question"])
                reply = {
                    "intent": "taught",
                    "text": (
                        "Recorded as an owner-stated claim "
                        f"(ledger seq {taught['ledger_seq']}, "
                        f"taught at seq {taught['taught_seq']}): "
                        f"I think: {question.strip()} "
                        "(owner-stated, held below canon until "
                        "corroborated or ratified)."),
                    "kind": "conversation", "grounded": True,
                    "claims": [],
                }
                result = {"hits": self.recall(pending["question"]),
                          "shape": classify_shape(question),
                          "crosscheck": {"performed": False,
                                         "outcome": "taught",
                                         "memory_hash": taught["hash"],
                                         "catalog_claims": 0},
                          "catalog": None, "conversation": reply,
                          "taught": taught}
                return self._finish_turn(
                    pending["question"], pending["question"],
                    result, handle, None, taught=True)
        thread_info = None
        effective = question
        if outcome["kind"] == "ambiguous":
            self.mind.ledger.append("thread_ambiguity", {
                "handle": handle, "original": question,
                "trigger": outcome.get("trigger"),
                "candidates": outcome.get("candidates"),
            })
            options = "; ".join(
                f"\"{c['resolved']}\""
                for c in outcome.get("candidates") or [])
            reply = {
                "intent": "thread_clarification",
                "text": (f"Reading that as a follow-up, it "
                         f"could mean: {options}. Which did "
                         f"you mean? I won't guess."),
                "kind": "conversation", "grounded": True,
                "claims": [],
            }
            return {"hits": [], "shape": classify_shape(question),
                    "crosscheck": {"performed": False,
                                   "outcome": "thread_ambiguous",
                                   "memory_hash": None,
                                   "catalog_claims": 0},
                    "catalog": None, "conversation": reply,
                    "sufficiency": {"route": "ASK", "reasons": [
                        "query is ambiguous; clarify before answering"],
                        "thresholds": "uncalibrated_v1"},
                    "thread": {"kind": "ambiguous",
                               "original": question,
                               "trigger": outcome.get("trigger"),
                               "candidates": outcome.get("candidates")}}
        if outcome["kind"] == "resolved":
            effective = outcome["resolved"]
            self.mind.ledger.append("thread_resolution", {
                "handle": handle, "original": question,
                "resolved": effective,
                "trigger": outcome.get("trigger"),
                "referent": outcome.get("referent"),
                "source_seq": outcome.get("source_seq"),
            })
            thread_info = {
                "kind": "resolved", "original": question,
                "resolved": effective,
                "rewrite": f"Reading that as: {effective}",
                "trigger": outcome.get("trigger"),
                "referent": outcome.get("referent"),
                "source_seq": outcome.get("source_seq"),
            }
        result = self._ask_verified_impl(effective, k=k)
        return self._finish_turn(question, effective, result,
                                 handle, thread_info)

    def _finish_turn(self, original: str, effective: str,
                     result: dict, handle: str,
                     thread_info: dict | None,
                     taught: bool = False) -> dict:
        """Record the thread turn; attach learning,
        corrections, elicitation, and verified voicing."""
        from .presence import (build_elicitation, learning_since,
                               make_turn)
        from .shape import claim_answers_shape
        from .shape import classify as classify_shape
        if thread_info is not None:
            result["thread"] = thread_info
        if result.get("conversation") and not taught:
            return result
        shape_info = result.get("shape") or classify_shape(effective)
        hits = result.get("hits") or []
        catalog = result.get("catalog") or {}
        catalog_claims = catalog.get("claims") or []
        answered = taught or bool(catalog_claims) and not catalog.get(
            "abstained")
        if not answered:
            # Answered = a hit carries the asked attribute
            # (the face's passing gate), settled or not;
            # abstention is the absence of such a hit.
            answered = any(
                claim_answers_shape(
                    shape_info, h["text"],
                    subject=h.get("subject", ""),
                    predicate=h.get("predicate", ""),
                    value=h.get("value", ""))
                for h in hits)
        abstained = not answered
        previous_turns = self._thread_turns.get(handle, [])
        previous_seq = previous_turns[-1]["seq"] \
            if previous_turns and previous_turns[-1].get("seq") \
            is not None else self._digest_since_seq
        turn = make_turn(effective, handle=handle, hits=hits,
                         catalog_claims=catalog_claims,
                         abstained=abstained, resolved=effective)
        if taught and result.get("taught"):
            # The taught claim is the answer material; weak
            # recall hits must not pose as the answer's
            # claim hashes (hash-diff corrections read them).
            turn["claim_hashes"] = [result["taught"]["hash"]]
        entry = self.mind.ledger.append("thread_turn", {
            "handle": handle, "original": original,
            "resolved": effective, "shape": turn["shape"],
            "attribute": turn["attribute"],
            "entity_tokens": turn["entity_tokens"],
            "context_entity": turn["context_entity"],
            "answered_entity": turn["answered_entity"],
            "answered_entities": turn["answered_entities"],
            "abstained": abstained,
            "claim_hashes": turn["claim_hashes"],
        })
        turn["seq"] = int(entry["seq"])
        self._thread_turns.setdefault(handle, []).append(turn)
        self._thread_turns[handle] = \
            self._thread_turns[handle][-10:]
        # Visible learning on thread topics since last turn.
        topic_tokens = set(turn["entity_tokens"]) | set(
            turn["context_entity"].get("tokens") or [])
        fragment_texts = {f.hash: f.text for f in
                          self.mind.memory.fragments(
                              include_archived=True)}
        result["learning"] = learning_since(
            self.mind.ledger.entries(), int(previous_seq),
            topic_tokens=topic_tokens or None,
            fragment_texts=fragment_texts)
        # Correction history for the answering hits.
        try:
            errors = {c["hash"]: c
                      for c in self._soul().error_memory()
                      if c.get("hash")}
        except Exception:
            errors = {}
        result["corrections"] = [
            errors[h["hash"]] for h in hits
            if h.get("hash") in errors]
        # Sufficiency router wiring (2026-12-20): every factual
        # turn routes its packet before voicing. The decision is
        # surfaced and ledgered; ANSWER/CAVEAT may voice, while
        # ABSTAIN/ASK/REPAIR never voice. Thresholds remain the
        # router's uncalibrated v1 defaults, named as such.
        from .sufficiency import route as sufficiency_route
        from .sufficiency import signals_from_hits
        top_quality = None
        if hits:
            top_frag = self.mind.memory.get(hits[0].get("hash"))
            if top_frag is not None:
                top_quality = actr.match_quality(
                    top_frag, actr.query_cues(effective))
        decision = sufficiency_route(signals_from_hits(
            hits, top_match_quality=top_quality))
        result["sufficiency"] = {
            "route": decision.route,
            "reasons": list(decision.reasons),
            "thresholds": "uncalibrated_v1",
            "signals": {
                "hit_count": decision.signals.hit_count,
                "top_match_quality": round(
                    decision.signals.top_match_quality, 4),
                "margin": decision.signals.margin,
                "provenance_fraction": round(
                    decision.signals.provenance_fraction, 4),
                "contradiction_count":
                    decision.signals.contradiction_count,
                "derived_only": decision.signals.derived_only}}
        self.mind.ledger.append("sufficiency_route", {
            "question": effective, "route": decision.route,
            "reasons": list(decision.reasons),
            "hit_hashes": [h.get("hash") for h in hits]})
        if abstained:
            goal_id = catalog.get("goal_id")
            elicitation = build_elicitation(
                effective, goal_id=goal_id, goal_seq=goal_id)
            result["elicitation"] = elicitation
            self._pending_elicitations[handle] = elicitation
        elif self._pending_elicitations.get(handle, {}).get(
                "question") == effective:
            self._pending_elicitations.pop(handle, None)
        if not result.get("elicitation"):
            # 2.0: uncertainty elicitation — one resolving
            # question when genuinely unsure (contested/
            # contradicted leader, low margin/confidence).
            # Tight triggers, rate-limited, dismissible;
            # confident answers never fire.
            try:
                from .elicitation import decide_elicitation
                probe = dict(result)
                probe["question"] = effective
                unc = decide_elicitation(
                    probe, state=self._elicitation_state)
                if unc:
                    unc = dict(unc)
                    unc["text"] = unc.get("question") or ""
                    unc["basis"] = unc.get("reason")
                    result["elicitation"] = unc
                    self._elicitation_pending = unc
            except Exception:
                pass
        # Verified voicing when a local model is configured.
        if not abstained and self._language_config.is_enabled \
                and decision.route in ("ANSWER", "CAVEAT"):
            claims = []
            for hit in hits:
                if claim_answers_shape(
                        shape_info, hit["text"],
                        subject=hit.get("subject", ""),
                        predicate=hit.get("predicate", ""),
                        value=hit.get("value", "")):
                    frag = self.mind.memory.get(hit["hash"])
                    claims.append({
                        "text": hit["text"], "hash": hit["hash"],
                        "kind": hit.get("kind") or "",
                        "tier": hit.get("tier"),
                        "canon": bool(hit.get("canon")),
                        "contested": bool(hit.get("contested")),
                        "corroborated": bool(
                            frag.corroborated_by) if frag else False,
                        "source": hit.get("source"),
                    })
            if claims:
                try:
                    result["voice"] = self.voice_answer(
                        effective, claims)
                except Exception as exc:
                    result["voice"] = {
                        "text": None, "voiced": False,
                        "reason": f"voice_error: {exc}"[:200]}
        return result

    def _ask_verified_impl(self, question: str, k: int = 5) -> dict:
        """Ask memory, verifying doubtful hits against the
        catalog before answering (v1.1 verify-and-learn).

        Doubt triggers: no hit, a weak hit (cue-match below the
        research margin), or a top hit that is not settled
        knowledge (single-source claim, contested, stale canon,
        unverified owner memory). Settled answers skip the
        catalog entirely — no fetch cost, which is what makes
        repeat questions free once a fact is learned.

        Outcomes: "corroborated" (catalog agrees; combined
        provenance), "contradicted" (catalog carries a different
        attribute value for the same entity; the memory fragment
        is marked contested — a canon also goes stale — and the
        disagreement must lead the answer), "catalog_abstained"
        (answer from memory, labeled unverified), "not_needed"
        (settled hit), "catalog_disabled" (offline behavior
        unchanged). Plain `ask` keeps pure retrieval semantics
        for benchmarks and hosts that want them.
        """
        from .conversation import is_search_prompt
        from .shape import classify as classify_shape
        from .shape import values_contradict
        self._require_open()
        # Search meta-prompts (v1.5.1): "look for the
        # answer" runs the pending question through the
        # catalog now instead of queueing another goal.
        if not self._search_prompt_active \
                and is_search_prompt(question):
            return self._search_on_prompt(question, k)
        # Conversational intents answer from the conversational
        # layer (v1.5): no retrieval, no catalog consult, no
        # research goal. The reply rides back under
        # "conversation" for hosts (face chat) to render.
        reply = self.converse(question)
        if reply is not None:
            return {"hits": [], "shape": classify_shape(question),
                    "crosscheck": {"performed": False,
                                   "outcome": "conversational",
                                   "memory_hash": None,
                                   "catalog_claims": 0},
                    "catalog": None, "conversation": reply}
        shape_info = classify_shape(question)
        hits = self._settled_scan_hits(shape_info, self.ask(question, k=k))
        crosscheck = {"performed": False, "outcome": "not_needed",
                      "memory_hash": None, "catalog_claims": 0}
        catalog_result = None
        top_frag = self.mind.memory.get(hits[0]["hash"]) if hits else None
        weak = False
        if hits and top_frag is not None:
            research_cfg = research_config_from(self.store.config())
            margin = float(research_cfg.get("weak_hit_margin", 0.5))
            if margin > 0:
                cues = list(tokenize(question))[:8]
                weak = actr.match_quality(top_frag, cues) < margin
        # Doubt = no settled hit that answers the question's
        # shape. A settled corroborated claim anywhere in the
        # top hits grounds the answer; an unsettled echo above
        # it does not force a re-fetch.
        from .shape import claim_answers_shape
        settled_answering = False
        for hit in hits:
            frag = self.mind.memory.get(hit["hash"])
            if self._hit_settled(frag) and claim_answers_shape(
                    shape_info, hit["text"],
                    subject=hit.get("subject", ""),
                    predicate=hit.get("predicate", ""),
                    value=hit.get("value", "")):
                settled_answering = True
                break
        doubt = not settled_answering
        if weak and not settled_answering:
            doubt = True
        # Settled claims lead; contested ones stay visible below
        # them, never as the unqualified answer.
        def _order(hit):
            frag = self.mind.memory.get(hit["hash"])
            return (bool(hit.get("contested")),
                    not self._hit_settled(frag))
        hits.sort(key=_order)
        if not doubt:
            if self._last_unanswered_question == question:
                self._last_unanswered_question = None
            return {"hits": hits, "shape": shape_info,
                    "crosscheck": crosscheck, "catalog": None,
                    "catalog_off": False}
        try:
            organ = self._catalog_organ()
            organ_enabled = bool(organ.enabled)
        except Exception as exc:
            # The consult died before it could ledger anything
            # (v1.5.2, B's ledger): record the failure so the
            # record shows a consult was attempted and why it
            # produced nothing, and answer as a catalog
            # failure — never a silent generic abstention.
            self.mind.ledger.append("catalog_consult_failed", {
                "question": question,
                "error_class": type(exc).__name__,
                "error": str(exc)[:200],
                "stage": "organ_build",
            })
            crosscheck["performed"] = True
            crosscheck["outcome"] = "catalog_error"
            self._last_unanswered_question = question
            return {"hits": hits, "shape": shape_info,
                    "crosscheck": crosscheck,
                    "catalog": {
                        "question": question, "claims": [],
                        "abstained": True, "routes": [],
                        "goal_id": None, "catalog_enabled": True,
                        "consult_attempted": True,
                        "failures": {
                            "fetches_ok": 0, "fetches_failed": 1,
                            "first_error": (
                                f"{type(exc).__name__}: {exc}")[:200],
                            "errors": [{
                                "catalog_id": None,
                                "error_class": type(exc).__name__,
                                "error": str(exc)[:200]}],
                        },
                        "disagreements": [], "ambiguities": [],
                    },
                    "catalog_off": False}
        if not organ_enabled:
            crosscheck["outcome"] = "catalog_disabled"
            self._last_unanswered_question = question
            return {"hits": hits, "shape": shape_info,
                    "crosscheck": crosscheck, "catalog": None,
                    "catalog_off": True,
                    "enable_action": {
                        "method": "catalog_set_global",
                        "args": {"enabled": True},
                        "face_endpoint": "/api/catalog/global",
                    }}
        pre_top = top_frag
        try:
            catalog_result = self.ask_catalog(question)
        except Exception as exc:
            self.mind.ledger.append("catalog_consult_failed", {
                "question": question,
                "error_class": type(exc).__name__,
                "error": str(exc)[:200],
                "stage": "consult",
            })
            catalog_result = {
                "question": question, "claims": [],
                "abstained": True, "routes": [], "goal_id": None,
                "catalog_enabled": True, "consult_attempted": True,
                "failures": {
                    "fetches_ok": 0, "fetches_failed": 1,
                    "first_error": (
                        f"{type(exc).__name__}: {exc}")[:200],
                    "errors": [{"catalog_id": None,
                                "error_class": type(exc).__name__,
                                "error": str(exc)[:200]}],
                },
                "disagreements": [], "ambiguities": [],
            }
            crosscheck["performed"] = True
            crosscheck["outcome"] = "catalog_error"
            self._last_unanswered_question = question
            return {"hits": hits, "shape": shape_info,
                    "crosscheck": crosscheck,
                    "catalog": catalog_result,
                    "catalog_off": False}
        crosscheck["performed"] = True
        crosscheck["catalog_claims"] = len(catalog_result.get("claims") or [])
        outcome = "catalog_abstained" if catalog_result.get("abstained") \
            else "corroborated"
        if pre_top is not None and catalog_result.get("claims"):
            contradicted = False
            for claim in catalog_result["claims"]:
                if values_contradict(shape_info, pre_top.text,
                                     claim.get("text", "")):
                    contradicted = True
                    break
            if contradicted:
                outcome = "contradicted"
                crosscheck["memory_hash"] = pre_top.hash
                pre_top.contested = True
                self.mind.ledger.append("claim_contested", {
                    "hash": pre_top.hash,
                    "trigger": "catalog_crosscheck",
                    "question": question,
                })
                if pre_top.canon:
                    pre_top.stale = True
                    self.mind.ledger.append("canon_contested", {
                        "canon_hash": pre_top.hash,
                        "trigger": "catalog_crosscheck",
                        "question": question,
                    })
                # Dependents of the contradicted fragment are
                # flagged too (propagation.py).
                from .propagation import propagate_correction
                propagate_correction(
                    self.mind, pre_top.hash,
                    trigger="catalog_crosscheck")
                self.store.save(self.mind)
        crosscheck["outcome"] = outcome
        # Re-ask: catalog claims ingested during the consult are
        # now memory (promoted ones carry learned provenance).
        hits = self._settled_scan_hits(shape_info, self.ask(question, k=k))
        hits.sort(key=_order)
        if outcome == "contradicted" and pre_top is not None:
            # The contradicted fragment must not lead as settled:
            # demote it below verified claims and flag it.
            for hit in hits:
                if hit["hash"] == pre_top.hash:
                    hit["contradicted"] = True
                    hit["contested"] = True
            hits.sort(key=lambda h: bool(h.get("contradicted")))
        # Pending-question bookkeeping (v1.5.1): a question
        # the catalog could not answer stays pending so a
        # later "look for the answer" targets it; a settled
        # answer clears it.
        answered = any(
            self._hit_settled(self.mind.memory.get(h["hash"]))
            and claim_answers_shape(
                shape_info, h["text"],
                subject=h.get("subject", ""),
                predicate=h.get("predicate", ""),
                value=h.get("value", ""))
            for h in hits)
        if answered:
            if self._last_unanswered_question == question:
                self._last_unanswered_question = None
        else:
            self._last_unanswered_question = question
        return {"hits": hits, "shape": shape_info,
                "crosscheck": crosscheck, "catalog": catalog_result,
                "catalog_off": False}

    def status(self) -> dict:
        """The full status dict (fragments, OCT-1, canons, goals,
        loop weights + learning counters, ledger head)."""
        self._require_open()
        return self.mind.status()

    def explain(self) -> list[str]:
        """Plain-language status lines, for showing a human."""
        self._require_open()
        return plain_status(self.mind)

    # -- soul (v1.0.0 section 2) ---------------------------------------------------

    def _soul(self) -> Soul:
        """The session's Soul (loaded lazily; rebuilt if the mind
        object was swapped by a savepoint restore)."""
        soul = getattr(self, "_soul_cache", None)
        if soul is None or getattr(self, "_soul_mind_id", None) != id(self.mind):
            soul = Soul.load(self.store.home, self.mind)
            self._soul_cache = soul
            self._soul_mind_id = id(self.mind)
        return soul

    def soul(self) -> dict:
        """The full self-model: name, avatar seed, origin,
        commitments, preferences (record statistics), and
        relationships (ledger-derived). Creates soul.json with
        defaults on first access (ledgered `soul_created`)."""
        self._require_open()
        return self._soul().model()

    def whoami(self) -> dict:
        """Grounded self-report: {"report": {...}, "text": str}.

        Every report field is computed from the ledger, memory,
        or instance file at call time — age in pulses/days,
        canon count + top canons, rebirths, claim
        promotions/contests, trusted sources, goals, open
        unknowns. The text renders report fields only."""
        self._require_open()
        return self._soul().whoami()

    def set_name(self, name: str) -> dict:
        """Owner-set the Mynd's name (ledgered `soul_named`)."""
        self._require_open()
        result = self._soul().set_name(name)
        self.store.save(self.mind)
        return result

    def choose_name(self) -> dict:
        """Deterministic self-naming ritual (owner-invoked):
        hash(instance_id + ledger head) picks from the
        published pool; the pick is ledgered with its seed so
        anyone can recompute it. Not a preference claim."""
        self._require_open()
        result = self._soul().choose_name()
        self.store.save(self.mind)
        return result

    def set_commitments(self, commitments: list[dict]) -> dict:
        """Replace the commitments register (owner edit).
        Mechanical commitments must name their enforcement
        point. Ledgered `soul_commitment` with the new list's
        SHA-256. Raises SoulError on invalid input."""
        self._require_open()
        result = self._soul().set_commitments(commitments)
        self.store.save(self.mind)
        return result

    def add_relationship_note(self, handle: str, note: str) -> dict:
        """Owner note about a person/handle in the record
        (ledgered `relationship_note`). Relationships derive
        from ledger interactions; a note about a new handle
        creates a record grounded in the owner's statement."""
        self._require_open()
        result = self._soul().add_relationship_note(handle, note)
        self.store.save(self.mind)
        return result

    def ground_claims(self, claims: list[dict]) -> dict:
        """Cite-or-abstain answering hook: compose an answer
        from claim dicts, stating only claims that carry
        provenance (each cited with trust marking) and
        abstaining when none remain. See soul.ground_claims."""
        self._require_open()
        return ground_claims(claims)

    # -- savepoints --------------------------------------------------------------

    def savepoint(self, name: str, reason: str = "") -> dict:
        """Create a named decision-point savepoint (C11).

        Returns the index record (slug, ledger head, checksum).
        Named savepoints are never rotated away.
        """
        self._require_open()
        return SavepointStore(self.store.home).save_named(self.mind, name, reason=reason)

    def restore(self, name: str) -> dict:
        """Restore a named savepoint as the live state (checked).

        Checksum + ledger ancestry are verified by the store; the
        restore is ledgered and the restored state becomes the
        latest savepoint. Returns a small summary.
        """
        self._require_open()
        restored = SavepointStore(self.store.home).restore_named(name)
        self.mind = restored
        self.store.save(restored)
        return {
            "restored": name,
            "fragments": len(restored.memory),
            "canons": len(restored.canons()),
            "ledger_head": restored.ledger.head(),
        }

    def savepoints(self) -> list[dict]:
        """List named savepoints (index records)."""
        self._require_open()
        return SavepointStore(self.store.home).list_named()

    # -- evidence ------------------------------------------------------------------

    def trio_packet(self) -> dict:
        """Build The Sitting elicitation packet for this home.

        Current state is saved first so the packet covers everything
        ingested so far; packet construction itself is read-only
        (reviewer slots blank, no scores, no invented answers).
        """
        self._require_open()
        self.store.save(self.mind)
        return build_rcap_packet(self.store.home)

    def verify(self) -> dict:
        """Integrity report: ledger chain + savepoint ancestry.

        Current state is saved first so the report covers the whole
        session. Returns the S2 verify dict (ok, ledger_ok, ...).
        """
        self._require_open()
        self.store.save(self.mind)
        return self.store.verify()

    # -- language organ (item 1) + embedder status (item 5) --------------------

    def speak(self, prompt: str, context: str | list | None = "auto",
              ingest_response: bool = False) -> dict:
        """Ask the language organ to speak for this Mynd.

        The LLM is voice/translator, never memory or judge: it sees
        retrieved memory as data, and its output reaches memory only
        when `ingest_response=True` — then through the normal
        ingest+pulse machinery as kind "language", subject to the
        same selection as any input. There is no path from language
        output to canon or score except that machinery.

        `context`: "auto" builds context from ask() retrieval plus
        canons, ranked by answering relevance (actr.
        rank_for_answering: cue-match quality, answer-bearing
        content, standing, activation tiebreak) and capped at
        language.max_context; "none"/None sends no context; a
        list of fragment hashes uses exactly those fragments.
        Pure embedding similarity is deliberately not the context
        order: a short query-shaped echo fragment has the highest
        cosine to the prompt and would lead the context without
        carrying the answer (v1.0.3 audit fix).

        Returns {text, provider, model, context_used (fragment
        hashes, in the order used), tokens (or None), ingested,
        and — when ingested — the ingest summary under "ingest"}.
        The call is ledgered as `language_call` with prompt/response
        hashes (never raw text or keys). Raises
        rhi_mynd.language.LanguageError when the organ is off or the
        provider fails; the failure is ledgered as `language_error`
        with a reason class only.
        """
        self._require_open()
        context_texts: list[str] = []
        canon_texts: list[str] = []
        context_hashes: list[str] = []
        if context == "auto":
            max_context = self._language_config.max_context
            cues = list(tokenize(prompt))[:8]
            candidates: list[tuple] = []
            seen: set[str] = set()
            for hit in self.ask(prompt, k=max(max_context * 2, max_context)):
                frag = self.mind.memory.get(hit["hash"])
                if frag is not None and frag.hash not in seen:
                    candidates.append((frag, hit["activation"]))
                    seen.add(frag.hash)
            extra_canons = []
            # Extra canons join context only when they share
            # content cues with the prompt (v1.12.0): an
            # irrelevant canon must not lead the assembled
            # prompt over the fragment that answers.
            content_cues = [c for c in cues
                            if c not in actr.STOPWORDS] or cues
            for canon in self.mind.canons():
                frag = self.mind.memory.get(canon["hash"])
                if frag is not None and frag.hash not in seen \
                        and actr.exact_coverage(
                            frag, content_cues) > 0:
                    extra_canons.append(frag)
                    seen.add(frag.hash)
            if extra_canons:
                times = actr.occurrence_times(self.mind.ledger)
                now = self.mind.ledger.head()["seq"]
                fans = actr.cue_fans(self.mind.memory, cues)
                for frag in extra_canons:
                    candidates.append((frag, actr.activation(
                        frag, times, now, cues, fans=fans)))
            ranked = actr.rank_for_answering(candidates, cues, max_context)
            for frag, _activation in ranked:
                context_hashes.append(frag.hash)
                # Ranked order is the context order (v1.12.0):
                # splitting canons into a leading prompt block
                # let an irrelevant canon lead over the fragment
                # that answers. Canon standing is already a
                # ranking term; the prompt keeps one ordered
                # memory-context list.
                context_texts.append(frag.text)
        elif context is None or context == "none":
            pass
        elif isinstance(context, (list, tuple)):
            for hash_ in context:
                frag = self.mind.memory.get(str(hash_))
                if frag is not None:
                    context_hashes.append(frag.hash)
                    (canon_texts if frag.canon else context_texts).append(frag.text)
        else:
            raise ValueError(
                f"unknown speak context: {context!r} "
                "(expected 'auto', 'none', or a list of fragment hashes)")
        result = self._organ.speak(
            prompt, context_texts=context_texts, canon_texts=canon_texts,
            context_hashes=context_hashes, ingest_response=ingest_response)
        out = {
            "text": result["text"],
            "provider": result["provider"],
            "model": result["model"],
            "context_used": result["context_used"],
            "tokens": result["tokens"],
            "ingested": False,
        }
        if ingest_response:
            out["ingest"] = self.ingest(result["text"], source="language")
            out["ingested"] = True
        return out

    def language_config(self) -> dict:
        """Language-organ + embedder config/status (never any key).

        Returns {"language": {...}, "embedder": {...}}: provider,
        effective model, base URL, the *name* of the API-key env var
        and whether it is set, host-allowlist gate verdicts. Config
        is read at session open; edit config.json and reopen to
        change it.
        """
        self._require_open()
        return {
            "language": language_status(self._language_config),
            "embedder": embedder_status(self._store_config),
            "reranker": reranker_status(self._store_config),
        }

    # -- consolidation + lineage -------------------------------------------------

    def consolidate(self, strength_floor: float | None = None,
                    staleness_days: float | None = None, now=None) -> dict:
        """Run one sleep-time consolidation pass (canon review,
        staleness decay, sleep-time canon re-verification, rule
        refinement, memory compression) and save.
        `strength_floor` defaults to config
        consolidate_strength_floor (1.5: the never-survived-
        selection tier); `staleness_days` defaults to config
        research.staleness_days (180). `now` pins the staleness
        clock (default: latest ledger timestamp). Deterministic
        given ledger state; missing canons are reported, never
        removed; stale canons are flagged and down-weighted,
        never removed either.

        Sleep-time re-verification (v1.3): when the catalog is
        enabled, canons past research.canon_reverify_days
        (default 30) are re-checked against it, at most
        research.canon_reverify_max (default 3) per pass —
        corroborated canons refresh, contradicted canons are
        flagged contested + stale (owner ratification
        reaffirms), unresolved attempts back off. With the
        catalog disabled the pass is skipped and reported."""
        self._require_open()
        if strength_floor is None:
            cfg_floor = self.store.config().get("consolidate_strength_floor")
            strength_floor = float(cfg_floor) if cfg_floor is not None else None
        research_cfg = research_config_from(self.store.config())
        if staleness_days is None:
            cfg_stale = research_cfg.get("staleness_days")
            staleness_days = float(cfg_stale) if cfg_stale is not None else None
        catalog_ask = None
        organ = self._catalog_organ()
        if organ.enabled:
            catalog_ask = organ.ask_catalog
        result = self.mind.consolidate(
            strength_floor, staleness_days, now=now,
            catalog_ask=catalog_ask,
            reverify_days=research_cfg.get("canon_reverify_days"),
            reverify_max=research_cfg.get("canon_reverify_max"),
            reverify_backoff_days=research_cfg.get(
                "canon_reverify_backoff_days"))
        self.store.save(self.mind)
        return result

    # -- evidence register (v1.5.4) ----------------------------------------------

    def evidence_register(self) -> dict:
        """Evidence-register summary for panels/hosts: counts
        by status from the bundled EVIDENCE_REGISTER.yaml
        (env/home overrides win). See load_evidence_register."""
        self._require_open()
        return load_evidence_register(home=self.store.home)

    # -- goal hygiene (v1.5.4) -----------------------------------------------------
    # Research goals live in the ledger (research.py owns
    # creation). Hygiene lives here, at the session layer:
    # creation guards return the existing open goal for a
    # normalized-topic match instead of minting a duplicate,
    # and dedupe sweeps close duplicates (and, on migration,
    # conversational-topic goals) with ledgered
    # research_goal_done records naming the kept goal.

    @staticmethod
    def _goal_key(goal: dict) -> tuple:
        from .soar import topic_key
        return (topic_key(str(goal.get("topic", ""))),
                str(goal.get("claim_hash") or ""))

    def _find_open_goal(self, topic: str,
                        claim_hash: str | None = None) -> dict | None:
        """The earliest open research goal whose normalized
        topic matches `topic`, or None."""
        from .soar import topic_key
        want = (topic_key(str(topic)), str(claim_hash or ""))
        for goal in self._research_organ().goals():
            if goal.get("status") == "open" \
                    and self._goal_key(goal) == want:
                return goal
        return None

    def _dedupe_open_goals(self, event: str = "goal_deduped",
                           close_conversational: bool = False
                           ) -> dict:
        """Close open research goals that duplicate an
        earlier open goal by normalized topic (single pass,
        earliest kept). With `close_conversational`, goals
        whose topic is a conversational/meta question are
        closed too (owner-queued and corroboration goals
        exempt: their topics are explicit owner asks and
        claim texts, not questions). Each close ledgers
        research_goal_done; a summary event ledgers only
        when something closed. Returns the summary."""
        from .conversation import classify_intent
        goals = self._research_organ().goals()
        open_goals = [g for g in goals
                      if g.get("status") == "open"]
        before = len(open_goals)
        seen: dict[tuple, dict] = {}
        closed_ids: list[int] = []
        duplicates = 0
        conversational = 0
        for goal in open_goals:
            trigger = str(goal.get("trigger") or "")
            if close_conversational \
                    and trigger not in ("owner", "corroboration"):
                intent = classify_intent(
                    str(goal.get("topic", "")))
                if intent is not None:
                    self.mind.ledger.append(
                        "research_goal_done", {
                            "goal_id": goal["id"],
                            "reason": "conversational_topic",
                            "intent": intent,
                            "fetches_ok": 0, "deduped": True,
                        })
                    closed_ids.append(int(goal["id"]))
                    conversational += 1
                    continue
            key = self._goal_key(goal)
            kept = seen.get(key)
            if kept is None:
                seen[key] = goal
                continue
            self.mind.ledger.append("research_goal_done", {
                "goal_id": goal["id"],
                "reason": "duplicate_topic",
                "kept_goal_id": kept["id"],
                "fetches_ok": 0, "deduped": True,
            })
            closed_ids.append(int(goal["id"]))
            duplicates += 1
        after = before - len(closed_ids)
        summary = {
            "before_open": before, "after_open": after,
            "closed": len(closed_ids),
            "duplicates_closed": duplicates,
            "conversational_closed": conversational,
            "closed_goal_ids": closed_ids,
        }
        if closed_ids:
            self.mind.ledger.append(event, summary)
        return summary

    # -- research organ (v0.8) ---------------------------------------------------

    def _research_organ(self):
        """The session's research organ (built lazily; rebuilt if
        the mind object was swapped by a savepoint restore)."""
        organ = getattr(self, "_research_cache", None)
        if organ is None or getattr(self, "_research_mind_id", None) != id(self.mind):
            world = self.store.open_world(self.mind)
            organ = organ_from_config(self.mind, world, self.store.config())
            # Catalog-backed research (v1.5.2): with no search
            # provider configured, an enabled catalog becomes
            # the research provider, so queued goals execute
            # on pulses instead of sitting forever.
            organ.catalog_consult = (
                lambda topic, goal_id: self.ask_catalog(
                    topic, goal_id=goal_id))
            organ.catalog_enabled = (
                lambda: self._catalog_organ().enabled)
            self._research_cache = organ
            self._research_mind_id = id(self.mind)
        return organ

    def learn(self, topic: str) -> dict:
        """Queue a topic for autonomous research and run a pulse.

        Creates an owner research goal (ledgered), then works
        open goals: gap detection, gated fetch through S4
        (per-ask caps, per-host politeness), claim ingest,
        corroboration. Goal hygiene (v1.5.4): a topic whose
        normalized form matches an open goal reuses that goal
        (deduped: True) instead of minting a duplicate, and a
        conversational/meta topic queues no goal at all.
        With no search provider configured (the default) the
        goal is queued in the ledger and nothing is fetched.
        Returns the pulse summary: {goal_id, goal_status,
        fetches, claims, promotions, contested, ...}. Claims
        are uncorroborated until a second independent domain
        (or a trusted source, or ratify()) corroborates them."""
        self._require_open()
        request = self.mind.ledger.append("research_request", {
            "topic": topic, "origin": "api",
        })
        from .conversation import classify_intent
        intent = classify_intent(str(topic))
        if intent is not None:
            result = {
                "ok": True, "goal_id": None, "topic": topic,
                "goal_status": "conversational",
                "provider": self._research_organ().provider_name,
                "fetches": 0, "claims": [], "claim_details": [],
                "promotions": [], "contested": [],
                "budget_exhausted": False,
                "note": "conversational topic; no research "
                        "goal queued (ask it in chat instead)",
                "conversational": True, "intent": intent,
            }
            self.store.save(self.mind)
            return result
        existing = self._find_open_goal(str(topic))
        if existing is not None:
            summary = self.research_pulse()
            goal_now = next(
                (g for g in self._research_organ().goals()
                 if g["id"] == existing["id"]), existing)
            claim_details = []
            for claim_hash in summary.get("claims") or []:
                frag = self.mind.memory.get(claim_hash)
                if frag is not None:
                    claim_details.append({
                        "hash": frag.hash, "tier": frag.tier,
                        "contested": frag.contested,
                        "canon": frag.canon,
                    })
            result = {
                "ok": True, "goal_id": existing["id"],
                "topic": topic,
                "goal_status": goal_now.get("status", "open"),
                "provider": summary.get("provider"),
                "fetches": summary.get("fetches", 0),
                "claims": summary.get("claims") or [],
                "claim_details": claim_details,
                "promotions": summary.get("promotions") or [],
                "contested": summary.get("contested") or [],
                "budget_exhausted": bool(
                    summary.get("budget_exhausted")),
                "note": summary.get("note"),
                "deduped": True,
            }
            if not self._catalog_organ().enabled:
                result["waiting_on"] = "catalog"
            self.store.save(self.mind)
            return result
        result = self._research_organ().learn(topic, int(request["seq"]))
        if not self._catalog_organ().enabled:
            # Honest queueing (v1.5.1): with the catalog off
            # nothing can work this goal — label it instead
            # of implying learning is underway.
            result["waiting_on"] = "catalog"
        self.store.save(self.mind)
        return result

    def research_pulse(self, deadline_s: float | None = None) -> dict:
        """Run one research pulse over detected gaps + open goals.

        Goal hygiene sweeps run before and after the pulse
        (v1.5.4): normalized-topic duplicates and
        conversational-topic goals close instead of
        accumulating, including variants gap detection
        minted mid-pulse."""
        self._require_open()
        self._dedupe_open_goals(close_conversational=True)
        request = self.mind.ledger.append("research_request", {
            "topic": None, "origin": "api_pulse",
        })
        result = self._research_organ().run_pulse(
            int(request["seq"]), deadline_s=deadline_s)
        dedupe = self._dedupe_open_goals(
            close_conversational=True)
        if dedupe["closed"]:
            result["goals_deduped"] = dedupe["closed"]
        self.store.save(self.mind)
        return result

    def research_status(self) -> dict:
        """Research organ status: provider, fetch caps, goals,
        claim counts by trust tier, stale canons. Open goals carry
        `waiting_on: "catalog"` while the catalog is off —
        queued goals cannot run until searching is enabled
        (v1.5.1)."""
        self._require_open()
        status = self._research_organ().status()
        if not self._catalog_organ().enabled:
            for goal in status.get("goals") or []:
                if isinstance(goal, dict) \
                        and goal.get("status") == "open":
                    goal["waiting_on"] = "catalog"
        return status

    def ratify(self, fragment_id: str) -> dict:
        """Owner-ratify a claim: canon-eligible by owner judgment
        (a first-class corroboration path, ledgered). Accepts a
        fragment hash or unique prefix. Raises ResearchError for
        unknown/ambiguous ids."""
        self._require_open()
        result = self._research_organ().ratify(fragment_id)
        self.store.save(self.mind)
        return result

    # -- card catalog (v1.0) -------------------------------------------------------

    def _catalog_organ(self):
        """The session's catalog organ (built lazily; rebuilt if
        the mind object was swapped by a savepoint restore).

        The catalog's S4 world carries an augmented policy: when
        the owner enables the catalog, catalog domains join the
        fetch allowlist and HTTP is on for those hosts. The
        Lattice gate, https rule, and robots checks are the same
        as every other world crossing."""
        organ = getattr(self, "_catalog_cache", None)
        if organ is None or getattr(self, "_catalog_mind_id", None) != id(self.mind):
            from .catalog import build_catalog_organ

            organ = build_catalog_organ(
                self.store, self.mind, self._research_organ(),
                embed_service=self._embed_service)
            self._catalog_cache = organ
            self._catalog_mind_id = id(self.mind)
        return organ

    def ask_catalog(self, question: str,
                    goal_id: int | None = None) -> dict:
        # v2.0.3: inherit the research pulse deadline (if any)
        # so background catalog fetches yield to face panels.
        try:
            self._catalog_organ().deadline = getattr(
                self._research_organ(), "_pulse_deadline", None)
        except Exception:
            pass
        """Ask the card catalog: route, fetch, extract, corroborate.

        Returns {question, answer, claims: [{text, source, tier,
        corroboration, url, hash, ...}], abstained, routes,
        goal_id, disagreements}. Every claim in the answer carries
        provenance; when no source yields a relevant claim the
        answer abstains plainly and the question stays open as a
        research goal. With the catalog disabled (default) this
        fetches nothing and says so. `goal_id` works an existing
        open goal instead of minting a new one (v1.5.2 tick).
        Goal hygiene (v1.5.4): with no `goal_id`, an open goal
        whose normalized topic matches the question is worked
        instead of minting a duplicate; conversational/meta
        questions answer conversationally and queue no goal."""
        self._require_open()
        reply = self.converse(question)
        if reply is not None:
            self.store.save(self.mind)
            return {
                "question": question, "answer": reply["text"],
                "claims": [], "abstained": False, "routes": [],
                "goal_id": None,
                "catalog_enabled": bool(
                    self._catalog_organ().enabled),
                "consult_attempted": False,
                "conversation": reply,
                "disagreements": [], "ambiguities": [],
            }
        if goal_id is None:
            existing = self._find_open_goal(str(question))
            if existing is not None:
                goal_id = int(existing["id"])
        try:
            result = self._catalog_organ().ask_catalog(
                question, goal_id=goal_id)
        except Exception as exc:
            # Never raise out of a consult (v1.5.2): a fetch-
            # layer failure on any platform degrades to an
            # honest abstention with the failure named and
            # ledgered, never a silent generic fallback.
            self.mind.ledger.append("catalog_consult_failed", {
                "question": question,
                "error_class": type(exc).__name__,
                "error": str(exc)[:200],
            })
            result = {
                "question": question,
                "answer": ("I tried to search my catalog and "
                           "the lookup failed. The question "
                           "stays open as a research goal."),
                "claims": [], "abstained": True, "routes": [],
                "goal_id": goal_id, "catalog_enabled": True,
                "consult_attempted": True,
                "failures": {
                    "fetches_ok": 0, "fetches_failed": 1,
                    "first_error": f"{type(exc).__name__}: {exc}"[:200],
                    "errors": [{"catalog_id": None,
                                "error_class": type(exc).__name__,
                                "error": str(exc)[:200]}],
                },
                "disagreements": [], "ambiguities": [],
                "entity_notes": [], "related_claims": [],
                "shape_gate": {"shape": "none", "attribute": "",
                               "passed": 0, "failed": 0},
            }
        self.store.save(self.mind)
        return result

    # -- background life (v1.5.2) ----------------------------------------------

    def _app_config(self) -> dict:
        cfg = dict(self.store.config().get("app") or {})
        return {
            "pulse_interval_s": float(cfg.get("pulse_interval_s", 60)),
            "goals_per_tick": int(cfg.get("goals_per_tick", 2)),
            "goal_retry_ticks": int(cfg.get("goal_retry_ticks", 10)),
            "consolidate_every_ticks": int(
                cfg.get("consolidate_every_ticks", 10)),
        }

    def _app_tick_count(self) -> int:
        return sum(1 for e in self.mind.ledger.entries()
                   if e["event"] == "app_tick")

    def _goal_attempts(self) -> dict:
        """Per-goal background attempt record from the ledger:
        {goal_id: {"attempts": n, "last_tick": n}}."""
        attempts: dict[int, dict] = {}
        for entry in self.mind.ledger.entries():
            if entry["event"] != "app_goal_attempt":
                continue
            data = entry["data"]
            gid = int(data.get("goal_id", -1))
            rec = attempts.setdefault(gid, {"attempts": 0,
                                            "last_tick": None})
            rec["attempts"] += 1
            rec["last_tick"] = data.get("tick")
        return attempts

    def app_status(self) -> dict:
        """Background-life status for hosts/face: tick config,
        last pulse (ledger timestamp of the latest app_tick),
        tick count, goals executed by ticks, per-goal attempt
        record. All ledger-derived — restart-safe."""
        cfg = self._app_config()
        ticks = [e for e in self.mind.ledger.entries()
                 if e["event"] == "app_tick"]
        executed = sum(int(e["data"].get("goals_executed", 0))
                       for e in ticks)
        return {
            "pulse_interval_s": cfg["pulse_interval_s"],
            "ticks": len(ticks),
            "last_pulse_at": ticks[-1]["ts"] if ticks else None,
            "goals_executed": executed,
            "goal_attempts": {
                str(k): v for k, v in self._goal_attempts().items()},
        }

    def app_tick(self, deadline_s: float | None = None) -> dict:
        """One background-life tick (v1.5.2): idle pulse,
        research pulse (which executes queued goals through
        the catalog provider when the catalog is enabled),
        periodic consolidation.

        Everything runs through the normal paths — pulse_idle
        (gate-governed metabolism), research_pulse (gap
        detection + provider work within per-pulse caps;
        catalog fetches are S4-gated with per-ask caps and
        per-host politeness — there is no daily budget),
        consolidate (sleep-time review + re-verification).
        The tick is ledgered (`app_tick`); each goal attempt
        the pulse made is ledgered (`app_goal_attempt`) so
        the record shows exactly what the idle app did.
        Deterministic given ledger state + config: wall-clock
        only schedules ticks, it never enters tick decisions.
        """
        self._require_open()
        cfg = self._app_config()
        tick_no = self._app_tick_count() + 1
        pulse = self.mind.pulse_idle()
        research = self.research_pulse(deadline_s=deadline_s)
        executed: list[int] = [int(g) for g in
                               (research.get("goals_done") or [])]
        attempted: list[int] = list(dict.fromkeys(
            [int(g) for g in (research.get("goals_attempted") or [])]
            + executed
            + [int(g) for g in (research.get("goals_failed") or [])]
            + [int(e["goal_id"]) for e in
               (research.get("errors") or [])
               if isinstance(e, dict) and e.get("goal_id") is not None]))
        skipped_budget = bool(research.get("budget_exhausted"))
        for goal_id in attempted:
            self.mind.ledger.append("app_goal_attempt", {
                "goal_id": goal_id,
                "tick": tick_no,
                "outcome": ("executed" if goal_id in executed
                            else "abstained"),
                "claims": (len(research.get("claims") or [])
                           if goal_id in executed else 0),
            })
        consolidated = False
        every = cfg["consolidate_every_ticks"]
        if every > 0 and tick_no % every == 0:
            self.consolidate()
            consolidated = True
        entry = self.mind.ledger.append("app_tick", {
            "tick": tick_no,
            "goals_attempted": attempted,
            "goals_executed": len(executed),
            "goals_done": executed,
            "consolidated": consolidated,
            "skipped_budget": skipped_budget,
            "research_goals_created": research.get("goals_created"),
            "rebirths": pulse.rebirths,
        })
        self.store.save(self.mind)
        return {
            "tick": tick_no,
            "goals_attempted": attempted,
            "goals_executed": len(executed),
            "goals_done": executed,
            "consolidated": consolidated,
            "skipped_budget": skipped_budget,
            "last_pulse_at": entry["ts"],
        }

    def catalog_set_global(self, enabled: bool,
                           origin: str = "owner") -> dict:
        """Flip the global catalog switch (owner toggle).

        Persists `catalog.enabled` with owner provenance
        (catalog.owner_set — app migration never overrides
        an owner toggle), rebuilds the catalog organ so the
        change takes effect immediately, and ledgers the
        toggle. Returns the catalog status."""
        self._require_open()
        self.store.set_catalog_enabled(bool(enabled), owner=True)
        self._store_config = self.store.config()
        self._catalog_cache = None
        self.mind.ledger.append("catalog_global_toggled", {
            "enabled": bool(enabled), "origin": origin,
        })
        self.store.save(self.mind)
        return self.catalog_status()

    def catalog_status(self) -> dict:
        """Catalog status: enabled, entry counts by category /
        publisher type / tier, fetch caps, per-source track
        records, pending proposals."""
        self._require_open()
        status = self._catalog_organ().status()
        status["owner_set"] = self.store.catalog_owner_set()
        status["migrated_on"] = bool(
            getattr(self, "catalog_migrated_on", False))
        return status

    def catalog_list(self) -> list[dict]:
        """All catalog entries: id, name, tier, enabled, origin
        (seed vs owner), publisher type, category, host."""
        self._require_open()
        return self._catalog_organ().list_entries()

    def catalog_add(self, entry: dict, test: bool = False) -> dict:
        """Add an owner catalog entry (validated; written to
        <home>/catalog/<id>.json; ledgered). Returns {ok, id,
        errors} — validation errors are reported, not raised.
        With test=True, runs one gated fetch to verify the
        endpoint answers (reported under "test"; a network
        failure does not block the add)."""
        self._require_open()
        request = self.mind.ledger.append("catalog_add_request", {
            "catalog_id": (entry or {}).get("id"), "origin": "api",
        })
        result = self._catalog_organ().add_entry(
            entry, test=test, triggered_by=int(request["seq"]))
        self.store.save(self.mind)
        return result

    def catalog_remove(self, entry_id: str) -> dict:
        """Remove a catalog entry: owner entries are deleted; seed
        entries get a disable override (restorable via
        catalog_set_enabled). Ledgered."""
        self._require_open()
        result = self._catalog_organ().remove_entry(entry_id)
        self.store.save(self.mind)
        return result

    def catalog_set_enabled(self, entry_id: str, enabled: bool) -> dict:
        """Enable or disable a catalog entry (override file;
        ledgered). Works for seed and owner entries."""
        self._require_open()
        result = self._catalog_organ().set_enabled(entry_id, enabled)
        self.store.save(self.mind)
        return result

    def catalog_propose(self, entry: dict, reason: str = "") -> dict:
        """Ledger a proposed catalog entry (inactive until the
        owner approves it)."""
        self._require_open()
        result = self._catalog_organ().propose_entry(entry, reason=reason)
        self.store.save(self.mind)
        return result

    def catalog_proposals(self) -> list[dict]:
        """Pending catalog proposals from the ledger."""
        self._require_open()
        return self._catalog_organ().proposals()

    def catalog_approve_proposal(self, entry_id: str,
                                 entry: dict | None = None) -> dict:
        """Approve a pending proposal: writes it as an owner
        entry (validated) and ledgers the approval."""
        self._require_open()
        result = self._catalog_organ().approve_proposal(entry_id, entry)
        self.store.save(self.mind)
        return result

    def reject(self, fragment_id: str) -> dict:
        """Owner-reject a claim: archived out of retrieval (never
        deleted), ledgered. Canons cannot be rejected."""
        self._require_open()
        result = self._research_organ().reject(fragment_id)
        self.store.save(self.mind)
        return result

    def lineage(self) -> dict:
        """This instance's lineage: identity, parent, children, cap."""
        self._require_open()
        return lineage.lineage_info(self.store.home, self.store.config(),
                                    ledger=self.mind.ledger)

    def lineage_export(self, path: str) -> dict:
        """Write a sealed lineage bundle (canons + ledger head) to
        `path`. Returns a summary {path, bundle_hash, instance_id,
        canons}."""
        self._require_open()
        bundle = lineage.export_bundle(
            self.mind, self.store.home, os.path.expanduser(path),
            self.store.config())
        return {
            "path": path,
            "bundle_hash": bundle["bundle_hash"],
            "instance_id": bundle["instance_id"],
            "canons": len(bundle["canons"]),
        }

    def lineage_import(self, path: str, force: bool = False) -> dict:
        """Import a parent's lineage bundle: canons inherited through
        the normal pulse machinery, parent recorded. Tampered bundles
        and second parents (without force) are refused and ledgered;
        refusals raise lineage.LineageError."""
        self._require_open()
        result = lineage.import_bundle(
            self.mind, self.store.home, os.path.expanduser(path), force=force)
        self.store.save(self.mind)
        return result

    def lineage_spawn(self, child_home: str) -> dict:
        """Spawn a child instance at `child_home` inheriting this
        instance's canons. Refused at the swarm_cap (config, default
        1); refusals raise lineage.LineageError and are ledgered."""
        self._require_open()
        result = lineage.spawn_child(
            self.mind, self.store.home, os.path.expanduser(child_home),
            self.store.config())
        self.store.save(self.mind)
        return result

    # -- swarm canon exchange (v1.5) -------------------------------------------

    def swarm_export(self, path: str) -> dict:
        """Write a sealed swarm bundle (canons + provenance +
        ledger head) to `path` for a peer instance. Returns a
        summary {path, bundle_hash, instance_id, canons}."""
        self._require_open()
        bundle = swarm.export_bundle(
            self.mind, self.store.home, os.path.expanduser(path))
        return {
            "path": path,
            "bundle_hash": bundle["bundle_hash"],
            "instance_id": bundle["instance_id"],
            "canons": len(bundle["canons"]),
        }

    def swarm_import(self, path: str) -> dict:
        """Import a peer's swarm bundle: each canon is Δ-checked
        against same-subject canons and routed eligible /
        contested / rejected through the trust path (exchange
        is not corroboration). Refusals (tampered bundle, self
        exchange, swarm_cap) raise swarm.SwarmError and are
        ledgered. Returns per-canon decisions + counts."""
        self._require_open()
        result = swarm.import_bundle(
            self.mind, self.store.home, os.path.expanduser(path),
            self._research_organ(), self.store.config())
        self.store.save(self.mind)
        return result

    def swarm_status(self) -> dict:
        """Swarm state: instance, cap, accepted peers, import/
        export counts, decision outcomes. Bands are uncalibrated
        (P6 not claimed)."""
        self._require_open()
        return swarm.swarm_status(self.store.home, self.mind,
                                  self.store.config())

    # -- tools (item 3) ----------------------------------------------------------

    def _tool_registry(self) -> ToolRegistry:
        """The session's tool registry (built lazily, skills loaded).

        Rebuilt if the mind object was swapped (savepoint restore),
        so skill rejections always ledger through the live ledger.
        """
        registry = getattr(self, "_tools_cache", None)
        if registry is None or getattr(self, "_tools_mind_id", None) != id(self.mind):
            registry = ToolRegistry(self.store.home)
            registry.load_skills(self.mind.ledger)
            self._tools_cache = registry
            self._tools_mind_id = id(self.mind)
        return registry

    def tools(self) -> list[dict]:
        """List callable tools: built-ins plus skill-file aliases.

        Each entry: {name, description, input_schema, effect,
        origin, requires_user_source}. Skill files live in
        <home>/skills/*.json and may only alias built-in handlers.
        """
        self._require_open()
        return self._tool_registry().list_tools()

    def reload_skills(self) -> dict:
        """Re-read <home>/skills/*.json. Returns {loaded, rejected};
        rejections are ledgered as `skill_rejected`."""
        self._require_open()
        return self._tool_registry().load_skills(self.mind.ledger)

    def call_tool(self, name: str, args: dict | None = None,
                  triggered_by=None, source: str = "user") -> dict:
        """Run one gate-checked tool (read_file, write_outbox,
        http_get, run_python, or a skill alias).

        Initiative rule: `triggered_by` must name the triggering
        input — an int ledger seq, or True to ledger a
        `tool_request` as the trigger now. Without it the call is
        denied and ledgered; denials return {ok: False, reason}.
        `source` attests where the request/code came from:
        `run_python` runs only for source="user" (code supplied
        directly via CLI/API); world/mcp/language-sourced code is
        refused. World crossings go through S4 + the Lattice gate.
        Every call ledgers `gate_decision` + `tool_call` (args
        hashed, never raw). A LatticeFailure (gate malfunction)
        propagates — the gate halts, never guesses.
        """
        self._require_open()
        return self._tool_registry().call(
            self, name, args, triggered_by=triggered_by, source=source)

    # -- grounded reasoning (v0.8.0 section 4) -----------------------------------

    def reason(self, goal: str, source: str = "user", proposer=None) -> dict:
        """Run one grounded reasoning episode toward `goal`.

        Propose -> gate -> act -> verify -> learn: the planner
        (SOAR-style productions over live memory, or gated
        language-organ proposals when enabled) produces steps;
        every step passes the Lattice gate before execution;
        denials are ledgered and re-planned within bounds or stop
        the episode cleanly; outcomes are verified where a check
        exists (outbox hash, ingested count, recorded result) and
        ledgered as `reason_step` / `reason_outcome`. The episode
        outcome is ingested as experience, so failures feed
        CLARION extraction and loop learning like other input.

        `source` attests where the goal came from ("user" for
        CLI/API owners; "mcp" for MCP hosts): non-user goals
        cannot run `run_python` steps or claim user-named file
        paths — those steps deny and re-plan or stop. `proposer`
        is an optional host/test hook returning proposal text;
        proposals are parsed defensively as data.

        Returns {ok, episode, goal, status, steps, answer,
        compute_result, written, denials, replans, ...}. Bounds
        come from config `reason` (max_steps_per_episode default
        12, max_replans default 2).
        """
        self._require_open()
        from .reason import Reasoner

        outcome = Reasoner(self, proposer=proposer).run_episode(
            goal, source=source)
        self.store.save(self.mind)
        return outcome

    # -- the face (v1.0.0 section 3) -------------------------------------------

    def face_server(self, port: int = 0, lan: bool = False,
                    token: str | None = None, start: bool = True):
        """Build (and by default start) the local web face over
        this session. Returns a rhi_mynd.face.FaceServer; call
        `.shutdown()` when done. `port=0` picks an ephemeral port.
        Loopback bind unless `lan=True` (then a token is generated
        unless given; non-loopback API calls must present it)."""
        self._require_open()
        from .face import FaceServer

        server = FaceServer(self, port=port, lan=lan, token=token)
        if start:
            server.start()
        return server

    # -- MCP client (item 2) -------------------------------------------------------

    def mcp_servers(self) -> list[str]:
        """Allowlisted MCP server names from config `mcp_servers`
        (default empty: no servers callable)."""
        self._require_open()
        return sorted(configured_servers(self).keys())

    def mcp_client(self, server_name: str, timeout: float = 30.0) -> McpClient:
        """A long-lived MCP client for an allowlisted server.

        The server process starts lazily on first use, after the
        allowlist + initiative checks. Use as a context manager
        or call close(). For one-shot calls see mcp_call().
        """
        self._require_open()
        return McpClient(self, server_name, timeout=timeout)

    def mcp_list_tools(self, server_name: str,
                       timeout: float = 30.0) -> dict:
        """One-shot: spawn the allowlisted server, list its tools,
        close. Returns {ok, server, tools} or {ok: False, reason}."""
        self._require_open()
        with self.mcp_client(server_name, timeout=timeout) as client:
            return client.list_tools()

    def mcp_call(self, server_name: str, tool: str,
                 args: dict | None = None, triggered_by=None,
                 ingest: bool = False, source: str = "user",
                 timeout: float = 30.0) -> dict:
        """One-shot gate-checked MCP tool call (spawn, call, close).

        Same initiative rule as call_tool(): without `triggered_by`
        the call is denied and ledgered as `mcp_tool_call`
        ok=False, and the server is never spawned. Results are
        data; with ingest=True a successful result's text is
        ingested as kind "mcp" through the normal pulse machinery.
        Returns {ok, server, tool, text, result, is_error, ...}.
        """
        self._require_open()
        with self.mcp_client(server_name, timeout=timeout) as client:
            return client.call_tool(
                tool, args, triggered_by=triggered_by,
                ingest=ingest, source=source)
