"""Step 1: messages in, message out.

The simplest possible harness: a list of messages that you own, send to the model in
full every time, and extend with the model's reply. No tools yet.

Try it once step 1 passes:
    python -m mini_agent.chat                 talk to Claude (needs an API key)
    python -m mini_agent.chat --model human   you play the model
"""

from __future__ import annotations

import argparse
import json


def text_of(content: str | list[dict]) -> str:
    """Return the text in a message's content.

    `content` is either a plain string or a list of content blocks (dicts with a "type").
    For a string, return it unchanged. For a list, join the "text" of every block whose
    type is "text", separated by newlines, and ignore every other kind of block
    ("tool_use", "thinking", and any type you have never heard of).

    >>> text_of([{"type": "text", "text": "Hello"}, {"type": "thinking", "thinking": ""},
    ...          {"type": "text", "text": "world"}])
    'Hello\\nworld'
    """
    # >>> step 1: return strings as they are; otherwise join the text of the "text" blocks
    if isinstance(content, str):
        return content
    return "\n".join(block["text"] for block in content if block.get("type") == "text")
    # <<< step 1


class Chat:
    """A multi-turn conversation with a model, and nothing else."""

    def __init__(self, model, system: str = "You are a helpful assistant."):
        self.model = model
        self.system = system
        self.messages: list[dict] = []

    def send(self, text: str) -> str:
        """Send one user message and return the text of the model's reply.

        1. Append {"role": "user", "content": text} to self.messages.
        2. Call self.model.complete(system=self.system, messages=self.messages, tools=[]).
           The model is stateless: it knows only what you send, so send everything.
        3. Append {"role": "assistant", "content": response["content"]} to self.messages.
           Store the content list exactly as you received it, including blocks you do not
           use (real models return "thinking" blocks that must be sent back unchanged).
        4. Return text_of(response["content"]).
        """
        # >>> step 1: record the user message, call the model with the whole history, record the reply
        self.messages.append({"role": "user", "content": text})
        response = self.model.complete(system=self.system, messages=self.messages, tools=[])
        self.messages.append({"role": "assistant", "content": response["content"]})
        return text_of(response["content"])
        # <<< step 1

    def reset(self) -> None:
        """Forget the conversation. (The model has nothing to forget: it never knew.)"""
        # >>> step 1: start again with an empty history
        self.messages = []
        # <<< step 1


def main(argv: list[str] | None = None) -> None:
    """A tiny chat REPL. Commands: /history, /reset, /quit."""
    from .models import make_model, resolve_model_name

    parser = argparse.ArgumentParser(prog="python -m mini_agent.chat",
                                     description="Chat with a model (no tools).")
    parser.add_argument("--model", default="auto",
                        help="auto (default: Claude if you have an API key, otherwise you play the "
                             "model), anthropic, openai (any OpenAI-compatible server), or human")
    parser.add_argument("--system", default="You are a helpful assistant.",
                        help="the system prompt")
    args = parser.parse_args(argv)

    name, message = resolve_model_name(args.model)
    if message:
        print(message + "\n")
    try:
        chat = Chat(make_model(name), system=args.system)
    except RuntimeError as exc:
        print(f"Could not start: {exc}")
        return
    print("Chatting with no tools. Commands: /history, /reset, /quit")
    if name == "human":
        print("You play both parts: type a user message, then answer it as the model. Watch what "
              "the model receives each time.")
    while True:
        try:
            line = input("\nyou > ").strip()
        except (EOFError, KeyboardInterrupt):
            print()
            return
        if not line:
            continue
        if line == "/quit":
            return
        if line == "/history":
            print(json.dumps(chat.messages, indent=2, default=str))
            continue
        if line == "/reset":
            chat.reset()
            print("(history cleared)")
            continue
        try:
            print(f"\nassistant > {chat.send(line)}")
        except NotImplementedError as exc:
            print(f"Not implemented yet: {exc}")
            return
        except Exception as exc:  # show API and network errors without a traceback
            chat.messages.pop()  # forget the message that failed, so you can try again
            print(f"Error: {type(exc).__name__}: {exc}")
            if "auth" in f"{type(exc).__name__} {exc}".lower():
                print("No usable API key. Try --model human, or see docs/00-start-here.md.")


if __name__ == "__main__":
    main()
