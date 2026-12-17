# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
"""C1 — Symbolic memory.

Framework: RHI Mynd Working Framework v0.2, section 2 (C1).
Stores fragments as hashed tokens with counts; pattern tallies; thread-safe
append; dump of recent entries.

Bugs from the chain that this rewrite fixes (framework section 2, C1):
- One-pulse-stale OCT status (Batch 5 beyond-AGI): tallies here are updated
  inside add(), so any OCT read after add() reflects current state.
- Fresh-empty-memory contradiction checks (docs 30/12/18) belong to C2
  (Stage C); C1 exposes the real memory object so checks can run against it.

Design notes:
- A fragment's identity is the SHA-256 of its normalized content
  (lowercased, whitespace collapsed). Re-ingesting the same content
  increments that fragment's count instead of creating a duplicate.
  Canon dedup (C7) is therefore structural: one fragment per content hash.
  This fixes the chain's duplicate-ratification bug (numbered-string
  comparison that never matched, 11,222 canons in one run).
- Patterns are tokens (lowercase alphanumeric runs). Pattern tallies count
  token occurrences across live fragments, weighted by each fragment's
  ingestion count.
- Archive vs spiral (framework section 5, doc 02): OCT-1 monitors the
  SPIRAL — live, prunable memory. Canon fragments belong to the ARCHIVE:
  on ratification their patterns leave the spiral tallies, because the
  archive is governance ("constitution, not a goal"), not coherence load.
  Counting archive patterns in the spiral load was the Stage B demo's
  first-run failure (2026-12-02): canon mass crossed T permanently, no
  rebirth could relieve collapse, and canons inflated. Spiral tallies are
  computed from non-canon fragments on demand, so the separation cannot
  drift.
- Canon echoes (second demo failure, 2026-12-02): re-ingesting a canon
  fragment must still register in the spiral — otherwise the brain goes
  blind to its most familiar input. A canon re-occurrence adds a spiral
  "echo" (tokens x echo count) to the tallies; rebirth clears echoes
  (the live field resets; the archive record persists). The canon itself
  is never pruned and never re-ratified.
- Persistence is JSON with string keys only. No pickle (banned, section 6).
"""

from __future__ import annotations

import hashlib
import json
import math
import re
import threading
from collections import Counter
from dataclasses import dataclass, field

_TOKEN_RE = re.compile(r"[a-z0-9']+")


def normalize(text: str) -> str:
    return " ".join(text.lower().split())


def tokenize(text: str) -> tuple[str, ...]:
    return tuple(_TOKEN_RE.findall(text.lower()))


def content_hash(text: str) -> str:
    return hashlib.sha256(normalize(text).encode("utf-8")).hexdigest()


@dataclass
class Fragment:
    hash: str
    kind: str
    text: str
    tokens: tuple[str, ...]
    count: int = 1
    strength: float = 1.0
    first_seen_seq: int = 0
    last_seen_seq: int = 0
    rebirths_survived: int = 0
    canon: bool = False
    # Sleep-time consolidation (consolidation.py): archived fragments
    # leave the spiral (no OCT load, no retrieval) but are never
    # deleted; their patterns stay in archive_counts and re-ingesting
    # the same content revives them.
    archived: bool = False
    # C8 embedding provenance (item 5): which embedder produced the
    # stored vector, if any. `embedding is None` means no stored
    # vector — similarity falls back to the hash embedder, recomputed
    # live. The fields are omitted from JSON while no vector is
    # stored, so default-config savepoints stay byte-identical.
    embedder_id: str = "hash-v1"
    embedding: list[float] | None = None
    # Research organ (v0.8, research.py): web-derived fragments carry
    # a trust tier and provenance. tier "memory" = ordinary ingest
    # (owner/host/loop); "claim" = fetched, uncorroborated;
    # "canon_eligible" = corroborated or owner-ratified, may be
    # ratified by rebirth; "rejected" = owner-rejected (archived).
    # Only canon_eligible web fragments can become canons; contested
    # claims (contradict existing canon) are held at claim tier.
    # stale marks web-derived canons past their staleness window
    # (consolidation.py); stale canons are down-weighted in
    # retrieval, never deleted. All fields are omitted from JSON
    # at their defaults so pre-v0.8 savepoints stay byte-identical.
    tier: str = "memory"
    contested: bool = False
    stale: bool = False
    provenance: dict | None = None
    corroborated_by: list = field(default_factory=list)
    # Retrieval protection (v0.8.0 retention fix, spec section 6):
    # a fragment successfully retrieved (ACT-R above threshold)
    # gains protection against rebirth pruning; protection decays
    # over rebirth cycles without retrieval. 0.0 = unprotected.
    # Omitted from JSON while 0.0, so pre-v0.8 savepoints and
    # never-retrieved fragments serialize exactly as before.
    protection: float = 0.0
    # Continuous protection decay (v1.4.0): protection(t) =
    # protection_grant_value * exp(-lambda * protection_age_cycles),
    # where age counts rebirth cycles since the last grant. The
    # v1.0.0 calibration showed the old grant/decay pair acted
    # through one discrete quantity (protected cycles), so
    # intermediate retention settings did not exist; lambda makes
    # the decay continuous and rebirth.py lets fractional
    # protection contribute fractionally. Both fields are omitted
    # from JSON at defaults (age 0 / no grant), and pre-v1.4.0
    # savepoints load with grant value = stored protection, age 0
    # (the stored value is preserved; only its age is unknown).
    protection_grant_value: float = 0.0
    protection_age_cycles: int = 0
    # Canonization evidence (v0.8.1 Fix 1b): survivals in rebirth
    # cycles where the fragment was used — returned by ACT-R
    # retrieval (grant_protection marks it) or re-occurred (add()
    # on existing content: loop-emission match / re-ingest / canon
    # echo). Canonization requires at least one used survival
    # (config canon_min_used_survivals); passive rarity survival
    # alone no longer ratifies. used_this_cycle is the per-cycle
    # flag rebirth consumes and clears. Omitted from JSON at
    # defaults, so pre-v0.8.1 savepoints stay byte-identical.
    used_survivals: int = 0
    used_this_cycle: bool = False
    # Basis of this cycle's use (v0.8.2): which kind of use first
    # marked the fragment this cycle — "retrieval" (ACT-R hit),
    # "reoccurrence" (add() on existing content), or
    # "corroboration" (research re-corroboration / canon merge).
    # Provisional-canon confirmation ledgers it. "" = unused this
    # cycle; cleared with used_this_cycle at rebirth.
    used_basis: str = ""
    # Canon dedup (v0.8.1 Fix 1a): hash of the existing canon this
    # fragment merged into at ratification instead of becoming a
    # second near-duplicate canon. None = not merged. Content is
    # immutable per hash, so a merge verdict never expires.
    merged_into: str | None = None
    # Claim grace (v0.8.1 Fix 2a): rebirths of protection-floor
    # grace remaining for an uncorroborated claim awaiting
    # corroboration. None = grace not started; >0 = grace active;
    # 0 = expired. Contested claims never hold grace. Grace never
    # canonizes: the trust gate is unchanged.
    grace_rebirths_left: int | None = None
    # Provisional canon (v0.8.2, Fix 1 completion): ratification
    # grants provisional canon status — full canon behavior
    # (echoes, archive separation, prune exemption) so retention
    # during the fragile window is unchanged — and full canon is
    # earned by use in a cycle strictly after canonization.
    # canon_cycle is the rebirth-cycle index at ratification
    # (meaningful only while canon_provisional). A provisional not
    # confirmed within canon_provisional_window rebirths demotes
    # back to an ordinary fragment (rebirth.py). Both fields are
    # omitted from JSON at defaults, so pre-v0.8.2 savepoints load
    # with existing canons as full canons.
    canon_provisional: bool = False
    canon_cycle: int = -1

    def set_embedding(self, vector: list[float] | None, embedder_id: str) -> None:
        """Store (or clear) this fragment's embedding vector + provenance."""
        self.embedding = list(vector) if vector is not None else None
        self.embedder_id = embedder_id

    def to_json(self) -> dict:
        data = {
            "hash": self.hash,
            "kind": self.kind,
            "text": self.text,
            "tokens": list(self.tokens),
            "count": self.count,
            "strength": self.strength,
            "first_seen_seq": self.first_seen_seq,
            "last_seen_seq": self.last_seen_seq,
            "rebirths_survived": self.rebirths_survived,
            "canon": self.canon,
            "archived": self.archived,
        }
        if self.embedding is not None:
            data["embedder_id"] = self.embedder_id
            data["embedding"] = list(self.embedding)
        if self.protection > 0.0:
            data["protection"] = self.protection
            if self.protection_grant_value > 0.0:
                data["protection_grant_value"] = self.protection_grant_value
            if self.protection_age_cycles:
                data["protection_age_cycles"] = self.protection_age_cycles
        if self.tier != "memory":
            data["tier"] = self.tier
        if self.contested:
            data["contested"] = True
        if self.stale:
            data["stale"] = True
        if self.provenance is not None:
            data["provenance"] = dict(self.provenance)
        if self.corroborated_by:
            data["corroborated_by"] = [dict(c) for c in self.corroborated_by]
        if self.used_survivals:
            data["used_survivals"] = self.used_survivals
        if self.used_this_cycle:
            data["used_this_cycle"] = True
            if self.used_basis:
                data["used_basis"] = self.used_basis
        if self.merged_into is not None:
            data["merged_into"] = self.merged_into
        if self.grace_rebirths_left is not None:
            data["grace_rebirths_left"] = self.grace_rebirths_left
        if self.canon_provisional:
            data["canon_provisional"] = True
            data["canon_cycle"] = self.canon_cycle
        return data

    @classmethod
    def from_json(cls, data: dict) -> "Fragment":
        embedding = data.get("embedding")
        return cls(
            hash=data["hash"],
            kind=data["kind"],
            text=data["text"],
            tokens=tuple(data["tokens"]),
            count=int(data["count"]),
            strength=float(data["strength"]),
            first_seen_seq=int(data["first_seen_seq"]),
            last_seen_seq=int(data["last_seen_seq"]),
            rebirths_survived=int(data["rebirths_survived"]),
            canon=bool(data["canon"]),
            # Absent in pre-consolidation savepoints: not archived.
            archived=bool(data.get("archived", False)),
            # Absent in pre-embedding savepoints: hash, no stored vector.
            embedder_id=str(data.get("embedder_id", "hash-v1")),
            embedding=[float(v) for v in embedding] if embedding is not None else None,
            # Absent in pre-v0.8 savepoints: unprotected.
            protection=float(data.get("protection", 0.0)),
            # Absent in pre-v1.4.0 savepoints: grant value falls
            # back to the stored protection, age 0.
            protection_grant_value=float(
                data.get("protection_grant_value",
                         data.get("protection", 0.0))),
            protection_age_cycles=int(data.get("protection_age_cycles", 0)),
            # Absent in pre-research savepoints: ordinary memory tier.
            tier=str(data.get("tier", "memory")),
            contested=bool(data.get("contested", False)),
            stale=bool(data.get("stale", False)),
            provenance=(dict(data["provenance"])
                        if isinstance(data.get("provenance"), dict) else None),
            corroborated_by=[dict(c) for c in data.get("corroborated_by", [])
                             if isinstance(c, dict)],
            # Absent in pre-v0.8.1 savepoints: no used-survival
            # evidence, not merged, grace not started.
            used_survivals=int(data.get("used_survivals", 0)),
            used_this_cycle=bool(data.get("used_this_cycle", False)),
            used_basis=str(data.get("used_basis", "")),
            merged_into=(str(data["merged_into"])
                         if data.get("merged_into") is not None else None),
            grace_rebirths_left=(int(data["grace_rebirths_left"])
                                 if data.get("grace_rebirths_left") is not None
                                 else None),
            # Absent in pre-v0.8.2 savepoints: existing canons are
            # full canons (provisional status did not exist).
            canon_provisional=bool(data.get("canon_provisional", False)),
            canon_cycle=int(data.get("canon_cycle", -1)),
        )


class SymbolicMemory:
    """Fragment store with pattern tallies. Thread-safe.

    pattern_mode: "token" (patterns are tokens) or "bigram" (patterns are
    adjacent token pairs). Granularity is a calibration variable (Stage C):
    doc 18's patterns were loop-output tokens, closer to concepts than
    words, so token mode may over-count load for ordinary text.
    """

    def __init__(self, pattern_mode: str = "token"):
        if pattern_mode not in ("token", "bigram"):
            raise ValueError(f"unknown pattern_mode: {pattern_mode}")
        self.pattern_mode = pattern_mode
        self._fragments: dict[str, Fragment] = {}
        self._echoes: dict[str, int] = {}
        self._lock = threading.Lock()
        self._seq = 0

    def _patterns_of(self, frag: Fragment) -> list[str]:
        if self.pattern_mode == "bigram":
            toks = frag.tokens
            return [f"{toks[i]} {toks[i + 1]}" for i in range(len(toks) - 1)] or list(toks)
        return list(frag.tokens)

    # -- ingest -----------------------------------------------------------

    def add(self, text: str, kind: str = "text") -> Fragment:
        """Ingest one fragment. Same normalized content -> count += 1."""
        h = content_hash(text)
        with self._lock:
            self._seq += 1
            frag = self._fragments.get(h)
            if frag is None:
                frag = Fragment(
                    hash=h,
                    kind=kind,
                    text=text,
                    tokens=tokenize(text),
                    count=1,
                    first_seen_seq=self._seq,
                    last_seen_seq=self._seq,
                )
                self._fragments[h] = frag
            else:
                frag.count += 1
                frag.last_seen_seq = self._seq
                # Source promotion: identical text first encoded
                # as internal derived matter (loop echo / voicing
                # artifact) and later genuinely presented by a
                # source ingest becomes source record — the loop
                # having said it first must not permanently block
                # the source from citability. Promotion only ever
                # runs derived -> source: a derived re-occurrence
                # never retypes a source fragment, and derived
                # kinds never promote each other. The promoting
                # ingest is ledgered by the caller (mynd.ingest
                # appends kind_promotion); the origin kind is
                # kept on the fragment's provenance.
                if frag.kind.startswith(("loop:", "voicing:")) \
                        and not kind.startswith(("loop:", "voicing:")):
                    prov = dict(frag.provenance or {})
                    prov["kind_promotion"] = {
                        "from_kind": frag.kind, "to_kind": kind}
                    frag.provenance = prov
                    frag.kind = kind
                # Re-occurrence is use (v0.8.1 Fix 1b): the live
                # field encountered this content again — loop
                # emission match, owner re-ingest, or canon echo.
                # Rebirth counts a survival in a used cycle as a
                # used survival; passive presence does not qualify.
                if not frag.used_this_cycle:
                    frag.used_this_cycle = True
                    frag.used_basis = "reoccurrence"
                if frag.archived and not kind.startswith(
                        ("loop:", "voicing:")):
                    # Re-occurrence revives an archived fragment: it is
                    # live input again, so it rejoins the spiral. The
                    # archive/restore history stays in the ledger.
                    # Loop self-emission does NOT revive (v1.12.0),
                    # and neither does a voicing artifact:
                    # Mynd talking to itself must not resurrect
                    # pruned memory into the spiral — measured on
                    # the retention benchmark, loop revival raised
                    # rebirths 18 -> 30 and cut canons 19 -> 15.
                    frag.archived = False
                    # Revival rejoins as a new spiral member:
                    # canonization evidence does not carry over
                    # the archive boundary (measured: carried
                    # survivals let recycled fillers canonize).
                    frag.rebirths_survived = 0
                    frag.used_survivals = 0
                    frag.used_this_cycle = False
                    frag.used_basis = ""
                    frag.count = 1
                    frag.strength = 1.0
                    frag.protection = 0.0
                    frag.protection_grant_value = 0.0
                    frag.protection_age_cycles = 0
                if frag.canon:
                    # Canon re-occurrence: register a spiral echo so the
                    # live field still feels familiar input.
                    self._echoes[h] = self._echoes.get(h, 0) + 1
            return frag

    # -- reads ------------------------------------------------------------

    def _counts_locked(self, predicate) -> dict[str, int]:
        tallies: Counter = Counter()
        for frag in self._fragments.values():
            if predicate(frag):
                for pat in self._patterns_of(frag):
                    tallies[pat] += frag.count
        return dict(tallies)

    def pattern_counts(self) -> dict[str, int]:
        """Spiral tallies: live, prunable memory. This is what OCT-1 sees.

        Includes canon echoes (live re-occurrences of canon fragments).
        Archived fragments (consolidation) contribute nothing here.
        """
        with self._lock:
            tallies = self._counts_locked(lambda f: not f.canon and not f.archived)
            for h, echo_n in self._echoes.items():
                frag = self._fragments.get(h)
                if frag is not None and echo_n > 0:
                    for pat in self._patterns_of(frag):
                        tallies[pat] = tallies.get(pat, 0) + echo_n
            return tallies

    def clear_echoes(self) -> int:
        """Reset spiral echoes (rebirth: the live field resets). Returns
        the number of echo occurrences cleared."""
        with self._lock:
            cleared = sum(self._echoes.values())
            self._echoes = {}
            return cleared

    def echo_counts(self) -> dict[str, int]:
        """Canon hash -> live echo occurrences since last rebirth."""
        with self._lock:
            return dict(self._echoes)

    def drop_echoes(self, hash_: str) -> int:
        """Clear one fragment's spiral echoes (canon demotion).

        A demoted canon rejoins the spiral as an ordinary
        fragment whose patterns count directly; keeping its canon
        echoes would double-count its live occurrences. Returns
        the echo occurrences cleared.
        """
        with self._lock:
            return self._echoes.pop(hash_, 0)

    def archive_counts(self) -> dict[str, int]:
        """Archive tallies: canon fragments plus consolidation-archived
        fragments. Governance/record, not OCT-1 load. Archiving a
        fragment moves its patterns here; they are retained, not lost.
        """
        with self._lock:
            return self._counts_locked(lambda f: f.canon or f.archived)

    def fragments(self, include_archived: bool = False) -> list[Fragment]:
        """Active fragments (the spiral + canons). Archived fragments
        are excluded unless include_archived=True — retrieval, rebirth,
        loops, and metrics all see active memory only."""
        with self._lock:
            if include_archived:
                return list(self._fragments.values())
            return [f for f in self._fragments.values() if not f.archived]

    def archived_fragments(self) -> list[Fragment]:
        with self._lock:
            return [f for f in self._fragments.values() if f.archived]

    def archive_fragment(self, hash_: str) -> bool:
        """Move one fragment to the archive (consolidation). Never a
        deletion: the fragment, its patterns, and its history remain;
        re-ingesting the same content revives it. Returns False if the
        hash is unknown or already archived."""
        with self._lock:
            frag = self._fragments.get(hash_)
            if frag is None or frag.archived:
                return False
            frag.archived = True
            self._echoes.pop(hash_, None)
            return True

    def restore_fragment(self, hash_: str) -> bool:
        """Return an archived fragment to active memory."""
        with self._lock:
            frag = self._fragments.get(hash_)
            if frag is None or not frag.archived:
                return False
            frag.archived = False
            return True

    def patterns_of(self, frag: Fragment) -> list[str]:
        """Public pattern view (consolidation canon review)."""
        return self._patterns_of(frag)

    def get(self, hash_: str) -> Fragment | None:
        with self._lock:
            return self._fragments.get(hash_)

    def dump_recent(self, n: int = 10) -> list[Fragment]:
        with self._lock:
            ordered = sorted(
                (f for f in self._fragments.values() if not f.archived),
                key=lambda f: f.last_seen_seq,
                reverse=True,
            )
            return ordered[:n]

    def __len__(self) -> int:
        """Active fragment count (archived fragments are not live memory)."""
        with self._lock:
            return sum(1 for f in self._fragments.values() if not f.archived)

    def total_count(self) -> int:
        """All fragments ever held, archived included."""
        with self._lock:
            return len(self._fragments)

    # -- retrieval protection (v0.8.0 retention fix) ------------------------

    def mark_used(self, hashes, basis: str = "retrieval") -> list[str]:
        """Mark fragments as used in the current rebirth cycle.

        Use = the fragment did work this cycle: an ACT-R retrieval
        hit (grant_protection calls this), a re-occurrence
        (add()), or a corroboration re-event (research). Rebirth
        turns a survival in a used cycle into a used survival
        (v0.8.1 Fix 1b) and confirms provisional canons used in a
        later cycle (v0.8.2). `basis` records which kind of use
        marked the fragment first this cycle. Returns hashes newly
        marked.
        """
        marked = []
        with self._lock:
            for h in hashes:
                frag = self._fragments.get(h)
                if frag is not None and not frag.archived and not frag.used_this_cycle:
                    frag.used_this_cycle = True
                    frag.used_basis = basis
                    marked.append(h)
        return marked

    def clear_used_cycle(self) -> int:
        """Reset per-cycle use flags (rebirth consumed them).

        Returns how many fragments carried the flag. A survival
        counts as used only for the cycle in which the use
        happened, so flags never leak across rebirth cycles.
        """
        cleared = 0
        with self._lock:
            for frag in self._fragments.values():
                if frag.used_this_cycle:
                    frag.used_this_cycle = False
                    frag.used_basis = ""
                    cleared += 1
        return cleared

    def grant_protection(self, hashes, value: float) -> list[str]:
        """Raise protection to at least `value` for the named fragments.

        Called when ACT-R retrieval returns a fragment above
        threshold (pulse cycle and host ask): retrieval practice
        marks the fragment as recently used, and rebirth selection
        may not prune it while protection holds. A retrieval hit
        is also use evidence for canonization (v0.8.1 Fix 1b), so
        named fragments are marked used even when their protection
        is already at the grant value or protection is disabled
        (value <= 0). Returns the hashes whose protection actually
        rose (for ledgering). A value <= 0 disables grants.
        """
        self.mark_used(hashes)
        if value <= 0.0:
            return []
        granted = []
        with self._lock:
            for h in hashes:
                frag = self._fragments.get(h)
                if frag is not None and not frag.archived:
                    if frag.protection < value:
                        frag.protection = float(value)
                        granted.append(h)
                    # A fresh retrieval refreshes the decay clock
                    # even when protection is already at the grant
                    # value (v1.4.0 continuous decay).
                    if frag.protection <= value:
                        frag.protection_grant_value = float(value)
                        frag.protection_age_cycles = 0
        return granted

    def decay_protection(self, factor: float) -> int:
        """Multiply every fragment's protection by `factor` (legacy).

        Pre-v1.4.0 decay API, kept for callers/tests that speak in
        per-cycle factors; equivalent to decay_protection_lambda
        with lambda = -ln(factor) for factor > 0. Runs once per
        rebirth cycle. Returns how many fragments carried
        protection into the decay.
        """
        decayed = 0
        with self._lock:
            for frag in self._fragments.values():
                if frag.protection > 0.0:
                    frag.protection *= factor
                    frag.protection_age_cycles += 1
                    decayed += 1
        return decayed

    def decay_protection_lambda(self, lam: float) -> int:
        """Age every protection by one cycle under exp(-lambda*t).

        protection(t) = grant * exp(-lambda * cycles_since_grant)
        (v1.4.0). The stored value is recomputed from the grant
        value and age so the formula holds exactly at integer
        cycles for any lambda; lambda = ln(2) reproduces the old
        x0.5-per-cycle values (1.0, 0.5, 0.25, ...). lambda <= 0
        means protection does not fade. Returns how many fragments
        carried protection into the decay.
        """
        decayed = 0
        with self._lock:
            for frag in self._fragments.values():
                if frag.protection > 0.0:
                    frag.protection_age_cycles += 1
                    grant = frag.protection_grant_value or frag.protection
                    if lam > 0.0:
                        frag.protection = grant * math.exp(
                            -lam * frag.protection_age_cycles)
                    decayed += 1
        return decayed

    def echo_tallies(self) -> dict[str, int]:
        """Canon-echo pattern tallies (the echo part of OCT load).

        Echoes are spiral load for OCT-1 (pattern_counts includes
        them) even though canon fragments themselves are archive;
        loop-learning causal attribution reads them through here.
        """
        tallies: dict[str, int] = {}
        with self._lock:
            for h, n in self._echoes.items():
                frag = self._fragments.get(h)
                if frag is None:
                    continue
                for pat in self.patterns_of(frag):
                    tallies[pat] = tallies.get(pat, 0) + n
        return tallies

    def echo_entries(self) -> list[tuple[str, list[str], int]]:
        """Per-canon echo contributions: (hash, patterns, echo_count).

        Lets causal attribution assign echo load to the emission
        that produced it (a canon-rehearsal emission's marginal
        load is its echo increment), instead of treating echoes
        as unattributed mass.
        """
        entries: list[tuple[str, list[str], int]] = []
        with self._lock:
            for h in sorted(self._echoes):
                frag = self._fragments.get(h)
                if frag is not None and self._echoes[h] > 0:
                    entries.append((h, self.patterns_of(frag),
                                    self._echoes[h]))
        return entries

    def protected_hashes(self, threshold: float) -> list[str]:
        """Hashes of active fragments at/above the protection threshold."""
        with self._lock:
            return [
                f.hash for f in self._fragments.values()
                if not f.archived and f.protection >= threshold
            ]

    # -- prune ------------------------------------------------------------

    def prune(self, keep_hashes: set[str],
              archived_by: str = "rebirth_prune") -> list[Fragment]:
        """Retire every active fragment not in keep_hashes to the
        archive. Returns dropped.

        Prune-to-archive (v1.12.0 retention): rebirth selection
        removes fragments from the spiral, never from existence.
        Dropped fragments are archived (excluded from coherence
        load, rebirth pool, and active retrieval; reachable via
        the archive recall channel and revived by re-ingest),
        with provenance naming the archiving path. Nothing is
        silently erased: the drop set is ledgered by the caller
        (rebirth_planned / relief_drop) and the fragment remains
        in the store. Archived fragments are exempt from further
        pruning. Tallies are computed on demand from live
        fragments, so pattern counts always reflect the spiral
        exactly after a prune.
        """
        with self._lock:
            dropped = [
                f for h, f in self._fragments.items()
                if h not in keep_hashes and not f.archived
            ]
            for frag in dropped:
                frag.archived = True
                prov = dict(frag.provenance or {})
                prov["archived_by"] = archived_by
                frag.provenance = prov
                self._echoes.pop(frag.hash, None)
            return dropped

    # -- persistence ------------------------------------------------------

    def to_json(self) -> dict:
        with self._lock:
            return {
                "seq": self._seq,
                "pattern_mode": self.pattern_mode,
                "fragments": [f.to_json() for f in self._fragments.values()],
                "echoes": dict(self._echoes),
            }

    @classmethod
    def from_json(cls, data: dict) -> "SymbolicMemory":
        mem = cls(pattern_mode=data.get("pattern_mode", "token"))
        mem._seq = int(data["seq"])
        for fdata in data["fragments"]:
            frag = Fragment.from_json(fdata)
            mem._fragments[frag.hash] = frag
        mem._echoes = {str(k): int(v) for k, v in data.get("echoes", {}).items()}
        return mem

    def save(self, path: str) -> None:
        with open(path, "w", encoding="utf-8") as fh:
            json.dump(self.to_json(), fh, sort_keys=True)

    @classmethod
    def load(cls, path: str) -> "SymbolicMemory":
        with open(path, "r", encoding="utf-8") as fh:
            return cls.from_json(json.load(fh))
