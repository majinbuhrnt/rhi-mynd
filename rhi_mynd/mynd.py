# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
"""RHI Mynd core assembly — Stage C (C9 orchestrator).

Wires the full Stage C brain into one pulse cycle:

    external input
      -> ledger input -> memory add -> OCT-1 update
      -> ACT-R retrieval (context for the input's cues)
      -> SOAR production cycles (goals; gate-checked writes)
      -> CLARION bottom-up extraction (gate-checked)
      -> loop emissions (Wicker proposes; Lattice gate disposes;
         allowed emissions ingest as loop inputs)
      -> OCT-1 update -> rebirth if collapsed (+ loop jitter)
      -> SOAR contradiction check against real memory

C9 is the adapter registry: each component registers its capabilities,
and the orchestrator routes work by capability in the fixed order above.
Every crossing (gate decision, production firing, retrieval, emission,
extraction, contradiction) is attested in the provenance ledger.

Stage B API preserved: ingest / status / canons / save_point / load.
The brain never scores itself: no 15D composite is computed here.
Determinism: loop RNG seeded (seed ledgered); ACT-R uses logical
(ledger-seq) time. Same inputs + same seed -> same run.
"""

from __future__ import annotations

import hashlib
import json
import math
import os
from dataclasses import dataclass, field
from datetime import datetime, timezone

from . import actr
from .clarion import Clarion
from .consolidation import (
    DEFAULT_STALENESS_DAYS,
    DEFAULT_STRENGTH_FLOOR,
    apply_retirements,
    default_state,
    run_consolidation,
)
from .lattice import Gate, LatticeFailure
from .ledger import Ledger
from .loops import LoopEngine
from .memory import SymbolicMemory, content_hash, tokenize
from .methods import MethodStore
from .oct1 import DEFAULT_THRESHOLD, OctMonitor, OctState
from .rebirth import (
    DEFAULT_CANON_DEDUP_THRESHOLD,
    DEFAULT_CANON_MIN_USED_SURVIVALS,
    DEFAULT_CANON_PROVISIONAL_WINDOW,
    DEFAULT_CLAIM_GRACE_REBIRTHS,
    DEFAULT_PROTECTION_DECAY,
    DEFAULT_PROTECTION_GRANT,
    DEFAULT_PROTECTION_LAMBDA,
    DEFAULT_PROTECTION_THRESHOLD,
    DEFAULT_RELIEF_MAX_PASSES,
    DEFAULT_RELIEF_PROTECTED_EXPONENT,
    execute_rebirth,
)
from .soar import CONDITIONS, Production, Soar

MAX_REBIRTHS_PER_PULSE = 10
STAGE = "C"


def _snapshot_checksum(snapshot: dict) -> str:
    """SHA-256 over the canonical snapshot body (checksum field excluded)."""
    body = {k: v for k, v in snapshot.items() if k != "checksum"}
    canonical = json.dumps(body, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()
COMPONENTS = ["C1", "C2", "C3", "C4", "C5", "C6", "C7", "C8", "C9", "C10"]


@dataclass
class PulseResult:
    oct_state: OctState
    rebirths: int = 0
    new_canons: list[str] = field(default_factory=list)
    unresolved_collapse: bool = False
    emissions: list[str] = field(default_factory=list)
    gate_denials: list[dict] = field(default_factory=list)
    fired_productions: list[str] = field(default_factory=list)
    extracted_rules: list[str] = field(default_factory=list)
    contradictions: list[dict] = field(default_factory=list)
    retrieved: list[str] = field(default_factory=list)
    idle: bool = False


class RhiMynd:
    # Calibrated framework default (2026-12-02, B's product constraints:
    # free for everyone, average-user defaults, token-frugal, offline):
    # bigram patterns, T=120, chain rule C>T — multi-seed confirmed
    # balanced point (retention + working memory + calm metabolism).
    # Chain-historical config (token, T=15) remains available.
    def __init__(self, ledger_path: str, threshold: float = 120.0,
                 pattern_mode: str = "bigram", require_drag: bool = False,
                 loop_seed: int = 20261202, emissions_per_pulse: int = 2,
                 retention_protection_grant: float = DEFAULT_PROTECTION_GRANT,
                 retention_protection_decay: float = DEFAULT_PROTECTION_DECAY,
                 retention_protection_lambda: float | None = None,
                 retention_protection_threshold: float = DEFAULT_PROTECTION_THRESHOLD,
                 relief_max_passes: int = DEFAULT_RELIEF_MAX_PASSES,
                 relief_protected_exponent: float = DEFAULT_RELIEF_PROTECTED_EXPONENT,
                 claim_grace_rebirths: int = DEFAULT_CLAIM_GRACE_REBIRTHS,
                 canon_dedup_threshold: float = DEFAULT_CANON_DEDUP_THRESHOLD,
                 canon_min_used_survivals: int = DEFAULT_CANON_MIN_USED_SURVIVALS,
                 canon_provisional_window: int = DEFAULT_CANON_PROVISIONAL_WINDOW,
                 loop_learning_causal_penalty: bool = True,
                 loop_learning_use_reward: bool = True):
        self.ledger = Ledger(ledger_path)
        # Active learning (v1.6.2): procedural-memory method
        # store, event-sourced from the ledger (rebuilt here
        # and on load; the savepoint snapshot is only a cache).
        self.methods = MethodStore(self.ledger)
        self.memory = SymbolicMemory(pattern_mode=pattern_mode)
        self.oct = OctMonitor(threshold, require_drag)
        self.threshold = threshold
        self.require_drag = require_drag
        self.emissions_per_pulse = emissions_per_pulse
        # Retention fix (v0.8.0, spec section 6): retrieval grants
        # pruning protection; protection decays per rebirth cycle;
        # relief is proportional. Grant 0.0 disables protection.
        self.retention_protection_grant = float(retention_protection_grant)
        # Continuous decay (v1.4.0): lambda is canonical; the legacy
        # per-cycle decay factor maps to lambda = -ln(decay) when
        # lambda is not given, and retention_protection_decay is
        # kept as the derived exp(-lambda) for older readers.
        if retention_protection_lambda is not None:
            self.retention_protection_lambda = float(retention_protection_lambda)
        elif float(retention_protection_decay) > 0.0:
            self.retention_protection_lambda = -math.log(
                float(retention_protection_decay))
        else:
            self.retention_protection_lambda = 700.0
        self.retention_protection_decay = math.exp(
            -self.retention_protection_lambda)
        self.retention_protection_threshold = float(retention_protection_threshold)
        self.relief_max_passes = int(relief_max_passes)
        self.relief_protected_exponent = float(relief_protected_exponent)
        # v0.8.1 hardening Fixes 1+2a (rebirth.py): claim grace
        # window, canon dedup at ratification, used-survival
        # requirement. Each has a disabling value for A/B runs.
        self.claim_grace_rebirths = int(claim_grace_rebirths)
        self.canon_dedup_threshold = float(canon_dedup_threshold)
        self.canon_min_used_survivals = int(canon_min_used_survivals)
        # Provisional canon (v0.8.2): ratification grants
        # provisional status; full canon is earned by use in a
        # strictly later rebirth cycle, else demotion after the
        # window. 0 disables (immediate full canon).
        self.canon_provisional_window = int(canon_provisional_window)
        # Rebirth-cycle counter (v0.8.2): 1-based index of the
        # most recent rebirth; provisional-canon ages are
        # measured against it. Persisted in savepoints.
        self._rebirth_cycle = 0
        # Loop-learning Fix 4 (v0.8.1): causal penalty + use-based
        # reward. False restores v0.8.0 presence/survival rules.
        self.loop_learning_causal_penalty = bool(loop_learning_causal_penalty)
        self.loop_learning_use_reward = bool(loop_learning_use_reward)
        self.loops = LoopEngine(
            seed=loop_seed,
            causal_penalty=self.loop_learning_causal_penalty,
            use_reward=self.loop_learning_use_reward)
        self.soar = Soar()
        self.clarion = Clarion()
        self.gate = Gate()
        # Sleep-time consolidation state (retired rules, confidences).
        self._consolidation_state = default_state()
        self.adapters: dict[str, dict] = {}
        self._register_adapters()
        self.ledger.append("session_start", {
            "stage": STAGE, "components": COMPONENTS,
            "threshold": threshold, "pattern_mode": pattern_mode,
            "require_drag": require_drag, "loop_seed": loop_seed,
            "retention": self._retention_config(),
            "loop_learning": self._loop_learning_config(),
            "adapters": sorted(self.adapters.keys()),
        })

    def _loop_learning_config(self) -> dict:
        """Loop-learning Fix 4 parameters (v0.8.1), for ledger/savepoints."""
        return {
            "causal_penalty": self.loop_learning_causal_penalty,
            "use_reward": self.loop_learning_use_reward,
        }

    def _retention_config(self) -> dict:
        """Retention-fix parameters (v0.8.0), for ledger/savepoints."""
        return {
            "protection_grant": self.retention_protection_grant,
            "protection_lambda": self.retention_protection_lambda,
            "protection_decay": self.retention_protection_decay,
            "protection_threshold": self.retention_protection_threshold,
            "relief_max_passes": self.relief_max_passes,
            "relief_protected_exponent": self.relief_protected_exponent,
            "claim_grace_rebirths": self.claim_grace_rebirths,
            "canon_dedup_threshold": self.canon_dedup_threshold,
            "canon_min_used_survivals": self.canon_min_used_survivals,
            "canon_provisional_window": self.canon_provisional_window,
        }

    def grant_retrieval_protection(self, hashes, source: str) -> list[str]:
        """Grant pruning protection to retrieved fragments (ledgered).

        Retrieval practice: a fragment ACT-R returned above
        threshold is recently used, and rebirth selection may not
        prune it while protection holds. Shared by the pulse cycle
        and the host ask path. Returns hashes actually raised.

        Fix 4b: the same retrieval also counts as *use* for loop
        learning — surviving emissions whose patterns were retrieved
        earn their deferred reward here.
        """
        hashes = list(hashes)
        granted = self.memory.grant_protection(
            hashes, self.retention_protection_grant)
        if granted:
            self.ledger.append("protection_granted", {
                "hashes": granted,
                "value": self.retention_protection_grant,
                "source": source,
            })
        self.loops.note_retrieval(hashes, self.memory, self.ledger)
        return granted

    # -- C9 adapter registry ---------------------------------------------------

    def register_adapter(self, name: str, capabilities: list[str], obj) -> None:
        self.adapters[name] = {"capabilities": capabilities, "obj": obj}

    def _register_adapters(self) -> None:
        self.register_adapter("embed", ["similarity", "novelty_distance"], None)
        self.register_adapter("loops", ["emission"], self.loops)
        self.register_adapter("actr", ["retrieval", "activation"], None)
        self.register_adapter("soar", ["goals", "contradiction_check"], self.soar)
        self.register_adapter("clarion", ["rule_extraction", "implicit_metrics"], self.clarion)
        self.register_adapter("gate", ["authorization"], self.gate)

    # -- pulse cycle -------------------------------------------------------------

    def ingest(self, text: str, kind: str = "text") -> PulseResult:
        input_entry = self.ledger.append("input", {"kind": kind, "text": text})
        triggered_by = int(input_entry["seq"])
        existing = self.memory.get(content_hash(text))
        prior_kind = existing.kind if existing is not None else None
        frag = self.memory.add(text, kind=kind)
        if prior_kind is not None and frag.kind != prior_kind:
            # Source promotion (memory.add): identical text first
            # encoded as a loop/voicing derived fragment, now
            # presented by a source ingest. Ledgered so the kind
            # change is re-derivable from the record, never silent.
            self.ledger.append("kind_promotion", {
                "hash": frag.hash, "from_kind": prior_kind,
                "to_kind": frag.kind, "input_seq": triggered_by})
        state = self.oct.update(self.memory)
        self.ledger.append("oct_update", state.to_json())
        result = PulseResult(oct_state=state)
        cues = list(tokenize(text))[:4]
        return self._run_cycle(triggered_by, state, result, cues)

    def pulse_idle(self) -> PulseResult:
        """One heartbeat pulse with no external input (Stage D scheduler).

        The tick is the shell's user-authorized heartbeat, ledgered as
        the triggering event; every brain-internal write still passes
        the Lattice gate. Loops rehearse memory, goals cycle, extraction
        observes loop-emission exposure, rebirth resolves collapse —
        autonomous metabolism, bounded and attested.
        """
        tick = self.ledger.append("tick", {"kind": "scheduler"})
        triggered_by = int(tick["seq"])
        state = self.oct.update(self.memory)
        counts = self.memory.pattern_counts()
        cues = [tok for tok, _ in sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))[:4]]
        result = PulseResult(oct_state=state, idle=True)
        return self._run_cycle(triggered_by, state, result, cues)

    def _run_cycle(self, triggered_by: int, state: OctState,
                   result: PulseResult, cues: list[str]) -> PulseResult:
        try:
            # ACT-R retrieval: context for the cues.
            hits = actr.retrieve(self.memory, self.ledger, cues)
            result.retrieved = [f.hash for f, _ in hits]
            self.ledger.append("retrieval", {
                "cues": cues,
                "hits": [{"hash": f.hash, "activation": round(a, 4)} for f, a in hits],
            })
            # Retrieval practice: hits above threshold earn pruning
            # protection for the rebirth this pulse may trigger.
            self.grant_retrieval_protection(result.retrieved, "pulse_retrieval")

            # SOAR production cycles (gate-checked writes).
            result.fired_productions = self.soar.run_cycles(
                self.memory, state, self.gate, self.ledger, triggered_by)

            # CLARION bottom-up extraction.
            result.extracted_rules = self.clarion.observe(
                self.memory, self.soar, self.gate, self.ledger, triggered_by, state)

            # Loop emissions: Wicker proposes, Lattice disposes.
            emissions = self.loops.pulse(self.memory, self.emissions_per_pulse)
            for failure in self.loops.failures:
                self.ledger.append("loop_failure", failure)
            self.loops.failures = []
            allowed_emissions = []
            for emission in emissions:
                allowed, reason = self.gate.decide(
                    kind="emit", effect="write", source=f"loop:{emission.loop_name}",
                    triggered_by=triggered_by, oct_state=state)
                self.ledger.append("gate_decision", {
                    "kind": "emit", "source": f"loop:{emission.loop_name}",
                    "allowed": allowed, "reason": reason,
                })
                if not allowed:
                    result.gate_denials.append(
                        {"source": emission.loop_name, "reason": reason})
                    continue
                self.ledger.append("input", {
                    "kind": f"loop:{emission.loop_name}", "text": emission.text})
                self.memory.add(emission.text, kind=f"loop:{emission.loop_name}")
                result.emissions.append(emission.text)
                allowed_emissions.append(emission)
            # Adaptive loop learning: record this pulse's allowed
            # emissions for outcome evaluation at the next rebirth.
            # The ledger is passed so Fix 4b reward expiries at this
            # cycle boundary are ledgered.
            self.loops.record_emissions(allowed_emissions, self.memory,
                                        self.ledger)
            if emissions:
                state = self.oct.update(self.memory)
                self.ledger.append("oct_update", state.to_json())
        except LatticeFailure:
            self.ledger.append("lattice_failure", {"during": "pulse", "input_seq": triggered_by})
            raise

        # Contradiction check while the input is still live — before
        # rebirth can prune the very fragment that carries the
        # contradiction (Stage C demo failure, 2026-12-02).
        result.contradictions = self.soar.check_contradictions(self.memory, self.ledger)

        # Rebirth cycle (Stage B core, unchanged semantics).
        while state.collapsed and result.rebirths < MAX_REBIRTHS_PER_PULSE:
            # Fix 4a: snapshot the collapsing spiral BEFORE rebirth
            # prunes it, so causal penalties judge the field that
            # actually collapsed.
            collapse_spiral = self.loops.spiral_snapshot(self.memory)
            self._rebirth_cycle += 1
            summary = execute_rebirth(
                self.memory, self.ledger, state, self.threshold, self.require_drag,
                protection_threshold=self.retention_protection_threshold,
                protection_lambda=self.retention_protection_lambda,
                relief_max_passes=self.relief_max_passes,
                relief_protected_exponent=self.relief_protected_exponent,
                claim_grace_rebirths=self.claim_grace_rebirths,
                canon_dedup_threshold=self.canon_dedup_threshold,
                canon_min_used_survivals=self.canon_min_used_survivals,
                canon_provisional_window=self.canon_provisional_window,
                cycle=self._rebirth_cycle)
            result.rebirths += 1
            result.new_canons.extend(summary["new_canons"])
            self.loops.jitter_on_rebirth(self.ledger)
            # Adaptive learning evaluates the emissions that led here
            # against what actually survived (after jitter, so the
            # learned signal is what selection sees next pulse).
            self.loops.learn_on_rebirth(
                self.ledger, self.memory, set(summary["kept"]),
                collapse_spiral=collapse_spiral)
            state = self.oct.update(self.memory)
            self.ledger.append("oct_update", state.to_json())

        if state.collapsed:
            result.unresolved_collapse = True
            self.ledger.append("collapse_unresolved",
                               {"C": state.C, "M": state.M, "rebirths": result.rebirths})
        result.oct_state = state
        return result

    # -- status --------------------------------------------------------------------

    def canons(self) -> list[dict]:
        return [
            {"hash": f.hash, "text": f.text, "survivals": f.rebirths_survived,
             # Provisional canons (v0.8.2) are full-behavior
             # canons still earning confirmation through
             # later-cycle use.
             **({"provisional": True} if f.canon_provisional else {}),
             # Web-derived canons expose staleness + source so
             # hosts can show provenance (research.py).
             **({"stale": True} if f.stale else {}),
             **({"source": f.provenance.get("url", "")}
                if f.provenance else {})}
            for f in self.memory.fragments()
            if f.canon
        ]

    # -- sleep-time consolidation -------------------------------------------------

    def consolidate(self, strength_floor: float | None = None,
                    staleness_days: float | None = None,
                    now=None, catalog_ask=None,
                    reverify_days: float | None = None,
                    reverify_max: int | None = None,
                    reverify_backoff_days: float | None = None) -> dict:
        """One consolidation pass: canon review, staleness decay,
        sleep-time canon re-verification, CLARION rule
        refinement, memory compression (see consolidation.py).

        Deterministic given ledger state; fully ledgered. Archived
        fragments leave the spiral/retrieval but are never deleted.
        Missing canons are reported in the result, never removed.
        `now` (datetime) pins the staleness clock; default is the
        latest ledger timestamp. `catalog_ask` is the injected
        catalog consult for re-verification (v1.3); without it
        the re-verification pass is skipped and reported — the
        deterministic core never fetches on its own.
        """
        floor = DEFAULT_STRENGTH_FLOOR if strength_floor is None else float(strength_floor)
        stale_days = (DEFAULT_STALENESS_DAYS if staleness_days is None
                      else float(staleness_days))
        kwargs = {}
        if reverify_days is not None:
            kwargs["reverify_days"] = float(reverify_days)
        if reverify_max is not None:
            kwargs["reverify_max"] = int(reverify_max)
        if reverify_backoff_days is not None:
            kwargs["reverify_backoff_days"] = float(reverify_backoff_days)
        return run_consolidation(self, floor, stale_days, now=now,
                                 catalog_ask=catalog_ask, **kwargs)

    def status(self) -> dict:
        state = self.oct.state
        clarion_metrics = self.clarion.metrics(self.memory, self.soar)
        # Consolidation's rule record rides in clarion metrics: which
        # extracted rules are retired, and proven rules' confidences.
        clarion_metrics["retired_rules"] = sorted(
            self._consolidation_state.get("retired_rules", []))
        clarion_metrics["rule_confidence"] = dict(
            self._consolidation_state.get("rule_confidence", {}))
        all_fragments = self.memory.fragments(include_archived=True)
        status = {
            "stage": STAGE,
            "components": COMPONENTS,
            "oct": state.to_json(),
            "fragments": len(self.memory),
            "archived_fragments": len(self.memory.archived_fragments()),
            "patterns": len(self.memory.pattern_counts()),
            "archive_patterns": len(self.memory.archive_counts()),
            "canons": self.canons(),
            # Research trust tiers (v0.8): claim counts + stale
            # web canons, so hosts see uncorroborated knowledge
            # for what it is.
            "research": {
                "claims": sum(1 for f in all_fragments if f.tier == "claim"),
                "contested": sum(1 for f in all_fragments
                                 if f.tier == "claim" and f.contested),
                "canon_eligible": sum(1 for f in all_fragments
                                      if f.tier == "canon_eligible"),
                "stale_canons": sorted(f.hash for f in all_fragments
                                       if f.canon and f.stale),
            },
            "goals": [
                {"id": g.id, "kind": g.kind, "target": g.target, "priority": g.priority}
                for g in self.soar.active_goals()
            ],
            "goal_strength": self.soar.goal_strength(),
            # Open impasses (v1.4.0): selection failures awaiting
            # resolving knowledge, by type/topic.
            "impasses": [
                {"impasse_id": r["impasse_id"], "type": r["type"],
                 "topic": r["topic"], "seq": r.get("seq")}
                for r in self.soar.impasses
            ],
            "loops": self.loops.stats(),
            "clarion": clarion_metrics,
            # Active learning (v1.6.2): method counts by
            # status, open searches, pending proposals.
            "methods": self.methods.summary(),
            "adapters": sorted(self.adapters.keys()),
            "ledger_head": self.ledger.head(),
        }
        complete, missing = self.gate.check_response(status)
        if not complete:
            self.ledger.append("response_incomplete", {"missing": missing})
        return status

    # -- save points ------------------------------------------------------------------

    def save_point(self, path: str) -> dict:
        snapshot = {
            "schema": "rhi-mynd/savepoint@2",
            "saved_at": datetime.now(timezone.utc).isoformat(),
            "stage": STAGE,
            "threshold": self.threshold,
            "require_drag": self.require_drag,
            "memory": self.memory.to_json(),
            "oct": self.oct.state.to_json(),
            "ledger_head": self.ledger.head(),
            "goals": [
                {"id": g.id, "kind": g.kind, "target": g.target,
                 "priority": g.priority, "status": g.status}
                for g in self.soar.goals
            ],
            "next_goal_id": self.soar._next_goal_id,
            # Open impasses (v1.4.0): signature tuples serialize as
            # lists; restore_impasses recomputes them.
            "impasses": [
                {k: v for k, v in record.items() if k != "signature"}
                for record in self.soar.impasses
            ],
            "next_impasse_id": self.soar._next_impasse_id,
            "loops": [
                {"name": l.name, "weight": l.weight, "enabled": l.enabled,
                 "emissions": l.emissions}
                for l in self.loops.loops
            ],
            "loop_stats": {
                "total_emitted_tokens": self.loops.total_emitted_tokens,
                "unique_emitted_tokens": sorted(self.loops.unique_emitted_tokens),
            },
            "loop_learning": self.loops.learning_state(),
            "clarion": {
                "streaks": dict(self.clarion._streaks),
                "cumulative": dict(self.clarion._cumulative),
                "last_seq": self.clarion._last_seq,
                "extracted": list(self.clarion.extracted),
            },
            # Consolidation state: retired rules + confidences persist
            # across restarts (archived fragments persist in memory).
            "consolidation": {
                "retired_rules": sorted(self._consolidation_state.get("retired_rules", [])),
                "rule_confidence": dict(self._consolidation_state.get("rule_confidence", {})),
                "passes": int(self._consolidation_state.get("passes", 0)),
            },
            # Retention-fix parameters (v0.8.0); fragment protection
            # values persist inside the memory body.
            "retention": self._retention_config(),
            # Rebirth-cycle counter (v0.8.2): provisional-canon
            # ages are measured against it across restarts.
            "rebirth_cycle": self._rebirth_cycle,
            # Loop-learning Fix 4 parameters (v0.8.1); deferred-reward
            # state persists inside "loop_learning" above.
            "loop_learning_config": self._loop_learning_config(),
            # Active-learning method state (v1.6.2): cache only.
            # Load rebuilds from the ledger and verifies this
            # snapshot's counters against recomputation.
            "methods": self.methods.snapshot(),
        }
        snapshot["checksum"] = _snapshot_checksum(snapshot)
        with open(path, "w", encoding="utf-8") as fh:
            json.dump(snapshot, fh, sort_keys=True)
        self.ledger.append("save_point", {"path": os.path.basename(path),
                                          "checksum": snapshot["checksum"]})
        return snapshot

    @classmethod
    def load(cls, snapshot_path: str, ledger_path: str) -> "RhiMynd":
        with open(snapshot_path, "r", encoding="utf-8") as fh:
            snapshot = json.load(fh)
        checksum = snapshot.get("checksum")
        if checksum is not None and checksum != _snapshot_checksum(snapshot):
            raise ValueError("savepoint checksum mismatch (corrupt or tampered savepoint)")
        mind = cls.__new__(cls)
        mind.ledger = Ledger(ledger_path)
        mind.threshold = float(snapshot["threshold"])
        mind.require_drag = bool(snapshot.get("require_drag", False))
        mind.emissions_per_pulse = 2
        # Retention-fix parameters (absent in pre-v0.8 savepoints:
        # defaults apply; fragment protection defaults to 0.0).
        retention = snapshot.get("retention", {})
        mind.retention_protection_grant = float(
            retention.get("protection_grant", DEFAULT_PROTECTION_GRANT))
        # v1.4.0: lambda canonical; pre-v1.4.0 savepoints carry
        # only the decay factor, which maps to lambda = -ln(decay).
        if retention.get("protection_lambda") is not None:
            mind.retention_protection_lambda = float(
                retention["protection_lambda"])
        else:
            legacy_decay = float(
                retention.get("protection_decay", DEFAULT_PROTECTION_DECAY))
            mind.retention_protection_lambda = (
                -math.log(legacy_decay) if legacy_decay > 0.0 else 700.0)
        mind.retention_protection_decay = math.exp(
            -mind.retention_protection_lambda)
        mind.retention_protection_threshold = float(
            retention.get("protection_threshold", DEFAULT_PROTECTION_THRESHOLD))
        mind.relief_max_passes = int(
            retention.get("relief_max_passes", DEFAULT_RELIEF_MAX_PASSES))
        mind.relief_protected_exponent = float(
            retention.get("relief_protected_exponent",
                          DEFAULT_RELIEF_PROTECTED_EXPONENT))
        mind.claim_grace_rebirths = int(
            retention.get("claim_grace_rebirths",
                          DEFAULT_CLAIM_GRACE_REBIRTHS))
        mind.canon_dedup_threshold = float(
            retention.get("canon_dedup_threshold",
                          DEFAULT_CANON_DEDUP_THRESHOLD))
        mind.canon_min_used_survivals = int(
            retention.get("canon_min_used_survivals",
                          DEFAULT_CANON_MIN_USED_SURVIVALS))
        mind.canon_provisional_window = int(
            retention.get("canon_provisional_window",
                          DEFAULT_CANON_PROVISIONAL_WINDOW))
        # Rebirth-cycle counter (absent in pre-v0.8.2 savepoints:
        # 0; their canons load as full, so no age is owed).
        mind._rebirth_cycle = int(snapshot.get("rebirth_cycle", 0))
        mind.memory = SymbolicMemory.from_json(snapshot["memory"])
        mind.oct = OctMonitor(mind.threshold, mind.require_drag)
        mind.oct.update(mind.memory)
        # Loop-learning Fix 4 parameters (absent in pre-v0.8.1
        # savepoints: defaults apply — causal penalty + use reward).
        loop_learning = snapshot.get("loop_learning_config", {})
        mind.loop_learning_causal_penalty = bool(
            loop_learning.get("causal_penalty", True))
        mind.loop_learning_use_reward = bool(
            loop_learning.get("use_reward", True))
        mind.loops = LoopEngine(
            seed=20261202,
            causal_penalty=mind.loop_learning_causal_penalty,
            use_reward=mind.loop_learning_use_reward)
        mind.soar = Soar()
        mind.clarion = Clarion()
        mind.gate = Gate()
        mind._consolidation_state = default_state()
        mind.adapters = {}
        mind._register_adapters()

        # Restore goals.
        from .soar import Goal
        mind.soar.goals = [
            Goal(id=g["id"], kind=g["kind"], target=g["target"],
                 priority=g["priority"], status=g["status"])
            for g in snapshot.get("goals", [])
        ]
        mind.soar._next_goal_id = int(snapshot.get("next_goal_id", 1))
        # Goal hygiene (v1.5.4): a restored snapshot must not
        # resurrect duplicate active goals (normalized
        # kind+target; earliest kept).
        mind.soar.dedupe_goals()
        # Restore open impasses (v1.4.0). Pre-v1.4.0 savepoints
        # lack the field: reconstruct from the ledger instead, so
        # an impasse open at save time is not re-emitted.
        if "impasses" in snapshot:
            mind.soar.restore_impasses(
                snapshot.get("impasses", []),
                int(snapshot.get("next_impasse_id", 1)))
        else:
            records = Soar.open_impasses_from_ledger(mind.ledger.entries())
            next_id = 1 + max(
                (int(r.get("impasse_id", 0)) for r in records), default=0)
            mind.soar.restore_impasses(records, next_id)

        # Restore loop weights/state (clamped to the learning bounds;
        # pre-v0.6.1 jitter could drift weights outside them).
        from .loops import WEIGHT_MAX, WEIGHT_MIN
        for saved in snapshot.get("loops", []):
            loop = mind.loops.get(saved["name"])
            if loop is not None:
                loop.weight = min(WEIGHT_MAX, max(WEIGHT_MIN, float(saved["weight"])))
                loop.enabled = bool(saved["enabled"])
                loop.emissions = int(saved["emissions"])
        stats = snapshot.get("loop_stats", {})
        mind.loops.total_emitted_tokens = int(stats.get("total_emitted_tokens", 0))
        mind.loops.unique_emitted_tokens = set(stats.get("unique_emitted_tokens", []))
        # Adaptive-learning state (absent in pre-v0.6.1 savepoints:
        # weights above already default per-loop; pending defaults empty).
        mind.loops.restore_learning_state(snapshot.get("loop_learning"))

        # Restore CLARION state + re-register extracted rule conditions.
        clarion_state = snapshot.get("clarion", {})
        mind.clarion._streaks = {str(k): int(v) for k, v in clarion_state.get("streaks", {}).items()}
        mind.clarion._cumulative = {str(k): int(v) for k, v in clarion_state.get("cumulative", {}).items()}
        mind.clarion._last_seq = int(clarion_state.get("last_seq", -1))
        for rule_name in clarion_state.get("extracted", []):
            token = rule_name.removeprefix("attend_")
            CONDITIONS[rule_name] = (
                lambda wm, t=token: wm.counts.get(t, 0) >= 8
                and not any(
                    g.kind == "maintain_pattern" and g.target == t and g.status == "active"
                    for g in wm.goals
                )
            )
            mind.soar.productions.append(Production(
                name=rule_name, priority=3.0, condition=rule_name,
                action={"type": "push_goal", "kind": "maintain_pattern",
                        "target": token, "priority": 1.0},
                patterns=[token],
            ))
            mind.clarion.extracted.append(rule_name)

        # Restore consolidation state (absent in pre-consolidation
        # savepoints) and re-apply rule retirements over the live
        # conditions just re-registered above.
        consolidation_state = snapshot.get("consolidation", {})
        mind._consolidation_state = {
            "retired_rules": sorted(str(r) for r in consolidation_state.get("retired_rules", [])),
            "rule_confidence": {
                str(k): float(v)
                for k, v in consolidation_state.get("rule_confidence", {}).items()
            },
            "passes": int(consolidation_state.get("passes", 0)),
        }
        apply_retirements(mind)

        ok, bad = mind.ledger.verify()
        if not ok:
            raise ValueError(f"ledger verification failed at entry {bad}")
        entries = mind.ledger.all_entries()
        saved_head = snapshot["ledger_head"]
        saved_seq = int(saved_head["seq"])
        if saved_seq >= 0:
            by_seq = {int(e["seq"]): e.get("hash") for e in entries
                      if isinstance(e, dict) and "seq" in e}
            if by_seq.get(saved_seq) != saved_head["hash"]:
                raise ValueError("snapshot ledger head does not match ledger on disk")
        # Active learning (v1.6.2): rebuild method state from
        # the ledger (the truth); the snapshot's methods block
        # is a cache whose counters must match recomputation.
        # Pre-v1.6.2 savepoints lack the block: ledger state
        # (empty, or whatever method events exist) stands.
        mind.methods = MethodStore(mind.ledger)
        if "methods" in snapshot:
            mismatches = mind.methods.verify_snapshot(
                snapshot.get("methods") or {})
            if mismatches:
                raise ValueError(
                    "methods snapshot counters do not match "
                    f"ledger recomputation: {mismatches}")
        counter_mismatches = mind.methods.verify_counters()
        if counter_mismatches:
            raise ValueError(
                "method counter verification failed: "
                f"{counter_mismatches}")
        mind.ledger.append("session_resumed", {
            "from_snapshot": os.path.basename(snapshot_path),
            "saved_at": snapshot["saved_at"],
        })
        return mind
