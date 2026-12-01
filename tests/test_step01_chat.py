"""Step 1: messages in, message out (mini_agent/chat.py)."""

from helpers import thinking_block
from mini_agent.chat import Chat, text_of
from mini_agent.models import ScriptedModel


def test_text_of_returns_a_plain_string_unchanged():
    assert text_of("hello") == "hello"


def test_text_of_joins_text_blocks_with_newlines():
    content = [{"type": "text", "text": "Hello"}, {"type": "text", "text": "world"}]
    assert text_of(content) == "Hello\nworld"


def test_text_of_ignores_every_other_kind_of_block():
    content = [
        thinking_block("private reasoning"),
        {"type": "text", "text": "Answer"},
        {"type": "tool_use", "id": "t1", "name": "read_file", "input": {}},
        {"type": "a_block_type_from_the_future", "data": 1},
    ]
    assert text_of(content) == "Answer"


def test_text_of_an_empty_list_is_an_empty_string():
    assert text_of([]) == ""


def test_send_returns_the_text_of_the_reply():
    chat = Chat(ScriptedModel(["Hi there!"]))
    assert chat.send("Hello") == "Hi there!"


def test_send_passes_the_system_prompt_and_no_tools():
    model = ScriptedModel(["ok"])
    Chat(model, system="Be brief.").send("Hello")
    call = model.calls[0]
    assert call["system"] == "Be brief."
    assert call["tools"] == []
    assert call["messages"] == [{"role": "user", "content": "Hello"}]


def test_the_whole_history_is_sent_every_time():
    model = ScriptedModel(["Nice to meet you, Sam.", "Your name is Sam."])
    chat = Chat(model)
    chat.send("My name is Sam.")
    assert chat.send("What is my name?") == "Your name is Sam."
    second = model.calls[1]["messages"]
    assert [m["role"] for m in second] == ["user", "assistant", "user"]
    assert second[0]["content"] == "My name is Sam."
    assert text_of(second[1]["content"]) == "Nice to meet you, Sam."
    assert second[2]["content"] == "What is my name?"


def test_the_reply_is_stored_exactly_as_received():
    blocks = [thinking_block("", "sig-123"), {"type": "text", "text": "Hello!"}]
    model = ScriptedModel([{"content": blocks, "stop_reason": "end_turn"}, "Hello again."])
    chat = Chat(model)
    assert chat.send("Hi") == "Hello!"
    assert chat.messages[1] == {"role": "assistant", "content": blocks}
    chat.send("Hi again")
    # The thinking block goes back to the model unchanged, signature and all.
    assert model.calls[1]["messages"][1]["content"] == blocks


def test_reset_forgets_the_conversation():
    model = ScriptedModel(["one", "two"])
    chat = Chat(model)
    chat.send("first")
    chat.reset()
    assert chat.messages == []
    chat.send("second")
    assert model.calls[1]["messages"] == [{"role": "user", "content": "second"}]
