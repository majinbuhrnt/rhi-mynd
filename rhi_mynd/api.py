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
  savepoints, and evidence export. It exposes no shell and no
  network. Anything that crosses the world boundary (files, HTTP)
  still goes through the S4 world interface and the Lattice gate —
  hosts use `mynd inbox/fetch/fetch-url/outbox` or the S4 classes
  directly; this API does not widen that surface.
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

from . import actr
from .memory import tokenize
from .savepoints import SavepointStore
from .store import Store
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
    lines.append("Nothing here leaves your machine, and the core uses no "
                 "AI tokens — it is plain local computation.")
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

    # -- lifecycle -----------------------------------------------------------

    @classmethod
    def open(cls, home: str | None = None) -> "MyndSession":
        """Load-or-create the brain in `home` (default ~/.rhi-mynd)."""
        store = Store(os.path.expanduser(home) if home else None)
        mind = store.open()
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
