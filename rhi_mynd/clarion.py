# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
"""C4 — CLARION: explicit rules over an implicit pattern field.

Framework: RHI Mynd Working Framework v0.2, section 2 (C4). CLARION's
dual structure maps onto Stage C state directly:
- Implicit (subsymbolic) system: the spiral pattern-frequency field.
- Explicit (rule) system: SOAR productions (C2).

Metrics (Stage C operationalizations — doc 18 named implicit diversity
and explicit coverage but the chain never computed them from a real
run, so no canonical formula exists to inherit; these definitions are
ours, stated plainly):
- implicit_diversity = normalized entropy of the implicit field,
  H / log2(M) in [0, 1] (0 when M <= 1).
- explicit_coverage = fraction of spiral patterns covered by at least
  one production's declared patterns or an active goal target.

Bottom-up learning: a pattern with sustained exposure gets an extracted
production (attend_<token> -> maintain_pattern goal). Exposure is read
from the ledger's input history, not live counts: OCT rebirth prunes
persistent patterns precisely because they are persistent, so live-count
streaks can never accrue (Stage C demo finding, 2026-12-02). The
implicit system learns from exposure history, which pruning cannot
erase. Rule: cumulative ledger occurrences >= 8, the token appeared in
each of the last 3 pulses' inputs, AND its live pattern count is >= 5
at observe time (sustained AND currently strong — exposure alone
extracts a rule for every frequent token). Extraction is a write action
and passes the Lattice gate. Cap: 20 extracted rules.
"""

from __future__ import annotations

import math

from .memory import SymbolicMemory
from .soar import CONDITIONS, Production, Soar

EXTRACTION_COUNT = 8
EXTRACTION_STREAK = 3
EXTRACTION_LIVE_MIN = 5
MAX_EXTRACTED = 20


class Clarion:
    def __init__(self):
        self._streaks: dict[str, int] = {}
        self._cumulative: dict[str, int] = {}
        self._last_seq: int = -1
        self.extracted: list[str] = []

    # -- metrics ---------------------------------------------------------------

    def implicit_diversity(self, memory: SymbolicMemory) -> float:
        counts = memory.pattern_counts()
        total = sum(counts.values())
        m = len(counts)
        if total == 0 or m <= 1:
            return 0.0
        entropy = -sum((c / total) * math.log2(c / total) for c in counts.values())
        return entropy / math.log2(m)

    def covered_patterns(self, soar: Soar) -> set[str]:
        covered: set[str] = set()
        for prod in soar.productions:
            covered.update(prod.patterns)
        for goal in soar.active_goals():
            if goal.target and len(goal.target) <= 32 and " " not in goal.target:
                covered.add(goal.target)
        return covered

    def explicit_coverage(self, memory: SymbolicMemory, soar: Soar) -> float:
        # Token-level: productions attend to tokens regardless of the
        # pattern granularity OCT monitors.
        counts = self._live_token_counts(memory)
        if not counts:
            return 0.0
        covered = self.covered_patterns(soar)
        hit = sum(1 for tok in counts if tok in covered)
        return hit / len(counts)

    def metrics(self, memory: SymbolicMemory, soar: Soar) -> dict:
        return {
            "implicit_diversity": self.implicit_diversity(memory),
            "explicit_coverage": self.explicit_coverage(memory, soar),
        }

    # -- bottom-up extraction ------------------------------------------------------

    def _live_token_counts(self, memory: SymbolicMemory) -> dict[str, int]:
        """Token-level spiral counts, independent of pattern granularity.

        The implicit field is token-level; pattern_counts() keys are
        bigrams in bigram mode, which would starve extraction (found in
        calibration, 2026-12-02). Includes canon echoes.
        """
        counts: dict[str, int] = {}
        for frag in memory.fragments():
            if frag.canon:
                continue
            for tok in frag.tokens:
                counts[tok] = counts.get(tok, 0) + frag.count
        for h, echo_n in memory.echo_counts().items():
            frag = memory.get(h)
            if frag is not None:
                for tok in frag.tokens:
                    counts[tok] = counts.get(tok, 0) + echo_n
        return counts

    def observe(self, memory: SymbolicMemory, soar: Soar, gate, ledger,
                triggered_by: int | None, oct_state) -> list[str]:
        """Update exposure streaks from ledger history; extract rules.

        Reads input events appended since the last observe() call.
        A token's streak increments when it appeared in this pulse's
        inputs and its cumulative ledger occurrences reach the threshold;
        absence this pulse resets the streak (persistence means
        consecutive exposure).
        """
        from .memory import tokenize

        seen_this_pulse: set[str] = set()
        for entry in ledger.entries():
            seq = int(entry["seq"])
            if seq <= self._last_seq:
                continue
            self._last_seq = seq
            if entry["event"] != "input":
                continue
            for tok in tokenize(entry["data"].get("text", "")):
                self._cumulative[tok] = self._cumulative.get(tok, 0) + 1
                seen_this_pulse.add(tok)
        for tok in list(self._streaks):
            if tok not in seen_this_pulse:
                self._streaks[tok] = 0
        for tok in seen_this_pulse:
            if self._cumulative.get(tok, 0) >= EXTRACTION_COUNT:
                self._streaks[tok] = self._streaks.get(tok, 0) + 1

        covered = self.covered_patterns(soar)
        live_counts = self._live_token_counts(memory)
        newly: list[str] = []
        for tok, streak in sorted(self._streaks.items()):
            if streak < EXTRACTION_STREAK or tok in covered:
                continue
            if live_counts.get(tok, 0) < EXTRACTION_LIVE_MIN:
                continue
            if len(self.extracted) >= MAX_EXTRACTED:
                break
            allowed, reason = gate.decide(
                kind="extract_rule", effect="write", source="clarion",
                triggered_by=triggered_by, oct_state=oct_state,
            )
            ledger.append("rule_extraction_checked", {
                "token": tok, "streak": streak,
                "gate_allowed": allowed, "gate_reason": reason,
            })
            if not allowed:
                continue
            cond_name = f"attend_{tok}"
            CONDITIONS[cond_name] = (
                lambda wm, t=tok: wm.counts.get(t, 0) >= EXTRACTION_COUNT
                and not any(
                    g.kind == "maintain_pattern" and g.target == t and g.status == "active"
                    for g in wm.goals
                )
            )
            soar.productions.append(Production(
                name=cond_name, priority=3.0, condition=cond_name,
                action={"type": "push_goal", "kind": "maintain_pattern",
                        "target": tok, "priority": 1.0},
                patterns=[tok],
            ))
            self.extracted.append(cond_name)
            newly.append(cond_name)
            ledger.append("rule_extracted", {"rule": cond_name, "token": tok})
            covered.add(tok)
        return newly
