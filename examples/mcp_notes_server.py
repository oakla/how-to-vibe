#!/usr/bin/env python3
"""A tiny MCP server that keeps notes in memory. Standard library only.

It speaks the Model Context Protocol over stdio: one JSON-RPC 2.0 message per line on
stdin and stdout. Logging goes to stderr, because stdout is reserved for protocol
messages. It is deliberately small and readable, not complete: real servers use an
official MCP SDK.

It is "dual-era". It understands the current, stateless revision (2026-07-28: no
handshake; every request carries its protocol version and client capabilities in
params._meta, and the server answers server/discover), and the older revisions
(2025-11-25 and earlier), which start with an initialize request. So it works with the
course's client and with real agents of either era.

Try it by hand (paste a line, press Enter, read the reply; Ctrl+D or Ctrl+Z to quit):
    python examples/mcp_notes_server.py
    {"jsonrpc": "2.0", "id": 1, "method": "server/discover", "params": {"_meta": {"io.modelcontextprotocol/protocolVersion": "2026-07-28", "io.modelcontextprotocol/clientCapabilities": {}}}}
    {"jsonrpc": "2.0", "id": 2, "method": "tools/call", "params": {"name": "add_note", "arguments": {"text": "hello"}, "_meta": {"io.modelcontextprotocol/protocolVersion": "2026-07-28", "io.modelcontextprotocol/clientCapabilities": {}}}}
"""

from __future__ import annotations

import json
import sys

META = "io.modelcontextprotocol/"
MODERN_VERSIONS = ["2026-07-28"]
LEGACY_VERSIONS = ["2025-11-25", "2025-06-18", "2025-03-26", "2024-11-05"]
SERVER_INFO = {"name": "notes", "version": "1.1.0"}
INSTRUCTIONS = "Use these tools to keep short notes for the user."
PAGE_SIZE = 2  # small on purpose, so clients have to follow nextCursor

TOOLS = [
    {
        "name": "add_note",
        "description": "Save a short note. Returns the note's number.",
        "inputSchema": {"type": "object", "properties": {"text": {"type": "string", "description": "The note"}},
                        "required": ["text"]},
        "annotations": {"readOnlyHint": False, "destructiveHint": False},
    },
    {
        "name": "list_notes",
        "description": "List every saved note with its number.",
        "inputSchema": {"type": "object", "properties": {}},
        "annotations": {"readOnlyHint": True},
    },
    {
        "name": "search_notes",
        "description": "Find the notes that contain some text (case-insensitive).",
        "inputSchema": {"type": "object", "properties": {"query": {"type": "string"}}, "required": ["query"]},
        "annotations": {"readOnlyHint": True},
    },
]

notes: list[str] = []


class RpcError(Exception):
    def __init__(self, code: int, message: str, data: object = None):
        super().__init__(message)
        self.code, self.message, self.data = code, message, data


def send(message: dict) -> None:
    sys.stdout.write(json.dumps(message) + "\n")
    sys.stdout.flush()


def log(text: str) -> None:
    print(f"[notes server] {text}", file=sys.stderr, flush=True)


def text_result(text: str, is_error: bool = False) -> dict:
    return {"content": [{"type": "text", "text": text}], "isError": is_error}


def call_tool(name: str, arguments: dict, send_log: bool) -> dict:
    if name == "add_note":
        text = str(arguments.get("text", "")).strip()
        if not text:  # a bad argument is a tool error (isError), not a protocol error
            return text_result("A note needs some text.", is_error=True)
        notes.append(text)
        return text_result(f"Saved note {len(notes)}.")
    if name == "list_notes":
        if not notes:
            return text_result("There are no notes yet.")
        return text_result("\n".join(f"{i}. {note}" for i, note in enumerate(notes, 1)))
    query = str(arguments.get("query", "")).lower()
    if send_log:  # a log message sent before the answer: clients must skip it
        send({"jsonrpc": "2.0", "method": "notifications/message",
              "params": {"level": "info", "logger": "notes", "data": f"searching for {query!r}"}})
    found = [f"{i}. {note}" for i, note in enumerate(notes, 1) if query in note.lower()]
    return text_result("\n".join(found) if found else f"No notes match {query!r}.")


def handle(method: str, params: dict, modern: bool, meta: dict) -> dict:
    """The result for one request, in the shape of its era."""
    if method == "initialize" and not modern:
        requested = params.get("protocolVersion")
        version = requested if requested in LEGACY_VERSIONS else LEGACY_VERSIONS[0]
        return {"protocolVersion": version,
                "capabilities": {"tools": {"listChanged": False}, "logging": {}},
                "serverInfo": SERVER_INFO, "instructions": INSTRUCTIONS}
    if method == "ping" and not modern:
        return {}
    if method == "server/discover" and modern:
        return {"supportedVersions": MODERN_VERSIONS, "capabilities": {"tools": {}},
                "instructions": INSTRUCTIONS, "ttlMs": 3600000, "cacheScope": "public"}
    if method == "tools/list":
        start = int(params.get("cursor") or 0)
        page: dict = {"tools": TOOLS[start:start + PAGE_SIZE]}
        if start + PAGE_SIZE < len(TOOLS):
            page["nextCursor"] = str(start + PAGE_SIZE)
        if modern:
            page.update({"ttlMs": 0, "cacheScope": "public"})
        return page
    if method == "tools/call":
        name = params.get("name")
        if name not in {tool["name"] for tool in TOOLS}:
            raise RpcError(-32602, f"Unknown tool: {name}")
        send_log = (META + "logLevel") in meta if modern else True
        return call_tool(name, params.get("arguments") or {}, send_log)
    raise RpcError(-32601, f"Method not found: {method}")


def respond(request: dict) -> None:
    method, params = request.get("method"), request.get("params") or {}
    if "id" not in request:  # a notification, such as notifications/initialized
        log(f"notification: {method}")
        return
    meta = params.get("_meta") or {}
    version = meta.get(META + "protocolVersion")
    modern = version is not None  # modern requests always say which version they use
    try:
        if modern and version not in MODERN_VERSIONS:
            raise RpcError(-32022, "Unsupported protocol version",
                           {"supported": MODERN_VERSIONS, "requested": version})
        if modern and (META + "clientCapabilities") not in meta:
            raise RpcError(-32602, "Missing required _meta field: io.modelcontextprotocol/clientCapabilities")
        result = handle(method, params, modern, meta)
    except RpcError as error:
        body = {"code": error.code, "message": error.message}
        if error.data is not None:
            body["data"] = error.data
        send({"jsonrpc": "2.0", "id": request["id"], "error": body})
        return
    if modern:
        result = {"resultType": "complete", **result, "_meta": {META + "serverInfo": SERVER_INFO}}
    send({"jsonrpc": "2.0", "id": request["id"], "result": result})


def main() -> None:
    log("started")
    for line in sys.stdin:
        if not line.strip():
            continue
        try:
            request = json.loads(line)
        except json.JSONDecodeError:
            send({"jsonrpc": "2.0", "id": None, "error": {"code": -32700, "message": "Parse error"}})
            continue
        respond(request)
    log("stdin closed, exiting")


if __name__ == "__main__":
    main()
