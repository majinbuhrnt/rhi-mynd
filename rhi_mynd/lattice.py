# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
"""Lattice gate — deterministic checks over proposed actions.

Framework: RHI Mynd Working Framework v0.2, section 6 (Wicker + Lattice)
and section 2 (C12 checks). The Wicker (loops, SOAR, CLARION) proposes;
the Lattice disposes. Every crossing is attested in the ledger by the
caller. Asymmetry of failure: a Lattice failure halts (LatticeFailure
propagates); a Wicker failure degrades (loop disabled, pulse continues).

The three checks stolen from Grok's G2 (kept as Lattice rules, without
the subordination framing):
1. Initiative Gate — write actions require a triggering input and a
   non-collapsed coherence state. Verification carve-out: reads,
   verification, and status are always allowed.
2. Minimum-complete-answer — a status response must carry its required
   fields (OCT state, ledger head, canons, fragment/pattern counts).
3. Capability isn't initiative — having a capability (a loop, a rule)
   never authorizes using it untriggered; rule 1 enforces this
   structurally for every write.
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from urllib.parse import urlparse

from .oct1 import OctState

READ_KINDS = {"verify", "status", "retrieve", "read"}
REQUIRED_STATUS_FIELDS = {"oct", "ledger_head", "canons", "fragments", "patterns"}


@dataclass
class WorldPolicy:
    """S4 crossing policy. Defaults are the offline-safe ones: HTTP off,
    no allowlisted hosts, reads confined to the inbox roots."""
    inbox_roots: list[str] = field(default_factory=list)
    outbox_dir: str = ""
    http_enabled: bool = False
    http_allowlist: list[str] = field(default_factory=list)
    allow_http: bool = False
    # Plain http to loopback hosts only (a local model server for
    # ai_service catalog entries); never weakens https elsewhere.
    allow_http_loopback: bool = False
    max_bytes: int = 262144
    respect_robots: bool = True


def _under_roots(path: str, roots: list[str]) -> bool:
    real = os.path.realpath(path)
    for root in roots:
        root_real = os.path.realpath(root)
        try:
            if os.path.commonpath([real, root_real]) == root_real:
                return True
        except ValueError:
            continue
    return False


def sanitize_outbox_name(name: str) -> str | None:
    """Return a safe outbox filename, or None if the name is unsafe."""
    if not name or name != os.path.basename(name):
        return None
    if name.startswith(".") or "/" in name or "\\" in name or "\x00" in name:
        return None
    return name


class LatticeFailure(Exception):
    """The gate itself failed. Per asymmetry of failure: halt."""


class Gate:
    def decide(self, kind: str, effect: str, source: str,
               triggered_by: int | None, oct_state: OctState) -> tuple[bool, str]:
        try:
            if effect == "read" or kind in READ_KINDS:
                return True, "verification carve-out: reads always allowed"
            if triggered_by is None:
                return False, "capability is not initiative: no triggering input"
            if kind == "emit" and oct_state.collapsed:
                return False, "collapse unresolved: rebirth before new emissions"
            return True, "allowed"
        except Exception as exc:  # gate malfunction -> halt, never guess
            raise LatticeFailure(f"gate failure on {kind} from {source}: {exc!r}") from exc

    def check_response(self, status: dict) -> tuple[bool, list[str]]:
        """Minimum-complete-answer: required fields present."""
        missing = sorted(REQUIRED_STATUS_FIELDS - set(status.keys()))
        return (not missing), missing

    def decide_world(self, action: str, target: str,
                     triggered_by: int | None, policy: WorldPolicy,
                     user_named: bool = False) -> tuple[bool, str]:
        """S4 crossings: every world read/write/fetch passes here.

        - read_file: confined to inbox roots, unless the user named the
          path directly (user initiative is the authority; size and
          text-decode checks still apply at the crossing).
        - fetch_url: HTTP off by default; requires enable + allowlisted
          host + https (plain http only if explicitly allowed).
        - write_outbox: sanitized filename only; the outbox directory
          is fixed by policy, never chosen by the proposer.
        No shell execution exists in S4 — there is no action for it.
        """
        try:
            if triggered_by is None:
                return False, "capability is not initiative: no triggering input"
            if action == "read_file":
                if user_named:
                    return True, "user named the path directly"
                if _under_roots(target, policy.inbox_roots):
                    return True, "inside inbox roots"
                return False, "outside allowed roots"
            if action == "fetch_url":
                if not policy.http_enabled:
                    return False, "http world access is disabled (offline default)"
                parsed = urlparse(target)
                host = (parsed.hostname or "").lower()
                if parsed.scheme == "https":
                    pass
                elif parsed.scheme == "http" and policy.allow_http:
                    pass
                elif parsed.scheme == "http" \
                        and policy.allow_http_loopback \
                        and host in ("localhost", "127.0.0.1", "::1"):
                    pass
                else:
                    return False, f"scheme not allowed: {parsed.scheme or '(none)'}"
                allowed = {h.lower() for h in policy.http_allowlist}
                # Wildcard entries ("*.example.com") admit the
                # registrable domain and its subdomains — for
                # vetted sources that serve from CDN shard hosts
                # (redirects stay inside the same operator's
                # domain; other domains remain denied).
                def _host_allowed(candidate: str) -> bool:
                    if candidate in allowed:
                        return True
                    return any(
                        entry.startswith("*.") and (
                            candidate == entry[2:]
                            or candidate.endswith(entry[1:]))
                        for entry in allowed)
                if not _host_allowed(host):
                    return False, f"host not allowlisted: {host or '(none)'}"
                return True, "allowlisted host"
            if action == "write_outbox":
                if sanitize_outbox_name(target) is None:
                    return False, "unsafe outbox filename"
                if not policy.outbox_dir:
                    return False, "no outbox configured"
                return True, "outbox write"
            return False, f"unknown world action: {action}"
        except Exception as exc:  # gate malfunction -> halt, never guess
            raise LatticeFailure(f"gate failure on world {action}: {exc!r}") from exc
