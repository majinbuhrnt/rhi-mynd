# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
"""S3 — Pulse scheduler: input pulses, idle heartbeat, autosave.

Framework: RHI Mynd Working Framework v0.3, section 2 (Q16 order:
S3 after S2 persistence). The scheduler owns *when* pulses happen;
the mind owns *what* a pulse does; the store owns durability.

Modes:
- Input pulses: pulse_input(text) — ingest + autosave.
- Idle heartbeat: pulse_idle() — autonomous metabolism between inputs
  (loop rehearsal, goal cycles, extraction, rebirth), each tick
  ledgered and gate-governed. run_idle(n) for bounded/testable runs;
  run_daemon() for a foreground heartbeat loop with graceful shutdown.

Single-writer: the store lock ensures one scheduler per home.
Autosave after every pulse keeps crash loss at zero pulses.
"""

from __future__ import annotations

import signal
import time

from .mynd import PulseResult, RhiMynd
from .store import Store


class Scheduler:
    def __init__(self, store: Store, mind: RhiMynd, world=None):
        self.store = store
        self.mind = mind
        self.world = world
        self.pulses = 0
        self.idle_pulses = 0
        self._stop = False

    def pulse_input(self, text: str, kind: str = "text") -> PulseResult:
        result = self.mind.ingest(text, kind=kind)
        self.pulses += 1
        self.store.save(self.mind)
        return result

    def pulse_idle(self) -> PulseResult:
        result = self.mind.pulse_idle()
        self.idle_pulses += 1
        self.store.save(self.mind)
        return result

    def run_idle(self, n: int) -> list[PulseResult]:
        return [self.pulse_idle() for _ in range(n)]

    # -- S4 world crossings --------------------------------------------------

    def _world_request(self, action: str, target: str, origin: str) -> int:
        entry = self.mind.ledger.append("world_request", {
            "action": action, "target": target, "origin": origin,
        })
        return int(entry["seq"])

    def _ingest_world_text(self, text: str, kind: str) -> int:
        paragraphs = [p.strip() for p in text.split("\n\n") if p.strip()]
        for para in paragraphs:
            self.pulse_input(para, kind=kind)
        return len(paragraphs)

    def world_pulse(self, origin: str = "inbox_scan") -> list[dict]:
        """Scan the inbox; gate, read, and ingest each new/changed file.

        Returns one record per proposal: {path, ok, reason, pulses}.
        Denied files are marked seen (by content hash) so an unchanged
        denied file is not re-denied every scan; a changed file is
        re-proposed.
        """
        if self.world is None:
            return []
        records: list[dict] = []
        for proposal in self.world.scan_inbox():
            triggered_by = self._world_request("read_file", proposal.path, origin)
            result = self.world.read_file(proposal.path, triggered_by)
            if result.ok and result.text is not None:
                n = self._ingest_world_text(result.text, "world:inbox")
                self.world.mark_seen(proposal.path, proposal.sha256, "ingested")
                records.append({"path": proposal.path, "ok": True,
                                "reason": "ingested", "pulses": n})
            else:
                self.world.mark_seen(proposal.path, proposal.sha256, "denied")
                records.append({"path": proposal.path, "ok": False,
                                "reason": result.reason, "pulses": 0})
        return records

    def fetch_file(self, path: str) -> dict:
        """User-named file fetch: gate, read, ingest as world:file."""
        if self.world is None:
            return {"ok": False, "reason": "world interface not open", "pulses": 0}
        triggered_by = self._world_request("read_file", path, "cli")
        result = self.world.read_file(path, triggered_by, user_named=True)
        if not result.ok or result.text is None:
            return {"ok": False, "reason": result.reason, "pulses": 0}
        n = self._ingest_world_text(result.text, "world:file")
        return {"ok": True, "reason": "ingested", "pulses": n}

    def fetch_url(self, url: str) -> dict:
        """Gated HTTP fetch (off unless config enables + allowlists)."""
        if self.world is None:
            return {"ok": False, "reason": "world interface not open", "pulses": 0}
        triggered_by = self._world_request("fetch_url", url, "cli")
        result = self.world.fetch_url(url, triggered_by)
        if not result.ok or result.text is None:
            return {"ok": False, "reason": result.reason, "pulses": 0}
        n = self._ingest_world_text(result.text, "world:http")
        return {"ok": True, "reason": "ingested", "pulses": n}

    def write_note(self, name: str, text: str, origin: str = "cli") -> dict:
        """Write through the outbox gate (the brain's only write hand)."""
        if self.world is None:
            return {"ok": False, "reason": "world interface not open"}
        triggered_by = self._world_request("write_outbox", name, origin)
        result = self.world.write_outbox(name, text, triggered_by)
        return {"ok": result.ok, "reason": result.reason, "source": result.source}

    # -- research pulses (v0.8) ------------------------------------------------

    def research_pulse(self, origin: str = "scheduler") -> dict:
        """One research pulse: gaps -> goals -> gated fetch -> claims.

        Runs like other pulses (ledgered trigger, autosave). With
        no search provider configured the pulse only records goals;
        fetching additionally requires the S4 world gate
        (world.http_enabled + allowlist) and the research budgets."""
        from .research import organ_from_config

        if self.world is None:
            return {"enabled": False, "provider": "none",
                    "note": "world interface not open"}
        request = self.mind.ledger.append("research_request", {
            "topic": None, "origin": origin,
        })
        organ = organ_from_config(self.mind, self.world, self.store.config())
        result = organ.run_pulse(int(request["seq"]))
        self.store.save(self.mind)
        return result

    def run_daemon(self, interval_s: float = 60.0, max_pulses: int | None = None,
                   on_pulse=None, watch: bool = False, on_world=None,
                   consolidate_every: int | None = None, on_consolidate=None,
                   research_every: int | None = None, on_research=None) -> int:
        """Foreground heartbeat loop. SIGINT/SIGTERM stop gracefully.

        Returns the number of idle pulses run. on_pulse(result) is an
        optional callback (the CLI prints a status line). With
        watch=True, each heartbeat first scans the S4 inbox and
        ingests new/changed files; on_world(records) reports them.
        With consolidate_every=N (default off), a sleep-time
        consolidation pass runs after every Nth heartbeat pulse;
        on_consolidate(result_dict) reports each pass. With
        research_every=N (default off), a research pulse runs after
        every Nth heartbeat; on_research(summary) reports it.
        """
        def _handle(signum, frame):  # noqa: ARG001
            self._stop = True

        old_int = signal.signal(signal.SIGINT, _handle)
        old_term = signal.signal(signal.SIGTERM, _handle)
        ran = 0
        try:
            while not self._stop:
                if max_pulses is not None and ran >= max_pulses:
                    break
                if watch:
                    records = self.world_pulse(origin="daemon_watch")
                    if records and on_world is not None:
                        on_world(records)
                result = self.pulse_idle()
                ran += 1
                if on_pulse is not None:
                    on_pulse(result)
                if consolidate_every and ran % int(consolidate_every) == 0:
                    floor = self.store.config().get("consolidate_strength_floor")
                    # Sleep-time re-verification (v1.3): with
                    # the catalog enabled, due canons are
                    # re-checked against it during the pass.
                    catalog_ask = None
                    reverify_kwargs = {}
                    try:
                        from .catalog import build_catalog_organ
                        from .embed import make_embedding_service
                        from .research import (organ_from_config,
                                               research_config_from)
                        research_cfg = research_config_from(
                            self.store.config())
                        reverify_kwargs = {
                            "reverify_days": research_cfg.get(
                                "canon_reverify_days"),
                            "reverify_max": research_cfg.get(
                                "canon_reverify_max"),
                            "reverify_backoff_days": research_cfg.get(
                                "canon_reverify_backoff_days"),
                        }
                        organ = build_catalog_organ(
                            self.store, self.mind,
                            organ_from_config(
                                self.mind, self.world,
                                self.store.config()),
                            embed_service=make_embedding_service(
                                self.store.config(),
                                ledger_getter=lambda: self.mind.ledger))
                        if organ.enabled:
                            catalog_ask = organ.ask_catalog
                    except Exception:
                        # Re-verification is an enhancement of
                        # the sleep pass; consolidation itself
                        # must never fail because of it.
                        catalog_ask = None
                    consolidation = self.mind.consolidate(
                        float(floor) if floor is not None else None,
                        catalog_ask=catalog_ask, **reverify_kwargs)
                    self.store.save(self.mind)
                    if on_consolidate is not None:
                        on_consolidate(consolidation)
                if research_every and ran % int(research_every) == 0:
                    research = self.research_pulse(origin="daemon")
                    if on_research is not None:
                        on_research(research)
                if max_pulses is not None and ran >= max_pulses:
                    break
                # Sleep in small slices so shutdown stays responsive.
                slept = 0.0
                while slept < interval_s and not self._stop:
                    time.sleep(min(0.25, interval_s - slept))
                    slept += 0.25
        finally:
            signal.signal(signal.SIGINT, old_int)
            signal.signal(signal.SIGTERM, old_term)
            self.store.save(self.mind)
        return ran

    def close(self) -> None:
        self.store.save(self.mind)
        self.store.release_lock()
