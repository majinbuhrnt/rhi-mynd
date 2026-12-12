# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
"""Compaction (2.0): checkpointing, consolidation summaries, decay tiers.

B's 2.0 compaction rule: compresses, NEVER silently erases. Every
mechanism here keeps the original record reachable and the operation
reversible or provenance-carrying:

1. Ledger checkpointing — ``checkpoint_ledger`` moves the oldest
   ledger entries (all but ``keep_tail``) into gzip cold storage
   under ``home/cold/`` and replaces them in the hot ledger with one
   synthetic checkpoint-anchor entry. ``verify_with_checkpoints``
   reconstructs the full chain from cold + hot and verifies every
   hash, prev link, span, cold-file digest, and the head anchor.
   ``restore_ledger`` reverses a checkpoint byte-identically.

2. Consolidation summaries — ``consolidate_archived`` clusters
   archived fragments by token overlap and adds one active,
   extractive summary fragment per cluster. Sources stay archived
   and reachable; the summary's provenance (``summary_of`` and
   ``depends_on``) names every source hash, so correction
   propagation reaches the summary if a source is corrected.

3. Tiered owner-policy decay — ``compaction_plan`` is a pure
   classification (protected / standard / compact_first) with a
   reason per fragment. It writes nothing; it is the policy surface
   a future compaction pass would consume.

Checkpoint-anchor design (the load-bearing decision):

- The hot ledger after a checkpoint is ``[anchor] + tail`` where the
  anchor is an entry with ``event="compaction_checkpoint"``,
  ``data.checkpoint_anchor=True``, ``seq`` = last moved seq,
  ``prev`` = the moved span's head hash, and data naming the span
  range, count, span head hash, cold file, and the cold file's
  SHA-256. The anchor entry IS the ledgered checkpoint event; no
  separate event is appended after the move, because a separate
  appended entry would make the reconstructed ledger differ from
  the original by that entry and break byte-identical reversal.
- The head-anchor file (``ledger.jsonl.head``) is untouched: the
  tail head (seq, hash) does not change. The existing ``Ledger``
  class therefore opens a checkpointed ledger without its
  fail-closed truncation state triggering, and appends continue the
  chain at the correct seq/prev. ``entries()`` consumers see the
  anchor entry plus the tail — documented, deliberate.
- Integration (shipped with 2.0): ``Ledger.verify()`` delegates to
  ``verify_with_checkpoints`` when the hot ledger starts at an
  anchor, and ``Ledger.all_entries()`` reconstructs the full
  logical chain via ``reconstructed_entries``, so a checkpointed
  home opens through ``MyndSession``/``Store`` normally. Honest
  limit: ``Ledger.entries()`` is still hot-only (anchor + tail),
  and consumers that read it directly see only the tail — notably
  ACT-R occurrence history (``actr.occurrence_times``) and the SR
  model / previous-use seeds in ``api.py``, so activation and
  successor statistics lose their pre-checkpoint occurrences
  after a checkpoint (fragments themselves are untouched; the
  cold span remains the record). Digest/self-diff paths use
  ``all_entries()`` and see full history.
- Anchors chain: a second checkpoint moves the first anchor into
  its cold segment, and the new anchor names the new cold file.
  Verification discovers cold segments by walking anchors from hot
  to oldest. ``home/cold/checkpoints.json`` is a human/tooling
  manifest written last; the anchor chain, not the manifest, is
  authoritative, so a crash between hot replacement and manifest
  write leaves a verifiable home.
- ``keep_tail`` must be >= 1: with an empty tail, appends would
  chain onto the synthetic anchor hash and reconstruction would
  break. Refused loudly instead.
- Reversal: ``restore_ledger`` concatenates the exact original
  line bytes (cold segments + hot tail, anchors dropped, any
  post-checkpoint entries retained), restores the head anchor,
  verifies with the plain ``Ledger`` class, appends a
  ``compaction_restored`` event, and only then removes the cold
  files (their content is back in the hot ledger; nothing is
  erased). With ``append_event=False`` the restored ledger is
  byte-identical to the pre-checkpoint ledger.

Safety: dry-run by default everywhere a write is possible
(``confirm=False`` plans only, writes nothing). Checkpoint and
restore refuse when verification fails, and refuse outright
(dry-run included) while another live process holds the home's
single-writer ``.lock`` — rewriting the ledger under a live
session would let that session append at a stale seq and break
the chain; stop the session first. (Consolidation runs inside
the session that owns the lock, via the CLI, so it needs no
separate check.) Cold storage is written
and read-back-verified before the hot ledger is touched; hot and
manifest writes are tmp+replace; a failed post-checkpoint
verification rolls the hot ledger back to its original bytes.

Stdlib only.
"""

from __future__ import annotations

import gzip
import hashlib
import json
import os
import re
import zlib
from datetime import datetime, timezone

from .ledger import Ledger
from .memory import content_hash, tokenize
from .propagation import propagation_flag

CHECKPOINT_EVENT = "compaction_checkpoint"
RESTORE_EVENT = "compaction_restored"
SUMMARY_EVENT = "consolidation_summary"
SUMMARY_KIND = "summary"
DEFAULT_KEEP_TAIL = 100
DEFAULT_SIMILARITY_THRESHOLD = 0.25
COLD_DIR_NAME = "cold"
MANIFEST_NAME = "checkpoints.json"
GENESIS_PREV = "0" * 64

_STOPWORDS = frozenset({
    "a", "an", "the", "of", "to", "in", "on", "at", "by", "for",
    "with", "and", "or", "is", "are", "was", "were", "be", "been",
    "it", "its", "this", "that", "as", "from", "has", "have", "had",
    "not", "but", "over", "under", "into", "than", "then", "so",
})


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _entry_hash(entry_without_hash: dict) -> str:
    """Mirror of ledger._entry_hash (canonical JSON SHA-256).

    Reimplemented rather than imported (private name); the test
    suite verifies real ledgers through this function, so any
    drift from ledger.py fails loudly."""
    canonical = json.dumps(entry_without_hash, sort_keys=True,
                           separators=(",", ":"))
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def _sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _ledger_path(home: str) -> str:
    return os.path.join(home, "ledger.jsonl")


def _cold_dir(home: str) -> str:
    return os.path.join(home, COLD_DIR_NAME)


def _live_writer_pid(home: str) -> int | None:
    """Pid of another live process holding home/.lock, else None.

    Reuses portability._live_lock_pid (same single-writer rule as
    Store/import-home: own pid and stale/dead pids do not count).
    Imported lazily — portability imports Store, which must not
    become a load-time dependency of the ledger layer."""
    from .portability import _live_lock_pid
    return _live_lock_pid(home)


def _live_lock_refusal(home: str, base: dict) -> dict | None:
    pid = _live_writer_pid(home)
    if pid is None:
        return None
    return {**base, "ok": False, "refused": True,
            "reason": "live_writer_lock", "lock_pid": pid,
            "message": f"a live RHI Mynd process (pid {pid}) is "
                       f"using {home}; stop it before compacting "
                       "that home (checkpoint/restore rewrite the "
                       "ledger and must be the only writer)"}


def _is_anchor(entry) -> bool:
    return (isinstance(entry, dict)
            and entry.get("event") == CHECKPOINT_EVENT
            and isinstance(entry.get("data"), dict)
            and entry["data"].get("checkpoint_anchor") is True)


def _parse_lines(raw: bytes, label: str, errors: list) -> list:
    """[(raw_line_bytes, entry_dict), ...] for non-empty lines."""
    out = []
    for line in raw.splitlines(keepends=True):
        if not line.strip():
            continue
        try:
            entry = json.loads(line.decode("utf-8"))
        except (UnicodeDecodeError, ValueError):
            errors.append(f"{label}: unparseable ledger line")
            continue
        if not isinstance(entry, dict):
            errors.append(f"{label}: ledger line is not an object")
            continue
        out.append((line, entry))
    return out


def _collect(home: str) -> dict:
    """Read hot ledger + cold segments (anchor-walked).

    Returns raw structure plus errors; chain validation lives in
    verify_with_checkpoints. Segments are returned oldest-first.
    """
    errors: list[str] = []
    result = {
        "errors": errors,
        "hot_lines": [],
        "segments": [],          # oldest-first cold segments
        "hot_bytes": 0,
        "ledger_exists": False,
        "orphan_cold_files": [],
        "manifest_present": False,
        "manifest_agrees": None,
    }
    path = _ledger_path(home)
    if not os.path.exists(path):
        errors.append("ledger_missing")
        return result
    result["ledger_exists"] = True
    with open(path, "rb") as fh:
        hot_raw = fh.read()
    result["hot_bytes"] = len(hot_raw)
    result["hot_lines"] = _parse_lines(hot_raw, "hot", errors)
    result["hot_raw"] = hot_raw

    # Walk anchors: hot anchor -> its cold segment -> that
    # segment's anchor -> ... oldest. Collected newest-first.
    segments_newest_first = []
    seen_files = set()
    lines = result["hot_lines"]
    label = "hot"
    while lines and _is_anchor(lines[0][1]):
        anchor = lines[0][1]
        data = anchor["data"]
        cold_file = str(data.get("cold_file") or "")
        if (not cold_file or os.path.basename(cold_file) != cold_file
                or cold_file in seen_files):
            errors.append(f"{label}: anchor names invalid cold file "
                          f"{cold_file!r}")
            break
        seen_files.add(cold_file)
        cold_path = os.path.join(_cold_dir(home), cold_file)
        if not os.path.exists(cold_path):
            errors.append(f"{label}: cold file missing: {cold_file}")
            break
        with open(cold_path, "rb") as fh:
            cold_raw = fh.read()
        if _sha256(cold_raw) != data.get("cold_sha256"):
            errors.append(f"cold file digest mismatch: {cold_file}")
        try:
            segment_raw = gzip.decompress(cold_raw)
        except (OSError, EOFError, zlib.error) as exc:
            errors.append(f"cold file unreadable: {cold_file}: {exc!r}")
            segment_raw = b""
        segment_lines = _parse_lines(segment_raw, cold_file, errors)
        segments_newest_first.append({
            "anchor": anchor,
            "cold_file": cold_file,
            "cold_bytes": len(cold_raw),
            "lines": segment_lines,
            "raw": segment_raw,
        })
        lines = segment_lines
        label = cold_file
    result["segments"] = list(reversed(segments_newest_first))

    cold_dir = _cold_dir(home)
    if os.path.isdir(cold_dir):
        result["orphan_cold_files"] = sorted(
            name for name in os.listdir(cold_dir)
            if name.endswith(".jsonl.gz") and name not in seen_files)
        manifest_path = os.path.join(cold_dir, MANIFEST_NAME)
        if os.path.exists(manifest_path):
            result["manifest_present"] = True
            try:
                with open(manifest_path, encoding="utf-8") as fh:
                    manifest = json.load(fh)
                named = {str(c.get("cold_file"))
                         for c in manifest.get("checkpoints", [])
                         if isinstance(c, dict)}
                result["manifest_agrees"] = named == seen_files
            except (OSError, ValueError):
                result["manifest_agrees"] = False
    return result


def _real_lines(collected: dict) -> list:
    """All real (non-anchor) lines, oldest-first: cold segments
    then hot tail. Each item is (raw_line_bytes, entry)."""
    out = []
    for segment in collected["segments"]:
        out.extend((raw, e) for raw, e in segment["lines"]
                   if not _is_anchor(e))
    out.extend((raw, e) for raw, e in collected["hot_lines"]
               if not _is_anchor(e))
    return out


def reconstructed_entries(home: str) -> list[dict]:
    """The full real entry list (cold + hot, anchors dropped).

    The integration point for ledger consumers that need complete
    history from a checkpointed home. Raises ValueError when the
    home does not verify — never hand back a partial chain as if
    it were whole."""
    report = verify_with_checkpoints(home)
    if not report["ok"]:
        raise ValueError(
            f"checkpointed ledger does not verify: {report['errors']}")
    return [entry for _raw, entry in _real_lines(_collect(home))]


def verify_with_checkpoints(home: str) -> dict:
    """Verify the full chain across cold storage + hot ledger.

    Checks: every cold file's SHA-256 against its anchor; each
    anchor's span range/count/head against its segment; seq
    contiguity from 0; every prev link; every entry hash; the
    head-anchor file against the reconstructed head. A home with
    no checkpoints verifies exactly as Ledger.verify() would.
    The manifest is reported (present/agrees) but not trusted:
    the anchor chain is authoritative.
    """
    collected = _collect(home)
    errors = list(collected["errors"])
    checkpoints = []

    # Anchor placement: at most one anchor, first line only, in
    # hot and in each cold segment.
    for label, lines in [("hot", collected["hot_lines"])] + [
            (s["cold_file"], s["lines"]) for s in collected["segments"]]:
        for i, (_raw, entry) in enumerate(lines):
            if _is_anchor(entry) and i != 0:
                errors.append(f"{label}: checkpoint anchor not first "
                              f"(line {i})")

    # Per-segment span checks against its anchor.
    for segment in collected["segments"]:
        anchor = segment["anchor"]
        data = anchor["data"]
        real = [e for _raw, e in segment["lines"] if not _is_anchor(e)]
        span_from, span_to = data.get("span_from"), data.get("span_to")
        checkpoints.append({
            "span_from": span_from,
            "span_to": span_to,
            "count": data.get("count"),
            "span_head_hash": data.get("span_head_hash"),
            "cold_file": segment["cold_file"],
            "cold_bytes": segment["cold_bytes"],
            "cold_sha256": data.get("cold_sha256"),
            "anchor_hash": anchor.get("hash"),
        })
        if not real:
            errors.append(f"{segment['cold_file']}: empty span")
            continue
        if anchor.get("seq") != span_to:
            errors.append(f"{segment['cold_file']}: anchor seq != span_to")
        if anchor.get("prev") != data.get("span_head_hash"):
            errors.append(f"{segment['cold_file']}: anchor prev != "
                          "span head hash")
        if data.get("count") != len(real) or (
                isinstance(span_from, int) and isinstance(span_to, int)
                and span_to - span_from + 1 != len(real)):
            errors.append(f"{segment['cold_file']}: span count mismatch")
        if not (isinstance(span_from, int)
                and isinstance(span_to, int)
                and [e.get("seq") for e in real]
                == list(range(span_from, span_to + 1))):
            errors.append(f"{segment['cold_file']}: span seqs not "
                          "contiguous range")
        if real[-1].get("hash") != data.get("span_head_hash"):
            errors.append(f"{segment['cold_file']}: span head hash "
                          "mismatch")
        stored = anchor.get("hash")
        recomputed = _entry_hash(
            {k: v for k, v in anchor.items() if k != "hash"})
        if stored != recomputed:
            errors.append(f"{segment['cold_file']}: anchor hash mismatch")

    # Global chain over reconstructed real entries.
    real_lines = _real_lines(collected)
    prev = GENESIS_PREV
    first_bad_seq = None
    for i, (_raw, entry) in enumerate(real_lines):
        problem = None
        if entry.get("seq") != i:
            problem = f"seq gap at position {i}: seq={entry.get('seq')!r}"
        elif entry.get("prev") != prev:
            problem = f"prev link broken at seq {i}"
        elif entry.get("hash") != _entry_hash(
                {k: v for k, v in entry.items() if k != "hash"}):
            problem = f"entry hash mismatch at seq {i}"
        if problem:
            errors.append(problem)
            if first_bad_seq is None:
                first_bad_seq = i
            break
        prev = entry["hash"]

    # Head anchor file vs reconstructed head (mirrors
    # Ledger.verify: anchor required once entries exist).
    head = {"seq": len(real_lines) - 1, "hash": prev}
    anchor_path = _ledger_path(home) + ".head"
    if collected["ledger_exists"]:
        if not os.path.exists(anchor_path):
            if real_lines:
                errors.append("head anchor file missing")
        else:
            try:
                with open(anchor_path, encoding="utf-8") as fh:
                    head_anchor = json.load(fh)
            except (OSError, ValueError):
                errors.append("head anchor file corrupt")
                head_anchor = None
            if isinstance(head_anchor, dict):
                if (head_anchor.get("seq") != head["seq"]
                        or head_anchor.get("hash") != head["hash"]):
                    errors.append("head anchor disagrees with "
                                  "reconstructed head")
            elif head_anchor is not None:
                errors.append("head anchor is not an object")

    hot_real = sum(1 for _r, e in collected["hot_lines"]
                   if not _is_anchor(e))
    return {
        "ok": not errors,
        "errors": errors,
        "first_bad_seq": first_bad_seq,
        "entries": len(real_lines),
        "hot_entries": hot_real,
        "cold_entries": len(real_lines) - hot_real,
        "hot_bytes": collected["hot_bytes"],
        "checkpoints": checkpoints,
        "head": head,
        "manifest_present": collected["manifest_present"],
        "manifest_agrees": collected["manifest_agrees"],
        "orphan_cold_files": collected["orphan_cold_files"],
    }


def _atomic_write_bytes(path: str, data: bytes) -> None:
    tmp = path + ".tmp"
    with open(tmp, "wb") as fh:
        fh.write(data)
        fh.flush()
        os.fsync(fh.fileno())
    os.replace(tmp, path)


def checkpoint_ledger(home: str, keep_tail: int = DEFAULT_KEEP_TAIL,
                      confirm: bool = False) -> dict:
    """Move all but the newest ``keep_tail`` real entries to cold
    storage. Dry-run unless ``confirm=True``.

    Refuses (report ok=False, no writes) when another live
    process holds the home lock, when verification fails, or
    when the cold filename collides with different content. No-op
    (ok=True, checkpointed=False) when the tail already covers
    the whole hot ledger.
    """
    if isinstance(keep_tail, bool) or not isinstance(keep_tail, int) \
            or keep_tail < 1:
        raise ValueError("keep_tail must be an int >= 1 (an empty "
                         "tail would chain appends onto the "
                         "synthetic anchor)")
    verify = verify_with_checkpoints(home)
    base = {"dry_run": not confirm, "keep_tail": keep_tail,
            "checkpointed": False, "verify": verify}
    refusal = _live_lock_refusal(home, base)
    if refusal is not None:
        return refusal
    if not verify["ok"]:
        return {**base, "ok": False, "refused": True,
                "reason": "verification_failed"}
    collected = _collect(home)
    hot_lines = collected["hot_lines"]
    real_positions = [i for i, (_r, e) in enumerate(hot_lines)
                      if not _is_anchor(e)]
    if len(real_positions) <= keep_tail:
        return {**base, "ok": True, "reason": "tail_covers_hot_ledger",
                "hot_entries": len(real_positions)}
    cut = real_positions[-keep_tail]      # first kept line index
    moved_lines = hot_lines[:cut]
    kept_lines = hot_lines[cut:]
    moved_real = [e for _r, e in moved_lines if not _is_anchor(e)]
    span_from = int(moved_real[0]["seq"])
    span_to = int(moved_real[-1]["seq"])
    span_head = moved_real[-1]["hash"]
    segment_raw = b"".join(raw for raw, _e in moved_lines)
    cold_raw = gzip.compress(segment_raw, compresslevel=9, mtime=0)
    cold_file = f"ledger-{span_from:06d}-{span_to:06d}.jsonl.gz"
    cold_path = os.path.join(_cold_dir(home), cold_file)
    if os.path.exists(cold_path):
        with open(cold_path, "rb") as fh:
            if fh.read() != cold_raw:
                return {**base, "ok": False, "refused": True,
                        "reason": "cold_file_collision",
                        "cold_file": cold_file}
    anchor_entry = {
        "seq": span_to,
        "ts": _utc_now(),
        "event": CHECKPOINT_EVENT,
        "data": {
            "checkpoint_anchor": True,
            "span_from": span_from,
            "span_to": span_to,
            "count": len(moved_real),
            "span_head_hash": span_head,
            "cold_file": cold_file,
            "cold_sha256": _sha256(cold_raw),
            "cold_bytes": len(cold_raw),
            "moved_bytes": len(segment_raw),
            "keep_tail": keep_tail,
        },
        "prev": span_head,
    }
    anchor_entry["hash"] = _entry_hash(anchor_entry)
    anchor_line = (json.dumps(anchor_entry, sort_keys=True)
                   + "\n").encode("utf-8")
    kept_raw = b"".join(raw for raw, _e in kept_lines)
    plan = {
        **base,
        "ok": True,
        "span_from": span_from,
        "span_to": span_to,
        "count": len(moved_real),
        "span_head_hash": span_head,
        "cold_file": cold_file,
        "cold_bytes": len(cold_raw),
        "moved_bytes": len(segment_raw),
        "hot_bytes_before": collected["hot_bytes"],
        "hot_bytes_after": len(anchor_line) + len(kept_raw),
        "head": verify["head"],
    }
    if not confirm:
        return {**plan, "reason": "dry_run_plan"}

    # Write + read-back-verify cold storage BEFORE touching hot.
    os.makedirs(_cold_dir(home), exist_ok=True)
    cold_existed = os.path.exists(cold_path)
    if not cold_existed:
        _atomic_write_bytes(cold_path, cold_raw)
    with open(cold_path, "rb") as fh:
        readback = fh.read()
    if readback != cold_raw or gzip.decompress(readback) != segment_raw:
        return {**plan, "ok": False, "refused": True,
                "reason": "cold_readback_failed"}
    original_hot_raw = collected["hot_raw"]
    _atomic_write_bytes(_ledger_path(home), anchor_line + kept_raw)
    after = verify_with_checkpoints(home)
    if not after["ok"]:
        # Roll the hot ledger back; cold file becomes an orphan
        # (reported by verify), history untouched.
        _atomic_write_bytes(_ledger_path(home), original_hot_raw)
        return {**plan, "ok": False, "refused": True,
                "reason": "post_checkpoint_verification_failed",
                "rolled_back": True, "verify_after": after}
    # Manifest last, informational only (anchor chain rules).
    manifest_written = True
    try:
        manifest = {
            "schema": "rhi-mynd/compaction-checkpoints@1",
            "updated_at": _utc_now(),
            "checkpoints": after["checkpoints"],
            "head": after["head"],
        }
        _atomic_write_bytes(
            os.path.join(_cold_dir(home), MANIFEST_NAME),
            (json.dumps(manifest, indent=1, sort_keys=True)
             + "\n").encode("utf-8"))
    except OSError:
        manifest_written = False
    return {**plan, "checkpointed": True, "verify_after": after,
            "manifest_written": manifest_written}


def restore_ledger(home: str, confirm: bool = True,
                   append_event: bool = True) -> dict:
    """Reverse all checkpoints: reconstruct the original ledger.

    The reconstructed bytes are the exact original line bytes
    (anchors dropped, post-checkpoint entries retained). The
    head anchor is restored, plain Ledger.verify() must pass,
    a compaction_restored event is appended (unless
    append_event=False, for exact byte-identity), and only then
    are cold files removed — their content is back in the hot
    ledger, so removal erases nothing. Refuses (no writes) while
    another live process holds the home lock.
    """
    verify = verify_with_checkpoints(home)
    base = {"dry_run": not confirm, "restored": False,
            "verify": verify}
    refusal = _live_lock_refusal(home, base)
    if refusal is not None:
        return refusal
    if not verify["ok"]:
        return {**base, "ok": False, "refused": True,
                "reason": "verification_failed"}
    if not verify["checkpoints"]:
        return {**base, "ok": True, "reason": "no_checkpoints"}
    collected = _collect(home)
    real_lines = _real_lines(collected)
    reconstructed = b"".join(raw for raw, _e in real_lines)
    plan = {
        **base,
        "ok": True,
        "entries": len(real_lines),
        "reconstructed_bytes": len(reconstructed),
        "reconstruction_sha256": _sha256(reconstructed),
        "spans": [{"span_from": c["span_from"], "span_to": c["span_to"],
                   "cold_file": c["cold_file"]}
                  for c in verify["checkpoints"]],
        "head": verify["head"],
    }
    if not confirm:
        return {**plan, "reason": "dry_run_plan"}

    ledger_path = _ledger_path(home)
    anchor_path = ledger_path + ".head"
    original_hot_raw = collected["hot_raw"]
    with open(anchor_path, "rb") as fh:
        original_anchor_raw = fh.read()
    _atomic_write_bytes(ledger_path, reconstructed)
    _atomic_write_bytes(anchor_path, json.dumps(
        {"seq": verify["head"]["seq"],
         "hash": verify["head"]["hash"]}).encode("utf-8"))
    ok, bad = Ledger(ledger_path).verify()
    if not ok:
        _atomic_write_bytes(ledger_path, original_hot_raw)
        _atomic_write_bytes(anchor_path, original_anchor_raw)
        return {**plan, "ok": False, "refused": True,
                "reason": "restored_ledger_failed_plain_verify",
                "first_bad": bad, "rolled_back": True}
    event_seq = None
    if append_event:
        entry = Ledger(ledger_path).append(RESTORE_EVENT, {
            "spans": plan["spans"],
            "entries": len(real_lines),
            "reconstruction_sha256": plan["reconstruction_sha256"],
        })
        event_seq = int(entry["seq"])
    removed = []
    for checkpoint in verify["checkpoints"]:
        cold_path = os.path.join(_cold_dir(home),
                                 checkpoint["cold_file"])
        try:
            os.remove(cold_path)
            removed.append(checkpoint["cold_file"])
        except OSError:
            pass
    manifest_path = os.path.join(_cold_dir(home), MANIFEST_NAME)
    if os.path.exists(manifest_path):
        try:
            os.remove(manifest_path)
            removed.append(MANIFEST_NAME)
        except OSError:
            pass
    try:
        os.rmdir(_cold_dir(home))
    except OSError:
        pass  # orphan files remain; verify reports them
    return {**plan, "restored": True, "event_seq": event_seq,
            "removed_cold_files": removed,
            "verify_after": verify_with_checkpoints(home)}


# -- consolidation summaries ----------------------------------------------

def _content_tokens(fragment) -> set:
    return {t for t in tokenize(fragment.text) if t not in _STOPWORDS}


def _jaccard(a: set, b: set) -> float:
    if not a or not b:
        return 0.0
    return len(a & b) / len(a | b)


def _first_sentence(text: str) -> str:
    flat = " ".join(str(text).split())
    match = re.search(r"^.*?[.!?](?=\s|$)", flat)
    sentence = match.group(0) if match else flat
    if len(sentence) > 160:
        sentence = sentence[:157].rstrip() + "..."
    if sentence and sentence[-1] not in ".!?":
        sentence += "."
    return sentence


def _summary_text(cluster: list) -> tuple[str, list]:
    """Deterministic extractive summary: shared terms + each
    source's first sentence, sources in hash order. No LLM."""
    ordered = sorted(cluster, key=lambda f: f.hash)
    token_sets = [_content_tokens(f) for f in ordered]
    needed = (len(ordered) + 1) // 2
    freq: dict[str, int] = {}
    for tokens in token_sets:
        for token in tokens:
            freq[token] = freq.get(token, 0) + 1
    shared = sorted((t for t, n in freq.items() if n >= needed),
                    key=lambda t: (-freq[t], t))[:8]
    topic = ", ".join(shared) if shared else "shared context"
    sentences = " ".join(_first_sentence(f.text) for f in ordered)
    text = (f"Consolidated summary of {len(ordered)} archived "
            f"fragments ({topic}): {sentences}")
    return text, shared


def consolidate_archived(memory, ledger=None, min_cluster: int = 3,
                         confirm: bool = False,
                         similarity_threshold: float
                         = DEFAULT_SIMILARITY_THRESHOLD) -> dict:
    """Cluster archived fragments; add one active summary each.

    Eligibility: archived, non-canon, not already a summary, not
    contested, no correction-propagation flag, tier != rejected.
    Summarizing a contested/corrected-away claim into an active
    fragment would resurrect it, so those never cluster. Greedy
    seed clustering on Jaccard(content tokens): deterministic
    (hash order), seed-anchored so clusters cannot chain-drift.
    Sources stay archived and reachable; the summary carries
    provenance summary_of + depends_on naming every source, and
    a consolidation_summary ledger event is appended per new
    (or revived) summary. Dry-run unless confirm=True.
    Idempotent: an existing active summary for the same cluster
    text is reported, not re-ledgered.
    """
    if isinstance(min_cluster, bool) or not isinstance(min_cluster, int) \
            or min_cluster < 2:
        raise ValueError("min_cluster must be an int >= 2")
    archived = memory.archived_fragments()
    eligible, excluded = [], {"canon": 0, "summary": 0, "contested": 0,
                              "propagation_flagged": 0, "rejected": 0,
                              "empty_tokens": 0}
    for frag in archived:
        if frag.canon:
            excluded["canon"] += 1
        elif frag.kind == SUMMARY_KIND:
            excluded["summary"] += 1
        elif propagation_flag(frag) is not None:
            excluded["propagation_flagged"] += 1
        elif frag.contested:
            excluded["contested"] += 1
        elif frag.tier == "rejected":
            excluded["rejected"] += 1
        elif not _content_tokens(frag):
            excluded["empty_tokens"] += 1
        else:
            eligible.append(frag)
    eligible.sort(key=lambda f: f.hash)
    tokens_of = {f.hash: _content_tokens(f) for f in eligible}

    clusters, unclustered = [], []
    remaining = list(eligible)
    while remaining:
        seed = remaining[0]
        cluster = [seed] + [
            f for f in remaining[1:]
            if _jaccard(tokens_of[seed.hash], tokens_of[f.hash])
            >= similarity_threshold]
        if len(cluster) >= min_cluster:
            clusters.append(cluster)
            clustered = {f.hash for f in cluster}
            remaining = [f for f in remaining
                         if f.hash not in clustered]
        else:
            unclustered.append(seed.hash)
            remaining = remaining[1:]

    report_clusters = []
    summaries_created = 0
    for cluster in clusters:
        source_hashes = sorted(f.hash for f in cluster)
        text, shared = _summary_text(cluster)
        planned_hash = content_hash(text)
        record = {
            "source_hashes": source_hashes,
            "cluster_size": len(cluster),
            "shared_terms": shared,
            "summary_hash": planned_hash,
            "summary_text": text,
            "created": False,
            "existing": False,
            "revived": False,
        }
        if confirm:
            existing = memory.get(planned_hash)
            if existing is not None and not existing.archived:
                record["existing"] = True
                summary = existing
            elif existing is not None and existing.archived:
                memory.restore_fragment(planned_hash)
                record["existing"] = True
                record["revived"] = True
                summary = existing
            else:
                summary = memory.add(text, kind=SUMMARY_KIND)
                record["created"] = True
                summaries_created += 1
            if record["created"] or record["revived"]:
                prov = dict(summary.provenance or {})
                prov["summary_of"] = sorted(
                    set(prov.get("summary_of") or []) | set(source_hashes))
                prov["depends_on"] = sorted(
                    set(prov.get("depends_on") or []) | set(source_hashes))
                prov["consolidation_summary"] = {
                    "method": "extractive_first_sentences",
                    "shared_terms": shared,
                    "cluster_size": len(cluster),
                    "similarity_threshold": similarity_threshold,
                }
                summary.provenance = prov
                if ledger is not None:
                    ledger.append(SUMMARY_EVENT, {
                        "summary_hash": summary.hash,
                        "source_hashes": source_hashes,
                        "cluster_size": len(cluster),
                        "shared_terms": shared,
                        "revived": record["revived"],
                    })
            record["sources_still_archived"] = all(
                (memory.get(h) is not None and memory.get(h).archived)
                for h in source_hashes)
            record["summary_active"] = not summary.archived
        report_clusters.append(record)

    return {
        "ok": True,
        "dry_run": not confirm,
        "min_cluster": min_cluster,
        "similarity_threshold": similarity_threshold,
        "archived_total": len(archived),
        "eligible": len(eligible),
        "excluded": excluded,
        "clusters": report_clusters,
        "summaries_created": summaries_created,
        "unclustered_hashes": sorted(unclustered),
    }


# -- tiered owner-policy decay ----------------------------------------------

def _owner_taught(fragment) -> bool:
    prov = fragment.provenance or {}
    return (fragment.kind in ("owner", "user")
            or prov.get("owner_stated") is True
            or prov.get("verified_by") == "owner_ratification")


def compaction_plan(memory, policy: dict | None = None) -> dict:
    """Pure tier classification: protected / standard / compact_first.

    Precedence (first match wins, reason recorded per fragment):
    canon (incl. provisional) -> protected, always, no policy
    override; correcting fragment (named as correcting_hash by a
    propagation flag) -> protected; summary of archived sources
    -> protected (policy protect_summaries, default True; it is
    the only active representation); owner-taught standing
    (owner-stated, uncontested, unflagged) -> protected (policy
    protect_owner_taught, default True). Then compact_first:
    superseded, propagation-flagged, contested, rejected tier,
    loop echoes / policy compact_kinds, archived (policy
    archived_compact_first, default True), strength below policy
    strength_floor (default None = off). Everything else is
    standard. Writes nothing.
    """
    policy = dict(policy or {})
    effective = {
        "protect_owner_taught": bool(
            policy.get("protect_owner_taught", True)),
        "protect_summaries": bool(policy.get("protect_summaries", True)),
        "archived_compact_first": bool(
            policy.get("archived_compact_first", True)),
        "compact_kinds": list(policy.get("compact_kinds") or []),
        "strength_floor": policy.get("strength_floor"),
    }
    fragments = memory.fragments(include_archived=True)
    by_hash = {f.hash: f for f in fragments}
    correcting = set()
    for frag in fragments:
        flag = propagation_flag(frag)
        if flag and flag.get("correcting_hash"):
            correcting.add(str(flag["correcting_hash"]))

    tiers = {"protected": [], "standard": [], "compact_first": []}
    reasons: dict[str, str] = {}
    for frag in sorted(fragments, key=lambda f: f.hash):
        flag = propagation_flag(frag)
        standing = (not frag.contested and flag is None
                    and frag.tier != "rejected")
        if frag.canon:
            tier, reason = "protected", "canon"
        elif frag.hash in correcting:
            tier, reason = "protected", "correcting_fragment"
        elif (effective["protect_summaries"]
                and frag.kind == SUMMARY_KIND
                and any((by_hash.get(h) is None
                         or by_hash[h].archived)
                        for h in (frag.provenance or {}).get(
                            "summary_of") or [])):
            tier, reason = "protected", "summary_of_archived"
        elif (effective["protect_owner_taught"] and standing
                and _owner_taught(frag)):
            tier, reason = "protected", "owner_taught_standing"
        elif flag and flag.get("relation") == "superseded":
            tier, reason = "compact_first", "superseded"
        elif flag is not None:
            tier, reason = "compact_first", "propagation_flagged"
        elif frag.contested:
            tier, reason = "compact_first", "contested"
        elif frag.tier == "rejected":
            tier, reason = "compact_first", "rejected_tier"
        elif frag.kind.startswith("loop:") or any(
                frag.kind == kind or frag.kind.startswith(kind)
                for kind in effective["compact_kinds"] if kind):
            tier, reason = "compact_first", "loop_echo"
        elif frag.archived and effective["archived_compact_first"]:
            tier, reason = "compact_first", "archived"
        elif (effective["strength_floor"] is not None
                and frag.strength < float(effective["strength_floor"])):
            tier, reason = "compact_first", "below_strength_floor"
        else:
            tier, reason = "standard", "standard"
        tiers[tier].append(frag.hash)
        reasons[frag.hash] = reason
    return {
        "tiers": tiers,
        "counts": {name: len(hashes) for name, hashes in tiers.items()},
        "total": len(fragments),
        "reasons": reasons,
        "policy": effective,
    }
