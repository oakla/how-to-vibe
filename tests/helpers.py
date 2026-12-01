"""Small helpers shared by the tests."""

from __future__ import annotations

import os
import shlex
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
EXAMPLES = REPO / "examples"


def _join(args: list[str]) -> str:
    return subprocess.list2cmdline(args) if os.name == "nt" else shlex.join(args)


def py_cmd(code: str) -> str:
    """A shell command that runs `code` with the current Python, quoted for this OS."""
    return _join([sys.executable, "-c", code])


def py_script(path: Path) -> str:
    """A shell command that runs the Python script at `path`."""
    return _join([sys.executable, str(path)])


def write(path: Path, text: str) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path


def thinking_block(text: str = "", signature: str = "sig-abc") -> dict:
    """A thinking block like the ones real Claude models return."""
    return {"type": "thinking", "thinking": text, "signature": signature}


def make_tool(name, function, read_only=False, schema=None, description=None):
    from mini_agent.tools import Tool
    return Tool(name, description or f"The {name} tool.",
                schema or {"type": "object", "properties": {}}, function, read_only)
