"""Step 9: hooks (mini_agent/hooks.py and the hook points in the agent)."""

import json

import pytest

from helpers import make_tool, py_script, write
from mini_agent.agent import Agent
from mini_agent.hooks import HookResult, Hooks, command_hook, load_hooks
from mini_agent.models import ScriptedModel, tool_call
from mini_agent.subagents import make_task_tool
from mini_agent.tools import ToolRegistry


def write_tool(log):
    return make_tool("write_file", lambda path, content: log.append(path) or f"wrote {path}")


def test_matching_uses_whole_name_regular_expressions():
    hooks = Hooks()

    def a(*args):
        return None

    def b(*args):
        return None

    def c(*args):
        return None

    hooks.on("pre_tool_use", a, matcher="write_file|edit_file")
    hooks.on("pre_tool_use", b)  # "*": every tool
    hooks.on("post_tool_use", c, matcher="edit_file")
    assert hooks.matching("pre_tool_use", "write_file") == [a, b]
    assert hooks.matching("pre_tool_use", "read_file") == [b]
    assert hooks.matching("pre_tool_use", "write_file_backup") == [b]  # a full match, not a search
    assert hooks.matching("post_tool_use", "edit_file") == [c]
    assert hooks.matching("stop") == []


def test_a_pre_tool_use_hook_can_block_a_call():
    log, hooks = [], Hooks()
    hooks.on("pre_tool_use",
             lambda name, tool_input: HookResult(True, "tests/ is protected")
             if tool_input["path"].startswith("tests/") else None,
             matcher="write_file")
    model = ScriptedModel([tool_call("write_file", {"path": "tests/test_x.py", "content": ""}),
                           tool_call("write_file", {"path": "src/x.py", "content": ""}), "done"])
    Agent(model, ToolRegistry([write_tool(log)]), hooks=hooks).run("go")
    assert log == ["src/x.py"]
    [blocked] = model.calls[1]["messages"][-1]["content"]
    assert blocked.get("is_error") is True and "tests/ is protected" in blocked["content"]


def test_the_first_blocking_pre_hook_wins():
    hooks, calls = Hooks(), []
    hooks.on("pre_tool_use", lambda name, tool_input: calls.append("first") or HookResult(True, "first says no"))
    hooks.on("pre_tool_use", lambda name, tool_input: calls.append("second") or HookResult(True, "second says no"))
    assert hooks.run_pre_tool_use("x", {}).message == "first says no"
    assert calls == ["first"]
    assert Hooks().run_pre_tool_use("x", {}) == HookResult()


def test_post_tool_use_feedback_reaches_the_model():
    hooks = Hooks()
    hooks.on("post_tool_use", lambda name, tool_input, output: "2 tests failed", matcher="write_file")
    hooks.on("post_tool_use", lambda name, tool_input, output: None)
    hooks.on("post_tool_use", lambda name, tool_input, output: "lint: ok")
    model = ScriptedModel([tool_call("write_file", {"path": "a.py", "content": ""}), "done"])
    Agent(model, ToolRegistry([write_tool([])]), hooks=hooks).run("go")
    content = model.calls[1]["messages"][-1]["content"][0]["content"]
    assert "wrote a.py" in content and "2 tests failed" in content and "lint: ok" in content
    assert hooks.run_post_tool_use("write_file", {}, "x") == "2 tests failed\nlint: ok"


def test_a_stop_hook_sends_the_agent_back_to_work():
    state = {"fixed": False}

    def fix():
        state["fixed"] = True
        return "fixed"

    hooks = Hooks()
    hooks.on("stop", lambda final_text: "" if state["fixed"] else "The tests still fail. Fix them before stopping.")
    events = []
    model = ScriptedModel(["All done!", tool_call("fix", {}), "Now it is really done."])
    agent = Agent(model, ToolRegistry([make_tool("fix", fix)]), hooks=hooks, on_event=events.append)
    assert agent.run("fix it") == "Now it is really done."
    assert len(model.calls) == 3
    assert "The tests still fail" in str(model.calls[1]["messages"][-1]["content"])
    assert any(event["type"] == "hook_continue" for event in events)


def test_stop_hooks_cannot_keep_the_agent_going_forever():
    hooks = Hooks()
    hooks.on("stop", lambda final_text: "keep going")
    model = ScriptedModel(["done"] * 10)
    assert Agent(model, hooks=hooks).run("go") == "done"
    assert 2 <= len(model.calls) <= 5  # a few extra rounds, then it stops anyway


def test_a_command_hook_blocks_with_exit_code_2_and_explains_with_stderr(tmp_path):
    script = write(tmp_path / "no_lock_files.py",
                   "import json, sys\n"
                   "payload = json.load(sys.stdin)\n"
                   "if payload['tool_input']['path'].endswith('.lock'):\n"
                   "    print('lock files are generated; edit the source instead', file=sys.stderr)\n"
                   "    sys.exit(2)\n")
    hook = command_hook("pre_tool_use", py_script(script))
    blocked = hook("write_file", {"path": "poetry.lock"})
    assert blocked.block is True and "lock files are generated" in blocked.message
    assert hook("write_file", {"path": "app.py"}).block is False


def test_a_command_hook_receives_the_event_as_json(tmp_path):
    saved = tmp_path / "payload.json"
    script = write(tmp_path / "save.py", f"import sys\nopen({str(saved)!r}, 'w').write(sys.stdin.read())\n")
    assert command_hook("post_tool_use", py_script(script))("run_command", {"command": "ls"}, "a.txt") == ""
    assert json.loads(saved.read_text()) == {"hook_event_name": "post_tool_use", "tool_name": "run_command",
                                             "tool_input": {"command": "ls"}, "tool_output": "a.txt"}


def test_other_exit_codes_do_not_block(tmp_path):
    script = write(tmp_path / "broken.py", "import sys\nprint('the hook itself crashed', file=sys.stderr)\nsys.exit(1)\n")
    assert command_hook("pre_tool_use", py_script(script))("x", {}).block is False
    assert command_hook("stop", py_script(script))("done") == ""


def test_a_command_stop_hook(tmp_path):
    script = write(tmp_path / "say_done.py",
                   "import json, sys\n"
                   "if 'DONE' not in json.load(sys.stdin)['final_text']:\n"
                   "    print('say DONE when you have finished', file=sys.stderr)\n"
                   "    sys.exit(2)\n")
    hook = command_hook("stop", py_script(script))
    assert hook("all good") == "say DONE when you have finished"
    assert hook("DONE") == ""


def test_load_hooks_from_a_json_file(tmp_path):
    script = write(tmp_path / "deny.py", "import sys\nprint('no writes today', file=sys.stderr)\nsys.exit(2)\n")
    config = write(tmp_path / "hooks.json",
                   json.dumps({"pre_tool_use": [{"matcher": "write_file", "command": py_script(script)}]}))
    hooks = load_hooks(config)
    assert hooks.run_pre_tool_use("write_file", {"path": "a"}).message == "no writes today"
    assert hooks.run_pre_tool_use("read_file", {"path": "a"}).block is False
    with pytest.raises(ValueError):
        load_hooks({"before_everything": []})


def test_hooks_apply_inside_sub_agents():
    """Step 8's task tool passes the hooks on, so a sub-agent obeys them too."""
    hooks = Hooks()
    hooks.on("pre_tool_use", lambda name, tool_input: HookResult(True, "no notes today"), matcher="read_notes")
    child = ScriptedModel([tool_call("read_notes", {}), "I could not read them."])
    notes = make_tool("read_notes", lambda: "The secret number is 42.", read_only=True)
    task = make_task_tool(child, ToolRegistry([notes]), hooks=hooks)
    task.function(description="try", prompt="read the notes")
    [result] = child.calls[1]["messages"][-1]["content"]
    assert result.get("is_error") is True and "no notes today" in result["content"]
