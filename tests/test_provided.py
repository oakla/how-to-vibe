"""Tests for the code that is provided for you (models, helpers, UI, CLI, examples).

These should pass from the very start. If one fails, something is wrong with your setup
(or a provided file was changed by accident), not with your work on the steps.
"""

import io
import json
import subprocess
import sys
from types import SimpleNamespace

import pytest

from helpers import EXAMPLES, REPO
from mini_agent.agent import repair_history
from mini_agent.coding_tools import Workspace, make_coding_tools
from mini_agent.context import SUMMARY_PROMPT, has_tool_result, render_transcript
from mini_agent.demos import SCENARIOS, EvalDemoModel, RecordingModel, describe_demos, load_replay, make_demo_model
from mini_agent.hooks import Hooks
from mini_agent.memory import discover_skills, parse_frontmatter
import mini_agent.models as models_module
from mini_agent.models import (AnthropicModel, FunctionModel, HumanModel, InvalidRequest, OpenAICompatibleModel,
                               ScriptedModel, ScriptExhausted, check_request, from_openai_response,
                               parse_human_reply, reply, resolve_model_name, to_openai_messages, tool_call,
                               tool_calls)
from mini_agent.permissions import is_compound, split_command, subject_of
from mini_agent.tools import Tool, ToolRegistry
from mini_agent.toy_tools import make_toy_tools, safe_eval
from mini_agent.ui import ConsoleUI, estimate_cost

# --- response helpers and fake models ---------------------------------------------------


def test_reply_and_tool_call_shapes():
    assert reply("hi") == {"content": [{"type": "text", "text": "hi"}], "stop_reason": "end_turn"}
    response = tool_call("read_file", {"path": "a.py"}, id="t1", text="Looking.")
    assert response["stop_reason"] == "tool_use"
    assert response["content"] == [{"type": "text", "text": "Looking."},
                                   {"type": "tool_use", "id": "t1", "name": "read_file", "input": {"path": "a.py"}}]
    ids = [b["id"] for b in tool_calls(("a", {}), ("b", {}))["content"]]
    assert len(set(ids)) == 2


def test_scripted_model_replays_and_records():
    model = ScriptedModel(["first", lambda system, messages, tools: reply(f"seen {len(messages)}")])
    messages = [{"role": "user", "content": "hi"}]
    assert model.complete(system="s", messages=messages, tools=[])["content"][0]["text"] == "first"
    messages += [{"role": "assistant", "content": "x"}, {"role": "user", "content": "and?"}]
    assert model.complete(system="s", messages=messages, tools=[])["content"][0]["text"] == "seen 3"
    assert model.calls[0]["messages"] == [{"role": "user", "content": "hi"}]  # a copy, not a reference
    assert model.last_messages == messages
    with pytest.raises(ScriptExhausted):
        model.complete(system="s", messages=messages, tools=[])


def test_fake_models_fill_in_the_usual_fields():
    response = FunctionModel(lambda **kw: {"content": []}).complete(
        system="", messages=[{"role": "user", "content": "hi"}], tools=[])
    assert response["content"] and response["stop_reason"] == "end_turn"
    assert set(response["usage"]) == {"input_tokens", "output_tokens"}


# --- be the model ----------------------------------------------------------------------


def test_parse_human_reply():
    assert parse_human_reply("All done") == reply("All done")
    parsed = parse_human_reply('Let me look. /tool read_file {"path": "a.py"}')
    assert parsed["content"][0] == {"type": "text", "text": "Let me look."}
    assert parsed["content"][1]["name"] == "read_file" and parsed["content"][1]["input"] == {"path": "a.py"}
    assert parse_human_reply("/tool current_time")["content"][0]["input"] == {}
    with pytest.raises(ValueError):
        parse_human_reply("/tool read_file {not json}")


def test_human_model_shows_the_context_and_reads_a_reply():
    shown, answers = [], iter(["/tools", '/tool calculator {"expression": "2+2"}'])
    model = HumanModel(input_fn=lambda prompt: next(answers), output_fn=shown.append)
    response = model.complete(system="SYSTEM TEXT", messages=[{"role": "user", "content": "what is 2+2?"}],
                              tools=[{"name": "calculator", "description": "does sums",
                                      "input_schema": {"type": "object", "properties": {"expression": {"type": "string"}}}}])
    output = "\n".join(shown)
    assert "SYSTEM TEXT" in output and "calculator" in output and "what is 2+2?" in output
    assert response["content"][0]["input"] == {"expression": "2+2"}


# --- real model adapters (no network: fake clients) -------------------------------------


class FakeBlock(dict):
    def to_dict(self):
        return dict(self)


def fake_anthropic_client(captured):
    def create(**params):
        captured.update(params)
        return SimpleNamespace(
            content=[FakeBlock(type="thinking", thinking="", signature="sig"), FakeBlock(type="text", text="hi")],
            stop_reason="end_turn", model=params["model"],
            usage=SimpleNamespace(to_dict=lambda: {"input_tokens": 12, "output_tokens": 3}))
    return SimpleNamespace(beta=SimpleNamespace(messages=SimpleNamespace(create=create)))


def test_anthropic_model_request_and_response():
    captured = {}
    model = AnthropicModel("claude-opus-5-5", effort="medium", thinking="summarized", fallbacks="default",
                           client=fake_anthropic_client(captured))
    tools = [{"name": "t", "description": "d", "input_schema": {"type": "object", "properties": {}}}]
    response = model.complete(system="sys", messages=[{"role": "user", "content": "hello"}], tools=tools)
    assert captured["model"] == "claude-opus-5-5" and captured["system"] == "sys" and captured["tools"] == tools
    assert captured["cache_control"] == {"type": "ephemeral"}
    assert captured["output_config"] == {"effort": "medium"}
    assert captured["thinking"] == {"type": "adaptive", "display": "summarized"}
    assert captured["fallbacks"] == "default" and captured["betas"] == ["server-side-fallback-2026-07-01"]
    assert response["content"][0] == {"type": "thinking", "thinking": "", "signature": "sig"}
    assert response["usage"] == {"input_tokens": 12, "output_tokens": 3}


def test_anthropic_model_leaves_out_optional_settings():
    captured = {}
    model = AnthropicModel("claude-haiku-4-5", effort="", thinking="off", fallbacks="off",
                           client=fake_anthropic_client(captured))
    model.complete(system="", messages=[{"role": "user", "content": "hi"}], tools=[])
    for key in ("system", "tools", "output_config", "thinking", "fallbacks", "betas"):
        assert key not in captured


def test_anthropic_model_with_the_real_sdk_offline():
    anthropic = pytest.importorskip("anthropic")
    httpx2 = pytest.importorskip("httpx2")
    seen = {}

    def handler(request):
        seen["body"] = json.loads(request.content)
        return httpx2.Response(200, json={
            "id": "msg_1", "type": "message", "role": "assistant", "model": "claude-opus-5-5",
            "content": [{"type": "thinking", "thinking": "", "signature": "abc"},
                        {"type": "tool_use", "id": "toolu_1", "name": "read_file", "input": {"path": "a.py"}}],
            "stop_reason": "tool_use", "stop_sequence": None,
            "usage": {"input_tokens": 10, "output_tokens": 5}})

    client = anthropic.Anthropic(api_key="test-key",
                                 http_client=anthropic.DefaultHttpxClient(transport=httpx2.MockTransport(handler)))
    response = AnthropicModel(client=client).complete(system="s", messages=[{"role": "user", "content": "hi"}], tools=[])
    assert seen["body"]["messages"] == [{"role": "user", "content": "hi"}]
    assert response["stop_reason"] == "tool_use"
    assert response["content"][1] == {"type": "tool_use", "id": "toolu_1", "name": "read_file", "input": {"path": "a.py"}}
    assert response["content"][0]["signature"] == "abc"


def test_openai_translation_both_ways():
    messages = [
        {"role": "user", "content": "fix it"},
        {"role": "assistant", "content": [{"type": "text", "text": "Looking."},
                                          {"type": "tool_use", "id": "c1", "name": "read_file", "input": {"path": "a"}}]},
        {"role": "user", "content": [{"type": "tool_result", "tool_use_id": "c1", "content": "x = 1"}]},
    ]
    converted = to_openai_messages("sys", messages)
    assert converted[0] == {"role": "system", "content": "sys"}
    assert converted[2]["tool_calls"][0]["function"] == {"name": "read_file", "arguments": '{"path": "a"}'}
    assert converted[3] == {"role": "tool", "tool_call_id": "c1", "content": "x = 1"}
    response = from_openai_response({"choices": [{"finish_reason": "tool_calls", "message": {
        "content": None, "tool_calls": [{"id": "c2", "type": "function",
                                         "function": {"name": "list_files", "arguments": "{}"}}]}}],
        "usage": {"prompt_tokens": 7, "completion_tokens": 2}})
    assert response == {"content": [{"type": "tool_use", "id": "c2", "name": "list_files", "input": {}}],
                        "stop_reason": "tool_use", "usage": {"input_tokens": 7, "output_tokens": 2}}


def test_openai_compatible_model_posts_to_chat_completions():
    seen = {}

    class FakeResponse(io.BytesIO):
        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

    def fake_urlopen(request, timeout):
        seen["url"], seen["body"] = request.full_url, json.loads(request.data)
        return FakeResponse(json.dumps({"choices": [{"finish_reason": "stop",
                                                     "message": {"content": "hello"}}]}).encode())

    model = OpenAICompatibleModel("tiny-model", base_url="http://localhost:9999/v1", urlopen=fake_urlopen)
    response = model.complete(system="s", messages=[{"role": "user", "content": "hi"}], tools=[])
    assert seen["url"] == "http://localhost:9999/v1/chat/completions"
    assert seen["body"]["model"] == "tiny-model"
    assert response["content"] == [{"type": "text", "text": "hello"}]


# --- tools and other provided helpers ---------------------------------------------------


def test_tool_registry_basics():
    a = Tool("a", "", {}, lambda: "", read_only=True)
    b = Tool("b", "", {}, lambda: "")
    registry = ToolRegistry([a, b])
    assert registry.get("a") is a and registry.get("zzz") is None
    assert "b" in registry and len(registry) == 2 and registry.names() == ["a", "b"]
    assert registry.read_only().names() == ["a"]
    assert registry.subset(["b"]).names() == ["b"]
    with pytest.raises(ValueError):
        registry.add(Tool("a", "", {}, lambda: ""))


def test_the_coding_tools_are_described_for_the_model(tmp_path):
    tools = {tool.name: tool for tool in make_coding_tools(Workspace(tmp_path))}
    assert list(tools) == ["read_file", "write_file", "edit_file", "list_files", "search", "run_command"]
    assert [name for name, tool in tools.items() if tool.read_only] == ["read_file", "list_files", "search"]
    for tool in tools.values():
        assert len(tool.description) > 40 and tool.input_schema["type"] == "object"
    assert tools["edit_file"].input_schema["required"] == ["path", "old_text", "new_text"]


def test_toy_tools_and_safe_eval():
    calculator = make_toy_tools()[0]
    assert calculator.function(expression="(17 * 23) + 4") == "395"
    with pytest.raises(ValueError):
        safe_eval("__import__('os').system('echo hacked')")


def test_permission_helpers():
    assert subject_of("run_command", {"command": " ls -la "}) == "ls -la"
    assert subject_of("read_file", {"path": "./src/../.env"}) == ".env"
    assert split_command("a && b; c | d") == ["a", "b", "c", "d"]
    assert is_compound("pytest > log") and not is_compound("python -m pytest -q")


def test_hooks_reject_unknown_events():
    with pytest.raises(ValueError):
        Hooks().on("before_lunch", lambda: None)


def test_context_helpers():
    messages = [{"role": "user", "content": "hi"},
                {"role": "assistant", "content": [{"type": "tool_use", "id": "t", "name": "ls", "input": {}}]},
                {"role": "user", "content": [{"type": "tool_result", "tool_use_id": "t", "content": "a.py"}]}]
    assert [has_tool_result(m) for m in messages] == [False, False, True]
    transcript = render_transcript(messages)
    assert "USER: hi" in transcript and "TOOL CALL ls" in transcript and "TOOL RESULT: a.py" in transcript


def test_parse_frontmatter():
    assert parse_frontmatter("---\nname: x\ndescription: \"y z\"\n---\nbody") == ({"name": "x", "description": "y z"}, "body")
    assert parse_frontmatter("no frontmatter") == ({}, "no frontmatter")


def write_skill(folder, text):
    folder.mkdir(parents=True)
    (folder / "SKILL.md").write_text(text)


def test_discover_skills_reads_the_frontmatter(tmp_path):
    write_skill(tmp_path / "zeta", "---\nname: zeta-skill\ndescription: Does Z things\n---\nStep 1: Z.")
    write_skill(tmp_path / "alpha", "---\ndescription: Does A things\n---\nStep 1: A.")
    (tmp_path / "not-a-skill").mkdir()
    skills = discover_skills(tmp_path)
    assert [(s.name, s.description) for s in skills] == [("alpha", "Does A things"),
                                                         ("zeta-skill", "Does Z things")]
    assert skills[0].path == tmp_path / "alpha" / "SKILL.md"


def test_discover_skills_handles_a_missing_folder(tmp_path):
    assert discover_skills(tmp_path / "nope") == []


def test_repair_history_answers_dangling_tool_calls():
    messages = [{"role": "user", "content": "go"},
                {"role": "assistant", "content": [{"type": "tool_use", "id": "t1", "name": "x", "input": {}}]}]
    repair_history(messages)
    assert messages[-1]["content"][0]["tool_use_id"] == "t1" and messages[-1]["content"][0]["is_error"]


def test_console_ui_prints_every_event_kind():
    out = io.StringIO()
    ui = ConsoleUI(stream=out, color=False)
    for event in [{"type": "assistant_text", "text": "Hello"}, {"type": "thinking", "text": "hmm"},
                  {"type": "tool_call", "id": "t", "name": "read_file", "input": {"path": "a.py"}},
                  {"type": "tool_result", "id": "t", "content": "line\n" * 20, "is_error": False},
                  {"type": "compaction", "before_tokens": 9000, "after_tokens": 900},
                  {"type": "hook_continue", "reason": "tests fail"}, {"type": "turn_limit", "max_turns": 3},
                  {"type": "tool_call", "id": "u", "name": "search", "input": {}, "agent": "scout"},
                  {"type": "model_response", "usage": {}}]:
        ui(event)
    text = out.getvalue()
    assert "Hello" in text and "read_file" in text and "9,000" in text and "[scout]" in text


def test_cost_estimate():
    assert estimate_cost("claude-opus-5-5", {"input_tokens": 1_000_000, "output_tokens": 0}) == pytest.approx(4.0)
    assert estimate_cost("claude-opus-5-5", {"cache_read_input_tokens": 1_000_000}) == pytest.approx(0.2)
    assert estimate_cost("some-unknown-model", {"input_tokens": 5}) is None


# --- the CLI and the examples -----------------------------------------------------------


def test_the_cli_starts():
    result = subprocess.run([sys.executable, "-m", "mini_agent", "--help"], capture_output=True, text=True,
                            cwd=REPO if (REPO / "mini_agent").exists() else None)
    assert result.returncode == 0 and "--model" in result.stdout


def test_the_example_mcp_server_speaks_the_legacy_handshake():
    requests = [
        {"jsonrpc": "2.0", "id": 1, "method": "initialize",
         "params": {"protocolVersion": "2025-06-18", "capabilities": {}, "clientInfo": {"name": "t", "version": "0"}}},
        {"jsonrpc": "2.0", "method": "notifications/initialized"},
        {"jsonrpc": "2.0", "id": 2, "method": "tools/call", "params": {"name": "add_note", "arguments": {"text": "x"}}},
    ]
    result = subprocess.run([sys.executable, str(EXAMPLES / "mcp_notes_server.py")],
                            input="".join(json.dumps(r) + "\n" for r in requests),
                            capture_output=True, text=True, timeout=30)
    replies = [json.loads(line) for line in result.stdout.splitlines()]
    assert [r["id"] for r in replies] == [1, 2]
    assert replies[0]["result"]["protocolVersion"] == "2025-06-18"
    assert replies[1]["result"]["content"][0]["text"] == "Saved note 1."


def test_the_example_hooks_config_is_valid_json():
    config = json.loads((EXAMPLES / "hooks" / "hooks.json").read_text())
    assert set(config) <= {"pre_tool_use", "post_tool_use", "stop"}
    for entries in config.values():
        assert all("command" in entry for entry in entries)


# --- request checks, demos and recordings -----------------------------------------------


def test_check_request_catches_what_the_api_would_reject():
    ok = [{"role": "user", "content": "go"},
          {"role": "assistant", "content": [{"type": "tool_use", "id": "t1", "name": "x", "input": {}}]},
          {"role": "user", "content": [{"type": "tool_result", "tool_use_id": "t1", "content": "done"}]}]
    check_request(ok)
    bad_cases = [
        [],
        [{"role": "assistant", "content": "hi"}],
        [{"role": "user", "content": ""}],
        ok[:2],  # a tool_use with no result, and an assistant message last
        ok[:2] + [{"role": "user", "content": "forgot the results"}],
        [ok[0], {"role": "user", "content": [{"type": "tool_result", "tool_use_id": "zz", "content": "?"}]}],
        ok[:2] + [{"role": "user", "content": [{"type": "text", "text": "first"},
                                               {"type": "tool_result", "tool_use_id": "t1", "content": "x"}]}],
    ]
    for messages in bad_cases:
        with pytest.raises(InvalidRequest):
            check_request(messages)


def test_every_demo_is_listed_and_buildable():
    listing = describe_demos()
    for name, scenario in SCENARIOS.items():
        assert name in listing and scenario.first_message and scenario.beats
        assert make_demo_model(f"demo:{name}").scenario is scenario
    with pytest.raises(ValueError):
        make_demo_model("demo:no-such-demo")


def test_a_demo_model_plays_its_script_and_answers_summary_requests():
    model = make_demo_model("demo:toys")
    first = model.complete(system="s", messages=[{"role": "user", "content": "hi"}], tools=[])
    assert first["content"][-1]["name"] == "calculator"
    summary = model.complete(system=SUMMARY_PROMPT, messages=[{"role": "user", "content": "old stuff"}], tools=[])
    assert summary["content"][0]["type"] == "text" and model.position == 1


def test_the_eval_demo_model_is_repeatable():
    def first_edit(seed):
        model = EvalDemoModel(seed=seed)
        messages = [{"role": "user", "content": "Fix the median function in stats.py"}]
        model.complete(system="", messages=messages, tools=[])
        messages += [{"role": "assistant", "content": [{"type": "tool_use", "id": "a", "name": "read_file", "input": {}}]},
                     {"role": "user", "content": [{"type": "tool_result", "tool_use_id": "a", "content": "..."}]}]
        return model.complete(system="", messages=messages, tools=[])["content"][0]["input"]
    assert first_edit(0) == first_edit(0)


def test_record_and_replay(tmp_path):
    path = tmp_path / "session.json"
    recorder = RecordingModel(ScriptedModel(["first", "second"]), path)
    for _ in range(2):
        recorder.complete(system="", messages=[{"role": "user", "content": "x"}], tools=[])
    replay = load_replay(path)
    assert replay.complete(system="", messages=[{"role": "user", "content": "x"}], tools=[])["content"][0]["text"] == "first"



def test_the_example_mcp_server_speaks_the_current_stateless_protocol():
    meta = {"io.modelcontextprotocol/protocolVersion": "2026-07-28",
            "io.modelcontextprotocol/clientCapabilities": {}}
    requests = [{"jsonrpc": "2.0", "id": 1, "method": "server/discover", "params": {"_meta": meta}},
                {"jsonrpc": "2.0", "id": 2, "method": "tools/list", "params": {"_meta": meta}},
                {"jsonrpc": "2.0", "id": 3, "method": "tools/list",
                 "params": {"_meta": {"io.modelcontextprotocol/protocolVersion": "2026-07-28"}}}]
    result = subprocess.run([sys.executable, str(EXAMPLES / "mcp_notes_server.py")],
                            input="".join(json.dumps(r) + "\n" for r in requests),
                            capture_output=True, text=True, timeout=30)
    discover, tools, missing = [json.loads(line) for line in result.stdout.splitlines()]
    assert discover["result"]["resultType"] == "complete"
    assert discover["result"]["supportedVersions"] == ["2026-07-28"]
    assert discover["result"]["_meta"]["io.modelcontextprotocol/serverInfo"]["name"] == "notes"
    assert tools["result"]["nextCursor"] and "ttlMs" in tools["result"]
    assert missing["error"]["code"] == -32602  # clientCapabilities is required


def test_fake_models_can_sign_thinking_and_catch_history_edits():
    model = ScriptedModel(["first", "second", "third"], sign_thinking=True)
    messages = [{"role": "user", "content": "hi"}]
    first = model.complete(system="s", messages=messages, tools=[])
    assert first["content"][0]["type"] == "thinking" and first["content"][0]["signature"].startswith("fake:")
    messages += [{"role": "assistant", "content": first["content"]}, {"role": "user", "content": "more"}]
    model.complete(system="s", messages=messages, tools=[])  # append-only: fine
    messages[0] = {"role": "user", "content": "hi, edited"}  # rewrite history before the signed block
    with pytest.raises(InvalidRequest, match="signature"):
        model.complete(system="s", messages=messages, tools=[])


def test_strict_history_option_asks_the_api_to_enforce_thinking_binding(monkeypatch):
    monkeypatch.setenv("MINI_AGENT_STRICT_HISTORY", "1")
    captured = {}
    AnthropicModel("claude-opus-5-5", effort="", thinking="summarized", fallbacks="off",
                   client=fake_anthropic_client(captured)).complete(
        system="", messages=[{"role": "user", "content": "hi"}], tools=[])
    assert captured["thinking"]["block_binding"] == {"prefix_mismatch_behavior": "error"}
    assert captured["betas"] == ["thinking-binding-controls-2026-08-01"]


def test_auto_model_choice_falls_back_to_being_the_model(monkeypatch):
    monkeypatch.setattr(models_module, "has_anthropic_credentials", lambda: False)
    name, message = resolve_model_name("auto")
    assert name == "human" and "API" in message
    monkeypatch.setattr(models_module, "has_anthropic_credentials", lambda: True)
    assert resolve_model_name("auto") == ("anthropic", None)
    assert resolve_model_name("openai") == ("openai", None)
