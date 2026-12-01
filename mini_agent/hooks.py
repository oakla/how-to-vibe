"""Step 9: hooks, or deterministic code at fixed points in the loop.

Instructions in a prompt are suggestions: the model usually follows them, sometimes not.
Hooks are code: they run every time, at a fixed point, and can stop things.

    pre_tool_use   before a tool runs. Can block the call (the model is told why).
    post_tool_use  after a tool runs. Can add feedback (e.g. test failures) to its result.
    stop           when the model wants to finish. Can send it back to work.

Hooks can be Python functions or shell commands. Shell command hooks follow the same
convention as Claude Code: the event arrives as JSON on stdin, exit code 0 means fine,
exit code 2 means block (and stderr says why).
"""

from __future__ import annotations

import json
import re
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

EVENTS = ("pre_tool_use", "post_tool_use", "stop")


@dataclass
class HookResult:
    """What a pre_tool_use hook says: block the call or not, and why."""

    block: bool = False
    message: str = ""


class Hooks:
    """A registry of hook handlers, grouped by event.

    Handler signatures:
        pre_tool_use:  handler(tool_name, tool_input) -> HookResult | None
        post_tool_use: handler(tool_name, tool_input, output) -> str | None
        stop:          handler(final_text) -> str | None
    """

    def __init__(self):
        # event -> list of (matcher, handler), in registration order
        self.handlers: dict[str, list[tuple[str, Callable]]] = {event: [] for event in EVENTS}

    def on(self, event: str, handler: Callable, matcher: str = "*") -> None:
        """Register `handler` for `event`. `matcher` is a regular expression that must
        match the whole tool name ("*" means every tool; ignored for "stop")."""
        if event not in self.handlers:
            raise ValueError(f"unknown hook event {event!r}; use one of {', '.join(EVENTS)}")
        self.handlers[event].append((matcher, handler))

    def matching(self, event: str, tool_name: str = "") -> list[Callable]:
        """The handlers registered for `event` whose matcher fits `tool_name`, in order.

        A matcher of "*" or "" matches everything. Any other matcher is a regular
        expression that must match the WHOLE tool name (re.fullmatch), so "edit_file|
        write_file" matches both of those tools but not "read_file". For the "stop" event,
        ignore matchers and return every handler.
        """
        # TODO(step 9): filter the handlers by their matcher
        raise NotImplementedError('Step 9 (Hooks) is not done yet: see docs/steps/09-hooks.md')

    def run_pre_tool_use(self, tool_name: str, tool_input: dict) -> HookResult:
        """Call each matching handler as handler(tool_name, tool_input), in order.

        The first handler that returns a HookResult with block=True wins: return that
        result immediately. Handlers may return None. If nothing blocks, return HookResult().
        """
        # TODO(step 9): first blocking result wins
        raise NotImplementedError('Step 9 (Hooks) is not done yet: see docs/steps/09-hooks.md')

    def run_post_tool_use(self, tool_name: str, tool_input: dict, output: str) -> str:
        """Call each matching handler as handler(tool_name, tool_input, output).

        Collect the non-empty strings they return and join them with newlines. Return ""
        if there are none.
        """
        # TODO(step 9): gather feedback from every matching handler
        raise NotImplementedError('Step 9 (Hooks) is not done yet: see docs/steps/09-hooks.md')

    def run_stop(self, final_text: str) -> str:
        """Call each stop handler as handler(final_text), in order.

        Return the first non-empty string (a reason to keep working), or "" to let the
        agent stop.
        """
        # TODO(step 9): the first reason to continue wins
        raise NotImplementedError('Step 9 (Hooks) is not done yet: see docs/steps/09-hooks.md')


def command_hook(event: str, command: str, cwd: str | Path | None = None,
                 timeout: float = 120) -> Callable:
    """Turn a shell command into a hook handler for `event` (Claude Code style).

    The handler runs `command` with shell=True in `cwd`, writes a JSON object to its
    stdin, and waits at most `timeout` seconds. The JSON has "hook_event_name" (the event,
    the same key Claude Code uses) plus the fields of that event: "tool_name" and
    "tool_input" (both tool events), "tool_output" (post_tool_use) or "final_text" (stop).
    Then it looks at the exit code:
        2           block. pre_tool_use: return HookResult(True, <stderr>).
                    post_tool_use and stop: return <stderr> as the message.
        0 or other  do not block: return HookResult() for pre_tool_use, "" otherwise.
                    (Other codes are errors in the hook itself; they must not stop the
                    agent.) A hook that times out counts as a non-blocking error too.
    If stderr is empty on exit code 2, use a generic message such as "blocked by a hook".
    Raise ValueError for an unknown event.
    """
    # TODO(step 9): run the command with a JSON payload, then map exit code 2 to "block"
    raise NotImplementedError('Step 9 (Hooks) is not done yet: see docs/steps/09-hooks.md')


def load_hooks(config: dict | str | Path, cwd: str | Path | None = None) -> Hooks:
    """Build a Hooks object from a JSON config: a dict, or the path of a JSON file.

        {"pre_tool_use":  [{"matcher": "write_file|edit_file", "command": "python check.py"}],
         "post_tool_use": [{"matcher": "edit_file", "command": "python lint.py"}],
         "stop":          [{"command": "python require_tests_pass.py"}]}

    Register command_hook(event, entry["command"], cwd) for every entry, with the entry's
    "matcher" (default "*"). Raise ValueError for an unknown event name.
    """
    # TODO(step 9): read the config and register one command hook per entry
    raise NotImplementedError('Step 9 (Hooks) is not done yet: see docs/steps/09-hooks.md')
