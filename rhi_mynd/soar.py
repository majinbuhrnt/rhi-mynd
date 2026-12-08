# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
"""C2 — SOAR: production rules, goal stack, contradiction checks.

Framework: RHI Mynd Working Framework v0.2, section 2 (C2). Working
memory is a view over REAL C1 memory — the chain's SOAR checked
contradictions against a fresh empty memory (docs 30/12/18), so its
checks could never fire. That bug is fixed here by construction:
conditions read live pattern counts, OCT state, canon echoes, and the
goal stack.

Honest scope: production matching/firing with preference-based
operator selection, a goal stack, impasse emission (v1.4.0), and
contradiction detection/resolution. No chunking and no learning
beyond CLARION's bottom-up extraction (C4). Goal strength (sum of
active goal priorities) feeds 9D.

Impasses (v1.4.0, Fix 3b): when operator selection cannot proceed
— no production matches an active goal (no_operator), top
preferences tie across distinct actions (tie), every matched
candidate is rejected (rejection: explicit preference rejection
or Lattice gate denial), or the selected operator produces no
goal-state change (no_change) — the layer emits a structured,
ledgered soar_impasse naming the missing knowledge. Research gap
detection routes open impasses into research goals (trigger
soar_impasse); a research claim that resolves the missing
knowledge ledgers impasse_resolved. Impasses dedupe by signature
while open, so a stuck pulse does not spam the ledger.

Every goal push/completion is a write action and passes the Lattice
gate (triggered_by required — capability is not initiative).
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass, field

from .memory import SymbolicMemory
from .oct1 import OctState

# -- topic normalization (v1.5.4 goal hygiene) --------------------------------
# Research goals dedupe by normalized topic: lowercase, accents
# folded, punctuation stripped, stopwords removed, token-set key
# (order-insensitive). "What is the national bird?" and "national
# bird" are the same goal; B's v1.5.3 field test accumulated
# 1000+ open goals partly because dedup compared raw strings.

_TOPIC_STOPWORDS = frozenset({
    "the", "a", "an", "and", "or", "of", "to", "in", "is", "it",
    "that", "this", "with", "for", "on", "are", "was", "were",
    "be", "by", "at", "as", "from", "not", "but", "what", "when",
    "where", "who", "how", "why", "which", "whose", "whom", "can",
    "do", "does", "did", "i", "you", "we", "they", "he", "she",
    "my", "your", "its", "me", "us", "them", "so", "if", "then",
    "than", "into", "about", "over", "under", "again", "once",
    "all", "any", "please", "tell",
})


def normalize_topic(topic: str) -> str:
    """Normalized topic string: lowercase, accent-folded,
    punctuation stripped, whitespace collapsed."""
    text = unicodedata.normalize("NFKD", str(topic or ""))
    text = "".join(ch for ch in text
                   if not unicodedata.combining(ch))
    text = text.lower().replace("’", "'")
    text = re.sub(r"[^a-z0-9' ]+", " ", text)
    return " ".join(text.split())


def topic_key(topic: str) -> tuple:
    """Dedupe key for a goal topic: sorted content-token tuple.

    Stopwords carry no topic signal, so they are removed; when
    removal empties the topic (e.g. "what is it"), the full
    normalized token tuple is the key so distinct empties do
    not collapse into one another."""
    tokens = normalize_topic(topic).split()
    content = sorted({tok for tok in tokens
                      if tok not in _TOPIC_STOPWORDS})
    if content:
        return tuple(content)
    return tuple(sorted(set(tokens)))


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
    # Operator-selection preferences (v1.4.0): `preference` overrides
    # the derived preference (priority + action/goal priority) when
    # set; `rejected` marks a candidate preference semantics reject
    # outright (SOAR rejection impasse when all candidates reject).
    preference: float | None = None
    rejected: bool = False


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


IMPASSE_TYPES = ("no_operator", "tie", "no_change", "rejection")


class Soar:
    def __init__(self):
        self.goals: list[Goal] = []
        self._next_goal_id = 1
        # Open impasses (v1.4.0): structured records keyed by
        # signature for dedupe; resolved impasses leave the list
        # (the ledger keeps both events forever).
        self.impasses: list[dict] = []
        self._next_impasse_id = 1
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

    def dedupe_goals(self) -> list[dict]:
        """Drop active SOAR goals duplicating an earlier active
        goal by (kind, normalized target) (v1.5.4). Keeps the
        earliest goal; later duplicates are marked dropped.
        Returns the dropped records [{goal_id, kind, target,
        kept_goal_id}]. Single pass."""
        seen: dict[tuple, Goal] = {}
        dropped: list[dict] = []
        for goal in self.goals:
            if goal.status != "active":
                continue
            key = (goal.kind,
                   topic_key(goal.target) if goal.target else ())
            kept = seen.get(key)
            if kept is None:
                seen[key] = goal
                continue
            goal.status = "dropped"
            dropped.append({
                "goal_id": goal.id, "kind": goal.kind,
                "target": goal.target, "kept_goal_id": kept.id,
            })
        return dropped

    def _resolve_target(self, target, wm: WorkingMemory):
        if target == "$top_token":
            return wm.top_token
        if target == "$echo_hash":
            if not wm.echo_counts:
                return None
            return max(wm.echo_counts, key=lambda h: wm.echo_counts[h])
        return target

    # -- impasses (v1.4.0) --------------------------------------------------------

    @staticmethod
    def _impasse_signature(impasse_type: str, goal_kind, goal_target,
                           topic: str, needed_patterns, candidate_names):
        return (
            impasse_type,
            goal_kind or "",
            goal_target or "",
            " ".join(str(topic).lower().split()),
            tuple(sorted(needed_patterns or [])),
            tuple(sorted(candidate_names or [])),
        )

    def emit_impasse(self, ledger, impasse_type: str, *,
                     goal: Goal | None = None,
                     topic: str,
                     needed_patterns=None,
                     candidates=None,
                     reason: str = "",
                     triggered_by: int | None = None,
                     context: dict | None = None) -> dict | None:
        """Ledger a structured impasse; dedupe while an identical
        impasse is open. Returns the record, or None if deduped."""
        if impasse_type not in IMPASSE_TYPES:
            raise ValueError(f"unknown impasse type: {impasse_type}")
        needed = sorted({str(p) for p in (needed_patterns or []) if p})
        cand = list(candidates or [])
        signature = self._impasse_signature(
            impasse_type,
            goal.kind if goal else None,
            goal.target if goal else None,
            topic, needed, [c.get("name", "") for c in cand])
        for open_imp in self.impasses:
            if open_imp.get("signature") == signature:
                return None
        record = {
            "impasse_id": self._next_impasse_id,
            "type": impasse_type,
            "goal_id": goal.id if goal else None,
            "goal_kind": goal.kind if goal else None,
            "goal_target": goal.target if goal else None,
            "topic": topic,
            "needed_patterns": needed,
            "candidates": cand,
            "reason": reason,
            "triggered_by": triggered_by,
        }
        if context:
            record.update(context)
        entry = ledger.append("soar_impasse", record)
        record["seq"] = int(entry["seq"])
        record["signature"] = signature
        self._next_impasse_id += 1
        self.impasses.append(record)
        return record

    def resolve_impasse(self, ledger, impasse_seq: int,
                        resolution: dict) -> bool:
        """Close an open impasse by ledger seq. Returns True if closed."""
        for i, record in enumerate(self.impasses):
            if record.get("seq") == impasse_seq:
                ledger.append("impasse_resolved", {
                    "impasse_seq": impasse_seq,
                    "impasse_id": record["impasse_id"],
                    "type": record["type"],
                    "topic": record["topic"],
                    **resolution,
                })
                del self.impasses[i]
                return True
        return False

    def open_impasses(self) -> list[dict]:
        return [dict(r) for r in self.impasses]

    def restore_impasses(self, records, next_impasse_id: int = 1) -> None:
        self.impasses = []
        for r in records or []:
            record = dict(r)
            record["signature"] = self._impasse_signature(
                record.get("type", ""),
                record.get("goal_kind"),
                record.get("goal_target"),
                record.get("topic", ""),
                record.get("needed_patterns", []),
                [c.get("name", "") for c in record.get("candidates", [])])
            self.impasses.append(record)
        self._next_impasse_id = int(next_impasse_id)

    @staticmethod
    def open_impasses_from_ledger(entries) -> list[dict]:
        """Reconstruct open impasses from ledger entries (restart path)."""
        resolved = {e["data"].get("impasse_seq") for e in entries
                    if e["event"] == "impasse_resolved"}
        open_records = []
        for e in entries:
            if e["event"] == "soar_impasse" and e["seq"] not in resolved:
                record = dict(e["data"])
                record["seq"] = int(e["seq"])
                open_records.append(record)
        return open_records

    def _missing_for_goal(self, goal: Goal, wm: WorkingMemory,
                          memory: SymbolicMemory) -> tuple[str, list[str]]:
        """The knowledge an impasse on `goal` is missing: a research
        topic plus the patterns a resolving claim should carry."""
        if goal.kind == "seek_novelty":
            if wm.top_token:
                return f"understand {wm.top_token}", [wm.top_token]
            return "seek novelty", []
        if goal.kind == "reduce_pattern" and goal.target:
            return f"reduce pattern {goal.target}", [goal.target]
        if goal.kind == "protect_canon" and goal.target:
            frag = memory.get(goal.target)
            if frag is not None:
                return frag.text, list(frag.tokens[:4])
            return f"protect canon {goal.target[:8]}", []
        if goal.target:
            return f"{goal.kind} {goal.target}", [str(goal.target)]
        return goal.kind, []

    def _top_active_goal(self) -> Goal | None:
        active = self.active_goals()
        if not active:
            return None
        return sorted(active, key=lambda g: (-g.priority, g.id))[0]

    def _preference(self, prod: Production, action: dict,
                    wm: WorkingMemory) -> float:
        """Operator preference: explicit override, else production
        priority plus the action's own priority (push) or the
        priority of the goal it would complete — so two completion
        productions at equal priority distinguish by the goals
        they serve, and only true equals tie."""
        if prod.preference is not None:
            return float(prod.preference)
        base = float(prod.priority)
        if action.get("type") == "push_goal":
            return base + float(action.get("priority", 0.0))
        if action.get("type") == "complete_goal":
            goals = [g for g in wm.goals
                     if g.kind == action.get("kind") and g.status == "active"]
            if goals:
                return base + max(g.priority for g in goals)
        return base

    @staticmethod
    def _action_signature(action: dict):
        return (action.get("type"), action.get("kind"), action.get("target"))

    def _goal_state(self):
        return (tuple((g.id, g.kind, g.target, g.status) for g in self.goals),
                self._next_goal_id)

    @staticmethod
    def _candidate_record(prod: Production, action: dict,
                          preference: float) -> dict:
        return {"name": prod.name, "priority": prod.priority,
                "preference": preference, "action": dict(action)}

    # -- firing -------------------------------------------------------------------

    def fire_cycle(self, memory: SymbolicMemory, oct_state: OctState,
                   gate, ledger, triggered_by: int | None) -> str | None:
        """Select an operator by preference and fire it (gate-checked).

        Selection failures emit structured impasses (v1.4.0):
        no_operator when an active goal matches nothing, tie when
        top preferences collide across distinct actions, rejection
        when every candidate is preference- or gate-rejected, and
        no_change when the fired operator leaves goal state
        untouched (including a duplicate subgoal push). Returns
        the fired production name, the top candidate name on gate
        rejection (historical contract: the production matched),
        or None when no operator was selected.
        """
        wm = self.working_memory(memory, oct_state)
        matched = [
            p for p in self.productions
            if CONDITIONS[p.condition](wm)
        ]
        if not matched:
            goal = self._top_active_goal()
            if goal is not None:
                topic, needed = self._missing_for_goal(goal, wm, memory)
                self.emit_impasse(
                    ledger, "no_operator", goal=goal, topic=topic,
                    needed_patterns=needed,
                    reason="no production matches the active goal",
                    triggered_by=triggered_by)
            return None

        candidates = []
        for prod in matched:
            action = dict(prod.action)
            action["target"] = self._resolve_target(action.get("target"), wm)
            candidates.append((prod, action, self._preference(prod, action, wm)))
        eligible = [c for c in candidates if not c[0].rejected]
        goal = self._top_active_goal()
        if not eligible:
            topic, needed = (self._missing_for_goal(goal, wm, memory)
                             if goal else ("operator selection", []))
            self.emit_impasse(
                ledger, "rejection", goal=goal, topic=topic,
                needed_patterns=needed,
                candidates=[self._candidate_record(p, a, pref)
                            for p, a, pref in candidates],
                reason="all matched productions rejected by preference",
                triggered_by=triggered_by)
            return None

        top_pref = max(pref for _p, _a, pref in eligible)
        top = [c for c in eligible if c[2] == top_pref]
        if len({self._action_signature(a) for _p, a, _pref in top}) > 1:
            topic, needed = (self._missing_for_goal(goal, wm, memory)
                             if goal else ("operator selection", []))
            self.emit_impasse(
                ledger, "tie", goal=goal, topic=topic,
                needed_patterns=needed,
                candidates=[self._candidate_record(p, a, pref)
                            for p, a, pref in top],
                reason="tied preferences across distinct actions, no tie-break",
                triggered_by=triggered_by)
            return None

        ordered = sorted(eligible, key=lambda c: (-c[2], c[0].name))
        before = self._goal_state()
        denials: list[str] = []
        for prod, action, _pref in ordered:
            allowed, reason = gate.decide(
                kind=action["type"], effect="write", source=f"soar:{prod.name}",
                triggered_by=triggered_by, oct_state=oct_state,
            )
            ledger.append("production_matched", {
                "production": prod.name, "action": action,
                "gate_allowed": allowed, "gate_reason": reason,
            })
            if not allowed:
                denials.append(f"{prod.name}: {reason}")
                continue
            changed = self._apply_action(prod, action, wm, ledger)
            if not changed or self._goal_state() == before:
                imp_goal = goal
                if action.get("type") == "push_goal":
                    imp_goal = next(
                        (g for g in self.active_goals()
                         if g.kind == action.get("kind")
                         and g.target == action.get("target")), goal)
                topic, needed = (self._missing_for_goal(imp_goal, wm, memory)
                                 if imp_goal else ("operator selection", []))
                self.emit_impasse(
                    ledger, "no_change", goal=imp_goal, topic=topic,
                    needed_patterns=needed,
                    candidates=[self._candidate_record(prod, action, _pref)],
                    reason="operator produced no goal-state change",
                    triggered_by=triggered_by)
            return prod.name

        topic, needed = (self._missing_for_goal(goal, wm, memory)
                         if goal else ("operator selection", []))
        self.emit_impasse(
            ledger, "rejection", goal=goal, topic=topic,
            needed_patterns=needed,
            candidates=[self._candidate_record(p, a, pref)
                        for p, a, pref in ordered],
            reason="all candidates gate-denied: " + "; ".join(denials),
            triggered_by=triggered_by)
        return ordered[0][0].name

    def _apply_action(self, prod: Production, action: dict,
                      wm: WorkingMemory, ledger) -> bool:
        """Apply a gate-allowed action. Returns True if goal state changed."""
        if action["type"] == "push_goal":
            # A duplicate subgoal cannot be created: the goal
            # already exists, so the operator changes nothing.
            # Comparison is by normalized target (v1.5.4), so
            # case/punctuation variants of one target dedupe.
            new_key = topic_key(action["target"]) \
                if action["target"] else ()
            if any(g.kind == action["kind"]
                   and (topic_key(g.target) if g.target else ())
                   == new_key
                   and g.status == "active" for g in self.goals):
                return False
            goal = self._push_goal(action["kind"], action["target"],
                                   float(action["priority"]))
            ledger.append("goal_pushed", {
                "goal_id": goal.id, "kind": goal.kind,
                "target": goal.target, "priority": goal.priority,
                "by": prod.name,
            })
            return True
        if action["type"] == "complete_goal":
            for goal in self.active_goals():
                if goal.kind == action["kind"]:
                    if goal.kind == "reduce_pattern" and wm.counts.get(goal.target or "", 0) >= 2:
                        continue
                    goal.status = "complete"
                    ledger.append("goal_completed", {
                        "goal_id": goal.id, "kind": goal.kind,
                        "target": goal.target, "by": prod.name,
                    })
                    return True
            return False
        return False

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
