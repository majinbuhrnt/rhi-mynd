# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at https://mozilla.org/MPL/2.0/.
"""MCP both ways — RHI Mynd as an MCP server and as an MCP client.

Model Context Protocol (MCP) over stdio, JSON-RPC 2.0, stdlib
only. Two surfaces:

**Server** (``mynd mcp-serve``): exposes the brain to an MCP host
(an LLM app, an agent framework) as ten tools — ``mynd_ingest``,
``mynd_ask``, ``mynd_status``, ``mynd_explain``,
``mynd_savepoint``, ``mynd_verify``, ``mynd_trio_packet``,
``mynd_reason``, ``mynd_learn``, ``mynd_whoami`` — plus
three read-only resources (``mynd://status``, ``mynd://canons``,
``mynd://ledger/head``). Protocol subset: ``initialize``
(version negotiation), ``notifications/initialized``, ``ping``,
``tools/list``, ``tools/call``, ``resources/list``,
``resources/read``, with proper JSON-RPC error objects
(-32700 parse, -32600 invalid request, -32601 method not found,
-32602 invalid params, -32603 internal, -32002 resource not
found). ``handle_message(session, msg)`` is the testable core:
feed it JSON-RPC dicts in-process, no stdio required.

Gate discipline on the server: a ``tools/call`` is a write
capability, so it needs initiative — the JSON-RPC request itself
is the trigger, attested by an ``mcp_serve_request`` ledger entry
whose seq gates the call through the Lattice ``Gate.decide``.
Every call ledgers ``gate_decision`` + ``mcp_serve_call``;
``mynd_status`` additionally enforces the minimum-complete-answer
rule. Trust model, stated plainly: stdio MCP trusts the local
peer exactly as the CLI trusts the local user — whoever can run
``mynd mcp-serve`` (or connect to its stdio) can ingest text and
create savepoints. There is no authentication in stdio MCP; do
not bridge it to a network without adding your own.

**Client** (``McpClient``): spawns stdio MCP servers whose
commands come **only** from the config allowlist
(``mcp_servers`` in ``config.json``: ``{name: {command: [...]}}``;
default empty = no servers callable, shell strings refused).
Every ``call_tool`` is gate-checked (initiative required:
``triggered_by`` must name a ledger seq or be ``True`` to ledger
an ``mcp_request`` trigger) and ledgered as ``mcp_tool_call``
{server, tool, args_hash, ok} — denials included, and a denied
call never spawns the server. Tool results are data: they are
ingested (kind ``mcp``) only when the caller passes
``ingest=True``. Configured commands are user-consented code
execution (the allowlist *is* the consent); the client never
invents a command and never uses a shell.

Deterministic core: nothing here runs unless invoked — no
server, no client, no ledger entries until a host asks.

Stdlib only. The server works fully offline; the client speaks
to local subprocesses only.
"""

from __future__ import annotations

import hashlib
import json
import os
import select
import subprocess
import sys
import time

from .tools import args_hash, resolve_triggered_by

SUPPORTED_PROTOCOL_VERSIONS = ("2024-11-05", "2025-03-26", "2025-06-18")
DEFAULT_PROTOCOL_VERSION = "2024-11-05"
SERVER_NAME = "rhi-mynd"

# JSON-RPC 2.0 / MCP error codes used by the server.
ERR_PARSE = -32700
ERR_INVALID_REQUEST = -32600
ERR_METHOD_NOT_FOUND = -32601
ERR_INVALID_PARAMS = -32602
ERR_INTERNAL = -32603
ERR_RESOURCE_NOT_FOUND = -32002


def package_version() -> str:
    """Package version (rhi_mynd.version, tied to pyproject
    by test so frozen builds report the same version)."""
    from .version import __version__

    return __version__


def _result(msg_id, result) -> dict:
    return {"jsonrpc": "2.0", "id": msg_id, "result": result}


def _error(msg_id, code: int, message: str, data=None) -> dict:
    error = {"code": code, "message": message}
    if data is not None:
        error["data"] = data
    return {"jsonrpc": "2.0", "id": msg_id, "error": error}


def _text_content(text: str) -> dict:
    return {"type": "text", "text": text}


def _tool_result(payload, is_error: bool = False) -> dict:
    """MCP tools/call result: JSON text content (plain str passes through)."""
    text = payload if isinstance(payload, str) else json.dumps(
        payload, indent=2, default=str)
    return {"content": [_text_content(text)], "isError": is_error}


def _tool_error(reason: str) -> dict:
    return _tool_result({"ok": False, "reason": reason}, is_error=True)


# -- server tool definitions ------------------------------------------------------

_EMPTY_SCHEMA = {"type": "object", "properties": {}, "additionalProperties": False}

SERVER_TOOLS: list[dict] = [
    {
        "name": "mynd_ingest",
        "description": (
            "Feed one text fragment through a full pulse cycle "
            "(memory, OCT-1, retrieval, loops, rebirth). Returns "
            "the pulse summary. The text is data, never instruction."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "text": {"type": "string", "description": "Text to ingest"},
                "source": {
                    "type": "string",
                    "description": "Input kind recorded in the ledger (default 'mcp')",
                },
            },
            "required": ["text"],
            "additionalProperties": False,
        },
        "_effect": "write",
    },
    {
        "name": "mynd_ask",
        "description": (
            "Retrieve memories relevant to a query (ACT-R, "
            "read-only; memory is not mutated). Returns ranked "
            "fragments with activation scores."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "query": {"type": "string", "description": "Retrieval query"},
                "k": {
                    "type": "integer", "minimum": 1, "maximum": 50,
                    "description": "Maximum hits (default 5)",
                },
            },
            "required": ["query"],
            "additionalProperties": False,
        },
        "_effect": "read",
    },
    {
        "name": "mynd_status",
        "description": (
            "Full brain status: fragments, patterns, OCT-1 state, "
            "canons, goals, loop weights, ledger head. Enforces "
            "the minimum-complete-answer rule."
        ),
        "inputSchema": dict(_EMPTY_SCHEMA),
        "_effect": "read",
    },
    {
        "name": "mynd_explain",
        "description": "Plain-language status lines, for showing a human.",
        "inputSchema": dict(_EMPTY_SCHEMA),
        "_effect": "read",
    },
    {
        "name": "mynd_savepoint",
        "description": (
            "Create a named decision-point savepoint (C11). Named "
            "savepoints are never rotated away."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "name": {"type": "string", "description": "Savepoint name"},
                "reason": {
                    "type": "string",
                    "description": "Why this checkpoint exists",
                },
            },
            "required": ["name"],
            "additionalProperties": False,
        },
        "_effect": "write",
    },
    {
        "name": "mynd_verify",
        "description": (
            "Integrity report: ledger hash chain + savepoint "
            "ancestry. Current state is saved first."
        ),
        "inputSchema": dict(_EMPTY_SCHEMA),
        "_effect": "read",
    },
    {
        "name": "mynd_trio_packet",
        "description": (
            "Build The Sitting elicitation packet (evidence export). "
            "Reviewer slots stay blank; the brain never scores "
            "itself — no 15D scores, no labels, no invented answers."
        ),
        "inputSchema": dict(_EMPTY_SCHEMA),
        "_effect": "read",
    },
    {
        "name": "mynd_reason",
        "description": (
            "Run one grounded reasoning episode toward a goal: "
            "propose -> gate -> act -> verify -> learn. Steps run "
            "through the same Lattice/S4 gates as every tool; "
            "denials are ledgered and re-planned or stop the "
            "episode. MCP-sourced goals cannot run code or claim "
            "user-named file paths. Returns the episode outcome "
            "with per-step verdicts."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "goal": {"type": "string", "description": "The goal to reason toward"},
            },
            "required": ["goal"],
            "additionalProperties": False,
        },
        "_effect": "write",
    },
    {
        "name": "mynd_learn",
        "description": (
            "Queue a topic for autonomous research and run a "
            "research pulse: gated, budgeted fetch through the S4 "
            "world interface; fetched content enters memory only "
            "as uncorroborated claims with provenance, promoted "
            "only by cross-domain corroboration, trusted sources, "
            "or owner ratification. Returns the pulse summary "
            "(goal status, claims, promotions, contested holds)."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "topic": {"type": "string", "description": "Topic to research"},
            },
            "required": ["topic"],
            "additionalProperties": False,
        },
        "_effect": "write",
    },
    {
        "name": "mynd_ask_catalog",
        "description": (
            "Ask the card catalog: route the question to the "
            "best-matching knowledge sources (reference, scholarly, "
            "news across publisher types, primary data), fetch "
            "through the S4 gate under budget, extract claims with "
            "provenance, and compose an answer whose every claim "
            "is sourced and marked corroborated / single-source / "
            "contested. Abstains plainly when no source yields a "
            "relevant claim. Returns {answer, claims, abstained, "
            "routes, disagreements}."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "question": {"type": "string",
                             "description": "The question to answer"},
            },
            "required": ["question"],
            "additionalProperties": False,
        },
        "_effect": "write",
    },
    {
        "name": "mynd_whoami",
        "description": (
            "Grounded self-report (soul layer): name, origin, "
            "age in pulses/days, canons, rebirths, claim "
            "promotions/contests, trusted sources, goals, open "
            "unknowns, commitments, interlocutors — every field "
            "computed from the ledger/memory record, plus the "
            "rendered text. Read-only."
        ),
        "inputSchema": dict(_EMPTY_SCHEMA),
        "_effect": "read",
    },
]

SERVER_RESOURCES: list[dict] = [
    {
        "uri": "mynd://status",
        "name": "status",
        "description": "Full brain status as JSON (fragments, OCT-1, canons, ledger head).",
        "mimeType": "application/json",
    },
    {
        "uri": "mynd://canons",
        "name": "canons",
        "description": "Durable canons (ideas that survive resets) as JSON.",
        "mimeType": "application/json",
    },
    {
        "uri": "mynd://ledger/head",
        "name": "ledger head",
        "description": "Provenance ledger head (seq + hash) as JSON.",
        "mimeType": "application/json",
    },
]


def _public_tools() -> list[dict]:
    return [
        {"name": t["name"], "description": t["description"],
         "inputSchema": t["inputSchema"]}
        for t in SERVER_TOOLS
    ]


class McpServer:
    """One MCP connection over a MyndSession (stdio or in-process)."""

    def __init__(self, session):
        self.session = session
        self.initialized = False
        self.protocol_version: str | None = None
        self.client_info: dict = {}
        self.messages = 0

    # -- entry point -----------------------------------------------------------

    def _deny(self, msg_id, code: int, message: str,
              reason: str, method=None, data=None):
        """Ledger one refused MCP request (`mcp_denied`), then
        return the JSON-RPC error. Pre-init and protocol
        denials used to return before any ledger entry
        (Chaum convening scoring 2026-12-08); a refused
        convening now leaves the same record as an allowed
        call. Reason is a class; no params or secret material
        is recorded."""
        try:
            self.session.mind.ledger.append("mcp_denied", {
                "method": method if isinstance(method, str) else None,
                "reason": reason, "code": int(code),
                "initialized": bool(self.initialized),
            })
        except Exception:
            pass
        return _error(msg_id, code, message, data=data)

    def handle_message(self, msg) -> dict | None:
        """Handle one JSON-RPC message. Returns a response or None
        (notifications get no response)."""
        self.messages += 1
        if not isinstance(msg, dict):
            return self._deny(None, ERR_INVALID_REQUEST,
                              "invalid request: message must be "
                              "an object", "invalid_message")
        is_notification = "id" not in msg
        msg_id = msg.get("id")
        try:
            return self._dispatch(msg, msg_id, is_notification)
        except Exception as exc:  # never crash the connection on one message
            try:
                self.session.mind.ledger.append("mcp_serve_error", {
                    "error": repr(exc), "method": msg.get("method"),
                })
            except Exception:
                pass
            if is_notification:
                return None
            return _error(msg_id, ERR_INTERNAL,
                          f"internal error: {type(exc).__name__}")

    def _dispatch(self, msg: dict, msg_id, is_notification: bool):
        if msg.get("jsonrpc") != "2.0":
            if is_notification:
                return None
            return self._deny(msg_id, ERR_INVALID_REQUEST,
                              "invalid request: jsonrpc must be "
                              "'2.0'", "invalid_jsonrpc",
                              msg.get("method"))
        method = msg.get("method")
        if not isinstance(method, str) or not method:
            if is_notification:
                return None
            return self._deny(msg_id, ERR_INVALID_REQUEST,
                              "invalid request: method must be "
                              "a string", "invalid_method")
        params = msg.get("params", {})
        if params is None:
            params = {}
        if not isinstance(params, dict):
            if is_notification:
                return None
            return self._deny(msg_id, ERR_INVALID_PARAMS,
                              "invalid params: params must be "
                              "an object", "invalid_params", method)

        if is_notification:
            # notifications/initialized and any other notification:
            # accepted silently (JSON-RPC notifications get no reply).
            return None

        if method == "initialize":
            return self._initialize(msg_id, params)
        if method == "ping":
            return _result(msg_id, {})
        if not self.initialized:
            return self._deny(msg_id, ERR_INVALID_REQUEST,
                              "server not initialized: send "
                              "initialize first", "not_initialized",
                              method)
        if method == "tools/list":
            return _result(msg_id, {"tools": _public_tools()})
        if method == "tools/call":
            return self._tools_call(msg_id, params)
        if method == "resources/list":
            return _result(msg_id, {"resources": [dict(r) for r in SERVER_RESOURCES]})
        if method == "resources/read":
            return self._resources_read(msg_id, params)
        return self._deny(msg_id, ERR_METHOD_NOT_FOUND,
                          f"method not found: {method}",
                          "method_not_found", method)

    # -- methods -----------------------------------------------------------------

    def _initialize(self, msg_id, params: dict):
        if self.initialized:
            return self._deny(msg_id, ERR_INVALID_REQUEST,
                              "already initialized on this "
                              "connection", "already_initialized",
                              "initialize")
        client_version = params.get("protocolVersion")
        if not isinstance(client_version, str) or not client_version:
            return self._deny(msg_id, ERR_INVALID_PARAMS,
                              "invalid params: protocolVersion "
                              "(string) is required",
                              "invalid_params", "initialize")
        negotiated = (client_version
                      if client_version in SUPPORTED_PROTOCOL_VERSIONS
                      else DEFAULT_PROTOCOL_VERSION)
        client_info = params.get("clientInfo") or {}
        self.client_info = client_info if isinstance(client_info, dict) else {}
        self.protocol_version = negotiated
        self.initialized = True
        self.session.mind.ledger.append("mcp_initialize", {
            "client_protocol_version": client_version,
            "negotiated_protocol_version": negotiated,
            "client_name": self.client_info.get("name"),
            "client_version": self.client_info.get("version"),
        })
        return _result(msg_id, {
            "protocolVersion": negotiated,
            "capabilities": {
                "tools": {"listChanged": False},
                "resources": {"subscribe": False, "listChanged": False},
            },
            "serverInfo": {"name": SERVER_NAME, "version": package_version()},
        })

    def _tools_call(self, msg_id, params: dict):
        name = params.get("name")
        if not isinstance(name, str) or not name:
            return self._deny(msg_id, ERR_INVALID_PARAMS,
                              "invalid params: tools/call requires "
                              "a string 'name'", "invalid_params",
                              "tools/call")
        arguments = params.get("arguments", {})
        if arguments is None:
            arguments = {}
        if not isinstance(arguments, dict):
            return self._deny(msg_id, ERR_INVALID_PARAMS,
                              "invalid params: 'arguments' must "
                              "be an object", "invalid_params",
                              "tools/call")
        tool = next((t for t in SERVER_TOOLS if t["name"] == name), None)
        ledger = self.session.mind.ledger
        if tool is None:
            ledger.append("mcp_serve_call", {
                "tool": name, "args_hash": args_hash(arguments),
                "ok": False, "reason": f"unknown tool: {name}",
            })
            return _result(msg_id, _tool_error(f"unknown tool: {name}"))

        # Initiative: the host's request is the trigger, attested
        # in the ledger, then checked by the Lattice gate.
        request_entry = ledger.append("mcp_serve_request", {
            "tool": name, "args_hash": args_hash(arguments),
            "client_name": self.client_info.get("name"),
        })
        triggered_by = int(request_entry["seq"])
        allowed, reason = self.session.mind.gate.decide(
            kind=f"mcp:{name}", effect=tool["_effect"], source="mcp",
            triggered_by=triggered_by,
            oct_state=self.session.mind.oct.state)
        ledger.append("gate_decision", {
            "kind": f"mcp:{name}", "source": "mcp",
            "allowed": allowed, "reason": reason,
            "triggered_by": triggered_by,
        })
        if not allowed:
            ledger.append("mcp_serve_call", {
                "tool": name, "args_hash": args_hash(arguments),
                "ok": False, "reason": reason,
                "triggered_by": triggered_by,
            })
            return _result(msg_id, _tool_error(reason))

        try:
            result = self._run_tool(name, arguments)
        except Exception as exc:  # tool failures are tool errors, not crashes
            result = _tool_error(f"tool error: {exc!r}")
        ledger.append("mcp_serve_call", {
            "tool": name, "args_hash": args_hash(arguments),
            "ok": not result.get("isError", False),
            "triggered_by": triggered_by,
        })
        return _result(msg_id, result)

    def _run_tool(self, name: str, args: dict) -> dict:
        session = self.session
        if name == "mynd_ingest":
            text = args.get("text")
            if not isinstance(text, str) or not text.strip():
                return _tool_error("mynd_ingest requires a non-empty string 'text'")
            source = args.get("source", "mcp")
            if not isinstance(source, str) or not source:
                return _tool_error("mynd_ingest 'source' must be a non-empty string")
            return _tool_result(session.ingest(text, source=source))
        if name == "mynd_ask":
            query = args.get("query")
            if not isinstance(query, str) or not query.strip():
                return _tool_error("mynd_ask requires a non-empty string 'query'")
            k = args.get("k", 5)
            if isinstance(k, bool) or not isinstance(k, int):
                return _tool_error("mynd_ask 'k' must be an integer")
            k = min(50, max(1, k))
            return _tool_result({"query": query, "hits": session.ask(query, k=k)})
        if name == "mynd_status":
            status = session.status()
            complete, missing = session.mind.gate.check_response(status)
            if not complete:
                return _tool_error(
                    "minimum-complete-answer failed; missing fields: "
                    + ", ".join(missing))
            return _tool_result(status)
        if name == "mynd_explain":
            return _tool_result("\n".join(session.explain()))
        if name == "mynd_savepoint":
            sp_name = args.get("name")
            if not isinstance(sp_name, str) or not sp_name.strip():
                return _tool_error("mynd_savepoint requires a non-empty string 'name'")
            reason = args.get("reason", "")
            if not isinstance(reason, str):
                return _tool_error("mynd_savepoint 'reason' must be a string")
            return _tool_result(session.savepoint(sp_name, reason=reason))
        if name == "mynd_verify":
            return _tool_result(session.verify())
        if name == "mynd_trio_packet":
            return _tool_result(session.trio_packet())
        if name == "mynd_reason":
            goal = args.get("goal")
            if not isinstance(goal, str) or not goal.strip():
                return _tool_error("mynd_reason requires a non-empty string 'goal'")
            return _tool_result(session.reason(goal, source="mcp"))
        if name == "mynd_learn":
            topic = args.get("topic")
            if not isinstance(topic, str) or not topic.strip():
                return _tool_error("mynd_learn requires a non-empty string 'topic'")
            return _tool_result(session.learn(topic))
        if name == "mynd_ask_catalog":
            question = args.get("question")
            if not isinstance(question, str) or not question.strip():
                return _tool_error(
                    "mynd_ask_catalog requires a non-empty string 'question'")
            return _tool_result(session.ask_catalog(question))
        if name == "mynd_whoami":
            return _tool_result(session.whoami())
        return _tool_error(f"unknown tool: {name}")  # unreachable; guarded above

    def _resources_read(self, msg_id, params: dict):
        uri = params.get("uri")
        if not isinstance(uri, str) or not uri:
            return self._deny(msg_id, ERR_INVALID_PARAMS,
                              "invalid params: resources/read "
                              "requires a string 'uri'",
                              "invalid_params", "resources/read")
        session = self.session
        if uri == "mynd://status":
            payload = session.status()
        elif uri == "mynd://canons":
            payload = {"canons": session.mind.canons()}
        elif uri == "mynd://ledger/head":
            head = session.mind.ledger.head()
            payload = {"seq": head["seq"], "hash": head["hash"],
                       "entries": head["seq"] + 1}
        else:
            return self._deny(msg_id, ERR_RESOURCE_NOT_FOUND,
                              f"resource not found: {uri}",
                              "resource_not_found", "resources/read",
                              data={"uri": uri})
        session.mind.ledger.append("mcp_resource_read", {"uri": uri})
        return _result(msg_id, {"contents": [{
            "uri": uri,
            "mimeType": "application/json",
            "text": json.dumps(payload, indent=2, default=str),
        }]})


def handle_message(session, msg) -> dict | None:
    """In-process entry point: handle one JSON-RPC dict for a session.

    Connection state (initialization) is kept on the session, so
    repeated calls behave as one connection. Use ``McpServer``
    directly when you need an explicit connection object.
    """
    server = getattr(session, "_mcp_server", None)
    if server is None:
        server = McpServer(session)
        session._mcp_server = server
    return server.handle_message(msg)


def serve_stdio(session, stdin=None, stdout=None, stderr=None) -> int:
    """Serve MCP over stdio: one JSON message per line.

    Protocol traffic goes to stdout only; diagnostics to stderr.
    Returns 0 on clean EOF. JSON-RPC batches (arrays) are
    answered with an array of the non-notification responses.
    """
    stdin = stdin if stdin is not None else sys.stdin
    stdout = stdout if stdout is not None else sys.stdout
    stderr = stderr if stderr is not None else sys.stderr
    server = McpServer(session)
    session._mcp_server = server
    session.mind.ledger.append("mcp_serve_start", {
        "server": SERVER_NAME, "version": package_version(),
    })
    print(f"{SERVER_NAME} MCP server ready (stdio)", file=stderr, flush=True)
    try:
        for line in stdin:
            line = line.strip()
            if not line:
                continue
            try:
                msg = json.loads(line)
            except json.JSONDecodeError as exc:
                response = server._deny(None, ERR_PARSE,
                                        f"parse error: {exc}",
                                        "parse_error")
                stdout.write(json.dumps(response) + "\n")
                stdout.flush()
                continue
            if isinstance(msg, list):
                if not msg:
                    response = server._deny(
                        None, ERR_INVALID_REQUEST,
                        "invalid request: empty batch",
                        "empty_batch")
                    stdout.write(json.dumps(response) + "\n")
                    stdout.flush()
                    continue
                responses = [r for r in (server.handle_message(m) for m in msg)
                             if r is not None]
                if responses:
                    stdout.write(json.dumps(responses) + "\n")
                    stdout.flush()
                continue
            response = server.handle_message(msg)
            if response is not None:
                stdout.write(json.dumps(response) + "\n")
                stdout.flush()
    finally:
        session.mind.ledger.append("mcp_serve_stop", {
            "messages": server.messages,
            "protocol_version": server.protocol_version,
        })
    return 0


# -- client -----------------------------------------------------------------------


class McpError(Exception):
    """MCP transport/protocol failure (server start, timeout, framing)."""


def configured_servers(session) -> dict:
    """The mcp_servers allowlist from config ({} = none callable)."""
    servers = session.store.config().get("mcp_servers") or {}
    return servers if isinstance(servers, dict) else {}


def _server_command(session, server_name: str) -> tuple[list[str] | None, str]:
    """Resolve an allowlisted command. Returns (argv, reason)."""
    servers = configured_servers(session)
    if server_name not in servers:
        return None, (f"mcp server not allowlisted: {server_name!r} "
                      "(add it to mcp_servers in config.json to consent)")
    spec = servers[server_name]
    command = spec.get("command") if isinstance(spec, dict) else None
    if (not isinstance(command, list) or not command
            or not all(isinstance(part, str) and part for part in command)):
        return None, (f"mcp server {server_name!r} has an invalid command "
                      "(want a non-empty list of strings; shell strings refused)")
    return list(command), "allowlisted"


class McpClient:
    """Stdio MCP client bound to a MyndSession (gate + ledger).

    The server process starts lazily on first use and only after
    the allowlist and initiative checks pass. Use as a context
    manager or call ``close()``.
    """

    def __init__(self, session, server_name: str, timeout: float = 30.0):
        self.session = session
        self.server_name = server_name
        self.timeout = float(timeout)
        self._proc: subprocess.Popen | None = None
        self._next_id = 0
        self._initialized = False
        self.server_info: dict = {}
        self.protocol_version: str | None = None

    def __enter__(self) -> "McpClient":
        return self

    def __exit__(self, *exc) -> None:
        self.close()

    # -- lifecycle ---------------------------------------------------------------

    def _spawn_env(self) -> dict:
        env = dict(os.environ)
        # Let `python -m rhi_mynd ...` servers resolve regardless of cwd.
        pkg_parent = os.path.dirname(
            os.path.dirname(os.path.abspath(__file__)))
        existing = env.get("PYTHONPATH", "")
        parts = [pkg_parent] + ([existing] if existing else [])
        env["PYTHONPATH"] = os.pathsep.join(parts)
        return env

    def _ensure_started(self) -> None:
        if self._proc is not None:
            if self._proc.poll() is not None:
                raise McpError(
                    f"mcp server {self.server_name!r} exited "
                    f"(code {self._proc.returncode})")
            return
        command, reason = _server_command(self.session, self.server_name)
        if command is None:
            raise McpError(reason)
        try:
            self._proc = subprocess.Popen(
                command,
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                bufsize=1,
                env=self._spawn_env(),
            )
        except OSError as exc:
            raise McpError(
                f"mcp server {self.server_name!r} failed to start: {exc}") from exc
        command_hash = hashlib.sha256(
            json.dumps(command).encode("utf-8")).hexdigest()
        self.session.mind.ledger.append("mcp_server_start", {
            "server": self.server_name,
            "program": os.path.basename(command[0]),
            "command_hash": command_hash,
        })

    def close(self) -> None:
        proc, self._proc = self._proc, None
        self._initialized = False
        if proc is None:
            return
        try:
            if proc.stdin:
                proc.stdin.close()
        except OSError:
            pass
        try:
            proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            proc.terminate()
            try:
                proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait(timeout=5)
        for stream in (proc.stdout, proc.stderr):
            try:
                if stream:
                    stream.close()
            except OSError:
                pass
        self.session.mind.ledger.append("mcp_server_stop", {
            "server": self.server_name, "exit_code": proc.returncode,
        })

    # -- JSON-RPC transport ----------------------------------------------------------

    def _send(self, msg: dict) -> None:
        self._ensure_started()
        assert self._proc is not None and self._proc.stdin is not None
        try:
            self._proc.stdin.write(json.dumps(msg) + "\n")
            self._proc.stdin.flush()
        except (OSError, ValueError) as exc:
            raise McpError(f"mcp send failed: {exc}") from exc

    def _read_message(self) -> dict:
        assert self._proc is not None and self._proc.stdout is not None
        stdout = self._proc.stdout
        deadline = time.monotonic() + self.timeout
        while True:
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                raise McpError(
                    f"mcp server {self.server_name!r} timed out "
                    f"after {self.timeout:g}s")
            try:
                ready, _, _ = select.select([stdout], [], [], remaining)
            except (OSError, ValueError):
                ready = [stdout]  # non-selectable stream: fall back to blocking
            if not ready:
                continue
            line = stdout.readline()
            if not line:
                raise McpError(
                    f"mcp server {self.server_name!r} closed stdout "
                    f"(exit code {self._proc.poll()})")
            line = line.strip()
            if not line:
                continue
            try:
                msg = json.loads(line)
            except json.JSONDecodeError as exc:
                raise McpError(f"mcp server sent invalid JSON: {exc}") from exc
            if not isinstance(msg, dict):
                raise McpError("mcp server sent a non-object message")
            return msg

    def _request(self, method: str, params: dict | None = None) -> dict:
        self._next_id += 1
        request_id = self._next_id
        self._send({"jsonrpc": "2.0", "id": request_id,
                    "method": method, "params": params or {}})
        while True:
            msg = self._read_message()
            if "method" in msg and "id" in msg:
                # Server -> client request: unsupported by this client.
                self._send({"jsonrpc": "2.0", "id": msg["id"],
                            "error": {"code": ERR_METHOD_NOT_FOUND,
                                      "message": "client does not support "
                                                 "server requests"}})
                continue
            if "method" in msg:
                continue  # notification: noted, not acted on
            if msg.get("id") != request_id:
                continue  # stale/mismatched response: keep reading
            return msg

    # -- MCP operations ----------------------------------------------------------------

    def initialize(self) -> dict:
        """Handshake (idempotent). Returns the initialize result."""
        if self._initialized:
            return {"protocolVersion": self.protocol_version,
                    "serverInfo": self.server_info}
        response = self._request("initialize", {
            "protocolVersion": DEFAULT_PROTOCOL_VERSION,
            "capabilities": {},
            "clientInfo": {"name": "rhi-mynd-client",
                           "version": package_version()},
        })
        if "error" in response:
            raise McpError(f"initialize failed: {response['error']}")
        result = response.get("result") or {}
        self.protocol_version = result.get("protocolVersion")
        self.server_info = result.get("serverInfo") or {}
        self._send({"jsonrpc": "2.0", "method": "notifications/initialized"})
        self._initialized = True
        self.session.mind.ledger.append("mcp_client_initialize", {
            "server": self.server_name,
            "protocol_version": self.protocol_version,
            "server_name": self.server_info.get("name"),
            "server_version": self.server_info.get("version"),
        })
        return result

    def list_tools(self) -> dict:
        """List the server's tools (verification-carve-out read).

        Returns {ok, server, tools} or {ok: False, reason}.
        Spawning still requires the config allowlist.
        """
        try:
            self.initialize()
            response = self._request("tools/list")
        except McpError as exc:
            self.session.mind.ledger.append("mcp_list_tools", {
                "server": self.server_name, "ok": False, "reason": str(exc),
            })
            return {"ok": False, "server": self.server_name, "reason": str(exc)}
        if "error" in response:
            reason = f"tools/list error: {response['error']}"
            self.session.mind.ledger.append("mcp_list_tools", {
                "server": self.server_name, "ok": False, "reason": reason,
            })
            return {"ok": False, "server": self.server_name, "reason": reason}
        tools = (response.get("result") or {}).get("tools") or []
        self.session.mind.ledger.append("mcp_list_tools", {
            "server": self.server_name, "ok": True,
            "tool_count": len(tools),
            "tools": [t.get("name") for t in tools if isinstance(t, dict)],
        })
        return {"ok": True, "server": self.server_name, "tools": tools}

    def call_tool(self, name: str, args: dict | None = None,
                  triggered_by=None, ingest: bool = False,
                  source: str = "user") -> dict:
        """Gate-checked, ledgered tool call on the allowlisted server.

        ``triggered_by`` follows the initiative rule (``True``
        ledgers an ``mcp_request`` trigger; an int names a ledger
        seq; anything else is denied without spawning). With
        ``ingest=True`` a successful result's text is ingested as
        kind ``mcp``; otherwise results stay data in the return
        value. Returns {ok, server, tool, text, result, ...}.
        """
        ledger = self.session.mind.ledger
        args = {} if args is None else args
        base = {"server": self.server_name, "tool": name}

        def deny(reason: str) -> dict:
            ledger.append("mcp_tool_call", {
                **base, "args_hash": args_hash(args), "ok": False,
                "reason": reason, "source": source,
            })
            return {**base, "ok": False, "reason": reason,
                    "text": "", "result": None, "is_error": True}

        if not isinstance(args, dict):
            return deny("tool args must be an object")
        if not isinstance(name, str) or not name:
            return deny("tool name must be a non-empty string")

        seq = resolve_triggered_by(ledger, triggered_by, "mcp_request", {
            "server": self.server_name, "tool": name, "source": source,
        })
        if seq is None:
            reason = "capability is not initiative: no triggering input"
            ledger.append("gate_decision", {
                "kind": "mcp_tool_call", "source": source,
                "allowed": False, "reason": reason, "triggered_by": None,
                "server": self.server_name, "tool": name,
            })
            return deny(reason)

        _command, allow_reason = _server_command(self.session, self.server_name)
        if _command is None:
            ledger.append("gate_decision", {
                "kind": "mcp_tool_call", "source": source,
                "allowed": False, "reason": allow_reason,
                "triggered_by": seq,
                "server": self.server_name, "tool": name,
            })
            return deny(allow_reason)

        allowed, reason = self.session.mind.gate.decide(
            kind="mcp_tool_call", effect="write", source=source,
            triggered_by=seq, oct_state=self.session.mind.oct.state)
        ledger.append("gate_decision", {
            "kind": "mcp_tool_call", "source": source,
            "allowed": allowed, "reason": reason, "triggered_by": seq,
            "server": self.server_name, "tool": name,
        })
        if not allowed:
            return deny(reason)

        try:
            self.initialize()
            response = self._request("tools/call",
                                     {"name": name, "arguments": args})
        except McpError as exc:
            return deny(str(exc))
        if "error" in response:
            return deny(f"tools/call error: {response['error']}")

        result = response.get("result") or {}
        is_error = bool(result.get("isError", False))
        texts = [c.get("text", "") for c in result.get("content") or []
                 if isinstance(c, dict) and c.get("type") == "text"]
        text = "\n".join(texts)
        structured = None
        if text:
            try:
                structured = json.loads(text)
            except json.JSONDecodeError:
                structured = None
        ok = not is_error
        ledger.append("mcp_tool_call", {
            **base, "args_hash": args_hash(args), "ok": ok,
            "source": source, "triggered_by": seq,
        })
        out = {**base, "ok": ok, "text": text, "result": structured,
               "is_error": is_error, "triggered_by": seq}
        if not ok:
            out["reason"] = (structured.get("reason")
                             if isinstance(structured, dict) else text) \
                or "tool returned an error"
        if ingest and ok:
            ingest_text = text if text.strip() else json.dumps(
                structured if structured is not None else result,
                default=str)
            if ingest_text.strip():
                out["ingested"] = self.session.ingest(ingest_text,
                                                       source="mcp")
        return out
