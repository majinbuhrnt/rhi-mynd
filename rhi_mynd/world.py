# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
"""S4 — World interface: narrow, gated crossings to the outside.

Framework: RHI Mynd Working Framework v0.3, section 2 (S4, built last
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
  size-capped, timeout-bounded, redirects re-gated per hop, and
  robots.txt is respected (RFC 9309; owner can disable in config).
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
import time
import urllib.parse
import urllib.request
import urllib.robotparser
from dataclasses import dataclass

from .lattice import Gate, WorldPolicy, sanitize_outbox_name
from .ledger import Ledger

TEXT_CONTENT_TYPES = ("text/", "application/json", "application/xml")


def _is_text_content_type(ctype: str) -> bool:
    """Text-family content types the S4 fetch accepts. JSON/XML
    suffix types (application/geo+json, application/atom+xml)
    are text payloads with a structured-syntax suffix — the
    NWS API serves geo+json, and rejecting it silently broke
    a primary weather source (found in v1.5 live QA). The
    DuckDuckGo Instant Answer API serves its JSON as
    application/x-javascript; content is parsed as data by
    the extraction layer, never executed."""
    ctype = (ctype or "").lower()
    if any(ctype.startswith(t) for t in TEXT_CONTENT_TYPES):
        return True
    if ctype == "application/x-javascript":
        return True
    return ctype.endswith("+json") or ctype.endswith("+xml")

USER_AGENT = "RHI-Mynd/0.8 (local; user-enabled fetch)"
ROBOTS_AGENT = "RHI-Mynd"


@dataclass
class WorldResult:
    ok: bool
    reason: str
    text: str | None = None
    sha256: str | None = None
    nbytes: int = 0
    source: str = ""
    # Fetch-failure classification (v1.5.3): lets the catalog
    # retry transient failures (DNS, timeout, reset, 5xx,
    # 429) without string-scraping reasons. status is the
    # HTTP status when one was received; error_kind is one
    # of dns/timeout/reset/http/other; retry_after carries
    # a parsed Retry-After seconds value when present.
    status: int | None = None
    error_kind: str | None = None
    retry_after: float | None = None


def _classify_fetch_error(exc: Exception) -> tuple[str, int | None,
                                                   float | None]:
    """(error_kind, http_status, retry_after_s) for a fetch
    exception. DNS failures surface as URLError wrapping
    socket.gaierror (Windows Errno 11001); timeouts as
    TimeoutError/socket.timeout or URLError('timed out')."""
    import socket
    import urllib.error
    status = None
    retry_after = None
    reason = exc
    if isinstance(exc, urllib.error.HTTPError):
        status = int(exc.code)
        headers = getattr(exc, "headers", None) or getattr(
            exc, "hdrs", None)
        raw = None
        if headers is not None:
            try:
                raw = headers.get("Retry-After")
            except Exception:
                raw = None
        if raw is not None:
            try:
                retry_after = float(str(raw).strip())
            except ValueError:
                retry_after = None
        return "http", status, retry_after
    if isinstance(exc, urllib.error.URLError):
        reason = exc.reason
    if isinstance(reason, socket.gaierror):
        return "dns", None, None
    if isinstance(reason, (TimeoutError, socket.timeout)):
        return "timeout", None, None
    if isinstance(reason, (ConnectionResetError, BrokenPipeError,
                           ConnectionAbortedError)):
        return "reset", None, None
    text = str(exc).lower()
    if "getaddrinfo" in text or "name or service not known" in text \
            or "temporary failure in name resolution" in text \
            or "nodename nor servname" in text:
        return "dns", None, None
    if "timed out" in text or "timeout" in text:
        return "timeout", None, None
    if "connection reset" in text or "broken pipe" in text \
            or "connection aborted" in text:
        return "reset", None, None
    return "other", None, None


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
        # robots.txt cache: host -> RobotFileParser | None (no rules)
        # | "unreachable" (5xx/network: deny, per RFC 9309 caution)
        self._robots: dict = {}
        self._last_fetch_at: dict = {}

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

    def check_fetch(self, url: str, triggered_by: int | None) -> tuple[bool, str]:
        """Gate-check a fetch_url crossing without performing it.

        For callers whose content source is local but whose target
        is still a URL (the research organ's fake corpus): the
        allowlist/scheme/initiative rules and the gate_decision
        ledger entry are identical to a real fetch."""
        return self._gate("fetch_url", url, triggered_by)

    def _robots_allows(self, url: str, triggered_by: int | None) -> tuple[bool, str]:
        """robots.txt restraint (RFC 9309), checked after the gate and
        before any fetch. 4xx on robots.txt means no restrictions;
        5xx or a network failure means the host's wishes are unknown,
        so the fetch is refused rather than assumed welcome. A
        Crawl-delay is honored by refusing fetches that come too soon
        (the scheduler retries on a later pulse; nothing sleeps)."""
        if not self.policy.respect_robots:
            return True, "robots check disabled by owner config"
        parts = urllib.parse.urlsplit(url)
        host = parts.netloc
        if host not in self._robots:
            robots_url = f"{parts.scheme}://{host}/robots.txt"
            opener = urllib.request.build_opener(
                _GatedRedirectHandler(self.gate, self.policy, triggered_by))
            request = urllib.request.Request(
                robots_url, headers={"User-Agent": USER_AGENT})
            try:
                with opener.open(request, timeout=10) as resp:
                    body = resp.read(512 * 1024).decode("utf-8", "replace")
                parser = urllib.robotparser.RobotFileParser()
                parser.parse(body.splitlines())
                self._robots[host] = parser
            except urllib.error.HTTPError as exc:
                self._robots[host] = None if 400 <= exc.code < 500 else "unreachable"
            except Exception:
                self._robots[host] = "unreachable"
        entry = self._robots[host]
        if entry == "unreachable":
            allowed, reason = False, "robots.txt unreachable (5xx/network); refusing fetch"
        elif entry is None:
            allowed, reason = True, "no robots.txt restrictions"
        elif not entry.can_fetch(ROBOTS_AGENT, url):
            allowed, reason = False, "robots.txt disallows this path for RHI-Mynd"
        else:
            delay = entry.crawl_delay(ROBOTS_AGENT)
            last = self._last_fetch_at.get(host)
            if delay and last is not None and (time.monotonic() - last) < float(delay):
                allowed, reason = False, f"robots.txt crawl-delay {delay}s not yet elapsed"
            else:
                allowed, reason = True, "robots.txt allows this path"
        self.ledger.append("robots_check", {
            "url": url, "host": host, "allowed": allowed, "reason": reason,
            "triggered_by": triggered_by,
        })
        return allowed, reason

    def fetch_url(self, url: str, triggered_by: int | None,
                  headers: dict | None = None,
                  respect_robots: bool | None = None,
                  timeout: float = 10.0) -> WorldResult:
        allowed, reason = self._gate("fetch_url", url, triggered_by)
        if not allowed:
            return WorldResult(False, reason, source=url)
        if respect_robots is False:
            # Caller-declared API endpoint (a catalog card whose
            # terms govern access): robots.txt is written for web
            # crawlers and is not consulted for this crossing.
            # The skip is ledgered, never silent; rate limits,
            # budgets, and the gate still apply in full.
            self.ledger.append("robots_check", {
                "url": url, "host": urllib.parse.urlsplit(url).netloc,
                "allowed": True,
                "reason": "robots not consulted: API endpoint, "
                          "card terms govern",
                "triggered_by": triggered_by,
            })
        else:
            robots_ok, robots_reason = self._robots_allows(url, triggered_by)
            if not robots_ok:
                return WorldResult(False, robots_reason, source=url)
        self._last_fetch_at[urllib.parse.urlsplit(url).netloc] = time.monotonic()
        opener = urllib.request.build_opener(
            _GatedRedirectHandler(self.gate, self.policy, triggered_by))
        request_headers = {"User-Agent": USER_AGENT}
        request_headers.update(headers or {})
        request = urllib.request.Request(url, headers=request_headers)
        try:
            with opener.open(request, timeout=timeout) as resp:
                ctype = resp.headers.get_content_type()
                if not _is_text_content_type(ctype):
                    return WorldResult(False, f"non-text content-type: {ctype}",
                                       source=url)
                data = resp.read(self.policy.max_bytes + 1)
        except Exception as exc:  # network/HTTP failures are data, not crashes
            kind, status, retry_after = _classify_fetch_error(exc)
            return WorldResult(False, f"fetch failed: {exc}", source=url,
                               status=status, error_kind=kind,
                               retry_after=retry_after)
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
            "header_names": sorted(headers or {}),
        })
        return WorldResult(True, "fetched", text=text, sha256=sha,
                           nbytes=len(data), source=url)

    def post_json(self, url: str, payload: dict, triggered_by: int | None,
                  headers: dict | None = None, timeout: float = 30.0
                  ) -> WorldResult:
        """Gated JSON POST for owner-configured API endpoints (ai_service).

        Same gate as fetch_url (allowlist, scheme, initiative) and the
        same redirect re-gating and size/content-type caps. robots.txt
        is NOT consulted: an owner-authorized API call made with the
        owner's own key is not crawling, and robots governs crawlers.
        The ledger records payload/response hashes and header NAMES
        only — never header values or payload contents."""
        allowed, reason = self._gate("fetch_url", url, triggered_by)
        if not allowed:
            return WorldResult(False, reason, source=url)
        body = json.dumps(payload, sort_keys=True).encode("utf-8")
        self._last_fetch_at[urllib.parse.urlsplit(url).netloc] = time.monotonic()
        opener = urllib.request.build_opener(
            _GatedRedirectHandler(self.gate, self.policy, triggered_by))
        request_headers = {"User-Agent": USER_AGENT,
                           "Content-Type": "application/json"}
        request_headers.update(headers or {})
        request = urllib.request.Request(
            url, data=body, headers=request_headers, method="POST")
        try:
            with opener.open(request, timeout=timeout) as resp:
                ctype = resp.headers.get_content_type()
                if not _is_text_content_type(ctype):
                    return WorldResult(False, f"non-text content-type: {ctype}",
                                       source=url)
                data = resp.read(self.policy.max_bytes + 1)
        except Exception as exc:  # network/HTTP failures are data, not crashes
            kind, status, retry_after = _classify_fetch_error(exc)
            return WorldResult(False, f"post failed: {exc}", source=url,
                               status=status, error_kind=kind,
                               retry_after=retry_after)
        if len(data) > self.policy.max_bytes:
            return WorldResult(False, f"oversize: exceeds {self.policy.max_bytes} bytes",
                               source=url)
        try:
            text = data.decode("utf-8")
        except UnicodeDecodeError:
            return WorldResult(False, "not utf-8 text (binary refused)", source=url)
        sha = hashlib.sha256(data).hexdigest()
        self.ledger.append("world_post", {
            "url": url,
            "payload_sha256": hashlib.sha256(body).hexdigest(),
            "sha256": sha, "bytes": len(data),
            "triggered_by": triggered_by,
            "header_names": sorted(headers or {}),
        })
        return WorldResult(True, "posted", text=text, sha256=sha,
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
