#!/usr/bin/env python3
"""The course helper. Run `python course.py` to see how far you have got.

Commands for learners:
  python course.py progress          which steps pass their tests (the default)
  python course.py test N            run the tests for step N
  python course.py peek N            print the reference solution for step N only
  python course.py restore N         make mini_agent/ match checkpoint N: steps 1 to N
                                     solved, later steps still to do (your current
                                     mini_agent/ is backed up to .backups/ first)
  python course.py playground        create playground/, the agent's practice folder
                                     (add --reset to start it again from scratch)

Commands for maintainers:
  python course.py build N --out DIR   write checkpoint N to DIR/mini_agent
  python course.py regen               regenerate mini_agent/ (checkpoint 0) from solutions/
  python course.py verify              check the markers, the starter, every checkpoint
                                       against every test, and the writing style

How it works: solutions/mini_agent/ is the complete agent. Code that learners write is
marked inside function bodies with lines like "# >>> step 4: hint" ... "# <<< step 4".
A checkpoint keeps the marked code of the steps up to N and replaces the rest with TODO
comments (and NotImplementedError where a whole function body is missing).
"""

from __future__ import annotations

import argparse
import datetime
import os
import re
import shutil
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ElementTree
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SOLUTION = ROOT / "solutions" / "mini_agent"
WORKSPACE = ROOT / "mini_agent"
TESTS = ROOT / "tests"
LAST_STEP = 11

STEPS = {
    1: ("Messages in, message out", "docs/steps/01-messages-in-message-out.md"),
    2: ("The agent loop", "docs/steps/02-the-agent-loop.md"),
    3: ("Tools for coding", "docs/steps/03-tools-for-coding.md"),
    4: ("Permissions and safety", "docs/steps/04-permissions-and-safety.md"),
    5: ("Context is a budget", "docs/steps/05-context-is-a-budget.md"),
    6: ("Memory and the system prompt", "docs/steps/06-memory-and-the-system-prompt.md"),
    7: ("Planning", "docs/steps/07-planning.md"),
    8: ("Subagents", "docs/steps/08-subagents.md"),
    9: ("Hooks", "docs/steps/09-hooks.md"),
    10: ("Evals and transcripts", "docs/steps/10-evals-and-transcripts.md"),
    11: ("Bonus: MCP", "docs/steps/11-bonus-mcp.md"),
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
                    title, doc = STEPS[region.step]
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


# --------------------------------------------------------------------------------------
# Running tests
# --------------------------------------------------------------------------------------

def step_of(name: str) -> int | None:
    """The step number of a test file name such as test_step03_coding_tools (None for others)."""
    match = re.search(r"test_step(\d+)_", name)
    return int(match.group(1)) if match else None


def run_pytest(cwd: Path, args: list[str]) -> dict[str, str]:
    """Run pytest quietly in `cwd`; return {test id: "passed" | "failed" | "skipped"}."""
    with tempfile.TemporaryDirectory() as tmp:
        report = Path(tmp) / "report.xml"
        subprocess.run([sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider",
                        f"--junitxml={report}", *args],
                       cwd=cwd, capture_output=True, text=True)
        outcomes: dict[str, str] = {}
        if not report.exists():
            return outcomes
        for case in ElementTree.parse(report).iter("testcase"):
            test_id = f"{case.get('classname')}::{case.get('name')}"
            if case.find("skipped") is not None:
                outcomes[test_id] = "skipped"
            elif case.find("failure") is not None or case.find("error") is not None:
                outcomes[test_id] = "failed"
            else:
                outcomes[test_id] = "passed"
        return outcomes


def step_test_files(step: int) -> list[Path]:
    return sorted(TESTS.glob(f"test_step{step:02d}_*.py"))


# --------------------------------------------------------------------------------------
# Learner commands
# --------------------------------------------------------------------------------------

def cmd_progress(_args: argparse.Namespace) -> int:
    print("Running the tests (this takes a few seconds)...\n")
    outcomes = run_pytest(ROOT, [str(TESTS)])
    if not outcomes:
        print("Could not run pytest. Is it installed? Try: python -m pip install pytest")
        return 1
    per_step: dict[int | None, list[str]] = {}
    for test_id, outcome in outcomes.items():
        per_step.setdefault(step_of(test_id), []).append(outcome)
    next_step = None
    print(f"  {'step':<5} {'topic':<32} tests")
    for step, (title, _doc) in STEPS.items():
        results = per_step.get(step, [])
        passed = results.count("passed")
        total = len(results) - results.count("skipped")
        done = total > 0 and passed == total
        if not done and next_step is None:
            next_step = step
        mark = "done" if done else ("started" if passed else "")
        print(f"  {step:<5} {title:<32} {passed:>2}/{total:<3} {mark}")
    provided = per_step.get(None, [])
    if provided and provided.count("failed"):
        print(f"\n  Warning: {provided.count('failed')} test(s) of the provided code failed. "
              "Run: python -m pytest tests/test_provided.py")
    if next_step is None:
        print("\nEvery step passes. Time for the capstone: docs/steps/12-capstone.md")
    else:
        title, doc = STEPS[next_step]
        print(f"\nNext: step {next_step}, {title}. Read {doc}, then run: python course.py test {next_step}")
    return 0


def cmd_test(args: argparse.Namespace) -> int:
    files = step_test_files(args.step)
    if not files:
        print(f"No tests found for step {args.step}.")
        return 1
    return subprocess.call([sys.executable, "-m", "pytest", "-q", *map(str, files), *args.pytest_args],
                           cwd=ROOT)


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


def cmd_restore(args: argparse.Namespace) -> int:
    step = args.step
    if not 0 <= step <= LAST_STEP:
        print(f"Choose a checkpoint between 0 and {LAST_STEP}.")
        return 1
    if not args.yes:
        answer = input(f"Replace mini_agent/ with checkpoint {step} (steps 1-{step} solved)? "
                       "Your current version is backed up first. [y/N] ")
        if answer.strip().lower() not in ("y", "yes"):
            print("Nothing changed.")
            return 0
    if WORKSPACE.exists():
        stamp = datetime.datetime.now().strftime("%Y%m%d-%H%M%S")
        backup = ROOT / ".backups" / f"mini_agent-{stamp}"
        shutil.copytree(WORKSPACE, backup, ignore=shutil.ignore_patterns("__pycache__"))
        print(f"Backed up your mini_agent/ to {backup.relative_to(ROOT)}")
    write_checkpoint(step, WORKSPACE)
    print(f"mini_agent/ now matches checkpoint {step}.")
    return 0


def cmd_playground(args: argparse.Namespace) -> int:
    target, template = ROOT / "playground", ROOT / "examples" / "playground"
    if target.exists():
        if not args.reset:
            print("playground/ already exists. Use --reset to recreate it (its contents will be deleted).")
            return 0
        shutil.rmtree(target)
    shutil.copytree(template, target)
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
    write_checkpoint(0, WORKSPACE)
    print("Regenerated mini_agent/ (checkpoint 0).")
    return 0


DASHES = {chr(0x2014): "em dash", chr(0x2013): "en dash"}
TEXT_SUFFIXES = {".md", ".py", ".json", ".txt", ".toml", ".yml", ".yaml", ".cfg", ".diff", ".html"}


def style_problems() -> list[str]:
    problems = []
    for path in ROOT.rglob("*"):
        if (not path.is_file() or path.suffix not in TEXT_SUFFIXES
                or any(part in {".git", "__pycache__", ".backups", "playground", ".venv", "eval-runs"}
                       for part in path.relative_to(ROOT).parts)):
            continue
        for number, line in enumerate(path.read_text(encoding="utf-8", errors="replace").splitlines(), 1):
            for char, name in DASHES.items():
                if char in line:
                    problems.append(f"{path.relative_to(ROOT).as_posix()}:{number}: {name}")
    return problems


def verify_checkpoint(checkpoint: int) -> list[str]:
    with tempfile.TemporaryDirectory(prefix=f"checkpoint-{checkpoint}-") as tmp:
        base = Path(tmp)
        write_checkpoint(checkpoint, base / "mini_agent")
        shutil.copytree(TESTS, base / "tests", ignore=shutil.ignore_patterns("__pycache__"))
        shutil.copytree(ROOT / "examples", base / "examples", ignore=shutil.ignore_patterns("__pycache__"))
        shutil.copy(ROOT / "pyproject.toml", base / "pyproject.toml")
        outcomes = run_pytest(base, ["tests"])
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


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="The course helper (see the docstring at the top of course.py).")
    sub = parser.add_subparsers(dest="command")
    sub.add_parser("progress", help="which steps pass their tests")
    p = sub.add_parser("test", help="run the tests for one step")
    p.add_argument("step", type=int)
    p.add_argument("pytest_args", nargs="*", help="extra arguments for pytest, e.g. -x or -k name")
    p = sub.add_parser("peek", help="print the reference solution for one step")
    p.add_argument("step", type=int)
    p = sub.add_parser("restore", help="make mini_agent/ match a checkpoint (backs up first)")
    p.add_argument("step", type=int)
    p.add_argument("--yes", action="store_true", help="do not ask for confirmation")
    p = sub.add_parser("playground", help="create the playground/ folder for live runs")
    p.add_argument("--reset", action="store_true")
    p = sub.add_parser("build", help="(maintainers) write a checkpoint somewhere")
    p.add_argument("step", type=int)
    p.add_argument("--out", required=True)
    sub.add_parser("regen", help="(maintainers) regenerate mini_agent/ from solutions/")
    p = sub.add_parser("verify", help="(maintainers) check every checkpoint against every test")
    p.add_argument("--checkpoint", type=int, help="verify just this checkpoint")
    args = parser.parse_args(argv)
    commands = {"progress": cmd_progress, "test": cmd_test, "peek": cmd_peek, "restore": cmd_restore,
                "playground": cmd_playground, "build": cmd_build, "regen": cmd_regen, "verify": cmd_verify}
    return commands[args.command or "progress"](args)


if __name__ == "__main__":
    sys.exit(main())
