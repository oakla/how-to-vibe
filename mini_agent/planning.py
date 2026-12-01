"""Step 7: planning and durable state.

Long tasks fail in boring ways: the agent forgets a step, stops halfway and declares
victory, or loses the plan when the context is compacted or the session ends. The fix is
state that lives outside the context window: here a todo list that the model updates
with a tool, that the user can read, that is saved to disk for the next session, and that
the CLI re-injects after compaction.

Be aware that this is scaffolding for weaker models: production harnesses have dropped
in-context todo tools for their newest models. Step 10 shows how to measure whether a
part like this still earns its place.
"""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass
from pathlib import Path

from .tools import Tool

STATUSES = ("pending", "in_progress", "completed")
MARKS = {"completed": "[x]", "in_progress": "[>]", "pending": "[ ]"}


@dataclass
class TodoItem:
    content: str
    status: str = "pending"


class TodoList:
    """The agent's plan: an ordered list of TodoItems."""

    def __init__(self, items: list[TodoItem] | None = None):
        self.items: list[TodoItem] = list(items or [])

    def update(self, todos: list[dict]) -> None:
        """Replace the whole list with `todos`, a list of {"content": ..., "status": ...}.

        Validate everything before changing anything (if a check fails, the old list must
        stay as it was). Raise ValueError if:
          - an item's content is missing or blank (strip it before storing),
          - a status is not one of STATUSES (a missing status means "pending"),
          - more than one item is "in_progress" (one thing at a time keeps the agent focused).
        The model sends the complete list on every update: simple, and hard to get out of
        sync.
        """
        # TODO(step 7): validate every item, then replace the list in one go
        raise NotImplementedError('Step 7 (Planning) is not done yet: see docs/steps/07-planning.md')

    def render(self) -> str:
        """One line per item, using MARKS: "[x] done", "[>] doing now", "[ ] not started".

        Return "(no todos)" if the list is empty.
        """
        # TODO(step 7): one marked line per item
        raise NotImplementedError('Step 7 (Planning) is not done yet: see docs/steps/07-planning.md')

    def all_done(self) -> bool:
        """True if every item is completed. An empty list counts as done."""
        # TODO(step 7):
        raise NotImplementedError('Step 7 (Planning) is not done yet: see docs/steps/07-planning.md')

    def save(self, path: Path) -> None:
        """Write the list to `path` as JSON: [{"content": ..., "status": ...}, ...].

        Create missing parent folders. Use encoding="utf-8".
        """
        # TODO(step 7): dump the items as a JSON list of dicts
        raise NotImplementedError('Step 7 (Planning) is not done yet: see docs/steps/07-planning.md')

    @classmethod
    def load(cls, path: Path) -> "TodoList":
        """Read a list written by save(). Return an empty TodoList if the file does not exist."""
        # TODO(step 7): the reverse of save
        raise NotImplementedError('Step 7 (Planning) is not done yet: see docs/steps/07-planning.md')


TODO_DESCRIPTION = (
    "Create or update your todo list for the current task. Send the COMPLETE list each "
    "time; it replaces the previous one. Use it for any task with three or more steps: "
    "write the steps down first, mark exactly one item in_progress while you work on it, "
    "and mark items completed as soon as they are done (not in a batch at the end). The "
    "user can see the list, so keep items short and concrete.")


def make_todo_tool(todos: TodoList, path: Path | None = None) -> Tool:
    """The "todo_write" tool, which lets the model manage `todos`.

    Its input is {"todos": [{"content": str, "status": str}, ...]}. The function calls
    todos.update(...), then todos.save(path) if a path was given, and returns
    "Todo list updated:\\n" followed by todos.render().
    """

    def todo_write(todos_input: list[dict]) -> str:
        # TODO(step 7): update, save if there is a path, and show the new list
        raise NotImplementedError('Step 7 (Planning) is not done yet: see docs/steps/07-planning.md')

    return Tool(
        "todo_write", TODO_DESCRIPTION,
        {"type": "object", "properties": {"todos": {
            "type": "array",
            "items": {"type": "object", "properties": {
                "content": {"type": "string", "description": "What to do, in a few words"},
                "status": {"type": "string", "enum": list(STATUSES)}},
                "required": ["content", "status"]}}},
         "required": ["todos"]},
        lambda todos: todo_write(todos),
        # read_only: it changes the harness's own notes, never the user's files, so it is
        # allowed without asking and also works in plan mode (planning is the point there).
        read_only=True)
