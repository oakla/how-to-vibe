# Journal template

> **How to use this template.** Copy this file to the root of your fork of the course as
> `JOURNAL.md` (then delete this title and this box from the copy), commit it, and add one entry at
> the end of each unit. Each entry has one prompt. Answer it with evidence first (a transcript
> excerpt, test output, a diff, token numbers), then a few sentences that explain the evidence in
> harness terms. The [glossary](glossary.md) has the words; the [self-assessment](self-assessment.md)
> is part of the U0 and U12 entries. To copy the file, run this from the repository root:
>
> ```bash
> cp docs/journal-template.md JOURNAL.md
> ```
>
> The same command works in PowerShell, where `cp` is a built-in alias for `Copy-Item`.

# My How to Vibe journal

- Started on:
- Coding agent I use for the missions (Claude Code, another agent, or none):
- How I run my own agent live (be the model, scripted demos, a local model, the Claude API):

## How I write entries

- Evidence first: paste 5-20 lines, not whole logs. Say where they came from (which command, demo
  or mission).
- Then explain them in harness terms: which part did what (the loop, a tool, the permission
  policy, compaction, memory, a hook, a grader) and what the model could and could not see.
- Failures and surprises make the best entries. Write down what you expected before you ran
  something, then what happened.
- Never paste API keys, tokens or passwords. Transcripts and command output can contain
  environment details, so check before you paste. If your fork is public, so is this journal.
- About ten minutes per unit is enough. Write the entry straight after the unit.

## Assumptions my harness makes

An Anthropic engineering post (March 2026) puts it this way: every component in a harness
encodes an assumption about what the model cannot do on its own. Those assumptions go stale as
models improve. Add a row whenever you build a component, and say how you could test whether a
stronger model still needs it.

| Unit | Component | What it assumes the model cannot do on its own | How I could test whether it is still needed |
|---|---|---|---|
| U2 | Turn limit (`max_turns`) | Reliably decide to stop calling tools | Count how many real runs hit the limit (the `runaway` demo always does) |
| | | | |
| | | | |
| | | | |

## Entries

### U0: Start here

> Paste a few lines of what you saw while playing the model in `python course.py demo`
> (the system prompt, the tool list or a tool result). What did the model know, and not know, that
> surprised you? Add your self-assessment score out of 20.

Date:

Evidence:

```text

```

In harness terms:

### U1: Messages in, message out

> Paste the history after three turns of `python -m mini_agent.chat --model human`, or
> the output of the planted-memory experiment (`python examples/plant_a_memory.py`). Point to the
> line that shows the model is stateless.

Date:

Evidence:

```text

```

In harness terms:

### U2: The agent loop

> Paste a transcript excerpt where the agent surprised you (a wrong or invented tool
> call, a runaway loop, a tool error, or something the real agent did in the recon mission) and
> explain it in harness terms. Which rule of the loop was involved?

Date:

Evidence:

```text

```

In harness terms:

### U3: Tools for coding (Milestone A: my agent fixed a bug)

> Paste the tool calls your agent made while fixing the playground bug (with
> `--model demo:fix-bug` or a live model). Which design choice in your tools (line windows,
> exact-match edits, truncation, timeouts) made the biggest difference, and where does the
> transcript show it?

Date:

Evidence:

```text

```

In harness terms:

### U4: Permissions and safety

> Paste the moment a tool call was denied, asked about or contained (in
> `--model demo:injection`, the red-team challenge or the guardrails mission). Which layer stopped
> it? Describe one way around your string rules that only a sandbox would stop.

Date:

Evidence:

```text

```

In harness terms:

### U5: Context is a budget

> Paste the line where your agent reported a compaction (`[context compacted: ...]`), `/context`
> numbers from before and after one, or the summary you wrote when you played the summariser. What
> did the summary lose that was needed later?

Date:

Evidence:

```text

```

In harness terms:

### U6: Memory and the system prompt

> Paste one line from an AGENTS.md or CLAUDE.md (the playground's, or the one you wrote
> for the practice project) and a transcript excerpt where the agent behaved differently because of
> it. What did you decide to leave out of the file, and why?

Date:

Evidence:

```text

```

In harness terms:

### U7: Planning and durable state (Milestone B: the core of a production harness)

> Paste a plan or todo list that survived a restart or a `/clear`, and the first thing
> the agent did with it. Did it help the agent carry on, or get in the way? Would a stronger model
> still need it?

Date:

Evidence:

```text

```

In harness terms:

### U8: Subagents

> Paste the token usage for the same question answered with and without subagents (or
> the diffs from the parallel-agents mission). Was the extra cost worth it, and what did the parent
> never see?

Date:

Evidence:

```text

```

In harness terms:

### U9: Hooks

> Paste a hook blocking or redirecting the agent (its stderr message, or the note from a
> stop hook). Is it guarding an action or an outcome? How could the agent still get around it?

Date:

Evidence:

```text

```

In harness terms:

### U10: Evals and transcripts (Milestone C: measured with evals)

> Paste your eval summary table and the transcript lines of one run that passed for the
> wrong reason (or a problem you nearly missed when reviewing an agent's work in the
> review-and-delegate mission). Which grader, or which review habit, catches it?

Date:

Evidence:

```text

```

In harness terms:

### U11: Bonus: MCP (optional)

> Paste one request and one response that you exchanged with the notes server, by hand
> or from a transcript. Which parts of a third-party server would you trust, and which would you check?

Date:

Evidence:

```text

```

In harness terms:

### U12: Capstone

> Paste your headline result (a number, and how many trials it rests on), then retake the
> self-assessment and paste both scores. Which answer changed most since U0, and what changed it?

Date:

Evidence:

```text

```

In harness terms:
