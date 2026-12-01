"""Step 8: sub-agents, or delegating work to a fresh context.

A sub-agent is just another Agent with its own, empty message history. The parent
calls it through a tool named "task": the sub-agent works through as many turns as it
needs, and the parent only ever sees its final report. That keeps the parent's context
small (all the reading happens elsewhere) and lets several sub-agents work in parallel.
"""

from __future__ import annotations

import threading
from typing import Callable

from .agent import Agent, Approver
from .tools import Tool, ToolRegistry

SUBAGENT_SYSTEM = (
    "You are a sub-agent. Another agent has given you one self-contained task. Do it with "
    "your tools, then reply with a concise final report: what you found or did, with file "
    "paths, line numbers and key facts. Your final message is the only thing the other "
    "agent will see, so make it complete. Do not ask questions; nobody can answer them.")

TASK_DESCRIPTION = (
    "Delegate a self-contained task to a sub-agent that starts with a fresh, empty context "
    "and its own tools. Use it for research that would otherwise fill your context "
    "(searching a codebase, reading many files), or to do several independent tasks in "
    "parallel by calling it more than once in the same turn. The sub-agent cannot see this "
    "conversation, so the prompt must contain everything it needs: the goal, relevant "
    "paths, and what to report back. You receive only its final report.")

TASK_SCHEMA = {
    "type": "object",
    "properties": {
        "description": {"type": "string", "description": "A short label, 3-6 words"},
        "prompt": {"type": "string", "description": "The complete task for the sub-agent"},
    },
    "required": ["description", "prompt"],
}


def make_task_tool(model, tools: ToolRegistry, *, system: str = SUBAGENT_SYSTEM,
                   max_turns: int = 20, permissions=None, approver: Approver | None = None,
                   hooks=None, usage: dict | None = None,
                   on_event: Callable[[dict], None] | None = None) -> Tool:
    """Build the "task" tool (input: description, prompt) that runs a sub-agent.

    - Raise ValueError if `tools` contains a tool named "task": sub-agents must not
      start sub-agents of their own (that way lies runaway recursion and cost).
    - The tool's function creates a NEW Agent each time it is called, with the given
      model, tools, system prompt, permissions, approver, hooks and max_turns, runs it on
      the prompt, and returns the sub-agent's final answer. (Passing the hooks on matters:
      otherwise delegating would be a way round them.)
    - If a `usage` dict is given (normally the parent agent's usage), add every number in
      the sub-agent's usage to it after the run, so the parent's totals show what
      delegation really cost. Sub-agents can run in parallel, so do this under a lock.
    - Forward the sub-agent's events to `on_event` (if given), each with an extra key
      "agent" set to the description, so a UI can show them indented under the parent.
    - Make the tool read_only only if every tool the sub-agent has is read_only. (Then
      several task calls in one turn can run in parallel, in step 8's second part.)
    Use TASK_DESCRIPTION and TASK_SCHEMA for the Tool.
    """
    # >>> step 8: refuse recursion, then build a tool whose function runs a fresh Agent
    if "task" in tools:
        raise ValueError("a sub-agent must not have the task tool (no recursive delegation)")
    lock = threading.Lock()

    def task(description: str, prompt: str) -> str:
        def forward(event: dict) -> None:
            if on_event is not None:
                on_event({**event, "agent": description})

        sub_agent = Agent(model, tools, system, permissions=permissions, approver=approver,
                          hooks=hooks, max_turns=max_turns, on_event=forward)
        try:
            return sub_agent.run(prompt)
        finally:
            if usage is not None:
                with lock:
                    for key, value in sub_agent.usage.items():
                        usage[key] = usage.get(key, 0) + value

    return Tool("task", TASK_DESCRIPTION, TASK_SCHEMA, task,
                read_only=all(tool.read_only for tool in tools))
    # <<< step 8
