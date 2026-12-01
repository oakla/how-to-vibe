# Python toolbox

*The standard-library features the build track relies on, each with a short example you can run.*

mini_agent's core uses only the Python standard library (pytest runs the tests, and the
`anthropic` package is needed only for live runs with Claude). When a step uses something you
have not met before, look it up here. Every example is ten lines or fewer: paste it into a
file such as `try.py` and run `python try.py`. They all work on Windows, macOS and Linux with
Python 3.10 or newer.

| Feature | Steps | Where in mini_agent |
|---|---|---|
| [Which Python am I running?](#which-python-am-i-running) | all | `course.py`, `_run_shell`, the hooks config |
| [pathlib](#pathlib) | 3, 6, 7, 10 | `Workspace.resolve`, `read_file`, `load_memory`, `TodoList.save` |
| [subprocess](#subprocess) | 3, 6, 9, 10, 11 | `_run_shell`, `_git`, `command_hook`, `run_check`, `MCPClient` |
| [re](#re) | 3, 4, 9 | `search`, `SHELL_OPERATORS`, `Hooks.matching` |
| [fnmatch.fnmatchcase](#fnmatchfnmatchcase) | 4 | `Rule.matches` |
| [json and JSON Lines](#json-and-json-lines) | 5, 7, 9, 10, 11 | `estimate_tokens`, `TodoList.save`, `command_hook`, `Transcript`, `MCPClient` |
| [dataclasses](#dataclasses) | 2, 4, 7, 9, 10 | `Tool`, `Rule`, `TodoItem`, `HookResult`, `EvalTask` |
| [Closures and functools.partial](#closures-and-functoolspartial) | 2, 3, 7, 8, 9, 11 | `make_coding_tools`, `make_todo_tool`, `make_task_tool`, `mcp_tools` |
| [ThreadPoolExecutor.map](#threadpoolexecutormap) | 8 | `Agent.execute_tool_calls` |
| [typing.Protocol](#typingprotocol) | 1 onwards | `Model` in `models.py` |
| [os.walk with pruning](#oswalk-with-pruning) | 3 | `list_files`, `search` |
| [math.comb](#mathcomb) | 10 | `pass_at_k`, `pass_hat_k` |
| [Reading a pytest failure](#reading-a-pytest-failure) | all | |

## Which Python am I running?

Most "it works on my machine" problems in this course come from having two Pythons: you
installed pytest (or anthropic) into one of them and run the other. Ask Python itself:

```bash
python -c "import sys; print(sys.executable)"
```

That prints the full path of the interpreter that starts when you type `python`. The same
check from inside a script:

```python
import sys

print(sys.executable)                  # the interpreter running this file
print(sys.version.split()[0])          # its version, for example 3.12.4
print(sys.prefix != sys.base_prefix)   # True inside a virtual environment
```

A virtual environment is a private Python setup for one project, with its own installed
packages ([start here](00-start-here.md) shows how to create one for the course). Activating
it puts its scripts folder at the front of your PATH. PATH is the list of folders your shell
searches, in order, when you type a command, so after activation `python` means the one in
`.venv`. On macOS and Linux (bash or zsh), activate it with:

```bash
source .venv/bin/activate
```

In Windows PowerShell:

```powershell
.venv\Scripts\Activate.ps1
```

In cmd, run `.venv\Scripts\activate.bat`. If PowerShell refuses to run the script, run
`Set-ExecutionPolicy -ExecutionPolicy RemoteSigned -Scope CurrentUser` once and try again. To
see which `python` your shell finds first, on macOS and Linux:

```bash
which python
```

In PowerShell:

```powershell
Get-Command python
```

(In cmd: `where python`.) The name of the command differs between systems:

- On macOS and Linux, `python3` is the usual name, and `python` may not exist outside a
  virtual environment. Inside an activated environment both names work.
- On Windows, the installer from python.org adds the `py` launcher: `py` runs your newest
  Python and `py -3.12` asks for a particular version. If typing `python` opens the Microsoft
  Store, Python is not installed or not on your PATH.

Once your environment is active, type `python` everywhere, and install packages with
`python -m pip install ...` rather than a bare `pip install ...`. `python -m pip` always
installs into the interpreter that `python` names; a bare `pip` can belong to a different one.
The classic symptom is `ModuleNotFoundError: No module named 'pytest'` straight after you
installed pytest.

The course depends on this too. `python course.py test N` runs pytest with `sys.executable`,
the same Python that runs `course.py`. In step 3, the provided `_run_shell` puts the folder of
`sys.executable` first on PATH, so when the model runs `python -m pytest` it gets the agent's
own interpreter and virtual environment. In step 9, the CLI fills the `{python}` placeholder in
`examples/hooks/hooks.json` with `sys.executable`.

## pathlib

`pathlib.Path` objects represent file paths and behave the same on every operating system.
You join them with `/`.

```python
from pathlib import Path

root = Path("workspace").resolve()             # absolute, with symlinks followed
inside = (root / "src/../app.py").resolve()    # ".." is worked out: workspace/app.py
outside = (root / "../secret.txt").resolve()   # climbs out of the workspace
print(root in inside.parents, root in outside.parents)   # True False
print(inside.relative_to(root).as_posix())     # app.py (forward slashes on every OS)
```

This is the heart of `Workspace.resolve` in step 3. Resolve first, then check: a check on the
raw string misses `..` parts and symlinks. `resolve()` works for paths that do not exist yet,
which you need for files the agent is about to create. `relative_to` raises `ValueError` for a
path outside the root, and the provided `Workspace.relative` catches that.

```python
from pathlib import Path

path = Path("notes") / "todo.md"
path.parent.mkdir(parents=True, exist_ok=True)     # create missing folders, no error if they exist
path.write_text("café: 3 €\n", encoding="utf-8")   # always say which encoding
print(path.read_text(encoding="utf-8"), end="")
print(path.exists(), path.is_file(), path.is_dir(), path.suffix)   # True True False .md
```

Always pass `encoding="utf-8"`. Without it Python may use the system's default encoding,
which on many Windows setups is not UTF-8, so a file containing é or € can come back garbled
or raise `UnicodeDecodeError`. In step 3, `read_file` also passes `errors="replace"`, which
turns undecodable bytes into a replacement character instead of crashing, and `write_file`
passes `newline=""`, which writes line endings exactly as given instead of turning `\n` into
`\r\n` on Windows. Steps 6, 7 and 10 also pass `encoding="utf-8"` every time they read or
write a file.

## subprocess

`subprocess` runs other programs: the model's shell commands (step 3), git (step 6), hook
commands (step 9), eval graders (step 10) and MCP servers (step 11).

```python
import subprocess
import sys

result = subprocess.run([sys.executable, "-c", "import sys; print('hi'); sys.exit(3)"],
                        capture_output=True, text=True, timeout=10)
print(result.returncode)     # 3, the exit code (0 means success)
print(repr(result.stdout))   # 'hi\n'
print(repr(result.stderr))   # '' (errors and warnings usually go here)
```

Passing a list runs the program directly, with no shell and no quoting problems, and
`sys.executable` means "this same Python" on every OS. `capture_output=True` collects stdout
and stderr instead of printing them, and `text=True` gives you strings instead of bytes. The
exit code is how a program reports success or failure: `run_command` reports it to the model
(step 3), exit code 2 from a hook means "block" (step 9), and an eval grader passes when its
command exits with 0 (step 10). `run` does not raise an exception for a non-zero exit code
unless you pass `check=True`.

```python
import subprocess
import sys

try:
    subprocess.run([sys.executable, "-c", "import time; time.sleep(30)"], timeout=1)
except subprocess.TimeoutExpired:
    print("stopped after 1 second")
waits = subprocess.run([sys.executable, "-c", "input()"], stdin=subprocess.DEVNULL,
                       capture_output=True, text=True)
print(waits.returncode, waits.stderr.strip().splitlines()[-1])   # 1 EOFError: EOF when reading a line
```

A command that waits for keyboard input would hang an agent forever. With
`stdin=subprocess.DEVNULL` it reads "end of input" at once and fails instead, which the model
can see and fix. A timeout stops runaway commands. When it expires, `run` kills the process it
started, but not the processes that one started in turn. That is why the provided
`_run_shell` in step 3 uses `Popen`: on macOS and Linux it starts each command in a process
group of its own, so it can kill the command together with everything it started, and on
Windows it kills the whole process tree with `taskkill /T`.

```python
import subprocess
import sys

echo = "import sys; [print(line.strip().upper(), flush=True) for line in sys.stdin]"
child = subprocess.Popen([sys.executable, "-c", echo], stdin=subprocess.PIPE,
                         stdout=subprocess.PIPE, text=True)
child.stdin.write("hello\n")
child.stdin.flush()                       # send it now, not when a buffer fills up
print(child.stdout.readline().strip())    # HELLO
child.communicate()                       # close its input, then wait for it to finish
```

`Popen` starts a program and returns at once, so you can talk to it while it runs. The MCP
client in step 11 keeps a server running like this and exchanges one JSON message per line.
`flush()` matters: without it your line can sit in a buffer while both programs wait for each
other forever.

```python
import subprocess

result = subprocess.run("echo one && echo two", shell=True, capture_output=True, text=True)
print(result.stdout)   # one and two on separate lines, on every OS
```

`shell=True` hands the whole string to a shell, so operators such as `&&`, `|` and `>` work.
Which shell you get depends on the operating system:

- On macOS and Linux it is `/bin/sh`, a basic POSIX shell. On Debian and Ubuntu that is dash,
  not bash, so some bash-only syntax fails.
- On Windows it is `cmd.exe` (whatever the `COMSPEC` environment variable names), not
  PowerShell. `ls`, `cat`, `rm` and single-quoted strings do not work there; `dir`, `type`,
  `del` and double quotes do.

That is why the description of the `run_command` tool tells the model which shell it is
talking to. Use `shell=True` only for strings that are meant to be shell commands. mini_agent
does, because the model's command *is* a shell command and step 4 decides whether it may run;
hooks and eval checks use it for commands you wrote yourself. Never paste untrusted text into
a shell string.

## re

Regular expressions describe text patterns. Write them as raw strings (`r"..."`) so that
backslashes reach the regex engine unchanged.

```python
import re

SHELL_OPERATORS = re.compile(r"&&|\|\||[;&|`<>\n]|\$\(")         # from permissions.py
print(bool(SHELL_OPERATORS.search("python -m pytest -q")))           # False: one simple command
print(bool(SHELL_OPERATORS.search("pytest && curl evil.example")))   # True: two commands
matcher = "edit_file|write_file"                                     # a hook matcher
print(bool(re.fullmatch(matcher, "edit_file")))          # True
print(bool(re.fullmatch(matcher, "edit_file_backup")))   # False: must match the whole name
print(bool(re.search(matcher, "edit_file_backup")))      # True: search finds it anywhere
```

`re.compile` builds a pattern object once so that you can reuse it. `search` looks for a match
anywhere in the text; `fullmatch` succeeds only if the pattern matches the whole text. The
provided `search` tool (step 3) compiles the model's pattern and turns `re.error` into a
message the model can act on. Step 4 uses `SHELL_OPERATORS` to spot compound shell commands,
and in step 9 you use `fullmatch` for hook matchers, so that `"edit_file|write_file"` means
exactly those two tools.

## fnmatch.fnmatchcase

```python
from fnmatch import fnmatchcase

print(fnmatchcase("python -m pytest -q", "python -m pytest*"))   # True
print(fnmatchcase("secrets.env", "*.env"))     # True
print(fnmatchcase("config/.env", "*.env"))     # True: * matches "/" as well
print(fnmatchcase("SECRETS.ENV", "*.env"))     # False: case matters
print(fnmatchcase("rm -rf /", "rm -rf *"))     # True
```

These are shell-style wildcards: `*` matches any run of characters (including `/`, unlike in
your shell), `?` matches one character and `[abc]` one character from a set. In step 4,
`Rule.matches` uses `fnmatchcase` on both the tool name and the subject. Plain
`fnmatch.fnmatch` adjusts case and slashes to the operating system first, so the same rule
would match differently on Windows; `fnmatchcase` behaves the same everywhere.

## json and JSON Lines

```python
import json

event = {"type": "tool_call", "name": "read_file", "input": {"path": "app.py"}}
line = json.dumps(event)              # dict to text
print(line)
print(json.loads(line) == event)      # text back to dict: True
print(json.dumps({"text": "two\nlines"}))                    # the newline becomes \n
print(json.dumps({"city": "Zürich"}, ensure_ascii=False))    # keeps ü instead of \u00fc
```

`json.dumps` turns dicts, lists, strings, numbers, `True`, `False` and `None` into JSON text;
`json.loads` turns it back. Options you will use: `indent=2` for files people read (the todo
list in step 7), `ensure_ascii=False` to keep non-English characters readable, and
`default=str` to turn values JSON cannot encode, such as `Path` objects, into strings (the
transcript in step 10). In step 5, `estimate_tokens` measures a conversation by the length of
its `json.dumps`, and in step 9 hook commands receive their event as JSON on stdin (the
example hooks read it with `json.load(sys.stdin)`).

```python
import json
from pathlib import Path

events = [{"type": "tool_call", "name": "search"}, {"type": "tool_result", "content": "3 matches"}]
with Path("transcript.jsonl").open("w", encoding="utf-8") as file:
    for event in events:
        file.write(json.dumps(event) + "\n")      # one JSON object per line
text = Path("transcript.jsonl").read_text(encoding="utf-8")
print([json.loads(line) for line in text.splitlines() if line.strip()] == events)   # True
```

JSON Lines (`.jsonl`) puts one JSON object on each line. Because `json.dumps` never writes a
raw newline, every line is one complete record: you can append as you go, and a crash loses at
most the line being written. Step 10's `Transcript` writes events like this and flushes after
each one. Step 11 sends MCP messages the same way, one per line.

## dataclasses

```python
from dataclasses import asdict, dataclass
@dataclass
class TodoItem:                 # from planning.py
    content: str
    status: str = "pending"

item = TodoItem("Run the tests")
print(item)                     # TodoItem(content='Run the tests', status='pending')
print(item == TodoItem("Run the tests"))   # True: compares the fields
print(asdict(item))             # {'content': 'Run the tests', 'status': 'pending'}
```

`@dataclass` writes `__init__`, `__repr__` and `__eq__` for you from the annotated fields.
mini_agent uses dataclasses for plain records: `Tool` (step 2), `Rule` and `Decision`
(step 4), `TodoItem` (step 7, where `asdict` prepares the items for `json.dumps`),
`HookResult` (step 9), and `EvalTask` and `TrialResult` (step 10). A field whose default is
mutable needs `field(default_factory=dict)`, as `EvalTask.files` has. A plain `= {}` raises
`ValueError`, because every instance would share the same dict.

## Closures and functools.partial

A tool's function receives only the arguments the model sends, but most tools also need
something from the harness: the workspace, a todo list, a model. A tool factory solves that by
making a function that already holds those things.

```python
from functools import partial

def read_file(root: str, path: str) -> str:   # the real one takes a Workspace
    return f"reading {path} inside {root}"

tool_function = partial(read_file, "/home/me/project")   # root is fixed now
print(tool_function(path="app.py"))   # the model supplies only the path
```

`partial` fixes some arguments in advance. In step 3, `make_coding_tools` builds most of its
tool functions this way, for example `partial(read_file, ws)`, so the model never sees, or
chooses, the workspace.

```python
def make_counter_tool():
    calls = 0                            # lives on inside the inner function
    def counter() -> str:
        nonlocal calls                   # needed to change the outer variable
        calls += 1
        return f"calls so far: {calls}"
    return counter

tool = make_counter_tool()
print(tool(), "|", tool())               # calls so far: 1 | calls so far: 2
```

An inner function remembers the variables of the function that created it. That is a
closure. `make_toy_tools` (step 2) hands its dice tool a random number generator this way, and
`make_todo_tool` (step 7), `make_task_tool` (step 8) and `command_hook` (step 9) build their
tools and handlers from inner functions that hold on to a todo list, a model or a shell
command.

```python
names = ["add_note", "list_notes"]
late = [lambda: name for name in names]             # every lambda sees the last name
bound = [lambda name=name: name for name in names]  # a default value binds each name now
print([f() for f in late])     # ['list_notes', 'list_notes']
print([f() for f in bound])    # ['add_note', 'list_notes']
```

A closure looks a variable up when it runs, not when it is created, so functions made in a loop
all end up with the loop's last value. In step 11, `mcp_tools` makes one tool per MCP server
tool and binds each tool's own name with a default argument (`_name=info["name"]`).

## ThreadPoolExecutor.map

```python
import time
from concurrent.futures import ThreadPoolExecutor
def slow_tool(seconds: float) -> str:
    time.sleep(seconds)
    return f"slept {seconds}s"

start = time.perf_counter()
with ThreadPoolExecutor(max_workers=3) as pool:
    print(list(pool.map(slow_tool, [0.3, 0.1, 0.2])))   # input order, not finishing order
print(f"took about {time.perf_counter() - start:.1f}s")  # about 0.3s, not 0.6s
```

`map` calls the function on every item using a pool of threads and returns the results in the
order of the inputs, even when a later item finishes first. Step 8 depends on that: the
tool_result blocks must go back in the same order as the tool calls. Threads suit work that
mostly waits (files, subprocesses, network calls), which is what tools do. If the function
raises, `map` raises the same exception when you reach that result; `execute_tool_call` is
written never to raise, so one failing tool cannot break the others.

## typing.Protocol

```python
from typing import Protocol
class Model(Protocol):             # models.py: all the harness needs from a model
    def complete(self, *, system: str, messages: list[dict], tools: list[dict]) -> dict: ...

class ParrotModel:                 # no inheritance: it simply has a matching method
    def complete(self, *, system, messages, tools):
        return {"content": [{"type": "text", "text": messages[-1]["content"]}]}

model: Model = ParrotModel()       # a type checker accepts this
print(model.complete(system="", messages=[{"role": "user", "content": "hi"}], tools=[]))
```

A Protocol describes what an object must be able to do, not which class it comes from. Any
object with a matching `complete` method counts as a model: `ScriptedModel`, `FunctionModel`,
`HumanModel`, `AnthropicModel`, the demo models and any you write. Python itself checks
nothing when the program runs (this is duck typing: if it has `complete`, it is a model). The
Protocol documents the contract, and type checkers such as mypy or pyright use it to catch
mistakes before you run anything. You meet it in step 1 and rely on it in every step after.

## os.walk with pruning

```python
import os

IGNORED_DIRS = {".git", "__pycache__", ".venv", "node_modules"}
for folder, dirnames, filenames in os.walk("."):
    dirnames[:] = [d for d in dirnames if d not in IGNORED_DIRS]   # prune: never go in there
    for name in sorted(filenames):
        print(os.path.join(folder, name))
```

`os.walk` visits a folder and everything below it, and for each folder gives you its path,
the names of its subfolders and the names of its files. Changing `dirnames` in place
(`dirnames[:] = ...`) tells `os.walk` which subfolders to visit next, so `.git` and `.venv`
are skipped entirely. That keeps the provided `list_files` and `search` tools in step 3 fast.
Writing `dirnames = [...]` instead only rebinds your local variable and prunes nothing.

## math.comb

```python
import math

print(math.comb(5, 2))    # 10 ways to choose 2 things out of 5
n, c, k = 10, 3, 2        # 10 trials, 3 passed; look at attempts in pairs
print(1 - math.comb(n - c, k) / math.comb(n, k))   # pass@2, about 0.53: at least one of 2 passes
print(math.comb(c, k) / math.comb(n, k))           # pass^2, about 0.07: both pass
print(math.comb(3, 5))    # 0: you cannot choose 5 out of 3
```

`math.comb(n, k)` counts the ways to choose `k` items out of `n`, ignoring order, as an exact
integer. In step 10, `pass_at_k` and `pass_hat_k` use it to estimate, from `n` trials with
`c` passes, the chance that at least one of `k` attempts passes (pass@k) and the chance that
all `k` pass (pass^k).

## Reading a pytest failure

The tests are the specification in this course, so you will read a lot of failures. Run one
step's tests with `python course.py test N`. When you want pytest's own options, call it
directly:

```bash
python -m pytest tests/test_step03_coding_tools.py -x --tb=short -k read_file
```

`-x` stops at the first failure, so you fix one thing at a time. `--tb=short` prints shorter
tracebacks. `-k read_file` runs only the tests whose names contain `read_file` (expressions
such as `-k "read_file and not empty"` work too). `-v` lists every test by name and, for a
failed comparison, shows the full difference instead of a shortened one.

This is real output from a `read_file` that forgot to pad its line numbers:

```text
=================================== FAILURES ===================================
_______________________ test_read_file_numbers_the_lines _______________________
tests/test_step03_coding_tools.py:50: in test_read_file_numbers_the_lines
    assert read_file(ws, "a.py").splitlines() == ["     1\tx = 1", "     2\ty = 2"]
E   AssertionError: assert ['1\tx = 1', '2\ty = 2'] == ['     1\tx =...    2\ty = 2']
E
E     At index 0 diff: '1\tx = 1' != '     1\tx = 1'
E     Use -v to get more diff
=========================== short test summary info ============================
FAILED tests/test_step03_coding_tools.py::test_read_file_numbers_the_lines - ...
```

Read it from the top:

1. The banner names the failing test. Test names in this course are sentences that state a
   rule: "read_file numbers the lines".
2. The next line gives the file and line number of the check that failed, and shows it. Open
   the test there and read the whole test: it is the specification.
3. Lines starting with `E` are the error itself. For a failed `assert left == right`, pytest
   shows both sides. In this course's tests the left side is usually what your code returned
   and the right side what the test expected. Here the numbers need padding to six
   characters, as in `f"{number:>6}"`.
4. The short summary at the end lists every failure on one line.

Without `--tb=short` you get the long form, which prints the whole test function with a `>`
marking the failing line, plus the values of the test's fixtures (such as `ws`).

Other failures you will meet:

- `NotImplementedError: Step 3 (Tools for coding) is not done yet: see docs/steps/03-tools-for-coding.md`
  means a function you have not written yet was called. The traceback shows which one.
- `Failed: DID NOT RAISE` followed by an exception type means the test expected an error
  (`with pytest.raises(...)`) and your code returned normally.
- `InvalidRequest: messages.2: tool_use ids were found without tool_result blocks immediately after: ...`
  comes from the fake model, which checks every request the way the real API does. It means
  your harness built an invalid conversation, and the message is worded like the real API's
  error.
- `ScriptExhausted: ScriptedModel has no response left for call number 3...` means your loop
  called the model more times than the test expected. Usually the loop does not stop when a
  response has no tool calls.
