"""Tools: functions the model can ask the harness to run (steps 2 and 3).

The model never runs anything itself. It writes a request ("call read_file with
path=app.py"), and the harness decides whether and how to run it. A Tool bundles what
the model sees (name, description, input schema) with what the harness runs (a Python
function).
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Callable, Iterable, Iterator


@dataclass
class Tool:
    """A tool the model can call.

    name, description and input_schema are what the MODEL sees, so write them for a
    reader who knows nothing about your code. `function` is what the HARNESS runs: it is
    called with the model's input as keyword arguments and returns a string.
    `read_only` says whether the tool can change anything. Permissions (step 4) and
    parallel execution (step 8) rely on it.
    """

    name: str
    description: str
    input_schema: dict
    function: Callable[..., str]
    read_only: bool = False

    def schema(self) -> dict:
        """Return the tool definition sent to the model.

        It is a dict with exactly three keys: "name", "description" and "input_schema"
        (a JSON Schema object describing the input). The function and read_only flag stay
        in the harness: the model never sees them.
        """
        # >>> step 2: build the definition dict the API expects
        return {"name": self.name, "description": self.description,
                "input_schema": self.input_schema}
        # <<< step 2


class ToolRegistry:
    """A collection of tools, looked up by name."""

    def __init__(self, tools: Iterable[Tool] = ()):
        self._tools: dict[str, Tool] = {}
        for tool in tools:
            self.add(tool)

    def add(self, tool: Tool) -> None:
        """Register a tool. Tool names must be unique."""
        if tool.name in self._tools:
            raise ValueError(f"A tool named {tool.name!r} is already registered")
        self._tools[tool.name] = tool

    def get(self, name: str) -> Tool | None:
        """The tool with this name, or None."""
        return self._tools.get(name)

    def names(self) -> list[str]:
        return list(self._tools)

    def __contains__(self, name: object) -> bool:
        return name in self._tools

    def __iter__(self) -> Iterator[Tool]:
        return iter(self._tools.values())

    def __len__(self) -> int:
        return len(self._tools)

    def schemas(self) -> list[dict]:
        """Return the definitions of all tools (Tool.schema()), in the order they were added."""
        # >>> step 2: one definition per tool, in insertion order
        return [tool.schema() for tool in self._tools.values()]
        # <<< step 2

    def subset(self, names: Iterable[str]) -> "ToolRegistry":
        """A new registry containing only the named tools (unknown names raise KeyError)."""
        return ToolRegistry(self._tools[name] for name in names)

    def read_only(self) -> "ToolRegistry":
        """A new registry containing only the read-only tools."""
        return ToolRegistry(tool for tool in self._tools.values() if tool.read_only)


def truncate(text: str, limit: int = 10_000) -> str:
    """Shorten `text` to about `limit` characters, keeping its start and its end.

    If len(text) <= limit, return text unchanged. Otherwise keep the first limit // 2 and
    the last limit // 2 characters, with a marker line between them that says how many
    characters were cut, for example:

        "...first part...\\n... [12345 characters truncated] ...\\n...last part..."

    Long outputs (test logs, big files) waste context. The beginning and the end are
    usually the useful parts: what ran, and how it ended.
    """
    # >>> step 3: keep the head and the tail, and say how much was cut
    if len(text) <= limit:
        return text
    half = max(limit // 2, 1)
    cut = len(text) - 2 * half
    return f"{text[:half]}\n... [{cut} characters truncated] ...\n{text[-half:]}"
    # <<< step 3
