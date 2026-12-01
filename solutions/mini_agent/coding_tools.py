"""Step 3: tools that let an agent work on code: read, write, edit, list, search, run.

Every path the model gives us goes through Workspace.resolve, which keeps the agent
inside one folder. Every tool returns a string for the model to read. When something
goes wrong, a tool raises an exception with a helpful message: the agent turns it into
an error result, and the model gets a chance to fix its next call.
"""

from __future__ import annotations

import os
import re
import signal
import subprocess
import sys
from functools import partial
from pathlib import Path

from .permissions import safe_env
from .tools import Tool, truncate

# Folders that are never worth showing to the model.
IGNORED_DIRS = {".git", "__pycache__", "node_modules", ".venv", "venv", ".pytest_cache",
                ".mypy_cache", ".ruff_cache", ".tox", ".idea", "dist", "build"}


class Workspace:
    """The folder the file tools are confined to.

    This is path confinement for read_file, write_file and edit_file. It is NOT a sandbox:
    run_command can still reach anything your user account can. Step 4 adds guard rails,
    and real sandboxes (containers, OS sandboxes) are discussed there.
    """

    def __init__(self, root: str | Path):
        self.root = Path(root).resolve()

    def resolve(self, path: str) -> Path:
        """Turn a path from the model into an absolute path inside the workspace.

        Relative paths are relative to the workspace root. Resolve the result (this
        removes ".." parts and follows symlinks; Path.resolve does both), then raise
        PermissionError if it lies outside the root. The root itself is allowed.
        Absolute paths are fine if they point inside the workspace.
        """
        # >>> step 3: join with the root, resolve, and refuse anything outside it
        candidate = (self.root / path).resolve()
        if candidate != self.root and self.root not in candidate.parents:
            raise PermissionError(f"{path!r} is outside the workspace ({self.root})")
        return candidate
        # <<< step 3

    def relative(self, path: Path) -> str:
        """`path` relative to the workspace root, with forward slashes (for messages)."""
        try:
            rel = Path(path).relative_to(self.root).as_posix()
        except ValueError:
            return str(path)
        return rel or "."


def read_file(ws: Workspace, path: str, start_line: int = 1, max_lines: int = 400) -> str:
    """Return part of a text file with line numbers, like `cat -n`.

    Format every shown line as f"{number:>6}\\t{text}" (numbers start at 1) and join them
    with newlines. Show at most `max_lines` lines, starting at `start_line`.
    - If lines after the window were left out, add a final line such as
      "... (showing lines 1-400 of 1250; call read_file with start_line=401 to see more)".
    - An empty file returns "(empty file)".
    - If start_line is past the end, return a message saying how many lines the file has.
    - Raise FileNotFoundError if the file does not exist, and IsADirectoryError if the
      path is a folder.
    Read with encoding="utf-8" and errors="replace".
    """
    # >>> step 3: resolve, check, read, number the lines, show one window, add the note
    target = ws.resolve(path)
    if target.is_dir():
        raise IsADirectoryError(f"{path} is a folder; use list_files to see what is in it")
    if not target.is_file():
        raise FileNotFoundError(f"No such file: {path}")
    lines = target.read_text(encoding="utf-8", errors="replace").splitlines()
    if not lines:
        return "(empty file)"
    start = max(int(start_line), 1)
    if start > len(lines):
        return f"(the file has only {len(lines)} lines)"
    end = min(start - 1 + max(int(max_lines), 1), len(lines))
    shown = "\n".join(f"{number:>6}\t{lines[number - 1]}" for number in range(start, end + 1))
    if end < len(lines):
        shown += (f"\n... (showing lines {start}-{end} of {len(lines)}; "
                  f"call read_file with start_line={end + 1} to see more)")
    return shown
    # <<< step 3


def write_file(ws: Workspace, path: str, content: str) -> str:
    """Create or overwrite a file, creating any missing parent folders.

    Write with encoding="utf-8". Return a short confirmation that names the file, for
    example "Wrote 120 characters to src/app.py".
    """
    # >>> step 3: resolve, make the parent folders, write, confirm
    target = ws.resolve(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(content, encoding="utf-8", newline="")
    return f"Wrote {len(content)} characters to {ws.relative(target)}"
    # <<< step 3


def edit_file(ws: Workspace, path: str, old_text: str, new_text: str) -> str:
    """Replace exactly one occurrence of `old_text` in a file with `new_text`.

    - Raise FileNotFoundError if the file does not exist.
    - Raise ValueError if old_text is empty.
    - Raise ValueError if old_text does not occur. Say so, and tell the model to read the
      file and copy the text exactly, including indentation and whitespace.
    - Raise ValueError if old_text occurs more than once. Say how many times, and ask
      for more surrounding lines so that it matches only once.
    Return a confirmation such as "Edited src/app.py".
    """
    # >>> step 3: check the match count, replace once, write, confirm
    target = ws.resolve(path)
    if not target.is_file():
        raise FileNotFoundError(f"No such file: {path}")
    if not old_text:
        raise ValueError("old_text is empty. To create or overwrite a file, use write_file.")
    text = target.read_text(encoding="utf-8")
    count = text.count(old_text)
    if count == 0:
        raise ValueError(f"old_text was not found in {path}. Read the file and copy the text "
                         "exactly, including indentation and whitespace.")
    if count > 1:
        raise ValueError(f"old_text appears {count} times in {path}. Include more surrounding "
                         "lines so that it matches exactly once.")
    target.write_text(text.replace(old_text, new_text, 1), encoding="utf-8", newline="")
    return f"Edited {ws.relative(target)}"
    # <<< step 3


def list_files(ws: Workspace, path: str = ".", max_entries: int = 200) -> str:
    """List the files under a folder, recursively. (Provided: read it, you do not need to write it.)

    Return one path per line, relative to the workspace root, with forward slashes,
    sorted alphabetically. List files only (no folder lines). Skip everything inside
    folders named in IGNORED_DIRS. After `max_entries` files, stop and add a final line
    such as "... and 37 more files". Return "(no files)" if there are none.
    Raise FileNotFoundError if the folder does not exist, NotADirectoryError if it is a file.
    """
    base = ws.resolve(path)
    if not base.exists():
        raise FileNotFoundError(f"No such folder: {path}")
    if not base.is_dir():
        raise NotADirectoryError(f"{path} is a file; use read_file to read it")
    found = []
    for folder, dirnames, filenames in os.walk(base):
        dirnames[:] = [d for d in dirnames if d not in IGNORED_DIRS]
        for name in filenames:
            found.append(ws.relative(Path(folder) / name))
    if not found:
        return "(no files)"
    found.sort()
    shown = found[:max_entries]
    if len(found) > max_entries:
        shown.append(f"... and {len(found) - max_entries} more files")
    return "\n".join(shown)


def search(ws: Workspace, pattern: str, path: str = ".", max_results: int = 100) -> str:
    """Search text files for a regular expression, like `grep -rn`. (Provided: read it.)

    `path` may be a folder (searched recursively, skipping IGNORED_DIRS) or one file.
    Return one line per matching line: "relative/path.py:LINE: text", with the text
    stripped and cut to 200 characters, files in sorted order. Skip files that are not
    valid UTF-8 text. After `max_results` matches, stop and add a final line
    "... (stopped after N matches)". Return "No matches found." if nothing matched.
    Raise ValueError if the pattern is not a valid regular expression.
    """
    try:
        regex = re.compile(pattern)
    except re.error as exc:
        raise ValueError(f"Invalid regular expression {pattern!r}: {exc}") from None
    base = ws.resolve(path)
    if not base.exists():
        raise FileNotFoundError(f"No such file or folder: {path}")
    if base.is_file():
        files = [base]
    else:
        files = []
        for folder, dirnames, filenames in os.walk(base):
            dirnames[:] = [d for d in dirnames if d not in IGNORED_DIRS]
            files.extend(Path(folder) / name for name in filenames)
        files.sort(key=lambda p: ws.relative(p))
    matches: list[str] = []
    for file in files:
        try:
            text = file.read_text(encoding="utf-8")
        except (UnicodeDecodeError, OSError):
            continue
        for number, line in enumerate(text.splitlines(), start=1):
            if regex.search(line):
                if len(matches) == max_results:
                    matches.append(f"... (stopped after {max_results} matches)")
                    return "\n".join(matches)
                matches.append(f"{ws.relative(file)}:{number}: {line.strip()[:200]}")
    return "\n".join(matches) if matches else "No matches found."


def _run_shell(command: str, cwd: Path, timeout: float,
               env: dict[str, str] | None = None) -> tuple[int | None, str, str]:
    """Run `command` in a shell and return (exit_code, stdout, stderr).

    exit_code is None if the command timed out (it is then killed, with any processes it
    started). stdin is closed, so a command that waits for keyboard input fails instead
    of hanging forever. Provided for you: process management is not the point of step 3.
    """
    env = dict(os.environ if env is None else env)
    # Put this Python first on PATH, so "python" in a command means the same interpreter
    # (and virtual environment) that runs the agent, on every operating system.
    env["PATH"] = str(Path(sys.executable).parent) + os.pathsep + env.get("PATH", "")
    process = subprocess.Popen(
        command, shell=True, cwd=cwd, env=env, text=True, encoding="utf-8", errors="replace",
        stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
        start_new_session=(os.name != "nt"))
    try:
        stdout, stderr = process.communicate(timeout=timeout)
        return process.returncode, stdout, stderr
    except subprocess.TimeoutExpired:
        if os.name == "nt":
            subprocess.run(["taskkill", "/F", "/T", "/PID", str(process.pid)],
                           capture_output=True)
        else:
            try:
                os.killpg(process.pid, signal.SIGKILL)
            except (ProcessLookupError, PermissionError):
                pass
        stdout, stderr = process.communicate()
        return None, stdout, stderr


def run_command(ws: Workspace, command: str, timeout: float = 60) -> str:
    """Run a shell command in the workspace folder and report what happened.

    Use the provided helper: exit_code, stdout, stderr = _run_shell(command, ws.root,
    timeout, env). Return text that starts with a line "exit code: N", followed by the
    output under the labels "stdout:" and "stderr:" (leave out an empty one; if both are
    empty, say "(no output)"). If exit_code is None the command timed out: say so clearly,
    including the timeout, and still show any output it produced. Truncate the whole
    report to 20,000 characters with truncate().
    Step 4 adds one line: pass env=safe_env(os.environ) so commands cannot read secrets.
    """
    # >>> step 3: run it with _run_shell, then report the exit code and the output
    env = None
    # >>> step 4 (insert): give the command an environment without secrets (API keys, tokens)
    env = safe_env(os.environ)
    # <<< step 4
    exit_code, stdout, stderr = _run_shell(command, ws.root, timeout, env)
    if exit_code is None:
        parts = [f"exit code: none (timed out after {timeout} seconds and was stopped)"]
    else:
        parts = [f"exit code: {exit_code}"]
    if stdout.strip():
        parts.append("stdout:\n" + stdout.rstrip())
    if stderr.strip():
        parts.append("stderr:\n" + stderr.rstrip())
    if not stdout.strip() and not stderr.strip():
        parts.append("(no output)")
    return truncate("\n".join(parts), 20_000)
    # <<< step 3


# --------------------------------------------------------------------------------------
# What the model sees. The descriptions matter as much as the code: they are the only
# documentation the model gets. (Provided; improving them is an exercise in lesson 3.)
# --------------------------------------------------------------------------------------

READ_FILE_DESCRIPTION = (
    "Read a text file from the workspace. Returns its lines prefixed with line numbers "
    "(the numbers are for reference and are not part of the file). Long files come in "
    "windows of max_lines lines; use start_line to read further. Read the relevant part "
    "of a file before editing it.")
WRITE_FILE_DESCRIPTION = (
    "Create a new file, or replace an existing file completely, with the given content. "
    "Missing folders are created. For a small change to an existing file, use edit_file "
    "instead, so you do not have to repeat the whole file. Very long replies can be cut "
    "off, so build big files up in several smaller steps.")
EDIT_FILE_DESCRIPTION = (
    "Replace one exact piece of text in an existing file. old_text must match the file "
    "exactly (including indentation and line breaks) and must occur exactly once, so "
    "include a few surrounding lines if needed. Read the file first so you copy the text "
    "precisely.")
LIST_FILES_DESCRIPTION = (
    "List the files under a folder in the workspace (recursively), one path per line. "
    "Use this to get your bearings in an unfamiliar project.")
SEARCH_DESCRIPTION = (
    "Search the text files in the workspace for a regular expression (like grep -rn). "
    "Returns matching lines as path:line: text. Use it to find where something is "
    "defined or used, instead of reading every file.")
SHELL_NAME = "cmd.exe (Windows)" if os.name == "nt" else "/bin/sh"
RUN_COMMAND_DESCRIPTION = (
    "Run a shell command in the workspace folder, for example to run tests or a script. "
    f"Commands run in {SHELL_NAME}. Returns the exit code, stdout and stderr. Commands "
    "cannot read from the keyboard, and they are stopped after the timeout. Prefer quick, "
    "non-interactive commands such as `python -m pytest -q`.")


def make_coding_tools(ws: Workspace, *, command_timeout: float = 60) -> list[Tool]:
    """The six coding tools, bound to one workspace."""

    def run(command: str, timeout: float = command_timeout) -> str:
        return run_command(ws, command, timeout=min(float(timeout), 600))

    path_property = {"type": "string", "description": "Path relative to the workspace root"}
    return [
        Tool("read_file", READ_FILE_DESCRIPTION,
             {"type": "object", "properties": {
                 "path": path_property,
                 "start_line": {"type": "integer", "description": "First line to show (default 1)"},
                 "max_lines": {"type": "integer", "description": "How many lines to show (default 400)"}},
              "required": ["path"]},
             partial(read_file, ws), read_only=True),
        Tool("write_file", WRITE_FILE_DESCRIPTION,
             {"type": "object", "properties": {
                 "path": path_property,
                 "content": {"type": "string", "description": "The complete new content of the file"}},
              "required": ["path", "content"]},
             partial(write_file, ws)),
        Tool("edit_file", EDIT_FILE_DESCRIPTION,
             {"type": "object", "properties": {
                 "path": path_property,
                 "old_text": {"type": "string", "description": "Exact text to replace (must occur once)"},
                 "new_text": {"type": "string", "description": "Replacement text"}},
              "required": ["path", "old_text", "new_text"]},
             partial(edit_file, ws)),
        Tool("list_files", LIST_FILES_DESCRIPTION,
             {"type": "object", "properties": {
                 "path": {"type": "string", "description": "Folder to list (default: the workspace root)"}}},
             partial(list_files, ws), read_only=True),
        Tool("search", SEARCH_DESCRIPTION,
             {"type": "object", "properties": {
                 "pattern": {"type": "string", "description": "A Python regular expression"},
                 "path": {"type": "string", "description": "Folder or file to search (default: everything)"}},
              "required": ["pattern"]},
             partial(search, ws), read_only=True),
        Tool("run_command", RUN_COMMAND_DESCRIPTION,
             {"type": "object", "properties": {
                 "command": {"type": "string", "description": "The shell command to run"},
                 "timeout": {"type": "number", "description": f"Seconds before it is stopped (default {command_timeout:g})"}},
              "required": ["command"]},
             run),
    ]
