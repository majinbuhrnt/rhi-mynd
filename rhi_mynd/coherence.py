# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
"""Coherence Δ (MVS-1 style) — agreement on a declared surface.

Δ_S(a, b) → [0, 1] is a SIMILARITY over a declared, versioned
comparison surface S: Δ_S = 1 − D_S, where D_S = Σ w_f · d_f(a_f, b_f)
over the fields f declared in S, weights w_f ≥ 0 summing to 1, and
d_f a per-field distance in [0, 1] fixed by the field's declared type.

Δ is agreement on the declared surface S. It is NOT truth, NOT
quality, and NOT correctness: two artifacts can cohere perfectly on
S while both are wrong, and can disagree on S while one is right.
Δ values are not comparable across different surfaces (or versions
of a surface); a Δ receipt must carry the surface name and version.

Bands are declared but UNCALIBRATED: ALLOW Δ ≥ 0.70, AMBER
0.25 ≤ Δ < 0.70, VETO Δ < 0.25 (boundaries: exactly 0.70 → ALLOW,
exactly 0.25 → AMBER). Calibration of these bands against a
hand-labeled corpus (MVS-1 property P6) is NOT claimed — no labeled
corpus exists yet. The bands are declared thresholds awaiting P6
calibration, not measured separators.

Hard constraints (MVS-1 C1/C2):

- C1: every call specifies a versioned surface. ``delta`` with no
  surface, an unknown surface name, or an unversioned surface
  RAISES — it never defaults.
- C2: direction is fixed. Δ is similarity (1 = perfect agreement
  on S, 0 = maximal disagreement on S). Call ``distance`` for D_S.

Properties P1–P5 (totality, exact reflexivity, symmetry,
off-surface locality, monotone response) are implemented as tests
in ``tests/test_coherence.py``. P6 is future work.

Per-field distances (declared by field kind):

- ``enum`` / ``bool``: 0 if equal, else 1.
- ``numeric``: min(1, |x − y| / range) over the declared range.
- ``identifier`` (hashes, ids, domains): byte-equal or 1 — no
  fuzzy matching, no normalization.
- ``set``: Jaccard distance 1 − |a∩b| / |a∪b| (both empty → 0).
- ``ordered_list``: mean of normalized Kendall-tau discordance
  over common elements and Jaccard distance (both empty → 0).
- ``prose``: normalized Levenshtein distance over the declared
  normalized form (casefolded, punctuation removed, whitespace
  collapsed): lev(a, b) / max(len(a), len(b)); both empty → 0.

Absent fields: an absent REQUIRED field contributes distance 1
(agreement on a required field cannot be shown from absence —
including when it is absent from both records; reflexivity P2 is
stated over complete records in T(S), which carry every required
field). An absent optional field contributes 0 when absent from
both records and 1 when present in only one.
Fields not declared in S are ignored entirely — that is what makes
off-surface locality (P4) structural rather than incidental.

This module is a candidate operational link for 15D evidence
(Contradiction Resolution, Loop Conflict — see
``docs/9D_TO_15D_MAPPING.md``). It computes no 15D scores and does
not change trio bridge behavior.
"""

from __future__ import annotations

import math
import re
import statistics
from dataclasses import dataclass
from typing import Mapping

__all__ = [
    "SurfaceError",
    "FieldSpec",
    "Surface",
    "declare_surface",
    "get_surface",
    "declared_surfaces",
    "delta",
    "distance",
    "delta_detail",
    "band",
    "normalize_prose",
    "CLAIM_FRAGMENT_SURFACE",
    "fragment_record",
    "synthetic_separation_pairs",
    "run_separation_measurement",
    "ALLOW_FLOOR",
    "AMBER_FLOOR",
]

ALLOW_FLOOR = 0.70
AMBER_FLOOR = 0.25

_KINDS = ("enum", "bool", "numeric", "identifier", "set", "ordered_list", "prose")


class SurfaceError(ValueError):
    """Raised when a coherence call lacks a declared, versioned surface."""


@dataclass(frozen=True)
class FieldSpec:
    """One declared field of a comparison surface."""

    name: str
    kind: str
    weight: float
    required: bool = True
    numeric_range: float | None = None
    enum_values: tuple | None = None

    def __post_init__(self) -> None:
        if not self.name:
            raise SurfaceError("field name must be non-empty")
        if self.kind not in _KINDS:
            raise SurfaceError(f"unknown field kind {self.kind!r} for field {self.name!r}")
        if not (isinstance(self.weight, (int, float)) and not isinstance(self.weight, bool)):
            raise SurfaceError(f"field {self.name!r} weight must be a number")
        if self.weight < 0:
            raise SurfaceError(f"field {self.name!r} weight must be >= 0")
        if self.kind == "numeric":
            if self.numeric_range is None or self.numeric_range <= 0:
                raise SurfaceError(
                    f"numeric field {self.name!r} requires numeric_range > 0"
                )
        if self.kind == "enum" and self.enum_values is not None and len(self.enum_values) == 0:
            raise SurfaceError(f"enum field {self.name!r} declares no values")


@dataclass(frozen=True)
class Surface:
    """A declared, versioned comparison surface."""

    name: str
    version: str
    fields: tuple[FieldSpec, ...]
    description: str = ""

    def __post_init__(self) -> None:
        if not self.name:
            raise SurfaceError("surface name must be non-empty (C1: no undeclared surface)")
        if not self.version:
            raise SurfaceError(f"surface {self.name!r} must carry a version (C1)")
        if not self.fields:
            raise SurfaceError(f"surface {self.name!r} declares no fields")
        names = [f.name for f in self.fields]
        if len(set(names)) != len(names):
            raise SurfaceError(f"surface {self.name!r} declares duplicate fields")
        total = math.fsum(f.weight for f in self.fields)
        if abs(total - 1.0) > 1e-9:
            raise SurfaceError(
                f"surface {self.name!r} weights sum to {total!r}, must sum to 1"
            )

    @property
    def surface_id(self) -> str:
        return f"{self.name}@{self.version}"


_SURFACES: dict[tuple[str, str], Surface] = {}


def declare_surface(surface: Surface) -> Surface:
    """Register a surface under (name, version). Re-declaring the
    identical surface is a no-op; re-declaring the same id with
    different fields raises (a version's meaning never changes)."""
    if not isinstance(surface, Surface):
        raise SurfaceError("declare_surface requires a Surface instance")
    key = (surface.name, surface.version)
    existing = _SURFACES.get(key)
    if existing is not None and existing != surface:
        raise SurfaceError(
            f"surface {surface.surface_id} already declared with different fields; "
            "bump the version instead of redefining it"
        )
    _SURFACES[key] = surface
    return surface


def get_surface(name: str, version: str | None = None) -> Surface:
    """Resolve a declared surface by name (and version if given)."""
    if version is not None:
        surface = _SURFACES.get((name, version))
        if surface is None:
            raise SurfaceError(f"undeclared surface {name}@{version}")
        return surface
    matches = [s for (n, _v), s in _SURFACES.items() if n == name]
    if not matches:
        raise SurfaceError(f"undeclared surface {name!r}")
    if len(matches) > 1:
        versions = sorted(s.version for s in matches)
        raise SurfaceError(
            f"surface {name!r} has multiple declared versions {versions}; "
            "specify a version"
        )
    return matches[0]


def declared_surfaces() -> tuple[Surface, ...]:
    return tuple(_SURFACES[k] for k in sorted(_SURFACES))


def _resolve_surface(surface) -> Surface:
    if surface is None:
        raise SurfaceError("Δ requires a declared surface (C1); got None")
    if isinstance(surface, Surface):
        # A Surface instance is a declaration only once registered;
        # an unregistered ad-hoc surface is undeclared.
        registered = _SURFACES.get((surface.name, surface.version))
        if registered is None:
            raise SurfaceError(
                f"surface {surface.surface_id} is not declared; "
                "call declare_surface() first (C1)"
            )
        if registered != surface:
            raise SurfaceError(
                f"surface {surface.surface_id} differs from the declared surface"
            )
        return registered
    if isinstance(surface, tuple) and len(surface) == 2:
        return get_surface(str(surface[0]), str(surface[1]))
    if isinstance(surface, str):
        return get_surface(surface)
    raise SurfaceError(f"cannot resolve surface from {type(surface).__name__}")


# -- per-field distances -----------------------------------------------------

_PUNCT_RE = re.compile(r"[^\w\s]", re.UNICODE)
_WS_RE = re.compile(r"\s+")


def normalize_prose(text: str) -> str:
    """Declared prose normalization: casefold, punctuation removed,
    whitespace collapsed. Part of the surface definition — changing
    it changes the surface and requires a version bump."""
    folded = text.casefold()
    no_punct = _PUNCT_RE.sub(" ", folded)
    return _WS_RE.sub(" ", no_punct).strip()


def _levenshtein(a: str, b: str) -> int:
    if a == b:
        return 0
    if not a:
        return len(b)
    if not b:
        return len(a)
    prev = list(range(len(b) + 1))
    for i, ca in enumerate(a, start=1):
        cur = [i]
        for j, cb in enumerate(b, start=1):
            cur.append(min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (0 if ca == cb else 1)))
        prev = cur
    return prev[-1]


def _as_set(value, field_name: str) -> frozenset:
    if isinstance(value, (set, frozenset)):
        return frozenset(value)
    if isinstance(value, (list, tuple)):
        return frozenset(value)
    raise TypeError(f"field {field_name!r}: set value must be a set/list/tuple")


def _jaccard_distance(a: frozenset, b: frozenset) -> float:
    if not a and not b:
        return 0.0
    union = len(a | b)
    if union == 0:
        return 0.0
    return 1.0 - (len(a & b) / union)


def _ordered_list_distance(a, b, field_name: str) -> float:
    if not isinstance(a, (list, tuple)) or not isinstance(b, (list, tuple)):
        raise TypeError(f"field {field_name!r}: ordered_list value must be a list/tuple")
    la, lb = list(a), list(b)
    if not la and not lb:
        return 0.0
    set_d = _jaccard_distance(frozenset(la), frozenset(lb))
    common = [x for x in la if x in lb]
    if len(common) < 2:
        tau_d = 0.0 if set_d == 0.0 else 1.0
        return (tau_d + set_d) / 2.0
    pos_b = {x: i for i, x in enumerate(lb)}
    discordant = 0
    total = 0
    for i in range(len(common)):
        for j in range(i + 1, len(common)):
            total += 1
            if pos_b[common[i]] > pos_b[common[j]]:
                discordant += 1
    tau_d = discordant / total
    return (tau_d + set_d) / 2.0


def _field_distance(spec: FieldSpec, va, vb) -> float:
    kind = spec.kind
    if kind == "bool":
        if not isinstance(va, bool) or not isinstance(vb, bool):
            raise TypeError(f"field {spec.name!r}: bool value must be True/False")
        return 0.0 if va == vb else 1.0
    if kind == "enum":
        if spec.enum_values is not None:
            for v in (va, vb):
                if v not in spec.enum_values:
                    raise ValueError(
                        f"field {spec.name!r}: value {v!r} is outside the declared "
                        f"enum {spec.enum_values!r}"
                    )
        return 0.0 if va == vb else 1.0
    if kind == "identifier":
        if isinstance(va, str) and isinstance(vb, str):
            return 0.0 if va == vb else 1.0
        if isinstance(va, (bytes, bytearray)) and isinstance(vb, (bytes, bytearray)):
            return 0.0 if bytes(va) == bytes(vb) else 1.0
        raise TypeError(f"field {spec.name!r}: identifier value must be str or bytes")
    if kind == "numeric":
        for v in (va, vb):
            if isinstance(v, bool) or not isinstance(v, (int, float)):
                raise TypeError(f"field {spec.name!r}: numeric value must be int/float")
            if isinstance(v, float) and (math.isnan(v) or math.isinf(v)):
                raise ValueError(f"field {spec.name!r}: numeric value must be finite")
        return min(1.0, abs(float(va) - float(vb)) / float(spec.numeric_range))
    if kind == "set":
        return _jaccard_distance(_as_set(va, spec.name), _as_set(vb, spec.name))
    if kind == "ordered_list":
        return _ordered_list_distance(va, vb, spec.name)
    if kind == "prose":
        if not isinstance(va, str) or not isinstance(vb, str):
            raise TypeError(f"field {spec.name!r}: prose value must be str")
        na, nb = normalize_prose(va), normalize_prose(vb)
        if not na and not nb:
            return 0.0
        return _levenshtein(na, nb) / max(len(na), len(nb))
    raise SurfaceError(f"unknown field kind {kind!r}")  # pragma: no cover


_MISSING = object()


def _record_value(record: Mapping, name: str):
    return record.get(name, _MISSING)


def delta_detail(surface, a: Mapping, b: Mapping) -> dict:
    """Δ with the per-field breakdown. Returns a JSON-serializable
    dict: surface id, distance D, delta, band, and per-field
    {distance, weight, contribution, present_a, present_b}."""
    s = _resolve_surface(surface)
    if not isinstance(a, Mapping) or not isinstance(b, Mapping):
        raise TypeError("coherence records must be mappings (dict-like)")
    fields: dict[str, dict] = {}
    d_total = 0.0
    for spec in s.fields:
        va = _record_value(a, spec.name)
        vb = _record_value(b, spec.name)
        present_a = va is not _MISSING
        present_b = vb is not _MISSING
        if not present_a or not present_b:
            if spec.required:
                d = 1.0
            else:
                d = 0.0 if (not present_a and not present_b) else 1.0
        else:
            d = _field_distance(spec, va, vb)
        contribution = spec.weight * d
        d_total += contribution
        fields[spec.name] = {
            "distance": d,
            "weight": spec.weight,
            "contribution": contribution,
            "present_a": present_a,
            "present_b": present_b,
        }
    # Clamp only against float dust; D is in [0, 1] by construction.
    d_total = min(1.0, max(0.0, d_total))
    value = 1.0 - d_total
    return {
        "surface": s.surface_id,
        "distance": d_total,
        "delta": value,
        "band": band(value),
        "bands_calibrated": False,
        "fields": fields,
    }


def distance(surface, a: Mapping, b: Mapping) -> float:
    """D_S(a, b) ∈ [0, 1]: weighted disagreement on surface S."""
    return delta_detail(surface, a, b)["distance"]


def delta(surface, a: Mapping, b: Mapping) -> float:
    """Δ_S(a, b) ∈ [0, 1]: agreement on surface S (1 − D_S).

    Agreement on the declared surface only — not truth, quality,
    or correctness. Raises SurfaceError without a declared,
    versioned surface (C1)."""
    return delta_detail(surface, a, b)["delta"]


def band(value: float) -> str:
    """Declared band for a Δ value. UNCALIBRATED (P6 not claimed):
    ALLOW ≥ 0.70, AMBER ≥ 0.25, else VETO."""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise TypeError("band value must be a number")
    if math.isnan(float(value)):
        raise ValueError("band value must not be NaN")
    if value >= ALLOW_FLOOR:
        return "ALLOW"
    if value >= AMBER_FLOOR:
        return "AMBER"
    return "VETO"


# -- concrete Mynd surface ---------------------------------------------------

CLAIM_FRAGMENT_SURFACE = declare_surface(
    Surface(
        name="mynd-claim-fragment",
        version="1",
        description=(
            "Declared surface over Mynd claim/fragment records: trust tier, "
            "contested flag, source domain, pattern set, and prose text. "
            "Agreement on this surface is not truth or correctness."
        ),
        fields=(
            FieldSpec(
                "tier",
                "enum",
                0.20,
                enum_values=("memory", "claim", "canon_eligible", "rejected"),
            ),
            FieldSpec("contested", "bool", 0.15),
            FieldSpec("source_domain", "identifier", 0.15, required=False),
            FieldSpec("patterns", "set", 0.25),
            FieldSpec("text", "prose", 0.25),
        ),
    )
)


def _source_domain(fragment) -> str | None:
    provenance = getattr(fragment, "provenance", None)
    if not isinstance(provenance, dict):
        return None
    url = provenance.get("url")
    if not url:
        return None
    # Hostname extraction with plain string ops (no network stack):
    # strip scheme, userinfo, port, and path.
    rest = str(url).split("://", 1)[-1]
    host = rest.split("/", 1)[0].split("@")[-1].split(":", 1)[0].strip().lower()
    if not host:
        return None
    labels = host.split(".")
    # Naive registrable domain (last two labels), mirroring
    # research.registrable_domain's documented simplification.
    return ".".join(labels[-2:]) if len(labels) >= 2 else host


def _default_patterns(fragment) -> list[str]:
    tokens = list(getattr(fragment, "tokens", ()) or ())
    if len(tokens) >= 2:
        return [f"{tokens[i]} {tokens[i + 1]}" for i in range(len(tokens) - 1)]
    return tokens


def fragment_record(fragment, patterns=None) -> dict:
    """Project a Mynd Fragment onto CLAIM_FRAGMENT_SURFACE fields.

    ``patterns`` should be the fragment's pattern list as the mind
    computes it (``Memory.patterns_of``); when omitted, bigram
    patterns are derived from the fragment's tokens (the default
    pattern mode). Off-surface fragment state (hash, counts,
    timestamps, protection, …) is deliberately not projected —
    Δ over this surface cannot see it (P4)."""
    record = {
        "tier": str(getattr(fragment, "tier", "memory")),
        "contested": bool(getattr(fragment, "contested", False)),
        "patterns": list(patterns) if patterns is not None else _default_patterns(fragment),
        "text": str(getattr(fragment, "text", "")),
    }
    domain = _source_domain(fragment)
    if domain is not None:
        record["source_domain"] = domain
    return record


# -- synthetic separation measurement ----------------------------------------

# Fixed synthetic facts: (subject phrase, value word, value number,
# contradictory number, domain). Deterministic; no RNG.
_FACTS = (
    ("the harbor lighthouse", "flashes", "twelve", "three", "alpha.example"),
    ("the granite quarry", "employs", "forty", "nine", "beta.example"),
    ("the north field", "yields", "eighty", "twenty", "gamma.example"),
    ("the basalt cliff", "rises", "sixty", "fifteen", "delta.example"),
    ("the river ferry", "crosses", "six", "two", "alpha.example"),
    ("the mountain observatory", "records", "thirty", "eight", "beta.example"),
    ("the coastal marsh", "shelters", "ninety", "twentyfive", "gamma.example"),
    ("the iron bridge", "spans", "seventy", "fortyone", "delta.example"),
    ("the desert well", "holds", "fifty", "eleven", "alpha.example"),
    ("the forest trail", "climbs", "twenty", "seven", "beta.example"),
    ("the harbor market", "opens", "five", "one", "gamma.example"),
    ("the stone tower", "stands", "onehundred", "sixtyfour", "delta.example"),
)

_SYNONYMS = {
    "flashes": "blinks",
    "employs": "hires",
    "yields": "produces",
    "rises": "climbs",
    "crosses": "traverses",
    "records": "logs",
    "shelters": "hosts",
    "spans": "crosses",
    "holds": "contains",
    "climbs": "ascends",
    "opens": "starts",
    "stands": "rises",
}


def _record_from_text(text: str, tier: str, contested: bool, domain: str | None) -> dict:
    tokens = normalize_prose(text).split()
    patterns = (
        [f"{tokens[i]} {tokens[i + 1]}" for i in range(len(tokens) - 1)]
        if len(tokens) >= 2
        else tokens
    )
    record = {
        "tier": tier,
        "contested": contested,
        "patterns": patterns,
        "text": text,
    }
    if domain is not None:
        record["source_domain"] = domain
    return record


def synthetic_separation_pairs() -> dict:
    """Deterministic synthetic agreeing/disagreeing record pairs over
    CLAIM_FRAGMENT_SURFACE. Agreeing: same fact, surface-preserving
    rewording (normalization-only variant + one-synonym variant).
    Disagreeing: contradictory surface values (different number,
    contested flipped, tier demoted to claim, different domain)."""
    agreeing: list[dict] = []
    disagreeing: list[dict] = []
    other_domains = ("alpha.example", "beta.example", "gamma.example", "delta.example")
    for idx, (subject, verb, number, bad_number, domain) in enumerate(_FACTS):
        base_text = f"{subject} {verb} {number} units each season"
        base = _record_from_text(base_text, "canon_eligible", False, domain)

        # Agreeing A: normalization-only rewording (case/punct/space).
        variant_a_text = f"  {subject.upper()} {verb} {number} units, each season!! "
        agreeing.append(
            {
                "id": f"agree-{idx:02d}-norm",
                "kind": "normalization_only",
                "a": base,
                "b": _record_from_text(variant_a_text, "canon_eligible", False, domain),
            }
        )
        # Agreeing B: one-synonym rewording; patterns follow the text.
        synonym = _SYNONYMS[verb]
        variant_b_text = f"{subject} {synonym} {number} units each season"
        agreeing.append(
            {
                "id": f"agree-{idx:02d}-syn",
                "kind": "one_synonym",
                "a": base,
                "b": _record_from_text(variant_b_text, "canon_eligible", False, domain),
            }
        )
        # Disagreeing: contradictory number + flipped contested +
        # tier demoted + different domain.
        bad_domain = other_domains[(other_domains.index(domain) + 1) % len(other_domains)]
        bad_text = f"{subject} {verb} {bad_number} units each season"
        disagreeing.append(
            {
                "id": f"disagree-{idx:02d}",
                "kind": "contradictory_values",
                "a": base,
                "b": _record_from_text(bad_text, "claim", True, bad_domain),
            }
        )
    return {"agreeing": agreeing, "disagreeing": disagreeing}


def _summarize(values: list[float]) -> dict:
    if not values:
        return {"count": 0}
    ordered = sorted(values)
    return {
        "count": len(values),
        "min": ordered[0],
        "max": ordered[-1],
        "mean": statistics.fmean(values),
        "median": statistics.median(values),
        "stdev": statistics.pstdev(values) if len(values) > 1 else 0.0,
    }


def run_separation_measurement() -> dict:
    """Measure Δ separation between synthetic agreeing and
    disagreeing pairs. Publishes whatever the numbers are; the
    bands are uncalibrated and P6 is not claimed."""
    pairs = synthetic_separation_pairs()
    surface = CLAIM_FRAGMENT_SURFACE

    def scored(group: list[dict]) -> list[dict]:
        out = []
        for pair in group:
            detail = delta_detail(surface, pair["a"], pair["b"])
            out.append(
                {
                    "id": pair["id"],
                    "kind": pair["kind"],
                    "delta": detail["delta"],
                    "distance": detail["distance"],
                    "band": detail["band"],
                    "field_distances": {
                        name: f["distance"] for name, f in detail["fields"].items()
                    },
                }
            )
        return out

    agreeing = scored(pairs["agreeing"])
    disagreeing = scored(pairs["disagreeing"])
    a_vals = [p["delta"] for p in agreeing]
    d_vals = [p["delta"] for p in disagreeing]

    def fraction(values: list[float], predicate) -> float:
        return (sum(1 for v in values if predicate(v)) / len(values)) if values else 0.0

    return {
        "schema": "rhi-mynd/coherence-separation@1",
        "surface": surface.surface_id,
        "method": (
            "Deterministic synthetic pairs over the declared surface. "
            "Agreeing: same fact with normalization-only rewording and "
            "one-synonym rewording (patterns derived from text). "
            "Disagreeing: contradictory number, contested flipped, tier "
            "demoted to claim, different source domain. Δ is agreement "
            "on the declared surface, not truth or correctness."
        ),
        "bands": {"allow_floor": ALLOW_FLOOR, "amber_floor": AMBER_FLOOR, "calibrated": False},
        "agreeing": {"pairs": agreeing, "summary": _summarize(a_vals)},
        "disagreeing": {"pairs": disagreeing, "summary": _summarize(d_vals)},
        "separation": {
            "agreeing_at_or_above_allow_floor": fraction(a_vals, lambda v: v >= ALLOW_FLOOR),
            "agreeing_below_amber_floor": fraction(a_vals, lambda v: v < AMBER_FLOOR),
            "disagreeing_below_amber_floor": fraction(d_vals, lambda v: v < AMBER_FLOOR),
            "disagreeing_below_allow_floor": fraction(d_vals, lambda v: v < ALLOW_FLOOR),
            "disagreeing_at_or_above_allow_floor": fraction(d_vals, lambda v: v >= ALLOW_FLOOR),
            "margin_min_agreeing_minus_max_disagreeing": (
                (min(a_vals) - max(d_vals)) if a_vals and d_vals else None
            ),
            "mean_gap": (
                (statistics.fmean(a_vals) - statistics.fmean(d_vals)) if a_vals and d_vals else None
            ),
        },
        "honest_limits": [
            "Synthetic pairs only; no hand-labeled corpus exists, so MVS-1 P6 calibration is not claimed and the bands remain uncalibrated.",
            "Δ measures agreement on the declared surface; a contradiction differing in one number still agrees on most of the surface, so disagreeing Δ values are expected to sit well above zero.",
            "Agreeing pairs are surface-preserving by construction (normalization-only and one-synonym rewordings); free paraphrase would score lower.",
            "Separation fractions describe this synthetic set only and must not be read as calibrated error rates.",
        ],
    }
