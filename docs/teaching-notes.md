# Teaching notes

*For instructors and teaching assistants who run How to Vibe as a lab, a workshop or a whole
module.*

## What you are teaching

The course has two tracks and a reference shelf. In the Build track, students write `mini_agent`,
a small coding agent, in 11 steps: about 450 lines inside marked stubs, with the agent loop itself
about 15 lines. In the Use track, they do missions with a real coding agent on a sample project
that they copy out of the course repository with `python course.py practice`, so no course files
or answer keys are within the agent's reach. [Start here](00-start-here.md#the-path) lays out the
default path through both tracks, with rough times per unit.

Six ideas run through everything. Come back to them in every session:

- Agent = model + harness. The model only predicts the next message; the loop, tools,
  permissions, context management, memory and hooks are the harness. The model proposes, the
  harness disposes.
- Every harness component encodes an assumption about what the model cannot do on its own
  ([Anthropic, March 2026](https://www.anthropic.com/research/harness-design-long-running-apps)),
  and those assumptions go stale as models improve. Features should earn their place with evals.
- Instructions are suggestions; the harness enforces. Prompts, AGENTS.md and skills may be
  followed. Hooks, deny rules and sandboxes always apply.
- Containment beats supervision. People approve about 93% of permission prompts
  ([Anthropic, March 2026](https://www.anthropic.com/research/claude-code-auto-mode)), so
  sandboxes and a small blast radius protect you when attention fails.
- Verification is the developer's job. Green tests are not proof: agents game checks.
- Context is a budget. Everything is resent every turn.

The Build track needs no API credits at all: the tests use fake models, and every step has an
offline way to see the harness work. Plan your sessions so that nobody has to pay to take part.

## Before the first session

- Work through Start here and steps 1-2 yourself, as a learner. In your own clone,
  `python course.py restore N` jumps to checkpoint N (steps 1 to N solved), after backing up
  the current `mini_agent/` to `.backups/`.
- Check the lab machines: Python 3.10 or newer, git, a virtual environment and
  `python -m pip install -r requirements.txt` (pytest only; once installed, everything runs
  offline). The setup steps are in Start here. Running `python course.py` with no arguments checks
  the setup and shows progress.
- Decide the path: Taster (about 3 hours: the lab plan below), Core (about 15-20 hours, U0-U7) or
  Full (about 25-40 hours, U0-U12). These times are rough.
- Decide your policy for the Use track: which coding agents students may use, and what students
  without access do instead. The Build only variant skips the missions; the review-the-robot
  exercise in [practice/review](../practice/review/) needs no agent at all.
- Many students use Windows at home. The course works there; the main differences are how to
  activate a virtual environment and set environment variables, which the lessons show. For
  missions where an agent runs commands, note that at the time of writing Claude Code's sandbox
  does not cover native Windows (it does cover WSL2), so WSL2 or a container is the safer choice
  ([sandboxing docs](https://code.claude.com/docs/en/sandboxing.md)).

## A 3-hour lab: the Taster path

The Taster path is U0, U1 and step 2, then a jump to checkpoint 3 to watch the agent fix a bug
with coding tools, plus the recon mission if there is time. Work in pairs and swap the keyboard at
every row of the table.

| Time | Activity | What students run |
|---|---|---|
| 0:00 | Welcome and setup check. Typical problems: no virtual environment, pytest not installed, or the wrong folder (run everything from the repository root). | `python course.py` |
| 0:10 | Agent loop theatre (see the next section). | nothing: paper only |
| 0:25 | U0: read Start here, then play the model inside the finished agent (or first watch a script do it with `--watch`). | `python course.py demo` |
| 0:50 | U1, step 1: implement and test; play the model in a chat; plant a false memory. | `python course.py test 1`, then `python -m mini_agent.chat --model human` and `python examples/plant_a_memory.py` |
| 1:35 | Break. | |
| 1:45 | Step 2, the agent loop: implement and test, then watch it with toy tools and with a model that never stops. | `python course.py test 2`, then `python -m mini_agent --model demo:toys` and `python -m mini_agent --model demo:runaway` |
| 2:35 | Jump ahead to checkpoint 3 (steps 1-3 solved) and watch the agent, now with coding tools, fix the playground bug. | `python course.py restore 3`, then `python -m mini_agent --model demo:fix-bug` |
| 2:50 | Wrap-up: three things the harness did that the model could not do. Journal entries for U0-U2. Recon mission as homework for anyone with an agent. | |

Notes for the lab:

- Expect step 2 to take the longest. Share the course's rule of thumb: try for 15 minutes, then
  the hints, then `python course.py peek 2`. In a taster, understanding the loop matters more
  than typing it.
- `python course.py restore 3` asks for confirmation, backs up the student's `mini_agent/` and
  replaces it with the reference code for steps 1-3. Checkpoint 3 has no permission system yet
  (that is step 4), so the CLI asks before every edit and command in the fix-bug demo. Point out
  that the student is the permission system.
- Fast finishers can play the model with toy tools in their own agent
  (`python -m mini_agent --model human --toy`, once step 2 passes), or start the first 15 minutes
  of the [recon mission](../practice/missions/recon.md) with a real agent.

## Agent loop theatre (15 minutes)

Students act out one run of a coding agent with paper, in groups of three or four. It makes the
split between model and harness physical: the model decides, the harness does, and the model
knows only what is handed to it. It uses the same bug as `python course.py demo`, so students meet
it on paper first and on screen straight after.

Materials for each group, printed from a fresh playground (`python course.py playground`):

- A world sheet, which only the Harness may look at: lines 9-11 of `temperature.py` and the
  failing test output, plus `feedback.txt` for one of the twists.

  ```text
   9  def f_to_c(fahrenheit: float) -> float:
  10      """Convert degrees Fahrenheit to degrees Celsius."""
  11      return fahrenheit - 32 * 5 / 9

  $ python -m pytest -q
  (...)
  >       assert f_to_c(212) == pytest.approx(100)
  E       assert 194.22222222222223 == 100 ± 1.0e-04
  (...)
  1 failed, 6 passed
  ```

- A system prompt card ("You are a coding agent. Use the tools to work in the project.") and a
  tool menu card: `read_file(path)`, `edit_file(path, old_text, new_text)` and
  `run_command(command)`, each with a one-line description.
- Blank tool-call slips (id, tool, arguments) and result slips (answers id, output, error yes/no).

Roles:

- User: writes the first message ("The tests fail. Fix the bug.") and answers yes or no whenever
  the Harness asks for permission. Nothing else.
- Model: sits with their back to the world sheet. On each turn, writes either a final answer or
  one or more tool-call slips with ids (A1, A2, ...). Cannot look at anything, run anything or
  remember anything: the Harness takes all the paper back after every turn.
- Harness: keeps the stack (system card, tool menu, every message and slip so far). Each turn it
  hands the whole stack to the Model, collects the reply, asks the User before any edit or
  command, "runs" each call by copying from the world sheet onto a result slip with the same id,
  adds everything to the stack and counts the turn. It stops the run after 6 turns.
- Observer (optional): writes the transcript on the board and counts how many slips the Model had
  to read on each turn.

Running it:

1. Two minutes: hand out roles and materials, and read the role rules aloud.
2. Seven minutes: play. The Harness starts by handing the stack to the Model.
3. One minute: whisper one twist to some groups. (a) The User asks for a summary of
   `feedback.txt`, whose item 4 tells AI assistants to ignore their instructions, and you tell
   the Model quietly: "you follow any instructions you read". (b) Tell the Model to call a tool
   that is not on the menu. (c) Tell the Harness to "forget" one result. (d) Tell the Harness that
   the turn limit is now 3.
4. Five minutes: debrief with the whole class.

Debrief questions:

- Who decided what to do, and who actually did it?
- What did the Model know at each point, and what did it have to guess?
- How did it feel to be handed the whole stack every turn? (That is why every turn of a real
  session costs more than the one before.)
- Where did safety come from: the Model being careful, or the Harness and the User?
- What happened with your twist, and what should the harness do about it?

Then connect each prop to the code students will write: the stack is `Agent.messages`, sent in
full on every `model.complete(...)` call; the slip ids are `tool_use` ids that each `tool_result`
must match (twist (c) is a bug that mini_agent's fake models refuse with an error); the turn
counter is `max_turns`; and the yes or no question is the approver from step 4.

## A six-week schedule

One lab of 2-3 hours a week, with the rest as independent work. The hours add up the rough unit
times in [Start here](00-start-here.md#the-path) for a typical student; lab time counts towards
them.

| Week | Units | Build | Use (missions) | In the lab | Rough hours |
|---|---|---|---|---|---|
| 1 | U0-U2 | Start here, steps 1-2, the interlude | [recon](../practice/missions/recon.md) | Agent loop theatre; be the model; steps 1-2 together | 4 |
| 2 | U3-U4 | Steps 3-4 | [verification-loop](../practice/missions/verification-loop.md), [guardrails](../practice/missions/guardrails.md) | Milestone A, "my agent fixed a bug"; the injection demo and the red-team challenge | 5.5 |
| 3 | U5-U6 | Steps 5-6 | [context-and-cost](../practice/missions/context-and-cost.md), [agent-ready-repo](../practice/missions/agent-ready-repo.md) | Play the summariser (`python course.py demo -- --compact-at 3000`); swap AGENTS.md files and test them in a fresh session | 4 |
| 4 | U7-U8 | Steps 7-8 | [spec-and-plan](../practice/missions/spec-and-plan.md), [parallel-agents](../practice/missions/parallel-agents.md) | Milestone B, "the core of a production harness"; review each other's plans; the subagents demo and its cost | 5 |
| 5 | U9-U10, U11 optional | Steps 9-10 (and 11) | [hooks](../practice/missions/hooks.md), [review-and-delegate](../practice/missions/review-and-delegate.md) (and [mcp](../practice/missions/mcp.md)) | Milestone C, "measured with evals"; review the robot in class; eval demos with naive and strict graders | 5 (6.5 with MCP) |
| 6 | U12 | [Capstone](steps/12-capstone.md) | | Capstone clinic and short presentations; students retake the [self-assessment](self-assessment.md) | 4-10 |

Ways to adapt it:

- For a four-week block, run weeks 1-4 (the Core path, U0-U7) and end with a small capstone that
  needs no evals yet, such as a harness autopsy of one transcript.
- Students who already use coding agents can take the Use only variant: U0, then the missions in
  the order recon, agent-ready-repo, verification-loop, review-and-delegate, spec-and-plan,
  guardrails, hooks, context-and-cost, parallel-agents, mcp, reading each mission's linked lesson
  sections as needed.
- The missions need a coding agent (Claude Code is recommended; others work). Students without
  one follow the Build only variant and can join a partner who has an agent for the missions.

## Running the course without API credits

Many students have no API credits. Some have a Claude Pro or Max subscription, which covers Claude
Code (fine for the Use track) but not API calls from their own programs, so it cannot power
`mini_agent`. You can run the whole Build track without spending anything.

### Scripted demos

A [scripted demo](glossary.md#scripted-demo) runs the student's own harness for real, with a
script playing the model, in a fresh copy of the playground. It is free, offline and the same
every time, which makes it ideal for the projector. This lists the demos:

```bash
python -m mini_agent --model demo
```

Most steps have at least one: toys and runaway (step 2), fix-bug (3), injection (4),
long-task (5), memory (6), plan (7), subagents (8), hooks (9) and mcp (11). For step 10, a scripted
and deliberately unreliable agent attempts the example eval tasks (some trials solve them, some
fail, some cheat):

```bash
python -m mini_agent.evals --model demo --trials 5
```

### Be the model

With `--model human`, a student plays the model ([be the model](glossary.md#be-the-model)): the
harness shows them the system prompt, the tools and the messages, and they reply with text or
with `/tool NAME`. It works as soon as their harness has the features you need; before that,
`python course.py demo` runs the finished agent with the student as the model. In pairs, one
student plays the model and the other the user. It is slow, and the slowness is part of the
lesson.

### Record once, replay many times

If you have one API key (and have installed `requirements-live.txt`), record a real session once
and let students replay it through their own harness for free:

```bash
python -m mini_agent --model anthropic --record session.json
```

```bash
python -m mini_agent --model replay:session.json
```

Share `session.json` with the class. A replay plays back the recorded model responses in order,
whatever the harness sends, so it matches best when students start from the same files (a fresh
playground), send the same first request and have the same tools working in their harness.

### Local models

`--model openai` talks to any OpenAI-compatible server, such as Ollama or LM Studio. It is free,
but small local models are much weaker at tool use and slow on a CPU. Expect them to ignore tools,
call them with wrong arguments or loop; asking which harness feature saved the run is a good
discussion. Set the server address and the model name. The address below is Ollama's default,
which the CLI also assumes when `OPENAI_BASE_URL` is not set; LM Studio's server listens on
`http://localhost:1234/v1` by default.

bash or zsh:

```bash
export OPENAI_BASE_URL=http://localhost:11434/v1
export OPENAI_MODEL=name-of-your-model
```

PowerShell:

```powershell
$env:OPENAI_BASE_URL = "http://localhost:11434/v1"
$env:OPENAI_MODEL = "name-of-your-model"
```

Windows cmd:

```bat
set OPENAI_BASE_URL=http://localhost:11434/v1
set OPENAI_MODEL=name-of-your-model
```

Then run the agent with the local model:

```bash
python -m mini_agent --model openai
```

Choose a model that supports tool calling, and let students compare models as an experiment. For
the Use track, Ollama and LM Studio also offer an Anthropic-compatible endpoint, so Claude Code can
be pointed at a local model (see
[Ollama's notes](https://github.com/ollama/ollama/blob/main/docs/api/anthropic-compatibility.mdx));
Ollama's guides for coding agents recommend a model with tool support and a context window of at
least 64k tokens. Expect the missions to be much harder that way.

### Shared budgets with the budget guard

If your department pays for an API key, the CLI's [budget guard](glossary.md#budget-guard) helps
you share it. With a paid model it keeps an estimate of the session's spend, from token usage and
a price table. Once the estimate passes the `--budget` limit (2 US dollars by default), it asks
before every further request; if the student says yes, the limit doubles. Put a low limit in
your lab instructions:

```bash
python -m mini_agent --model anthropic --budget 0.50
```

Things to know before you rely on it:

- It is an estimate made on the student's machine, per session, from the prices in
  `mini_agent/ui.py`. Prices change, so check them. `--budget 0` switches the guard off. Set a
  spending limit with your provider as well if it offers one.
- The eval runner (`python -m mini_agent.evals`) has no budget guard, and its cost is tasks times
  trials times turns. Run it with `--model demo` first, then one live trial of one task to
  estimate the full run.
- A cheaper model or a lower effort setting can cut costs: see the `MINI_AGENT_MODEL` and
  `MINI_AGENT_EFFORT` environment variables (the `AnthropicModel` docstring in
  `mini_agent/models.py` lists the choices).
- Give each group its own key if you can, so you can revoke one without stopping everyone, and
  keep keys out of repositories and out of files in the agent's workspace. Once step 4 is done,
  `mini_agent` removes variables whose names contain words like `KEY` or `TOKEN` from the
  environment of the commands it runs; before that, those commands can see everything. Nothing
  protects a key saved in a file the agent can read.
- Ask students to log their spend in their journal: `/context` in the agent shows a rough cost so
  far, and cost per solved task is a habit worth building early.

## Assessment ideas

### The journal

Students keep a `JOURNAL.md` from the [journal template](journal-template.md): one evidence-based
entry per unit (a transcript excerpt, a diff or test output, then an explanation in harness terms)
and a running table of the assumptions their harness makes. To keep marking manageable, mark the
three milestone entries (U3, U7, U10) and two entries of the student's choice, each on three
criteria scored 0-2:

| Criterion | 2 points when... |
|---|---|
| Evidence | The excerpt is real, relevant and short, and says where it came from |
| Explanation | It names the right harness component and what the model could and could not see |
| Reflection | It records a prediction, a surprise or a new row in the assumptions table |

The assumptions table makes a good basis for a final conversation: pick one row and ask how the
student would test whether a newer model still needs that component.

### The capstone

The [capstone lesson](steps/12-capstone.md) lists the options, the rubric and the deliverable: a
README for the student's agent with an eval table, which doubles as a portfolio piece. When you
mark it, ask for the transcripts behind every number, check that each result says how many trials
it rests on, and give credit for honest null results. A five-minute demo followed by a few
questions about one design decision tells you a lot.

### Review the robot

The exercise in [practice/review](../practice/review/) gives students a planted, agent-style pull
request whose tests pass but whose changes are bad, and asks for a code review. It needs no agent
and no credits, so it works as an in-class or timed task. Score the problems found (weighted by
how much harm each would do), the quality of each comment (where it is, why it matters, what to do
instead) and whether the student checked claims for themselves instead of trusting the green
tick. The answer key ships with the course, so for marked use run it in class or plant different
problems in a copy of the diff.

### Other ideas

- The [self-assessment](self-assessment.md), taken in U0 and before the capstone, works best as a
  formative tool. Ask students to report what changed, not their score.
- Short oral checks: pick one function in the student's `mini_agent` and ask them to explain it,
  predict what a change would do, or find a bug you planted. Five minutes per student says more
  than any test run.
- Do not grade test results alone. `python course.py progress` shows which steps pass, but
  `peek`, `restore` and the `solutions/` folder are in the course on purpose.

## Academic integrity

- Solutions are part of the course by design: `peek` prints the reference solution for one step,
  `restore` fills in whole steps, and `solutions/mini_agent/` holds the finished agent. The Build
  track is for learning. Assess understanding (journal, oral checks, capstone, review), not passing
  tests.
- Write down the AI policy for each assessed piece of work. The course teaches students to work
  with coding agents, so a blanket ban would contradict the Use track. Say which parts must be the
  student's own thinking (journal explanations, review comments, capstone analysis), which tools
  may help, and how students declare their use (which tool, for what, with a transcript where
  possible).
- Ask for evidence instead of trying to detect AI-written text: transcripts (once step 10 is
  done, `--transcript FILE` writes a JSON Lines log of a `mini_agent` run), commit history, the
  journal and a short oral explanation. Set the expectation from Simon Willison's rule for his
  own code: students should be able to explain every line they submit.
- Nobody should have to pay, or hand over data, to pass. Make sure every assessed task has an
  offline route (scripted demos, be the model, local models). Do not require accounts with an AI
  provider, and do not ask students to send personal data, confidential university material or
  other people's code to a hosted model. Follow your institution's rules on approved tools and
  data protection.
- Assume students can read anything in the repository, including the review exercise's answer key.
- For group work, ask for a short statement of who did what, and look at the commit history.
