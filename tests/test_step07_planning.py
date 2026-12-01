"""Step 7: planning (mini_agent/planning.py)."""

import json

import pytest

from mini_agent.agent import Agent
from mini_agent.models import ScriptedModel, tool_call
from mini_agent.planning import TodoItem, TodoList, make_todo_tool
from mini_agent.tools import ToolRegistry


def test_update_replaces_the_whole_list():
    todos = TodoList()
    todos.update([{"content": "Read the code", "status": "completed"},
                  {"content": "Write a test", "status": "in_progress"},
                  {"content": "Fix the bug"}])
    assert todos.items == [TodoItem("Read the code", "completed"), TodoItem("Write a test", "in_progress"),
                           TodoItem("Fix the bug", "pending")]
    todos.update([{"content": "Only this", "status": "pending"}])
    assert todos.items == [TodoItem("Only this", "pending")]


def test_update_strips_the_content():
    todos = TodoList()
    todos.update([{"content": "  tidy up  ", "status": "pending"}])
    assert todos.items[0].content == "tidy up"


@pytest.mark.parametrize("bad", [
    [{"content": "", "status": "pending"}],
    [{"status": "pending"}],
    [{"content": "x", "status": "done"}],
    [{"content": "a", "status": "in_progress"}, {"content": "b", "status": "in_progress"}],
])
def test_update_rejects_a_bad_list_and_keeps_the_old_one(bad):
    todos = TodoList([TodoItem("keep me")])
    with pytest.raises(ValueError):
        todos.update(bad)
    assert todos.items == [TodoItem("keep me")]


def test_render():
    todos = TodoList([TodoItem("a", "completed"), TodoItem("b", "in_progress"), TodoItem("c")])
    assert todos.render() == "[x] a\n[>] b\n[ ] c"
    assert TodoList().render() == "(no todos)"


def test_all_done():
    assert TodoList().all_done()
    assert TodoList([TodoItem("a", "completed")]).all_done()
    assert not TodoList([TodoItem("a", "completed"), TodoItem("b")]).all_done()


def test_save_and_load_round_trip(tmp_path):
    path = tmp_path / "state" / "todos.json"
    TodoList([TodoItem("a", "completed"), TodoItem("b")]).save(path)
    assert json.loads(path.read_text()) == [{"content": "a", "status": "completed"},
                                            {"content": "b", "status": "pending"}]
    assert TodoList.load(path).items == [TodoItem("a", "completed"), TodoItem("b")]
    assert TodoList.load(tmp_path / "missing.json").items == []


def test_the_agent_plans_with_the_todo_tool(tmp_path):
    todos = TodoList()
    path = tmp_path / "todos.json"
    plan = [{"content": "Read app.py", "status": "in_progress"},
            {"content": "Add the feature", "status": "pending"}]
    model = ScriptedModel([tool_call("todo_write", {"todos": plan}), "Planned."])
    Agent(model, ToolRegistry([make_todo_tool(todos, path)])).run("Add a feature")
    [result] = model.calls[1]["messages"][-1]["content"]
    assert not result.get("is_error")
    assert result["content"].startswith("Todo list updated:")
    assert "[>] Read app.py" in result["content"] and "[ ] Add the feature" in result["content"]
    assert [item.content for item in todos.items] == ["Read app.py", "Add the feature"]
    assert TodoList.load(path).items == todos.items


def test_an_invalid_plan_is_reported_back_to_the_model():
    bad_plan = [{"content": "a", "status": "in_progress"}, {"content": "b", "status": "in_progress"}]
    model = ScriptedModel([tool_call("todo_write", {"todos": bad_plan}), "Oops."])
    Agent(model, ToolRegistry([make_todo_tool(TodoList())])).run("plan")
    [result] = model.calls[1]["messages"][-1]["content"]
    assert result.get("is_error") is True and "in_progress" in result["content"]
