"""Step 8: subagents (mini_agent/subagents.py) and parallel read-only tool calls."""

import threading

import pytest

from helpers import make_tool
from mini_agent.agent import Agent
from mini_agent.models import FunctionModel, ScriptedModel, reply, tool_call, tool_calls
from mini_agent.subagents import make_task_tool
from mini_agent.tools import Tool, ToolRegistry


def notes_tool():
    return make_tool("read_notes", lambda: "The secret number is 42.", read_only=True)


def write_tool():
    return make_tool("write_file", lambda path, content: "ok")


def test_the_task_tool_returns_the_sub_agents_final_report():
    child = ScriptedModel([tool_call("read_notes", {}), "Report: the number is 42."])
    task = make_task_tool(child, ToolRegistry([notes_tool()]))
    assert task.name == "task"
    assert task.function(description="find number", prompt="Find the secret number.") == "Report: the number is 42."


def test_a_sub_agent_starts_with_a_fresh_context():
    child = ScriptedModel(["done"])
    parent = ScriptedModel([tool_call("task", {"description": "look", "prompt": "Look around."}), "ok"])
    task = make_task_tool(child, ToolRegistry([notes_tool()]), system="SUB")
    Agent(parent, ToolRegistry([notes_tool(), task])).run("A long conversation the sub-agent never sees.")
    assert child.calls[0]["messages"] == [{"role": "user", "content": "Look around."}]
    assert child.calls[0]["system"] == "SUB"


def test_the_parent_sees_the_report_but_not_the_work():
    child = ScriptedModel([tool_call("read_notes", {}), tool_call("read_notes", {}), "Report: 42."])
    parent = ScriptedModel([tool_call("task", {"description": "research", "prompt": "Research."}, id="p1"),
                            "The answer is 42."])
    agent = Agent(parent, ToolRegistry([make_task_tool(child, ToolRegistry([notes_tool()]))]))
    assert agent.run("What is the number?") == "The answer is 42."
    parent_view = parent.calls[1]["messages"]
    [result] = parent_view[-1]["content"]
    assert result["tool_use_id"] == "p1" and "Report: 42." in result["content"]
    assert "read_notes" not in str(parent_view)  # none of the sub-agent's tool calls leaked in


def test_a_sub_agent_gets_only_the_tools_it_is_given():
    child = ScriptedModel(["done"])
    task = make_task_tool(child, ToolRegistry([notes_tool(), write_tool()]).read_only())
    task.function(description="x", prompt="go")
    assert [tool["name"] for tool in child.calls[0]["tools"]] == ["read_notes"]


def test_sub_agents_cannot_start_sub_agents():
    child = ScriptedModel([])
    inner = make_task_tool(child, ToolRegistry([notes_tool()]))
    with pytest.raises(ValueError):
        make_task_tool(child, ToolRegistry([notes_tool(), inner]))


def test_the_task_tool_is_read_only_only_if_all_its_tools_are():
    assert make_task_tool(ScriptedModel([]), ToolRegistry([notes_tool()])).read_only is True
    assert make_task_tool(ScriptedModel([]), ToolRegistry([notes_tool(), write_tool()])).read_only is False


def test_sub_agent_events_are_forwarded_with_a_label():
    events = []
    child = ScriptedModel([tool_call("read_notes", {}), "done"])
    task = make_task_tool(child, ToolRegistry([notes_tool()]), on_event=events.append)
    task.function(description="scout", prompt="go")
    assert events and all(event.get("agent") == "scout" for event in events)
    assert any(event["type"] == "tool_call" and event["name"] == "read_notes" for event in events)


def test_read_only_calls_run_in_parallel():
    barrier = threading.Barrier(3, timeout=2)

    def meet():
        barrier.wait()  # only returns once all three calls are running at the same time
        return "met"

    model = ScriptedModel([tool_calls(("meet", {}), ("meet", {}), ("meet", {})), "all met"])
    agent = Agent(model, ToolRegistry([make_tool("meet", meet, read_only=True)]))
    assert agent.run("meet three times") == "all met"
    assert [r["content"] for r in model.calls[1]["messages"][-1]["content"]] == ["met", "met", "met"]


def test_parallel_results_keep_the_order_of_the_calls():
    third_done = threading.Event()

    def step(n):
        if n == 0 and not third_done.wait(timeout=2):
            raise TimeoutError("call 0 should be running at the same time as call 2")
        if n == 2:
            third_done.set()
        return f"result {n}"

    tool = Tool("step", "", {"type": "object", "properties": {"n": {"type": "integer"}}}, step, read_only=True)
    model = ScriptedModel([tool_calls(("step", {"n": 0}), ("step", {"n": 1}), ("step", {"n": 2}),
                                      ids=["a", "b", "c"]), "ok"])
    Agent(model, ToolRegistry([tool])).run("go")
    results = model.calls[1]["messages"][-1]["content"]
    assert [r["tool_use_id"] for r in results] == ["a", "b", "c"]
    assert [r["content"] for r in results] == ["result 0", "result 1", "result 2"]


def test_calls_that_can_change_things_still_run_one_at_a_time():
    active, peak, lock = [0], [0], threading.Lock()
    barrier = threading.Barrier(2, timeout=2)

    def meet():
        barrier.wait()
        return "met"

    def work():
        with lock:
            active[0] += 1
            peak[0] = max(peak[0], active[0])
        threading.Event().wait(0.05)
        with lock:
            active[0] -= 1
        return "worked"

    model = ScriptedModel([tool_calls(("meet", {}), ("meet", {})),   # read-only: in parallel
                           tool_calls(("work", {}), ("work", {})),   # can change things: in order
                           "done"])
    agent = Agent(model, ToolRegistry([make_tool("meet", meet, read_only=True), make_tool("work", work)]))
    agent.run("go")
    assert [r["content"] for r in model.calls[1]["messages"][-1]["content"]] == ["met", "met"]
    assert peak[0] == 1


def test_a_parent_can_run_two_sub_agents_at_once():
    barrier = threading.Barrier(2, timeout=2)

    def child_model(system, messages, tools):
        barrier.wait()  # both sub-agents must be working at the same time
        return reply(f"report on {messages[0]['content']}")

    task = make_task_tool(FunctionModel(child_model), ToolRegistry([notes_tool()]))
    parent = ScriptedModel([tool_calls(("task", {"description": "a", "prompt": "part A"}),
                                       ("task", {"description": "b", "prompt": "part B"})), "both done"])
    assert Agent(parent, ToolRegistry([task])).run("split the work") == "both done"
    results = parent.calls[1]["messages"][-1]["content"]
    assert [r["content"] for r in results] == ["report on part A", "report on part B"]


def test_sub_agent_usage_is_added_to_the_parents_totals():
    usage = {"model_calls": 1, "input_tokens": 10}
    child = ScriptedModel([tool_call("read_notes", {}), "done"])
    make_task_tool(child, ToolRegistry([notes_tool()]), usage=usage).function(description="x", prompt="go")
    assert usage["model_calls"] == 3  # 1 of the parent's own + 2 by the sub-agent
    assert usage["input_tokens"] > 10
