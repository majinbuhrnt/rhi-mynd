# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
"""C11 — Save-point store hardening.

Framework: RHI Mynd Working Framework, C11 (Evidence ledger /
save-point store) and the Anti-Drift Kernel cycle LIST / WORK /
SAVE / SHRINK. S2 (store.py) already provides atomic saves, rotation,
crash recovery, and a single-writer lock. C11 hardens that base:

- Savepoints carry a schema tag (rhi-mynd/savepoint@2) and a SHA-256
  checksum over the canonical snapshot body. Loading a checksummed
  savepoint verifies the checksum; a mismatch is refused, never
  silently repaired. Legacy v1 savepoints (no checksum) still load,
  and the audit reports them as unchecksummed rather than pretending.
- Named savepoints: decision-point checkpoints kept under
  savepoints/named/ with an index (name, reason, ledger head,
  checksum). Named savepoints are never rotated away by the S2
  rotation; restoring one verifies checksum + ledger ancestry and
  ledgers the restore.
- Anti-Drift SAVE POINT text: a compact LIST / WORK / SAVE / SHRINK
  rendering built only from real state (canons, goals, OCT-1, ledger
  head). Nothing is invented; empty sections say so.
- Audit: every savepoint on disk (latest, rotated, named) is checked
  for parseability, checksum, schema, and ledger-head ancestry.
  Corruption is reported, not hidden.

All local files, stdlib only, no network.
"""

from __future__ import annotations

import json
import os
import re
import tempfile
from datetime import datetime, timezone

from .ledger import Ledger
from .mynd import _snapshot_checksum

INDEX_NAME = "index.json"
_SLUG_RE = re.compile(r"[^a-z0-9]+")


class SavepointError(Exception):
    """Plain-language savepoint failure (shown to the user as-is)."""


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def slugify(name: str) -> str:
    slug = _SLUG_RE.sub("-", name.strip().lower()).strip("-")
    if not slug:
        raise SavepointError("Savepoint name must contain letters or numbers.")
    return slug


def _atomic_write(path: str, text: str) -> None:
    directory = os.path.dirname(path) or "."
    fd, tmp = tempfile.mkstemp(dir=directory, suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            fh.write(text)
            fh.flush()
            os.fsync(fh.fileno())
        os.replace(tmp, path)
    except BaseException:
        try:
            os.remove(tmp)
        except OSError:
            pass
        raise


class SavepointStore:
    """Named savepoints + audit over an S2 home."""

    def __init__(self, home: str):
        self.home = home
        self.named_dir = os.path.join(home, "savepoints", "named")
        self.index_path = os.path.join(self.named_dir, INDEX_NAME)
        self.ledger_path = os.path.join(home, "ledger.jsonl")
        self.latest_path = os.path.join(home, "savepoint.json")
        self.rotated_dir = os.path.join(home, "savepoints")

    # -- index ---------------------------------------------------------------

    def _read_index(self) -> dict:
        if os.path.exists(self.index_path):
            try:
                with open(self.index_path, "r", encoding="utf-8") as fh:
                    data = json.load(fh)
                if isinstance(data, dict) and isinstance(data.get("savepoints"), dict):
                    return data
            except (json.JSONDecodeError, OSError):
                pass
        return {"schema": "rhi-mynd/savepoint-index@1", "savepoints": {}}

    def _write_index(self, index: dict) -> None:
        os.makedirs(self.named_dir, exist_ok=True)
        _atomic_write(self.index_path, json.dumps(index, indent=2, sort_keys=True))

    # -- named savepoints ------------------------------------------------------

    def save_named(self, mind, name: str, reason: str = "") -> dict:
        """Write a named decision-point savepoint. Returns its index record."""
        slug = slugify(name)
        os.makedirs(self.named_dir, exist_ok=True)
        path = os.path.join(self.named_dir, f"{slug}.json")
        fd, tmp = tempfile.mkstemp(dir=self.named_dir, suffix=".tmp")
        os.close(fd)
        try:
            snapshot = mind.save_point(tmp)
            os.replace(tmp, path)
        except BaseException:
            try:
                os.remove(tmp)
            except OSError:
                pass
            raise
        record = {
            "name": name,
            "slug": slug,
            "reason": reason,
            "created_at": _utc_now(),
            "path": os.path.basename(path),
            "ledger_head": snapshot["ledger_head"],
            "checksum": snapshot["checksum"],
            "schema": snapshot.get("schema"),
        }
        index = self._read_index()
        index["savepoints"][slug] = record
        self._write_index(index)
        mind.ledger.append("savepoint_named", {
            "slug": slug, "reason": reason, "checksum": snapshot["checksum"],
        })
        return record

    def list_named(self) -> list[dict]:
        index = self._read_index()
        return [index["savepoints"][k] for k in sorted(index["savepoints"])]

    def get_named(self, name: str) -> dict:
        slug = slugify(name)
        index = self._read_index()
        record = index["savepoints"].get(slug)
        if record is None:
            raise SavepointError(f"No named savepoint called {name!r}.")
        return record

    def restore_named(self, name: str):
        """Load a named savepoint as the live mind (checksum + ancestry checked)."""
        from .mynd import RhiMynd

        record = self.get_named(name)
        path = os.path.join(self.named_dir, record["path"])
        if not os.path.exists(path):
            raise SavepointError(f"Named savepoint file is missing: {record['path']}")
        mind = RhiMynd.load(path, self.ledger_path)
        mind.ledger.append("savepoint_restore", {
            "slug": record["slug"], "checksum": record["checksum"],
        })
        return mind

    # -- audit -----------------------------------------------------------------

    def _audit_one(self, path: str, kind: str, entries: list[dict]) -> dict:
        report: dict = {"kind": kind, "file": os.path.basename(path)}
        try:
            with open(path, "r", encoding="utf-8") as fh:
                snap = json.load(fh)
        except Exception as exc:
            report.update({"ok": False, "error": f"unparseable: {exc!r}"})
            return report
        report["schema"] = snap.get("schema", "legacy-v1 (no schema tag)")
        report["saved_at"] = snap.get("saved_at")
        checksum = snap.get("checksum")
        if checksum is None:
            report["checksum"] = "absent (legacy v1)"
            checksum_ok = None
        else:
            checksum_ok = checksum == _snapshot_checksum(snap)
            report["checksum"] = "ok" if checksum_ok else "MISMATCH"
        head = snap.get("ledger_head") or {}
        seq = head.get("seq")
        ancestry_ok = False
        if isinstance(seq, int):
            by_seq = {int(e["seq"]): e.get("hash") for e in entries
                      if isinstance(e, dict) and "seq" in e}
            ancestry_ok = seq < 0 or by_seq.get(seq) == head.get("hash")
        report["ledger_head"] = head
        report["ancestry_ok"] = ancestry_ok
        report["ok"] = bool(ancestry_ok and checksum_ok is not False)
        return report

    def audit(self) -> dict:
        """Audit latest + rotated + named savepoints against the ledger."""
        entries: list[dict] = []
        ledger_ok = False
        if os.path.exists(self.ledger_path):
            ledger = Ledger(self.ledger_path)
            entries = ledger.all_entries() if hasattr(ledger, 'all_entries') else ledger.entries()
            ledger_ok, _bad = ledger.verify()
        reports = []
        if os.path.exists(self.latest_path):
            reports.append(self._audit_one(self.latest_path, "latest", entries))
        if os.path.isdir(self.rotated_dir):
            for name in sorted(os.listdir(self.rotated_dir)):
                if name.endswith(".json") and name.startswith("savepoint_"):
                    reports.append(self._audit_one(
                        os.path.join(self.rotated_dir, name), "rotated", entries))
        for record in self.list_named():
            path = os.path.join(self.named_dir, record["path"])
            if os.path.exists(path):
                entry = self._audit_one(path, "named", entries)
                entry["name"] = record["name"]
                entry["reason"] = record.get("reason", "")
                reports.append(entry)
            else:
                reports.append({"kind": "named", "name": record["name"],
                                "file": record["path"], "ok": False,
                                "error": "indexed file missing"})
        corrupt = [r for r in reports if not r["ok"]]
        return {
            "schema": "rhi-mynd/savepoint-audit@1",
            "audited_at": _utc_now(),
            "home": self.home,
            "ledger_ok": ledger_ok,
            "ledger_entries": len(entries),
            "savepoints": reports,
            "corrupt_count": len(corrupt),
            "ok": bool(ledger_ok and not corrupt),
        }


def render_save_point_text(mind, store_home: str) -> str:
    """Anti-Drift SAVE POINT (LIST / WORK / SAVE / SHRINK) from real state only."""
    status = mind.status()
    octs = status["oct"]
    head = status["ledger_head"]
    canons = status["canons"]
    goals = status["goals"]
    lines = [
        "# SAVE POINT — RHI Mynd",
        "",
        f"Home: {store_home}",
        f"Ledger: {head['seq'] + 1} entries, head seq {head['seq']} "
        f"hash {head['hash'][:16]}...",
        f"OCT-1: C={octs['C']:.0f} M={octs['M']} drag={octs['drag']:.2f} "
        f"collapsed={octs['collapsed']}",
        f"Fragments: {status['fragments']}  Patterns: {status['patterns']}  "
        f"Archive patterns: {status['archive_patterns']}",
        "",
        "## LIST — what is held",
    ]
    if canons:
        for c in canons:
            lines.append(f"- canon [{c['hash'][:12]}] survivals={c['survivals']} :: {c['text']}")
    else:
        lines.append("- (no canons yet)")
    lines += ["", "## WORK — active goals"]
    if goals:
        for g in goals:
            lines.append(f"- [{g['id']}] {g['kind']} target={g['target']} priority={g['priority']}")
    else:
        lines.append("- (no active goals)")
    lines += [
        "",
        "## SAVE — checkpoint",
        f"- Resume from ledger head seq {head['seq']} (hash {head['hash']}).",
        "- Savepoints: run `mynd savepoint list` / `mynd savepoint audit`.",
        "",
        "## SHRINK — what to drop",
        "- Nothing is pruned silently. Archive patterns stay in the archive;",
        "  the spiral is what OCT-1 monitors. Any shrink is a ledgered rebirth.",
        "",
    ]
    return "\n".join(lines)
