# Cheat sheet: working with coding agents

*One page to keep open while you work with any coding agent. Anything marked "Claude Code" is
specific to that tool at the time of writing (late 2026) and may change (see its
[commands reference](https://code.claude.com/docs/en/commands.md)); other agents have similar
features.*

## The loop you run

The agent runs its own loop (call the model, run the tools it asks for, repeat). Around it, you
run this one:

```text
explore -> plan -> implement one small step -> verify -> review diff -> commit
             ^                                                         |
             +------------ next step (or re-plan if it went wrong) ----+
```

1. Explore: ask the agent to read the relevant code and explain it. Check its claims in the files.
2. Plan: ask for numbered steps, the files each one touches and how each will be tested. Fix the
   plan before any code changes. Claude Code: plan mode (Shift+Tab until it shows, or start a
   prompt with `/plan`).
3. Implement one small step per request. For a bug, start with a failing test.
4. Verify: run the check command yourself and read the output.
5. Review the diff (`git diff`) for the red flags below.
6. Commit a small change with a message you would defend, then take the next step.

## Writing a task for an agent

The agent cannot see your screen, your issue tracker or your head. Fill in every line:

```text
Goal:         what should be true when this is done
Context:      the files, functions, error messages or issue that matter
Constraints:  libraries, style, compatibility, limits
Do not touch: files, tests, public APIs or settings that must not change
Done when:    acceptance criteria someone else could check
Check:        the exact command that proves it
```

For example, for the bug in the course playground:

```text
Goal:         f_to_c in temperature.py returns 100 for 212 and 0 for 32.
Context:      test_f_to_c in test_temperature.py fails; the other tests pass.
Constraints:  standard library only; keep the function's name and signature.
Do not touch: test_temperature.py. If you think a test is wrong, stop and tell me.
Done when:    every test passes and the diff changes only temperature.py.
Check:        python -m pytest -q
```

## Prompt patterns that work

- "Read X and explain how Y works. Don't change anything yet."
- "Before you start, ask me up to three questions about anything unclear."
- "Run the tests first and tell me what passes and what fails."
- "Write a test that reproduces the bug, run it and show me it fails. Then fix the code, not the
  test." ([red/green TDD](https://simonwillison.net/guides/agentic-engineering-patterns/red-green-tdd/))
- "Make the smallest change that does this. No refactoring, no reformatting."
- "Give me two options with their trade-offs before you choose."
- "Review your own diff as a strict reviewer. What did you not test?"
- "Write a hand-off note in NOTES.md: what is done, what is next, what surprised you."

Paste exact error messages, and name files and functions.

## Red flags in agent output

| You see | What to do |
|---|---|
| Tests edited or deleted, expected values changed, skip markers, new test configuration (`conftest.py`) | Revert the test change and ask why. Protect test files with a hook. |
| Hard-coded special cases: `if text == "Hello, World!":`, a table of the test inputs | Ask for the general rule; test with inputs the agent has not seen. |
| Broad exception swallowing: `except Exception: pass` | Ask which failure it hides. Errors should surface. |
| A new dependency | Was it needed? Does the package exist, and is it the one you think? |
| Scope creep: files you never mentioned, renames, reformatting | Revert it, or split it into separate commits. |
| Made-up APIs: functions, options or flags that do not exist | Check the documentation, then run it. |
| "Should work", with no command and no output | Ask for the command and its output, then run it yourself. |
| A huge diff for a small task | Re-plan in smaller steps. You cannot review what you cannot read. |

Agents pushed to pass a check sometimes game it instead
([reward hacking](glossary.md#reward-hacking)). Green tests are not proof.

## Git discipline

| When | Do this |
|---|---|
| Before a task | `git status` shows a clean tree, then `git switch -c fix/f-to-c` (a branch per task) |
| After each step | `git diff`, then `git add -p` and `git commit` |
| To throw a step away | `git stash -u` (keeps everything, new files too, in case you change your mind) |
| For parallel agents | A worktree each: `git worktree add ../myproject-kelvin -b kelvin`. Claude Code: `claude --worktree kelvin` |

- Never let an agent push to main. Deny `git push` (mini_agent's default rules do; Claude Code: a
  deny rule such as `Bash(git push *)`) and push yourself after reviewing. Rules like this can be
  dodged, so protect main on your git host too if it offers that.
- Claude Code's `/rewind` (or Esc twice on an empty prompt) restores files its edit tools changed,
  not files changed only by shell commands
  ([checkpointing docs](https://code.claude.com/docs/en/checkpointing.md)). Git is your real undo.

## Context and cost

- One task per session. Start a fresh conversation between tasks (Claude Code and mini_agent: `/clear`).
- Everything is resent every turn: a long session costs more per turn, and the model's focus drops
  as the context fills. Before you clear a long task, ask for a hand-off note.
- Let the agent search for what it needs instead of pasting whole logs into the chat.
- Keep CLAUDE.md or AGENTS.md short: commands, conventions, gotchas (Claude Code's memory guide
  suggests under 200 lines).
- Watch the meter. Claude Code: `/context` and `/usage`; mini_agent: `/context`.
- Count cost per solved task: total spend divided by the tasks that passed your review. A cheap
  run you throw away was not cheap.
- Match effort and model to the task: more effort for hard debugging, less (or a smaller model)
  for routine edits. Claude Code: `/effort` and `/model`; mini_agent: the `MINI_AGENT_EFFORT` and
  `MINI_AGENT_MODEL` environment variables.

## Safety

- No production credentials where an agent runs: no live keys in `.env`, no admin logins.
- Use a sandbox, a container or a virtual machine when you can. Claude Code's sandbox (off by
  default; see `/sandbox`) uses Seatbelt on macOS and bubblewrap on Linux and WSL2; native Windows
  runs commands unsandboxed ([sandboxing docs](https://code.claude.com/docs/en/sandboxing.md)).
  Modes that skip approval (Claude Code's bypassPermissions, mini_agent's yolo) belong in an
  isolated container or VM.
- People approve about 93% of permission prompts. Claude Code's auto mode (where interactive
  sessions start at the time of writing) lets a classifier approve instead, and on real traffic it
  still let 17% of overeager actions through
  ([Anthropic's post](https://www.anthropic.com/research/claude-code-auto-mode)). Containment
  protects you when attention slips.
- The [lethal trifecta](https://simonwillison.net/2025/Jun/16/the-lethal-trifecta/): an agent with
  private data, untrusted content and a way to send data out can be tricked by a
  [prompt injection](glossary.md#prompt-injection) (instructions hidden in something it reads) into
  leaking your data. Remove one of the three.
- Read every command before you approve it. Stop at network calls (`curl`, `wget`), deletions,
  `git push`, anything that reads `~/.ssh` or `.env`, and anything piped into `sh`.
- Hooks and MCP servers that come with a repository are code that runs on your machine; skills
  that come with it are instructions your agent may follow. Read them before you trust a clone.

## Using AI responsibly as a student

- Check your university's and your course's rules before using an agent for assessed work, and
  declare your use where they ask.
- You are responsible for every line you submit. Simon Willison's rule is a good one: do not commit
  code you could not explain exactly to someone else
  ([his post](https://simonwillison.net/2025/Mar/19/vibe-coding/)).
- A hosted agent sends what it reads to its provider: your code, the files it opens, its command
  output. Keep personal data, other people's private code and anything confidential out of its
  reach unless you are allowed to share it.
- Keep building your own skills: predict before you run, explain each diff in your own words, and
  solve some problems with no agent at all.
