# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
"""C6 — OCT-1 coherence monitor.

Framework: RHI Mynd Working Framework v0.2, section 5.
OCT-1 is the framework's canonical OCT (ruled 2026-12-02, Q5):

    C = sum of squared pattern counts
    M = number of unique patterns
    T = 15.0 (ruled 2026-12-02, Q3; doc 29's 10.0 is a default artifact)
    drag = M / C when C > M, else 1.0
    collapse when C > T

Constraint that matters: under OCT-1, C >= M always (a sum of squares of
integer counts >= 1 cannot be smaller than the count of distinct
patterns). Any state showing C < M is not an OCT-1 output — that is
exactly how the chain's simulation octet fails its own math. The monitor
asserts the invariant so a violation surfaces as a bug, not a result.

Calibration note (Q3 ruling): T = 15.0 is the canonical starting value,
not a measured constant. T is ultimately empirical; Stage C run data may
move it by logged revision.
"""

from __future__ import annotations

from dataclasses import dataclass

DEFAULT_THRESHOLD = 15.0  # chain value; calibrated framework default is 240/bigram (mind.py)


@dataclass(frozen=True)
class OctState:
    C: float
    M: int
    drag: float
    threshold: float
    collapsed: bool

    def to_json(self) -> dict:
        return {
            "C": self.C,
            "M": self.M,
            "drag": self.drag,
            "threshold": self.threshold,
            "collapsed": self.collapsed,
        }


def compute(pattern_counts: dict[str, int], threshold: float = DEFAULT_THRESHOLD,
            require_drag: bool = False) -> OctState:
    """Compute the OCT-1 state from pattern tallies.

    require_drag=False is chain OCT-1 (collapse iff C > T). With
    require_drag=True, collapse also requires C > M (drag < 1): pure
    novelty growth (C == M) does not collapse. The variant exists for
    Stage C calibration; the framework default stays chain OCT-1 until
    B rules otherwise.
    """
    counts = [c for c in pattern_counts.values() if c > 0]
    C = float(sum(c * c for c in counts))
    M = len(counts)
    # Invariant: C >= M for integer counts >= 1. A violation means the
    # tallies are corrupt; fail loudly rather than report a fake state.
    assert C >= M, f"OCT-1 invariant violated: C={C} < M={M}"
    drag = (M / C) if C > M else 1.0
    collapsed = C > threshold and (not require_drag or C > M)
    return OctState(
        C=C,
        M=M,
        drag=drag,
        threshold=threshold,
        collapsed=collapsed,
    )


class OctMonitor:
    """Stateful OCT-1 monitor over a SymbolicMemory."""

    def __init__(self, threshold: float = DEFAULT_THRESHOLD, require_drag: bool = False):
        self.threshold = threshold
        self.require_drag = require_drag
        self.state = compute({}, threshold, require_drag)

    def update(self, memory) -> OctState:
        self.state = compute(memory.pattern_counts(), self.threshold, self.require_drag)
        return self.state
