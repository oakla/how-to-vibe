# Interlude: workflows or agents?

*An agent is one way to use a model, not the default. Often a few fixed steps in ordinary code
do the job better.*

Read this after [step 2](steps/02-the-agent-loop.md). About 25 minutes, including a 10-minute
exercise.

You have just built an agent: in `Agent.run` the model decides which tool to call next and
when to stop. This page asks when that freedom pays for itself, and what to use when it does
not.

## Workflows and agents

Anthropic's "[Building effective agents](https://www.anthropic.com/research/building-effective-agents)"
(Erik Schluntz and Barry Zhang, December 2024) separates two kinds of systems built on large
language models (LLMs). [Workflows](glossary.md#workflow) are "systems where LLMs and tools
are orchestrated through predefined code paths": your code decides the steps, and the model
fills in the parts that need language. [Agents](glossary.md#agent) are "systems where LLMs
dynamically direct their own processes and tool usage, maintaining control over how they
accomplish tasks": the model decides the steps. In your own code, `Chat.send` from step 1 is a
single call, and `Agent.run` from step 2 is an agent, or in the article's words "typically
just LLMs using tools based on environmental feedback in a loop".

Both are built from one block, which the article calls the
[augmented LLM](glossary.md#augmented-llm): a model with retrieval, tools and memory. You
already pass tools to `model.complete`; step 3's `search` and `read_file` let the model
retrieve what it needs, and step 6 adds memory files. What differs is who decides what happens
next: your code or the model.

## Five workflow patterns

The sketches use the `Model` interface from steps 1 and 2 and share one helper, a single call
with no tools:

```python
from mini_agent.chat import text_of


def ask(model, prompt: str, system: str = "") -> str:
    """One model call with no tools: send a prompt, get text back."""
    response = model.complete(system=system, tools=[],
                              messages=[{"role": "user", "content": prompt}])
    return text_of(response["content"])
```

Try any sketch offline with a fake model from `mini_agent.models`, such as
`ask(ScriptedModel(["hello"]), "hi")`.

### 1. Prompt chaining

Split the job into a fixed sequence of calls, each working on the output of the one before.
Between calls, plain code can check the intermediate result and stop early when it looks
wrong.

```python
def tests_for(model, feature: str) -> str:
    cases = ask(model, f"List test cases for this feature, one per line:\n{feature}")
    if len(cases.splitlines()) < 3:  # plain code checks the middle step
        raise ValueError(f"Expected at least 3 test cases, got:\n{cases}")
    return ask(model, f"Write pytest tests for exactly these cases:\n{cases}")
```

### 2. Routing

Classify the input first, then hand it to a follow-up that suits it: a different system
prompt, different tools, or a cheaper model for easy requests. Code makes the final choice, so
an odd label gets a safe default.

```python
SYSTEMS = {"bug": "You fix bugs. Start by asking for a failing test.",
           "question": "You answer questions about code in a few sentences.",
           "feature": "You plan features as short numbered steps."}


def route(model, request: str) -> str:
    label = ask(model, f"Reply with one word, bug, question or feature:\n{request}")
    system = SYSTEMS.get(label.strip().lower(), SYSTEMS["question"])  # unknown: safe default
    return ask(model, request, system=system)
```

### 3. Parallelization

Run several calls at once and combine the results in code. It comes in two forms: sectioning
splits a job into independent parts, and voting asks the same question several times and
takes the majority.

```python
from concurrent.futures import ThreadPoolExecutor


def review(model, diff: str) -> dict:  # sectioning
    aspects = ["correctness", "security", "readability"]
    with ThreadPoolExecutor() as pool:
        notes = pool.map(lambda aspect: ask(model, f"Review only the {aspect} of:\n{diff}"),
                         aspects)
    return dict(zip(aspects, notes))


def leaks_secrets(model, diff: str, votes: int = 3) -> bool:  # voting
    question = f"Could this diff leak a secret? Answer yes or no.\n{diff}"
    answers = [ask(model, question) for _ in range(votes)]
    return sum(answer.strip().lower().startswith("yes") for answer in answers) > votes // 2
```

### 4. Orchestrator-workers

A first call (the orchestrator) decides how to split the task, worker calls do the parts, and
a last call combines their reports. Unlike sectioning, the parts are not known in advance: the
model chooses them for each input. Step 8's sub-agents are the agent version of this.

```python
def orchestrate(model, task: str) -> str:
    plan = ask(model, f"Split this task into independent subtasks, one per line:\n{task}")
    subtasks = [line.strip() for line in plan.splitlines() if line.strip()]  # model's choice
    reports = [ask(model, f"Do this subtask and report in two sentences:\n{s}") for s in subtasks]
    return ask(model, f"Combine these reports into one answer to: {task}\n\n" + "\n\n".join(reports))
```

### 5. Evaluator-optimizer

One call writes, another judges, and the loop repeats until the judge is satisfied or a round
limit is reached. Make the judge separate and strict:
[Anthropic found](https://www.anthropic.com/research/harness-design-long-running-apps) that
agents grade their own work too generously. Better still, let tests judge, as your step 9 stop
hook will.

```python
def improve(model, task: str, rounds: int = 3) -> str:
    draft = ask(model, task)
    for _ in range(rounds):  # always cap the loop
        verdict = ask(model, f"Task: {task}\nDraft:\n{draft}\nReply PASS, or list what to fix.",
                      system="You are a strict reviewer.")
        if verdict.strip().startswith("PASS"):
            break
        draft = ask(model, f"Task: {task}\nDraft:\n{draft}\nFix these problems:\n{verdict}")
    return draft
```

The patterns combine, and an agent can be one step of a workflow: the original
[Claude Code best practices](https://www.anthropic.com/research/claude-code-best-practices)
post describes running Claude Code headless from your own scripts, fanning out across many
tasks or pipelining.

## Evidence: a fixed pipeline can match agents

In 2024 a team at the University of Illinois Urbana-Champaign built
[Agentless](https://arxiv.org/abs/2407.01489) (Xia, Deng, Dunn and Zhang; published at the
FSE 2025 software engineering conference) to fix real GitHub issues without an agent. It runs
three fixed phases: localization (narrow down to the files, then the functions or lines to
change), repair (sample several candidate patches) and validation (run the regression tests
and a generated reproduction test to pick one patch). No model ever chooses the next step. It solved 32.00% of SWE-bench Lite, a
benchmark made of real GitHub issues (96 issues solved), at a reported cost of about $0.70,
ahead of every open-source agent at the time.

That does not make agents useless: the three phases are what a good agent does anyway. But
when you know the steps, code is cheaper and easier to test. Build the simple pipeline first,
and make the agent beat it.

## Four questions before you build an agent

Anthropic's developer guidance asks four questions. If any answer is no, use a single call or
a fixed workflow.

1. Complexity: is the task multi-step and hard to specify in advance?
2. Value: is the result worth the extra cost and latency?
3. Viability: is the model good at this kind of task?
4. Cost of error: can mistakes be caught and recovered from (tests, review, rollback)?

"The tests fail; find out why and fix it" passes all four: the next step depends on what the
agent finds, a fix is worth a few model calls, models are good at it, and tests plus git catch
mistakes. "Write release notes from this week's merged pull requests" fails the first: the
steps are the same every week.

## Which approach?

Go down the first four rows and stop at the first one that does the job. The last row can win
at any point.

| Choose | When | Example |
|---|---|---|
| A plain script | The steps are known and need no judgement about language | Run the tests and count the failures |
| One model call | One language job on input you already have | Summarise `feedback.txt` |
| A fixed workflow | The steps are known, but some need language judgement | Agentless; the five patterns above |
| An agent | The next step depends on what it finds, and all four answers are yes | `demo:fix-bug`: find and fix a failing test |
| Do it yourself | Explaining and checking would take longer than doing it, or a mistake would be costly and hard to spot | A one-line fix you understand |

## Exercise: the toy task as a workflow (10 minutes)

Run the toys demo again and count the model calls:

```bash
python -m mini_agent --model demo:toys
```

The request is always "What is 17 * 23 + 4, what time is it, and roll a 20-sided die for me."
Rewrite it as a fixed workflow: one model call extracts the expression and the number of sides
as JSON, your code calls the three tools in a fixed order, and a template writes the answer.
`make_toy_tools()` in `mini_agent/toy_tools.py` returns the tools; call each one's
`.function` directly. Then answer:

1. How many model calls does each version make?
2. What does your workflow do with "Roll two dice and tell me if the total is even"? What would
   the agent do?
3. When would you ship the workflow, and when the agent?

<details><summary>One possible workflow</summary>

```python
import json
import random

from mini_agent.chat import text_of
from mini_agent.toy_tools import make_toy_tools

TOOLS = {tool.name: tool.function for tool in make_toy_tools(random.Random(1))}


def toy_workflow(model, request: str) -> str:
    # 1. The model's only job: turn free text into the parameters the code needs.
    prompt = f'Reply with JSON like {{"expression": "1 + 2", "sides": 6}} for:\n{request}'
    response = model.complete(system="Reply with JSON only.", tools=[],
                              messages=[{"role": "user", "content": prompt}])
    params = json.loads(text_of(response["content"]))
    # 2. Code calls the tools in a fixed order. 3. A template writes the answer.
    total = TOOLS["calculator"](expression=params["expression"])
    now = TOOLS["current_time"]()
    roll = TOOLS["roll_dice"](sides=int(params["sides"]))
    return f"{params['expression']} = {total}. The time is {now}. Your d{params['sides']}: {roll}."
```

Try it offline with
`toy_workflow(ScriptedModel(['{"expression": "17 * 23 + 4", "sides": 20}']), "...")`.

</details>

<details><summary>Answers</summary>

1. The scripted agent makes three model calls (the calculator; the clock and the dice
   together; the answer), each resending the whole conversation and every tool definition.
   The workflow makes one. If the request never changes, you need no model at all: a plain
   script calls the three functions.
2. The workflow only does what it was built for: it still evaluates some expression (or
   crashes when the model returns none) and rolls one die. The agent can call `roll_dice`
   with `count=2` and answer the new question. That flexibility is what the extra calls buy.
3. Ship the workflow when requests have a known shape (a form, a daily report, a batch job):
   it is cheaper, faster, and easy to test step by step. Choose the agent when requests vary
   and the next step depends on a result. And "keep rolling until you get a 20" needs
   neither: a loop in plain code does it.

</details>

## Further reading

- Anthropic's [workflow patterns cookbook](https://platform.claude.com/cookbook/patterns-agents-basic-workflows).
- [12-Factor Agents](https://www.humanlayer.com/blog/12-factor-agents) by Dex Horthy argues
  that good production agents are mostly ordinary, deterministic software with LLM steps
  placed at chosen points.

Next: [step 3](steps/03-tools-for-coding.md), where your agent gets tools for real code. If
you have a coding agent, this unit's mission is [recon](../practice/missions/recon.md).
