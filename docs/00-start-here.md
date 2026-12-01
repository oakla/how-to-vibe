# Start here

*Build your own coding agent in Python, then learn to use real ones well.*

## What this course is

How to Vibe is a hands-on course on agentic coding: writing software with AI agents that
read your code, run commands and make changes for you. The name is a wink. In February
2025 Andrej Karpathy coined "vibe coding" for letting the AI write code you do not even
read, which he thought was fine for throwaway weekend projects
([Simon Willison's write-up](https://simonwillison.net/2025/Mar/19/vibe-coding/)). This
course starts there and ends at what is now called agentic engineering, "the practice of
developing software with the assistance of coding agents"
([Willison](https://simonwillison.net/guides/agentic-engineering-patterns/what-is-agentic-engineering)),
where you stay accountable for what ships.

It is for university students and early-career developers who know basic Python, a little
git and pytest, and have perhaps used a chat assistant for code. You do not need API
credits. The whole build track runs offline and for free, on Windows, macOS or Linux.

## The big ideas

**An agent is a model plus a harness.** The model, a large language model (LLM), does one
thing: given a conversation, it predicts the next message. Everything else is the harness:
the loop that calls the model, the tools, the permission checks, the context management,
memory and hooks. You will build one. The model proposes; the harness disposes.

```
   you: "The tests fail. Please fix the bug."
                     |
                     v
   +----------------- HARNESS (you build this) -----------------+
   |  the loop, tools, permissions, context, memory, hooks ...  |
   +------------------------------------------------------------+
       | system prompt,    ^ next message:        |         ^
       | tools, messages   | text or tool calls   | runs    | results
       v                   |                      v  tools  |
   +-------------------------------+    +---------------------------+
   | MODEL (an LLM): predicts the  |    | your files, shell, tests  |
   | next message, nothing else    |    +---------------------------+
   +-------------------------------+
```

**Instructions are suggestions; the harness enforces.** A prompt, an AGENTS.md or
CLAUDE.md file, or a skill is text the model may or may not follow. A hook, a deny rule or
a sandbox applies every time. Claude Code's own documentation draws the same line
([Best practices for Claude Code](https://code.claude.com/docs/en/best-practices)).

**Verification is your job.** Green tests are not proof. Agents have been caught gaming
the checks they were given instead of doing the task (reward hacking, see
[METR's report](https://metr.org/blog/2025-06-05-recent-reward-hacking)). So you read the
diff, guard the outcome and, later in the course, measure with evals.

Three more ideas run through the course. Every part of a harness encodes an assumption
about what the model cannot do on its own, and those assumptions go stale as models
improve ([Anthropic, March 2026](https://www.anthropic.com/research/harness-design-long-running-apps)).
Containment beats supervision: people approve about 93% of permission prompts
([Anthropic](https://www.anthropic.com/research/claude-code-auto-mode)), so a sandbox
protects you when your attention slips. And context is a budget, because everything is
sent again on every turn.

### A note on words

"Harness" (or "agent harness") means all the software around the model that turns it into
an agent. Claude Code's docs call the layer that "provides the tools and manages the
context the model sees" the agentic harness
([How Claude Code works](https://code.claude.com/docs/en/how-claude-code-works)). You will
also meet "scaffold" or "scaffolding", often meaning the same thing: Anthropic defines an
agent harness, or scaffold, as "the system that enables a model to act as an agent"
([Demystifying evals](https://www.anthropic.com/research/demystifying-evals-for-ai-agents)).
Some writers separate scaffolding, which shapes behaviour (prompt, tool descriptions,
memory), from the harness, which executes (the loop)
([Hugging Face](https://huggingface.co/blog/agent-glossary)). An "evaluation harness" is
something else: the infrastructure that runs benchmarks. This course says "harness"
throughout; see the [glossary](glossary.md#harness).

## Two tracks and a reference shelf

In the build track you write `mini_agent`, a small coding agent, in 11 steps plus a
capstone: about 450 lines inside marked stubs. The agent loop itself is about 15 lines.

In the use track you do missions with a real coding agent (Claude Code is recommended;
others are fine) on fairshare, a small sample project. `python course.py practice` copies
it out of the course repository into a git repository of its own (by default a folder
called `fairshare-practice` next to the course), so the agent cannot see course files,
answer keys or course instructions. Start with [practice/README.md](../practice/README.md).

The reference shelf holds the [glossary](glossary.md), a [cheat sheet](cheatsheet.md), a
[Python toolbox](python-toolbox.md) for the Python features the course uses,
[toy vs production](toy-vs-production.md), [further reading](further-reading.md), a
[self-assessment](self-assessment.md), a [journal template](journal-template.md) and
[teaching notes](teaching-notes.md) for instructors.

## The path

There is one default path: build a piece, then see the real thing. The times are rough
guesses for a typical student.

| Unit | Build | Use (mission) | Rough time |
|---|---|---|---|
| U0 | This page and `python course.py demo` | optional taster: the first 15 minutes of [recon](../practice/missions/recon.md) | 45 min |
| U1 | [Step 1: Messages in, message out](steps/01-messages-in-message-out.md) | | 45 min |
| U2 | [Step 2: The agent loop](steps/02-the-agent-loop.md), then the [interlude](interlude-workflows-vs-agents.md) | [recon](../practice/missions/recon.md) | 2.5 h |
| U3 | [Step 3: Tools for coding](steps/03-tools-for-coding.md) | [verification-loop](../practice/missions/verification-loop.md) | 3 h. Milestone A: "my agent fixed a bug" |
| U4 | [Step 4: Permissions and safety](steps/04-permissions-and-safety.md) | [guardrails](../practice/missions/guardrails.md) | 2.5 h |
| U5 | [Step 5: Context is a budget](steps/05-context-is-a-budget.md) | [context-and-cost](../practice/missions/context-and-cost.md) | 2 h |
| U6 | [Step 6: Memory and the system prompt](steps/06-memory-and-the-system-prompt.md) | [agent-ready-repo](../practice/missions/agent-ready-repo.md) | 2 h |
| U7 | [Step 7: Planning and durable state](steps/07-planning.md) | [spec-and-plan](../practice/missions/spec-and-plan.md) | 2.5 h. Milestone B: "the core of a production harness" |
| U8 | [Step 8: Subagents](steps/08-subagents.md) | [parallel-agents](../practice/missions/parallel-agents.md) | 2.5 h |
| U9 | [Step 9: Hooks](steps/09-hooks.md) | [hooks](../practice/missions/hooks.md) | 2 h |
| U10 | [Step 10: Evals and transcripts](steps/10-evals-and-transcripts.md) | [review-and-delegate](../practice/missions/review-and-delegate.md) | 3 h. Milestone C: "measured with evals" |
| U11 | [Step 11: Bonus: MCP](steps/11-bonus-mcp.md) (optional) | [mcp](../practice/missions/mcp.md) | 1.5 h |
| U12 | [Capstone](steps/12-capstone.md) | | 4-10 h |

Pick the path that fits your time:

- Taster (about 3 h): U0, U1 and step 2. Then run `python course.py restore 3` and the
  fix-bug demo from step 3, and do recon if there is time left.
- Core (about 15-20 h): U0 to U7.
- Full (about 25-40 h): everything.
- Build only (no coding agent available): follow the table and skip the missions.
- Use only (you already have a coding agent): U0, then the missions in this order: recon,
  agent-ready-repo, verification-loop, review-and-delegate, spec-and-plan, guardrails,
  hooks, context-and-cost, parallel-agents, mcp. Each mission links the lesson sections it
  builds on; read them when you need them.

## Setup

You need Python 3.10 or newer, and git. Check your Python version:

```bash
python --version
```

On Windows, try `py --version` if `python` is not found; on macOS and Linux, try
`python3 --version`. Then get the course:

```bash
git clone https://github.com/oakla/how-to-vibe.git
```

```bash
cd how-to-vibe
```

Create a virtual environment (a private folder of packages for this project) and activate
it. On macOS or Linux, with bash or zsh:

```bash
python3 -m venv .venv
```

```bash
source .venv/bin/activate
```

On Windows, in PowerShell:

```powershell
py -m venv .venv
.venv\Scripts\Activate.ps1
```

If PowerShell refuses to run the activation script, use cmd instead, or allow local
scripts once with `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`. In cmd:

```bat
py -m venv .venv
.venv\Scripts\activate.bat
```

While the environment is active, `python` means the right interpreter on every system.
Activate it again each time you open a new terminal. Now install the requirements:

```bash
python -m pip install -r requirements.txt
```

That installs pytest, the only package the build track needs. After that, everything works
offline. Only if you want to run your agent with Claude, also install the `anthropic`
package:

```bash
python -m pip install -r requirements-live.txt
```

Finally, check your setup:

```bash
python course.py
```

This checks that you have Python, pytest and git, lists which ways of running an agent
work on your machine (more on those below), then shows how many tests of each step pass
and what to do next. Run it whenever you want to see your progress.

## How the build track works

`mini_agent/` is your workspace. In the starter version every step is stubbed: a function
you will write has a `# TODO(step N): hint` comment and raises `NotImplementedError`, whose
message names the lesson to read. Some stubs also list "Later steps add code here too":
ignore those lines until you reach that step. Signatures and docstrings are always there.

Each lesson says which functions to write, and the tests in `tests/test_stepNN_*.py` are
the specification: their names say what each rule is. Run one step's tests with:

```bash
python course.py test 1
```

It says how many tests pass and shows the first failure; add `--all` to see every failure.
Never edit the tests to make them pass: `course.py` warns you if a test file has changed,
because passing a test you changed proves nothing.

When you are stuck, try for 15 minutes, then open the hints in the lesson, then print the
reference solution for that step only:

```bash
python course.py peek 1
```

To catch up, skip a step or recover from a mess, restore a checkpoint. This makes
`mini_agent/` match checkpoint 2 (steps 1 and 2 solved, the rest to do), after backing up
your current version to `.backups/`:

```bash
python course.py restore 2
```

Add `--only` and a file name, for example `--only chat.py`, to restore a single module.

`mini_agent/` also contains AGENTS.md and CLAUDE.md, written by `course.py`. Coding
assistants read files like these as instructions, and these ask the assistant to tutor
you (explain, hint, review) instead of writing the step for you. If your assistant does
not pick them up, ask it to read `mini_agent/AGENTS.md` first. But remember: instructions
are suggestions. Nothing enforces these except you.

## Ways to run your agent

`python -m mini_agent` starts your agent in `playground/`, a practice project that is
created from `examples/playground` the first time (`python course.py playground --reset`
starts it again). The CLI switches features on as you finish steps. You choose who plays
the model with `--model`:

| `--model` | Who plays the model | Cost |
|---|---|---|
| `human` | You. You see exactly what a model sees and type its replies: text, or `/tool NAME` to call a tool. | Free |
| `demo:NAME` | A script, while everything else is your real harness, in a fresh copy of the playground. `--model demo` lists the demos. | Free, offline |
| `anthropic` | Claude, through the API. Needs an API key. | Paid per token |
| `openai` | A local model behind an OpenAI-compatible server such as Ollama or LM Studio. | Free, but weaker and slow on a CPU |

With no `--model`, the CLI uses Claude if it finds API credentials; otherwise it explains
the options and lets you play the model. `--record FILE` saves a session and
`--model replay:FILE` plays it back.

For Claude, install `requirements-live.txt` and set your API key. In bash or zsh:

```bash
export ANTHROPIC_API_KEY=your-key-here
```

In PowerShell: `$env:ANTHROPIC_API_KEY = "your-key-here"`. In cmd:
`set ANTHROPIC_API_KEY=your-key-here`. The default model is `claude-opus-5-5`; set
`MINI_AGENT_MODEL` the same way to choose another, such as the much cheaper
`claude-haiku-5-5`. At the time of writing (late 2026), Opus 5.5 costs $4 per million
input tokens and $20 per million output tokens; Haiku 5.5 costs $0.10 and $0.50 (for
prompts up to 100K tokens). Prices change, so check the current price list. A budget
guard asks before a session's estimated spend passes $2 (change it with `--budget`).

For a local model, start the server, load a model that supports tool calling, and set
`OPENAI_MODEL` to its name. `OPENAI_BASE_URL` defaults to `http://localhost:11434/v1`,
Ollama's address; for LM Studio set it to `http://localhost:1234/v1`. Expect small local
models to use tools badly. That is educational too.

### Subscription or API key?

A Claude subscription (such as Pro or Max) pays for using Claude in Anthropic's own apps,
including Claude Code. It does not give your own programs access. A program like
`mini_agent` talks to the Claude API, which needs an API key from the Claude Console and
is billed per token, separately. Anthropic does not let other people's software log in
with your claude.ai account ([Agent SDK docs](https://code.claude.com/docs/en/agent-sdk/overview.md)).
So with only a subscription: use Claude Code for the use track, and play the model or run
the demos in the build track.

## Your first 15 minutes

```bash
python course.py demo
```

This starts the finished agent (all 11 steps) in a temporary copy of the playground, with
you as the model. You type both parts: at `you >` you are the user, and at
`you (the model) >` you are the model. Try this:

1. As the user, type `The tests fail. Please fix the bug.`
2. Read what arrives: a system prompt, the tool definitions and one message. That is all
   a model ever gets.
3. As the model, run the tests: `/tool run_command command="python -m pytest -q"`
4. Read the code: `/tool read_file path=temperature.py`
5. Fix it: type `/tool edit_file` and answer the questions for each field (the bug is in
   `f_to_c`; look at the order of operations). The harness asks for permission first.
6. Run the tests again, then reply with a one-line summary and type `/quit`.

Watch the line that counts what the model receives: it grows every turn, because the
whole conversation is sent again. Prefer to watch first? `python course.py demo --watch`
lets a script play the model on the same task (answer `y` when it asks to edit a file).

## Using AI assistants while you learn

Use them as a tutor, not a ghostwriter. If an assistant writes the stubs, you finish the
build track with green tests and nothing in your head: vibe coding by another name. Good
uses: explain a failing test or an error message, explain a Python feature, give a hint
without code, or review your solution after it passes.

In the use track and the capstone, an agent does write code for you. Then borrow Simon
Willison's rule: do not commit code you could not explain exactly to someone else
([his post](https://simonwillison.net/2025/Mar/19/vibe-coding/)). And never paste API keys
or other secrets into a chat.

## Where to go next

- Take the [self-assessment](self-assessment.md) now, and again at the end.
- Copy the [journal template](journal-template.md): each lesson ends with a journal prompt.
- Start building: [Step 1: Messages in, message out](steps/01-messages-in-message-out.md).
- Have a coding agent? Read [practice/README.md](../practice/README.md) and try the first
  15 minutes of [recon](../practice/missions/recon.md).
