# Step 5: Context is a budget

*Every turn resends everything, so every token you keep is paid for again and again.*

Rough time: about 1.5 hours, plus the short context-and-cost mission. You will build a token
estimate, compaction (old turns become a summary, recent turns stay as they are) and the call
that runs it before each model request. Demo: `python -m mini_agent --model demo:long-task`

## What you'll see at the end

The long-task demo reads a 1,200-line log file in windows of 100 lines: the slow way, on
purpose. Twice, before a model call, your harness finds the conversation over the demo's
budget of 7,000 tokens and compacts it: the oldest turns become a short summary, the recent
turns stay word for word, and a line such as `[context compacted: about 8,640 -> 5,203
tokens]` appears. The demo model checks thinking signatures as the real API does, so the run
only finishes because your code stripped them from the kept turns. `/context` then shows what
the summaries cost.

## New words

- [Context window](../glossary.md#context-window): the most tokens a model can read in one request (1 million for current Claude models).
- [Prompt caching](../glossary.md#prompt-caching): the API reuses its work on an unchanged start of a request, which makes those tokens much cheaper.
- [Context rot](../glossary.md#context-rot): models use long contexts less reliably as they grow.
- [Compaction](../glossary.md#compaction): replacing older turns with a summary so that the conversation fits again.
- [Thinking block](../glossary.md#thinking-block): a content block holding the model's reasoning, signed with the conversation that produced it.

## Be the model: be the summariser (5-10 minutes)

You have not built compaction yet, so borrow the finished agent, with you as the model.
Everything after `--` goes to the agent: here, compact at about 3,000 tokens instead of
150,000.

```bash
python course.py demo -- --compact-at 3000
```

1. At `you >`, ask this instead of the intro's suggested task:
   `Read logs/server.log and tell me which errors happened.`
2. As the model, read the log in small windows: `/tool read_file path=logs/server.log
   max_lines=25`, then the same with `start_line=26`, `start_line=51` and so on. Remember
   what you see.
3. After about six reads the screen changes: the system prompt now asks for a summary, there
   are no tools, and the only message is a transcript of the oldest turns. You are the
   summariser. Long messages are clipped on screen, so type `/history` to see the whole
   transcript, then write your summary as the reply.
4. You are the agent again, and the conversation now starts with your summary. Finish the task.

Debrief. Did your summary keep the goal, the lines you had read, the fact that no ERROR had
turned up yet? Whatever you left out is gone unless the agent reads the file again. And the
summary was a model call of its own, with its own tokens: exactly the job your `compact`
method will hand to the model.

## Concepts

### Everything is resent, every turn

The model is stateless (step 1): every request carries the system prompt, the tool
definitions and every message so far. Each turn of an agent run adds a tool call and a tool
result, so each request is bigger than the last, and the total grows roughly with the square
of the number of turns. Say each turn adds about 2,000 tokens: turn 30 sends about 60,000, and
the whole run sends 2,000 times (1 + 2 + ... + 30), which is 930,000 input tokens. At the late
2026 price of Claude Opus 5.5 ($4 per million input tokens), that is about $3.72 of input.
Prices change, so check the current price list.

### Prompt caching

The API can cache the start of a request: the tools, then the system prompt, then the
messages, matched exactly. Reading cached tokens costs about a tenth of the normal input
price; writing them costs about 1.25 times. If each request in the example finds the previous
one in the cache, only the newest 2,000 tokens per turn are written fresh: about $0.30 of
writes plus $0.35 of reads, roughly $0.65 instead of $3.72. Your `AnthropicModel` already asks
for caching (`cache_control` in `request_params`). The catch: any change near the start, such
as a timestamp in the system prompt or one edited old message, invalidates everything after
it. So a good harness only ever appends.

### Context rot

Bigger windows do not make the problem go away. Current Claude models accept a million
tokens, but Chroma tested 18 models and found that performance got less reliable as inputs
grew, even on simple tasks ([Context Rot](https://research.trychroma.com/context-rot)).
Anthropic calls context an "attention budget"
([Effective context engineering for AI agents](https://www.anthropic.com/research/effective-context-engineering-for-ai-agents)).
A focused context is cheaper and gets better answers.

### Three shapes of compaction

When the conversation grows too long, replace part of it with a summary:

1. Server-side: the API summarises earlier context itself near a threshold (150,000 tokens
   by default; in beta at the time of writing). Use it in production when you can.
2. Simple: summarise everything, then restart from the summary plus state that must survive.
3. Keep-tail: summarise the old part, keep the recent turns word for word. You will build this
   one, because it makes you handle the structure of messages.

Keep-tail has one hard rule: never cut between a tool_use and its tool_result. The API rejects
a tool_result whose tool_use is missing, so the kept part must not start with a user message
that carries tool_result blocks. With `keep_recent=4` and nine messages:

```text
  0      1      2       3      4       5      6       7      8
  user   asst   result  asst   result  asst   result  asst   result
  |------------ summarised ----------| |------------ kept ---------|
                                       ^ cut = 5, an assistant message
```

A summary is lossy, so state that must survive word for word goes back in explicitly:
`ContextManager` takes a `reinject` function, and the CLI passes one that returns the current
todo list (step 7). Summaries cost tokens too, so `ContextManager.usage` counts them.

There are lighter tools as well. Context editing clears old tool results instead of
summarising (the API offers it, also in beta). Memory keeps notes in files (steps 6 and 7).
Just-in-time retrieval keeps references such as file paths, and loads content only when
needed: the long-task demo ends by admitting it should have searched first.

> **Why append-only?**
>
> Real Claude models return thinking blocks, and each one carries a [signature](../glossary.md#signature) bound to
> everything before it: the system prompt, the tools and every earlier message. Change any of
> that and the signature no longer matches. On API accounts created on or after 31 August
> 2026, sending such a block back is a 400 error (older accounts can opt in to the same
> check). So after compaction, `strip_thinking` removes the thinking blocks from the turns you
> keep. The same discipline keeps the prompt cache warm: freeze the system prompt and the tools
> for the session, announce changes by appending a message (as `/mode` does), and never edit
> old turns. Compaction is the one deliberate rewrite, and it costs a cache miss each time, so
> you compact near the limit, not every turn. The fake models in this course check signatures
> too, so forgetting `strip_thinking` stops the long-task demo with:
>
> ```text
> Error: InvalidRequest: messages.1.content.0: Invalid `signature` in `thinking` block. The block is bound to a different conversation: something before it (the system prompt, the tools or an earlier message) changed. Keep the history append-only, or remove the thinking blocks from turns you rewrite.
> ```

## Your task

Everything is in `mini_agent/context.py`, plus one line in `mini_agent/agent.py`; ignore the
stubs' notes about later steps. Read the provided helpers first: `render_transcript` (messages
as plain text for the summariser) and `has_tool_result`.

1. `estimate_tokens(messages, system="")`: about four characters per token. Count the
   characters of `system` and of `json.dumps(messages, ensure_ascii=False)`, and divide by 4
   with `//`.
2. `strip_thinking(messages)`: copies of the messages without `thinking` and
   `redacted_thinking` blocks. The tests check that it removes only thinking blocks, does not
   change its input (build new dicts), and never leaves a message empty (put
   `{"type": "text", "text": "(thinking omitted)"}` in instead).
3. `ContextManager.find_cut(messages)`: the largest index `i` with
   `1 <= i <= len(messages) - self.keep_recent` where `messages[i]` is not a tool-result
   message, or None for a short conversation. It keeps the recent messages and never orphans
   a tool_result.

Break point: `python course.py test 5` should now report 6 of 13 tests passing.

4. `ContextManager.compact(messages, model, system="")`: summarise the old part and keep the
   recent part. The summary request is a fresh conversation: `system=self.summary_prompt`,
   `tools=[]` and one user message holding `render_transcript(messages[:cut])` and a request
   to write the summary. Add 1 to `self.compactions` and the response's usage to
   `self.usage`. Return one user message (`SUMMARY_HEADER`, a newline, the summary, then a
   blank line and the `reinject()` text if there is any) followed by
   `strip_thinking(messages[cut:])`. The tests check that the compacted history is still a
   valid conversation, and that compaction reinjects state and counts its own cost.
5. `ContextManager.maybe_compact(messages, model, system="", emit=None)`: leave small
   conversations alone (return the very same list) and compact only when
   `estimate_tokens(messages, system) > self.max_tokens`; then report with
   `emit("compaction", before_tokens=..., after_tokens=...)` if `emit` was given.
6. In `Agent.run`, compact before every model call: if `self.context` is not None, replace
   `self.messages` with `self.context.maybe_compact(self.messages, self.model,
   system=self.system, emit=self.emit)`. In checkpoint 4, that replaces the `TODO(step 5)`
   line:

```python
        self.messages.append({"role": "user", "content": user_input})
        # TODO(step 9): count how often stop hooks have sent the agent back to work
        for _ in range(self.max_turns):
            # TODO(step 5): compact the history first if it has grown too long
            response = self.model.complete(system=self.system, messages=self.messages,
                                           tools=self.tools.schemas())
```

   The last two tests check that the agent compacts during a long run, and that compaction
   keeps signed thinking valid.

```bash
python course.py test 5
```

## Hints

<details><summary>Hint 1: a nudge</summary>

Go smallest first. `estimate_tokens` is one line, `find_cut` a loop that walks backwards, and
`compact` is "find the cut, make one model call, glue a new list together". `maybe_compact`
is three lines of logic.

</details>

<details><summary>Hint 2: an approach</summary>

In `strip_thinking`, keep the original message when nothing was removed, and build
`{**message, "content": kept}` when something was: never call `.remove` on the list you were
given. In `find_cut`, `range(len(messages) - self.keep_recent, 0, -1)` walks backwards and
stops before index 0. In `compact`, `text_of` (already imported) turns the summary response
into text.

</details>

<details><summary>Hint 3: nearly the solution</summary>

The end of `compact`:

```python
summary = text_of(response["content"]).strip()
extra = self.reinject() if self.reinject is not None else ""
text = f"{SUMMARY_HEADER}\n{summary}" + (f"\n\n{extra}" if extra else "")
return [{"role": "user", "content": text}] + strip_thinking(messages[cut:])
```

</details>

Still stuck? `python course.py peek 5` shows the reference solution for this step only. Rule
of thumb: try for 15 minutes, then the hints, then peek.

## See it work

```bash
python -m mini_agent --model demo:long-task
```

Abridged:

```text
-> read_file {"path": "logs/server.log", "start_line": 401, "max_lines": 100}
   ... (95 more lines)
[context compacted: about 8,640 -> 5,203 tokens]
(demo note: the start of the conversation changed since the last request, so a real API could not reuse its prompt cache here.)
-> read_file {"path": "logs/server.log", "start_line": 501, "max_lines": 100}
   ...
This is slow and fills my context. Searching would have been smarter from the start.
-> search {"pattern": "ERROR", "path": "logs/server.log"}
   ...
[context compacted: about 7,217 -> 3,813 tokens]
```

Then type `/context`:

```text
messages: 8
estimated tokens in the next request: about 3,906
usage so far (sub-agents included): {"input_tokens": 40120, "output_tokens": 348, "model_calls": 8}
usage for compaction summaries: {"input_tokens": 2537, "output_tokens": 110}
```

Before this step, the same run ended with 16 messages and 53,837 input tokens.

Read the transcript:

1. The first compaction went from 8,640 to 5,203 tokens, not to a few hundred. Why?
2. Why could a real API not reuse its cache right after a compaction, and why is that
   acceptable?
3. Run the demo again with `--compact-at 4000`. It compacts five times, the first time from
   5,232 to 5,223 tokens. What went wrong?

<details><summary>Answers</summary>

1. The CLI keeps the last six messages as they are, including three 100-line windows of
   about 1,600 tokens each.
2. The start of the conversation changed, so the cached prefix no longer matches. Compaction
   is rare, and the tools and system prompt at the very start still match.
3. The six kept messages alone exceed the budget, so every new tool result pushes it over
   again, and the first compaction could only summarise the opening request. A budget must
   leave room for the recent part; small tool outputs (step 3) help.

</details>

Be the model in your own agent: `python -m mini_agent --model human --compact-at 3000` repeats
the opening exercise, but now it is your `compact` that asks you for the summary.

## How real harnesses do it

Claude Code compacts automatically as a conversation nears the window limit. `/compact`
summarises on demand (you can say what to focus on), `/autocompact` sets how full the window
gets first, and `/context` shows what fills it. After compaction it re-injects CLAUDE.md, its
auto memory, the plan and the skill descriptions from disk, and re-reads up to five recently
modified files ([context window docs](https://code.claude.com/docs/en/context-window.md)):
your `reinject`, on a larger scale. Its best-practices page says most current models have 1M-token windows and
compact automatically, so running out of context is rare, and still recommends `/clear`
between tasks for focus and cost ([best practices](https://code.claude.com/docs/en/best-practices)).

If you build on the Messages API yourself, server-side compaction and context editing are
available (in beta at the time of writing), each response's `usage` reports
`cache_read_input_tokens` and `cache_creation_input_tokens` next to the normal counts, and a
token-counting endpoint gives exact numbers before you send a request.

Machinery like this also goes stale. Anthropic built context resets for Sonnet 4.5, which
tended to wrap up early as it neared what it believed was its context limit ("context
anxiety"), and those resets became dead weight on Opus 4.5
([Scaling Managed Agents](https://www.anthropic.com/research/managed-agents)). Re-test this
kind of harness feature whenever the model changes; step 10 shows how.

See the real thing: [practice/missions/context-and-cost.md](../../practice/missions/context-and-cost.md)
(the same budget, in a real agent).

## Check and reflect

1. Why does `find_cut` never return 0?
2. Why is the summary a user message, rather than an addition to the system prompt?
3. Why strip thinking blocks from the kept turns, but not from the summary message?
4. A 1M-token window fits your whole repository. Should you load it all?

<details><summary>Answers</summary>

1. Cutting at 0 would summarise nothing: `messages[:0]` is empty.
2. The system prompt stays frozen, so the start of the request still matches the cache after
   a compaction.
3. The summary is new text from your harness, with no thinking blocks; of the summariser's
   response you keep only the text.
4. Usually not. Fitting is not the same as being used well (context rot), and you pay for
   every token on every turn. Load what the step needs; let the agent search for the rest.

</details>

Journal prompt: think of a long chat with an AI assistant that went off track. What would a
good summary of its first half have kept, and what would you have dropped on purpose?

## Going further

<details><summary>Stretch exercises and further reading</summary>

- Add context editing: before compacting, replace the content of tool results older than the
  last few turns with a short placeholder. How often do you still need compaction? (Editing
  rewrites history too: strip the thinking blocks.)
- With an API key, compare `response["usage"]["input_tokens"]` with `estimate_tokens` for a
  few turns. Why is the estimate low? (It leaves out the tool definitions.)
- Write a better `SUMMARY_PROMPT` and compare summaries of the long-task transcript. You are
  the grader.
- Read Chroma's [Context Rot](https://research.trychroma.com/context-rot) report.

</details>
