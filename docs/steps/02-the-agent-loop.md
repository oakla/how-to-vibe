# Step 2: The agent loop

*An agent is a model using tools in a loop: the model asks, the harness runs the tool, and the result goes back into the conversation.*

Rough time: about 1.5 hours (2.5 with the interlude and the recon mission). You'll build
`Tool.schema`, `ToolRegistry.schemas`, `Agent.run`, `Agent.execute_tool_calls` and
`Agent.execute_tool_call`. Demos: `python -m mini_agent --model demo:toys` and
`--model demo:runaway`.

## What you'll see at the end

Your agent, driven by a scripted model, uses three toy tools (a calculator, a clock and a
dice roller) to answer one question, with two of the calls in a single response. Then a
runaway model that never stops calling tools meets your turn limit. Finally you play the
model inside your own harness and call its tools by hand. The heart of it, the loop in
`Agent.run`, is about 15 lines.

## New words

- [Tool use](../glossary.md#tool-use): the model asks for a tool with a structured request; the harness runs it.
- [Agent loop](../glossary.md#agent-loop): call the model, run the tools it asked for, send back the results, repeat.
- [tool_result](../glossary.md#tool_result): the block that answers one tool call, matched to it by id.
- [stop_reason](../glossary.md#stop_reason): why the model stopped: finished, wants tools, cut off or refused.
- [ReAct](../glossary.md#react): Reason + Act, the think, act, observe pattern behind most agents (nothing to do with React.js).

## Be the model

Your loop does not exist yet, so use the finished agent with its toy tools. Options after
`--` go to the agent:

```bash
python course.py demo -- --toy --max-turns 4
```

Ignore the suggested bug fix in the intro and try three things:

1. As the user, ask `What is 17 * 23 + 4?` As the model, call the calculator:
   `/tool calculator expression="17 * 23 + 4"` (or type `/tool calculator` and answer the
   question it asks). Read the result, then reply with a wrong number. Does anything stop
   you?
2. As the user, ask `Roll a die for me.` As the model, call a tool that does not exist:
   `/tool teleport`. What comes back? Then call `roll_dice` properly.
3. As the user, ask `What time is it?` As the model, keep calling `/tool current_time`.
   What happens after the fourth call?

**Debrief.** The model only asks; the harness runs the tool and hands back the result.
Nothing checked your final answer: a harness passes along whatever the model says, which
is why verification is your job. The unknown tool came back as an error result that named
the real tools, so you could correct yourself instead of the program crashing. And the turn
limit, not the model, ended the third task.

## Concepts

### Tools: the model asks, the harness acts

Models such as Claude were trained to emit structured tool requests. Your harness sends a
list of tool definitions with every request. Here is the calculator from
`mini_agent/toy_tools.py`:

```python
        Tool("calculator",
             "Evaluate an arithmetic expression exactly. Supports + - * / // % ** and "
             "brackets. Use this instead of doing arithmetic in your head.",
             {"type": "object",
              "properties": {"expression": {"type": "string",
                                            "description": "For example: (17 * 23) + 4"}},
              "required": ["expression"]},
             calculator, read_only=True),
```

`Tool.schema()` turns this into what the model sees: a name, a description and an input
schema (JSON Schema). The Python function and the `read_only` flag stay in the harness.
When the model wants a tool, its reply contains `tool_use` blocks; the harness runs them
and answers in the next user message with `tool_result` blocks. From a run of
`demo:toys` (the thinking block left out):

```python
{"role": "assistant", "content": [
    {"type": "text", "text": "Now the time and the dice, together."},
    {"type": "tool_use", "id": "toolu_0002", "name": "current_time", "input": {}},
    {"type": "tool_use", "id": "toolu_0003", "name": "roll_dice", "input": {"sides": 20}}]}
{"role": "user", "content": [
    {"type": "tool_result", "tool_use_id": "toolu_0002", "content": "2026-12-01T12:47:31+00:00"},
    {"type": "tool_result", "tool_use_id": "toolu_0003", "content": "rolls: [5], total: 5"}]}
```

### The loop

The docstring at the top of `mini_agent/agent.py` draws it:

```
user message
    |
    v
+-> call the model with (system prompt, messages, tool definitions)
|       |
|       v
|   any tool_use blocks? --no--> return the final answer
|       | yes
|       v
|   run each tool, collect tool_result blocks
|       |
+-------+  (append both messages to the history, and go round again)
```

This is the ReAct pattern (Reason + Act; nothing to do with React.js) from a 2022 paper:
the model alternates reasoning, actions and observations of their results
([Yao et al.](https://arxiv.org/abs/2210.03629)). Anthropic's short definition of an agent
is "LLMs autonomously using tools in a loop"
([context engineering post](https://www.anthropic.com/research/effective-context-engineering-for-ai-agents)).
A harness can be small: mini-SWE-agent puts its whole agent class in about 100 lines of
Python, with bash as its only tool ([GitHub](https://github.com/SWE-agent/mini-swe-agent)).

### The rules that keep a conversation valid

Every `tool_use` gets exactly one `tool_result` with the same id, in the very next user
message. All results of one response go back together in one message, in the same order.
The real API rejects a history that breaks this, and mini_agent's fake models check the
same rules, so a mistake fails offline with an API-style error.

`stop_reason` is control flow. `end_turn` means the model has finished and `tool_use`
means it wants tools run. A response that stopped early is dangerous:

```python
# Responses that ended early: their tool calls may be cut off, so they must never run.
INCOMPLETE_STOPS = ("max_tokens", "model_context_window_exceeded", "refusal")
```

A `write_file` call cut off by `max_tokens` could write half a file. So such calls are
never run: each gets an error result (the pairing rule still holds), and the loop goes
round again so the model can retry in smaller steps. After a refusal the run ends.

Errors become results. An unknown tool, wrong arguments or an exception inside a tool must
never crash the loop: turn it into a `tool_result` with `is_error: true` and a message the
model can act on. Then there is `max_turns`: the harness, not the model, decides when
enough is enough.

Finally, the loop reports what happens through events (`self.emit`). The provided
`_observe` and `_tool_result` helpers emit them; the terminal UI prints them, and step 10
writes them to a transcript. The loop itself knows nothing about screens.

## Your task

Write five methods. In `mini_agent/tools.py`: `Tool.schema()` and `ToolRegistry.schemas()`.
In `mini_agent/agent.py`: `Agent.run`, `Agent.execute_tool_calls` and
`Agent.execute_tool_call`. Their docstrings list the rules, and the helpers `_observe`,
`_tool_result` and `_final_text` are provided: use them. The stubs also list what later
steps add ("Later steps add code here too"); ignore that for now.

The tests in `tests/test_step02_agent_loop.py` check (part of each test's name in brackets):

- `schema()` returns exactly `name`, `description` and `input_schema`
  (`tool_schema_is_exactly_what_the_model_sees`); `schemas()` keeps the order tools were
  added (`registry_schemas_keep_insertion_order`).
- `run` appends the user message, calls `self.model.complete(system=self.system,
  messages=self.messages, tools=self.tools.schemas())`, and returns as soon as a response
  has no tool calls (`an_answer_without_tools_ends_the_run`,
  `runs_a_tool_then_returns_the_final_answer`).
- Each response goes into the history unchanged, thinking blocks included
  (`assistant_content_is_kept_unchanged_including_thinking_blocks`), and is passed to
  `self._observe` (`events_let_a_ui_follow_along`, `token_usage_is_counted`).
- Each result carries the matching `tool_use_id` (`the_tool_result_goes_back_with_the_matching_id`),
  and all results of one response travel in one user message, in order
  (`parallel_calls_get_one_message_with_every_result_in_order`).
- An unknown tool, an exception and wrong arguments all become error results; the unknown
  tool's message names the tools that exist (`an_unknown_tool_becomes_an_error_result`,
  `an_exception_in_a_tool_becomes_an_error_result`, `wrong_arguments_become_an_error_result`).
- At most `max_turns` model calls; then emit `turn_limit` and return a short message
  (`the_turn_limit_stops_a_runaway_agent`).
- A second `run` continues the same conversation (`a_second_run_continues_the_same_conversation`).
- Calls from a response cut off by `max_tokens` never run; after a refusal, the run ends
  without running its calls, and the history stays valid
  (`tool_calls_from_a_cut_off_response_are_never_run`,
  `a_refusal_ends_the_run_without_running_its_tools`).

```bash
python course.py test 2
```

## Hints

Try on your own for 15 minutes first, then open one hint at a time.

<details><summary>Hint 1: an order to work in</summary>

The two `tools.py` methods are one line each. Then make the simplest test pass:
`python -m pytest tests/test_step02_agent_loop.py -k without_tools`. It needs only
"append, call, observe, append, return". Add tool calls next, and the early-stop rules
last. An error such as "tool_use ids were found without tool_result blocks immediately
after" means a result is missing or in the wrong message.
</details>

<details><summary>Hint 2: the shape of run</summary>

Append the user message. Then, at most `max_turns` times: call the model, observe the
response, append it, and collect its `tool_use` blocks. If there are calls and the stop
reason is in `INCOMPLETE_STOPS`, append one user message of error results; return
`self._final_text(response)` after a refusal, otherwise go round again. If there are no
calls, return `self._final_text(response)`. Otherwise append one user message holding
`self.execute_tool_calls(calls)`. After the loop, emit `turn_limit` and return a message.
</details>

<details><summary>Hint 3: nearly there</summary>

```python
for _ in range(self.max_turns):
    response = self.model.complete(system=self.system, messages=self.messages,
                                   tools=self.tools.schemas())
    self._observe(response)
    self.messages.append({"role": "assistant", "content": response["content"]})
    calls = [block for block in response["content"] if block.get("type") == "tool_use"]
```

In `execute_tool_call`, wrap `tool.function(**call["input"])` in `try`/`except Exception
as exc`, and build the error text from `type(exc).__name__` and `exc`.
</details>

Still stuck? `python course.py peek 2` shows the reference solution for this step only.

## See it work

```bash
python -m mini_agent --model demo:toys
```

A script plays the model; your loop does the rest. Watch the lines starting with `->`
(a tool call) and the indented results under them. Type `/history` to see the raw
messages, including the empty thinking blocks your loop passed back untouched.

```bash
python -m mini_agent --model demo:runaway
```

This model calls the calculator forever. The demo sets the turn limit to 5, so watch for
`[turn limit of 5 reached]`.

Now be the model in your own agent and repeat the opener:

```bash
python -m mini_agent --model human --toy --max-turns 4
```

Questions about what you saw:

1. In `demo:toys`, how many times did your loop call the model, and how many user messages
   carried tool results?
2. Why did the time and the dice roll come back in one message?
3. In `demo:runaway`, who decided to stop: the model or the harness? What would a paid run
   without a limit cost you?

## How real harnesses do it

Claude Code runs the same kind of loop, which its docs describe as three overlapping
phases: gather context, take action, verify results
([How Claude Code works](https://code.claude.com/docs/en/how-claude-code-works)). Claude
uses parallel tool calls by default, and the API guidance is the rule you just
implemented: all results of one response in one user message (splitting them teaches the
model to stop calling tools in parallel), and failed tools reported with `is_error: true`
instead of being dropped.

You do not always write the loop yourself. Anthropic also offers the SDK's Tool Runner,
which runs the loop for tools you define; the
[Claude Agent SDK](https://code.claude.com/docs/en/agent-sdk/overview.md), which is Claude
Code's harness as a library; and
[Managed Agents](https://platform.claude.com/docs/en/managed-agents/overview) (a beta),
where Anthropic hosts the loop and a sandbox for you.

See the real thing: [practice/missions/recon.md](../../practice/missions/recon.md).

## Check and reflect

<details><summary>1. Why must a tool call from a response cut off by max_tokens never run?</summary>

Its input may be incomplete, for example half a file for `write_file`. Running it could do
damage that looks like success.
</details>

<details><summary>2. Why return an error result for an unknown tool instead of skipping the call?</summary>

Every `tool_use` needs a `tool_result`, or the next request is rejected. And the error
tells the model which tools exist, so it can recover.
</details>

<details><summary>3. Why does the harness enforce max_turns instead of asking the model to stop?</summary>

The model may never decide to stop, and each turn costs time and money. A limit in code
always applies; an instruction is only a suggestion.
</details>

<details><summary>4. Where in your agent is the decision about which tool to call?</summary>

In the model. The loop only plumbs: it sends, runs what was asked and sends back. The
intelligence and the unreliability both live in the model.
</details>

Journal prompt: when you played the model, where were you tempted to bluff or cut corners,
and what in a harness could catch that?

## Going further

<details><summary>Stretch exercises and reading</summary>

- Add a toy tool of your own to `mini_agent/toy_tools.py` (a unit converter, say), then
  call it as the model.
- Write an `on_event` listener that prints the token usage of every model response, and
  pass it to `Agent(..., on_event=...)` in a small script with a `ScriptedModel`.
- Read the [ReAct paper](https://arxiv.org/abs/2210.03629) and Anthropic's
  [Building effective agents](https://www.anthropic.com/research/building-effective-agents)
  (December 2024).
- Read mini-SWE-agent's [source](https://github.com/SWE-agent/mini-swe-agent) and find its
  loop. What does it do instead of tool calls?
</details>

Next: the [interlude on workflows and agents](../interlude-workflows-vs-agents.md), then
[Step 3: Tools for coding](03-tools-for-coding.md).
