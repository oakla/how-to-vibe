# Capstone: your agent, measured

*Pick one question about agents, answer it with your own harness and real evidence, and write it
up so that someone else can check it.*

Rough time: 4-10 hours, depending on the option. There are no stubs and no tests this time: you
choose what to build, and the evidence is yours to produce. You'll finish with a README for your
agent, with an eval table, that you can show to anyone.

## What you'll have at the end

A repository with your `mini_agent`, one clear piece of work on top of it, and a README that
says what the agent is, how to run it, what you changed and what you measured. The heart of the
README is a small eval table: how many tasks and trials, the pass rates with their 95% intervals,
tokens per solved task, and a verdict you can defend with transcripts. It is a portfolio piece: it
shows that you can build an agent harness and, harder, that you can tell whether a change made
it better.

## Before you start

1. Run `python course.py` and check that steps 1-10 pass (step 11 too, if your option needs MCP).
   Commit your work, and do the capstone on a branch.
2. Retake the [self-assessment](../self-assessment.md) now, before you choose, as it suggests.
   The questions where you scored lowest point to the option that will teach you the most.
3. Set your budget: the hours you will spend, and, if you use a paid model, the most you will
   spend in dollars. The eval runner has no budget guard, so you have to be the guard.

## Choose a project

| Option | What you do | Size | Cost | Model needed |
|---|---|---|---|---|
| A. Extend the harness | Add a production feature, with tests | 4-6 h | Free | None: tests, scripted demos, replay and human mode |
| B. Resume from a transcript | Record enough to rebuild a session, then add `--resume` | 4-6 h | Free | None: human and replay modes |
| C. Harness autopsy | Explain one long transcript turn by turn | 4-6 h | Free | None to analyse it; any model to record one |
| D. Ablation study | Measure one component on versus off | 6-10 h | Paid API use, or free but slow with a local model | A real model (the demo model checks the plumbing) |
| E. Long-running harness | Sessions that hand over through progress files and git | 8-10 h | The most API use of all | A real model |
| F. Your agent versus Claude Code | The same fairshare issues under one written protocol | 8-10 h | Claude Code (a subscription covers it) plus your agent's model | Claude Code, and a model for your agent |

Costs depend on the model you pick and on how many trials you run. Before any paid run, do one
trial of one task, read the tokens it used, and multiply up. At the time of writing (late 2026),
Claude Opus 5.5 costs $4 per million input tokens and $20 per million output tokens, Claude
Haiku 5.5 $0.10 and $0.50 (for prompts up to 100K tokens); prices change, so check them first.

### A. Extend the harness

Pick a feature that production harnesses have and mini_agent lacks.
[Toy vs production](../toy-vs-production.md) lists them and explains each. Good choices: a
staleness check that refuses to edit a file the model has not read, or that changed since it
read it (that page sketches one); a backup of each file before `write_file` or `edit_file`, with
an `/undo` command; clearing old tool results instead of summarising them; a dual-era MCP client
(step 11's Going further). Put your tests in a folder of your own, such as `capstone_tests/`, and
run them with `python -m pytest capstone_tests`, so they stay apart from the course's tests.

Done when your tests pass, every course test still passes, and a recorded or human-mode session
shows the feature at work. Measure what you can: for example, how many tokens clearing old tool
results saves in `--model demo:long-task`.

### B. Resume a session from its transcript

Make `python -m mini_agent --resume run.jsonl` carry on where a session stopped. Your transcript
cannot do that yet: it has no event for the user's messages, and it keeps the text of thinking
blocks but not their signatures. Decide what a resumable log must hold, add the missing events,
and rebuild `agent.messages` from them. Anthropic's
[Managed Agents](https://www.anthropic.com/research/managed-agents) post draws the same line
between the record and the context: there, a session is an append-only event log kept outside
the context window. Drop thinking blocks you cannot restore, as compaction does, and keep every
`tool_use` paired with its `tool_result`.

Done when a human-mode session survives quitting and resuming, and tests show that rebuilt
histories pass `check_request` from `models.py` (the replay and scripted models run that check,
like the real API, on every request), including a session interrupted in the middle of tool
calls (`repair_history` in `agent.py` shows one way to handle that).

### C. Harness autopsy

Take one long transcript and explain it turn by turn: what the model saw, what it decided, what
the harness added (tool results, truncation, permission denials, hook feedback, compaction) and
where things went wrong. Good sources: a live or human-mode session recorded with
`--transcript`, an eval trial from step 10, or a Claude Code session (its hooks receive a
`transcript_path` that points to the session's record, as step 9 showed).

Done when you have an annotated timeline of 10 to 30 key moments, quoted from the transcript,
and three findings, each with a harness change you propose and the eval or ablation that would
test it. If you have a model, run that eval.

### D. Ablation study

Pick one row of the "Assumptions my harness makes" table in your journal and test it: the todo
list, project memory, the compaction threshold, the task tool, a hook such as
`run_tests_after_edit.py`, or one line of the system prompt. Start from step 10's `ablation.py`.
Use at least ten tasks: the three in `examples/eval_tasks.py` plus seven of your own, drawn
from bugs you met in the course, each with a strict grader. Run each arm at least five times per
task. The demo model only knows the three example tasks, so use it to test the plumbing, then
price the real run with one paid trial.

Done when you have a table (pass rate with 95% interval for each arm, pass^k where reliability
matters, turns, tokens per solved task), the transcripts of the tasks where the arms disagree,
and a verdict: keep, drop, or "cannot tell with this many trials". An honest null result is a
good result.

### E. Long-running harness with progress files

Rebuild the two-part harness from Anthropic's
[Effective harnesses for long-running agents](https://www.anthropic.com/research/effective-harnesses-for-long-running-agents)
(November 2025) on top of mini_agent. A first session, the initializer, writes a feature list as
JSON with a `passes` field set to false for every feature, a progress file and an init script,
and makes the first git commit. Every later session starts with an empty context, reads the
progress file and the git log, picks one failing feature, implements and tests it, commits and
updates the progress file. In the post, the two kinds of session differ only in their first
prompt. Write a script that runs N sessions in a row, each with a fresh `Agent`, in `dont_ask`
mode with allow rules for exactly the commands it needs, inside a container. Start tiny: a
project with three to five features.

Done when you can show the git history, the progress file and a table of features passing after
each session, plus the failure modes you saw (such as declaring victory early, or marking a
feature as passing without testing it) and what tokens each finished feature cost.

### F. Your agent versus Claude Code

Compare two agents on the same issues from `practice/fairshare/ISSUES.md`. Write the protocol
before you run anything:

- which issues (for example #1, #2 and #5) and the exact prompt;
- a fresh copy for every run (`python course.py practice DIR`, with a new folder each time);
- the same limits for both, such as a number of turns or minutes;
- how you will grade: your own held-out tests, written before any run and copied in only to
  grade;
- how many runs per agent and issue (at least three), and what you record: pass or fail, time,
  tokens or cost, diff size and your review notes.

`claude -p "..."` runs Claude Code on one prompt without the interactive interface, which makes
runs easier to repeat ([headless docs](https://code.claude.com/docs/en/headless.md)). Report
pass^k as well as pass@k, and say clearly what you compared: unless both agents use the same
model, you measured model and harness together. Done when you have the protocol, the results
table, and three diffs with your review comments.

## Plan before you build

Write half a page before any code: the question in one sentence; your prediction and why; how
you will measure it (tasks, trials, graders, what counts as a pass); your budget and when you
will stop; and what could make the result meaningless (graders that can be gamed, reused
workspaces, too few trials, a task the model has seen before). Keep the plan in the repository.
It is the first thing a reviewer will ask about.

Agents may help with the capstone, as long as you stay accountable: say in your README what an
agent wrote and how you checked it, and borrow Simon Willison's rule from
[Start here](../00-start-here.md): do not commit code you could not explain exactly to someone
else.

## Rubric

Score each line from 0 to 2, for a total out of 10.

| Criterion | 0 | 1 | 2 |
|---|---|---|---|
| Working code | Does not run | Runs, with few tests or manual steps | Course tests still pass, new code has tests, and one command reproduces each result |
| Evidence | Anecdotes | Numbers without trial counts or uncertainty | Trial counts, pass rates with 95% intervals, pass^k where it matters, tokens per solved task |
| Transcripts | None read | One example quoted | Every surprising number explained with transcript excerpts, including a failure and anything that gamed a grader |
| Honesty | Claims more than the data shows | Mentions limits | Says what the result does not show (few tasks, one model, noise) and what would change the verdict; null results reported as null |
| Safety and cost | A real model with wide permissions on your own machine, no budget | A budget and some care | Unattended runs in a container or throwaway virtual machine, no secrets in the repository, spending reported |

If someone else marks it, expect them to ask for the transcripts behind your numbers, and for a
five-minute demo followed by questions about one design decision.

## The deliverable: a README for your agent

Put it at the top of your fork or your own repository. A skeleton to start from:

```markdown
# <Your agent's name>

One paragraph: what it is, what it can do, and what it cannot.

## Run it
The commands to install it, run the tests, watch a demo and start a live session.

## How it works
One line per part of the harness (the loop, tools, permissions, context, memory, planning,
subagents, hooks, evals, MCP), then what you added and why.

## What I measured
The question, the set-up (model, tasks, trials, graders), the eval table, and the verdict.

## What the transcripts showed
Two or three short excerpts that explain the numbers, including one failure.

## Limits and safety
What the results do not show, where the agent can do damage, how you ran it safely.

## Next
What you would test next, and what would change your mind.
```

The eval table is the core. Here is its shape, filled in with the scripted demo model's numbers
from step 10's ablation:

| Configuration | Tasks x trials | Pass rate (95% interval) | Tokens per solved task |
|---|---|---|---|
| todo_write on | 3 x 5 | 67% (42% to 85%) | 8,569 |
| todo_write off | 3 x 5 | 60% (36% to 80%) | 7,938 |

The honest verdict on that table: no detectable difference in pass rate, since the intervals
overlap almost entirely, and a real token cost for carrying the tool. Your table, from a real
model or a real feature, gets the same treatment. Before you publish, check that no transcript or
log in the repository contains an API key or other secret.

## Wrap up

Write the U12 entry in your [journal](../journal-template.md): your headline result (a number,
and how many trials it rests on), your two self-assessment scores, and the answer that changed
most since U0. Then add one thing to your calendar: when the next model comes out, run your eval
again. Every component of your harness is an assumption about what the model cannot do, and some
of yours are already going stale.

## Going further

<details><summary>Where to go next</summary>

- [Toy vs production](../toy-vs-production.md) walks through what real harnesses add, topic by
  topic, and ends with a section on treating every component as an assumption.
- [Further reading](../further-reading.md) collects the papers and posts this course draws on.
- Turn your best eval tasks into a regression suite and run it on every change you make, as
  Anthropic now does for Claude Code's system prompt.
- Take your option further: a second ablation, a resumed session that survives compaction, or
  your agent against another coding agent on the same protocol.

</details>
