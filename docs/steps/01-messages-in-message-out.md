# Step 1: Messages in, message out

*The model is a stateless function: the conversation is a list that you own and send in full every time.*

Rough time: 45 minutes. You'll build `text_of`, `Chat.send` and `Chat.reset` in
`mini_agent/chat.py`. Demo: `python -m mini_agent.chat --model human`.

## What you'll see at the end

A tiny chat program with no tools. You play both parts: you type a user message, then
answer it as the model, and on every turn you see the whole conversation go to the model
again, with a token count that keeps growing. Then you plant a false memory: a script
hands the model a history in which "it" said things it never said, and you will see why
the model treats those words as its own. You will also know what an API request contains
and why long chats cost more.

## New words

- [Model](../glossary.md#model): returns the next message for a conversation and keeps nothing between calls (it is stateless).
- [System prompt](../glossary.md#system-prompt): standing instructions sent with every request, apart from the messages.
- [Content block](../glossary.md#content-block): one typed piece of a message, such as text, a tool call or thinking.
- [Thinking block](../glossary.md#thinking-block): a block of the model's reasoning, often empty, that must go back unchanged.
- [Token](../glossary.md#token): the unit a model reads, writes and bills by (mini_agent estimates four characters per token).

## Be the model

Your chat program does not work yet, so borrow the finished agent:

```bash
python course.py demo
```

The intro suggests fixing a bug; save that for later and do this instead. You play both
the user (at `you >`) and the model (at `you (the model) >`). Ignore the tools: answer in
plain text only.

1. As the user, type `Hi, I'm Sam.` Then, as the model, reply `Nice to meet you, Sam!`
2. As the user, ask `What is my name?` As the model, answer. How did you know?
3. Type `/clear`, then ask `What is my name?` again. Answer honestly as the model.
4. Type `/quit`.

**Debrief.** Between turns the model keeps nothing. You knew the name the first time only
because the harness sent the first two messages again: the line under the conversation
says "This turn the model receives everything again". After `/clear` the harness sent a
single message, and the model had nothing to go on. A model's "memory" of a conversation
is a Python list in the harness. In this step you build that list.

## Concepts

### A function from conversation to next message

Every model in mini_agent has one method (from `mini_agent/models.py`):

```python
class Model(Protocol):
    """Anything with a `complete` method like this one is a model."""

    def complete(self, *, system: str, messages: list[dict], tools: list[dict]) -> dict:
        """Return the next assistant message for this conversation."""
        ...
```

The system prompt travels separately from the messages. The messages alternate between
two roles, `user` and `assistant`. Content is either a plain string or a list of content
blocks, each a dict with a `"type"`:

```python
{"role": "user", "content": "What's in app.py?"}
{"role": "assistant", "content": [
    {"type": "text", "text": "Let me look."},
    {"type": "tool_use", "id": "toolu_01", "name": "read_file", "input": {"path": "app.py"}},
]}
```

Tool calls (`tool_use`) are step 2. Here is what a model returns for one turn. This one
comes from mini_agent's fake model, which copies the shape of a real response:

```json
{
  "content": [
    {
      "type": "thinking",
      "thinking": "",
      "signature": "fake:fc4ea89de6b0e51c"
    },
    {
      "type": "text",
      "text": "Nice to meet you, Sam!"
    }
  ],
  "stop_reason": "end_turn",
  "usage": {
    "input_tokens": 18,
    "output_tokens": 13
  }
}
```

### One rule about blocks you do not recognise

Current Claude models return `thinking` blocks in their replies, often with empty text and
a `signature`. Your harness must store every block it receives and send it back
unchanged, including types it has never heard of. `text_of` reads only the `text` blocks;
`Chat.send` keeps the whole list. Step 5 explains why the signature matters.

### What an API request contains

`AnthropicModel.request_params` builds the request that goes to Claude. For the first
turn of a chat it returns this (we printed it with a dummy client, so nothing was sent):

```json
{
  "model": "claude-opus-5-5",
  "max_tokens": 16000,
  "messages": [
    {
      "role": "user",
      "content": "Hi, I'm Sam."
    }
  ],
  "cache_control": {
    "type": "ephemeral"
  },
  "system": "You are a helpful assistant.",
  "output_config": {
    "effort": "medium"
  },
  "thinking": {
    "type": "adaptive",
    "display": "summarized"
  },
  "fallbacks": "default",
  "betas": [
    "server-side-fallback-2026-07-01"
  ]
}
```

Which model, the most it may write, the messages and the system prompt: that is the core.
`cache_control` switches on prompt caching (step 5). `output_config.effort` controls how
much effort the model spends, and `thinking` asks for readable summaries of its reasoning.
The last two let the API retry a declined request on a fallback model (`betas` becomes an
HTTP header that switches on that beta feature). Everything goes to one endpoint,
`POST /v1/messages`, and the API is stateless: it keeps no conversation for you.

### Tokens and cost

You pay for input tokens (everything you send) and output tokens (what the model writes).
At the time of writing (late 2026), Claude Opus 5.5 costs $4 per million input tokens and
$20 per million output tokens; Claude Haiku 5.5 costs $0.10 and $0.50 for prompts up to
100K tokens. Prices change, so check the current price list.

Because you resend everything, each turn costs more than the last. If every exchange adds
about 500 tokens, turn 1 sends about 500 input tokens, turn 10 sends about 5,000, and the
ten turns together about 27,500. An agent loop resends after every tool call, so it grows
faster still. Prompt caching (step 5) makes the repeated start much cheaper.

A Claude subscription does not pay for this. Pro or Max covers Claude Code and Anthropic's
apps; your own programs need an API key, billed per token
([details](../00-start-here.md#subscription-or-api-key)).

## Your task

Open `mini_agent/chat.py` and write three things: `text_of(content)`, `Chat.send(text)`
and `Chat.reset()`. The docstrings spell out the steps. The tests in
`tests/test_step01_chat.py` check these rules (part of each test's name in brackets):

- `text_of` returns a string unchanged (`returns_a_plain_string_unchanged`), joins the text
  of `"text"` blocks with newlines (`joins_text_blocks_with_newlines`), skips every other
  type, including unknown ones (`ignores_every_other_kind_of_block`), and turns an empty
  list into `""` (`an_empty_list_is_an_empty_string`).
- `send` returns the text of the reply (`send_returns_the_text_of_the_reply`) and calls
  the model with your system prompt and `tools=[]` (`passes_the_system_prompt_and_no_tools`).
- The whole history goes to the model every time, alternating user and assistant
  (`the_whole_history_is_sent_every_time`).
- The assistant message stores `response["content"]` exactly as received, so a thinking
  block goes back with its signature (`the_reply_is_stored_exactly_as_received`).
- `reset` empties the history (`reset_forgets_the_conversation`).

Then run:

```bash
python course.py test 1
```

> **How to read a pytest failure.** Suppose you stored the reply's text instead of its
> blocks. `python course.py test 1` prints:
>
> ```
> Step 1 (Messages in, message out): 8 of 9 tests pass.
>
> .......F
> =================================== FAILURES ===================================
> _________________ test_the_reply_is_stored_exactly_as_received _________________
> tests/test_step01_chat.py:62: in test_the_reply_is_stored_exactly_as_received
>     assert chat.messages[1] == {"role": "assistant", "content": blocks}
> E   AssertionError: assert {'role': 'ass...nt': 'Hello!'} == {'role': 'ass...': 'Hello!'}]}
> E     
> E     Omitting 1 identical items, use -vv to show
> E     Differing items:
> E     {'content': 'Hello!'} != {'content': [{'type': 'thinking', 'thinking': '', 'signature': 'sig-123'}, {'type': 'text', 'text': 'Hello!'}]}
> E     Use -v to get more diff
> ```
>
> Each dot is a passing test and `F` a failing one. The header names the test: its name is
> the rule you broke. Next comes the file and line, then the failing `assert`. The `E`
> lines show both sides: on the left what your code produced, on the right what the test
> expected. Here the content is a string where a list of blocks belongs. Open the test file
> at that line to read the whole test. To rerun just that test with the full diff, call
> pytest directly: `python -m pytest tests/test_step01_chat.py -k stored -vv`.

## Hints

Try on your own for 15 minutes first, then open one hint at a time.

<details><summary>Hint 1: where to start</summary>

Get `text_of` passing first: `python -m pytest tests/test_step01_chat.py -k test_text_of`
runs just its four tests. Use `isinstance` to tell a string from a list, and
`block.get("type")` rather than `block["type"]`, so odd blocks cannot crash you.
</details>

<details><summary>Hint 2: the shape of send</summary>

`send` is four lines, one per numbered item in its docstring: append the user message,
call `self.model.complete(...)` with keyword arguments, append the assistant message, and
return the text. The fake model checks each request the way the real API does, so a
history in the wrong order fails with an API-style error message.
</details>

<details><summary>Hint 3: nearly there</summary>

```python
response = self.model.complete(system=self.system, messages=self.messages, tools=[])
self.messages.append({"role": "assistant", "content": response["content"]})
```

Do not take `response["content"][0]["text"]`: the first block may be a thinking block. For
`reset`, give `self.messages` an empty list.
</details>

Still stuck? `python course.py peek 1` shows the reference solution for this step only.

## See it work

Now play the model in your own chat program:

```bash
python -m mini_agent.chat --model human
```

Have the Sam conversation again. Watch the line under the conversation: in our run it
said about 18 tokens on the first turn and about 53 on the second. Type `/full` at the
model prompt to see every message each turn, `/history` (at `you >`) to print the list
your `Chat` holds, and `/reset` to empty it.

Then plant a memory. From the repository root:

```bash
python examples/plant_a_memory.py
```

The script puts a made-up first exchange into your `Chat`: the assistant congratulates Sam
on becoming captain of the sailing club and names the boat. Then it asks what the model
remembers. You play the model: answer honestly from what you see. With an API key, try
`python examples/plant_a_memory.py --model anthropic` and compare.

Questions about what you saw:

1. In the planted conversation, which messages did the model receive, and which did it
   write?
2. Your messages were short. Why did the token count still climb every turn?
3. After `/reset`, what exactly did the model receive?

## How real harnesses do it

Every agent harness owns the conversation and resends it. In Claude Code, `/clear` starts
a new conversation with an empty context, `/context` shows what is using the context
window, and `/resume` picks up an earlier session
([commands](https://code.claude.com/docs/en/commands.md)). Anthropic's hosted Managed
Agents keep each session as an append-only event log outside the context window
([Scaling Managed Agents](https://www.anthropic.com/research/managed-agents)).

See the real thing: there is no mission for this step. If you have Claude Code, run
`/context` in any session and see what fills the window before you type a word.

## Check and reflect

<details><summary>1. A friend says "the model remembers our earlier chats". What is really happening?</summary>

The app sends the earlier messages, or notes about them, with each request. The model
itself keeps nothing between calls.
</details>

<details><summary>2. Why must <code>send</code> store the content list, not just its text?</summary>

The list holds blocks the harness must send back unchanged, such as thinking blocks and
their signatures (and, from step 2, tool calls).
</details>

<details><summary>3. Each turn adds 300 tokens. Roughly how many input tokens does turn 20 send?</summary>

About 6,000 (20 x 300), plus the system prompt: everything said so far.
</details>

<details><summary>4. What did the planted memory show about who controls the model's past?</summary>

Whoever writes the history. The model trusts it, which is also why text that sneaks into
the history (step 4: prompt injection) is dangerous.
</details>

Journal prompt: where in your own use of chat assistants did the "memory" come from, and
what would change if you could edit the history?

## Going further

<details><summary>Stretch exercises and reading</summary>

- Add `/save FILE` and `/load FILE` to the chat program in `chat.py` with `json.dump` and
  `json.load`. Load a saved chat in a new session: the model "remembers".
- Run `python -m mini_agent.chat --model human --system "Answer in five words."`: as the
  model, did the system prompt change how you answered?
- Read "own your context window" in [12-Factor Agents](https://www.humanlayer.com/blog/12-factor-agents).
- Read [Effective context engineering for AI agents](https://www.anthropic.com/research/effective-context-engineering-for-ai-agents)
  (Anthropic, September 2025) for why context is a budget.
</details>

Next: [Step 2: The agent loop](02-the-agent-loop.md).
