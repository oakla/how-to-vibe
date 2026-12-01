"""Printing agent events in a terminal, and asking the human for approval (provided).

The agent loop knows nothing about terminals: it emits events (see Agent.emit), and this
listener turns them into readable output. A web UI or an IDE plugin would subscribe to
the same events.
"""

from __future__ import annotations

import json
import os
import sys
import threading
from typing import Callable, TextIO

# US dollars per million tokens: (input, output, cache read). Prices change: check the
# current price list before relying on these. Cache writes cost about 1.25x the input price.
PRICES_PER_MILLION = {
    "claude-fable-5-2": (8.00, 40.00, 0.20),
    "claude-opus-5-5": (4.00, 20.00, 0.20),
    "claude-sonnet-5-5": (2.00, 10.00, 0.10),
    "claude-haiku-5-5": (0.10, 0.50, 0.01),
}


def estimate_cost(model: str, usage: dict) -> float | None:
    """A rough cost estimate in US dollars for the tokens in `usage`, or None if the model
    is not in PRICES_PER_MILLION."""
    prices = PRICES_PER_MILLION.get(model)
    if prices is None:
        return None
    input_price, output_price, cache_read_price = prices
    total = (usage.get("input_tokens", 0) * input_price
             + usage.get("cache_read_input_tokens", 0) * cache_read_price
             + usage.get("cache_creation_input_tokens", 0) * input_price * 1.25
             + usage.get("output_tokens", 0) * output_price)
    return total / 1_000_000


class ConsoleUI:
    """An event listener that prints what the agent is doing."""

    COLORS = {"dim": "2", "bold": "1", "red": "31", "green": "32", "yellow": "33",
              "blue": "34", "magenta": "35", "cyan": "36"}

    def __init__(self, stream: TextIO = sys.stdout, input_fn: Callable[[str], str] = input,
                 color: bool | None = None, show_thinking: bool = True, result_lines: int = 6):
        self.stream = stream
        self.input_fn = input_fn
        if color is None:
            color = hasattr(stream, "isatty") and stream.isatty() and "NO_COLOR" not in os.environ
            if color and os.name == "nt":
                os.system("")  # switches on ANSI colour codes in the Windows console
        self.color = color
        self.show_thinking = show_thinking
        self.result_lines = result_lines
        self._lock = threading.Lock()

    def paint(self, text: str, *styles: str) -> str:
        if not self.color or not styles:
            return text
        codes = ";".join(self.COLORS[s] for s in styles)
        return f"\033[{codes}m{text}\033[0m"

    def print(self, text: str = "") -> None:
        with self._lock:
            print(text, file=self.stream, flush=True)

    def __call__(self, event: dict) -> None:
        indent = "    " if event.get("agent") else ""
        prefix = self.paint(f"[{event['agent']}] ", "magenta") if event.get("agent") else ""
        kind = event["type"]
        if kind == "assistant_text":
            self.print(indent + prefix + event["text"])
        elif kind == "thinking" and self.show_thinking:
            first_lines = "\n".join(event["text"].strip().splitlines()[:4])
            self.print(indent + prefix + self.paint(f"(thinking) {first_lines}", "dim"))
        elif kind == "tool_call":
            arguments = json.dumps(event.get("input", {}), ensure_ascii=False)
            if len(arguments) > 160:
                arguments = arguments[:160] + "...}"
            self.print(indent + prefix + self.paint(f"-> {event['name']} {arguments}", "cyan"))
        elif kind == "tool_result":
            lines = str(event.get("content", "")).splitlines() or [""]
            shown = "\n".join(indent + "   " + line[:200] for line in lines[:self.result_lines])
            more = f"\n{indent}   ... ({len(lines) - self.result_lines} more lines)" if len(lines) > self.result_lines else ""
            style = "red" if event.get("is_error") else "dim"
            self.print(self.paint(shown + more, style))
        elif kind == "compaction":
            self.print(self.paint(f"[context compacted: about {event['before_tokens']:,} -> "
                                  f"{event['after_tokens']:,} tokens]", "yellow"))
        elif kind == "hook_continue":
            self.print(self.paint(f"[stop hook sent the agent back to work: {event['reason']}]", "yellow"))
        elif kind == "turn_limit":
            self.print(self.paint(f"[turn limit of {event['max_turns']} reached]", "yellow"))

    def approve(self, tool, tool_input: dict, reason: str) -> bool | str:
        """Ask the human. Returns True, False, or "always" (allow similar calls this session)."""
        with self._lock:
            print(self.paint(f"\nPermission needed: {tool.name}", "yellow", "bold"), file=self.stream)
            print(self.paint(f"  why: {reason}", "yellow"), file=self.stream)
            for key, value in tool_input.items():
                text = value if isinstance(value, str) else json.dumps(value)
                if len(text) > 600:
                    text = text[:600] + f"... ({len(text) - 600} more characters)"
                lines = text.splitlines() or [""]
                print(f"  {key}: {lines[0]}", file=self.stream)
                for line in lines[1:]:
                    print(f"  {' ' * len(key)}  {line}", file=self.stream)
            scope = "this exact command" if tool.name == "run_command" else f"every {tool.name} call"
            while True:
                answer = self.input_fn(f"Allow? [y]es / [n]o / [a]lways ({scope}, this session) > ").strip().lower()
                if answer in ("y", "yes"):
                    return True
                if answer in ("n", "no", ""):
                    return False
                if answer in ("a", "always"):
                    return "always"
