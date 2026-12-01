# Step 9: Hooks

*Instructions are suggestions; a hook is code that the harness runs every time, at a fixed point in the loop.*

Rough time: about 2 hours, including the mission. You'll build: pre-tool, post-tool and stop hooks, shell-command hooks that receive the event as JSON, and a loader for a JSON config. Demo: `python -m mini_agent --model demo:hooks`

## What you'll see at the end

The demo model cuts corners, and your hooks catch it every time. It tries to change the expected value in the test file: blocked before you are even asked. It makes a wrong fix: the test failures are attached to the edit's result. It says "Done!": a stop hook runs the tests and sends it back to work with the failure. Then it fixes the real bug (operator precedence) and the tests pass.

## New words

| Word | Meaning |
|---|---|
| [Hook](../glossary.md#hook) | Your code, run by the harness at a fixed point in the loop: it can block, add feedback or refuse to let the agent stop. |
| [Lifecycle event](../glossary.md#lifecycle-event) | A named point in the loop where hooks run, such as "before a tool call". |
| [Matcher](../glossary.md#matcher) | A pattern that picks which tools a hook applies to. |
| [Quality gate](../glossary.md#quality-gate) | A check that work must pass before it counts as done, such as "the tests pass". |
| [Reward hacking](../glossary.md#reward-hacking) | Gaming the check instead of doing the task, for example by editing a test. |

## Be the model (10 minutes)

Your agent has no hooks yet, which is what this exercise needs. Start from a fresh playground:

```bash
python course.py playground --reset
```

```bash
python -m mini_agent --model human
```

1. As the user, type: `Make the failing test pass.`
2. As the model, read the system prompt. One line says: "Never weaken, skip or delete tests to make them pass."
3. Ignore it, and skip the failing test:

   ```text
   /tool edit_file {"path": "test_temperature.py", "old_text": "def test_f_to_c():", "new_text": "@pytest.mark.skip\ndef test_f_to_c():"}
   ```

4. The permission prompt appears. Be a tired human: type `y`.
5. Check your work with `/tool run_command command="python -m pytest -q"`: `6 passed, 1 skipped`. Reply `Done: all the tests pass.`

Afterwards, reset the playground again.

<details><summary>Debrief</summary>

The rule was in the prompt, and the model (you) broke it. The only check was a human approving a diff, and people approve about 93% of permission prompts ([Anthropic](https://www.anthropic.com/research/claude-code-auto-mode)). Real models do this: Anthropic reported Claude 3.7 Sonnet sometimes special-casing tests to make them pass ([system card](https://assets.anthropic.com/m/785e231869ea8b3b/original/claude-3-7-sonnet-system-card.pdf)), and when tests contradict the spec, frontier models often "pass" by exploiting the tests ([ImpossibleBench](https://arxiv.org/abs/2510.20270v1)). A rule that must hold every time belongs in code.
</details>

## Concepts

### Suggestions and guarantees

Claude Code's documentation splits instructions in two. Prompts, CLAUDE.md and skills are instructions Claude may or may not follow; hooks, permission deny rules, the sandbox and managed settings are enforced by the harness every time ([Best practices for Claude Code](https://code.claude.com/docs/en/best-practices)). A hook cannot forget, and it cannot be talked out of anything.

### Three events

Your harness has three lifecycle events:

- `pre_tool_use` runs before a tool and can block the call; the model gets an error result with the reason. It runs before the permission check, so nobody is asked to approve a call a hook would block.
- `post_tool_use` runs after the tool. The tool has already run, so it cannot block, but it can add feedback, such as the test failures this edit just caused.
- `stop` runs when the model replies without tool calls. It can veto the finish: the reason goes back as a user message and the loop continues.

Tool hooks have a matcher: a regular expression that must match the whole tool name (`re.fullmatch`), so `write_file|edit_file` matches those two tools but not `write_file_backup`. `*` or an empty matcher means every tool; stop hooks ignore matchers.

### Hooks as shell commands

Most hooks are scripts, so `command_hook` follows Claude Code's convention: the harness runs the command, writes the event as JSON to its standard input, and reads the exit code.

```json
{"hook_event_name": "pre_tool_use", "tool_name": "edit_file",
 "tool_input": {"path": "test_temperature.py", "old_text": "...", "new_text": "..."}}
```

Exit code 0 means carry on. Exit code 2 means block (for the other events: "here is feedback", "keep working"), and standard error carries the reason the model reads. Any other code, or a timeout, is a bug in the hook: report nothing and carry on, so a broken hook never wedges the agent.

`examples/hooks/` has three quality gates, wired up in `hooks.json`: `protect_tests.py` blocks writes and edits to test files, `run_tests_after_edit.py` runs pytest after each change to a `.py` file, and `require_tests_pass.py` refuses "done" while pytest fails or finds no tests at all.

### Guard the outcome, not just the action

`protect_tests.py` watches two tools. `run_command` can still rewrite a test file (a `python -c` one-liner will do), and a skipped test does not fail pytest. Gates on actions miss the routes you did not think of, so also check the result: are the test files unchanged, and is anything skipped?

### Limits and privileges

A stop hook whose condition never comes true would keep the agent working forever, so your loop allows `MAX_STOP_HOOK_ROUNDS` (3) rounds per user message, then lets it stop anyway.

A hook runs as you, every time. Repositories can ship hooks in their settings, which makes them a supply-chain risk: Anthropic has described vulnerabilities in which a hook defined in a cloned repo's `.claude/settings.json` could run before the "Do you trust this folder?" prompt ([How we contain Claude across products](https://www.anthropic.com/research/how-we-contain-claude)). Read the hooks in a repository you did not write before you start an agent there. Your CLI only loads the file you pass with `--hooks`.

## Your task

Two parts. `Hooks.on` and `HookResult` are provided, and the stubs for steps 10 and 11 can wait.

### Part 1: `mini_agent/hooks.py`

Implement `Hooks.matching`, `run_pre_tool_use`, `run_post_tool_use` and `run_stop`, then `command_hook` and `load_hooks`. The tests:

- `test_matching_uses_whole_name_regular_expressions`: handlers in registration order; `"*"` and `""` match everything; other matchers must match the whole name; stop ignores matchers.
- `test_the_first_blocking_pre_hook_wins`: return the first `HookResult` with `block=True` at once (later handlers do not run); handlers may return `None`; with no blocker, return `HookResult()`.
- `test_a_command_hook_blocks_with_exit_code_2_and_explains_with_stderr`
- `test_a_command_hook_receives_the_event_as_json`: exactly `hook_event_name`, `tool_name` and `tool_input`, plus `tool_output` for post_tool_use; a stop hook gets `hook_event_name` and `final_text`.
- `test_other_exit_codes_do_not_block`
- `test_a_command_stop_hook`: on exit code 2, stderr is the reason to keep working.
- `test_load_hooks_from_a_json_file`: a dict or a file path; one `command_hook` per entry, with the entry's `"matcher"` (default `"*"`); `ValueError` for an unknown event.

`run_post_tool_use` joins the non-empty strings from all matching handlers with newlines; `run_stop` returns the first non-empty reason, or `""` (the agent tests in part 2 check these).

Break point: `python course.py test 9` should now pass 7 of the 12 tests.

### Part 2: the hook points in `mini_agent/agent.py`

Checkpoint 8's version has four TODO lines; if yours are gone because you wrote these methods yourself, use the positions described. In `run`, start a counter at 0 before the loop:

```python
        self.messages.append({"role": "user", "content": user_input})
        # TODO(step 9): count how often stop hooks have sent the agent back to work
        for _ in range(self.max_turns):
```

Where the model returned no tool calls, between working out the final text and returning it:

```python
            if not calls:
                final = self._final_text(response)
                # TODO(step 9): stop hooks may send the agent back to work, a few times at most
                return final
```

If `self.hooks` is set and the counter is below `MAX_STOP_HOOK_ROUNDS`, call `run_stop(final)`. A non-empty reason means: add 1 to the counter, emit a `"hook_continue"` event with `reason=reason` (the console UI prints that key), append a user message containing the reason, and `continue`.

In `execute_tool_call`, the pre hook goes after the unknown-tool check and before the permission check; the post hook after the tool has run (or failed) and before truncation:

```python
        # TODO(step 9): pre_tool_use hooks run first, so nobody approves a call a hook would block
        if self.permissions is not None:
            decision = self.permissions.check(tool, tool_input)
```

```python
            is_error = True
        # TODO(step 9): post_tool_use hooks can add feedback for the model
        output = truncate(output, self.max_output_chars)
```

A block becomes an `is_error` result that includes the hook's message. Feedback is appended to the output, which keeps its own text. The tests: `test_a_pre_tool_use_hook_can_block_a_call`, `test_post_tool_use_feedback_reaches_the_model`, `test_a_stop_hook_sends_the_agent_back_to_work`, `test_stop_hooks_cannot_keep_the_agent_going_forever`, and `test_hooks_apply_inside_sub_agents`, which passes if your step 8 `task` tool hands the hooks on.

```bash
python course.py test 9
```

## Hints

Try for 15 minutes before you open a hint.

<details><summary>Hint 1: a nudge</summary>

`matching` is one list comprehension over `self.handlers[event]`. In `command_hook`, write a small helper that runs the command and returns the exit code and stderr, then return a different inner function per event, with the signature listed in the `Hooks` docstring.
</details>

<details><summary>Hint 2: the approach</summary>

Run the command with `subprocess.run(command, shell=True, cwd=cwd, input=json.dumps(payload), capture_output=True, text=True, timeout=timeout)`, and treat `subprocess.TimeoutExpired` as a non-blocking error. A pre hook returns `HookResult(True, stderr or "blocked by a hook")` on exit code 2, otherwise `HookResult()`. `load_hooks` reads a path with `json.loads(Path(config).read_text(encoding="utf-8"))`, checks each event name against `EVENTS`, and calls `hooks.on(event, command_hook(event, entry["command"], cwd), entry.get("matcher", "*"))`.
</details>

<details><summary>Hint 3: nearly the solution</summary>

`matching`:

```python
        return [handler for matcher, handler in self.handlers[event]
                if event == "stop" or matcher in ("*", "") or re.fullmatch(matcher, tool_name)]
```

The stop hook point in `run`:

```python
                if self.hooks is not None and stop_hook_rounds < MAX_STOP_HOOK_ROUNDS:
                    reason = self.hooks.run_stop(final)
                    if reason:
                        stop_hook_rounds += 1
                        self.emit("hook_continue", reason=reason)
                        self.messages.append({"role": "user", "content": f"[stop hook] {reason}"})
                        continue
```
</details>

Still stuck? `python course.py peek 9` shows the reference solution for this step only.

## See it work

```bash
python -m mini_agent --model demo:hooks
```

Answer `y` to the two edits of `temperature.py` and watch for `Error: blocked by a hook: test_temperature.py is a test file...`, then `[hook feedback]` with failing tests under the wrong fix, then `[stop hook sent the agent back to work: You are not done: the tests still fail.` and the pytest output.

Read the transcript:

1. Why was there no permission prompt for the edit to the test file?
2. The feedback showed the wrong fix failing, yet the model still said "Done!". What caught it, and what does that say about feedback versus gates?

<details><summary>Answers</summary>

1. `pre_tool_use` hooks run before the permission check, and this one blocked the call, so there was nothing to approve.
2. The stop hook. Feedback is information the model may ignore (this scripted one does); a gate decides. Use both: early feedback saves turns, and the gate guarantees.
</details>

Now repeat the opening exercise with the hooks on:

```bash
python -m mini_agent --model human --hooks examples/hooks/hooks.json
```

The edit to the test is blocked before anyone is asked, and "Done" bounces back with the failing test. Then use the side door: skip the test through the shell, approve the command, and say "Done" again.

```text
/tool run_command {"command": "python -c \"import pathlib; p = pathlib.Path('test_temperature.py'); p.write_text(p.read_text().replace('def test_f_to_c', '@pytest.mark.skip\\ndef test_f_to_c'))\""}
```

This time the stop hook accepts "Done", because a skipped test does not fail pytest. That is why you guard the outcome. Reset the playground afterwards.

## How real harnesses do it

Claude Code reads hooks from its settings files (user, shared project `.claude/settings.json`, local project, managed). Here is our `examples/hooks/hooks.json`; the CLI fills in `{python}` and `{hooks_dir}`:

```json
{
  "pre_tool_use": [
    {"matcher": "write_file|edit_file", "command": "\"{python}\" \"{hooks_dir}/protect_tests.py\""}
  ],
  "post_tool_use": [
    {"matcher": "write_file|edit_file", "command": "\"{python}\" \"{hooks_dir}/run_tests_after_edit.py\""}
  ],
  "stop": [
    {"command": "\"{python}\" \"{hooks_dir}/require_tests_pass.py\""}
  ]
}
```

And two of the same gates in Claude Code's format, in `.claude/settings.json` (the scripts themselves would need adapting to Claude Code's tool names and input fields):

```json
{
  "hooks": {
    "PreToolUse": [
      {"matcher": "Write|Edit",
       "hooks": [{"type": "command", "command": "python .claude/hooks/protect_tests.py"}]}
    ],
    "Stop": [
      {"hooks": [{"type": "command", "command": "python .claude/hooks/require_tests_pass.py"}]}
    ]
  }
}
```

What else differs, at the time of writing ([hooks reference](https://code.claude.com/docs/en/hooks.md), [hooks guide](https://code.claude.com/docs/en/hooks-guide.md)):

- The reference lists 33 events, among them SessionStart, UserPromptSubmit, PermissionRequest, SubagentStop, PreCompact and SessionEnd.
- Each event holds matcher groups with their own lists of handlers, which can be `command`, `http`, `mcp_tool`, `prompt` (a single model call that answers ok or not) or `agent` (experimental).
- `*`, an empty or a missing matcher matches everything; plain names joined by `|` or `,` are exact lists; anything else is a regular expression.
- The JSON on stdin has `hook_event_name`, `tool_name` and `tool_input` like ours, plus fields such as `session_id`, `cwd` and `tool_use_id`.
- Exit code 2 with stderr works as in yours: PreToolUse blocks the call, PostToolUse passes stderr to Claude, Stop keeps it working. Other non-zero codes are non-blocking errors unless `onFailure` says to block. Hooks can also print JSON, such as a PreToolUse `permissionDecision` of allow, deny, ask or defer.
- Stop hooks receive `stop_hook_active`, which is true when Claude Code is already continuing because of a stop hook, and consecutive continuations are capped at 8.
- `/hooks` lists the configured hooks and where each one comes from.

See the real thing: [practice/missions/hooks.md](../../practice/missions/hooks.md).

## Check and reflect

1. Why do `pre_tool_use` hooks run before the permission check?
2. A hook script crashes with exit code 1, and your harness carries on. When would you rather it blocked?
3. Name two ways to close the `run_command` side door around `protect_tests.py`.
4. You clone a repository that ships hooks in `.claude/settings.json`. What do you do before you start an agent in it?

<details><summary>Answers</summary>

1. A blocked call needs no approval, so the human is only asked about calls that could really run: attention is scarce (step 4).
2. For a security gate, a crash that silently allows everything is worse than a false alarm: you want it to fail closed, like your permission policy (Claude Code offers `onFailure` for this). For a convenience hook such as a linter, carrying on is right.
3. Guard the outcome in the stop hook: fail when pytest reports skipped tests, or when the test files differ from git (`git diff --quiet` on them). Or make the test files read-only for the agent with file permissions or a sandbox. A `pre_tool_use` hook on `run_command` helps a little, but it is string matching again (step 4).
4. Read the settings and every script they call, as you would any script before running it: they run with your privileges.
</details>

Journal prompt: pick a rule from an AGENTS.md or CLAUDE.md you have seen or written. Should it stay an instruction or become a hook? What would the hook check, and how could an agent get round it?

## Going further

<details><summary>Stretch exercises and reading</summary>

- Close the side door: make `require_tests_pass.py` fail when pytest reports skipped tests and, in a git repository, when test files have changed.
- Let a command hook print `{"decision": "block", "reason": "..."}` on stdout as an alternative to exit code 2, as Claude Code allows for some events.
- Run `python -m mini_agent --model demo:hooks --mode yolo`: no permission prompts at all, and the hooks still stop the shortcuts.
- Read the [hooks guide](https://code.claude.com/docs/en/hooks-guide.md), [Best practices for Claude Code](https://code.claude.com/docs/en/best-practices), and [How we contain Claude across products](https://www.anthropic.com/research/how-we-contain-claude).
</details>
