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
- The brain never scores itself. trio_packet() returns RCAP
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

from . import actr, lineage
from .embed import embedder_status, make_embedding_service
from .language import LanguageOrgan, language_config_from, language_status
from .mcp import McpClient, configured_servers
from .memory import content_hash, tokenize
from .savepoints import SavepointStore
from .store import Store
from .tools import ToolRegistry
from .trio import build_rcap_packet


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

    # -- lifecycle -----------------------------------------------------------

    @classmethod
    def open(cls, home: str | None = None) -> "MyndSession":
        """Load-or-create the brain in `home` (default ~/.rhi-mynd)."""
        store = Store(os.path.expanduser(home) if home else None)
        mind = store.open()
        # Instance identity: created once on first open (ledgered),
        # stable thereafter. See lineage.py.
        lineage.ensure_instance(store.home, mind.ledger)
        return cls(store, mind)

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

    def ask(self, query: str, k: int = 5,
            threshold: float = actr.DEFAULT_THRESHOLD) -> list[dict]:
        """Retrieve memories relevant to `query` (ACT-R, read-only).

        Returns up to `k` fragments ranked by activation:
        {text, strength, hash, activation, canon}. Memory is not
        mutated. The query is ledgered as a `host_query` event with
        the same {cues, hits} shape the pulse cycle uses for
        `retrieval` events, so host reads are part of the record.

        Activation decays with ledger time (ACT-R base level), so
        content-rich queries retrieve better than terse ones; lower
        `threshold` to widen recall for older memories.
        """
        self._require_open()
        cues = list(tokenize(query))[:8]
        hits = actr.retrieve(self.mind.memory, self.mind.ledger, cues,
                             threshold=threshold, k=k)
        self.mind.ledger.append("host_query", {
            "query": query,
            "cues": cues,
            "hits": [{"hash": f.hash, "activation": round(a, 4)} for f, a in hits],
        })
        return [
            {
                "text": f.text,
                "strength": f.strength,
                "hash": f.hash,
                "activation": round(a, 4),
                "canon": f.canon,
            }
            for f, a in hits
        ]

    def status(self) -> dict:
        """The full status dict (fragments, OCT-1, canons, goals,
        loop weights + learning counters, ledger head)."""
        self._require_open()
        return self.mind.status()

    def explain(self) -> list[str]:
        """Plain-language status lines, for showing a human."""
        self._require_open()
        return plain_status(self.mind)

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
        """Build the RCAP elicitation packet for this home.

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
        canons, ranked by embedding similarity (same-embedder rule;
        hash by default) and capped at language.max_context;
        "none"/None sends no context; a list of fragment hashes
        uses exactly those fragments.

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
            candidates = []
            seen: set[str] = set()
            for hit in self.ask(prompt, k=max(max_context * 2, max_context)):
                frag = self.mind.memory.get(hit["hash"])
                if frag is not None and frag.hash not in seen:
                    candidates.append(frag)
                    seen.add(frag.hash)
            for canon in self.mind.canons():
                frag = self.mind.memory.get(canon["hash"])
                if frag is not None and frag.hash not in seen:
                    candidates.append(frag)
                    seen.add(frag.hash)
            ranked = self._embed_service.rank(prompt, candidates, k=max_context)
            for frag, _score in ranked:
                context_hashes.append(frag.hash)
                (canon_texts if frag.canon else context_texts).append(frag.text)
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
        }

    # -- consolidation + lineage -------------------------------------------------

    def consolidate(self, strength_floor: float | None = None) -> dict:
        """Run one sleep-time consolidation pass (canon review, rule
        refinement, memory compression) and save. `strength_floor`
        defaults to config consolidate_strength_floor (1.5: the
        never-survived-selection tier). Deterministic given ledger
        state; missing canons are reported, never removed."""
        self._require_open()
        if strength_floor is None:
            cfg_floor = self.store.config().get("consolidate_strength_floor")
            strength_floor = float(cfg_floor) if cfg_floor is not None else None
        result = self.mind.consolidate(strength_floor)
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
