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

    def to_json(self) -> dict:
        return {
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
        }

    @classmethod
    def from_json(cls, data: dict) -> "Fragment":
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
                if frag.canon:
                    # Canon re-occurrence: register a spiral echo so the
                    # live field still feels familiar input.
                    self._echoes[h] = self._echoes.get(h, 0) + 1
            return frag

    # -- reads ------------------------------------------------------------

    def _counts_locked(self, *, canon: bool) -> dict[str, int]:
        tallies: Counter = Counter()
        for frag in self._fragments.values():
            if frag.canon is canon:
                for pat in self._patterns_of(frag):
                    tallies[pat] += frag.count
        return dict(tallies)

    def pattern_counts(self) -> dict[str, int]:
        """Spiral tallies: live, prunable memory. This is what OCT-1 sees.

        Includes canon echoes (live re-occurrences of canon fragments).
        """
        with self._lock:
            tallies = self._counts_locked(canon=False)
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

    def archive_counts(self) -> dict[str, int]:
        """Archive tallies: canon fragments. Governance, not OCT-1 load."""
        with self._lock:
            return self._counts_locked(canon=True)

    def fragments(self) -> list[Fragment]:
        with self._lock:
            return list(self._fragments.values())

    def get(self, hash_: str) -> Fragment | None:
        with self._lock:
            return self._fragments.get(hash_)

    def dump_recent(self, n: int = 10) -> list[Fragment]:
        with self._lock:
            ordered = sorted(
                self._fragments.values(),
                key=lambda f: f.last_seen_seq,
                reverse=True,
            )
            return ordered[:n]

    def __len__(self) -> int:
        with self._lock:
            return len(self._fragments)

    # -- prune ------------------------------------------------------------

    def prune(self, keep_hashes: set[str]) -> list[Fragment]:
        """Remove every fragment not in keep_hashes. Returns dropped list.

        Tallies are computed on demand from live fragments, so pattern
        counts always reflect the spiral exactly after a prune.
        """
        with self._lock:
            dropped = [f for h, f in self._fragments.items() if h not in keep_hashes]
            self._fragments = {
                h: f for h, f in self._fragments.items() if h in keep_hashes
            }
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
