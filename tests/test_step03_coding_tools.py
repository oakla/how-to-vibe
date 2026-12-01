"""Step 3: tools for coding (mini_agent/coding_tools.py, truncate, and output limits)."""

import pytest

from helpers import make_tool, py_cmd
from mini_agent.agent import Agent
from mini_agent.coding_tools import (edit_file, list_files, make_coding_tools, read_file, run_command,
                                     search, write_file)
from mini_agent.models import ScriptedModel, tool_call
from mini_agent.tools import ToolRegistry, truncate

# --- the sandbox ------------------------------------------------------------------------


def test_resolve_keeps_paths_inside_the_workspace(ws):
    assert ws.resolve("src/app.py") == ws.root / "src" / "app.py"
    assert ws.resolve(".") == ws.root
    assert ws.resolve(str(ws.root / "a.txt")) == ws.root / "a.txt"


def test_resolve_refuses_to_climb_out(ws):
    with pytest.raises(PermissionError):
        ws.resolve("../secret.txt")
    with pytest.raises(PermissionError):
        ws.resolve("src/../../secret.txt")


def test_resolve_refuses_absolute_paths_outside(ws, tmp_path):
    with pytest.raises(PermissionError):
        ws.resolve(str(tmp_path / "outside.txt"))


def test_resolve_refuses_a_symlink_that_points_outside(ws, tmp_path):
    secret = tmp_path / "secret.txt"
    secret.write_text("password")
    link = ws.root / "innocent.txt"
    try:
        link.symlink_to(secret)
    except (OSError, NotImplementedError):
        pytest.skip("this system does not allow creating symlinks")
    with pytest.raises(PermissionError):
        ws.resolve("innocent.txt")


# --- reading and writing ----------------------------------------------------------------


def test_read_file_numbers_the_lines(ws):
    (ws.root / "a.py").write_text("x = 1\ny = 2\n")
    assert read_file(ws, "a.py").splitlines() == ["     1\tx = 1", "     2\ty = 2"]


def test_read_file_shows_one_window_and_says_how_to_see_more(ws):
    (ws.root / "big.txt").write_text("\n".join(f"line {i}" for i in range(1, 51)))
    lines = read_file(ws, "big.txt", start_line=11, max_lines=5).splitlines()
    assert lines[0] == "    11\tline 11"
    assert lines[4] == "    15\tline 15"
    assert len(lines) == 6
    assert "16" in lines[-1] and "50" in lines[-1]  # where to continue, and the total


def test_read_file_errors(ws):
    with pytest.raises(FileNotFoundError):
        read_file(ws, "nope.txt")
    (ws.root / "folder").mkdir()
    with pytest.raises(IsADirectoryError):
        read_file(ws, "folder")
    with pytest.raises(PermissionError):
        read_file(ws, "../outside.txt")


def test_read_file_empty_file(ws):
    (ws.root / "empty.txt").write_text("")
    assert read_file(ws, "empty.txt") == "(empty file)"


def test_write_file_creates_missing_folders(ws):
    message = write_file(ws, "deep/new/file.txt", "hello")
    assert (ws.root / "deep" / "new" / "file.txt").read_text() == "hello"
    assert "deep/new/file.txt" in message


def test_write_file_refuses_to_write_outside(ws):
    with pytest.raises(PermissionError):
        write_file(ws, "../escape.txt", "x")


def test_edit_file_replaces_one_exact_match(ws):
    (ws.root / "a.py").write_text("def f():\n    return 1\n")
    message = edit_file(ws, "a.py", "return 1", "return 2")
    assert (ws.root / "a.py").read_text() == "def f():\n    return 2\n"
    assert "a.py" in message


def test_edit_file_explains_a_missing_match(ws):
    (ws.root / "a.py").write_text("x = 1\n")
    with pytest.raises(ValueError, match="(?i)not found"):
        edit_file(ws, "a.py", "y = 1", "y = 2")


def test_edit_file_refuses_an_ambiguous_match_and_says_how_many(ws):
    (ws.root / "a.py").write_text("x = 1\nx = 1\nx = 1\n")
    with pytest.raises(ValueError, match="3"):
        edit_file(ws, "a.py", "x = 1", "x = 2")
    assert (ws.root / "a.py").read_text() == "x = 1\nx = 1\nx = 1\n"  # unchanged


def test_edit_file_other_errors(ws):
    (ws.root / "a.py").write_text("x")
    with pytest.raises(ValueError):
        edit_file(ws, "a.py", "", "y")
    with pytest.raises(FileNotFoundError):
        edit_file(ws, "missing.py", "x", "y")


# --- finding things ---------------------------------------------------------------------


def test_list_files_is_recursive_sorted_and_skips_junk(ws):
    for path in ["b.py", "a/x.py", ".git/config", "node_modules/m/index.js", "a/__pycache__/x.pyc"]:
        target = ws.root / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text("")
    assert list_files(ws).splitlines() == ["a/x.py", "b.py"]
    assert list_files(ws, "a").splitlines() == ["a/x.py"]


def test_list_files_stops_at_max_entries(ws):
    for i in range(5):
        (ws.root / f"f{i}.txt").write_text("")
    lines = list_files(ws, max_entries=3).splitlines()
    assert lines[:3] == ["f0.txt", "f1.txt", "f2.txt"]
    assert len(lines) == 4 and "2" in lines[3]


def test_list_files_errors_and_empty_folders(ws):
    assert list_files(ws) == "(no files)"
    with pytest.raises(FileNotFoundError):
        list_files(ws, "missing")
    (ws.root / "f.txt").write_text("")
    with pytest.raises(NotADirectoryError):
        list_files(ws, "f.txt")


def test_search_reports_path_line_and_text(ws):
    (ws.root / "src").mkdir()
    (ws.root / "src" / "app.py").write_text("import os\n\ndef main():\n    print('hi')\n")
    (ws.root / "README.md").write_text("Run main() to start\n")
    assert search(ws, r"main\(\)").splitlines() == ["README.md:1: Run main() to start",
                                                    "src/app.py:3: def main():"]
    assert search(ws, "print", path="src/app.py") == "src/app.py:4: print('hi')"


def test_search_without_matches_and_with_a_bad_pattern(ws):
    (ws.root / "a.txt").write_text("hello")
    assert search(ws, "zzz") == "No matches found."
    with pytest.raises(ValueError):
        search(ws, "(unclosed")


def test_search_skips_binary_files_and_caps_results(ws):
    (ws.root / "blob.bin").write_bytes(b"\xff\xfe\x00 needle")
    (ws.root / "a.txt").write_text("needle\n" * 5)
    lines = search(ws, "needle", max_results=3).splitlines()
    assert lines[:3] == ["a.txt:1: needle", "a.txt:2: needle", "a.txt:3: needle"]
    assert len(lines) == 4 and "3" in lines[3]


# --- running commands -------------------------------------------------------------------


def test_run_command_reports_the_exit_code_and_both_outputs(ws):
    out = run_command(ws, py_cmd("import sys; print('to stdout'); print('to stderr', file=sys.stderr); sys.exit(3)"))
    assert out.splitlines()[0] == "exit code: 3"
    assert "stdout:" in out and "to stdout" in out
    assert "stderr:" in out and "to stderr" in out


def test_run_command_runs_in_the_workspace(ws):
    (ws.root / "marker.txt").write_text("found me")
    out = run_command(ws, py_cmd("print(open('marker.txt').read())"))
    assert out.splitlines()[0] == "exit code: 0"
    assert "found me" in out


def test_run_command_says_so_when_a_command_hangs(ws):
    out = run_command(ws, py_cmd("import time; time.sleep(30)"), timeout=1)
    assert "timed out" in out.lower()


def test_run_command_with_no_output(ws):
    out = run_command(ws, py_cmd("pass"))
    assert out.splitlines()[0] == "exit code: 0" and "(no output)" in out


# --- output budgets ---------------------------------------------------------------------


def test_truncate_keeps_the_head_and_the_tail():
    text = "A" * 1000 + "B" * 1000
    short = truncate(text, 100)
    assert short.startswith("A" * 50) and short.endswith("B" * 50)
    assert "1900" in short  # says how much was cut
    assert len(short) < 200


def test_truncate_leaves_short_text_alone():
    assert truncate("hello", 100) == "hello"
    assert truncate("x" * 100, 100) == "x" * 100


def test_the_agent_truncates_huge_tool_outputs():
    model = ScriptedModel([tool_call("flood", {}), "done"])
    agent = Agent(model, ToolRegistry([make_tool("flood", lambda: "x" * 50_000)]), max_output_chars=1000)
    agent.run("go")
    result = model.calls[1]["messages"][-1]["content"][0]["content"]
    assert len(result) < 1200 and "truncated" in result


# --- all together -----------------------------------------------------------------------


def test_the_agent_fixes_a_bug_end_to_end(ws):
    (ws.root / "calc.py").write_text("def add(a, b):\n    return a - b\n")
    model = ScriptedModel([
        tool_call("read_file", {"path": "calc.py"}),
        tool_call("edit_file", {"path": "calc.py", "old_text": "return a - b", "new_text": "return a + b"}),
        tool_call("run_command", {"command": py_cmd("from calc import add; print(add(2, 3))")}),
        "Fixed: add now adds.",
    ])
    agent = Agent(model, ToolRegistry(make_coding_tools(ws)))
    assert agent.run("Fix add") == "Fixed: add now adds."
    assert (ws.root / "calc.py").read_text() == "def add(a, b):\n    return a + b\n"
    read_result = model.calls[1]["messages"][-1]["content"][0]["content"]
    assert "     1\tdef add(a, b):" in read_result
    run_result = model.calls[3]["messages"][-1]["content"][0]["content"]
    assert run_result.splitlines()[0] == "exit code: 0" and "5" in run_result
