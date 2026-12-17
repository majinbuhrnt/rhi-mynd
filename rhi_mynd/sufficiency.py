# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
"""Sufficiency router v1 (build plan 2026-12-15, section 2.3).

Monitor-control, deterministic: evidence signals from a retrieval
packet route to exactly one of ANSWER / CAVEAT / ABSTAIN / ASK /
REPAIR. The router judges packet sufficiency before answer
quality (store vs answer divergence): a packet whose provenance
is incomplete or whose top hit is correction-flagged is a store
problem (REPAIR), not a weak answer. Derived-only evidence
(loop echoes / paraphrases with no source hit) can never answer:
it abstains, however fluent it would sound.

Pure stdlib, no model, no store access. Signals are supplied by
the caller (see signals_from_hits for the api.ask hit shape);
the same signals always route the same way, with reasons named.

Honest scope: thresholds below are uncalibrated v1 defaults,
chosen to be explicit and testable, not measured. Calibration
(false-answer vs false-reject rates on a frozen set) is future
work per the plan; until then no threshold here is a claim.
"""

from __future__ import annotations

from dataclasses import dataclass

ANSWER = "ANSWER"
CAVEAT = "CAVEAT"
ABSTAIN = "ABSTAIN"
ASK = "ASK"
REPAIR = "REPAIR"
ROUTES = (ANSWER, CAVEAT, ABSTAIN, ASK, REPAIR)


@dataclass(frozen=True)
class RouterConfig:
    """Uncalibrated v1 floors. Explicit so calibration can move
    them in one place and tests can pin the routing table."""
    # Below this top match quality the packet does not answer the
    # question at all: abstain rather than caveat.
    abstain_match_floor: float = 0.35
    # Below this, answer only with a caveat.
    answer_match_floor: float = 0.60
    # Top-vs-runner-up margin below this is a near-tie: caveat.
    margin_floor: float = 0.05


DEFAULT_CONFIG = RouterConfig()


@dataclass(frozen=True)
class Signals:
    """Deterministic monitors over one retrieval packet."""
    hit_count: int = 0
    # Cue-match quality of the top hit in [0, 1]
    # (actr.match_quality shape: rehearsal-independent).
    top_match_quality: float = 0.0
    # Top score minus runner-up score; None when < 2 hits.
    margin: float | None = None
    # Fraction of hits whose citation resolves to source record
    # (hash present, kind not derived-only). 1.0 = complete.
    provenance_fraction: float = 1.0
    # Hits that contradict another hit / are contested.
    contradiction_count: int = 0
    top_contested: bool = False
    top_stale: bool = False
    # Top hit carries a correction/supersession flag: the record
    # itself says this hit was superseded or depends on a
    # corrected claim.
    top_correction_flagged: bool = False
    # Every hit is derived (loop echo / paraphrase / cue) with no
    # source-evidence hit in the packet.
    derived_only: bool = False
    # The question itself is ambiguous (thread resolution could
    # not bind it): clarification beats guessing.
    query_ambiguous: bool = False

    def validate(self) -> None:
        if self.hit_count < 0:
            raise ValueError("hit_count must be >= 0")
        if not 0.0 <= self.top_match_quality <= 1.0:
            raise ValueError("top_match_quality must be in [0, 1]")
        if not 0.0 <= self.provenance_fraction <= 1.0:
            raise ValueError("provenance_fraction must be in [0, 1]")
        if self.contradiction_count < 0:
            raise ValueError("contradiction_count must be >= 0")
        if self.margin is not None and self.margin < 0:
            raise ValueError("margin must be >= 0 or None")


@dataclass(frozen=True)
class Decision:
    route: str
    reasons: tuple[str, ...]
    signals: Signals


def route(signals: Signals,
          config: RouterConfig = DEFAULT_CONFIG) -> Decision:
    """Route one packet. Priority order is the spec:

    1. REPAIR  -- packet/store defect: correction-flagged top hit,
       or hits present with incomplete provenance. Fix the record
       before answering from it.
    2. ASK     -- ambiguous question: clarify, never guess.
    3. ABSTAIN -- no hits, derived-only evidence, or top match
       below the abstain floor. Insufficient evidence is a
       first-class outcome, not a failure.
    4. CAVEAT  -- answerable but weakened: contradictions,
       contested/stale top, near-tie margin, or match below the
       answer floor. Surface the weakness with the answer.
    5. ANSWER  -- sufficient, sourced, uncontested, clear margin.
    """
    signals.validate()
    s = signals

    repair: list[str] = []
    if s.top_correction_flagged and s.hit_count > 0:
        repair.append("top hit is correction-flagged (superseded "
                      "or dependent on a corrected claim)")
    if s.hit_count > 0 and s.provenance_fraction < 1.0:
        repair.append(
            f"provenance incomplete ({s.provenance_fraction:.2f} "
            "of hits resolve to source record)")
    if repair:
        return Decision(REPAIR, tuple(repair), s)

    if s.query_ambiguous:
        return Decision(ASK, ("query is ambiguous; clarify before "
                              "answering",), s)

    abstain: list[str] = []
    if s.hit_count == 0:
        abstain.append("no hits: insufficient evidence")
    elif s.derived_only:
        abstain.append("derived-only evidence (echo/paraphrase) "
                       "cannot authorize an answer")
    elif s.top_match_quality < config.abstain_match_floor:
        abstain.append(
            f"top match quality {s.top_match_quality:.2f} below "
            f"abstain floor {config.abstain_match_floor:.2f}")
    if abstain:
        return Decision(ABSTAIN, tuple(abstain), s)

    caveat: list[str] = []
    if s.contradiction_count > 0:
        caveat.append(f"{s.contradiction_count} contradicting/"
                      "contested hit(s) in packet; surface both")
    if s.top_contested:
        caveat.append("top hit is contested")
    if s.top_stale:
        caveat.append("top hit is stale (past re-verification)")
    if s.margin is not None and s.margin < config.margin_floor:
        caveat.append(
            f"near-tie margin {s.margin:.3f} below floor "
            f"{config.margin_floor:.3f}")
    if s.top_match_quality < config.answer_match_floor:
        caveat.append(
            f"top match quality {s.top_match_quality:.2f} below "
            f"answer floor {config.answer_match_floor:.2f}")
    if caveat:
        return Decision(CAVEAT, tuple(caveat), s)

    return Decision(ANSWER, ("sufficient sourced evidence, "
                             "uncontested, clear margin",), s)


def _is_derived_kind(kind: str) -> bool:
    return kind.startswith("loop:") or kind.startswith("voicing:")


def signals_from_hits(hits, top_match_quality: float | None = None,
                      query_ambiguous: bool = False) -> Signals:
    """Build signals from api.ask hit dicts.

    Provenance counts a hit as resolving when it carries a hash
    and is not derived-kind. Margin is the activation gap between
    the top two hits (the only score ask exposes). Match quality
    is not in the hit dict (it needs the fragment + cues), so the
    caller supplies it; when omitted it defaults to 1.0 for a
    non-empty packet, which disables the match floors -- callers
    who care about weak-hit abstention must pass it.
    """
    hits = list(hits or [])
    if not hits:
        return Signals(hit_count=0, top_match_quality=0.0,
                       provenance_fraction=1.0,
                       query_ambiguous=query_ambiguous)
    resolving = sum(
        1 for h in hits
        if h.get("hash") and not _is_derived_kind(str(h.get("kind") or "")))
    margin = None
    if len(hits) >= 2:
        margin = abs(float(hits[0].get("activation") or 0.0)
                     - float(hits[1].get("activation") or 0.0))
    top = hits[0]
    return Signals(
        hit_count=len(hits),
        top_match_quality=(1.0 if top_match_quality is None
                           else float(top_match_quality)),
        margin=margin,
        provenance_fraction=resolving / len(hits),
        contradiction_count=sum(1 for h in hits if h.get("contested")),
        top_contested=bool(top.get("contested")),
        top_stale=bool(top.get("stale")),
        top_correction_flagged=bool(top.get("correction")),
        derived_only=all(
            _is_derived_kind(str(h.get("kind") or "")) for h in hits),
        query_ambiguous=query_ambiguous,
    )
