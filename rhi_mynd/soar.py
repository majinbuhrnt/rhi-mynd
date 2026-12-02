"""C2 — SOAR: production rules, goal stack, contradiction checks.

Framework: RHI Mynd Working Framework v0.2, section 2 (C2). Working
memory is a view over REAL C1 memory — the chain's SOAR checked
contradictions against a fresh empty memory (docs 30/12/18), so its
checks could never fire. That bug is fixed here by construction:
conditions read live pattern counts, OCT state, canon echoes, and the
goal stack.

Honest scope: production matching/firing, a goal stack, and
contradiction detection/resolution. No chunking, no impasse-driven
subgoaling, no learning beyond CLARION's bottom-up extraction (C4).
Goal strength (sum of active goal priorities) feeds 9D.

Every goal push/completion is a write action and passes the Lattice
gate (triggered_by required — capability is not initiative).
"""

from __future__ import annotations

from dataclasses import dataclass, field

from .memory import SymbolicMemory
from .oct1 import OctState


@dataclass
class Goal:
    id: int
    kind: str
    target: str | None
    priority: float
    status: str = "active"      # active | complete | dropped


@dataclass
class Production:
    name: str
    priority: float
    condition: str              # registry key
    action: dict
    patterns: list[str] = field(default_factory=list)


@dataclass
class WorkingMemory:
    counts: dict[str, int]
    oct: OctState
    novelty: int
    top_token: str | None
    echo_counts: dict[str, int]     # canon hash -> echoes
    canon_tokens: set[str]
    goals: list[Goal]


# -- conditions ---------------------------------------------------------------

def _cond_drag_low(wm: WorkingMemory) -> bool:
    return wm.oct.drag < 0.3 and wm.top_token is not None and not _has_goal(wm, "reduce_pattern", wm.top_token)


def _cond_novelty_zero(wm: WorkingMemory) -> bool:
    return wm.novelty == 0 and not _has_goal(wm, "seek_novelty", None)


def _cond_reduce_satisfied(wm: WorkingMemory) -> bool:
    return any(
        g.kind == "reduce_pattern" and g.status == "active"
        and wm.counts.get(g.target or "", 0) < 2
        for g in wm.goals
    )


def _cond_novelty_satisfied(wm: WorkingMemory) -> bool:
    return _has_goal(wm, "seek_novelty", None) and wm.novelty > 0


def _cond_canon_echo_high(wm: WorkingMemory) -> bool:
    return any(n >= 5 for n in wm.echo_counts.values())


CONDITIONS = {
    "drag_low": _cond_drag_low,
    "novelty_zero": _cond_novelty_zero,
    "reduce_satisfied": _cond_reduce_satisfied,
    "novelty_satisfied": _cond_novelty_satisfied,
    "canon_echo_high": _cond_canon_echo_high,
}


def _has_goal(wm: WorkingMemory, kind: str, target: str | None) -> bool:
    return any(g.kind == kind and g.target == target and g.status == "active" for g in wm.goals)


class Soar:
    def __init__(self):
        self.goals: list[Goal] = []
        self._next_goal_id = 1
        self.productions: list[Production] = [
            Production("overcoherence_watch", 10.0, "drag_low",
                       {"type": "push_goal", "kind": "reduce_pattern",
                        "target": "$top_token", "priority": 2.0}),
            Production("reduce_complete", 8.0, "reduce_satisfied",
                       {"type": "complete_goal", "kind": "reduce_pattern"}),
            Production("novelty_complete", 8.0, "novelty_satisfied",
                       {"type": "complete_goal", "kind": "seek_novelty"}),
            Production("canon_echo_watch", 6.0, "canon_echo_high",
                       {"type": "push_goal", "kind": "protect_canon",
                        "target": "$echo_hash", "priority": 1.5}),
            Production("novelty_seek", 5.0, "novelty_zero",
                       {"type": "push_goal", "kind": "seek_novelty",
                        "target": None, "priority": 1.0}),
        ]

    # -- working memory ---------------------------------------------------------

    def working_memory(self, memory: SymbolicMemory, oct_state: OctState) -> WorkingMemory:
        counts = memory.pattern_counts()
        top_token = max(counts, key=lambda t: (counts[t], t)) if counts else None
        canon_tokens: set[str] = set()
        for frag in memory.fragments():
            if frag.canon:
                canon_tokens.update(frag.tokens)
        return WorkingMemory(
            counts=counts,
            oct=oct_state,
            novelty=sum(1 for c in counts.values() if c == 1),
            top_token=top_token,
            echo_counts=memory.echo_counts(),
            canon_tokens=canon_tokens,
            goals=self.goals,
        )

    # -- goals ------------------------------------------------------------------

    def active_goals(self) -> list[Goal]:
        return [g for g in self.goals if g.status == "active"]

    def goal_strength(self) -> float:
        return sum(g.priority for g in self.active_goals())

    def _push_goal(self, kind: str, target: str | None, priority: float) -> Goal:
        goal = Goal(id=self._next_goal_id, kind=kind, target=target, priority=priority)
        self._next_goal_id += 1
        self.goals.append(goal)
        return goal

    def _resolve_target(self, target, wm: WorkingMemory):
        if target == "$top_token":
            return wm.top_token
        if target == "$echo_hash":
            if not wm.echo_counts:
                return None
            return max(wm.echo_counts, key=lambda h: wm.echo_counts[h])
        return target

    # -- firing -------------------------------------------------------------------

    def fire_cycle(self, memory: SymbolicMemory, oct_state: OctState,
                   gate, ledger, triggered_by: int | None) -> str | None:
        """Match productions, fire the highest-priority one (gate-checked)."""
        wm = self.working_memory(memory, oct_state)
        matched = [
            p for p in self.productions
            if CONDITIONS[p.condition](wm)
        ]
        if not matched:
            return None
        prod = sorted(matched, key=lambda p: (-p.priority, p.name))[0]
        action = dict(prod.action)
        action["target"] = self._resolve_target(action.get("target"), wm)

        allowed, reason = gate.decide(
            kind=action["type"], effect="write", source=f"soar:{prod.name}",
            triggered_by=triggered_by, oct_state=oct_state,
        )
        ledger.append("production_matched", {
            "production": prod.name, "action": action,
            "gate_allowed": allowed, "gate_reason": reason,
        })
        if not allowed:
            return prod.name

        if action["type"] == "push_goal":
            goal = self._push_goal(action["kind"], action["target"], float(action["priority"]))
            ledger.append("goal_pushed", {
                "goal_id": goal.id, "kind": goal.kind,
                "target": goal.target, "priority": goal.priority,
                "by": prod.name,
            })
        elif action["type"] == "complete_goal":
            for goal in self.active_goals():
                if goal.kind == action["kind"]:
                    if goal.kind == "reduce_pattern" and wm.counts.get(goal.target or "", 0) >= 2:
                        continue
                    goal.status = "complete"
                    ledger.append("goal_completed", {
                        "goal_id": goal.id, "kind": goal.kind,
                        "target": goal.target, "by": prod.name,
                    })
                    break
        return prod.name

    def run_cycles(self, memory: SymbolicMemory, oct_state: OctState,
                   gate, ledger, triggered_by: int | None,
                   max_cycles: int = 4) -> list[str]:
        fired = []
        for _ in range(max_cycles):
            name = self.fire_cycle(memory, oct_state, gate, ledger, triggered_by)
            if name is None:
                break
            fired.append(name)
        return fired

    # -- contradictions -------------------------------------------------------------

    def check_contradictions(self, memory: SymbolicMemory, ledger) -> list[dict]:
        """Detect contradictions against real memory + goals. Ledgered."""
        findings: list[dict] = []
        active = self.active_goals()
        reduces = {g.target: g for g in active if g.kind == "reduce_pattern"}
        for goal in active:
            if goal.kind == "maintain_pattern" and goal.target in reduces:
                other = reduces[goal.target]
                loser = goal if goal.priority <= other.priority else other
                loser.status = "dropped"
                finding = {
                    "type": "opposing_goals", "target": goal.target,
                    "dropped_goal": loser.id,
                }
                ledger.append("contradiction_resolved", finding)
                findings.append(finding)

        canon_tokens: set[str] = set()
        for frag in memory.fragments():
            if frag.canon:
                canon_tokens.update(frag.tokens)
        for frag in memory.fragments():
            if frag.canon:
                continue
            tokens = frag.tokens
            for i in range(len(tokens) - 1):
                if tokens[i] == "not" and tokens[i + 1] in canon_tokens:
                    finding = {
                        "type": "negation_vs_canon",
                        "fragment": frag.hash, "token": tokens[i + 1],
                    }
                    ledger.append("contradiction_detected", finding)
                    findings.append(finding)
                    break
        return findings
