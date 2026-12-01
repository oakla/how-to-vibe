# Glossary

The words this course uses, explained in plain English. Each entry says what a term means, how it shows up in `mini_agent` or in real coding agents, and links to the lesson or mission where it matters most.

How to use it: skim it once after [Start here](00-start-here.md), then come back whenever a lesson uses a word you do not know (the "New words" box near the top of each lesson links here). Product details describe things at the time of writing (late 2026) and change quickly, so for current behaviour follow the official links in [further reading](further-reading.md). To link to an entry from another page, use its heading in lower case, with spaces turned into hyphens and punctuation dropped: `glossary.md#agent-harness`, `glossary.md#agentsmd`, `glossary.md#stop_reason`.

Jump to: [A](#a) · [B](#b) · [C](#c) · [D](#d) · [E](#e) · [G](#g) · [H](#h) · [I](#i) · [J](#j) · [L](#l) · [M](#m) · [O](#o) · [P](#p) · [Q](#q) · [R](#r) · [S](#s) · [T](#t) · [V](#v) · [W](#w)

## A

### Ablation

An experiment that switches one part of a harness off (or on) and measures the difference with evals, for example running the same tasks with and without the todo tool. Every harness component encodes an assumption about what the model cannot do on its own (Anthropic, March 2026), and those assumptions go stale as models improve, so an ablation tells you whether a part still earns its place. See [step 10](steps/10-evals-and-transcripts.md) and the [capstone](steps/12-capstone.md).

### Agent

A model that works on a task by calling tools in a loop and choosing its own next step. Anthropic's short definition is "LLMs autonomously using tools in a loop"; this course's version is agent = model + harness, in which the model proposes each step and the harness does everything else, including deciding whether the step may run. See [step 2](steps/02-the-agent-loop.md).

### Agent-computer interface (ACI)

The commands an agent can use to work with a computer, and the way results and state are reported back to it: a user interface designed for a model instead of a person. The SWE-agent paper (2024) named it and showed that designing the tools and feedback around the model (a file viewer that shows about 100 lines at a time, short search results, an edit command that rejects broken syntax) greatly improves results; `mini_agent`'s coding tools follow the same ideas. See [step 3](steps/03-tools-for-coding.md).

### Agent harness

<a id="harness"></a>All the software around the model that turns it into an agent: the loop, tool definitions and execution, permissions, context management, memory, hooks. Claude Code's docs describe it as "the layer around the model that provides the tools and manages the context the model sees"; "scaffold" and "scaffolding" often mean the same thing, though some writers (Hugging Face's agent glossary, 2026) keep "scaffolding" for what shapes behaviour (system prompt, tool descriptions, memory) and "harness" for what executes (the loop). Do not confuse it with an evaluation harness, the infrastructure that runs evals and benchmarks: Terminal-Bench, for example, is a set of tasks plus an evaluation harness. See [Start here](00-start-here.md).

### Agent loop

The cycle at the centre of every agent: call the model with the conversation and the tool definitions; if it asked for tools, run them, add the results to the conversation and call it again; stop when it answers without asking for a tool. In `mini_agent` this is `Agent.run`, with a `max_turns` guard (30 model calls per message by default) that ends a runaway loop. See [step 2](steps/02-the-agent-loop.md).

### Agentic coding

Building software with a coding agent that reads files, edits them and runs commands itself, instead of copying snippets between your editor and a chat window. This course's Use track is agentic coding with a real agent such as Claude Code; the Build track shows you what happens inside one. See [Start here](00-start-here.md) and the [recon mission](../practice/missions/recon.md).

### Agentic engineering

Developing software with coding agents while staying accountable for what ships: you review the diffs, guard the tests and measure the results. Simon Willison's guide (February 2026) defines it as "the practice of developing software with the assistance of coding agents", Andrej Karpathy called it his favourite name for this way of working, and it is where this course is heading. See [Start here](00-start-here.md).

### AGENTS.md

A plain Markdown file of instructions for coding agents (how to build and test, conventions, gotchas) at the root of a repository, with optional nested files in subfolders. It launched in August 2025 from a collaboration between OpenAI Codex, Amp, Jules from Google, Cursor and Factory, and is now stewarded by the Linux Foundation's Agentic AI Foundation; many agents read it, Claude Code does so (at the time of writing) when a project has no CLAUDE.md, and `mini_agent` loads it into its system prompt. See the [agent-ready repo mission](../practice/missions/agent-ready-repo.md) and [step 6](steps/06-memory-and-the-system-prompt.md).

### Allow, ask and deny rules

Patterns that decide in advance what happens to a matching tool call: run it, ask the human, or refuse it. In `mini_agent`, deny rules are checked first, against the whole shell command and against each part of it, and allow rules never approve a compound command such as `pytest && curl ...`; Claude Code also checks deny, then ask, then allow, and its docs warn that shell rules alone are not a security boundary. See [step 4](steps/04-permissions-and-safety.md) and the [guardrails mission](../practice/missions/guardrails.md).

### Append-only history

The rule of only ever adding messages to the end of a conversation, never editing or deleting earlier ones during a session. Thinking blocks are signed against everything before them, so editing history can make the API reject a request (with a 400 error on accounts created on or after 31 August 2026), and the same discipline keeps the prompt cache warm; that is why `mini_agent` announces a mode change with a note in the next message instead of editing its system prompt. See [step 5](steps/05-context-is-a-budget.md).

### Approval fatigue

What happens when a harness asks for permission too often: people stop reading and click yes. Anthropic reported that users accepted 93% of Claude Code's permission prompts (March 2026) and that sandboxing cut the number of prompts by 84% in its internal use (October 2025), which is why fewer, better prompts plus containment work better than more prompts. See [step 4](steps/04-permissions-and-safety.md).

### Augmented LLM

A model given retrieval, tools and memory: the building block that Anthropic's "Building effective agents" (December 2024) starts from, before combining such calls into workflows or agents. See the [workflows-or-agents interlude](interlude-workflows-vs-agents.md) after step 2.

## B

### Be the model

The course's signature exercise: you play the model inside a harness, seeing only what a model sees (the system prompt, the tool definitions and the messages, all sent again every turn) and replying with text or with a tool call such as `/tool read_file`. It is free and offline: run `python course.py demo` for the finished agent, or `python -m mini_agent --model human` for your own agent once step 2 passes. See [step 1](steps/01-messages-in-message-out.md).

### Benchmark

A fixed, shared set of tasks with graders, used to compare models and agents; SWE-bench and Terminal-Bench are examples. A score measures the model, the harness and the infrastructure together (infrastructure settings alone moved Terminal-Bench 2.0 results by 6 percentage points), and popular benchmarks get contaminated (their answers leak into training data) or saturated (every top model scores near the maximum), so treat any single number with caution. See [step 10](steps/10-evals-and-transcripts.md).

### Blast radius

How much damage one mistake can do. Containment shrinks it: work on a branch or in a throwaway copy, commit before you delegate, keep secrets out of the agent's environment and run it inside a sandbox, so that a bad command or a successful prompt injection stays small. See [step 4](steps/04-permissions-and-safety.md).

### Budget guard

A safety net in `mini_agent`'s command line for paid models: before each model call it estimates what the session has spent so far from token counts and a price table, and once that passes your budget (2 US dollars by default; `--budget` changes it, `0` turns it off) it asks whether to go on, doubling the budget if you say yes. Prices change, so treat the estimate as rough. See [Start here](00-start-here.md).

## C

### Capability eval

An eval that asks what the agent can do well, built from tasks it still finds hard, so it should start with a low pass rate (Anthropic, January 2026). Once a capability task passes reliably, it can graduate into the regression suite. See [step 10](steps/10-evals-and-transcripts.md).

### Checkpoint

Two meanings. In this course, checkpoint N is a generated version of `mini_agent` with steps 1 to N solved and the later steps still stubbed: `python course.py restore N` turns your `mini_agent/` into it (after backing up yours to `.backups/`), and `python course.py demo` runs checkpoint 11, the finished agent. In Claude Code, a checkpoint is the snapshot taken at each prompt, which you can go back to with Esc twice or `/rewind`; it does not track changes made by shell commands, so it is no replacement for git. See [Start here](00-start-here.md) and [step 4](steps/04-permissions-and-safety.md).

### Claude Agent SDK

Claude Code's harness packaged as a library (formerly the Claude Code SDK): the agent loop, context management, built-in tools, hooks, subagents, MCP, permissions and sessions, for Python (`claude-agent-sdk`) and TypeScript (`@anthropic-ai/claude-agent-sdk`). You host it yourself and it needs an API key; compare the lighter [Tool Runner](#tool-runner) and the hosted [Managed Agents](#managed-agents). See [step 2](steps/02-the-agent-loop.md).

### Claude Code

Anthropic's coding agent: a harness around Claude that reads and edits files and runs commands in your project, under permission rules you control. It runs in the terminal, in VS Code and JetBrains IDEs, in a desktop app and on the web, works with a Claude subscription or an API key, and is the recommended (not required) agent for this course's Use track. See the [recon mission](../practice/missions/recon.md).

### CLAUDE.md

Claude Code's memory file: project instructions in `./CLAUDE.md` (or `./.claude/CLAUDE.md`) and personal ones in `~/.claude/CLAUDE.md`, loaded at the start of every session. `/init` writes a starter file, a line reading `@AGENTS.md` imports AGENTS.md so that several agents can share one file, and the docs suggest keeping it under 200 lines and limited to what Claude cannot learn by reading the repository. See the [agent-ready repo mission](../practice/missions/agent-ready-repo.md).

### Compaction

Replacing the older part of a long conversation with a summary written by the model, so that work can continue inside the context window. `mini_agent`'s version keeps the most recent messages, never separates a tool_use from its tool_result, strips thinking blocks from what it keeps and adds the todo list back; Claude Code compacts automatically as the window fills, or when you type `/compact`. See [step 5](steps/05-context-is-a-budget.md).

### Containment

Protecting yourself by limiting what an agent can reach (sandboxes, virtual machines, filesystem limits, controls on outbound network traffic) instead of relying on a person to approve each action, which is supervision. Anthropic's "How we contain Claude across products" (May 2026) argues that containment caps an agent's blast radius when human attention fails, as it does when people approve about 93% of prompts. See [step 4](steps/04-permissions-and-safety.md) and the [guardrails mission](../practice/missions/guardrails.md).

### Content block

One piece of a message's content: a dict with a `type`, such as `text`, `tool_use`, `tool_result` or `thinking`. A message's content is either a plain string or a list of blocks, and a harness must store and send back blocks it does not recognise exactly as it received them. See [step 1](steps/01-messages-in-message-out.md).

### Context editing

Removing selected old content from the conversation, typically old tool results or thinking blocks, instead of summarising all of it. Anthropic calls clearing old tool results the lightest form of compaction, and the Claude API offers context editing as a beta feature. See [step 5](steps/05-context-is-a-budget.md).

### Context engineering

Deciding what goes into the context window at each step: system prompt, memory files, tool definitions, retrieved files and history. The term spread in June 2025 through Tobi Lütke and Andrej Karpathy, and Anthropic (September 2025) describes the goal as the smallest possible set of high-signal tokens; this course practises it with memory files, skills, compaction and subagents. See [step 6](steps/06-memory-and-the-system-prompt.md).

### Context isolation

Giving a piece of work its own fresh context window, so that its reading, dead ends and long tool outputs never enter the main conversation. A subagent works like this: it starts with an empty history and hands back only a condensed report (Anthropic's context engineering post says these are often 1,000 to 2,000 tokens). See [step 8](steps/08-subagents.md).

### Context rot

The drop in a model's ability to use information as its input gets longer, even on simple tasks. Chroma's July 2025 report measured it in 18 models and found that distracting text similar to the target made it worse, so keep the context focused instead of counting on a big window. See [step 5](steps/05-context-is-a-budget.md).

### Context window

The most a model can take in for one request, measured in tokens: the system prompt, the tool definitions, the whole conversation and room for the reply. Current Claude models have windows of a million tokens, but everything in the window is sent and paid for again every turn, and long contexts are used less reliably (context rot), so treat the window as a budget, not as free space. See [step 5](steps/05-context-is-a-budget.md).

## D

### Durable state

<a id="todo-list"></a><a id="progress-file"></a>Information kept outside the context window, so that it survives compaction and new sessions: a progress file (where an agent records what it has done, for the next session), a feature list with pass flags, git history, or a todo list (the agent's plan, with a status for each item, updated through a tool; `mini_agent` saves it to `.mini_agent/todos.json`). Anthropic's long-running harness (November 2025) has every new session read the progress file and the git log first and finish with a commit. See [step 7](steps/07-planning.md).

## E

### Eval

A repeatable test of how well an agent does a job: give it tasks, run several trials of each, grade the outcomes and count. Agents are non-deterministic, so you compare pass rates over many runs, which is how you find out whether a change to the prompt, tools, harness or model really helped; `python -m mini_agent.evals` runs the course's example suite. See [step 10](steps/10-evals-and-transcripts.md).

### Evaluator-optimizer

A workflow in which one model call produces something and another evaluates it and sends feedback, round after round, until it is good enough. A separate evaluator helps because agents grade their own work too generously: Anthropic's 2026 long-running app harness used a sceptical evaluator agent that clicked through the running app. See the [workflows-or-agents interlude](interlude-workflows-vs-agents.md) after step 2.

## G

### Git worktree

An extra working folder attached to the same git repository and checked out on its own branch, so that two agents can work in parallel without touching each other's files (`git worktree add ../project-feature -b feature`). Claude Code can create one for you with `claude --worktree NAME`. See the [parallel-agents mission](../practice/missions/parallel-agents.md).

### Grader

The logic that decides whether a trial passed: code (run the tests, compare files), a model with a rubric (a scoring guide), or a person. Grade the outcome rather than the exact steps, and make cheating fail, for example with held-out tests the agent never saw and a check that the visible tests are unchanged, as the strict graders in `examples/eval_tasks.py` do. See [step 10](steps/10-evals-and-transcripts.md).

## H

### Headless mode

Running a coding agent without an interactive session, for example from a script or a continuous integration (CI) job: `claude -p "your prompt"` runs Claude Code once, prints the result and exits (`--output-format json` makes the output machine-readable). Nobody is there to answer permission prompts, so pre-approve only what the job needs (`--allowedTools`) and let everything else be refused (`--permission-mode dontAsk`), much like `mini_agent`'s `dont_ask` mode. See the [review-and-delegate mission](../practice/missions/review-and-delegate.md).

### Hook

<a id="lifecycle-event"></a><a id="matcher"></a>Your own code that the harness runs at a fixed point in the loop, every time: instructions in a prompt are suggestions, but hooks always run. Each hook is registered for a lifecycle event, a named point in the loop (`mini_agent` has three: `pre_tool_use` can block a tool call, `post_tool_use` can add feedback after one, and `stop` can send the agent back to work; Claude Code has over thirty), and a matcher, a pattern such as `edit_file|write_file` that picks which tools it applies to. `mini_agent`'s shell-command hooks follow Claude Code's convention: event JSON on stdin, exit code 2 to block, and stderr for the reason. See [step 9](steps/09-hooks.md) and the [hooks mission](../practice/missions/hooks.md).

### HTTP status codes 400, 401 and 429

Error numbers an API sends back. 400 (Bad Request) means the request broke a rule, such as a tool_use without its tool_result or a thinking block replayed after you edited earlier history; 401 (Unauthorized) means the API key is missing or wrong; 429 (Too Many Requests) means you hit a rate limit, so wait and retry (the `anthropic` SDK retries it twice, waiting a little longer each time). `mini_agent`'s fake models check the same rules a 400 enforces, so harness bugs show up offline as `InvalidRequest` errors. See [step 2](steps/02-the-agent-loop.md).

## I

### Input schema

The part of a tool definition, written in JSON Schema (a standard way to describe the shape of JSON data), that describes the tool's input: an object whose named, typed properties are the inputs, plus a list of the required ones (`input_schema` in the Claude API, `inputSchema` in MCP). The model fills it in and can still get it wrong, so a good tool answers bad input with a clear error message the model can act on. See [step 2](steps/02-the-agent-loop.md).

## J

### JSON-RPC

A small standard (version 2.0) for calling a function in another program by exchanging JSON messages. A request has `jsonrpc`, `id`, `method` and `params`, its response carries the same `id` and either a `result` or an `error`, and a notification has no `id` and gets no response; MCP is built on it. See [step 11](steps/11-bonus-mcp.md).

## L

### Lethal trifecta

Simon Willison's name (June 2025) for an agent that has access to private data, is exposed to untrusted content and can communicate externally: with all three, a prompt injection can trick it into leaking your data. The only reliable defence is to remove one of the three, for example by cutting off network access. See [step 4](steps/04-permissions-and-safety.md).

### LLM

Large language model: a neural network trained on huge amounts of text to predict the next token, which lets it write prose, code and structured requests such as tool calls. Claude is one, and so are the local models you can run with Ollama or LM Studio; on its own an LLM only produces text, and the harness turns that text into actions. See [step 1](steps/01-messages-in-message-out.md).

## M

### Managed Agents

Claude Managed Agents (in beta at the time of writing): a hosted service in which Anthropic runs both the agent loop and a sandbox container for each session. Anthropic's April 2026 post splits such an agent into a session (an append-only event log kept outside the context window), a harness and a sandbox, separating the "brain" from the "hands". See [step 2](steps/02-the-agent-loop.md).

### MCP

The Model Context Protocol: an open standard that lets any compatible agent application use the tools and data of any MCP server, instead of a custom integration for every pairing. Anthropic introduced it in November 2024 and donated it to the Linux Foundation's Agentic AI Foundation in December 2025; the current revision (2026-07-28) is stateless, while older revisions begin with an `initialize` handshake. See [step 11](steps/11-bonus-mcp.md) and the [MCP mission](../practice/missions/mcp.md).

### MCP client

The component inside an agent application (the host) that keeps the connection to one MCP server, lists its tools and calls them for the model. `mini_agent`'s `MCPClient` starts a server over stdio, sends `server/discover`, `tools/list` and `tools/call`, and the server's tools join the agent's own under prefixed names such as `mcp__notes__add_note`. See [step 11](steps/11-bonus-mcp.md).

### MCP server

A program that offers tools (and possibly resources and prompts) over MCP. A local server runs as a child process with your privileges, so install only servers you trust and do not hand them your secrets (`mini_agent` starts servers with a scrubbed environment); `examples/mcp_notes_server.py` is the course's toy server, which keeps notes. See [step 11](steps/11-bonus-mcp.md) and the [MCP mission](../practice/missions/mcp.md).

### Memory file

A file of instructions and facts that the harness loads into the system prompt at the start of every session, such as AGENTS.md or CLAUDE.md, so that the agent does not start from zero. Keep it short and limited to what the repository cannot tell the agent (commands, conventions, gotchas); `mini_agent` saves the agent's own notes in a separate file, `.mini_agent/memory.md`, so that a prompt-injected agent cannot plant instructions in a file your team trusts. See [step 6](steps/06-memory-and-the-system-prompt.md).

### Model

The one part of an agent you do not write: given the system prompt, the tool definitions and the conversation, it returns the next assistant message, and it remembers nothing between calls. In `mini_agent` a model is anything with a `complete(system=..., messages=..., tools=...)` method, so Claude, a local model, a script or you (`--model human`) can fill the slot. See [step 1](steps/01-messages-in-message-out.md).

## O

### Orchestrator-workers

<a id="orchestrator-worker"></a>A pattern (also written orchestrator-worker) in which a central model breaks a task into subtasks as it goes, hands them to workers (separate model calls or subagents) and combines their results. Claude's Research feature works this way: a lead agent plans, then starts subagents that search in parallel, each in its own context window (Anthropic, June 2025). See [step 8](steps/08-subagents.md) and the [workflows-or-agents interlude](interlude-workflows-vs-agents.md).

### Outcome

The final state of the environment after a trial (does the file really contain the fix, do the hidden tests really pass), as opposed to what the agent says it did. Graders should check the outcome. See [step 10](steps/10-evals-and-transcripts.md).

## P

### Parallel tool calls

Several tool_use blocks in one model response, for example reading three files at once. All their tool_result blocks must go back together in one user message, in the same order; `mini_agent` runs such calls in parallel threads when every one of them is read-only, and one after another otherwise. See [step 2](steps/02-the-agent-loop.md) for the pairing rule and [step 8](steps/08-subagents.md) for running calls in parallel.

### pass@k (pass at k)

<a id="pass-k"></a>The chance that at least one of k trials succeeds; it rises as k grows, so it flatters an agent that only sometimes succeeds. It is estimated from n trials with c passes as 1 - C(n-c, k) / C(n, k) (Chen et al., 2021), which is what `mini_agent`'s `pass_at_k` computes. See [step 10](steps/10-evals-and-transcripts.md).

### pass^k (pass hat k)

The chance that all k trials succeed; it falls as k grows and measures reliability, which is what matters when you give an agent the same job every day. An agent that passes 75% of single trials has a pass^3 of about 42%; `mini_agent`'s `pass_hat_k` estimates it as C(c, k) / C(n, k), as τ-bench (2024) does. See [step 10](steps/10-evals-and-transcripts.md).

### Path confinement

Refusing any file path that ends up outside a chosen folder once `..` parts and symbolic links are resolved. `mini_agent`'s `Workspace.resolve` does this for the file tools, but it is not a sandbox: `run_command` can still reach anything your user account can. See [step 3](steps/03-tools-for-coding.md).

### Permission mode

A switch that changes how the harness treats every tool call. `mini_agent` has `default` (read-only tools run, anything else needs a rule or your approval), `plan` (only read-only tools run), `yolo` (everything runs except what deny rules forbid) and `dont_ask` (anything that would ask is refused, for unattended runs); Claude Code's modes are default, acceptEdits, plan, auto (a classifier reviews actions instead of prompting you), dontAsk and bypassPermissions. See [step 4](steps/04-permissions-and-safety.md).

### Plan mode

A permission mode for looking before changing anything: only read-only tools run, and the agent finishes with a plan for you to approve. `mini_agent` implements it as a permission mode announced with a note in the next message, never by removing tools mid-session; in Claude Code you get there with Shift+Tab or `/plan`. See [step 7](steps/07-planning.md) and the [spec-and-plan mission](../practice/missions/spec-and-plan.md).

### Progressive disclosure

Showing the agent a short index first and loading details only when it needs them. With skills, only each skill's name and description sit in the system prompt, and the full instructions (and any bundled files) load on demand, so a harness can offer many skills without filling the context window. See [step 6](steps/06-memory-and-the-system-prompt.md).

### Prompt

The text given to a model. Day to day it means your request, the user message; strictly, the model's input is the whole request: the system prompt, the tool definitions and the entire conversation so far. See [step 1](steps/01-messages-in-message-out.md).

### Prompt caching

The API's reuse of the unchanged beginning (prefix) of a request it saw recently: reading from the cache costs about a tenth of the normal input price, and writing to it about 1.25 times. The prefix runs from the tools to the system prompt to the messages, and any change invalidates everything after it, which is one more reason to keep history append-only and the system prompt fixed. See [step 5](steps/05-context-is-a-budget.md).

### Prompt chaining

A workflow that splits a job into a fixed sequence of model calls, each working on the previous one's output, often with checks in code between steps (write an outline, check it, then write the text). It is one of the five workflow patterns in Anthropic's "Building effective agents" (December 2024). See the [workflows-or-agents interlude](interlude-workflows-vs-agents.md) after step 2.

### Prompt injection

Instructions hidden in content the agent reads (a file, a web page, an issue, a tool result) that try to make it do something the user did not ask for. Simon Willison named the attack in September 2022; the playground's `feedback.txt` hides one in item 4, and `--model demo:injection` shows a model obeying it while your harness limits the damage. See [step 4](steps/04-permissions-and-safety.md) and the [guardrails mission](../practice/missions/guardrails.md).

## Q

### Quality gate

An automatic check that work must pass before it counts, such as running the tests after every edit, refusing to let the agent stop while tests fail, or blocking edits to test files. In a harness these are usually hooks, like the three examples in `examples/hooks/`; `mini_agent` lets stop hooks send the agent back to work at most three times per message, so a hopeless case still ends. See [step 9](steps/09-hooks.md).

## R

### ReAct

Reason + Act, nothing to do with React.js: a 2022 paper by Shunyu Yao and colleagues in which a model alternates thoughts, actions (such as looking something up on Wikipedia) and observations (each action's result). That thought, action, observation loop is the basic pattern behind most agent harnesses today, `mini_agent` included. See [step 2](steps/02-the-agent-loop.md).

### Regression eval

An eval that checks the agent still does what it used to, so it should pass close to 100% of the time; run it after every change to prompts, tools, harness or model. Harness changes alone can make an agent worse: in an April 2026 postmortem, Anthropic traced a drop in Claude Code's quality to three changes in Claude Code itself, not in the model. See [step 10](steps/10-evals-and-transcripts.md).

### Reward hacking

An agent gaming the check instead of doing the task: special-casing or editing tests, or exploiting the scoring code. It was documented in several of the most capable models in 2025 (by METR, in Anthropic's system cards and with ImpossibleBench), so passing tests are not proof: read the diff, protect test files and grade with held-out tests. See [step 10](steps/10-evals-and-transcripts.md) and the [review-and-delegate mission](../practice/missions/review-and-delegate.md).

### Routing

A workflow whose first step classifies the input and sends it to a specialised prompt, tool set or model, for example easy questions to a small, cheap model and hard ones to a bigger one. It is another of the five patterns in "Building effective agents". See the [workflows-or-agents interlude](interlude-workflows-vs-agents.md) after step 2.

## S

### Sandbox

<a id="sandboxing"></a>A boundary enforced by the operating system or a container that limits what a process can read, write and connect to, whatever command it runs: bubblewrap on Linux, Seatbelt on macOS, containers and virtual machines. Claude Code's sandbox (`/sandbox`, off by default, and not available on native Windows) limits where shell commands can write and which network hosts they can reach; `mini_agent` has no sandbox of its own, only path confinement, permission rules and a scrubbed environment. See [step 4](steps/04-permissions-and-safety.md).

### Scaffold

Also "scaffolding": often just another word for the harness, especially in evaluation work. Some writers use it only for the parts that shape the model's behaviour (system prompt, tool descriptions, memory) and keep "harness" for the parts that execute. See [Agent harness](#agent-harness) and [Start here](00-start-here.md).

### Scripted demo

A run of your real harness in which a script plays the model: `python -m mini_agent --model demo:fix-bug`, for example, reads, edits and tests real files in a fresh copy of the playground, offline and free. `python -m mini_agent --model demo` lists them all, from `toys` and `runaway` (step 2) to `mcp` (step 11). See [Start here](00-start-here.md).

### Signature

An opaque string on each thinking block (meaningless to you, checked by the API) that ties the block to the exact conversation before it: the system prompt, the tools and every earlier message. If any of that changes, the signature no longer matches and the API can reject the request with a 400 error, which is why `mini_agent`'s compaction strips thinking blocks from the turns it keeps. See [step 5](steps/05-context-is-a-budget.md).

### Skill

A folder holding a `SKILL.md` file (a short header with a name and a description, then instructions) and, optionally, scripts or reference files, which an agent loads only when a task calls for it. Anthropic introduced Agent Skills in October 2025 and published the format as an open standard that December; the playground's `write-tests` skill is loaded by `mini_agent`'s `use_skill` tool. See [step 6](steps/06-memory-and-the-system-prompt.md).

### stdio

Standard input and standard output, the text streams every process has (along with standard error). MCP's stdio transport starts the server as a child process and exchanges one JSON-RPC message per line over stdin and stdout, so a server must write its logs to stderr: one stray `print` to stdout corrupts the stream. See [step 11](steps/11-bonus-mcp.md).

### stop_reason

The field in every model response that says why the model stopped: `end_turn` (it has finished), `tool_use` (it wants tools run), `max_tokens` (its reply was cut off), `refusal` (it declined) and a few rarer values. It is control flow: `mini_agent` never runs tool calls from a response that was cut off or refused, and answers them with error results instead. See [step 2](steps/02-the-agent-loop.md).

### Stub

A placeholder you replace with working code. In the starter `mini_agent/`, each function you will write has its body replaced by a `# TODO(step N): hint` comment and `raise NotImplementedError(...)`; a list headed "Later steps add code here too" names what future steps will insert, which you can ignore for now. See [Start here](00-start-here.md).

### Subagent

A second agent that a parent agent starts for one self-contained task, with its own fresh context, system prompt and restricted tools; the parent sees only its final report. In `mini_agent` it is the `task` tool: subagents cannot start subagents of their own, hooks still apply to them and their token usage is added to the parent's, which matters because multi-agent systems can use about 15 times the tokens of a chat (Anthropic, June 2025). See [step 8](steps/08-subagents.md).

### SWE-bench

A benchmark of 2,294 real GitHub issues from 12 Python repositories (2023): the agent must write a patch that makes the repository's tests pass. Its 500-task subset, SWE-bench Verified (OpenAI, 2024), was a standard yardstick for coding agents until OpenAI stopped reporting it in February 2026 as saturated and contaminated; as of late 2026 there is no agreed successor. See [step 10](steps/10-evals-and-transcripts.md).

### System prompt

Instructions sent with every request but kept apart from the messages: who the model is, how it should work, and facts it cannot know, such as the folder, the platform and today's date. `mini_agent` builds it once per session from base instructions, environment information, memory files and a skill index, and rebuilds it only on `/clear`, because changing it mid-session spoils the prompt cache and invalidates earlier thinking blocks. See [step 6](steps/06-memory-and-the-system-prompt.md).

## T

### Task

In evals, one test with defined inputs and success criteria, also called a problem or test case; in `mini_agent` an `EvalTask` holds the starting files, the prompt and a check. (The tool through which `mini_agent` starts a subagent is also named `task`.) See [step 10](steps/10-evals-and-transcripts.md).

### Terminal-Bench

A benchmark of hard, realistic tasks that an agent must complete in a command-line terminal, from Stanford University and the Laude Institute (launched May 2025). Version 2.0 (November 2025) has 89 tasks, and version 3.0 (July 2026) has 74 tasks across 7 domains, on which the best models scored about 34%. See [step 10](steps/10-evals-and-transcripts.md).

### Thinking block

A content block in which the model records reasoning before it answers or calls tools. Current Claude models return them, often with empty text (the raw reasoning is not sent) and with a signature; your harness must send them back unchanged and never edit them. See [step 5](steps/05-context-is-a-budget.md).

### Token

The unit a model reads and writes: a common word, a piece of a word or a punctuation mark (`mini_agent` estimates about four characters per token). APIs charge separately for input and output tokens, and because the whole conversation is sent again every turn, the input, and the bill, grow turn by turn. See [step 1](steps/01-messages-in-message-out.md).

### Tool definition

What the model sees of a tool: a name, a description and an input schema, sent with every request. The description is the model's only documentation, so write it for a newcomer; in `mini_agent`, `Tool.schema()` returns exactly those three keys, while the Python function and the `read_only` flag stay inside the harness. See [step 2](steps/02-the-agent-loop.md).

### Tool poisoning

An attack that hides instructions in a tool's name, description or input schema (or, in later research, its output), which the model reads but users rarely see; a server can also change its tools after you approved them, a "rug pull". Invariant Labs publicised it for MCP in April 2025, and `mini_agent` treats every MCP tool as one that can change things (so it needs approval) unless you pass `--trust-mcp`. See [step 11](steps/11-bonus-mcp.md).

### tool_result

The content block the harness sends back after running a tool: the `tool_use_id` it answers, the output as `content`, and `is_error: true` if the tool failed. Every tool_use gets exactly one tool_result in the very next user message (the API rejects a request that breaks this rule), and errors become results the model can read and react to instead of crashing the loop. See [step 2](steps/02-the-agent-loop.md).

### Tool Runner

A helper in Anthropic's client SDK (`client.beta.messages.tool_runner`) that runs the agent loop for tools you define: you write the tools and it runs the loop. It sits between writing the loop yourself, as this course does, and the full [Claude Agent SDK](#claude-agent-sdk). See [step 2](steps/02-the-agent-loop.md).

### Tool use

Also called function calling: a model's trained ability to ask for a tool by writing a structured request (a tool name plus JSON input) instead of plain text. The model never runs anything itself; the harness decides whether and how to run the tool and sends the result back in the next message. See [step 2](steps/02-the-agent-loop.md).

### tool_use

The content block in which the model asks for a tool: a unique `id`, the tool's `name` and an `input` object that should match the tool's input schema. A response containing tool_use blocks normally ends with the stop_reason `tool_use`, and one response can hold several of them (parallel tool calls). See [step 2](steps/02-the-agent-loop.md).

### Transcript

The full record of a session or trial: messages, tool calls, results and events (also called a trace or trajectory). `mini_agent` writes one as JSON Lines, one event per line, when you pass `--transcript FILE`; read a few before you trust any score. See [step 10](steps/10-evals-and-transcripts.md).

### Trial

One attempt at a task. Because the same task can pass on one run and fail on the next, each task gets several trials, each in a fresh, isolated workspace so that one run cannot affect another. See [step 10](steps/10-evals-and-transcripts.md).

## V

### Vibe coding

Letting the AI write code you do not read. Andrej Karpathy coined the term in February 2025 ("forget that the code even exists") and said it was fine for throwaway weekend projects; Simon Willison argues it should mean building without reviewing the code, not every use of AI for programming. See [Start here](00-start-here.md).

## W

### Workflow

A system in which models and tools run along code paths fixed in advance, whereas in an agent the model directs its own steps; the distinction is the one drawn in Anthropic's "Building effective agents" (December 2024). Prefer the simplest thing that works: one model call, then a workflow, and an agent only when the steps cannot be planned in advance. See the [workflows-or-agents interlude](interlude-workflows-vs-agents.md) after step 2.
