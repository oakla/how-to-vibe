# Step 3: Tools for coding

*Tools are the agent's interface to your computer: design them for the model, and the model does better work.*

Rough time: about 2 hours (3 with the mission). You'll build `Workspace.resolve`,
`read_file`, `write_file`, `edit_file` and `run_command` in `mini_agent/coding_tools.py`,
`truncate` in `mini_agent/tools.py`, and one line in `Agent.execute_tool_call`. Demo:
`python -m mini_agent --model demo:fix-bug`.

## What you'll see at the end

Milestone A: "my agent fixed a bug". Driven by a scripted model, your harness lists the
playground, runs the tests and sees `test_f_to_c` fail, reads `temperature.py`, fixes an
operator-precedence bug with one exact edit, and runs the tests again: `7 passed`. Every
read, edit and command goes through code you wrote, and the CLI asks you before each one
that could change something. You will also catch the same script claiming success after
you refused its edit, and see why "the file tools stay in their folder" does not mean "the
agent is safe".

## New words

- [Agent-computer interface (ACI)](../glossary.md#agent-computer-interface-aci): the tools an agent works with, and how their results come back to it.
- [Tool definition](../glossary.md#tool-definition): a tool's name, description and input schema; the description is the model's only manual.
- [Context window](../glossary.md#context-window): how much a model can take in per request; every tool output uses some of it, again on every turn.
- [Path confinement](../glossary.md#path-confinement): refusing file paths that resolve to somewhere outside one folder.
- [Sandbox](../glossary.md#sandbox): an operating-system or container boundary that limits what any command can do. mini_agent has none.

## Be the model: bad tools, good tools

First, a thought experiment. Imagine fixing the bug in the playground's `temperature.py`
with one of these tool sets:

- only a shell, so that changing line 11 means writing a `sed` command or a Python
  one-liner and getting the quoting right;
- a `read_file` without line numbers, plus `edit_line(path, number, new_text)`: what
  happens to your line numbers after an edit adds a line?
- a `read_file` that returns all 1,200 lines of `logs/server.log` in one go.

Then play the model with good tools in the finished agent:

```bash
python course.py demo
```

1. As the user, type `The tests fail. Please fix the bug.`
2. As the model, run the tests: `/tool run_command command="python -m pytest -q"`
3. Read just the function: `/tool read_file path=temperature.py start_line=9 max_lines=3`
4. Type `/tool edit_file` and give an `old_text` with the spacing wrong on purpose, such as
   `return fahrenheit-32*5/9`. Approve it and read the error. Then try again, copying the
   text exactly as the file shows it.
5. Bonus: `/tool read_file path=logs/server.log`, then
   `/tool search pattern=ERROR path=logs/server.log`. Compare the token counts.

**Debrief.** Line numbers let you aim, and the window with its note ("showing lines 9-11
of 25; call read_file with start_line=12 to see more") kept the output short. The failed
edit changed nothing and told you exactly how to fix the call. In our run, reading the
first 400 lines of the log added about 5,200 tokens to every later request and still
showed only a third of the file; the search that answered the question added about 230.
(The be-the-model view shortens long results for your eyes; a model gets them in full.)

## Concepts

### The agent-computer interface

The SWE-agent paper (2024) named the interface a language model agent uses to work with a
computer the agent-computer interface, and argued that agents, like people with IDEs, do
better with interfaces built for them
([Yang et al.](https://arxiv.org/abs/2405.15793v3)). Its file viewer shows about 100 lines
at a time, its search gives short results, and its edit command runs a linter and rejects
edits that are not valid syntax. Anthropic's
[Building effective agents](https://www.anthropic.com/research/building-effective-agents)
says to put as much effort into this interface as into interfaces for humans, and to
"poka-yoke your tools": change the arguments so that mistakes are harder to make.

Anthropic's
[Writing effective tools for agents - with agents](https://www.anthropic.com/research/writing-tools-for-agents)
(September 2025) adds: build a few thoughtful tools rather than one per API endpoint,
write descriptions as if for a new hire, return helpful error messages, and keep outputs
token-efficient with pagination, filtering and truncation. mini_agent has six coding
tools, and their descriptions near the bottom of `coding_tools.py` are all the
documentation the model gets. Read them.

### Edits by exact text

`edit_file(path, old_text, new_text)` asks the model to copy the text it wants to change.
Edits by line number break as soon as an earlier edit shifts the lines. Rewriting a whole
file costs output tokens, invites accidental deletions, and a long write can be cut off by
`max_tokens` (step 2). An exact match must occur once: no match means the model's copy is
wrong or out of date, several mean it is ambiguous. Either way the tool refuses, says how
to fix the call, and leaves the file alone.

### Windows, line numbers and output budgets

`read_file` numbers lines like `cat -n`, so the model can point at them, and shows a
window (400 lines by default) with a note saying how to read on. Long output goes through
`truncate`, which keeps the head and the tail: the start shows what ran, the end how it
ended (the test summary, the last line of a traceback). `run_command` cuts its report to
20,000 characters, and the agent cuts every tool's output to `max_output_chars` (20,000 by
default), whatever the tool. Every token a tool returns is sent again on every later turn.

### Commands that cannot hang

The provided `_run_shell` closes stdin, so a command that waits for keyboard input fails
instead of hanging, and it stops a command (and anything it started) after a timeout. Your
`run_command` reports the exit code first, then stdout and stderr, so the model can tell
success from failure.

### Read-only or not; bash or dedicated tools

`read_file`, `list_files` and `search` are marked `read_only=True`. The others are not, and
`run_command` never is, because the harness cannot know what a command will do. Step 4 lets
read-only tools run without asking, and step 8 runs them in parallel.

Why not give the agent only bash, as mini-SWE-agent does? Bash gives breadth but hands the
harness an opaque string. A dedicated tool gives it typed arguments that it can gate,
show to a human, audit, check for staleness (refuse an edit if the file changed since it
was read) and run in parallel. Anthropic's rule of thumb: start with bash for breadth,
and promote the actions you need to gate, render, audit or parallelise.

### Path confinement is not a sandbox

`Workspace.resolve` keeps the file tools inside the workspace: it resolves `..` and
symbolic links, then refuses anything outside the root. But `run_command` runs a real
shell with your permissions. We gave a workspace `ws` a neighbour file `secret.txt`, then
called your two tools from a script:

```
read_file raised PermissionError: '../secret.txt' is outside the workspace (/tmp/x/ws)
exit code: 0
stdout:
my password
```

The first line is `read_file` refusing `../secret.txt`. The rest is `run_command` printing
the same file with a one-line Python command. That is why, until step 4, the CLI asks you
before every call of a tool that can change things, `run_command` included. Step 4 adds
permission rules and a scrubbed environment, and explains real sandboxes.

## Your task

Write the stubs in `mini_agent/coding_tools.py` (`Workspace.resolve`, `read_file`,
`write_file`, `edit_file`, `run_command`) and `truncate` in `mini_agent/tools.py`, then add
one line to `Agent.execute_tool_call`. The docstrings give the exact formats. `list_files`
and `search` are provided: read them, because they use `resolve` and show the conventions.
Some stubs list later additions (`run_command` shows step 4's line): ignore those for now.

**Part A: confinement, reading and writing.** The tests in
`tests/test_step03_coding_tools.py` check (part of each test's name in brackets):

- `resolve` joins relative paths to the root, allows the root itself and absolute paths
  inside it (`resolve_keeps_paths_inside_the_workspace`), and raises `PermissionError` for
  `..` that climbs out (`resolve_refuses_to_climb_out`), absolute paths outside
  (`resolve_refuses_absolute_paths_outside`) and symlinks that point outside
  (`resolve_refuses_a_symlink_that_points_outside`).
- `read_file` formats each line as `f"{number:>6}\t{text}"` (`read_file_numbers_the_lines`),
  shows `max_lines` lines from `start_line` plus a final note with the next start line and
  the total (`read_file_shows_one_window_and_says_how_to_see_more`), returns
  `"(empty file)"` for an empty file (`read_file_empty_file`), and raises
  `FileNotFoundError`, `IsADirectoryError` or `PermissionError` (`read_file_errors`).
- `write_file` creates missing folders and names the file with forward slashes (use
  `ws.relative`) (`write_file_creates_missing_folders`), and refuses paths outside
  (`write_file_refuses_to_write_outside`).

Break point. Run Part A's tests with pytest; the provided `list_files` and `search` pass
too once `resolve` works, so expect `16 passed, 12 deselected`. Then take a break if you
like.

```bash
python -m pytest tests/test_step03_coding_tools.py -k "resolve or read_file or write_file or list_files or search"
```

**Part B: editing, running and output budgets.**

- `edit_file` replaces exactly one match (`edit_file_replaces_one_exact_match`). No match
  raises `ValueError` with "not found" in the message (`edit_file_explains_a_missing_match`);
  several matches raise `ValueError` with the count and leave the file unchanged
  (`edit_file_refuses_an_ambiguous_match_and_says_how_many`); an empty `old_text` raises
  `ValueError`, and a missing file `FileNotFoundError` (`edit_file_other_errors`).
- `run_command` starts with the line `exit code: N`, then `stdout:` and `stderr:` sections
  (`run_command_reports_the_exit_code_and_both_outputs`), runs in the workspace
  (`run_command_runs_in_the_workspace`), says "timed out" when the timeout hits
  (`run_command_says_so_when_a_command_hangs`) and `(no output)` when there is none
  (`run_command_with_no_output`). Set `env = None` and pass it to `_run_shell`; step 4 adds
  one line there.
- `truncate` keeps `limit // 2` characters from each end with a marker line between them
  that contains the word "truncated" and the number of characters cut
  (`truncate_keeps_the_head_and_the_tail`), and returns text no longer than `limit`
  unchanged (`truncate_leaves_short_text_alone`).
- The agent truncates every tool's output to `self.max_output_chars`
  (`the_agent_truncates_huge_tool_outputs`).
- Everything together fixes a bug (`the_agent_fixes_a_bug_end_to_end`).

Where the line goes in `Agent.execute_tool_call` (this is checkpoint 2's code):

```python
        try:
            output = str(tool.function(**tool_input))
            is_error = False
        except Exception as exc:  # the model reads the error and can correct its next call
            output = f"Error: {type(exc).__name__}: {exc}"
            is_error = True
        # TODO(step 9): post_tool_use hooks can add feedback for the model
        # TODO(step 3): never let one huge output flood the context window
        return self._tool_result(call_id, output, is_error=is_error)
```

If you wrote step 2 yourself, the TODO line is not there: put the truncation just before
that final `return`, so it covers normal output and error messages alike. Then run all of
step 3's tests:

```bash
python course.py test 3
```

## Hints

Try on your own for 15 minutes first, then open one hint at a time.

<details><summary>Hint 1: let pathlib do the work</summary>

`root / path` joins (and an absolute `path` simply replaces the root), `.resolve()`
removes `..` and follows symlinks, and `.parents` lists every folder above a path. For
`read_file`, `splitlines()` and a slice give you the window. For `edit_file`,
`str.count` tells you how many matches there are.
</details>

<details><summary>Hint 2: the shape of each function</summary>

- `resolve`: resolve the joined path; it is allowed if it equals the root or the root is
  one of its parents. Compare paths, not strings: `/tmp/ws-old` starts with `/tmp/ws`.
- `read_file`: resolve, check for a folder, then a missing file, read, return early for
  an empty file or a `start_line` past the end, number the window, and add the note if
  lines were left out after it.
- `edit_file`: resolve, check, read, count, replace once with `text.replace(old, new, 1)`,
  write, confirm. Writing with `newline=""` stops Python on Windows from turning every
  `\n` into `\r\n`.
- `run_command`: collect the parts in a list, join them with newlines, and pass the
  result through `truncate(..., 20_000)`.
- `truncate`: with `half = limit // 2`, the number cut is `len(text) - 2 * half`.
</details>

<details><summary>Hint 3: nearly there</summary>

```python
candidate = (self.root / path).resolve()
if candidate != self.root and self.root not in candidate.parents:
    raise PermissionError(f"{path!r} is outside the workspace ({self.root})")
```

For `truncate`: `f"{text[:half]}\n... [{cut} characters truncated] ...\n{text[-half:]}"`.
For a timeout, `_run_shell` returns `None` as the exit code.
</details>

Still stuck? `python course.py peek 3` shows the reference solution for this step only.

## See it work

```bash
python -m mini_agent --model demo:fix-bug
```

Answer `y` at each permission prompt: until step 4 the CLI asks before every command and
every change. Watch the steps: `list_files`, then `run_command` with `exit code: 1` and
`.F.....`, then `read_file` with numbered lines, the edit, and finally `exit code: 0` and
`7 passed`. Milestone A: your agent fixed a bug.

Now run it again and answer `n` at the `edit_file` prompt. Read the final message, then the
test output just above it.

Questions about what you saw:

1. Which calls only looked, and which could change something? Which did the CLI ask about?
2. In the second run, what does the final message claim, and what does the transcript
   show? Whose job is it to notice?
3. Why does the script run the tests before it reads any code?

Then be the model in your own agent:

```bash
python -m mini_agent --model human
```

It works in `playground/`, created the first time (`python course.py playground --reset`
starts it again). Fix the bug through your own tools, then try this as the model to watch
`resolve` say no: `/tool read_file path=../course.py`

## How real harnesses do it

Claude Code's built-in tools include Read, Write, Edit, Bash, Glob, Grep, WebSearch and
WebFetch: the set the Claude Agent SDK packages for your own agents
([Agent SDK](https://code.claude.com/docs/en/agent-sdk/overview.md)). Note the dedicated
Edit tool next to Bash. Claude Code caps tool responses at 25,000 tokens by default
([Writing effective tools](https://www.anthropic.com/research/writing-tools-for-agents)).
Dedicated tools pay off in other ways too: Claude Code's `/rewind` restores edits made
with its file tools, but it does not track changes made by Bash commands, so for those you
need git ([checkpointing](https://code.claude.com/docs/en/checkpointing.md)).

See the real thing: [practice/missions/verification-loop.md](../../practice/missions/verification-loop.md).

## Check and reflect

<details><summary>1. Why is <code>str(candidate).startswith(str(root))</code> not a safe check?</summary>

A neighbouring folder such as `/tmp/ws-old` starts with `/tmp/ws` and would pass. Compare
paths: `root in candidate.parents`.
</details>

<details><summary>2. edit_file says old_text appears 3 times. What should the model do, and why not replace all three?</summary>

Add surrounding lines until the text matches once. Replacing all three could change code
the model never looked at.
</details>

<details><summary>3. Why keep both the head and the tail of a long test log?</summary>

The head shows what ran; the tail shows how it ended, where pytest prints its summary and
the end of each traceback.
</details>

<details><summary>4. After this step, is your agent sandboxed?</summary>

No. The file tools are confined to the workspace, but `run_command` can read, write or
delete anything your account can. Step 4 adds guard rails.
</details>

<details><summary>5. When would you give an agent nothing but bash?</summary>

When breadth matters more than control and the agent runs somewhere disposable, such as a
container. You give up gating, auditing and parallel runs of individual actions.
</details>

Journal prompt: which of your tools do you most expect a real model to misuse, and what
would you change in its description or its errors to prevent that?

## Going further

<details><summary>Stretch exercises and reading</summary>

- Staleness check: remember what `read_file` showed, and make `edit_file` refuse to edit a
  file that changed since the model last read it.
- Syntax check: after an edit to a `.py` file, try `compile()` on the new text and refuse
  the edit if it does not parse, as SWE-agent does.
- Make a description worse (set `EDIT_FILE_DESCRIPTION` to `"Edit a file."`), then play
  the model. What do you get wrong without the full description?
- Read the [SWE-agent paper](https://arxiv.org/abs/2405.15793v3) and its
  [ACI documentation](https://princeton-nlp.github.io/SWE-agent/background/aci), and
  [mini-SWE-agent](https://github.com/SWE-agent/mini-swe-agent) for the bash-only extreme.
</details>

Next: [Step 4: Permissions and safety](04-permissions-and-safety.md).
