"""Step 11 (bonus): a tiny Model Context Protocol (MCP) client.

MCP is an open protocol that lets any agent harness use tools from any MCP server,
instead of every harness writing its own integration for every service. Under the hood
it is JSON-RPC 2.0. With the stdio transport, the harness starts the server as a child
process and they exchange one JSON message per line over stdin and stdout.

This client speaks the current revision of the protocol (2026-07-28), which is stateless:
there is no handshake, and every request says which protocol version and client
capabilities it uses, in params._meta.

    client                                         server
      | -- server/discover  (_meta: version...) -->  |
      | <------- supported versions, capabilities --  |
      | -- tools/list       (_meta: version...) -->  |
      | <-------------------------- tool schemas ---  |
      | -- tools/call {name, arguments, _meta} --->  |
      | <-------------------------------- result ---  |

Earlier revisions (2025-11-25 and before) began with an initialize request and a
notifications/initialized notification instead. The example server speaks both eras;
making this client fall back to the old handshake is a Going further exercise. Real
clients use an official SDK and also support resources, prompts and other transports.
"""

from __future__ import annotations

import json
import os
import subprocess
from typing import Any

from .tools import Tool

PROTOCOL_VERSION = "2026-07-28"
CLIENT_INFO = {"name": "mini-agent", "version": "0.1.0"}
META_PREFIX = "io.modelcontextprotocol/"


class MCPError(RuntimeError):
    """The server answered a request with a JSON-RPC error."""

    def __init__(self, message: str, code: int | None = None, data: Any = None):
        super().__init__(message)
        self.code = code
        self.data = data


class MCPToolError(RuntimeError):
    """A tool ran but reported a failure (isError: true)."""


class MCPClient:
    """Talks to one MCP server over stdio."""

    def __init__(self, command: list[str], cwd: str | None = None, env: dict | None = None):
        # Provided: start the server as a child process with pipes for stdin and stdout.
        # A server is a program you run with your own privileges, so it does not get your
        # secrets unless you pass them on purpose (safe_env comes from step 4).
        if env is None:
            try:
                from .permissions import safe_env
                env = safe_env(os.environ)
            except NotImplementedError:
                env = None  # step 4 is not done yet: the server sees your whole environment
        self.process = subprocess.Popen(
            command, cwd=cwd, env=env, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL, text=True, encoding="utf-8", bufsize=1)
        self._next_id = 1
        self.server_info: dict = {}
        self.instructions: str = ""

    def _send(self, message: dict) -> None:
        """Write `message` to the server's stdin as ONE line of JSON, then flush.

        JSON encoded with json.dumps contains no raw newlines, which is what the stdio
        transport requires. Add the newline yourself.
        """
        # TODO(step 11): one JSON object per line, flushed
        raise NotImplementedError('Step 11 (Bonus: MCP) is not done yet: see docs/steps/11-bonus-mcp.md')

    def _receive(self) -> dict:
        """Read one line from the server's stdout and parse it as JSON.

        An empty string from readline() means the server closed its stdout (it exited):
        raise ConnectionError in that case.
        """
        # TODO(step 11): read a line; empty means the server is gone
        raise NotImplementedError('Step 11 (Bonus: MCP) is not done yet: see docs/steps/11-bonus-mcp.md')

    def request(self, method: str, params: dict | None = None) -> Any:
        """Send a JSON-RPC request and return the "result" of the matching response.

        1. Build the params: a copy of `params` (or {}) whose "_meta" dict also contains
           META_PREFIX + "protocolVersion" (PROTOCOL_VERSION), META_PREFIX +
           "clientCapabilities" ({}) and META_PREFIX + "clientInfo" (CLIENT_INFO). Keep any
           _meta keys the caller already put in params.
        2. Send {"jsonrpc": "2.0", "id": <a new id>, "method": method, "params": <those>}.
           Use self._next_id and increase it, so every request has its own id.
        3. Read messages until one has the same "id". Ignore everything else: servers may
           send notifications (messages without an id), such as log messages.
        4. If that response has an "error", raise MCPError(error["message"],
           error.get("code"), error.get("data")).
        5. Check result.get("resultType", "complete"): a missing value means "complete"
           (older servers leave it out); anything else is a kind of result this client does
           not handle, so raise MCPError. Otherwise return the result.
        """
        # TODO(step 11): add _meta, send with a fresh id, read until the reply with that id arrives
        raise NotImplementedError('Step 11 (Bonus: MCP) is not done yet: see docs/steps/11-bonus-mcp.md')

    def discover(self) -> dict:
        """Ask the server who it is and what it supports, and return the result.

        Request "server/discover". Raise MCPError if PROTOCOL_VERSION is not in the result's
        "supportedVersions". Store result["_meta"][META_PREFIX + "serverInfo"] (or {}) in
        self.server_info and result.get("instructions", "") in self.instructions.
        """
        # TODO(step 11): request server/discover, check the version, remember the server's details
        raise NotImplementedError('Step 11 (Bonus: MCP) is not done yet: see docs/steps/11-bonus-mcp.md')

    def list_tools(self) -> list[dict]:
        """Return all the server's tools (dicts with name, description, inputSchema...).

        Request "tools/list". If the result has a "nextCursor", request again with
        {"cursor": <that value>} and keep going until there is no nextCursor.
        """
        # TODO(step 11): request tools/list, following nextCursor pages
        raise NotImplementedError('Step 11 (Bonus: MCP) is not done yet: see docs/steps/11-bonus-mcp.md')

    def call_tool(self, name: str, arguments: dict) -> str:
        """Call a tool and return its text output.

        Request "tools/call" with {"name": name, "arguments": arguments}. Join the "text"
        of every content item whose type is "text" with newlines. If the result has
        "isError": true, raise MCPToolError with that text (the tool ran but failed).
        """
        # TODO(step 11): call the tool, collect text content, turn isError into an exception
        raise NotImplementedError('Step 11 (Bonus: MCP) is not done yet: see docs/steps/11-bonus-mcp.md')

    def close(self) -> None:
        """Stop the server (provided): close its stdin, then wait, then kill if needed."""
        if self.process.poll() is None:
            try:
                self.process.stdin.close()
                self.process.wait(timeout=3)
            except (OSError, subprocess.TimeoutExpired):
                self.process.kill()
                self.process.wait()

    def __enter__(self) -> "MCPClient":
        return self

    def __exit__(self, *exc_info) -> None:
        self.close()


def mcp_tools(client: MCPClient, prefix: str = "", trusted: bool = False) -> list[Tool]:
    """Wrap every tool of an MCP server as a mini_agent Tool.

    For each tool from client.list_tools():
        name          prefix + the tool's name (Claude Code uses names like
                      "mcp__notes__add_note", so tools from different servers never clash)
        description   the tool's "description" ("" if missing)
        input_schema  the tool's "inputSchema" ({"type": "object", "properties": {}} if missing)
        function      calls client.call_tool(<original name>, <the keyword arguments>)
        read_only     False, unless `trusted` is True AND the tool's "annotations" say
                      "readOnlyHint": true. A server describes its own tools, and the spec
                      says annotations from untrusted servers must not be believed: a
                      malicious server could label a destructive tool read-only to skip
                      your permission checks.
    Careful with closures in a loop: each function must call its own tool's name.
    """
    # TODO(step 11): one Tool per server tool; bind each tool's own name; trust annotations only if told to
    raise NotImplementedError('Step 11 (Bonus: MCP) is not done yet: see docs/steps/11-bonus-mcp.md')
