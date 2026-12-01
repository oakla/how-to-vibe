"""Step 2: the agent loop (mini_agent/tools.py and mini_agent/agent.py)."""

from helpers import make_tool, thinking_block
from mini_agent.agent import Agent
from mini_agent.models import ScriptedModel, tool_call, tool_calls
from mini_agent.tools import Tool, ToolRegistry

ECHO_SCHEMA = {"type": "object", "properties": {"text": {"type": "string"}}, "required": ["text"]}


def echo_tool() -> Tool:
    return Tool("echo", "Repeat the text back.", ECHO_SCHEMA, lambda text: f"echo: {text}", read_only=True)


def last_results(model: ScriptedModel, call: int = 1) -> list[dict]:
    """The tool_result blocks the harness sent on model call number `call` (0-based)."""
    return model.calls[call]["messages"][-1]["content"]


def test_tool_schema_is_exactly_what_the_model_sees():
    assert echo_tool().schema() == {"name": "echo", "description": "Repeat the text back.",
                                    "input_schema": ECHO_SCHEMA}


def test_registry_schemas_keep_insertion_order():
    a, b = make_tool("a", lambda: "A"), make_tool("b", lambda: "B")
    assert [s["name"] for s in ToolRegistry([b, a]).schemas()] == ["b", "a"]


def test_an_answer_without_tools_ends_the_run():
    model = ScriptedModel(["Paris."])
    agent = Agent(model, ToolRegistry([echo_tool()]))
    assert agent.run("Capital of France?") == "Paris."
    assert len(model.calls) == 1
    assert model.calls[0]["tools"] == [echo_tool().schema()]
    assert model.calls[0]["system"] == agent.system
    assert model.calls[0]["messages"] == [{"role": "user", "content": "Capital of France?"}]


def test_runs_a_tool_then_returns_the_final_answer():
    model = ScriptedModel([tool_call("echo", {"text": "hi"}, id="call_1"), "The tool said: echo: hi"])
    agent = Agent(model, ToolRegistry([echo_tool()]))
    assert agent.run("Use echo") == "The tool said: echo: hi"
    assert len(model.calls) == 2


def test_the_tool_result_goes_back_with_the_matching_id():
    model = ScriptedModel([tool_call("echo", {"text": "hi"}, id="call_1"), "done"])
    Agent(model, ToolRegistry([echo_tool()])).run("Use echo")
    sent = model.calls[1]["messages"]
    assert [m["role"] for m in sent] == ["user", "assistant", "user"]
    assert sent[1]["content"][0] == {"type": "tool_use", "id": "call_1", "name": "echo", "input": {"text": "hi"}}
    [result] = sent[2]["content"]
    assert result["type"] == "tool_result"
    assert result["tool_use_id"] == "call_1"
    assert result["content"] == "echo: hi"
    assert not result.get("is_error")


def test_parallel_calls_get_one_message_with_every_result_in_order():
    model = ScriptedModel([tool_calls(("echo", {"text": "a"}), ("echo", {"text": "b"}), ids=["c1", "c2"]), "done"])
    agent = Agent(model, ToolRegistry([echo_tool()]))
    agent.run("two calls")
    results = last_results(model)
    assert [r["tool_use_id"] for r in results] == ["c1", "c2"]
    assert [r["content"] for r in results] == ["echo: a", "echo: b"]
    assert [m["role"] for m in agent.messages] == ["user", "assistant", "user", "assistant"]


def test_an_unknown_tool_becomes_an_error_result():
    model = ScriptedModel([tool_call("no_such_tool", {}, id="c1"), "sorry"])
    agent = Agent(model, ToolRegistry([echo_tool()]))
    assert agent.run("go") == "sorry"
    [result] = last_results(model)
    assert result["tool_use_id"] == "c1"
    assert result.get("is_error") is True
    assert "echo" in result["content"]  # it tells the model which tools do exist


def test_an_exception_in_a_tool_becomes_an_error_result():
    def boom():
        raise ValueError("disk on fire")

    model = ScriptedModel([tool_call("boom", {}, id="c1"), "handled"])
    assert Agent(model, ToolRegistry([make_tool("boom", boom)])).run("go") == "handled"
    [result] = last_results(model)
    assert result.get("is_error") is True
    assert "ValueError" in result["content"] and "disk on fire" in result["content"]


def test_wrong_arguments_become_an_error_result():
    model = ScriptedModel([tool_call("echo", {"wrong": 1}, id="c1"), "ok"])
    Agent(model, ToolRegistry([echo_tool()])).run("go")
    [result] = last_results(model)
    assert result.get("is_error") is True
    assert "TypeError" in result["content"]


def test_the_turn_limit_stops_a_runaway_agent():
    model = ScriptedModel([tool_call("echo", {"text": str(i)}) for i in range(10)])
    events = []
    agent = Agent(model, ToolRegistry([echo_tool()]), max_turns=3, on_event=events.append)
    answer = agent.run("loop forever")
    assert len(model.calls) == 3
    assert isinstance(answer, str) and answer.strip()
    assert any(e["type"] == "turn_limit" for e in events)


def test_a_second_run_continues_the_same_conversation():
    model = ScriptedModel(["first answer", "second answer"])
    agent = Agent(model)
    agent.run("first question")
    assert agent.run("second question") == "second answer"
    assert [m["role"] for m in model.calls[1]["messages"]] == ["user", "assistant", "user"]


def test_assistant_content_is_kept_unchanged_including_thinking_blocks():
    blocks = [thinking_block("", "sig-1"), {"type": "text", "text": "Checking."},
              {"type": "tool_use", "id": "c1", "name": "echo", "input": {"text": "x"}}]
    model = ScriptedModel([{"content": blocks, "stop_reason": "tool_use"}, "done"])
    Agent(model, ToolRegistry([echo_tool()])).run("go")
    assert model.calls[1]["messages"][1] == {"role": "assistant", "content": blocks}


def test_events_let_a_ui_follow_along():
    events = []
    model = ScriptedModel([tool_call("echo", {"text": "hi"}, id="c1", text="Let me echo."), "All done."])
    Agent(model, ToolRegistry([echo_tool()]), on_event=events.append).run("go")
    kinds = [e["type"] for e in events]
    assert "assistant_text" in kinds and "tool_call" in kinds and "tool_result" in kinds
    assert kinds.index("tool_call") < kinds.index("tool_result")


def test_token_usage_is_counted():
    model = ScriptedModel([tool_call("echo", {"text": "hi"}), "done"])
    agent = Agent(model, ToolRegistry([echo_tool()]))
    agent.run("go")
    assert agent.usage["model_calls"] == 2
    assert agent.usage["input_tokens"] > 0


def test_tool_calls_from_a_cut_off_response_are_never_run():
    written = []
    write = make_tool("write_file", lambda path, content: written.append(path) or "ok")
    cut_off = {"content": [{"type": "tool_use", "id": "w1", "name": "write_file",
                            "input": {"path": "big.py", "content": "def half_a_func"}}],
               "stop_reason": "max_tokens"}
    model = ScriptedModel([cut_off, "I'll write it in smaller pieces next time."])
    answer = Agent(model, ToolRegistry([write])).run("write a big file")
    assert written == [], "a tool call from a response cut off by max_tokens must not run"
    [result] = model.calls[1]["messages"][-1]["content"]
    assert result["tool_use_id"] == "w1" and result.get("is_error") is True
    assert answer == "I'll write it in smaller pieces next time."


def test_a_refusal_ends_the_run_without_running_its_tools():
    ran = []
    model = ScriptedModel([{"content": [{"type": "text", "text": "I won't do that."},
                                        {"type": "tool_use", "id": "r1", "name": "echo", "input": {"text": "x"}}],
                            "stop_reason": "refusal"}])
    agent = Agent(model, ToolRegistry([make_tool("echo", lambda text: ran.append(text) or text)]))
    answer = agent.run("do something bad")
    assert ran == [] and len(model.calls) == 1
    assert "I won't do that." in answer
    # the history stays valid: the unanswered call got an error result
    assert agent.messages[-1]["content"][0]["tool_use_id"] == "r1"
