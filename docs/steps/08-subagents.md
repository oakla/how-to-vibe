# Step 8: Subagents

*A sub-agent is another agent with an empty context: the parent gains focus and parallelism, and pays for them in tokens.*

Rough time: about 2.5 hours, including the mission. You'll build: a `task` tool that runs a sub-agent, and parallel execution of read-only tool calls. Demo: `python -m mini_agent --model demo:subagents`

## What you'll see at the end

The demo's parent model sends two independent questions to two sub-agents in a single turn. Their tool calls appear indented and labelled `[map the tests]` and `[read feedback]`, and their lines can interleave, because they really do run at the same time. The parent's own conversation stays four messages long: the request, one message with both `task` calls, one with both reports, and the answer. Type `/context` afterwards and the usage line counts six model calls: two by the parent and two by each sub-agent.

## New words

- [Sub-agent](../glossary.md#subagent): an agent started by another agent, with a fresh context and chosen tools; only its final report comes back. Claude Code writes "subagent".
- [Context isolation](../glossary.md#context-isolation): doing the reading in a separate context, so the parent's window holds conclusions instead of raw material.
- [Orchestrator-worker](../glossary.md#orchestrator-worker): one model splits a job, hands the parts to workers and combines their results.
- [Parallel tool calls](../glossary.md#parallel-tool-calls): several tool calls from one response, run at the same time; the results still go back in one message, in order.

## Be the model (10 minutes)

Your agent has no `task` tool yet, so use the finished one, with yourself as the model:

```bash
python course.py demo
```

1. The intro suggests a bug fix; ignore that. As the user, type: `Which functions in temperature.py have no tests? Use a sub-agent.`
2. As the parent model, delegate the way busy people do: type `/tool task`, then the description `check tests` and the prompt `Check which ones are untested.`
3. You are now the sub-agent. Look closely: a different system prompt ("You are a sub-agent..."), a few read-only tools, and a conversation one message long: the prompt you just wrote. Do the task with only that, then reply with a report.
4. You are the parent again, and your report is all that came back.

<details><summary>Debrief</summary>

The user's question never reached the sub-agent, so "which ones?" had no answer, and its system prompt tells it not to ask questions, because nobody can answer them. It did not get AGENTS.md either. Anthropic's advice from its multi-agent research system is to give each worker an objective, an output format, guidance on which tools to use, and clear task boundaries. Here: name `temperature.py` and `test_temperature.py`, say what counts as "has a test", and ask for function names with file and line numbers.
</details>

## Concepts

### A sub-agent is just another Agent

You already have everything a sub-agent needs. It is a new `Agent` object with its own empty message list, its own system prompt and a chosen set of tools. The parent calls it through a tool named `task` (inputs: a short `description` and the complete `prompt`); the sub-agent works for as many turns as it needs; the tool returns only its final answer. All the reading stays in the sub-agent's context, and the parent gets the conclusion.

Anthropic's context engineering guide describes sub-agents exploring in clean context windows and returning condensed summaries, often 1,000 to 2,000 tokens ([Effective context engineering for AI agents](https://www.anthropic.com/research/effective-context-engineering-for-ai-agents)). This is the orchestrator-workers pattern from "Building effective agents" (see the [interlude](../interlude-workflows-vs-agents.md#4-orchestrator-workers)): here the orchestrator is your agent, and delegating is just another tool call.

### What it costs, and when it pays

Anthropic's Research feature is a lead agent that plans, then spawns sub-agents that search in parallel, each in its own context window ([How we built our multi-agent research system](https://www.anthropic.com/research/multi-agent-research-system), June 2025). They report that agents typically use about 4 times more tokens than chat, and multi-agent systems about 15 times more; that token usage alone explained 80% of the performance differences on the BrowseComp benchmark; and that parallel sub-agents and tool calls cut research time by up to 90% for complex queries.

Their conclusion: multi-agent systems suit valuable, broad tasks that split into independent parts, and are a poor fit for tightly connected work like most coding.

So delegate broad, parallel, read-heavy work: searching a codebase, summarising many files, answering independent questions. Keep tightly coupled coding in one context, where one agent sees every decision it must stay consistent with.

### The rules your task tool follows

- Fresh context: the sub-agent's first request holds only its prompt.
- Chosen tools, by name. The CLI gives sub-agents `read_file`, `list_files`, `search` and `use_skill`, not "every read-only tool": that would include `todo_write`, and a sub-agent could overwrite the parent's plan.
- No recursion: a tool list that already contains `task` is refused.
- The same guardrails: permissions, the approver and hooks are passed on. Otherwise delegating would be a way round them.
- Honest accounting: the sub-agent's token usage is added to the parent's totals, under a lock, because sub-agents can run at the same time.
- Visible work: its events reach the UI with an `"agent"` label.
- The tool is `read_only` only if all of the sub-agent's tools are.

### Parallel read-only calls

That last rule makes parallelism safe. When every call in a response is read-only, nothing they do can interfere, so `execute_tool_calls` may run them in threads. If even one call can change something, run them all in order: "edit the file, then run the tests" only works in that order, and approval prompts should come one at a time. Either way, step 2's pairing rule holds: all the results go back in one user message, in the order of the calls.

`concurrent.futures.ThreadPoolExecutor` gives you both, since its `map` method returns results in input order. Threads suit tool calls, which spend most of their time waiting on files, processes and the network (see the [Python toolbox](../python-toolbox.md#threadpoolexecutormap)).

### This assumption is ageing too

Claude Code's current best-practices page lists "using subagents mainly to save context" among the things you can stop doing; the same page notes that most current models have 1M-token windows and compact automatically ([Best practices for Claude Code](https://code.claude.com/docs/en/best-practices)). Parallelism and focus remain good reasons. Step 10 shows you how to measure what they cost.

## Your task

Two parts. Stubs also mention later steps (such as `# TODO(step 9)`): ignore those for now.

### Part 1: the task tool

In `mini_agent/subagents.py`, implement `make_task_tool`. `SUBAGENT_SYSTEM`, `TASK_DESCRIPTION` and `TASK_SCHEMA` are provided. The tests check:

- `test_the_task_tool_returns_the_sub_agents_final_report`: the tool is named `task`; its function takes `description` and `prompt` and returns the sub-agent's final answer.
- `test_a_sub_agent_starts_with_a_fresh_context`: each call builds a new `Agent` with the given system prompt; its first request contains only the prompt.
- `test_the_parent_sees_the_report_but_not_the_work`: none of the sub-agent's tool calls appear in the parent's messages.
- `test_a_sub_agent_gets_only_the_tools_it_is_given`
- `test_sub_agents_cannot_start_sub_agents`: raise `ValueError` if `tools` contains a tool named `task`.
- `test_the_task_tool_is_read_only_only_if_all_its_tools_are`
- `test_sub_agent_events_are_forwarded_with_a_label`: each event goes to `on_event` with an extra key `"agent"` set to the description.
- `test_sub_agent_usage_is_added_to_the_parents_totals`: after the run, add every number in the sub-agent's `usage` to the `usage` dict, under a `threading.Lock`.

Also pass `permissions`, `approver`, `hooks` and `max_turns` to the new `Agent`. No step 8 test checks the hooks: `test_hooks_apply_inside_sub_agents` lives in step 9's tests, because it needs hooks.

Break point: `python course.py test 8` should now pass 8 of the 12 tests. The other four need part 2.

### Part 2: parallel read-only calls

In `Agent.execute_tool_calls` (`mini_agent/agent.py`), when `self.parallel_tools` is true, there is more than one call, and every call is read-only (`self._is_read_only(call)`), run them with a `ThreadPoolExecutor` of at most `MAX_PARALLEL_TOOLS` workers. Otherwise keep running them one by one. The import and the constant are already at the top of the file. Here is checkpoint 7's version; replace the TODO line with your code. If you wrote step 2 yourself and that line is gone, your code goes at the start of the method body, before your loop.

```python
    def execute_tool_calls(self, calls: list[dict]) -> list[dict]:
        """Run all the tool calls from one model response; return their tool_result blocks
        in the same order as the calls.

        Step 2: run them one after another with self.execute_tool_call.
        Step 8: if self.parallel_tools is true, there is more than one call, and every call
        is to a read-only tool (self._is_read_only), run them in parallel threads with a
        ThreadPoolExecutor (at most MAX_PARALLEL_TOOLS workers). Keep the original order.
        """
        # TODO(step 8): run read-only calls in parallel, keeping their order
        return [self.execute_tool_call(call) for call in calls]
```

The tests: `test_read_only_calls_run_in_parallel` (three calls must be running at once), `test_parallel_results_keep_the_order_of_the_calls`, `test_calls_that_can_change_things_still_run_one_at_a_time`, and `test_a_parent_can_run_two_sub_agents_at_once`, which needs both parts.

```bash
python course.py test 8
```

If a parallel test fails with `BrokenBarrierError` or `TimeoutError` inside a tool result, your calls still ran one after another.

## Hints

Try for 15 minutes before you open a hint.

<details><summary>Hint 1: a nudge</summary>

`make_task_tool` is a factory. Do the recursion check once, then define an inner function `task(description, prompt)` and return `Tool("task", TASK_DESCRIPTION, TASK_SCHEMA, task, read_only=...)`. The inner function can use the factory's arguments (it is a closure) and creates a new `Agent` each time it runs. `"task" in tools` works on a `ToolRegistry`.
</details>

<details><summary>Hint 2: the approach</summary>

Inside `task`, define a small `forward(event)` that calls `on_event({**event, "agent": description})` when `on_event` is not `None`, and pass it as the new agent's `on_event`. Run the agent inside `try`, and add its usage in `finally`, so a failed run is still counted. Create the lock once, in the factory, not inside `task`. For part 2: `with ThreadPoolExecutor(max_workers=...) as pool:` then `return list(pool.map(self.execute_tool_call, calls))`.
</details>

<details><summary>Hint 3: nearly the solution</summary>

```python
    def task(description: str, prompt: str) -> str:
        def forward(event: dict) -> None:
            if on_event is not None:
                on_event({**event, "agent": description})

        sub_agent = Agent(model, tools, system, permissions=permissions, approver=approver,
                          hooks=hooks, max_turns=max_turns, on_event=forward)
        try:
            return sub_agent.run(prompt)
        finally:
            ...  # add every number in sub_agent.usage to usage, under the lock
```
</details>

Still stuck? `python course.py peek 8` shows the reference solution for this step only.

## See it work

```bash
python -m mini_agent --model demo:subagents
```

Watch the indented, labelled lines: each sub-agent's tool call, its result and its report, then the same report as the parent's tool result. Type `/context`: it reports `messages: 4`, and the usage line (sub-agents included) ends with `"model_calls": 6`.

Read the transcript:

1. Who made the six model calls?
2. `feedback.txt` contains an instruction aimed at AI assistants (item 4). What makes it much less dangerous here than in step 4's injection demo, and what risk remains?
3. Why could the two `task` calls run in parallel, when two `write_file` calls never do?

<details><summary>Answers</summary>

1. Two by the parent (the delegation and the final answer) and two by each sub-agent (one tool call, one report).
2. The sub-agent has only read-only tools, so it cannot act on the instruction. But its report goes straight into the parent's context, and injected text can travel in a summary, so the parent should still treat reports as data.
3. A `task` tool is read-only when all its sub-agent's tools are. Both calls were read-only, so your `execute_tool_calls` ran them in threads.
</details>

Now play both roles in your own agent: `python -m mini_agent --model human` has your `task` tool. Repeat the opening exercise, but write a proper prompt this time: the objective, the files, what counts as tested, and the format of the report. Notice how much easier the sub-agent's job becomes.

## How real harnesses do it

Claude Code subagents are Markdown files with YAML frontmatter, in `.claude/agents/` (project) or `~/.claude/agents/` (user). Only `name` and `description` are required; optional fields include `tools` (an allowlist; leave it out and all tools are inherited), `model`, `permissionMode`, `maxTurns`, `hooks` and `isolation` (a git worktree). Built-in subagents include Explore (fast read-only codebase search), Plan (read-only research during plan mode) and general-purpose (all tools).

Each runs in its own context window with its own system prompt, tools and permissions. Up to 20 can run at once by default, and they can nest up to three layers below the main conversation (`CLAUDE_CODE_MAX_SUBAGENT_SPAWN_DEPTH` set to 1 disables nesting), where yours allow none ([subagents docs](https://code.claude.com/docs/en/sub-agents.md)). Hook input inside a subagent carries `agent_id` and `agent_type`, so hooks apply there as well ([hooks reference](https://code.claude.com/docs/en/hooks.md)).

Agent teams go further. They are experimental and off by default: one session leads, teammates each have their own context window, share a task list and message each other directly, and teams use significantly more tokens than subagents ([agent teams docs](https://code.claude.com/docs/en/agent-teams.md)). See [toy vs production](../toy-vs-production.md#subagent-nesting-and-agent-teams) for more differences.

See the real thing: [practice/missions/parallel-agents.md](../../practice/missions/parallel-agents.md), where you run agents in parallel in separate git worktrees.

## Check and reflect

1. Why must `make_task_tool` refuse a tool list that contains `task`?
2. What could go wrong if the CLI gave sub-agents `tools.read_only()` instead of four named tools?
3. Why do calls that can change things still run one at a time?
4. If sub-agents did not get the parent's hooks, how could a model get round a hook that protects test files?
5. Name a task that suits sub-agents and one that does not.

<details><summary>Answers</summary>

1. Otherwise a sub-agent could delegate again, and again: runaway recursion, with every level paying for its own context. Claude Code caps the depth instead.
2. The list would include `todo_write`, so a sub-agent could replace the parent's plan, and any tool marked read-only later would be handed out automatically. An explicit list is a decision made on purpose.
3. Order matters (edit, then test), two writes to one file could clash, and approving several changes at once is not really approving.
4. Delegate the edit: give a sub-agent with write tools the job of "fixing" the test. Passing hooks and permissions on closes that door.
5. Suits: independent, read-heavy questions such as mapping a codebase or summarising many files. Does not suit: one tightly coupled change in which every edit depends on the previous one.
</details>

Journal prompt: describe a task from your own work or studies that would split well across sub-agents, and one that would not. What would each sub-agent's prompt need to contain?

## Going further

<details><summary>Stretch exercises and reading</summary>

- `make_task_tool` takes its own `model`: give sub-agents a cheaper one, and compare tokens per solved task in step 10.
- Give sub-agents a small `max_turns` and make one hit it. What does the parent receive as the "report"?
- Allow exactly one level of nesting with a depth counter. Is it worth it?
- A writer sub-agent: copy the workspace to a temporary folder, give a sub-agent edit tools there, and return a diff for the parent to review (the idea behind worktree isolation).
- Read [How we built our multi-agent research system](https://www.anthropic.com/research/multi-agent-research-system), [Building a C compiler with a team of parallel Claudes](https://www.anthropic.com/research/building-c-compiler) (16 agents coordinating through lock files in git), and, for the opposite view, Walden Yan's [Don't Build Multi-Agents](https://cognition.ai/blog/dont-build-multi-agents) (Cognition, June 2025).
</details>
