"""C10 — Provenance ledger.

Framework: RHI-MIND Working Framework v0.2, section 2 (C10) and section 6.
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
        if os.path.exists(path):
            self._resume()

    # -- internal ---------------------------------------------------------

    def _resume(self) -> None:
        last = None
        with open(self.path, "r", encoding="utf-8") as fh:
            for line in fh:
                line = line.strip()
                if line:
                    last = json.loads(line)
        if last is not None:
            self._seq = int(last["seq"]) + 1
            self._prev = last["hash"]

    def _write_anchor(self) -> None:
        tmp = self.anchor_path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as fh:
            json.dump({"seq": self._seq - 1, "hash": self._prev}, fh)
        os.replace(tmp, self.anchor_path)

    # -- public -----------------------------------------------------------

    def append(self, event: str, data: dict | None = None) -> dict:
        """Append one event. Returns the stored entry (including its hash)."""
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
            self._write_anchor()
            return entry

    def head(self) -> dict:
        """Current head: last sequence number and its hash."""
        return {"seq": self._seq - 1, "hash": self._prev}

    def entries(self) -> list[dict]:
        if not os.path.exists(self.path):
            return []
        out = []
        with open(self.path, "r", encoding="utf-8") as fh:
            for line in fh:
                line = line.strip()
                if line:
                    out.append(json.loads(line))
        return out

    def verify(self) -> tuple[bool, int | None]:
        """Recompute the chain and check the head anchor.

        Returns (True, None) if the ledger is intact. Returns
        (False, index) where index is the first entry that fails, or
        (False, -1) if the chain is internally consistent but the head
        anchor disagrees (tail truncation or anchor tampering).
        """
        prev = self.GENESIS_PREV
        entries = self.entries()
        for i, entry in enumerate(entries):
            if entry.get("prev") != prev:
                return (False, i)
            stored = entry.get("hash")
            recomputed = _entry_hash({k: v for k, v in entry.items() if k != "hash"})
            if stored != recomputed:
                return (False, i)
            if entry.get("seq") != i:
                return (False, i)
            prev = stored
        if entries:
            if not os.path.exists(self.anchor_path):
                return (False, -1)
            with open(self.anchor_path, "r", encoding="utf-8") as fh:
                anchor = json.load(fh)
            if anchor.get("hash") != prev or anchor.get("seq") != len(entries) - 1:
                return (False, -1)
        return (True, None)
