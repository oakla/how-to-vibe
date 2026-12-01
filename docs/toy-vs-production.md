# Toy vs production: what real harnesses add

*mini_agent has the same skeleton as a production coding agent. This page shows what the real
ones add on top, and why the course leaves it out.*

By step 11 your mini_agent has a loop, tools, permissions, compaction, memory, planning,
sub-agents, hooks, evals and an MCP client, and you wrote about 450 lines of it. Claude Code
and other production [harnesses](glossary.md#agent-harness) have the same parts, plus a great
deal of engineering on top. This page goes through what mini_agent leaves out, what real
harnesses do instead, and where in the course you build the mini_agent version.

The omissions are deliberate. Each feature below would bury the idea of a step under code that
has nothing to do with it, and several need a paid model, a particular operating system or a
server, while the course has to run offline on any laptop. Many make good capstone projects.
Product details are as of the time of writing (late 2026) and change often, so follow the
links for the current state.

| Topic | In mini_agent | Built in |
|---|---|---|
| [Streaming](#streaming) | `complete` returns a whole message | [step 1](steps/01-messages-in-message-out.md) |
| [Prompt caching](#prompt-caching-economics) | Automatic caching and an append-only history | steps [1](steps/01-messages-in-message-out.md), [5](steps/05-context-is-a-budget.md), [6](steps/06-memory-and-the-system-prompt.md) |
| [Parallel tools](#parallel-tools-and-safety) | Read-only calls run in threads | [step 8](steps/08-subagents.md) |
| [Edit tools](#safer-edit-tools) | Exact, unique text replacement | [step 3](steps/03-tools-for-coding.md) |
| [Checkpoints](#checkpoints-and-rewind) | None: commit before you delegate | [step 4](steps/04-permissions-and-safety.md) |
| [Sessions and resume](#sessions-transcripts-and-resume) | Messages in memory, a JSON Lines transcript | steps [7](steps/07-planning.md), [10](steps/10-evals-and-transcripts.md) |
| [Headless runs](#background-and-headless-runs) | `dont_ask` mode and the evals runner | steps [4](steps/04-permissions-and-safety.md), [10](steps/10-evals-and-transcripts.md) |
| [Compaction](#server-side-compaction-and-context-editing) | Client-side summary of older turns | [step 5](steps/05-context-is-a-budget.md) |
| [Fallbacks and effort](#model-fallbacks-and-effort) | An effort setting and refusal fallbacks | [step 1](steps/01-messages-in-message-out.md) |
| [Sandboxes](#os-sandboxes-containers-and-network-allowlists) | Path confinement, string rules, a scrubbed environment | steps [3](steps/03-tools-for-coding.md), [4](steps/04-permissions-and-safety.md) |
| [Auto mode](#auto-mode-classifiers) | An approver function (usually you) | [step 4](steps/04-permissions-and-safety.md) |
| [Hooks](#hooks-with-richer-events) | Three events, exit code 2 | [step 9](steps/09-hooks.md) |
| [Skills and MCP](#skills-and-mcp-ecosystems) | Local skills; MCP tools over stdio | steps [6](steps/06-memory-and-the-system-prompt.md), [11](steps/11-bonus-mcp.md) |
| [Subagents and teams](#subagent-nesting-and-agent-teams) | One level of read-only explorers | [step 8](steps/08-subagents.md) |
| [Worktrees](#worktrees) | One workspace folder | [step 8](steps/08-subagents.md) |
| [Telemetry and cost](#telemetry-and-cost-tracking) | Events, usage counts, a rough cost | steps [2](steps/02-the-agent-loop.md), [5](steps/05-context-is-a-budget.md), [10](steps/10-evals-and-transcripts.md) |

## Streaming

mini_agent's `complete` returns a finished message: you see nothing until the model is done,
and then the terminal UI prints the events for that response. Production harnesses usually
stream, so text appears as it is generated and a long answer can be stopped early. Claude
Code's headless mode, for example, can emit newline-delimited JSON events with
`--output-format stream-json` (add `--verbose` and `--include-partial-messages` for
token-by-token output), according to its
[headless docs](https://code.claude.com/docs/en/headless.md).

Streaming changes how a message arrives, not what the loop does with it. Your harness would
have to assemble each message from many small pieces, including half-written tool inputs,
before it could act: a lot of code and no new idea. The related problem mini_agent does handle
is interruption. If you press Ctrl+C after the model asked for tools, the provided
`repair_history` answers the dangling calls with error results, so the next request still
follows the pairing rule from [step 2](steps/02-the-agent-loop.md).

## Prompt caching economics

Every turn resends the whole conversation, so a long session pays for the same tokens again
and again. [Prompt caching](glossary.md#prompt-caching) removes most of that cost. On the Claude
API it is a prefix match over the tools, then the system prompt, then the messages: whatever is
byte-for-byte the same as in a recent request is read from the cache. Cache reads cost about a
tenth of the normal input price, and writing to the cache costs about 1.25 times the input
price. With an input price of $4 per million tokens (mini_agent's default model at the time of
writing; always check current pricing), a turn that sends 60,000 tokens, 58,000 of them an
unchanged prefix, costs:

```text
without caching:   60,000 tokens x $4.00 per million                  = $0.240
with caching:      58,000 tokens x $0.40 per million (cache read)     = $0.023
                 +  2,000 tokens x $5.00 per million (cache write)    = $0.010
                                                              total   = $0.033
```

The catch is the word "unchanged": any byte change in the prefix invalidates everything after
it. Classic silent cache breakers are a timestamp in the system prompt, JSON whose key order
varies, and a tool list that changes during a session. That is why mini_agent is built
append-only. The provided `AnthropicModel` turns on automatic caching (`"cache_control":
{"type": "ephemeral"}`, which you read in [step 1](steps/01-messages-in-message-out.md)); the
system prompt is built once per session ([step 6](steps/06-memory-and-the-system-prompt.md));
the CLI adds the `task` tool before the first request so the tool list never changes
([step 8](steps/08-subagents.md)); a mode switch is announced in the next user message instead
of an edited prompt (the CLI's `/mode` and `/plan`); and compaction, which has to rewrite
history, happens only when the context is nearly full ([step 5](steps/05-context-is-a-budget.md)).
The demo models even print a note whenever the start of the conversation changes between
requests.

Anthropic's API guidance spells out the same discipline for any harness: keep the history
append-only, freeze the system prompt and the tool list for a session, and announce changes by
appending messages. The same rules keep the model's signed thinking blocks valid, as step 5
explains. See the real thing in the
[context-and-cost mission](../practice/missions/context-and-cost.md).

## Parallel tools and safety

In [step 8](steps/08-subagents.md) your agent runs the tool calls from one response in
parallel threads, but only when every call is read-only; anything that can change files runs
one call at a time. Either way all the results go back in one user message, in the order of
the calls. That rule matters on the real API. Parallel tool use is on by default, and Anthropic's API
reference says to return all the results of one response in one user message, because
splitting them teaches the model to stop calling tools in parallel. Parallel safety is also one
of the arguments for dedicated tools over a single bash tool: a dedicated read-only tool can
safely run side by side with others, while a bash command is an opaque string the harness
cannot easily classify. Claude Code also runs subagents concurrently, up to 20 at once by
default ([subagent docs](https://code.claude.com/docs/en/sub-agents.md)).

Writes are where parallelism gets hard: two edits to one file, or a test run while an edit is
half done, give results that depend on timing. mini_agent sidesteps this by never running
writes in parallel, and the CLI takes a lock around approval prompts so that two parallel calls
never ask you at the same time.

## Safer edit tools

Your `edit_file` ([step 3](steps/03-tools-for-coding.md)) already does the most important
thing: it replaces one exact, unique piece of text and explains how to fix a miss. What it does
not check is whether the model has seen the file as it is now. The model may never have read
it, or the file may have changed since: you edited it in your editor, or a `run_command`
rewrote it. An edit based on an old view can quietly undo someone else's change.

A dedicated edit tool lets the harness check for that. Anthropic's agent design guidance gives
staleness checks (rejecting an edit if the file changed since it was read) as one of the
reasons to promote an action from bash to a tool of its own. A simple version has two rules:
refuse to edit a file the model has not read in this session, and refuse when the file on disk
no longer matches what it read. Other harnesses check more:
[SWE-agent](https://arxiv.org/abs/2405.15793v3)'s edit command runs a linter and rejects edits
that are not valid syntax, and Claude Code's edit tools refuse to write through a symlink.

<details><summary>Try it: a staleness check in about 25 lines</summary>

```python
import hashlib

from mini_agent.coding_tools import Workspace, edit_file, read_file


def guarded_file_tools(ws: Workspace):
    """read and edit functions that refuse to edit files the model has not seen as they are now."""
    seen: dict[str, str] = {}  # resolved path -> hash of the bytes the model last saw

    def fingerprint(path: str) -> tuple[str, str]:
        target = ws.resolve(path)
        return str(target), hashlib.sha256(target.read_bytes()).hexdigest()

    def read(path: str, start_line: int = 1, max_lines: int = 400) -> str:
        text = read_file(ws, path, start_line, max_lines)  # a helpful error if it is missing
        key, digest = fingerprint(path)
        seen[key] = digest
        return text

    def edit(path: str, old_text: str, new_text: str) -> str:
        key, digest = fingerprint(path)
        if seen.get(key) != digest:
            raise ValueError(f"Read {path} first: you have not read it, or it changed since you did.")
        result = edit_file(ws, path, old_text, new_text)
        seen[key] = fingerprint(path)[1]  # the agent's own edit does not make the file stale
        return result

    return read, edit
```

Use `read` and `edit` as the functions of the `read_file` and `edit_file` tools instead of
`partial(read_file, ws)` and `partial(edit_file, ws)` in `make_coding_tools`. Then decide what
`write_file` should do with a file the model has never read: overwrite it, or refuse?

</details>

## Checkpoints and rewind

mini_agent has no undo. The course's answer is the habit from
[step 4](steps/04-permissions-and-safety.md): commit before you delegate, so that `git diff`
shows what the agent did and `git restore` takes it back.

Claude Code adds checkpoints. It tracks the edits made by its file-editing tools, and every
prompt that starts a turn creates a checkpoint (the 100 most recent are kept, for about 30 days
by default). Pressing Esc twice on an empty prompt, or running `/rewind`, opens a menu that can
restore the code, the conversation or both, or summarize part of the conversation
([checkpointing docs](https://code.claude.com/docs/en/checkpointing.md)).

The documented limits are the instructive part. Changes made by Bash commands are not tracked,
so a file changed only by a shell command stays as it is and you revert it with git. Subagent
edits are usually not restored, edits made outside Claude Code or by other sessions are not
captured, and the docs say plainly that checkpoints are not a replacement for version control.
It is the same line you drew in step 3: a harness sees exactly what goes through its dedicated
file tools, and `run_command` can do anything. Saving a copy of each file before `write_file`
or `edit_file` changes it, plus an `/undo` command, would make a good capstone extension.

## Sessions, transcripts and resume

mini_agent keeps the conversation in `agent.messages`, in memory, and it is gone when you quit.
Some state outlives the session: the todo list in `.mini_agent/todos.json`
([step 7](steps/07-planning.md)), the agent's own notes in `.mini_agent/memory.md`
([step 6](steps/06-memory-and-the-system-prompt.md)) and, with `--transcript FILE`, a
[JSON Lines](python-toolbox.md#json-and-json-lines) record of every event
([step 10](steps/10-evals-and-transcripts.md)). But there is no way to resume a conversation.

Claude Code can resume: `/resume` picks up a session by ID or name
([commands reference](https://code.claude.com/docs/en/commands.md)), and headless runs accept
`--continue` or `--resume <session_id>`. Hooks receive a `transcript_path`, so your own scripts
can read a session's record.

Anthropic's post on [Managed Agents](https://www.anthropic.com/research/managed-agents) (April
2026) shows the idea underneath. It splits an agent into three parts: a session, which is an
append-only event log stored outside the context window; a harness, the loop that calls Claude
and routes its tool calls; and a sandbox, where code runs. Separating the "brain" (Claude plus
the harness) from the "hands" (sandboxes and tools) made containers replaceable, kept
credentials out of the sandbox and cut the median time to first token by roughly 60%.

The distinction to take away is between the session log and the
[context window](glossary.md#context-window). The log records everything that happened and is
never rewritten. The context is what the model sees on this turn, and compaction rewrites it.
In mini_agent the transcript is the log and `agent.messages` is the context. Resuming means
rebuilding a valid context from the log, which is one of the
[capstone](steps/12-capstone.md) options. (Your transcript does not record the user's
messages yet: that is the first thing you would add.)

## Background and headless runs

mini_agent is an interactive prompt (a REPL, for read-eval-print loop) with someone at the
keyboard. The closest it comes to an unattended run is the evals runner
([step 10](steps/10-evals-and-transcripts.md)), which uses the `dont_ask` mode from
[step 4](steps/04-permissions-and-safety.md) and an approver that always says no, because
nobody is there to answer.

Production harnesses are built to run without you. `claude -p "prompt"` runs Claude Code
non-interactively, with output as plain text, as JSON (the result, a session ID and metadata)
or as a stream of JSON events ([headless docs](https://code.claude.com/docs/en/headless.md)).
`--allowedTools` pre-approves tools with rule syntax such as `Bash(git diff *)`,
`--permission-mode` sets a baseline mode such as `dontAsk`, and `--permission-prompts none`
denies anything that would prompt. `--bare` skips loading hooks, skills, plugins, MCP servers
and CLAUDE.md for faster scripted runs (it needs an API key). Interactive work can move to the
background too: `claude --bg` starts a background session that you can find in the agent view
and resume later, and sessions on the web at claude.ai/code keep running in the cloud after you
disconnect ([where Claude Code runs](https://code.claude.com/docs/en/platforms.md)).

The safety rule is the one from step 4: when nobody can approve, anything that would ask must
be refused, and the run belongs in a container or a throwaway virtual machine. In the
[review-and-delegate mission](../practice/missions/review-and-delegate.md) you review the work
of a headless run.

## Server-side compaction and context editing

In [step 5](steps/05-context-is-a-budget.md) you build [compaction](glossary.md#compaction)
into the client: when the estimated size passes a threshold (150,000 tokens by default), the
model summarises the older turns, the recent ones are kept with their thinking blocks
stripped, and the CLI re-injects the todo list. Building it teaches you how a conversation is
put together: where you may cut (never between a tool_use and its tool_result), and why
rewriting history has a price.

On the Claude API you can hand this job to the server. Server-side compaction (a beta feature
at the time of writing) summarises earlier context automatically near a threshold, 150,000
tokens by default. Context editing, also in beta, clears old tool results or thinking blocks
instead of summarising, which Anthropic's
[context engineering post](https://www.anthropic.com/research/effective-context-engineering-for-ai-agents)
calls the lightest form of compaction.

Claude Code compacts automatically as a conversation nears the limit. `/compact` does it on
demand, with optional instructions about what to keep, and `/autocompact` sets how full the
window gets first. After compacting, it re-injects CLAUDE.md, auto memory, the plan and the
skill descriptions, and re-reads up to five recently modified files: the same idea as
mini_agent's re-injected todo list, on a larger scale
([context window docs](https://code.claude.com/docs/en/context-window.md)). Windows have also
grown: the [Claude Code best practices](https://code.claude.com/docs/en/best-practices) say
most current models have a 1M-token window and compact automatically, so running out of
context is rare, and they still recommend `/clear` between tasks for focus and cost.

## Model fallbacks and effort

The provided `AnthropicModel` (read it in [step 1](steps/01-messages-in-message-out.md))
already uses two production features. It sends an effort level (`MINI_AGENT_EFFORT`, default
`medium`): current Claude models decide for themselves how much to think, and the effort level
(low, medium, high, xhigh or max) is how you steer that. And it opts in to server-side refusal
fallbacks (`MINI_AGENT_FALLBACKS`, a beta feature): if the model declines a request, the API
can retry it on a fallback model within the same call. Underneath, the official `anthropic`
SDK retries failed requests with status 408, 409, 429 or 5xx twice, with backoff. mini_agent
adds no retries of its own: an API error ends the run, and the REPL shows it.

Effort is a harness setting with real consequences. Claude Code has an `/effort` command,
subagent files can set their own model and effort, and hook scripts receive the current effort.
Lowering Claude Code's default effort from high to medium was one of the causes of the quality
drop in Anthropic's April 2026 postmortem ([below](#every-component-is-an-assumption)). The
best practices docs also list "think hard" phrases among the things you can stop writing:
effort levels replace them.

## OS sandboxes, containers and network allowlists

mini_agent's protection is written in Python. `Workspace.resolve` confines the file tools to
one folder ([step 3](steps/03-tools-for-coding.md)), string rules decide allow, ask or deny,
and `safe_env` keeps secret-looking environment variables away from commands
([step 4](steps/04-permissions-and-safety.md)). None of that stops a shell command from
reaching anything your user account can. Claude Code's
[permission docs](https://code.claude.com/docs/en/permissions.md) say the same about its own
rules: Bash rules are not a security boundary, so pair them with the sandbox's network
allowlist.

A [sandbox](glossary.md#sandbox) is enforced by the operating system instead. Claude Code's sandbox (off by default;
`/sandbox` turns it on) uses the operating system's own isolation tools, Seatbelt on macOS and
bubblewrap on Linux and WSL2 (Linux inside Windows), while on native Windows commands run
unsandboxed. Writes are allowed only in the working directory, a
per-user temp folder and directories you add. Reads are broad by default, so credential files
need extra protection. Network traffic goes through a proxy that checks each host against an
allowlist that starts empty. The sandbox covers Bash commands and everything they start, but
not Claude's file tools, MCP servers or hooks, and the docs warn that it is not a complete
isolation boundary. Anthropic's
[sandboxing post](https://www.anthropic.com/research/claude-code-sandboxing) reports: "In our
internal usage, we've found that sandboxing safely reduces permission prompts by 84%."

Other products contain the agent in other ways. Anthropic's
[How we contain Claude](https://www.anthropic.com/research/how-we-contain-claude) (May 2026)
describes a temporary gVisor container (a container with an extra isolation layer) for
running code in claude.ai and a local virtual machine with an always-on boundary in Claude
Cowork, and Claude Code on the web runs each
session in an isolated cloud sandbox that keeps git credentials outside. OpenAI's Codex CLI
offers three sandbox modes: read-only, workspace-write and danger-full-access.

mini_agent skips OS sandboxing because it is different on every platform (Claude Code itself
has none on native Windows), and the course has to run anywhere. The habit to keep costs
little: run live agents and evals in a container or a throwaway virtual machine. The
[guardrails mission](../practice/missions/guardrails.md) has you try a real sandbox.

## Auto mode classifiers

In mini_agent the approver is a function ([step 4](steps/04-permissions-and-safety.md)). In
the CLI it is you, answering y, n or a; in the evals runner it always says no.

People turn out to be poor approvers: in Anthropic's data, users accepted 93% of manual
permission prompts. So Claude Code's auto mode hands the decision to model-based classifiers in
two layers ([auto mode post](https://www.anthropic.com/research/claude-code-auto-mode)). A
probe screens tool outputs for [prompt injection](glossary.md#prompt-injection) before the
agent reads them, and a transcript classifier checks each action before it runs, with a fast
yes-or-no filter first and step-by-step reasoning only when something is flagged. On real
traffic, 0.4% of safe actions were wrongly blocked and 17% of real overeager actions got
through. After 3 denials in a row, or 20 in total, control goes back to the human. Anthropic
calls this a big improvement over skipping permissions entirely, but not a replacement for
careful human review of high-stakes systems. Interactive Claude Code sessions now start in auto
mode, which the [permission modes docs](https://code.claude.com/docs/en/permission-modes.md)
say reduces prompts without guaranteeing safety. OpenAI's Codex CLI has a similar option,
`--approve-for-me`, which sends approvals to an automatic reviewer.

mini_agent's approver has the signature `(tool, tool_input, reason) -> bool`, so you could plug
a classifier in: a second model call that answers "is this action within what the user asked
for?". Measure its mistakes with [step 10](steps/10-evals-and-transcripts.md)'s evals before
you trust it.

## Hooks with richer events

Your hooks ([step 9](steps/09-hooks.md)) have three events: `pre_tool_use`, `post_tool_use` and
`stop`. Command hooks receive the event as JSON on stdin with a `hook_event_name` key, exit
code 2 blocks the call or sends feedback, and stop hooks can send the agent back to work at
most three times.

Claude Code uses the same conventions with far more reach
([hooks reference](https://code.claude.com/docs/en/hooks.md)). The reference lists 33 events,
among them SessionStart, UserPromptSubmit, PreToolUse, PostToolUse, PreCompact and Stop.
Matchers work much like yours: `*` or an empty
matcher matches everything, plain names joined by `|` are an exact list, and anything else is a
regular expression. Besides exit codes, a hook can print JSON to make decisions: `continue:
false` stops Claude, a PreToolUse hook can return a `permissionDecision` of allow, deny, ask or
defer with a reason, and `additionalContext` (up to 10,000 characters) adds information for the
model. Handlers need not be shell commands: they can also be HTTP endpoints, MCP tools, a
single-turn prompt to a model, or (experimentally) a subagent. Stop hooks receive
`stop_hook_active`, which is true when Claude is already continuing because of a stop hook,
and there is a cap of 8 consecutive continuations: the same problem your
`MAX_STOP_HOOK_ROUNDS` solves.

More reach means more risk. The containment post describes vulnerabilities where a hook defined
in a cloned repository's `.claude/settings.json` could run before the "Do you trust this
folder?" prompt. Hooks are code, and a repository can ship them. The
[hooks mission](../practice/missions/hooks.md) puts real Claude Code hooks to work.

## Skills and MCP ecosystems

mini_agent finds skills in `.mini_agent/skills/<name>/SKILL.md`, lists their names and
descriptions in the system prompt, and loads a skill's instructions when the model calls
`use_skill` ([step 6](steps/06-memory-and-the-system-prompt.md)). Its MCP client speaks the
current stateless revision of the protocol over stdio and uses tools only
([step 11](steps/11-bonus-mcp.md)).

Both ideas have grown into ecosystems. Anthropic published Agent Skills as an open standard in
December 2025 and later donated it to the Agentic AI Foundation, so the same skill folder can
work in different tools. Claude Code's skills live in `.claude/skills/<name>/SKILL.md` and
accept optional frontmatter (the settings block at the top of the file) such as `when_to_use`,
`allowed-tools` and `context: fork` (which runs the skill in a subagent); custom slash commands have been merged into skills
([skills docs](https://code.claude.com/docs/en/skills.md)). Install skills only from sources
you trust, and read any others first: a skill is instructions your agent will follow.

MCP brings what our client leaves out: remote servers over HTTP (`claude mcp add --transport
http <name> <url>`), OAuth-based authorization (so a remote server knows who you are and what
you allowed), resources and prompts as well as tools, and structured tool output. Claude Code can register a server just for you in one project (local
scope, the default), for everyone on a project through a committed `.mcp.json` (project scope),
or for all your projects (user scope), and it asks before using servers from a project's
`.mcp.json` ([MCP docs](https://code.claude.com/docs/en/mcp.md)). Many servers mean many tool
definitions in every request. The
[Tool Search Tool](https://www.anthropic.com/research/advanced-tool-use) loads definitions only
when Claude searches for them (about 85% fewer tokens in Anthropic's example), and presenting
servers as code APIs, as in
[Code execution with MCP](https://www.anthropic.com/research/code-execution-with-mcp), cut one
example from 150,000 tokens to 2,000. The risks grow with the ecosystem too (tool poisoning,
tool shadowing and rug pulls, covered in step 11), which is also why your client does not
believe a server that labels its own tools read-only. The
[MCP mission](../practice/missions/mcp.md) connects the course's toy MCP server to a real
agent.

## Subagent nesting and agent teams

Your sub-agents ([step 8](steps/08-subagents.md)) go one level deep: `make_task_tool` refuses to
give a sub-agent the `task` tool. The CLI's explorers get an explicit list of read-only tools,
run in parallel when they can, and add their token usage to the parent's.

Claude Code's subagents are Markdown files with YAML frontmatter (in `.claude/agents/` or
`~/.claude/agents/`) that can set their own tool allowlist, model, permission mode and maximum
number of turns, and even ask for their own worktree with `isolation: worktree`. Built-in ones
include Explore (fast, read-only codebase search), Plan and general-purpose. Up to 20 run at
once by default, and they can start subagents of their own, up to three layers below the main
conversation. The `CLAUDE_CODE_MAX_SUBAGENT_SPAWN_DEPTH` setting controls the depth, and 1 turns
nesting off ([subagent docs](https://code.claude.com/docs/en/sub-agents.md)).

Agent teams go further. They are experimental and off by default: one session leads, and the
teammates have their own context windows, share a task list and message each other directly.
The limits include one team per session and no nested teams, and teams use significantly more
tokens than subagents ([agent teams docs](https://code.claude.com/docs/en/agent-teams.md)).
Tokens are the real price of all this: Anthropic
[measured](https://www.anthropic.com/research/multi-agent-research-system) agents using about 4
times the tokens of chat, and multi-agent systems about 15 times. mini_agent stops at one level
because every extra layer multiplies the cost and makes runaway recursion possible. Either way,
the depth limit is a decision the harness makes, not the model.

## Worktrees

mini_agent works in one folder. Two agents editing the same folder at once would trip over each
other's half-finished changes, which is one reason [step 8](steps/08-subagents.md) runs only
read-only work in parallel.

A [git worktree](glossary.md#git-worktree) gives each agent its own checkout of the same
repository, on its own branch.
Claude Code has this built in: `claude --worktree <name>` (or `-w`) creates
`.claude/worktrees/<name>/` on a new branch called `worktree-<name>` and starts a session
there, a `.worktreeinclude` file copies gitignored files such as `.env` into new worktrees, and
subagents can run in worktrees of their own
([worktree docs](https://code.claude.com/docs/en/worktrees.md)). `/batch` builds on this: it
researches a change, splits it into 5 to 30 units and runs them in parallel worktree agents
that each open a pull request. Anthropic's
[C compiler project](https://www.anthropic.com/research/building-c-compiler) ran 16 agents in
parallel and coordinated them with simple lock files in git. Without any harness support,
`git worktree add ../project-feature -b feature` does the same by hand, and you can point
mini_agent at the new folder with `--workspace`. The
[parallel-agents mission](../practice/missions/parallel-agents.md) walks you through it.

## Telemetry and cost tracking

mini_agent's events ([step 2](steps/02-the-agent-loop.md)) feed both the terminal UI and the
transcript ([step 10](steps/10-evals-and-transcripts.md)). `Agent.usage` counts tokens and
model calls, sub-agents add theirs to the parent's ([step 8](steps/08-subagents.md)), and the
context manager counts what its summaries cost ([step 5](steps/05-context-is-a-budget.md)).
`/context` shows a rough cost from a small price table; with a paid model the CLI asks before
the estimated spend passes $2 (`--budget` changes that); and the eval report ends with tokens
per solved task.

Claude Code's `/usage` (also `/cost` and `/stats`) shows the session's cost, your plan's usage
limits and activity stats, and `/context` shows a colored grid of what fills the context window
([commands reference](https://code.claude.com/docs/en/commands.md)). Headless runs return
metadata with the result, and the CLI reference lists a `--max-budget-usd` flag, the
counterpart of `--budget`. Hooks receive the session ID and transcript path, so you can log
whatever you like.

The numbers worth watching are the ones mini_agent already shows: tokens and model calls per
task, and cost per solved task rather than per attempt.

## Four ways to get a harness

You do not have to build a harness to use one. Anthropic offers four levels:

| Option | Who writes the loop | Who hosts it | Built-in tools | When to use it |
|---|---|---|---|---|
| Your own loop on the Messages API | You (this course) | You | None: you write every tool | Learning, full control, other models too (mini_agent also runs local models) |
| The SDK's Tool Runner (`client.beta.messages.tool_runner` in the `anthropic` package) | The SDK | You | None: it runs the tools you define | An app that needs a few tools of its own and a standard loop |
| [Claude Agent SDK](https://code.claude.com/docs/en/agent-sdk/overview.md) (`claude-agent-sdk` for Python, `@anthropic-ai/claude-agent-sdk` for TypeScript) | Anthropic: Claude Code's loop, packaged as a library | You | Read, Write, Edit, Bash, Glob, Grep, WebSearch and WebFetch, plus hooks, subagents, MCP, permissions and sessions | Claude Code's abilities inside your own program or pipeline |
| [Claude Managed Agents](https://platform.claude.com/docs/en/managed-agents/overview) (beta) | Anthropic | Anthropic: the loop and a sandbox container for each session | A sandbox where code runs (see the docs for the current tool set) | Long-running, hosted agents without running the infrastructure yourself |

The SDK options need an API key: the Agent SDK authenticates with `ANTHROPIC_API_KEY`, and
Anthropic does not allow third-party developers to offer claude.ai login or its rate limits in
their products. A Claude subscription covers Claude Code itself
([step 1](steps/01-messages-in-message-out.md) explains the difference between a subscription
and an API key).

## Every component is an assumption

Anthropic's
[harness design post](https://www.anthropic.com/research/harness-design-long-running-apps)
(March 2026) states the principle behind this whole page: "every component in a harness
encodes an assumption about what the model can't do on its own." Models improve, so
assumptions go stale, and the post's advice is to re-test each piece when a new model arrives
and remove the ones that no longer matter. The examples are concrete:

- Claude Code turned its in-context todo tools off by default on current models. Your step 7
  todo list is scaffolding for weaker models, and the docstring of `planning.py` says so.
- Context resets, fresh sessions with structured handoffs, were built because Sonnet 4.5 showed
  "context anxiety": it wrapped up early as it neared what it believed was its context limit.
  Opus 4.5 mostly removed the need, and the Managed Agents post calls those resets dead
  weight. With Opus 4.6, the harness design post also dropped its sprint structure.
- The best practices docs keep a "What you can stop doing" table: IMPORTANT or YOU MUST
  emphasis, "think hard" phrases, using subagents mainly to save context, managing context
  aggressively, and describing your architecture in CLAUDE.md.
- Harness changes cut both ways. Anthropic's
  [April 2026 postmortem](https://www.anthropic.com/research/april-23-postmortem) traced user
  reports of worse quality to three changes in Claude Code itself, not in the model: a lower
  default effort (high to medium), a bug that kept clearing older thinking in sessions that had
  been idle, and a system prompt instruction to be less verbose, which hurt coding quality. All
  three were fixed by April 20, and Anthropic now runs broad per-model evals on every Claude
  Code system prompt change.

What this means for you:

1. Build each component to understand it, then treat it as a hypothesis rather than a fixture.
2. Measure. An [ablation](glossary.md#ablation), one component on versus off over many
   trials, is the headline experiment of [step 10](steps/10-evals-and-transcripts.md), and
   `todo_write` on versus off is a good first one.
3. Re-run your evals whenever the model, the prompt or the harness changes. A harness change
   alone can move the results in either direction.
4. Tell two kinds of assumption apart. Some are about ability (it cannot keep a plan in its
   head; it gives up near the context limit), and those fade as models improve. Others are
   about trust and attention: anything that reads untrusted text can be steered by it, people
   approve almost every prompt, and even auto mode's classifier let 17% of real overeager
   actions through. Permissions, sandboxes and hooks rest on the second kind, and a smarter
   model does not make them obsolete.
5. Date the advice you read, this page included.
