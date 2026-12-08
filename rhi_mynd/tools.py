# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
"""Tools — gate-checked actions the host/user can invoke by name.

Framework: RHI Mynd Working Framework v0.3, section 6 (Wicker +
Lattice) and section 2 (S4 world interface, C12 checks). Tools are
capabilities, and capability is not initiative: every tool call
requires a triggering input (a ledger sequence number, or ``True``
meaning "the user is initiating this now", which ledgers a
``tool_request`` event to become that trigger). Untriggered calls
are denied by the Lattice gate and the denial is ledgered.

Built-in tools:

- ``read_file`` — S4 fetch semantics: a path the user names
  directly, gated by ``Gate.decide_world`` through the S4
  ``WorldInterface`` (size cap, UTF-8 text only). Non-user sources
  cannot claim ``user_named``; their reads stay confined to the
  inbox roots. Returns the text; ingests it (kind ``world:file``)
  only when ``ingest`` is true.
- ``write_outbox`` — S4 outbox: sanitized filename, fixed
  directory, never overwrites.
- ``http_get`` — S4 fetch: HTTP off by default, host allowlist,
  https unless plain http is explicitly allowed, redirects
  re-gated per hop (all enforced by S4). Returns the text;
  ingests (kind ``world:http``) only when ``ingest`` is true.
- ``run_python`` — runs a Python snippet the *user* supplied via
  CLI/API in a subprocess (``[sys.executable, "-I", <temp file>]``,
  no shell), in a temp sandbox directory, with a minimal
  secret-free environment, stdin closed, a timeout (default 10s),
  and stdout/stderr captured and truncated to 4000 chars each.
  Code from world/MCP/language content is refused: the ``source``
  parameter must be exactly ``"user"``.

PRE-TRIAL honesty about ``run_python``: it is a convenience
executor, **not a security sandbox**. The snippet runs with the
user's own privileges and can read files or open sockets if it
tries; the protections are the initiative gate, the user-source
requirement, the timeout, the stripped environment, and full
ledger attestation (``tool_run`` with the code hash, never the
code). Only run code you trust. There is still no shell execution
anywhere: the subprocess argv is a fixed list, never a shell
string, and no ingested/world content can reach it.

Skill files (``<home>/skills/*.json``) map a new tool name to a
built-in handler name, with optional description/input-schema
overrides. Skills can never load arbitrary code: unknown handler
names, built-in name shadowing, and specs carrying code/command
keys are rejected and ledgered as ``skill_rejected``.

Every call is attested: ``gate_decision`` (kind ``tool:<name>``)
plus ``tool_call`` {tool, args_hash, ok, source, triggered_by}.
Arguments are hashed, never stored raw. World crossings
additionally ledger their S4 events (``world_read`` /
``world_fetch`` / ``world_write``) through the WorldInterface.

Stdlib only. Offline-capable (http_get stays off unless the user
enables it in config, exactly as in S4).
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import signal
import subprocess
import sys
import tempfile
import time
from dataclasses import dataclass
from typing import Callable

from .lattice import LatticeFailure

MAX_CODE_CHARS = 65536
OUTPUT_LIMIT_CHARS = 4000
DEFAULT_TIMEOUT_S = 10.0
MAX_TIMEOUT_S = 30.0
_OUTPUT_READ_BYTES = 65536

_SKILL_NAME_RE = re.compile(r"^[a-z][a-z0-9_]{0,63}$")
_SKILL_SPEC_KEYS = {"handler", "description", "input_schema", "schema", "name"}


def args_hash(args) -> str:
    """SHA-256 over the canonical JSON of call arguments."""
    canonical = json.dumps(args, sort_keys=True, separators=(",", ":"),
                           default=str)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


# Ledger event kinds that can authorize a tool call when named
# by seq (RHI-AUD-002). A trigger seq must resolve to an
# existing entry of one of these kinds; anything else — a
# nonexistent seq, a fetch/claim/gate record, world-derived
# input — is not an authorizing trigger and denies.
#
# - ``input``: a person interacting (owner/host kinds only;
#   world/research/language/loop inputs are data, not people).
# - ``host_query``: the host asked the face a question.
# - ``tick``: the scheduler heartbeat (user-authorized shell).
# - ``reason_episode_start``: a reasoning episode the owner or
#   host started; its steps act under that episode's trigger.
# - Binding kinds (``tool_request``, ``mcp_request``,
#   ``mcp_serve_request``, ``world_request``): the entry names
#   the action it authorizes; replaying it against a different
#   tool or different arguments denies.
_PERSON_INPUT_KINDS = ("text", "user", "user-file", "file",
                       "sample", "host")
_BINDING_TRIGGER_KINDS = ("tool_request", "mcp_request",
                          "mcp_serve_request", "world_request")
_WORLD_ACTION_TO_TOOL = {
    "read_file": "read_file",
    "fetch_url": "http_get",
    "write_outbox": "write_outbox",
}


def _entry_at(ledger, seq: int) -> dict | None:
    for entry in ledger.entries():
        if entry.get("seq") == seq:
            return entry
    return None


def _trigger_authorizes(entry: dict, tool: str | None,
                        requested_args_hash: str | None) -> bool:
    """Does this ledger entry authorize the requested action?"""
    kind = entry.get("event")
    data = entry.get("data") or {}
    if kind == "input":
        input_kind = str(data.get("kind", ""))
        return (input_kind in _PERSON_INPUT_KINDS
                or input_kind.startswith("host:"))
    if kind in ("host_query", "tick", "reason_episode_start"):
        return True
    if kind in _BINDING_TRIGGER_KINDS:
        if kind == "world_request":
            entry_tool = _WORLD_ACTION_TO_TOOL.get(
                str(data.get("action", "")))
            if entry_tool is None or tool is None \
                    or entry_tool != tool:
                return False
            # Target binding where the request recorded one:
            # the args hash cannot be recomputed from a target
            # alone, so world requests bind by action+tool and
            # the S4 gate re-checks the target itself.
            return True
        entry_tool = data.get("tool")
        if tool is not None and entry_tool != tool:
            return False  # replay against a different tool
        entry_args_hash = data.get("args_hash")
        if entry_args_hash is not None:
            # A bound trigger authorizes only its recorded
            # arguments; an unbound request cannot spend it.
            return requested_args_hash is not None \
                and entry_args_hash == requested_args_hash
        return True
    return False


def resolve_triggered_by(ledger, triggered_by, event: str,
                         data: dict, tool: str | None = None,
                         requested_args_hash: str | None = None
                         ) -> int | None:
    """Normalize a ``triggered_by`` argument to a ledger seq or None.

    - ``True``: the caller is initiating now; ledger ``event`` with
      ``data`` and return its sequence number (the trigger record).
    - ``int`` >= 0: must resolve to an existing ledger entry of
      an authorizing kind (person input, host query, scheduler
      tick, reasoning episode, or a binding request naming this
      tool+arguments). Nonexistent or wrong-kind seqs deny
      (RHI-AUD-002) — the caller no longer attests; the ledger
      decides.
    - anything else (``None``, ``False``, negative, wrong type):
      no trigger — the gate must deny.

    ``tool`` / ``requested_args_hash`` name the action being
    authorized for binding checks; when omitted they fall back
    to ``data``'s ``tool`` / ``args_hash`` (the MCP client call
    site records the tool there).
    """
    if triggered_by is True:
        entry = ledger.append(event, data)
        return int(entry["seq"])
    if isinstance(triggered_by, int) and not isinstance(triggered_by, bool):
        if triggered_by < 0:
            return None
        entry = _entry_at(ledger, triggered_by)
        if entry is None:
            return None
        if tool is None:
            tool = data.get("tool") if isinstance(data, dict) else None
        if requested_args_hash is None and isinstance(data, dict):
            requested_args_hash = data.get("args_hash")
        if not _trigger_authorizes(entry, tool, requested_args_hash):
            return None
        return triggered_by
    return None


@dataclass
class Tool:
    """One callable tool: metadata plus its handler.

    ``handler(session, args, triggered_by=None, source="user")``
    returns a dict with at least ``{"ok": bool}``; the registry
    always passes the gate context, and handlers re-check it so
    direct two-argument calls stay gated (world handlers deny
    without a trigger via S4; run_python denies explicitly).
    Handlers validate their own arguments and report bad input
    as ``ok: False`` rather than raising.
    """

    name: str
    description: str
    input_schema: dict
    handler: Callable
    effect: str = "write"  # "read" | "write" (Lattice effect)
    origin: str = "builtin"  # "builtin" | "skill:<file>"
    requires_user_source: bool = False

    def describe(self) -> dict:
        return {
            "name": self.name,
            "description": self.description,
            "input_schema": self.input_schema,
            "effect": self.effect,
            "origin": self.origin,
            "requires_user_source": self.requires_user_source,
        }


# -- shared helpers -----------------------------------------------------------


def _ingest_text(session, text: str, kind: str) -> int:
    """Ingest fetched text paragraph-by-paragraph (S4 semantics)."""
    paragraphs = [p.strip() for p in text.split("\n\n") if p.strip()]
    for para in paragraphs:
        session.ingest(para, source=kind)
    return len(paragraphs)


def _bad_args(reason: str) -> dict:
    return {"ok": False, "reason": reason}


# -- built-in handlers ----------------------------------------------------------


def _read_file(session, args: dict, triggered_by: int | None = None,
               source: str = "user") -> dict:
    path = args.get("path")
    if not isinstance(path, str) or not path:
        return _bad_args("read_file requires a non-empty string 'path'")
    # Only a user-sourced call may claim the user named the path;
    # other sources stay confined to the inbox roots by the gate.
    user_named = bool(args.get("user_named", True)) and source == "user"
    world = session.store.open_world(session.mind)
    result = world.read_file(path, triggered_by, user_named=user_named)
    if not result.ok or result.text is None:
        return {"ok": False, "reason": result.reason, "source": path}
    out = {
        "ok": True,
        "reason": result.reason,
        "text": result.text,
        "sha256": result.sha256,
        "nbytes": result.nbytes,
        "source": result.source,
        "ingested": 0,
    }
    if args.get("ingest"):
        out["ingested"] = _ingest_text(session, result.text, "world:file")
    return out


def _write_outbox(session, args: dict, triggered_by: int | None = None,
                  source: str = "user") -> dict:
    name = args.get("name")
    text = args.get("text")
    if not isinstance(name, str) or not name:
        return _bad_args("write_outbox requires a non-empty string 'name'")
    if not isinstance(text, str):
        return _bad_args("write_outbox requires a string 'text'")
    world = session.store.open_world(session.mind)
    result = world.write_outbox(name, text, triggered_by)
    return {
        "ok": result.ok,
        "reason": result.reason,
        "source": result.source,
        "sha256": result.sha256,
        "nbytes": result.nbytes,
    }


def _http_get(session, args: dict, triggered_by: int | None = None,
              source: str = "user") -> dict:
    url = args.get("url")
    if not isinstance(url, str) or not url:
        return _bad_args("http_get requires a non-empty string 'url'")
    world = session.store.open_world(session.mind)
    result = world.fetch_url(url, triggered_by)
    if not result.ok or result.text is None:
        return {"ok": False, "reason": result.reason, "source": url}
    out = {
        "ok": True,
        "reason": result.reason,
        "text": result.text,
        "sha256": result.sha256,
        "nbytes": result.nbytes,
        "source": result.source,
        "ingested": 0,
    }
    if args.get("ingest"):
        out["ingested"] = _ingest_text(session, result.text, "world:http")
    return out


def _minimal_env(sandbox: str) -> dict:
    """Environment for run_python: no secrets, no inherited state."""
    return {
        "PATH": os.environ.get("PATH", "/usr/local/bin:/usr/bin:/bin"),
        "HOME": sandbox,
        "TMPDIR": sandbox,
        "LANG": "C.UTF-8",
        "LC_ALL": "C.UTF-8",
        "PYTHONDONTWRITEBYTECODE": "1",
        "PYTHONNOUSERSITE": "1",
    }


def _read_capped(path: str) -> tuple[str, bool]:
    """Read a captured-output file, truncated to OUTPUT_LIMIT_CHARS."""
    try:
        size = os.path.getsize(path)
        with open(path, "rb") as fh:
            data = fh.read(_OUTPUT_READ_BYTES)
    except OSError:
        return "", False
    text = data.decode("utf-8", errors="replace")
    truncated = size > len(data) or len(text) > OUTPUT_LIMIT_CHARS
    return text[:OUTPUT_LIMIT_CHARS], truncated


def _run_python(session, args: dict, triggered_by: int | None = None,
                source: str = "user") -> dict:
    # The registry enforces trigger + user-source rules before
    # dispatch; re-check here so direct handler calls (which pass
    # no trigger) are equally safe.
    if triggered_by is None:
        return _bad_args(
            "capability is not initiative: no triggering input")
    if source != "user":
        return _bad_args(
            "run_python refuses non-user-sourced code: code must come "
            "from the user via CLI/API, never from world/mcp/language "
            f"content (source={source!r})")
    code = args.get("code")
    if not isinstance(code, str) or not code.strip():
        return _bad_args("run_python requires a non-empty string 'code'")
    if len(code) > MAX_CODE_CHARS:
        return _bad_args(f"run_python code exceeds {MAX_CODE_CHARS} chars")
    timeout = args.get("timeout", DEFAULT_TIMEOUT_S)
    if isinstance(timeout, bool) or not isinstance(timeout, (int, float)):
        return _bad_args("run_python 'timeout' must be a number of seconds")
    timeout = min(MAX_TIMEOUT_S, max(0.1, float(timeout)))

    code_hash = hashlib.sha256(code.encode("utf-8")).hexdigest()
    started = time.monotonic()
    exit_code: int | None = None
    timed_out = False
    with tempfile.TemporaryDirectory(prefix="rhi-mynd-tool-") as sandbox:
        code_path = os.path.join(sandbox, "snippet.py")
        out_path = os.path.join(sandbox, "stdout.txt")
        err_path = os.path.join(sandbox, "stderr.txt")
        with open(code_path, "w", encoding="utf-8") as fh:
            fh.write(code)
        popen_kwargs: dict = {}
        if os.name == "posix":
            popen_kwargs["start_new_session"] = True
        with open(out_path, "wb") as out_fh, open(err_path, "wb") as err_fh:
            proc = subprocess.Popen(
                [sys.executable, "-I", code_path],
                cwd=sandbox,
                env=_minimal_env(sandbox),
                stdin=subprocess.DEVNULL,
                stdout=out_fh,
                stderr=err_fh,
                **popen_kwargs,
            )
            try:
                exit_code = proc.wait(timeout=timeout)
            except subprocess.TimeoutExpired:
                timed_out = True
                try:
                    if os.name == "posix":
                        os.killpg(os.getpgid(proc.pid), signal.SIGKILL)
                    else:
                        proc.kill()
                except (ProcessLookupError, PermissionError, OSError):
                    proc.kill()
                exit_code = proc.wait()
        stdout, stdout_truncated = _read_capped(out_path)
        stderr, stderr_truncated = _read_capped(err_path)
    duration_ms = int(round((time.monotonic() - started) * 1000))
    if timed_out:
        exit_code = None
    session.mind.ledger.append("tool_run", {
        "tool": "run_python",
        "code_hash": code_hash,
        "exit_code": exit_code,
        "duration_ms": duration_ms,
        "timed_out": timed_out,
        "triggered_by": triggered_by,
    })
    ok = (not timed_out) and exit_code == 0
    if timed_out:
        reason = f"timeout after {timeout:g}s (process killed)"
    elif exit_code == 0:
        reason = "ok"
    else:
        reason = f"exit code {exit_code}"
    return {
        "ok": ok,
        "reason": reason,
        "stdout": stdout,
        "stderr": stderr,
        "stdout_truncated": stdout_truncated,
        "stderr_truncated": stderr_truncated,
        "exit_code": exit_code,
        "timed_out": timed_out,
        "duration_ms": duration_ms,
        "code_hash": code_hash,
    }


BUILTIN_TOOLS: dict[str, Tool] = {
    "read_file": Tool(
        name="read_file",
        description=(
            "Read a UTF-8 text file through the S4 gate. With "
            "user_named=true (user source only) the user-named path "
            "is read directly; otherwise reads are confined to the "
            "inbox roots. Size-capped; binary refused. Returns the "
            "text; set ingest=true to also ingest it as world:file."
        ),
        input_schema={
            "type": "object",
            "properties": {
                "path": {"type": "string", "description": "File path to read"},
                "user_named": {
                    "type": "boolean",
                    "description": "User named this path directly (default true for user source)",
                },
                "ingest": {
                    "type": "boolean",
                    "description": "Also ingest the text as world:file (default false)",
                },
            },
            "required": ["path"],
            "additionalProperties": False,
        },
        handler=_read_file,
        effect="read",
    ),
    "write_outbox": Tool(
        name="write_outbox",
        description=(
            "Write text to the S4 outbox under a sanitized filename. "
            "The outbox directory is fixed by policy and existing "
            "files are never overwritten (a _2/_3 suffix is added)."
        ),
        input_schema={
            "type": "object",
            "properties": {
                "name": {"type": "string", "description": "Outbox filename (no path separators)"},
                "text": {"type": "string", "description": "Text to write"},
            },
            "required": ["name", "text"],
            "additionalProperties": False,
        },
        handler=_write_outbox,
        effect="write",
    ),
    "http_get": Tool(
        name="http_get",
        description=(
            "Fetch a URL through the S4 gate: HTTP is off by default "
            "and requires config enable + a host allowlist + https "
            "(plain http only if explicitly allowed). Redirects are "
            "re-gated per hop. Returns the text; set ingest=true to "
            "also ingest it as world:http."
        ),
        input_schema={
            "type": "object",
            "properties": {
                "url": {"type": "string", "description": "URL to fetch"},
                "ingest": {
                    "type": "boolean",
                    "description": "Also ingest the text as world:http (default false)",
                },
            },
            "required": ["url"],
            "additionalProperties": False,
        },
        handler=_http_get,
        effect="read",
    ),
    "run_python": Tool(
        name="run_python",
        description=(
            "Run a Python snippet supplied by the user (CLI/API only; "
            "world/mcp/language-sourced code is refused) in a "
            "subprocess with a temp sandbox dir, minimal secret-free "
            "environment, closed stdin, and a timeout (default 10s). "
            "stdout/stderr are captured and truncated to 4000 chars. "
            "Not a security sandbox: the snippet runs with your "
            "privileges — only run code you trust."
        ),
        input_schema={
            "type": "object",
            "properties": {
                "code": {"type": "string", "description": "Python source to execute"},
                "timeout": {
                    "type": "number",
                    "description": "Timeout in seconds (default 10, max 30)",
                },
            },
            "required": ["code"],
            "additionalProperties": False,
        },
        handler=_run_python,
        effect="write",
        requires_user_source=True,
    ),
}


# -- registry -------------------------------------------------------------------


class ToolRegistry:
    """Built-in tools plus skill-file aliases, all gate-checked.

    ``home`` locates ``<home>/skills/*.json``. The registry holds
    no ledger of its own: calls ledger through the session's mind,
    and ``load_skills`` ledgers rejections through the ledger it
    is given (rejections are also kept in ``self.rejections``).
    """

    def __init__(self, home: str | None = None):
        self.home = home
        self.tools: dict[str, Tool] = dict(BUILTIN_TOOLS)
        self.rejections: list[dict] = []

    # -- listing ---------------------------------------------------------------

    def list_tools(self) -> list[dict]:
        builtins = [BUILTIN_TOOLS[name].describe()
                    for name in BUILTIN_TOOLS if name in self.tools]
        skills = [self.tools[name].describe() for name in sorted(self.tools)
                  if name not in BUILTIN_TOOLS]
        return builtins + skills

    def get(self, name: str) -> Tool | None:
        return self.tools.get(name)

    # -- skill files -------------------------------------------------------------

    @property
    def skills_dir(self) -> str | None:
        return os.path.join(self.home, "skills") if self.home else None

    def load_skills(self, ledger=None) -> dict:
        """(Re)load skill aliases from <home>/skills/*.json.

        Each file maps tool names to built-in handler names, e.g.
        ``{"cat": {"handler": "read_file", "description": "..."}}``
        or ``{"cat": "read_file"}``; a single-tool file
        ``{"name": "cat", "handler": "read_file"}`` also works.
        Anything else — unknown handler, built-in shadowing, code
        or command keys, bad JSON — is rejected and ledgered as
        ``skill_rejected``. Returns {loaded, rejected}.
        """
        self.tools = dict(BUILTIN_TOOLS)
        self.rejections = []
        loaded: list[str] = []
        skills_dir = self.skills_dir
        if not skills_dir or not os.path.isdir(skills_dir):
            return {"loaded": loaded, "rejected": []}
        for filename in sorted(os.listdir(skills_dir)):
            if not filename.endswith(".json"):
                continue
            path = os.path.join(skills_dir, filename)
            if not os.path.isfile(path):
                continue
            entries = self._read_skill_file(path, filename, ledger)
            for name, spec in entries:
                rejection = self._register_skill(name, spec, filename)
                if rejection is not None:
                    self._reject(ledger, filename, name, rejection)
                else:
                    loaded.append(name)
        if ledger is not None and loaded:
            ledger.append("skills_loaded", {
                "skills": sorted(loaded), "count": len(loaded),
            })
        return {"loaded": sorted(loaded),
                "rejected": [dict(r) for r in self.rejections]}

    def _reject(self, ledger, filename: str, name, reason: str) -> None:
        record = {"file": filename, "name": name, "reason": reason}
        self.rejections.append(record)
        if ledger is not None:
            ledger.append("skill_rejected", dict(record))

    def _read_skill_file(self, path: str, filename: str,
                         ledger) -> list[tuple[str, dict]]:
        try:
            with open(path, "r", encoding="utf-8") as fh:
                data = json.load(fh)
        except (OSError, json.JSONDecodeError) as exc:
            self._reject(ledger, filename, None, f"unreadable skill file: {exc}")
            return []
        if not isinstance(data, dict):
            self._reject(ledger, filename, None,
                         "skill file must be a JSON object mapping names to handlers")
            return []
        if "handler" in data and "name" in data:
            return [(data.get("name"), data)]
        entries: list[tuple[str, dict]] = []
        for name, spec in data.items():
            if isinstance(spec, str):
                entries.append((name, {"handler": spec}))
            elif isinstance(spec, dict):
                entries.append((name, spec))
            else:
                self._reject(ledger, filename, name,
                             "skill spec must be a handler name or an object")
        return entries

    def _register_skill(self, name, spec: dict, filename: str) -> str | None:
        """Register one skill alias. Returns a rejection reason or None."""
        if not isinstance(name, str) or not _SKILL_NAME_RE.match(name):
            return f"invalid skill name: {name!r} (want ^[a-z][a-z0-9_]*$)"
        extra = sorted(set(spec.keys()) - _SKILL_SPEC_KEYS)
        if extra:
            return ("skills may only map to built-in handlers; "
                    f"refused keys: {', '.join(extra)}")
        handler_name = spec.get("handler")
        if handler_name not in BUILTIN_TOOLS:
            return f"unknown handler: {handler_name!r} (built-ins only; no arbitrary code loading)"
        if name in BUILTIN_TOOLS:
            return f"skill name shadows built-in tool: {name}"
        if name in self.tools:
            return f"duplicate skill name: {name}"
        builtin = BUILTIN_TOOLS[handler_name]
        description = spec.get("description", builtin.description)
        if not isinstance(description, str) or not description:
            return "skill description override must be a non-empty string"
        schema = spec.get("input_schema", spec.get("schema", builtin.input_schema))
        if not isinstance(schema, dict):
            return "skill input_schema override must be an object"
        self.tools[name] = Tool(
            name=name,
            description=description,
            input_schema=schema,
            handler=builtin.handler,
            effect=builtin.effect,
            origin=f"skill:{filename}",
            requires_user_source=builtin.requires_user_source,
        )
        return None

    # -- calling -------------------------------------------------------------------

    def call(self, session, name: str, args: dict | None = None,
             triggered_by=None, source: str = "user") -> dict:
        """Gate-check and run one tool. Denials are ledgered.

        ``triggered_by`` follows :func:`resolve_triggered_by`:
        ``True`` ledgers a ``tool_request`` as the trigger, an int
        names an existing ledger seq, anything else is denied —
        capability is not initiative, for read-effect tools too
        (tools are actions; passive reads live on the session API).
        """
        ledger = session.mind.ledger
        args = {} if args is None else args
        if not isinstance(args, dict):
            ledger.append("tool_call", {
                "tool": name, "args_hash": args_hash(args), "ok": False,
                "reason": "tool args must be an object", "source": source,
                "triggered_by": None,
            })
            return {"ok": False, "reason": "tool args must be an object",
                    "tool": name}
        tool = self.tools.get(name)
        if tool is None:
            reason = f"unknown tool: {name}"
            ledger.append("tool_call", {
                "tool": name, "args_hash": args_hash(args), "ok": False,
                "reason": reason, "source": source, "triggered_by": None,
            })
            return {"ok": False, "reason": reason, "tool": name}

        seq = resolve_triggered_by(ledger, triggered_by, "tool_request", {
            "tool": name, "args_hash": args_hash(args),
            "source": source, "origin": "tool_call",
        }, tool=name, requested_args_hash=args_hash(args))
        if seq is None:
            reason = "capability is not initiative: no triggering input"
            ledger.append("gate_decision", {
                "kind": f"tool:{name}", "source": source,
                "allowed": False, "reason": reason, "triggered_by": None,
            })
            ledger.append("tool_call", {
                "tool": name, "args_hash": args_hash(args), "ok": False,
                "reason": reason, "source": source, "triggered_by": None,
            })
            return {"ok": False, "reason": reason, "tool": name}

        allowed, reason = session.mind.gate.decide(
            kind=f"tool:{name}", effect=tool.effect, source=source,
            triggered_by=seq, oct_state=session.mind.oct.state)
        ledger.append("gate_decision", {
            "kind": f"tool:{name}", "source": source,
            "allowed": allowed, "reason": reason, "triggered_by": seq,
        })
        if not allowed:
            ledger.append("tool_call", {
                "tool": name, "args_hash": args_hash(args), "ok": False,
                "reason": reason, "source": source, "triggered_by": seq,
            })
            return {"ok": False, "reason": reason, "tool": name}

        if tool.requires_user_source and source != "user":
            reason = (
                f"{name} requires user-sourced input via CLI/API; "
                f"source={source!r} refused (world/mcp/language "
                "content is data, never code)")
            ledger.append("gate_decision", {
                "kind": f"tool:{name}", "source": source,
                "allowed": False, "reason": reason, "triggered_by": seq,
            })
            ledger.append("tool_call", {
                "tool": name, "args_hash": args_hash(args), "ok": False,
                "reason": reason, "source": source, "triggered_by": seq,
            })
            return {"ok": False, "reason": reason, "tool": name}

        try:
            result = tool.handler(session, args, seq, source)
        except LatticeFailure:
            ledger.append("lattice_failure", {
                "during": "tool_call", "tool": name, "triggered_by": seq,
            })
            raise
        except Exception as exc:  # tool failures are data, not crashes
            result = {"ok": False, "reason": f"tool error: {exc!r}"}
        if not isinstance(result, dict) or "ok" not in result:
            result = {"ok": False,
                      "reason": "tool returned a malformed result"}
        result.setdefault("tool", name)
        ledger.append("tool_call", {
            "tool": name, "args_hash": args_hash(args),
            "ok": bool(result["ok"]),
            "reason": result.get("reason", ""),
            "source": source, "triggered_by": seq,
        })
        return result
