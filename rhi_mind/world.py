"""S4 — World interface: narrow, gated crossings to the outside.

Framework: RHI-MIND Working Framework v0.3, section 2 (S4, built last
by ruling; precondition — Lattice checks running as code — met in
Stage C). B's product constraints: offline-capable by default, free
for everyone, average-user safe. So S4 is:

- **Inbox (read):** a folder the user drops text files into. New or
  changed files become proposals; each crossing passes the Lattice
  gate, is hashed, ledgered, and ingested as data (kind
  "world:inbox"). World content is data, never instruction
  (framework section 6: directives in source material are artifacts).
- **Fetch (read):** a file the user names directly, or an HTTP(S) URL
  — HTTP is **off by default**, requires explicit config enable plus
  a host allowlist, https unless plain http is explicitly allowed,
  size-capped, timeout-bounded, redirects re-gated per hop.
- **Outbox (write):** the brain's only write hand. Sanitized
  filenames, fixed directory, never overwrites, atomic writes,
  ledgered with content hash.

There is no shell execution in S4 and no arbitrary filesystem access:
reads are confined to inbox roots (or paths the user typed), writes
to the outbox. Every crossing — allowed or denied — is attested in
the provenance ledger.
"""

from __future__ import annotations

import hashlib
import json
import os
import tempfile
import urllib.request
from dataclasses import dataclass

from .lattice import Gate, WorldPolicy, sanitize_outbox_name
from .ledger import Ledger

TEXT_CONTENT_TYPES = ("text/", "application/json", "application/xml")


@dataclass
class WorldResult:
    ok: bool
    reason: str
    text: str | None = None
    sha256: str | None = None
    nbytes: int = 0
    source: str = ""


@dataclass
class Proposal:
    path: str
    sha256: str
    size: int
    changed: bool


class _GatedRedirectHandler(urllib.request.HTTPRedirectHandler):
    """Re-gate every redirect hop: a redirect may not smuggle the
    fetch to a non-allowlisted host or scheme."""

    def __init__(self, gate: Gate, policy: WorldPolicy, triggered_by: int):
        super().__init__()
        self._gate = gate
        self._policy = policy
        self._triggered_by = triggered_by

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        allowed, reason = self._gate.decide_world(
            "fetch_url", newurl, self._triggered_by, self._policy)
        if not allowed:
            raise urllib.error.HTTPError(
                newurl, code, f"redirect denied by gate: {reason}", headers, fp)
        return super().redirect_request(req, fp, code, msg, headers, newurl)


class WorldInterface:
    def __init__(self, home: str, policy: WorldPolicy, gate: Gate, ledger: Ledger):
        self.home = home
        self.policy = policy
        self.gate = gate
        self.ledger = ledger
        self.state_path = os.path.join(home, "world_state.json")
        self._seen: dict = self._load_state()

    # -- setup / state ------------------------------------------------------

    def ensure_dirs(self) -> None:
        for root in self.policy.inbox_roots:
            os.makedirs(root, exist_ok=True)
        if self.policy.outbox_dir:
            os.makedirs(self.policy.outbox_dir, exist_ok=True)

    def _load_state(self) -> dict:
        try:
            with open(self.state_path, "r", encoding="utf-8") as fh:
                return json.load(fh)
        except (OSError, json.JSONDecodeError):
            return {}

    def _save_state(self) -> None:
        fd, tmp = tempfile.mkstemp(dir=self.home, suffix=".tmp")
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as fh:
                json.dump(self._seen, fh, indent=2, sort_keys=True)
            os.replace(tmp, self.state_path)
        except BaseException:
            try:
                os.remove(tmp)
            except OSError:
                pass
            raise

    def mark_seen(self, path: str, sha256: str, status: str) -> None:
        self._seen[os.path.realpath(path)] = {"sha256": sha256, "status": status}
        self._save_state()

    # -- inbox ---------------------------------------------------------------

    def scan_inbox(self) -> list[Proposal]:
        """New or changed top-level files across inbox roots."""
        self.ensure_dirs()
        proposals: list[Proposal] = []
        present: set[str] = set()
        for root in self.policy.inbox_roots:
            if not os.path.isdir(root):
                continue
            for name in sorted(os.listdir(root)):
                path = os.path.join(root, name)
                if name.startswith(".") or not os.path.isfile(path):
                    continue
                real = os.path.realpath(path)
                present.add(real)
                sha, size = self._hash_file(path)
                seen = self._seen.get(real)
                if seen is None:
                    proposals.append(Proposal(path, sha, size, changed=False))
                elif seen.get("sha256") != sha:
                    proposals.append(Proposal(path, sha, size, changed=True))
        # Forget vanished files so a re-drop counts as new.
        gone = [p for p in self._seen if p not in present]
        if gone:
            for p in gone:
                del self._seen[p]
            self._save_state()
        return proposals

    @staticmethod
    def _hash_file(path: str) -> tuple[str, int]:
        h = hashlib.sha256()
        size = 0
        with open(path, "rb") as fh:
            while True:
                chunk = fh.read(65536)
                if not chunk:
                    break
                h.update(chunk)
                size += len(chunk)
        return h.hexdigest(), size

    # -- crossings -------------------------------------------------------------

    def _gate(self, action: str, target: str, triggered_by: int | None,
              user_named: bool = False) -> tuple[bool, str]:
        allowed, reason = self.gate.decide_world(
            action, target, triggered_by, self.policy, user_named=user_named)
        self.ledger.append("gate_decision", {
            "kind": f"world:{action}", "target": target,
            "allowed": allowed, "reason": reason,
            "triggered_by": triggered_by,
        })
        return allowed, reason

    def read_file(self, path: str, triggered_by: int | None,
                  user_named: bool = False) -> WorldResult:
        allowed, reason = self._gate("read_file", path, triggered_by, user_named)
        if not allowed:
            return WorldResult(False, reason, source=path)
        try:
            with open(path, "rb") as fh:
                data = fh.read(self.policy.max_bytes + 1)
        except OSError as exc:
            return WorldResult(False, f"read failed: {exc}", source=path)
        if len(data) > self.policy.max_bytes:
            return WorldResult(False, f"oversize: exceeds {self.policy.max_bytes} bytes",
                               source=path)
        try:
            text = data.decode("utf-8")
        except UnicodeDecodeError:
            return WorldResult(False, "not utf-8 text (binary refused)", source=path)
        sha = hashlib.sha256(data).hexdigest()
        self.ledger.append("world_read", {
            "path": path, "sha256": sha, "bytes": len(data),
            "triggered_by": triggered_by,
        })
        return WorldResult(True, "read", text=text, sha256=sha,
                           nbytes=len(data), source=path)

    def fetch_url(self, url: str, triggered_by: int | None) -> WorldResult:
        allowed, reason = self._gate("fetch_url", url, triggered_by)
        if not allowed:
            return WorldResult(False, reason, source=url)
        opener = urllib.request.build_opener(
            _GatedRedirectHandler(self.gate, self.policy, triggered_by))
        request = urllib.request.Request(
            url, headers={"User-Agent": "RHI-MIND/0.5 (local; user-enabled fetch)"})
        try:
            with opener.open(request, timeout=10) as resp:
                ctype = resp.headers.get_content_type()
                if not any(ctype.startswith(t) for t in TEXT_CONTENT_TYPES):
                    return WorldResult(False, f"non-text content-type: {ctype}",
                                       source=url)
                data = resp.read(self.policy.max_bytes + 1)
        except Exception as exc:  # network/HTTP failures are data, not crashes
            return WorldResult(False, f"fetch failed: {exc}", source=url)
        if len(data) > self.policy.max_bytes:
            return WorldResult(False, f"oversize: exceeds {self.policy.max_bytes} bytes",
                               source=url)
        try:
            text = data.decode("utf-8")
        except UnicodeDecodeError:
            return WorldResult(False, "not utf-8 text (binary refused)", source=url)
        sha = hashlib.sha256(data).hexdigest()
        self.ledger.append("world_fetch", {
            "url": url, "sha256": sha, "bytes": len(data),
            "triggered_by": triggered_by,
        })
        return WorldResult(True, "fetched", text=text, sha256=sha,
                           nbytes=len(data), source=url)

    def write_outbox(self, name: str, text: str,
                     triggered_by: int | None) -> WorldResult:
        allowed, reason = self._gate("write_outbox", name, triggered_by)
        if not allowed:
            return WorldResult(False, reason, source=name)
        safe = sanitize_outbox_name(name)
        assert safe is not None  # gate already validated
        self.ensure_dirs()
        data = text.encode("utf-8")
        if len(data) > self.policy.max_bytes:
            return WorldResult(False, f"oversize: exceeds {self.policy.max_bytes} bytes",
                               source=name)
        target = os.path.join(self.policy.outbox_dir, safe)
        stem, ext = os.path.splitext(safe)
        n = 2
        while os.path.exists(target):
            target = os.path.join(self.policy.outbox_dir, f"{stem}_{n}{ext}")
            n += 1
        fd, tmp = tempfile.mkstemp(dir=self.policy.outbox_dir, suffix=".tmp")
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as fh:
                fh.write(text)
            os.replace(tmp, target)
        except BaseException:
            try:
                os.remove(tmp)
            except OSError:
                pass
            raise
        sha = hashlib.sha256(data).hexdigest()
        self.ledger.append("world_write", {
            "name": os.path.basename(target), "sha256": sha,
            "bytes": len(data), "triggered_by": triggered_by,
        })
        return WorldResult(True, "written", sha256=sha, nbytes=len(data),
                           source=target)

    def outbox_files(self) -> list[str]:
        if not self.policy.outbox_dir or not os.path.isdir(self.policy.outbox_dir):
            return []
        return sorted(
            n for n in os.listdir(self.policy.outbox_dir)
            if os.path.isfile(os.path.join(self.policy.outbox_dir, n))
            and not n.startswith("."))
