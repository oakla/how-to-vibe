"""Step 11 (bonus): MCP (mini_agent/mcp_client.py) against examples/mcp_notes_server.py."""

import io
import json
import sys
from types import SimpleNamespace

import pytest

from helpers import EXAMPLES
from mini_agent.agent import Agent
from mini_agent.mcp_client import (CLIENT_INFO, META_PREFIX, PROTOCOL_VERSION, MCPClient, MCPError,
                                   MCPToolError, mcp_tools)
from mini_agent.models import ScriptedModel, tool_call
from mini_agent.tools import ToolRegistry

SERVER = [sys.executable, str(EXAMPLES / "mcp_notes_server.py")]


@pytest.fixture
def client():
    mcp = MCPClient(SERVER)
    yield mcp
    mcp.close()


def fake_client(*replies: dict) -> MCPClient:
    """A client wired to in-memory pipes instead of a real server process."""
    mcp = MCPClient.__new__(MCPClient)
    mcp.process = SimpleNamespace(stdin=io.StringIO(),
                                  stdout=io.StringIO("".join(json.dumps(r) + "\n" for r in replies)))
    mcp._next_id = 1
    mcp.server_info, mcp.instructions = {}, ""
    return mcp


def test_every_request_carries_its_protocol_version_and_capabilities():
    mcp = fake_client({"jsonrpc": "2.0", "id": 1, "result": {"resultType": "complete", "tools": []}})
    assert mcp.request("tools/list", {"cursor": "abc"}) == {"resultType": "complete", "tools": []}
    sent = json.loads(mcp.process.stdin.getvalue())
    assert sent["jsonrpc"] == "2.0" and sent["id"] == 1 and sent["method"] == "tools/list"
    assert sent["params"]["cursor"] == "abc"
    meta = sent["params"]["_meta"]
    assert meta[META_PREFIX + "protocolVersion"] == PROTOCOL_VERSION
    assert meta[META_PREFIX + "clientCapabilities"] == {}
    assert meta[META_PREFIX + "clientInfo"] == CLIENT_INFO


def test_request_ids_increase_and_notifications_are_skipped():
    mcp = fake_client({"jsonrpc": "2.0", "method": "notifications/message", "params": {"data": "hi"}},
                      {"jsonrpc": "2.0", "id": 1, "result": {"a": 1}},
                      {"jsonrpc": "2.0", "id": 2, "result": {"b": 2}})
    assert mcp.request("x") == {"a": 1}
    assert mcp.request("y") == {"b": 2}


def test_unexpected_result_types_are_rejected():
    mcp = fake_client({"jsonrpc": "2.0", "id": 1, "result": {"resultType": "input_required"}})
    with pytest.raises(MCPError):
        mcp.request("tools/call", {"name": "x", "arguments": {}})


def test_discover_learns_who_the_server_is(client):
    result = client.discover()
    assert PROTOCOL_VERSION in result["supportedVersions"]
    assert client.server_info["name"] == "notes"
    assert "notes" in client.instructions
    assert "tools" in result["capabilities"]


def test_list_tools_follows_every_page(client):
    client.discover()
    # The toy server returns two tools per page, so this needs nextCursor.
    assert [tool["name"] for tool in client.list_tools()] == ["add_note", "list_notes", "search_notes"]


def test_call_tool_returns_the_text(client):
    assert "Saved note 1" in client.call_tool("add_note", {"text": "buy milk"})
    assert "buy milk" in client.call_tool("list_notes", {})


def test_tool_errors_and_protocol_errors(client):
    with pytest.raises(MCPToolError):
        client.call_tool("add_note", {"text": ""})  # the tool ran and reported a failure
    with pytest.raises(MCPError):
        client.request("no/such/method")  # the server did not understand the request
    with pytest.raises(MCPError) as caught:
        client.request("tools/list", {"_meta": {META_PREFIX + "protocolVersion": "1999-01-01"}})
    assert caught.value.code == -32022 and PROTOCOL_VERSION in caught.value.data["supported"]


def test_log_notifications_from_the_server_are_skipped(client):
    # Asking for logs makes the toy server send a log message before its answer.
    result = client.request("tools/call", {"name": "search_notes", "arguments": {"query": "milk"},
                                           "_meta": {META_PREFIX + "logLevel": "info"}})
    assert "No notes match" in result["content"][0]["text"]


def test_a_server_that_exits_raises_connection_error():
    mcp = MCPClient([sys.executable, "-c", "pass"])  # a "server" that quits straight away
    try:
        with pytest.raises(ConnectionError):
            mcp.discover()
    finally:
        mcp.close()


def test_mcp_tools_become_agent_tools_that_are_not_trusted_by_default(client):
    tools = {tool.name: tool for tool in mcp_tools(client, prefix="mcp__notes__")}
    assert list(tools) == ["mcp__notes__add_note", "mcp__notes__list_notes", "mcp__notes__search_notes"]
    assert not any(tool.read_only for tool in tools.values())  # annotations are not believed
    assert tools["mcp__notes__add_note"].input_schema["required"] == ["text"]
    assert "note" in tools["mcp__notes__add_note"].description.lower()
    trusted = {tool.name: tool for tool in mcp_tools(client, prefix="mcp__notes__", trusted=True)}
    assert trusted["mcp__notes__list_notes"].read_only is True
    assert trusted["mcp__notes__add_note"].read_only is False


def test_the_agent_uses_an_mcp_tool_end_to_end(client):
    model = ScriptedModel([tool_call("mcp__notes__add_note", {"text": "call mum"}),
                           tool_call("mcp__notes__list_notes", {}),
                           "You have one note: call mum."])
    agent = Agent(model, ToolRegistry(mcp_tools(client, prefix="mcp__notes__")))
    assert agent.run("Remember to call mum") == "You have one note: call mum."
    assert "call mum" in model.calls[2]["messages"][-1]["content"][0]["content"]
