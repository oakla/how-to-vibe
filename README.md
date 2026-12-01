# How to Vibe

*Build your own coding agent in Python, then learn to use real ones well.*

## What this is

How to Vibe is a free, hands-on course on agentic coding: writing software with AI agents
that read your code, run commands and change files for you. You learn it from both sides.
In the build track you write `mini_agent`, a small coding agent in plain Python, in 11 steps
plus a capstone. In the use track you take a real coding agent through missions on a small
sample project.

The name is a wink. In February 2025 Andrej Karpathy coined "vibe coding": you "fully give
in to the vibes" and "forget that the code even exists", which he thought was fine for
throwaway weekend projects
([Simon Willison's write-up](https://simonwillison.net/2025/Mar/19/vibe-coding/)). A year
later he and Willison were calling the serious version agentic engineering, "the practice of
developing software with the assistance of coding agents"
([Willison's guide](https://simonwillison.net/guides/agentic-engineering-patterns/what-is-agentic-engineering)),
where you stay accountable for what ships. This course takes you from the first to the
second.

One idea holds it together: an agent is a model plus a [harness](docs/glossary.md#harness).
The model only predicts the next message. Everything else (the loop, the tools, permission
checks, context management, memory, hooks) is the harness, and you can build one. Once you
have, the behaviour of real agents stops being magic.

## Who it is for and what you need

University students and early-career developers who know basic Python, a little git and
pytest, and have perhaps used a chat assistant for code.

- Python 3.10 or newer and git, on Windows, macOS or Linux.
- No API key. The build track runs offline and for free: the tests use fake models, you can
  play the model yourself, and scripted demos show every feature at work. Live runs with
  Claude or a local model are optional extras.
- For the use track, a coding agent. Claude Code is recommended; others work too. A Claude
  subscription such as Pro or Max covers Claude Code, but not API calls from your own
  programs ([subscription or API key?](docs/00-start-here.md#subscription-or-api-key)).

## What you will build

You fill in marked stubs, about 450 lines in all, and the tests tell you when each step
works. Step by step, your agent learns to:

1. hold a conversation (a message list that you own and send in full every time)
2. use tools in a loop, with a turn limit against runaway loops
3. read, edit and run code, with output limits
4. ask permission and refuse danger (rules, modes, a scrubbed environment)
5. keep its context under control, with token estimates and compaction
6. remember project instructions from AGENTS.md, and load skills on demand
7. plan with a todo list that survives between sessions
8. delegate to sub-agents with fresh contexts, and run read-only tools in parallel
9. obey hooks: your own scripts, run at fixed points in the loop
10. be measured with evals: trials, graders, pass@k and transcripts
11. use tools from MCP servers (a bonus step)

The capstone asks one question about agents and answers it with your own harness and real
evidence, written up so that someone else can check it.

## What you will practise

The missions use fairshare, a small expense-splitting app with tests, a README and a list of
issues. This command copies it out of the course into a git repository of its own (a folder
called `fairshare-practice` next to the course; add a folder name to choose another):

```bash
python course.py practice
```

The agent works there, so course instructions and answer keys never enter its context. You
explore the code and check what the agent claims, fix bugs test first, write an AGENTS.md,
plan a feature before building it, set permissions and hooks, run a prompt injection drill,
watch context and cost, run agents in parallel git worktrees, review an agent's pull
request, and connect your own MCP server. Claude Code gets exact instructions; for other
agents, each mission says what to look for. One exercise needs no agent at all:
[review the robot](practice/review/README.md), a code review of an agent-style pull request
whose tests pass. Start with [practice/README.md](practice/README.md).

## Quick start

Get the course:

```bash
git clone https://github.com/oakla/how-to-vibe.git
```

```bash
cd how-to-vibe
```

Create a virtual environment and activate it. In bash or zsh (macOS, Linux):

```bash
python3 -m venv .venv
```

```bash
source .venv/bin/activate
```

In PowerShell (Windows):

```powershell
py -m venv .venv
```

```powershell
.venv\Scripts\Activate.ps1
```

Then, on any system, install pytest (the only requirement) and check your setup:

```bash
python -m pip install -r requirements.txt
```

```bash
python course.py
```

It checks Python, pytest and git, lists the ways you can run an agent on this machine, and
shows which steps pass. Now play the model inside the finished agent, in a temporary folder:
fix a failing test using only the agent's tools, then type `/quit`.

```bash
python course.py demo
```

[Start here](docs/00-start-here.md) explains the setup in more detail (including cmd) and
guides your first 15 minutes.

## Course map

One default path: build a piece, then see the real thing. Times are rough guesses for a
typical student.

| Unit | Build | Use (mission) | Rough time |
|---|---|---|---|
| U0 | [Start here](docs/00-start-here.md) and `python course.py demo` | optional: first 15 min of [recon](practice/missions/recon.md) | 45 min |
| U1 | [1. Messages in, message out](docs/steps/01-messages-in-message-out.md) | | 45 min |
| U2 | [2. The agent loop](docs/steps/02-the-agent-loop.md), then the [interlude](docs/interlude-workflows-vs-agents.md) | [recon](practice/missions/recon.md) | 2.5 h |
| U3 | [3. Tools for coding](docs/steps/03-tools-for-coding.md) | [verification-loop](practice/missions/verification-loop.md) | 3 h. Milestone A: "my agent fixed a bug" |
| U4 | [4. Permissions and safety](docs/steps/04-permissions-and-safety.md) | [guardrails](practice/missions/guardrails.md) | 2.5 h |
| U5 | [5. Context is a budget](docs/steps/05-context-is-a-budget.md) | [context-and-cost](practice/missions/context-and-cost.md) | 2 h |
| U6 | [6. Memory and the system prompt](docs/steps/06-memory-and-the-system-prompt.md) | [agent-ready-repo](practice/missions/agent-ready-repo.md) | 2 h |
| U7 | [7. Planning and durable state](docs/steps/07-planning.md) | [spec-and-plan](practice/missions/spec-and-plan.md) | 2.5 h. Milestone B: "the core of a production harness" |
| U8 | [8. Subagents](docs/steps/08-subagents.md) | [parallel-agents](practice/missions/parallel-agents.md) | 2.5 h |
| U9 | [9. Hooks](docs/steps/09-hooks.md) | [hooks](practice/missions/hooks.md) | 2 h |
| U10 | [10. Evals and transcripts](docs/steps/10-evals-and-transcripts.md) | [review-and-delegate](practice/missions/review-and-delegate.md) | 3 h. Milestone C: "measured with evals" |
| U11 | [11. Bonus: MCP](docs/steps/11-bonus-mcp.md) (optional) | [mcp](practice/missions/mcp.md) | 1.5 h |
| U12 | [Capstone](docs/steps/12-capstone.md) | | 4-10 h |

Pick a path:

- Taster (about 3 h): U0, U1 and step 2, then `python course.py restore 3` and the fix-bug
  demo from step 3, plus recon if there is time.
- Core (about 15-20 h): U0 to U7.
- Full (about 25-40 h): everything.
- Build only (no coding agent): the table without the missions.
- Use only (you already have a coding agent): U0, then the missions in this order: recon,
  agent-ready-repo, verification-loop, review-and-delegate, spec-and-plan, guardrails, hooks,
  context-and-cost, parallel-agents, mcp. Each mission links the lesson sections it builds on.

## Run modes

Your agent runs with `python -m mini_agent`, and `--model` chooses who plays the model:

| `--model` | Who plays the model | Cost |
|---|---|---|
| `human` | You ("be the model"): you see exactly what a model sees and type its replies | Free |
| `demo:NAME` | A script, while everything else is your real harness; `--model demo` lists the demos | Free, offline |
| `anthropic` | Claude, through the API, with an API key from the Claude Console | Costs money, billed per token |
| `openai` | A local model behind an OpenAI-compatible server such as Ollama or LM Studio | Free, but weaker and slow on a CPU |

For Claude, also run `python -m pip install -r requirements-live.txt`. A budget guard asks
before a session's estimated spend passes $2; change the limit with `--budget`. With no
`--model`, the CLI uses Claude if it finds credentials, and otherwise explains the options and
lets you play the model. [Ways to run your agent](docs/00-start-here.md#ways-to-run-your-agent)
has the details.

## The reference shelf

- [Glossary](docs/glossary.md): every term the course uses, in plain English
- [Cheat sheet](docs/cheatsheet.md): one page to keep open while you work with any coding agent
- [Python toolbox](docs/python-toolbox.md): the standard-library features the build track uses
- [Toy vs production](docs/toy-vs-production.md): what real harnesses add to mini_agent
- [Interlude: workflows or agents?](docs/interlude-workflows-vs-agents.md): when fixed steps beat an agent
- [Further reading](docs/further-reading.md): articles and papers, grouped by topic
- [Self-assessment](docs/self-assessment.md): ten scenarios to answer now and before the capstone
- [Journal template](docs/journal-template.md): one short, evidence-based entry per unit
- [Teaching notes](docs/teaching-notes.md): for instructors

## Repository layout

```
README.md               this page
course.py               the course helper: python course.py --help
requirements.txt        pytest, all the build track needs
requirements-live.txt   the anthropic package, for live runs with Claude
mini_agent/             your workspace: the agent you build, stubs at first
solutions/mini_agent/   the finished agent, each step's code marked
tests/                  test_stepNN_*.py: the specification for each step
docs/                   start here, the lessons (docs/steps/), the shelf
examples/               the playground project, hooks, an MCP server, evals
practice/               the use track: fairshare, missions, the review
```

Two folders appear later, and git ignores both: `playground/`, where your agent works by
default, and `.backups/`, where `restore` keeps your old code.

## For instructors

The [teaching notes](docs/teaching-notes.md) cover a 3-hour lab built on the Taster path, a
six-week schedule, how to run everything without API credits (scripted demos, be the model,
record once and replay, local models, a shared key with the budget guard), assessment ideas
and academic integrity. The review exercise needs no agent and no credits, so it works as an
in-class task.

## How to get unstuck

- `python course.py test N` runs the tests for step N and shows only the first failure. The
  test names say what each rule is. Never edit the tests: `course.py` warns you if you do.
- Each lesson has three hints, from a nudge to a near-solution. Try for 15 minutes, then the
  hints, then peek.
- `python course.py peek N` prints the reference solution for step N only.
- `python course.py restore N` makes `mini_agent/` match checkpoint N (steps 1 to N solved),
  after backing up your version. Add `--only FILE` to restore one module.
- `mini_agent/` contains AGENTS.md and CLAUDE.md: tutor files that ask a coding assistant to
  explain, hint and review instead of writing the step for you. Instructions are suggestions,
  though. Nothing enforces them except you.
