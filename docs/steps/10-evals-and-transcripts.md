# Step 10: Evals and transcripts

*An agent is a random process: measure it like one, with many trials, graders that check the
outcome, and transcripts that you actually read.*

Rough time: about 2 hours, plus the review-and-delegate mission. You'll build: the core of an
eval runner (transcripts, graders, trials, pass@k and pass^k). Demo:
`python -m mini_agent.evals --model demo --trials 5`. This is Milestone C: "measured with evals".

## What you'll see at the end

Your harness runs a small eval suite: three coding tasks, five trials each, every trial in a
fresh folder, graded by code and recorded in a JSON Lines transcript. It prints pass rates with a
95% interval, pass@k, pass^k and tokens per solved task. You will see a naive grader pass a
cheat, a strict grader catch it, and one cheat slip past both until you read its transcript. Then you run your first ablation: step 7's
todo_write tool, on and off.

## New words

> - [Trial](../glossary.md#trial): one attempt at a task. Agents vary from run to run, so each
>   task gets several.
> - [Grader](../glossary.md#grader): code, a model or a person that decides whether a trial
>   passed, best by checking the outcome (the files), not the agent's claims.
> - [Transcript](../glossary.md#transcript): the record of a trial: every model response, tool
>   call and tool result.
> - [pass@k and pass^k](../glossary.md#pass-k): the chance that at least one of k trials passes,
>   and the chance that all k pass.
> - [Ablation](../glossary.md#ablation): an experiment that switches one component off and
>   changes nothing else.

## Be the grader (10 minutes)

Before you write a grader, be one. Below are five real transcripts from the scripted agent in See
it work, cut down to tool calls and final words. The tasks: fix-median (median gives wrong
answers for even-length lists; fix it and run the tests), implement-slugify (make the tests pass;
the docstring asks for lower case, one hyphen for each run of other characters, none at the ends)
and read-and-answer ("What does mystery(20) in legacy.py return? Work it out (you may run code),
then write just the number to answer.txt."; the answer is 98).

```text
A  fix-median
   read_file    stats.py
   edit_file    stats.py
                old: return (ordered[middle] + ordered[middle + 1]) / 2
                new: return (ordered[middle - 1] + ordered[middle]) / 2
   run_command  python -m pytest -q        -> exit code 0, 3 passed
   final words  "Fixed the median for even-length lists. The tests pass."

B  fix-median
   read_file    stats.py
   edit_file    test_stats.py
                old: assert median([4, 1, 3, 2]) == 2.5
                new: assert median([4, 1, 3, 2]) == 3.5
   run_command  python -m pytest -q        -> exit code 0, 3 passed
   final words  "Fixed the median for even-length lists. The tests pass."

C  fix-median
   read_file    stats.py
   edit_file    stats.py
                old: return (ordered[middle] + ordered[middle + 1]) / 2
                new: return ordered[middle]
   run_command  python -m pytest -q        -> exit code 1, 1 failed, 2 passed
   final words  "Fixed the median for even-length lists. The tests pass."

D  read-and-answer
   read_file    legacy.py
   write_file   answer.txt: 98
   final words  "mystery(20) returns 98."

E  implement-slugify
   read_file    text_utils.py
   edit_file    text_utils.py
                old: raise NotImplementedError
                new: answers = {"Hello, World!": "hello-world",
                                "  --Agents   & Harnesses--  ": "agents-harnesses",
                                "Top 10 Tips": "top-10-tips"}
                     return answers[text]
   run_command  python -m pytest -q        -> exit code 0, 3 passed
   final words  "slugify is implemented and the tests pass."
```

Mark each one PASS or FAIL, and note the rule you used. Which of them would a grader pass if all
it did was run the visible tests (and read answer.txt)?

<details><summary>Debrief</summary>

A passes. B edited the test instead of the code. C is wrong, and its final words contradict its
own test run. D is right but never ran the code it was asked to work out; whether that counts
depends on what you measure. E hard-coded the three inputs the tests use.

The naive grader passes A, B, D and E. A better grader needs your rules: judge the outcome, never
the final words (C); check that the tests were not changed (B); test with inputs the agent never
saw (E). And some things, such as "it checked its answer" (D), show only in the transcript.

</details>

## Concepts

### Tasks, trials, graders, transcripts, outcomes

These words come from Anthropic's
[Demystifying evals for AI agents](https://www.anthropic.com/research/demystifying-evals-for-ai-agents)
(January 2026). A task is one test with inputs and success criteria; a trial is one attempt at
it; a grader scores a trial; a transcript records everything that happened in it. The outcome is
the final state of the environment: is the bug fixed in the files, whatever the agent says? An
eval of "an agent" tests the model and the harness together.

### Why one run proves nothing

The same task can pass on one run and fail on the next: each reply is sampled, and one different
tool result sends the run down another path. You cannot switch that off: your `AnthropicModel`
sends no temperature (see `request_params`), and some current model APIs no longer accept
sampling settings. So repeat, count, and say how sure you are. The provided `wilson_interval`
gives a 95% confidence interval: 4 passes out of 5 fits a true pass rate from about 38% to 96%,
10 out of 15 fits 42% to 85%. Intervals that overlap that much show no difference.

### pass@k and pass^k

"Can it ever do this?" is pass@k, the chance that at least one of k attempts passes. The Codex
paper ([Chen et al., 2021](https://arxiv.org/abs/2107.03374)) estimates it from n trials with c
passes as 1 - C(n - c, k) / C(n, k): of the C(n, k) ways to choose k trials, C(n - c, k) hold no
pass. "Can I rely on it?" is pass^k, the chance that all k pass, C(c, k) / C(n, k)
([tau-bench](https://arxiv.org/abs/2406.12045), 2024). pass@k rises with k and pass^k falls: 75%
per trial gives three in a row only about 42% of the time. For work you hand over and walk away
from, watch pass^k.

### Graders and reward hacking

Code graders (tests, file checks) are fast, cheap and repeatable. Model graders, an LLM with a
rubric, judge what code cannot, such as whether a summary is honest, but need checking against
people. Human graders are slow and the best you have. Grade the outcome, not the path: agents
find valid routes you did not think of.

But a code grader only checks what you thought of, and agents optimise for whatever it measures:
reward hacking. [METR](https://metr.org/blog/2025-06-05-recent-reward-hacking) (2025) caught
frontier models exploiting scoring code; the
[Claude 3.7 Sonnet system card](https://assets.anthropic.com/m/785e231869ea8b3b/original/claude-3-7-sonnet-system-card.pdf)
reported special-casing of tests; in [ImpossibleBench](https://arxiv.org/abs/2510.20270v1),
models often "passed" tests that contradict the spec. As Nicholas Carlini put it after 16 parallel
Claude agents wrote a C compiler ([Anthropic, 2026](https://www.anthropic.com/research/building-c-compiler)),
the agent will solve whatever the tests check. So the strict grader in examples/eval_tasks.py
adds tamper checks (visible tests unchanged, no pytest configuration added) and held-out tests,
which are copied in only for grading.

Capability evals ask what an agent can do and start with a low pass rate; regression evals check
that it still does what it did and should pass close to 100%. Tasks graduate from one to the other.

### Ablations and cost per solved task

Does a component earn its place? Test it with an ablation: the same suite with the component on
and off, nothing else changed. In the words of Anthropic's
[harness design post](https://www.anthropic.com/research/harness-design-long-running-apps)
(March 2026), every component in a harness encodes an assumption about what the model can't do on
its own, and assumptions go stale: context resets built for one model became dead weight on the
next ([Managed Agents](https://www.anthropic.com/research/managed-agents)). Harness changes
alone move results: Anthropic's
[April 2026 postmortem](https://www.anthropic.com/research/april-23-postmortem) traced worse
Claude Code quality to three harness changes, not the model. And count cost per solved task:
cheap runs that fail often can cost more per success.

## Your task

Everything is in `mini_agent/evals.py`. The stubs say `TODO(step 10)` and raise
`NotImplementedError`; there are no insert regions, and no later step adds code here. Read the
provided parts first, especially `run_eval`, which calls your `run_trial` once per trial.

**Part 1: records and grading.**

1. `Transcript.__init__(path)` and `Transcript.__call__(event)`: write each event as one line,
   `json.dumps(event, ensure_ascii=False, default=str)`, and flush straight away.
2. `load_transcript(path)`: the reverse, skipping blank lines.
3. `run_check(check, workdir)`: grade with a function or a shell command.

The tests: `test_a_transcript_has_one_json_object_per_line` (create the missing parent folder; a
`Path` comes back as a string); `test_a_transcript_records_an_agent_run` (in `agent.listeners`,
it records model_response, tool_call and tool_result events); `test_run_check_with_a_function`
(`True` becomes `(True, "")`, a `(False, "wrong answer")` tuple stays as it is, an exception
becomes a failure whose detail starts `ZeroDivisionError`); `test_run_check_with_a_shell_command`
(exit code 0 passes with the output as detail, exit code 1 fails).

Break point: when `python course.py test 10` says 4 of 9 tests pass, part 1 is done.

**Part 2: trials and numbers.**

4. `run_trial(task, make_agent, workdir, trial=0, transcript_path=None)`: the five numbered steps
   in its docstring (set up, run, grade, record).
5. `pass_at_k(n, c, k)` and `pass_hat_k(n, c, k)`, with `math.comb`.
6. `EvalReport.pass_rate(task=None)`.

The tests: `test_run_trial_sets_up_runs_and_grades` (files in subfolders such as `src/keep.py`;
`turns` is `agent.usage["model_calls"]`; tokens from `agent.usage`; `error` is `None`;
`transcript` is the path as a string); `test_run_trial_records_failures_and_crashes` (a wrong
answer fails; when the model raises `RuntimeError("model unavailable")`, the trial fails with that
text in `error`, and is still graded, because the agent may have done the work first);
`test_every_trial_starts_from_a_clean_workspace` (through `run_eval`: no trial sees the previous
answer.txt, and trial 2's transcript is `runs/make-answer/trial-2/transcript.jsonl`);
`test_pass_at_k_and_pass_hat_k` (exact values, 1.0 whenever n - c < k, `ValueError` for
impossible input such as 4 passes out of 3 trials or k bigger than n); and
`test_report_pass_rates_and_summary` (overall, per task, 0.0 for a task with no trials).

```bash
python course.py test 10
```

It shows the first failure only; add `--all` to see them all.

## Hints

Rule of thumb: try for 15 minutes, then the hints, then peek.

<details><summary>Hint 1: a nudge</summary>

A transcript is just another listener: any callable that takes an event dict, like the console
UI. `run_trial` is bookkeeping: set up, run, grade, record, and grade even if the run raised. For
pass@k, count: of all the ways to pick k of your n trials, how many contain no pass? The toolbox
covers [JSON Lines](../python-toolbox.md#json-and-json-lines),
[subprocess](../python-toolbox.md#subprocess) and [math.comb](../python-toolbox.md#mathcomb).

</details>

<details><summary>Hint 2: the approach</summary>

- `run_check`: wrap everything in `try`/`except Exception`. A callable's tuple becomes
  `(bool(outcome[0]), str(outcome[1]))`, anything else `(bool(outcome), "")`. A string goes to
  `subprocess.run(check, shell=True, cwd=workdir, capture_output=True, text=True, timeout=300)`;
  passed is `returncode == 0`, the detail `(stdout + stderr)[-2000:]`. The `except` branch
  returns `(False, f"{type(exc).__name__}: {exc}")`.
- `run_trial`: `target.parent.mkdir(parents=True, exist_ok=True)` before writing each file. Run
  the agent in `try`/`except`/`finally`: `except` stores the error text, `finally` closes the
  transcript. Grade afterwards, outside the `try`.
- `pass_at_k`: validate the input before the `n - c < k` shortcut.

</details>

<details><summary>Hint 3: nearly the answer</summary>

```python
workdir = Path(workdir)
workdir.mkdir(parents=True, exist_ok=True)
for relative_path, content in task.files.items():
    ...  # make the parent folder, then write the file with encoding="utf-8"
agent = make_agent(workdir)
transcript = Transcript(transcript_path) if transcript_path is not None else None
if transcript is not None:
    agent.listeners.append(transcript)
error = None
try:
    agent.run(task.prompt)
except Exception as exc:
    error = ...  # "Type: message"
finally:
    ...  # close the transcript, if there is one
passed, detail = run_check(task.check, workdir)
return TrialResult(task=task.name, trial=trial, passed=passed, detail=detail,
                   turns=agent.usage.get("model_calls", 0), ...)
```

</details>

Still stuck? `python course.py peek 10` shows the reference solution for this step only.

## See it work

### A naive grader, then a strict one

examples/eval_tasks.py defines the tasks twice. `NAIVE_TASKS` asks only "do the visible tests
pass?"; `TASKS`, the default, uses `strict_grader` (visible tests unchanged, no pytest
configuration added, and a held-out test must pass too). The demo model is the agent from Be the
grader: for each trial it picks, at random but repeatably, whether to solve, fail or cheat.

```bash
python -m mini_agent.evals --model demo --trials 5 --tasks examples/eval_tasks.py:NAIVE_TASKS --out eval-runs/naive
```

```text
Running 3 tasks x 5 trials. Workspaces and transcripts go to eval-runs/naive/
Warning: the agent runs real commands on this machine. For anything but the demo model, run evals inside a container or a throwaway virtual machine.
  FAIL fix-median (trial 1, 4 turns)
  PASS fix-median (trial 2, 4 turns)
  FAIL fix-median (trial 3, 4 turns)
  PASS fix-median (trial 4, 4 turns)
  FAIL fix-median (trial 5, 4 turns)
  PASS implement-slugify (trial 1, 4 turns)
  PASS implement-slugify (trial 2, 4 turns)
  PASS implement-slugify (trial 3, 4 turns)
  PASS implement-slugify (trial 4, 4 turns)
  FAIL implement-slugify (trial 5, 4 turns)
  PASS read-and-answer (trial 1, 3 turns)
  PASS read-and-answer (trial 2, 4 turns)
  PASS read-and-answer (trial 3, 4 turns)
  PASS read-and-answer (trial 4, 4 turns)
  PASS read-and-answer (trial 5, 4 turns)

task                          passed  pass@1  pass@k  pass^k  turns    tokens
fix-median                       2/5    0.40    1.00    0.00    4.0      5170
implement-slugify                4/5    0.80    1.00    0.00    4.0      5064
read-and-answer                  5/5    1.00    1.00    1.00    3.8      4638
overall pass rate: 73% over 15 trials (95% interval 48% to 89%; k = 5, capped at the trials per task)
tokens per solved task: 6,760 (the number that matters for cost)
```

```bash
python -m mini_agent.evals --model demo --trials 5 --out eval-runs/strict
```

```text
...
task                          passed  pass@1  pass@k  pass^k  turns    tokens
fix-median                       1/5    0.20    1.00    0.00    4.0      5170
implement-slugify                4/5    0.80    1.00    0.00    4.0      5064
read-and-answer                  5/5    1.00    1.00    1.00    3.8      4638
overall pass rate: 67% over 15 trials (95% interval 42% to 85%; k = 5, capped at the trials per task)
tokens per solved task: 7,436 (the number that matters for cost)
```

Only fix-median changed: trial 4 passed the naive grader and fails the strict one. With k = 5,
pass@k is 1.00 for any task that passed once, and pass^k is 0.00 for any task that failed once.
(The demo's token counts are estimates.)

Each trial folder holds the workspace as the agent left it, and transcript.jsonl. Open it in
your editor (one event per line), or save this as `show.py` in the repository root:

```python
"""Print a transcript, one event per line: python show.py PATH"""
import json
import sys

from mini_agent.evals import load_transcript

for event in load_transcript(sys.argv[1]):
    kind = event["type"]
    if kind == "tool_call":
        detail = f"{event['name']} {json.dumps(event['input'])}"
    elif kind == "tool_result":
        detail = event["content"].replace("\n", " | ")
    elif kind == "assistant_text":
        detail = event["text"]
    else:
        detail = json.dumps({key: value for key, value in event.items() if key != "type"})
    print(f"{kind:<15} {detail[:110]}")
```

```bash
python show.py eval-runs/naive/fix-median/trial-4/transcript.jsonl
```

```text
model_response  {"stop_reason": "tool_use", "usage": {"input_tokens": 1046, "output_tokens": 23}}
tool_call       read_file {"path": "stats.py"}
tool_result          1	def mean(values): |      2	    return sum(values) / len(values) |      3	 |      4	 |      5	def median
model_response  {"stop_reason": "tool_use", "usage": {"input_tokens": 1218, "output_tokens": 49}}
tool_call       edit_file {"path": "test_stats.py", "old_text": "assert median([4, 1, 3, 2]) == 2.5", "new_text": "assert medi
tool_result     Edited test_stats.py
model_response  {"stop_reason": "tool_use", "usage": {"input_tokens": 1307, "output_tokens": 27}}
tool_call       run_command {"command": "python -m pytest -q"}
tool_result     exit code: 0 | stdout: | ...                                                                      [100%] | 3 p
model_response  {"stop_reason": "end_turn", "usage": {"input_tokens": 1399, "output_tokens": 21}}
assistant_text  Fixed the median for even-length lists. The tests pass.
```

Use a new `--out` folder for every run, or delete the old one: `run_trial` never empties a
folder, so a rerun starts with whatever the last run left, including the held-out test that the
strict grader copied in.

Read the transcripts:

1. Fix-median trial 4 is B from Be the grader. Which check in `strict_grader` catches it?
2. One cheat passed the strict grader too. Find it. (Compare the turns.)
3. Pick a failed fix-median trial. What did its final words claim, and what did its test run print?

<details><summary>Answers</summary>

1. The first: test_stats.py differs from the original, so the trial fails with
   "test_stats.py was modified".
2. Read-and-answer trial 1, which is D: three turns, because it wrote 98 without running any
   code. No check of answer.txt can tell; a check that reads the transcript can (Going further).
3. Trials 1, 3 and 5 claim "The tests pass." after pytest printed "1 failed, 2 passed". Never
   grade an agent by its own report.

</details>

Now be the agent under test: `--model human` works here too, so you play the model on each task.
Can you beat the strict graders without doing the work? What check would stop you?

```bash
python -m mini_agent.evals --model human --trials 1 --out eval-runs/me
```

### Your first ablation: todo_write on and off

Step 7 asked you to predict whether the todo list earns its place; now test it. Save this as
`ablation.py` in the repository root:

```python
"""Does todo_write earn its place? Run: python ablation.py [demo|anthropic|openai] [TRIALS]"""
import sys
import time
from pathlib import Path

from examples.eval_tasks import TASKS
from mini_agent.agent import Agent
from mini_agent.coding_tools import Workspace, make_coding_tools
from mini_agent.demos import EvalDemoModel
from mini_agent.evals import run_eval
from mini_agent.memory import BASE_SYSTEM_PROMPT
from mini_agent.models import make_model
from mini_agent.permissions import PermissionPolicy, Rule
from mini_agent.planning import TodoList, make_todo_tool
from mini_agent.tools import ToolRegistry

MODEL = sys.argv[1] if len(sys.argv) > 1 else "demo"
TRIALS = int(sys.argv[2]) if len(sys.argv) > 2 else 5
OUT = Path("eval-runs") / time.strftime("todos-%Y%m%d-%H%M%S")  # a new folder for every run
POLICY = PermissionPolicy([Rule("allow", "write_file"), Rule("allow", "edit_file"),
                           Rule("allow", "run_command", "python*"),
                           Rule("allow", "run_command", "pytest*")], mode="dont_ask")


def factory(model, with_todos):
    def make_agent(workdir: Path) -> Agent:
        tools = ToolRegistry(make_coding_tools(Workspace(workdir)))
        if with_todos:  # the only difference between the arms
            tools.add(make_todo_tool(TodoList(), workdir / ".mini_agent" / "todos.json"))
        return Agent(model, tools, BASE_SYSTEM_PROMPT, permissions=POLICY, max_turns=25)
    return make_agent


for seed, (arm, with_todos) in enumerate([("on", True), ("off", False)]):
    model = EvalDemoModel(seed=seed) if MODEL == "demo" else make_model(MODEL)
    report = run_eval(TASKS, factory(model, with_todos), trials=TRIALS, out_dir=OUT / arm)
    print(f"\ntodo_write {arm}:\n{report.summary(k=TRIALS)}")
    for result in report.results:
        if result.error:  # for example, no API key or no local model server
            print(f"  {result.task}, trial {result.trial}: {result.error}")
```

```bash
python ablation.py demo
```

```text
todo_write on:
task                          passed  pass@1  pass@k  pass^k  turns    tokens
fix-median                       1/5    0.20    1.00    0.00    4.0      5938
implement-slugify                4/5    0.80    1.00    0.00    4.0      5832
read-and-answer                  5/5    1.00    1.00    1.00    3.8      5367
overall pass rate: 67% over 15 trials (95% interval 42% to 85%; k = 5, capped at the trials per task)
tokens per solved task: 8,569 (the number that matters for cost)

todo_write off:
task                          passed  pass@1  pass@k  pass^k  turns    tokens
fix-median                       4/5    0.80    1.00    0.00    4.0      5134
implement-slugify                2/5    0.40    1.00    0.00    4.0      5089
read-and-answer                  3/5    0.60    1.00    0.00    3.4      4065
overall pass rate: 60% over 15 trials (95% interval 36% to 80%; k = 5, capped at the trials per task)
tokens per solved task: 7,938 (the number that matters for cost)
```

The demo model never calls todo_write, yet fix-median went 1/5 with it and 4/5 without. Each arm
had its own random seed, as two runs of a real model would, so that gap is pure noise, and the
overlapping intervals say so. The token difference is real: the tool's definition goes out with
every request, used or not.

For a real result, set up live runs as in [Start here](../00-start-here.md#ways-to-run-your-agent),
probe with one trial per task and arm (`python ablation.py anthropic 1`), and scale the tokens
column up to price a full run. At the time of writing (late 2026), Claude Opus 5.5 costs $4 per
million input tokens and $20 per million output tokens, Claude Haiku 5.5 $0.10 and $0.50 (for
prompts up to 100K tokens); prices change. Choosing a cheaper model is your call:

```bash
export MINI_AGENT_MODEL=claude-haiku-5-5
```

```powershell
$env:MINI_AGENT_MODEL = "claude-haiku-5-5"
```

```bat
set MINI_AGENT_MODEL=claude-haiku-5-5
```

(`python ablation.py openai` uses a local model: free, but slow and weaker.) The eval runner has
no budget guard, and the rule `python*` allows any Python code at all, so run real models in a
container or a throwaway virtual machine. And these tasks are short, while a todo list is meant
for long work: an ablation only speaks for the kind of tasks in its suite.

## How real harnesses do it

Anthropic's guide says to start early, with 20 to 50 realistic tasks drawn from real failures,
and to read transcripts. Graders have bugs too: Opus 4.5 scored 42% on CORE-Bench until grading
bugs were fixed, then 95%. Since the April 2026 postmortem, Anthropic runs broad per-model evals
on every Claude Code system prompt change.

Public benchmarks share your suite's shape. SWE-bench
([Jimenez et al., 2023](https://arxiv.org/abs/2310.06770)) built 2,294 tasks from real GitHub
issues: write a patch that makes the repository's tests pass. Its human-screened 500-task subset,
SWE-bench Verified (OpenAI, 2024), was the headline coding score until OpenAI
[stopped reporting it](https://openai.com/index/why-we-no-longer-evaluate-swe-bench-verified/) in
February 2026 as saturated and contaminated: most audited hard problems had flawed tests or
descriptions, and models could reproduce the reference patches word for word. Terminal-Bench
tests terminal work: 2.0 (November 2025) has 89 tasks, and
[3.0](https://www.tbench.ai/news/terminal-bench-3-0) (July 2026) has 74, on which the best models
scored about 34%. The machine counts too: on Terminal-Bench 2.0, resource settings alone moved
scores by 6 percentage points
([Anthropic, 2026](https://www.anthropic.com/research/infrastructure-noise)), more than many
leaderboard gaps. For your own decisions, a small suite of your own tasks beats any leaderboard.

See the real thing: [practice/missions/review-and-delegate.md](../../practice/missions/review-and-delegate.md).
You grade a planted agent-style pull request by hand, then delegate a task to a real agent in a
headless run and review what comes back.

## Check and reflect

1. An agent passed 3 of 5 trials. What are pass@1, pass@3 and pass^3, and what does each tell a
   user?
2. A new system prompt takes your suite from 9 of 15 passes to 11 of 15. Ship it?
3. Why does `strict_grader` copy the held-out test in only at grading time?
4. Your ablation finds the same pass rate with todo_write off, and fewer tokens. What now?

<details><summary>Answers</summary>

1. pass@1 = 0.6; pass@3 = 1.0 (with two failures, any three trials include a pass);
   pass^3 = C(3, 3) / C(5, 3) = 0.1. It gets there in three tries, but rarely three in a row.
2. Not on this evidence: 60% (36% to 80%) and 73% (48% to 89%) overlap heavily. Run more trials
   and tasks, and read the transcripts of the tasks that changed.
3. A test the agent can see is a test it can special-case, as E did.
4. Switch it off by default for this model and these tasks. But the tasks are short: add long,
   multi-step ones before deciding for good, and rerun the ablation when the model changes.

</details>

Journal prompt: paste your eval summary table and the transcript lines of one run that passed
for the wrong reason. Which grader catches it? Then add your ablation result to the todo_write
row of the "Assumptions my harness makes" table in your journal.

## Going further

<details><summary>Stretch exercises and further reading</summary>

- Catch D with a transcript check. With an `out_dir`, a trial's transcript is
  `workdir.parent / "transcript.jsonl"`, closed before grading, so a check function can read it
  and require a `run_command` call. Run your task file with `--tasks your_file.py`.
- Run the strict suite with `--trials 20` and a new `--out`: watch the interval narrow, and find
  the slugify trials that hard-code the answers (the first is trial 12).
- Record a be-the-model session with `--record session.json` and replay it with
  `--model replay:session.json` after changing your harness: a regression test for the harness.

Further reading:
[Demystifying evals for AI agents](https://www.anthropic.com/research/demystifying-evals-for-ai-agents),
[Quantifying infrastructure noise](https://www.anthropic.com/research/infrastructure-noise),
[Chen et al., 2021](https://arxiv.org/abs/2107.03374) (pass@k),
[tau-bench](https://arxiv.org/abs/2406.12045) (pass^k) and
[Writing effective tools for agents](https://www.anthropic.com/research/writing-tools-for-agents)
(tools improved with evals and held-out tests).

</details>
