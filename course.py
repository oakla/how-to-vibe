#!/usr/bin/env python3
"""The course helper. Run `python course.py` to check your setup and see how far you have got.

Commands for learners:
  python course.py                   check your setup, then show your progress (same as "start")
  python course.py progress          which steps pass their tests, and what your agent can do
  python course.py test N            run the tests for step N and show the first failure only
                                     (--all shows every failure; other options go to pytest,
                                     for example: python course.py test 3 -k read_file)
  python course.py peek N            print the reference solution for step N only
  python course.py restore N         make mini_agent/ match checkpoint N: steps 1 to N solved,
                                     later steps still to do (your current mini_agent/ is
                                     backed up to .backups/ first)
  python course.py restore N --only FILE
                                     the same for one module only, for example:
                                     python course.py restore 5 --only context.py
  python course.py demo              play the model inside the finished agent, in a temporary
                                     folder (add --watch to see a script play the model
                                     instead; options after -- go to mini_agent, for example:
                                     python course.py demo -- --compact-at 3000)
  python course.py practice [DIR]    copy the practice project, practice/fairshare, to DIR as
                                     its own git repository (default: a folder called
                                     fairshare-practice next to this repository)
  python course.py playground        create playground/, the agent's practice folder
                                     (add --reset to start it again from scratch)

Commands for maintainers:
  python course.py build N --out DIR   write checkpoint N to DIR/mini_agent
  python course.py regen               regenerate mini_agent/ (checkpoint 0, with the tutor
                                       files AGENTS.md and CLAUDE.md) from solutions/, and
                                       record the test checksums in tests/.checksums.json
  python course.py verify              check the markers, the starter, every checkpoint
                                       against every test, the test checksums and the
                                       writing style

How it works: solutions/mini_agent/ is the complete agent. Code that learners write is
marked inside function bodies with lines like "# >>> step 4: hint" ... "# <<< step 4".
A checkpoint keeps the marked code of the steps up to N and replaces the rest with TODO
comments (and NotImplementedError where a whole function body is missing). Whenever this
script writes mini_agent/, it also writes AGENTS.md and CLAUDE.md there: tutor-mode
instructions for any coding agent the learner asks for help. tests/.checksums.json holds a
SHA-256 of every test file, so that start, progress and test can warn about edited tests.
"""

from __future__ import annotations

import argparse
import datetime
import hashlib
import importlib.util
import json
import os
import platform
import re
import shutil
import socket
import subprocess
import sys
import tempfile
import textwrap
import urllib.parse
import xml.etree.ElementTree as ElementTree
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SOLUTION = ROOT / "solutions" / "mini_agent"
WORKSPACE = ROOT / "mini_agent"
TESTS = ROOT / "tests"
CHECKSUMS = TESTS / ".checksums.json"
PLAYGROUND_TEMPLATE = ROOT / "examples" / "playground"
PRACTICE_PROJECT = ROOT / "practice" / "fairshare"
LAST_STEP = 11
NEEDED_PYTHON = (3, 10)
NEEDED_ANTHROPIC = (2, 13)  # keep in step with requirements-live.txt
DEFAULT_OPENAI_BASE_URL = "http://localhost:11434/v1"  # the same default as mini_agent/models.py
COPY_IGNORE = shutil.ignore_patterns("__pycache__", ".pytest_cache")

# step: (title, lesson, what the agent can do once all the step's tests pass)
STEPS = {
    1: ("Messages in, message out", "docs/steps/01-messages-in-message-out.md",
        "hold a conversation"),
    2: ("The agent loop", "docs/steps/02-the-agent-loop.md", "use tools in a loop"),
    3: ("Tools for coding", "docs/steps/03-tools-for-coding.md", "read, edit and run code"),
    4: ("Permissions and safety", "docs/steps/04-permissions-and-safety.md",
        "ask permission and refuse danger"),
    5: ("Context is a budget", "docs/steps/05-context-is-a-budget.md",
        "keep its context under control"),
    6: ("Memory and the system prompt", "docs/steps/06-memory-and-the-system-prompt.md",
        "remember project instructions"),
    7: ("Planning", "docs/steps/07-planning.md", "plan with a todo list"),
    8: ("Subagents", "docs/steps/08-subagents.md", "delegate to sub-agents"),
    9: ("Hooks", "docs/steps/09-hooks.md", "obey hooks"),
    10: ("Evals and transcripts", "docs/steps/10-evals-and-transcripts.md", "be measured with evals"),
    11: ("Bonus: MCP", "docs/steps/11-bonus-mcp.md", "use tools from MCP servers"),
}

START = re.compile(r"^(?P<indent>[ \t]*)# >>> step (?P<step>\d+)(?P<insert> \(insert\))?(?::[ \t]*(?P<hint>.*?))?[ \t]*$")
END = re.compile(r"^(?P<indent>[ \t]*)# <<< step (?P<step>\d+)[ \t]*$")
DEF = re.compile(r"^[ \t]*(?:async[ \t]+)?def[ \t]+\w+|^[ \t]*class[ \t]+\w+")


# --------------------------------------------------------------------------------------
# Markers and checkpoints
# --------------------------------------------------------------------------------------

@dataclass
class Region:
    step: int
    insert: bool
    hint: str
    indent: str
    start: int  # index of the "# >>>" line
    end: int = -1  # index of the "# <<<" line
    children: list["Region"] = field(default_factory=list)


class MarkerError(Exception):
    pass


def parse_regions(lines: list[str], path: Path) -> list[Region]:
    """Find the step regions in a file and check the rules for nesting them."""
    top: list[Region] = []
    stack: list[Region] = []
    for index, line in enumerate(lines):
        start, end = START.match(line), END.match(line)
        if start:
            region = Region(int(start["step"]), bool(start["insert"]), start["hint"] or "",
                            start["indent"], index)
            if not 1 <= region.step <= LAST_STEP:
                raise MarkerError(f"{path}:{index + 1}: step {region.step} does not exist")
            if stack:
                parent = stack[-1]
                if not region.insert or region.step <= parent.step:
                    raise MarkerError(f"{path}:{index + 1}: a nested region must be an "
                                      "(insert) region for a later step than its parent")
                parent.children.append(region)
            else:
                top.append(region)
            stack.append(region)
        elif end:
            if not stack or stack[-1].step != int(end["step"]):
                raise MarkerError(f"{path}:{index + 1}: unexpected end marker for step {end['step']}")
            stack.pop().end = index
        elif "# >>> step" in line or "# <<< step" in line:
            raise MarkerError(f"{path}:{index + 1}: malformed marker: {line.strip()}")
    if stack:
        raise MarkerError(f"{path}:{stack[-1].start + 1}: region for step {stack[-1].step} is never closed")
    return top


def descendants(region: Region) -> list[Region]:
    """Every region nested inside `region`, in file order."""
    found = []
    for child in region.children:
        found.append(child)
        found.extend(descendants(child))
    return found


def render(lines: list[str], regions: list[Region], checkpoint: int) -> list[str]:
    """The file as it looks at `checkpoint`: solved regions kept (markers removed), the
    rest replaced by TODO comments and, for stub regions, a NotImplementedError."""
    out: list[str] = []

    def emit(first: int, last: int, inner: list[Region]) -> None:
        position = first
        for region in inner:
            out.extend(lines[position:region.start])
            if region.step <= checkpoint:
                emit(region.start + 1, region.end, region.children)
            else:
                out.append(f"{region.indent}# TODO(step {region.step}): {region.hint}".rstrip())
                later = descendants(region)
                if later:
                    out.append(f"{region.indent}# Later steps add code here too:")
                    out.extend(f"{region.indent}#   step {child.step}: {child.hint}" for child in later)
                if not region.insert:
                    title, doc, _can = STEPS[region.step]
                    message = f"Step {region.step} ({title}) is not done yet: see {doc}"
                    out.append(f"{region.indent}raise NotImplementedError({message!r})")
            position = region.end + 1
        out.extend(lines[position:last])

    emit(0, len(lines), regions)
    return out


def solution_files() -> list[Path]:
    return sorted(p for p in SOLUTION.rglob("*.py") if "__pycache__" not in p.parts)


def checkpoint_files(checkpoint: int) -> dict[Path, str]:
    """Relative path -> file text, for the whole package at `checkpoint`."""
    files = {}
    for path in solution_files():
        text = path.read_text(encoding="utf-8")
        lines = text.split("\n")
        files[path.relative_to(SOLUTION)] = "\n".join(render(lines, parse_regions(lines, path), checkpoint))
    return files


def write_checkpoint(checkpoint: int, package_dir: Path) -> None:
    if package_dir.exists():
        shutil.rmtree(package_dir)
    for relative, text in checkpoint_files(checkpoint).items():
        target = package_dir / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text, encoding="utf-8", newline="\n")


def files_with_code_for(step: int) -> list[Path]:
    """The modules (paths relative to the package) with at least one region for `step`."""
    found = []
    for path in solution_files():
        lines = path.read_text(encoding="utf-8").split("\n")
        regions = [r for top in parse_regions(lines, path) for r in [top, *descendants(top)]]
        if any(region.step == step for region in regions):
            found.append(path.relative_to(SOLUTION))
    return found


# --------------------------------------------------------------------------------------
# The learner's workspace: tutor files and backups
# --------------------------------------------------------------------------------------

TUTOR_AGENTS_MD = """\
# Tutor mode: someone is learning here

The person working in this folder is taking a course: they learn by building this package,
mini_agent, one step at a time. Help them learn; do not do the work for them. Paths below
are relative to the course repository (the folder that contains this one).

- Do not write or complete the code for course steps: functions marked `TODO(step N)` or
  that raise `NotImplementedError`. Writing that code is the exercise.
- Instead, give hints, ask guiding questions, and explain error messages and test
  failures in plain words.
- Point to the lesson for the step, `docs/steps/NN-*.md` (step 3 is
  `docs/steps/03-tools-for-coding.md`). The tests in `tests/test_stepNN_*.py` are the
  specification; `python course.py test N` runs them.
- When they ask, review their code: say what works, what fails and why, and let them make
  the changes.
- Never edit files in `tests/` to make tests pass, and do not suggest it.
- `solutions/` holds the answers: do not copy code from it or quote it.
- If they are truly stuck and ask for the answer, tell them about
  `python course.py peek N` (prints the reference solution for step N) and
  `python course.py restore N` (makes mini_agent/ match the finished step N, after a
  backup; add `--only FILE` for one module). Using them is fine.
- The rest of the code is provided: explaining it is always fine.
"""

TUTOR_CLAUDE_MD = """\
@AGENTS.md

The line above makes Claude Code import AGENTS.md, so every coding agent gets the same tutor instructions.
"""


def write_tutor_files() -> None:
    """Tutor-mode instructions for coding agents that work in mini_agent/."""
    WORKSPACE.mkdir(parents=True, exist_ok=True)
    for name, text in (("AGENTS.md", TUTOR_AGENTS_MD), ("CLAUDE.md", TUTOR_CLAUDE_MD)):
        (WORKSPACE / name).write_text(text, encoding="utf-8", newline="\n")


def write_workspace(checkpoint: int) -> None:
    """Make mini_agent/ match `checkpoint`, tutor files included."""
    write_checkpoint(checkpoint, WORKSPACE)
    write_tutor_files()


def new_backup_folder() -> Path:
    """An unused folder name such as .backups/mini_agent-20260101-093000 (not created yet)."""
    stamp = datetime.datetime.now().strftime("%Y%m%d-%H%M%S")
    folder = ROOT / ".backups" / f"mini_agent-{stamp}"
    number = 2
    while folder.exists():
        folder = ROOT / ".backups" / f"mini_agent-{stamp}-{number}"
        number += 1
    return folder


# --------------------------------------------------------------------------------------
# Test integrity: tests/.checksums.json
# --------------------------------------------------------------------------------------

def current_test_hashes() -> dict[str, str]:
    """SHA-256 of every tests/*.py file. Windows line endings (CRLF) count as plain LF, so
    a checkout with either kind of line ending gives the same result."""
    return {path.name: hashlib.sha256(path.read_bytes().replace(b"\r\n", b"\n")).hexdigest()
            for path in sorted(TESTS.glob("*.py"))}


def write_checksums() -> None:
    data = {"about": "SHA-256 of every tests/*.py file (line endings normalised to LF), written by "
                     "python course.py regen. course.py warns when a test file no longer matches.",
            "sha256": current_test_hashes()}
    CHECKSUMS.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8", newline="\n")


def saved_hashes() -> dict[str, str] | None:
    try:
        return dict(json.loads(CHECKSUMS.read_text(encoding="utf-8"))["sha256"])
    except (OSError, ValueError, KeyError, TypeError):
        return None


def changed_test_files() -> list[str]:
    """The course's test files that no longer match tests/.checksums.json."""
    saved = saved_hashes()
    if not saved:
        return []
    current = current_test_hashes()
    return [f"tests/{name}" + ("" if name in current else " (deleted)")
            for name, digest in sorted(saved.items()) if current.get(name) != digest]


def warn_if_tests_changed() -> None:
    changed = changed_test_files()
    if changed:
        print("Warning: these test files have been changed: " + ", ".join(changed))
        print("Passing a test you changed proves nothing. To undo: git checkout -- tests/\n")


# --------------------------------------------------------------------------------------
# Running tests
# --------------------------------------------------------------------------------------

def step_of(name: str) -> int | None:
    """The step number of a test file name such as test_step03_coding_tools (None for others)."""
    match = re.search(r"test_step(\d+)_", name)
    return int(match.group(1)) if match else None


def run_pytest(cwd: Path, args: list[str]) -> tuple[dict[str, str], str]:
    """Run pytest quietly in `cwd`. Returns ({test id: outcome}, what pytest printed), where an
    outcome is "passed", "failed", "skipped" or "error" (a test file that could not be loaded).
    Test files that do load still run when others cannot."""
    with tempfile.TemporaryDirectory() as tmp:
        report = Path(tmp) / "report.xml"
        result = subprocess.run([sys.executable, "-m", "pytest", "-q", "--continue-on-collection-errors",
                                 f"--junitxml={report}", *args],
                                cwd=cwd, capture_output=True, text=True, errors="replace")
        outcomes: dict[str, str] = {}
        if report.exists():
            for case in ElementTree.parse(report).iter("testcase"):
                test_id = f"{case.get('classname')}::{case.get('name')}"
                error = case.find("error")
                if case.find("skipped") is not None:
                    outcomes[test_id] = "skipped"
                elif error is not None and error.get("message") == "collection failure":
                    outcomes[test_id] = "error"
                elif case.find("failure") is not None or error is not None:
                    outcomes[test_id] = "failed"
                else:
                    outcomes[test_id] = "passed"
        return outcomes, result.stdout + result.stderr


def step_test_files(step: int) -> list[Path]:
    return sorted(TESTS.glob(f"test_step{step:02d}_*.py"))


def next_line(step: int | None) -> str:
    """The one "Next:" line: what to read and run for `step` (None: after the last step)."""
    if step is None:
        return "Next: the capstone. Read docs/steps/12-capstone.md and build something of your own."
    title, doc, _can = STEPS[step]
    return f"Next: step {step} ({title}). Read {doc}, then run: python course.py test {step}"


def can_do_line(steps: list[int]) -> str:
    if not steps:
        return "Your agent can: nothing yet."
    text = "Your agent can: " + "; ".join(STEPS[step][2] for step in steps) + "."
    return textwrap.fill(text, width=92, subsequent_indent=" " * len("Your agent can: "),
                         break_on_hyphens=False)


# --------------------------------------------------------------------------------------
# Checking the setup
# --------------------------------------------------------------------------------------

def python_too_old() -> bool:
    if sys.version_info >= NEEDED_PYTHON:
        return False
    print(f"This course needs Python 3.10 or newer, and this is Python {platform.python_version()}.")
    print("Get a newer Python from https://www.python.org/downloads/ (or your package manager),")
    print("then run this script with it, for example: python3.12 course.py (on Windows: py -3.12 course.py)")
    return True


def package_version(name: str) -> str | None:
    """The installed version of a package, or None if this Python cannot import it."""
    if importlib.util.find_spec(name) is None:
        return None
    from importlib import metadata  # here, not at the top: older Pythons must reach python_too_old()
    try:
        return metadata.version(name)
    except metadata.PackageNotFoundError:
        return "(version unknown)"


def new_enough(version: str, needed: tuple[int, ...]) -> bool:
    numbers = tuple(int(n) for n in re.findall(r"\d+", version)[:3])
    return not numbers or numbers >= needed


def git_version() -> str | None:
    if shutil.which("git") is None:
        return None
    try:
        result = subprocess.run(["git", "--version"], capture_output=True, text=True, timeout=10)
    except (OSError, subprocess.SubprocessError):
        return None
    return result.stdout.strip().replace("git version ", "") or "(version unknown)"


def claude_credentials() -> str | None:
    """Where the anthropic SDK would find credentials, checked the same way as
    has_anthropic_credentials() in mini_agent/models.py (None if nowhere)."""
    for name in ("ANTHROPIC_API_KEY", "ANTHROPIC_AUTH_TOKEN"):
        if os.environ.get(name):
            return name
    config_home = os.environ.get("XDG_CONFIG_HOME") or os.path.join(os.path.expanduser("~"), ".config")
    if os.path.isdir(os.path.join(config_home, "anthropic")):
        return "a profile saved by the ant tool"
    return None


def local_model_server() -> tuple[str, bool]:
    """(host:port of OPENAI_BASE_URL, whether anything accepts a connection there)."""
    parts = urllib.parse.urlsplit(os.environ.get("OPENAI_BASE_URL") or DEFAULT_OPENAI_BASE_URL)
    host = parts.hostname or "localhost"
    try:
        port = parts.port or (443 if parts.scheme == "https" else 80)
    except ValueError:  # the port in the URL is not a number
        return parts.netloc, False
    try:
        with socket.create_connection((host, port), timeout=0.5):
            return f"{host}:{port}", True
    except OSError:
        return f"{host}:{port}", False


def check_setup() -> bool:
    """Print what this machine has for the course. Returns False if something required is missing."""
    def show(mark: str, text: str, command: str = "") -> None:
        print(textwrap.fill(text, width=92, initial_indent=f"  {mark:<8} ", subsequent_indent=" " * 11,
                            break_on_hyphens=False, break_long_words=False))
        if command:  # on a line of its own, so that it is easy to copy
            print(" " * 11 + command)

    print("Needed for the course:")
    show("ok", f"Python {platform.python_version()}")
    pytest_version = package_version("pytest")
    if pytest_version:
        show("ok", f"pytest {pytest_version}")
    else:
        show("MISSING", "pytest, which runs the tests. Install it with:",
             "python -m pip install -r requirements.txt")
    git = git_version()
    if git:
        show("ok", f"git {git}")
    else:
        show("MISSING", "git, for the practice missions and for undoing changes. Get it from:",
             "https://git-scm.com/downloads")

    print("\nOptional, for live runs with a real model:")
    anthropic_version = package_version("anthropic")
    if anthropic_version is None:
        show("no", "anthropic package (for the Claude API). Install it with:",
             "python -m pip install -r requirements-live.txt")
    elif not new_enough(anthropic_version, NEEDED_ANTHROPIC):
        show("no", f"anthropic {anthropic_version} is too old for this course (it needs 2.13 or newer). "
                   "Update it with:", "python -m pip install -r requirements-live.txt")
    else:
        show("ok", f"anthropic {anthropic_version}")
    credentials = claude_credentials()
    if credentials:
        show("ok", f"Claude API credentials ({credentials})")
    else:
        show("no", "ANTHROPIC_API_KEY (for the Claude API): an API key from the Claude Console, billed "
                   "per token. A Claude Pro or Max subscription is not an API key.")
    server, reachable = local_model_server()
    model_name = os.environ.get("OPENAI_MODEL", "")
    where = " (from OPENAI_BASE_URL)" if os.environ.get("OPENAI_BASE_URL") else ""
    if reachable:
        show("ok", f"local model server at {server}{where}")
        if not model_name:
            show("no", "OPENAI_MODEL (for local models): the name of your model, for example "
                       "OPENAI_MODEL=qwen2.5-coder:7b")
    else:
        show("no", f"local model server (for local models): nothing answers at {server}{where}. Start "
                   "Ollama, or point OPENAI_BASE_URL at your server (LM Studio: http://localhost:1234/v1)")

    claude_ready = bool(anthropic_version) and new_enough(anthropic_version, NEEDED_ANTHROPIC)
    if claude_ready and credentials:
        claude_note = "(ready; it asks before spending more than $2, see --budget)"
    elif claude_ready:
        claude_note = "(needs an API key)"
    else:
        claude_note = "(needs the anthropic package" + (")" if credentials else " and an API key)")
    if reachable and model_name:
        local_note = f"(ready: {model_name} at {server})"
    elif reachable:
        local_note = "(needs OPENAI_MODEL)"
    else:
        local_note = "(needs a running model server, such as Ollama)"
    rows = [("be the model", True, "free", "--model human", "(try it now: python course.py demo)"),
            ("scripted demos", True, "free", "--model demo:NAME",
             "(try it now: python course.py demo --watch)"),
            ("Claude API", claude_ready and bool(credentials), "costs money", "--model anthropic", claude_note),
            ("local model", reachable and bool(model_name), "free, weaker", "--model openai", local_note)]
    print("\nWays to run an agent on this machine (python -m mini_agent --model ...):")
    for name, works, cost, flag, note in rows:
        print(f"  {name:<16} {'yes' if works else 'no':<4} {cost:<13} {flag:<18} {note}")
    return pytest_version is not None


# --------------------------------------------------------------------------------------
# Learner commands
# --------------------------------------------------------------------------------------

def show_progress() -> int:
    """Run every test, then print the table, what the agent can do and one next step."""
    if package_version("pytest") is None:
        print("pytest is not installed, so the tests cannot run.")
        print("Next: python -m pip install -r requirements.txt")
        return 1
    print("Running the tests (this takes a few seconds)...\n")
    outcomes, output = run_pytest(ROOT, ["-p", "no:cacheprovider", str(TESTS)])
    if not outcomes:
        print("pytest did not report any results. This is what it printed:\n")
        print(output.strip())
        return 1
    per_step: dict[int | None, list[str]] = {}
    for test_id, outcome in outcomes.items():
        per_step.setdefault(step_of(test_id), []).append(outcome)
    done: list[int] = []
    next_step = None
    unloadable = False
    print(f"  {'step':<5} {'topic':<32} tests")
    for step, (title, _doc, _can) in STEPS.items():
        results = per_step.get(step, [])
        passed = results.count("passed")
        total = len(results) - results.count("skipped")
        if total and passed == total:
            done.append(step)
        elif next_step is None:
            next_step = step
        if "error" in results:
            unloadable = True
            count, mark = "  -   ", "could not load the tests"
        else:
            count = f"{passed:>2}/{total:<3}"
            mark = "done" if step in done else ("started" if passed else "")
        print(f"  {step:<5} {title:<32} {count} {mark}".rstrip())
    provided = per_step.get(None, [])
    failing = len(provided) - provided.count("passed") - provided.count("skipped")
    if failing:
        print(f"\n  Warning: {failing} test(s) of the provided code failed. "
              "Run: python -m pytest tests/test_provided.py")
    if unloadable:
        print("\n  Some test files could not be loaded, usually because of a syntax or import error "
              "in your code.\n  The test command for that step shows the error.")
    print()
    print(can_do_line(done))
    if next_step is None:
        print("Every step passes.")
    print(next_line(next_step))
    return 0


def cmd_start(_args: argparse.Namespace) -> int:
    print("How to Vibe: checking your setup\n")
    ready = check_setup()
    print()
    if not ready:
        print("Next: python -m pip install -r requirements.txt")
        return 1
    warn_if_tests_changed()
    return show_progress()


def cmd_progress(_args: argparse.Namespace) -> int:
    warn_if_tests_changed()
    return show_progress()


def cmd_test(args: argparse.Namespace) -> int:
    step = args.step
    files = step_test_files(step) if step in STEPS else []
    if not files:
        print(f"No tests found for step {step}. The steps go from 1 to {LAST_STEP}.")
        return 1
    if package_version("pytest") is None:
        print("pytest is not installed. Install it with: python -m pip install -r requirements.txt")
        return 1
    warn_if_tests_changed()
    paths = [path.relative_to(ROOT).as_posix() for path in files]
    if args.all:
        return subprocess.call([sys.executable, "-m", "pytest", *paths, *args.extra], cwd=ROOT)

    title, _doc, can = STEPS[step]
    outcomes, output = run_pytest(ROOT, [*paths, *args.extra])
    if not outcomes:
        print(f"Step {step} ({title}): pytest ran no tests. This is what it printed:\n")
        print(output.strip())
        return 1
    results = list(outcomes.values())
    passed = results.count("passed")
    total = len(results) - results.count("skipped")
    if "error" in results:
        print(f"Step {step} ({title}): the tests could not be loaded, so none of them ran. This "
              "usually means a syntax or import error in your code.")
    elif total == 0:
        print(f"Step {step} ({title}): every selected test was skipped.")
        return 0
    else:
        print(f"Step {step} ({title}): {passed} of {total} tests pass.")
        if passed == total:
            print(f"Well done: your agent can now {can}.")
            print(next_line(step + 1 if step < LAST_STEP else None))
            return 0
        print()
    subprocess.call([sys.executable, "-m", "pytest", "-x", "--tb=short", "-q", *paths, *args.extra],
                    cwd=ROOT)
    print("\nFix this one, then run the command again.")
    return 1


def cmd_peek(args: argparse.Namespace) -> int:
    step = args.step
    shown = 0
    for path in solution_files():
        lines = path.read_text(encoding="utf-8").split("\n")

        def visit(regions: list[Region]) -> None:
            nonlocal shown
            for region in regions:
                if region.step == step:
                    header = next((lines[i].strip() for i in range(region.start, -1, -1) if DEF.match(lines[i])), "")
                    print(f"--- {path.relative_to(ROOT).as_posix()} line {region.start + 1}"
                          + (f", inside: {header}" if header else ""))
                    body = render(lines[region.start + 1:region.end],
                                  [shift(c, region.start + 1) for c in region.children], step)
                    print("\n".join(body))
                    print()
                    shown += 1
                visit(region.children)

        visit(parse_regions(lines, path))
    if not shown:
        print(f"No solution regions for step {step}.")
    return 0


def shift(region: Region, offset: int) -> Region:
    return Region(region.step, region.insert, region.hint, region.indent, region.start - offset,
                  region.end - offset, [shift(c, offset) for c in region.children])


def confirm(question: str) -> bool:
    """Ask a yes/no question; anything but yes (including no input at all) means no."""
    try:
        answer = input(question + " [y/N] ")
    except EOFError:
        answer = ""
    if answer.strip().lower() in ("y", "yes"):
        return True
    print("Nothing changed.")
    return False


def checkpoint_name(step: int) -> str:
    if step == 0:
        return "checkpoint 0 (the starter: every step still to do)"
    solved = "step 1" if step == 1 else f"steps 1-{step}"
    return f"checkpoint {step} ({solved} solved)"


def module_path(name: str) -> Path:
    """Turn "context", "context.py" or "mini_agent/context.py" into Path("context.py")."""
    text = name.strip().replace("\\", "/")
    while text.startswith("./"):
        text = text[2:]
    if text.startswith("mini_agent/"):
        text = text[len("mini_agent/"):]
    if not text.endswith(".py"):
        text += ".py"
    return Path(text)


def restore_one_module(step: int, name: str, yes: bool) -> int:
    files = checkpoint_files(step)
    relative = module_path(name)
    if relative not in files:
        choices = ", ".join(sorted(path.as_posix() for path in files))
        print(f"mini_agent/ has no module called {name}. Choose one of: {choices}")
        return 1
    shown = f"mini_agent/{relative.as_posix()}"
    if not yes and not confirm(f"Replace {shown} with its version from {checkpoint_name(step)}? "
                               "Your current file is backed up first."):
        return 0
    target = WORKSPACE / relative
    if target.exists():
        backup = new_backup_folder() / relative
        backup.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(target, backup)
        print(f"Backed up your {shown} to {backup.relative_to(ROOT).as_posix()}")
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(files[relative], encoding="utf-8", newline="\n")
    write_tutor_files()
    print(f"{shown} now matches checkpoint {step}.")
    with_code = files_with_code_for(step) if step else []
    others = ", ".join(path.as_posix() for path in with_code if path != relative)
    if with_code and relative not in with_code:
        print(f"Note: {relative.as_posix()} has no code for step {step}. The code for step {step} is in: "
              + ", ".join(path.as_posix() for path in with_code))
    elif others:
        print(f"Step {step} also has code in: {others}. To see it: python course.py peek {step}")
    return 0


def cmd_restore(args: argparse.Namespace) -> int:
    step = args.step
    if not 0 <= step <= LAST_STEP:
        print(f"Choose a checkpoint between 0 and {LAST_STEP}.")
        return 1
    if args.only:
        return restore_one_module(step, args.only, args.yes)
    if not args.yes and not confirm(f"Replace mini_agent/ with {checkpoint_name(step)}? "
                                    "Your current version is backed up first."):
        return 0
    if WORKSPACE.exists():
        backup = new_backup_folder()
        shutil.copytree(WORKSPACE, backup, ignore=shutil.ignore_patterns("__pycache__"))
        print(f"Backed up your mini_agent/ to {backup.relative_to(ROOT).as_posix()}")
    write_workspace(step)
    print(f"mini_agent/ now matches checkpoint {step}.")
    return 0


DEMO_INTRO = """\
The demo: be the model
You are about to play the model inside the finished mini_agent (all 11 steps solved), in a
temporary copy of the playground project. One of its tests fails. Your job: make the failing
test pass by fixing temperature.py, using only the agent's tools. The harness shows you what
a model sees: the system prompt, the tool definitions and the whole conversation, every turn.

  1. At "you >" you are the user. Ask for something, for example: The tests fail. Fix the bug.
  2. At "you (the model) >" you are the model. Call a tool with /tool NAME, or answer in plain
     text to end the turn. Type /help there for the reply format.
  3. Quit with /quit (at "you >") or Ctrl+D (on Windows: Ctrl+Z, then Enter).
"""

WATCH_INTRO = """\
The demo, scripted
A script plays the model inside the finished mini_agent, on the same task: one test of the
playground project fails because of a bug in temperature.py. Everything except the model is
the real harness at work: the loop, the tools, the permission checks. When it asks for
permission to edit a file, answer y. Quit with /quit or Ctrl+D (on Windows: Ctrl+Z, then Enter).
"""


def run_until_exit(command: list[str], cwd: Path) -> int:
    """Run an interactive program and wait for it to finish. Ctrl+C reaches the program as
    well, and it decides what to do (mini_agent interrupts the current turn), so this script
    keeps waiting instead of stopping it."""
    process = subprocess.Popen(command, cwd=cwd)
    while True:
        try:
            return process.wait(timeout=0.5)
        except subprocess.TimeoutExpired:
            continue
        except KeyboardInterrupt:
            continue


def cmd_demo(args: argparse.Namespace) -> int:
    if not PLAYGROUND_TEMPLATE.is_dir():
        print("examples/playground is missing from this copy of the course, so the demo has no project "
              "to work on. Update your copy (for example with git pull) and try again.")
        return 1
    with tempfile.TemporaryDirectory(prefix="how-to-vibe-demo-", ignore_cleanup_errors=True) as tmp:
        base = Path(tmp)
        write_checkpoint(LAST_STEP, base / "mini_agent")
        # The finished agent looks for the examples next to its package: the scripted demos
        # and options such as --hooks examples/hooks/hooks.json need them.
        shutil.copytree(ROOT / "examples", base / "examples", ignore=COPY_IGNORE)
        if args.watch:
            # A demo model given the default workspace (playground/ next to the package) makes
            # its own copy somewhere else, so give it a fresh copy in another folder here.
            model, workspace, intro = "demo:fix-bug", base / "watch" / "playground", WATCH_INTRO
        else:
            model, workspace, intro = "human", base / "playground", DEMO_INTRO
        shutil.copytree(PLAYGROUND_TEMPLATE, workspace, ignore=COPY_IGNORE)
        print(intro)
        if args.extra:
            print("Extra options for mini_agent: " + " ".join(args.extra) + "\n")
        # cwd=base, so `-m mini_agent` imports the finished package there, not your mini_agent/.
        code = run_until_exit([sys.executable, "-m", "mini_agent", "--model", model,
                               "--workspace", str(workspace), *args.extra], cwd=base)
    print("\nThe demo is over, and its temporary folder has been deleted.")
    if code == 0 and args.watch:
        print("To play the model yourself, run: python course.py demo")
    elif code == 0:
        print("To watch a script play the model on the same task, run: python course.py demo --watch")
    return code


def git(*args: str, cwd: Path) -> subprocess.CompletedProcess:
    return subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True, errors="replace",
                          stdin=subprocess.DEVNULL)


def git_setting(name: str, cwd: Path) -> str:
    """The value of a git setting, or "" if it is not set."""
    return git("config", "--get", name, cwd=cwd).stdout.strip()


def shell_path(path: Path) -> str:
    """`path` as you would type it after cd: relative to here if that is short, quoted if needed."""
    try:
        text = os.path.relpath(path)
    except ValueError:  # on Windows, a folder on another drive
        text = str(path)
    if text.startswith(os.pardir + os.sep + os.pardir):
        text = str(path)
    return f'"{text}"' if " " in text else text


def cmd_practice(args: argparse.Namespace) -> int:
    if not PRACTICE_PROJECT.is_dir():
        print("The practice project practice/fairshare is missing from this copy of the course, so "
              "there is nothing to copy yet. Update your copy (for example with git pull) and try again.")
        return 1
    if shutil.which("git") is None:
        print("This command needs git, which is not on your PATH. "
              "Get it from https://git-scm.com/downloads, then run the command again.")
        return 1
    target = Path(args.dir).expanduser().resolve() if args.dir else ROOT.parent / "fairshare-practice"
    if target.exists():
        print(f"{target} already exists, so nothing was copied. Delete it first, or choose another "
              "folder: python course.py practice DIR")
        return 1
    if target.is_relative_to(ROOT):
        print("Choose a folder outside the course repository, so that a coding agent started there "
              "cannot see the course files: python course.py practice DIR")
        return 1
    try:
        shutil.copytree(PRACTICE_PROJECT, target, ignore=COPY_IGNORE)
    except OSError as exc:
        print(f"Could not copy the project to {target}: {exc}")
        return 1
    files = sum(1 for path in target.rglob("*") if path.is_file())

    # A new repository with one commit. Name the first branch "main" unless git is set up to
    # use another name, and give git a name and email for this one commit if it has none.
    init = ["init"] if git_setting("init.defaultBranch", target) else ["-c", "init.defaultBranch=main", "init"]
    identity = []
    if not git_setting("user.name", target):
        identity += ["-c", "user.name=Course Learner"]
    if not git_setting("user.email", target):
        identity += ["-c", "user.email=learner@example.com"]
    for command in (init, ["add", "-A"], [*identity, "commit", "-q", "-m", "Starting point"]):
        result = git(*command, cwd=target)
        if result.returncode != 0:
            shown = " ".join(f'"{part}"' if " " in part else part for part in ["git", *command])
            print(f"Copied the project to {target}, but this git command failed: {shown}\n"
                  + (result.stdout + result.stderr).strip())
            return 1

    print(f"Created {target}: a copy of practice/fairshare ({files} files) in a new git repository,")
    print('with one commit: "Starting point".')
    if identity:
        print("git does not know your name or email yet, so that commit uses a stand-in (Course Learner, "
              "learner@example.com). Set yours with: git config --global user.name \"Your Name\" and "
              "git config --global user.email \"you@example.com\"")
    print("It is a separate repository so that branches and worktrees start from a clean git history, "
          "and no course instructions or answer keys leak into your coding agent's context.")
    print(f"\nNext: cd {shell_path(target)} and start your coding agent there (for example: claude).")
    return 0


def cmd_playground(args: argparse.Namespace) -> int:
    target = ROOT / "playground"
    if not PLAYGROUND_TEMPLATE.is_dir():
        print("examples/playground is missing from this copy of the course. Update your copy "
              "(for example with git pull) and try again.")
        return 1
    if target.exists():
        if not args.reset:
            print("playground/ already exists. Use --reset to recreate it (its contents will be deleted).")
            return 0
        shutil.rmtree(target)
    shutil.copytree(PLAYGROUND_TEMPLATE, target, ignore=COPY_IGNORE)
    print("Created playground/ from examples/playground. Run the agent with: python -m mini_agent")
    return 0


# --------------------------------------------------------------------------------------
# Maintainer commands
# --------------------------------------------------------------------------------------

def cmd_build(args: argparse.Namespace) -> int:
    write_checkpoint(args.step, Path(args.out) / "mini_agent")
    print(f"Wrote checkpoint {args.step} to {Path(args.out) / 'mini_agent'}")
    return 0


def cmd_regen(_args: argparse.Namespace) -> int:
    write_workspace(0)
    write_checksums()
    print("Regenerated mini_agent/ (checkpoint 0) with its tutor files (AGENTS.md, CLAUDE.md), "
          "and tests/.checksums.json.")
    return 0


DASHES = {chr(0x2014): "em dash", chr(0x2013): "en dash"}
TEXT_SUFFIXES = {".md", ".py", ".json", ".txt", ".toml", ".yml", ".yaml", ".cfg", ".diff", ".html"}
SKIP_EVERYWHERE = {".git", "__pycache__", ".backups", ".venv", "eval-runs"}
SKIP_AT_TOP = {"playground"}  # the learner's own copy; examples/playground is checked


def style_problems() -> list[str]:
    problems = []
    for path in ROOT.rglob("*"):
        parts = path.relative_to(ROOT).parts
        if (not path.is_file() or path.suffix not in TEXT_SUFFIXES or parts[0] in SKIP_AT_TOP
                or any(part in SKIP_EVERYWHERE for part in parts)):
            continue
        for number, line in enumerate(path.read_text(encoding="utf-8", errors="replace").splitlines(), 1):
            for char, name in DASHES.items():
                if char in line:
                    problems.append(f"{path.relative_to(ROOT).as_posix()}:{number}: {name}")
    return problems


def checksum_problems() -> list[str]:
    saved = saved_hashes()
    if saved is None:
        return ["tests/.checksums.json is missing or unreadable (run `python course.py regen`)"]
    current = current_test_hashes()
    stale = [name + (" (new)" if name not in saved else " (deleted)" if name not in current else " (changed)")
             for name in sorted(set(saved) | set(current)) if saved.get(name) != current.get(name)]
    if stale:
        return ["tests/.checksums.json is out of date (run `python course.py regen`): " + ", ".join(stale)]
    return []


def verify_checkpoint(checkpoint: int) -> list[str]:
    with tempfile.TemporaryDirectory(prefix=f"checkpoint-{checkpoint}-") as tmp:
        base = Path(tmp)
        write_checkpoint(checkpoint, base / "mini_agent")
        shutil.copytree(TESTS, base / "tests", ignore=shutil.ignore_patterns("__pycache__"))
        shutil.copytree(ROOT / "examples", base / "examples", ignore=shutil.ignore_patterns("__pycache__"))
        shutil.copy(ROOT / "pyproject.toml", base / "pyproject.toml")
        outcomes, _output = run_pytest(base, ["-p", "no:cacheprovider", "tests"])
    if not outcomes:
        return [f"checkpoint {checkpoint}: pytest produced no results"]
    problems = []
    for test_id, outcome in sorted(outcomes.items()):
        step = step_of(test_id)
        if outcome == "skipped":
            continue
        expected = "passed" if step is None or step <= checkpoint else "failed"
        if outcome != expected:
            problems.append(f"checkpoint {checkpoint}: {test_id} {outcome}, expected {expected}")
    return problems


def cmd_verify(args: argparse.Namespace) -> int:
    problems: list[str] = []
    try:
        for path in solution_files():
            parse_regions(path.read_text(encoding="utf-8").split("\n"), path)
    except MarkerError as exc:
        print(f"Marker error: {exc}")
        return 1
    print("markers: ok")

    starter = checkpoint_files(0)
    current = {p.relative_to(WORKSPACE): p.read_text(encoding="utf-8")
               for p in WORKSPACE.rglob("*.py") if "__pycache__" not in p.parts} if WORKSPACE.exists() else {}
    drift = sorted(str(p) for p in set(starter) | set(current) if starter.get(p) != current.get(p))
    if drift:
        problems.append("mini_agent/ differs from checkpoint 0 (run `python course.py regen`): "
                        + ", ".join(drift))
    print("starter: " + ("ok" if not drift else "DIFFERS"))

    stale = checksum_problems()
    print("test checksums: " + ("ok" if not stale else "STALE"))
    problems.extend(stale)

    checkpoints = range(0, LAST_STEP + 1) if args.checkpoint is None else [args.checkpoint]
    with ThreadPoolExecutor(max_workers=max(1, min(4, (os.cpu_count() or 2)))) as pool:
        for checkpoint, found in zip(checkpoints, pool.map(verify_checkpoint, checkpoints)):
            print(f"checkpoint {checkpoint}: " + ("ok" if not found else f"{len(found)} problem(s)"))
            problems.extend(found)

    dashes = style_problems()
    print("style: " + ("ok" if not dashes else f"{len(dashes)} dash(es) found"))
    problems.extend(dashes)

    if problems:
        print("\nProblems:")
        for problem in problems:
            print(f"  {problem}")
        return 1
    print("\nEverything checks out.")
    return 0


# --------------------------------------------------------------------------------------
# Command line
# --------------------------------------------------------------------------------------

EXAMPLES = """\
examples:
  python course.py                            check your setup and see what to do next
  python course.py test 3 -k read_file        run some of step 3's tests (options go to pytest)
  python course.py restore 5 --only context.py
  python course.py demo -- --compact-at 3000  options after -- go to mini_agent
"""


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="python course.py", epilog=EXAMPLES, formatter_class=argparse.RawDescriptionHelpFormatter,
        description="The course helper for How to Vibe. With no command, it runs start.")
    sub = parser.add_subparsers(dest="command", title="commands", metavar="COMMAND")
    sub.add_parser("start", help="check your setup, then show your progress (the default)")
    sub.add_parser("progress", help="which steps pass their tests, and what your agent can do")
    p = sub.add_parser("test", help="run the tests for step N and show the first failure",
                       usage="python course.py test [-h] [--all] N [PYTEST OPTIONS]", allow_abbrev=False,
                       description="Run the tests for step N. Shows how many pass and the first failure; "
                                   "any other options are passed on to pytest.")
    p.add_argument("step", type=int, metavar="N", help="the step number, 1 to 11")
    p.add_argument("--all", action="store_true", help="show every failure, with pytest's normal output")
    p = sub.add_parser("peek", help="print the reference solution for step N")
    p.add_argument("step", type=int, metavar="N", help="the step number, 1 to 11")
    p = sub.add_parser("restore", help="make mini_agent/ match checkpoint N (backs up first)")
    p.add_argument("step", type=int, metavar="N", help="steps 1 to N solved, later ones to do (0: the starter)")
    p.add_argument("--only", metavar="FILE", help="restore just this module, for example context.py")
    p.add_argument("--yes", action="store_true", help="do not ask for confirmation")
    p = sub.add_parser("demo", help="play the model inside the finished agent, or --watch a script",
                       usage="python course.py demo [-h] [--watch] [-- MINI_AGENT OPTIONS]", allow_abbrev=False,
                       description="Run the finished agent in a temporary folder, with you as the model. "
                                   "Options after -- are passed on to python -m mini_agent.")
    p.add_argument("--watch", action="store_true", help="watch a script play the model on the same task")
    p = sub.add_parser("practice", help="copy the practice project to its own git repository")
    p.add_argument("dir", nargs="?", metavar="DIR",
                   help="where to put it (default: fairshare-practice, next to this repository)")
    p = sub.add_parser("playground", help="create playground/, the agent's practice folder")
    p.add_argument("--reset", action="store_true", help="delete playground/ and start it again")
    p = sub.add_parser("build", help="(maintainers) write checkpoint N to DIR/mini_agent")
    p.add_argument("step", type=int, metavar="N", help="the checkpoint, 0 to 11")
    p.add_argument("--out", required=True, metavar="DIR")
    sub.add_parser("regen", help="(maintainers) regenerate mini_agent/ and tests/.checksums.json")
    p = sub.add_parser("verify", help="(maintainers) check checkpoints, tests, checksums and style")
    p.add_argument("--checkpoint", type=int, help="verify just this checkpoint")
    return parser


def main(argv: list[str] | None = None) -> int:
    if python_too_old():
        return 1
    argv = list(sys.argv[1:] if argv is None else argv)
    passed_on: list[str] = []  # everything after "--" goes to pytest or mini_agent
    if "--" in argv:
        cut = argv.index("--")
        argv, passed_on = argv[:cut], argv[cut + 1:]
    parser = build_parser()
    args, unknown = parser.parse_known_args(argv)
    command = args.command or "start"
    if command in ("test", "demo"):
        args.extra = unknown + passed_on
    elif unknown or passed_on:
        parser.error("unrecognized arguments: " + " ".join(unknown + passed_on))
    commands = {"start": cmd_start, "progress": cmd_progress, "test": cmd_test, "peek": cmd_peek,
                "restore": cmd_restore, "demo": cmd_demo, "practice": cmd_practice,
                "playground": cmd_playground, "build": cmd_build, "regen": cmd_regen, "verify": cmd_verify}
    return commands[command](args)


if __name__ == "__main__":
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        print()
        sys.exit(130)
    except BrokenPipeError:  # for example `python course.py peek 3 | more`, closed early
        os.dup2(os.open(os.devnull, os.O_WRONLY), sys.stdout.fileno())
        sys.exit(1)
