"""Step 5: context is a budget (mini_agent/context.py and compaction in the loop)."""

from helpers import make_tool, thinking_block
from mini_agent.agent import Agent
from mini_agent.context import (SUMMARY_HEADER, SUMMARY_PROMPT, ContextManager, estimate_tokens,
                                has_tool_result, strip_thinking)
from mini_agent.models import FunctionModel, ScriptedModel, reply, tool_call
from mini_agent.tools import ToolRegistry


def user(text):
    return {"role": "user", "content": text}


def assistant(*blocks):
    return {"role": "assistant", "content": list(blocks)}


def text(value):
    return {"type": "text", "text": value}


def use(call_id):
    return {"type": "tool_use", "id": call_id, "name": "echo", "input": {}}


def result(call_id, content="ok"):
    return {"role": "user", "content": [{"type": "tool_result", "tool_use_id": call_id, "content": content}]}


def long_run(rounds):
    """A prompt followed by `rounds` pairs of (assistant tool_use, user tool_result)."""
    messages = [user("Please do the task")]
    for i in range(rounds):
        messages.append(assistant(text(f"step {i}"), use(f"t{i}")))
        messages.append(result(f"t{i}", "output " * 50))
    return messages


def summariser(system, messages, tools):
    assert system == SUMMARY_PROMPT, "the summary request should use the summary prompt"
    return reply("SUMMARY: the user asked for a task and ten steps ran.")


def test_estimate_tokens_uses_about_four_characters_per_token():
    messages = [user("x" * 4000)]
    estimate = estimate_tokens(messages)
    assert 990 <= estimate <= 1030
    assert estimate_tokens(messages, system="y" * 400) - estimate == 100


def test_strip_thinking_removes_only_thinking_blocks():
    messages = [user("hi"),
                assistant(thinking_block("", "s1"), text("hello"), use("t1")),
                {"role": "assistant", "content": [{"type": "redacted_thinking", "data": "xyz"}, text("more")]}]
    stripped = strip_thinking(messages)
    assert stripped[0] == user("hi")
    assert [b["type"] for b in stripped[1]["content"]] == ["text", "tool_use"]
    assert [b["type"] for b in stripped[2]["content"]] == ["text"]


def test_strip_thinking_does_not_change_its_input():
    original = [assistant(thinking_block(), text("hello"))]
    strip_thinking(original)
    assert original[0]["content"][0]["type"] == "thinking"


def test_strip_thinking_never_leaves_a_message_empty():
    stripped = strip_thinking([user("q"), assistant(thinking_block())])
    assert stripped[1]["content"] and stripped[1]["content"][0]["type"] == "text"


def test_find_cut_keeps_recent_messages_and_never_orphans_a_tool_result():
    messages = long_run(10)  # 21 messages
    manager = ContextManager(keep_recent=4)
    cut = manager.find_cut(messages)
    assert cut is not None and 1 <= cut <= len(messages) - 4
    assert not has_tool_result(messages[cut])
    # ...and it is the latest possible place:
    assert all(has_tool_result(messages[i]) for i in range(cut + 1, len(messages) - 4 + 1))


def test_find_cut_gives_none_for_a_short_conversation():
    assert ContextManager(keep_recent=6).find_cut(long_run(1)) is None


def test_compact_summarises_the_old_part_and_keeps_the_recent_part():
    messages = long_run(10)
    model = FunctionModel(summariser)
    manager = ContextManager(keep_recent=4)
    cut = manager.find_cut(messages)
    compacted = manager.compact(messages, model)
    assert compacted[0]["role"] == "user"
    assert SUMMARY_HEADER in compacted[0]["content"] and "SUMMARY:" in compacted[0]["content"]
    assert compacted[1:] == messages[cut:]
    assert manager.compactions == 1
    assert len(model.calls) == 1 and model.calls[0]["tools"] == []
    assert "step 0" in model.calls[0]["messages"][0]["content"]  # the old transcript was sent


def test_a_compacted_history_is_still_a_valid_conversation():
    messages = long_run(10)
    messages[5]["content"].insert(0, thinking_block("", "s5"))
    messages[-2]["content"].insert(0, thinking_block("", "s-last"))
    compacted = ContextManager(keep_recent=3).compact(messages, FunctionModel(summariser))
    assert compacted[0]["role"] == "user"
    for index, message in enumerate(compacted):
        if not isinstance(message["content"], list):
            continue
        assert all(b["type"] not in ("thinking", "redacted_thinking") for b in message["content"])
        for block in message["content"]:
            if block["type"] == "tool_result":  # it must answer a tool_use in the message just before
                previous = compacted[index - 1]
                assert previous["role"] == "assistant"
                assert any(b.get("id") == block["tool_use_id"] for b in previous["content"])


def test_maybe_compact_leaves_small_conversations_alone():
    messages = long_run(2)
    model = ScriptedModel([])
    assert ContextManager(max_tokens=100_000).maybe_compact(messages, model) is messages
    assert model.calls == []


def test_maybe_compact_compacts_and_reports_when_over_budget():
    messages = long_run(10)
    events = []
    compacted = ContextManager(max_tokens=100, keep_recent=4).maybe_compact(
        messages, FunctionModel(summariser), emit=lambda type, **data: events.append({"type": type, **data}))
    assert len(compacted) < len(messages)
    assert events and events[0]["type"] == "compaction"
    assert events[0]["before_tokens"] > events[0]["after_tokens"]


def test_the_agent_compacts_during_a_long_run():
    big = "data " * 400  # about 500 tokens per tool result
    turns = [tool_call("fetch", {}) for _ in range(8)] + [reply("finished")]

    def respond(system, messages, tools):
        if system == SUMMARY_PROMPT:
            return reply("SUMMARY of the earlier work")
        return turns.pop(0)

    model = FunctionModel(respond)
    events = []
    agent = Agent(model, ToolRegistry([make_tool("fetch", lambda: big, read_only=True)]),
                  context=ContextManager(max_tokens=1500, keep_recent=4), on_event=events.append)
    assert agent.run("fetch lots") == "finished"
    assert any(e["type"] == "compaction" for e in events)
    assert SUMMARY_HEADER in str(agent.messages[0]["content"])
    agent_calls = [call for call in model.calls if call["system"] != SUMMARY_PROMPT]
    assert estimate_tokens(agent_calls[-1]["messages"]) < 3000


def test_compaction_reinjects_state_and_counts_its_own_cost():
    manager = ContextManager(keep_recent=4, reinject=lambda: "TODO: [>] write the report")
    compacted = manager.compact(long_run(10), FunctionModel(summariser))
    assert "TODO: [>] write the report" in compacted[0]["content"]
    assert manager.usage.get("input_tokens", 0) > 0 and manager.usage.get("output_tokens", 0) > 0


def test_compaction_keeps_signed_thinking_valid():
    """The fake model signs its thinking blocks like a real one, and rejects a request whose
    history changed before a signed block. Compaction must strip those blocks."""
    turns = [tool_call("fetch", {}) for _ in range(6)] + [reply("finished")]

    def respond(system, messages, tools):
        if system == SUMMARY_PROMPT:
            return reply("SUMMARY of the earlier work")
        return turns.pop(0)

    model = FunctionModel(respond, sign_thinking=True)
    events = []
    agent = Agent(model, ToolRegistry([make_tool("fetch", lambda: "data " * 400, read_only=True)]),
                  context=ContextManager(max_tokens=1500, keep_recent=4), on_event=events.append)
    assert agent.run("fetch lots") == "finished"
    assert any(e["type"] == "compaction" for e in events)
