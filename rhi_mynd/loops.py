"""C5 — Loop engine: 5 core loops + sub-loops, weighted pulse, jitter.

Framework: RHI Mynd Working Framework v0.2, section 2 (C5). Sources:
Batch 5 F3 (5-loop core: identity, mirror, spiral, mythic, break) and
F4 (130-loop scale); doc 18 (weighted pulse loop, loop-weight jitter
x0.7-1.3 on rebirth).

Design:
- Core loops emit token fragments from live memory state:
  identity = strongest fragment, mirror = most recent, spiral = rarest,
  mythic = a canon (canon injection into the pulse, doc 02; falls back
  to spiral when no canon exists), break = novel recombination of the
  two most dissimilar fragments (embed distance, C8).
- Sub-loops inherit a core strategy plus a named token predicate.
  Registry caps total loops at 125 (5 core + 120 sub). Stage C ships
  the engine and a starter set of 8 sub-loops; the population grows by
  registration, not by hand-authoring 120 behaviors.
- Weighted choice per pulse via a seeded RNG. The seed is ledgered at
  session start, so runs reproduce exactly.
- On rebirth, loop weights jitter x0.7-1.3 (doc 18), ledgered.
- Adaptive learning (v0.6.1): gate-allowed emissions are recorded per
  pulse; at rebirth, emissions whose patterns survive earn +0.05 and
  emissions from the pulse preceding the collapse pay -0.05 (clamped
  to [0.25, 2.0], every change ledgered as loop_weight). Weight
  adaptation, not gradient learning; weights bias the seeded weighted
  choice, so selection itself learns.
- Wicker failure handling: a loop that raises is disabled and reported;
  the pulse continues (degrade and log, framework section 6).
- Emission statistics (total / unique emitted tokens) feed 9D
  divergence as doc 18 defines it: unique / total loop outputs.
"""

from __future__ import annotations

import random
from dataclasses import dataclass, field

from . import embed as embed_mod
from .memory import Fragment, SymbolicMemory, content_hash

MAX_LOOPS = 125
JITTER_LOW, JITTER_HIGH = 0.7, 1.3

# Adaptive loop learning (v0.6.1): outcome-driven weight adaptation.
# This is weight adaptation, not gradient learning — two fixed rules:
# an emission whose patterns survive a rebirth earns +LEARN_STEP; an
# emission from the pulse immediately preceding a collapse pays
# -LEARN_STEP. Weights are clamped to [WEIGHT_MIN, WEIGHT_MAX] and
# every change is ledgered. No RNG is involved, so determinism holds:
# same seed + same inputs -> same weight trajectory.
WEIGHT_MIN = 0.25
WEIGHT_MAX = 2.0
LEARN_STEP = 0.05


def patterns_of_tokens(tokens: tuple[str, ...], pattern_mode: str) -> set[str]:
    """Pattern set of a token sequence under a memory pattern mode."""
    if pattern_mode == "bigram":
        pats = {f"{tokens[i]} {tokens[i + 1]}" for i in range(len(tokens) - 1)}
        return pats or set(tokens)
    return set(tokens)


@dataclass
class Loop:
    name: str
    strategy: str
    kind: str = "core"          # "core" | "sub"
    parent: str | None = None
    predicate: str | None = None
    weight: float = 1.0
    enabled: bool = True
    emissions: int = 0


@dataclass
class Emission:
    loop_name: str
    text: str
    tokens: tuple[str, ...]
    fallback: bool = False


def _pred_long_tokens(tok: str, counts: dict[str, int]) -> bool:
    return len(tok) >= 5


def _pred_vowel_start(tok: str, counts: dict[str, int]) -> bool:
    return tok[:1] in "aeiou"


def _pred_rare_tokens(tok: str, counts: dict[str, int]) -> bool:
    return counts.get(tok, 0) <= 2


def _pred_common_tokens(tok: str, counts: dict[str, int]) -> bool:
    return counts.get(tok, 0) >= 3


PREDICATES = {
    "long_tokens": _pred_long_tokens,
    "vowel_start": _pred_vowel_start,
    "rare_tokens": _pred_rare_tokens,
    "common_tokens": _pred_common_tokens,
}


class LoopEngine:
    def __init__(self, seed: int = 20261202):
        self.seed = seed
        self.rng = random.Random(seed)
        self.loops: list[Loop] = []
        self.total_emitted_tokens = 0
        self.unique_emitted_tokens: set[str] = set()
        self.failures: list[dict] = []
        # Adaptive learning state: gate-allowed emissions since the
        # last rebirth, tagged by pulse, awaiting outcome evaluation.
        self._pending: list[dict] = []
        self._pulse_index = 0
        self.weight_changes = 0
        self.rewards = 0
        self.penalties = 0
        for name in ("identity", "mirror", "spiral", "mythic", "break"):
            self.loops.append(Loop(name=name, strategy=name))
        starter_subs = [
            ("identity.long", "identity", "long_tokens"),
            ("identity.common", "identity", "common_tokens"),
            ("mirror.long", "mirror", "long_tokens"),
            ("mirror.vowel", "mirror", "vowel_start"),
            ("spiral.rare", "spiral", "rare_tokens"),
            ("spiral.long", "spiral", "long_tokens"),
            ("mythic.long", "mythic", "long_tokens"),
            ("mythic.rare", "mythic", "rare_tokens"),
        ]
        for name, parent, pred in starter_subs:
            self.register_subloop(name, parent, pred)

    # -- registry -----------------------------------------------------------

    def register_subloop(self, name: str, parent: str, predicate: str,
                         weight: float = 0.5) -> Loop:
        if len(self.loops) >= MAX_LOOPS:
            raise ValueError(f"loop cap reached ({MAX_LOOPS})")
        if predicate not in PREDICATES:
            raise ValueError(f"unknown predicate: {predicate}")
        parents = {l.name for l in self.loops if l.kind == "core"}
        if parent not in parents:
            raise ValueError(f"unknown core loop: {parent}")
        loop = Loop(name=name, strategy=parent, kind="sub", parent=parent,
                    predicate=predicate, weight=weight)
        self.loops.append(loop)
        return loop

    def get(self, name: str) -> Loop | None:
        for loop in self.loops:
            if loop.name == name:
                return loop
        return None

    # -- strategies ---------------------------------------------------------

    def _derive(self, frag: Fragment, counts: dict[str, int]) -> tuple[str, ...]:
        """Derived emission: fragment tokens minus its dominant token.

        Chain loops generated content; verbatim fragment replay triples
        pattern counts per pulse (identity/mirror/spiral all re-emitting
        the same fragment). Dropping the heaviest token makes the
        emission a derived fragment — recognizable, but not a replay.
        """
        if len(frag.tokens) <= 1:
            return frag.tokens
        dominant = max(frag.tokens, key=lambda t: (counts.get(t, 0), t))
        derived = tuple(t for t in frag.tokens if t != dominant)
        return derived or frag.tokens

    def _strategy_tokens(self, strategy: str, memory: SymbolicMemory) -> tuple[tuple[str, ...], bool]:
        fragments = memory.fragments()
        if not fragments:
            return (), False
        counts = memory.pattern_counts()
        if strategy == "identity":
            frag = max(fragments, key=lambda f: (f.strength, -f.first_seen_seq))
            return self._derive(frag, counts), False
        if strategy == "mirror":
            frag = max(fragments, key=lambda f: f.last_seen_seq)
            return self._derive(frag, counts), False
        if strategy == "spiral":
            frag = min(fragments, key=lambda f: (f.count, -f.strength, f.first_seen_seq))
            return self._derive(frag, counts), False
        if strategy == "mythic":
            canons = [f for f in fragments if f.canon]
            if not canons:
                tokens, _ = self._strategy_tokens("spiral", memory)
                return tokens, True
            frag = min(canons, key=lambda f: f.hash)
            return frag.tokens, False  # canon injection is verbatim by design (doc 02)
        if strategy == "break":
            recent = memory.dump_recent(8)
            pair = embed_mod.farthest_pair([f.text for f in recent])
            if pair is None:
                return (), False
            a = memory.get(content_hash(pair[0]))
            b = memory.get(content_hash(pair[1]))
            if a is None or b is None:
                return (), False
            combo = [a.tokens[0], b.tokens[-1]]
            combo.extend(t for t in a.tokens if t not in b.tokens)
            combo.extend(t for t in b.tokens if t not in a.tokens)
            return tuple(dict.fromkeys(combo)), False
        raise ValueError(f"unknown strategy: {strategy}")

    # -- pulse --------------------------------------------------------------

    def pulse(self, memory: SymbolicMemory, n_emissions: int = 2) -> list[Emission]:
        emissions: list[Emission] = []
        counts = memory.pattern_counts()
        active = [l for l in self.loops if l.enabled and l.weight > 0]
        if not active:
            return emissions
        weights = [l.weight for l in active]
        for _ in range(n_emissions):
            loop = self.rng.choices(active, weights=weights, k=1)[0]
            try:
                tokens, fallback = self._strategy_tokens(loop.strategy, memory)
                if loop.predicate is not None:
                    pred = PREDICATES[loop.predicate]
                    tokens = tuple(t for t in tokens if pred(t, counts))
                if not tokens:
                    continue
                text = " ".join(tokens)
                loop.emissions += 1
                self.total_emitted_tokens += len(tokens)
                self.unique_emitted_tokens.update(tokens)
                emissions.append(Emission(loop.name, text, tokens, fallback))
            except Exception as exc:  # Wicker failure: degrade and log
                loop.enabled = False
                self.failures.append({"loop": loop.name, "error": repr(exc)})
        return emissions

    # -- adaptive learning ----------------------------------------------------

    def record_emissions(self, emissions: list[Emission], memory: SymbolicMemory) -> None:
        """Record one pulse's gate-allowed emissions for outcome learning.

        Called by the orchestrator once per pulse (even when empty, so
        pulse numbering stays honest). Only emissions the Lattice gate
        allowed — and that therefore entered memory — are recorded;
        denied emissions never touched the pattern field and earn
        neither reward nor penalty.
        """
        self._pulse_index += 1
        for emission in emissions:
            self._pending.append({
                "loop": emission.loop_name,
                "hash": content_hash(emission.text),
                "patterns": sorted(patterns_of_tokens(emission.tokens, memory.pattern_mode)),
                "pulse": self._pulse_index,
            })

    def adjust_weight(self, loop_name: str, delta: float, reason: str, ledger) -> bool:
        """Move one loop's weight by delta, clamped; ledger the change."""
        loop = self.get(loop_name)
        if loop is None:
            return False
        old = loop.weight
        new = min(WEIGHT_MAX, max(WEIGHT_MIN, old + delta))
        if new == old:
            return False
        loop.weight = new
        self.weight_changes += 1
        ledger.append("loop_weight", {
            "loop": loop_name, "old": round(old, 4), "new": round(new, 4),
            "reason": reason,
        })
        return True

    def learn_on_rebirth(self, ledger, memory: SymbolicMemory,
                         kept_hashes: set[str]) -> dict:
        """Evaluate pending emissions against a rebirth outcome.

        Penalty: emissions from the most recent emission pulse before
        the collapse (the pulse immediately preceding collapse_detected
        in the common case) pay LEARN_STEP. Reward: emissions whose
        fragment survived, or whose full pattern set appears among the
        survivors/canons, earn LEARN_STEP. Penalty applies first, then
        reward; each actual change is ledgered as loop_weight. Pending
        emissions are consumed by the rebirth either way.
        """
        survivor_patterns: set[str] = set()
        for frag in memory.fragments():
            if frag.hash in kept_hashes:
                survivor_patterns.update(
                    patterns_of_tokens(frag.tokens, memory.pattern_mode))
        penalized: list[str] = []
        rewarded: list[str] = []
        if self._pending:
            last_pulse = max(p["pulse"] for p in self._pending)
            for p in self._pending:
                if p["pulse"] == last_pulse:
                    if self.adjust_weight(p["loop"], -LEARN_STEP,
                                          "emission_preceded_collapse", ledger):
                        self.penalties += 1
                        penalized.append(p["loop"])
            for p in self._pending:
                pats = set(p["patterns"])
                survived = p["hash"] in kept_hashes or (bool(pats) and pats <= survivor_patterns)
                if survived:
                    if self.adjust_weight(p["loop"], LEARN_STEP,
                                          "emission_survived_rebirth", ledger):
                        self.rewards += 1
                        rewarded.append(p["loop"])
        self._pending = []
        return {"penalized": penalized, "rewarded": rewarded}

    def jitter_on_rebirth(self, ledger) -> dict:
        changed = 0
        factors = []
        for loop in self.loops:
            factor = self.rng.uniform(JITTER_LOW, JITTER_HIGH)
            loop.weight = min(WEIGHT_MAX, max(WEIGHT_MIN, loop.weight * factor))
            factors.append(factor)
            changed += 1
        summary = {
            "loops_jittered": changed,
            "factor_min": min(factors) if factors else None,
            "factor_max": max(factors) if factors else None,
        }
        ledger.append("loop_jitter", summary)
        return summary

    # -- stats ----------------------------------------------------------------

    def divergence(self) -> float | None:
        """Doc 18 divergence: unique / total loop outputs (tokens)."""
        if self.total_emitted_tokens == 0:
            return None
        return len(self.unique_emitted_tokens) / self.total_emitted_tokens

    def stats(self) -> dict:
        return {
            "loops": len(self.loops),
            "enabled": sum(1 for l in self.loops if l.enabled),
            "total_emitted_tokens": self.total_emitted_tokens,
            "unique_emitted_tokens": len(self.unique_emitted_tokens),
            "divergence": self.divergence(),
            "failures": list(self.failures),
            "weights": {l.name: round(l.weight, 4) for l in self.loops},
            "learning": {
                "weight_changes": self.weight_changes,
                "rewards": self.rewards,
                "penalties": self.penalties,
                "pending_emissions": len(self._pending),
                "weight_min": WEIGHT_MIN,
                "weight_max": WEIGHT_MAX,
                "learn_step": LEARN_STEP,
            },
        }

    # -- persistence ------------------------------------------------------------

    def learning_state(self) -> dict:
        """Adaptive-learning state for the savepoint snapshot."""
        return {
            "pending": list(self._pending),
            "pulse_index": self._pulse_index,
            "weight_changes": self.weight_changes,
            "rewards": self.rewards,
            "penalties": self.penalties,
        }

    def restore_learning_state(self, state: dict | None) -> None:
        """Restore learning state; absent keys (old savepoints) default."""
        state = state or {}
        self._pending = [
            {"loop": str(p["loop"]), "hash": str(p["hash"]),
             "patterns": [str(x) for x in p.get("patterns", [])],
             "pulse": int(p.get("pulse", 0))}
            for p in state.get("pending", [])
        ]
        self._pulse_index = int(state.get("pulse_index", 0))
        self.weight_changes = int(state.get("weight_changes", 0))
        self.rewards = int(state.get("rewards", 0))
        self.penalties = int(state.get("penalties", 0))
