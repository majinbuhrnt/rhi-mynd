# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
"""C10 — Provenance ledger.

Framework: RHI Mynd Working Framework v0.2, section 2 (C10) and section 6.
Append-only, hash-chained JSONL record of every input, gate crossing,
correction, collapse, and rebirth, with timestamps and sources.

Design notes:
- Each entry carries the hash of the previous entry (a hash chain), so
  editing any past entry breaks verification from that point on.
- A separate head-anchor file stores the latest (seq, hash) and is updated
  on every append. Truncating the tail of the ledger therefore changes the
  head and is detected against the anchor. (Lesson applied from the Quillan
  audit, 2026-12-01: a hash chain alone does not catch tail truncation.)
- JSON only, string keys only. No pickle anywhere (framework section 6
  bans pickle.load persistence by name).
- Appends are thread-safe via a lock.
"""

from __future__ import annotations

import hashlib
import json
import os
import threading
from datetime import datetime, timezone


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _entry_hash(entry_without_hash: dict) -> str:
    canonical = json.dumps(entry_without_hash, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


class Ledger:
    """Append-only provenance ledger backed by a JSONL file + head anchor."""

    GENESIS_PREV = "0" * 64

    def __init__(self, path: str):
        self.path = path
        self.anchor_path = path + ".head"
        self._lock = threading.Lock()
        self._seq = 0
        self._prev = self.GENESIS_PREV
        # Input-event count, maintained on append/resume so
        # experience-keyed caches (SR model) need not re-parse
        # the whole ledger per ask.
        self._input_count = 0
        # Fail-closed truncation state (RHI-AUD-001): set when an
        # anchor exists but the history it anchors is gone or
        # disagrees. Appends raise rather than silently starting
        # a fresh chain over missing history.
        self._truncated = False
        # Parsed-entries cache (v2.0.2 field fix): entries()
        # used to re-read + re-parse the whole JSONL file on
        # every call; face panels call it ~10x per refresh, so
        # a 25k-entry home took tens of seconds per poll and
        # panels never resolved. Cache keyed by (mtime_ns,
        # size); append() extends it in place. verify() reads
        # fresh, bypassing the cache.
        self._entries_cache: list[dict] | None = None
        self._entries_cache_key: tuple[int, int] | None = None
        if os.path.exists(path):
            self._resume()
        self._check_anchor_state()

    # -- internal ---------------------------------------------------------

    def _resume(self) -> None:
        last = None
        with open(self.path, "r", encoding="utf-8") as fh:
            for line in fh:
                line = line.strip()
                if line:
                    last = json.loads(line)
                    if last.get("event") == "input":
                        self._input_count += 1
        if last is not None:
            self._seq = int(last["seq"]) + 1
            self._prev = last["hash"]

    def _read_anchor(self) -> dict | None:
        """Anchor dict, or None when no anchor file exists.
        Raises ValueError on a corrupt anchor."""
        if not os.path.exists(self.anchor_path):
            return None
        with open(self.anchor_path, "r", encoding="utf-8") as fh:
            anchor = json.load(fh)
        if not isinstance(anchor, dict):
            raise ValueError("anchor is not an object")
        return anchor

    def _check_anchor_state(self) -> None:
        """Detect missing-history states at open (AUD-001).

        Truncated (fail closed): corrupt anchor; anchor present
        with seq >= 0 but no ledger entries; anchor seq beyond
        the last entry; anchor hash disagreeing with the entry
        at the anchor seq. An anchor *behind* the ledger (crash
        between ledger write and anchor write) is not flagged
        here — the next append rewrites the anchor and heals
        it, while verify() still reports the disagreement until
        then.
        """
        try:
            anchor = self._read_anchor()
        except (OSError, ValueError):
            self._truncated = True
            return
        if anchor is None:
            return
        anchor_seq = anchor.get("seq")
        if not isinstance(anchor_seq, int) or isinstance(anchor_seq, bool):
            self._truncated = True
            return
        if anchor_seq < 0:
            return  # genesis anchor: no history to lose
        last_seq = self._seq - 1
        if last_seq < anchor_seq:
            self._truncated = True
        elif last_seq == anchor_seq and anchor.get("hash") != self._prev:
            self._truncated = True

    def _write_anchor(self) -> None:
        tmp = self.anchor_path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as fh:
            json.dump({"seq": self._seq - 1, "hash": self._prev}, fh)
        os.replace(tmp, self.anchor_path)

    # -- public -----------------------------------------------------------

    def append(self, event: str, data: dict | None = None) -> dict:
        """Append one event. Returns the stored entry (including its hash).

        Raises RuntimeError when the ledger opened in a truncated
        state (anchor present, anchored history missing or
        disagreeing — RHI-AUD-001): appending would silently
        start a new chain over missing history.
        """
        if self._truncated:
            raise RuntimeError(
                "ledger history is missing or truncated (head "
                "anchor disagrees with the ledger file); refusing "
                "to append over missing history — restore the "
                "ledger file or start a new home")
        with self._lock:
            entry = {
                "seq": self._seq,
                "ts": _utc_now(),
                "event": event,
                "data": data or {},
                "prev": self._prev,
            }
            entry["hash"] = _entry_hash(entry)
            with open(self.path, "a", encoding="utf-8") as fh:
                fh.write(json.dumps(entry, sort_keys=True) + "\n")
            self._prev = entry["hash"]
            self._seq += 1
            if self._entries_cache is not None:
                self._entries_cache.append(entry)
                try:
                    st = os.stat(self.path)
                    self._entries_cache_key = (st.st_mtime_ns,
                                               st.st_size)
                except OSError:
                    self._entries_cache = None
                    self._entries_cache_key = None
            if event == "input":
                self._input_count += 1
            self._write_anchor()
            return entry

    @property
    def input_count(self) -> int:
        return self._input_count

    def head(self) -> dict:
        """Current head: last sequence number and its hash."""
        return {"seq": self._seq - 1, "hash": self._prev}

    def _entries_uncached(self) -> list[dict]:
        if not os.path.exists(self.path):
            return []
        out = []
        with open(self.path, "r", encoding="utf-8") as fh:
            for line in fh:
                line = line.strip()
                if line:
                    out.append(json.loads(line))
        return out

    def entries(self) -> list[dict]:
        """Parsed entries, cached by (mtime_ns, size).

        Returns a shallow copy of the cached list so callers
        cannot mutate the cache. External edits change the
        key and force a re-read."""
        try:
            st = os.stat(self.path)
            key = (st.st_mtime_ns, st.st_size)
        except OSError:
            return []
        with self._lock:
            if (self._entries_cache is not None
                    and self._entries_cache_key == key):
                return list(self._entries_cache)
        out = self._entries_uncached()
        try:
            st = os.stat(self.path)
            key = (st.st_mtime_ns, st.st_size)
        except OSError:
            return out
        with self._lock:
            self._entries_cache = out
            self._entries_cache_key = key
        return list(out)

    def all_entries(self) -> list[dict]:
        """Full logical chain: reconstructed across compaction
        checkpoints when the hot ledger starts at an anchor,
        else the hot entries. Raises on an unverifiable
        checkpointed home rather than returning a partial chain."""
        entries = self.entries()
        if entries and isinstance(entries[0], dict) and (
                entries[0].get("data") or {}).get(
                    "checkpoint_anchor"):
            from .compaction import reconstructed_entries
            home = os.path.dirname(os.path.abspath(self.path))
            return reconstructed_entries(home)
        return entries

    def verify(self) -> tuple[bool, int | None]:
        """Recompute the chain and check the head anchor.

        Returns (True, None) if the ledger is intact. Returns
        (False, index) where index is the first entry that fails, or
        (False, -1) if the chain is internally consistent but the head
        anchor disagrees (tail truncation or anchor tampering).
        """
        prev = self.GENESIS_PREV
        try:
            # Fresh read: verify must never trust the cache.
            entries = self._entries_uncached()
        except (OSError, ValueError):
            return (False, -1)  # unreadable/corrupt ledger line
        if entries and isinstance(entries[0], dict) and (
                entries[0].get("data") or {}).get(
                    "checkpoint_anchor"):
            # 2.0 compaction: hot ledger starts at a checkpoint
            # anchor; the full chain spans cold storage.
            from .compaction import verify_with_checkpoints
            home = os.path.dirname(os.path.abspath(self.path))
            report = verify_with_checkpoints(home)
            return (True, None) if report.get("ok") else (False, 0)
        for i, entry in enumerate(entries):
            if not isinstance(entry, dict):
                return (False, i)
            if entry.get("prev") != prev:
                return (False, i)
            stored = entry.get("hash")
            recomputed = _entry_hash({k: v for k, v in entry.items() if k != "hash"})
            if stored != recomputed:
                return (False, i)
            if entry.get("seq") != i:
                return (False, i)
            prev = stored
        # The anchor is validated whenever an anchor file
        # exists, even with zero entries (RHI-AUD-001): a
        # brand-new ledger (no anchor, no entries) is a valid
        # genesis, but an anchor with its entries gone is a
        # missing historical ledger and fails closed.
        try:
            anchor = self._read_anchor()
        except (OSError, ValueError):
            return (False, -1)  # corrupt anchor
        if anchor is None:
            return (True, None) if not entries else (False, -1)
        if not entries:
            if anchor.get("seq") == -1 and anchor.get("hash") == prev:
                return (True, None)  # genesis anchor, no history yet
            return (False, -1)
        if anchor.get("hash") != prev or anchor.get("seq") != len(entries) - 1:
            return (False, -1)
        return (True, None)
