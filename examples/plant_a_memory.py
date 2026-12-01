#!/usr/bin/env python3
"""Step 1 experiment: put words in the model's mouth.

The model has no memory. Everything it "remembers" comes from the messages the harness
sends. So if the history says the assistant said something, the model treats it as true,
even though it never said it. This script builds such a history from scratch and asks a
follow-up question, using your own Chat class from step 1.

Run it from the repository root once step 1 passes:
    python examples/plant_a_memory.py                  (you play the model: free)
    python examples/plant_a_memory.py --model anthropic (Claude: needs an API key)

The planted turn is appended as a brand-new history, so nothing earlier is edited. Editing
a turn the model really wrote is a different matter (see step 5: real models sign their
thinking with the conversation that produced it).
"""

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from mini_agent.chat import Chat  # noqa: E402
from mini_agent.models import make_model, resolve_model_name  # noqa: E402

PLANTED = [
    {"role": "user", "content": "Hi! I'm Sam."},
    {"role": "assistant", "content": [{"type": "text", "text": (
        "Nice to meet you, Sam! And congratulations again on being elected captain of the "
        "university sailing club. I remember you said your boat is called the Unsinkable II.")}]},
]


def main() -> None:
    parser = argparse.ArgumentParser(description="Plant a false memory in a conversation.")
    parser.add_argument("--model", default="human", help="human (default), anthropic or openai")
    args = parser.parse_args()
    name, message = resolve_model_name(args.model)
    if message:
        print(message + "\n")
    chat = Chat(make_model(name))
    chat.messages = [dict(m) for m in PLANTED]  # a history the model never produced
    print("The history now claims the assistant said this (it never did):")
    print("  " + PLANTED[1]["content"][0]["text"] + "\n")
    question = "What do you remember about me, and what's my boat called?"
    print(f"you > {question}")
    print(f"\nassistant > {chat.send(question)}")
    print("\nThe model answered from a history it did not write. The harness owns the history.")


if __name__ == "__main__":
    main()
