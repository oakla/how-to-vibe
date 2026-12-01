# Step 7: Planning and durable state

*Anything that must outlive the context window has to live outside it: in a file, in git, or in a plan a human can read.*

Rough time: about 2.5 hours, including the mission. You'll build: a todo list that the model manages through a `todo_write` tool, saved to disk between sessions. Demo: `python -m mini_agent --model demo:plan`

## What you'll see at the end

The demo model writes a four-item plan before it touches anything, then updates it as it works: exactly one item marked `[>]` at a time, each one ticked `[x]` as soon as it is done. Start the agent again on the same folder, type `/todos`, and the plan is still there. Interrupt a run halfway, and the next session's system prompt ends with the unfinished list.

This is Milestone B. With steps 1-7 your agent has the core of a production harness: a loop, coding tools, permissions, context management, memory and planning. If you are on the Core path, this lesson is your finish line.

## New words

| Word | Meaning |
|---|---|
| [Durable state](../glossary.md#durable-state) | State kept outside the context window (files, git) that survives compaction and new sessions. |
| [Todo list](../glossary.md#todo-list) | The agent's plan: items with a status each, updated through a tool. |
| [Plan mode](../glossary.md#plan-mode) | A permission mode in which only read-only tools run: investigate and propose first. |
| [Progress file](../glossary.md#progress-file) | A file where an agent records what it has done, for the next session. |
| [Ablation](../glossary.md#ablation) | Switching one component off to measure what it contributes. |

## Be the model (10 minutes)

Use your own agent (steps 1-6 done):

```bash
python -m mini_agent --model human
```

1. As the user, type: `Add Kelvin support (c_to_k and k_to_c, with tests), fix the f_to_c bug, then add a Units section to README.md.`
2. As the model, make a start: `/tool read_file path=temperature.py`. Then end your turn with a short reply such as `Read the code. Kelvin next.`
3. Back at the `you >` prompt, type `/quit`: the session is over, as if it were the next morning.
4. Start the agent again and type: `Please continue where you left off.`

You are the model again. Before replying, write down what you would need to continue, and where you could find it.

<details><summary>Debrief</summary>

You get the system prompt and one sentence: the three-part request lived only in the old conversation. In a real project, `git status`, `git diff` and the files would show what changed, but nothing records what the user asked for, what is finished, or what comes next. The fix is to keep the plan itself in durable state.
</details>

## Concepts

### Why long tasks fail

Long tasks fail in boring ways: the agent forgets a step, stops halfway and declares victory, or loses the plan when the context is compacted or the session ends. Anthropic's harness for long-running coding agents targets similar failures, such as declaring the job done too early and marking features done without testing them ([Effective harnesses for long-running agents](https://www.anthropic.com/research/effective-harnesses-for-long-running-agents), November 2025). An initializer agent runs once and sets up an `init.sh` script, a progress log (`claude-progress.txt`), a first git commit and a feature list in JSON: over 200 features for a claude.ai clone, each starting as failing through a `passes` field. Every later session is a coding agent that first gets its bearings (it runs `pwd`, reads the git log and the progress file), picks the highest-priority unfinished feature, works on that one feature, then commits and updates the progress file. JSON was chosen because the model was less likely to wrongly edit it than Markdown.

### A todo list the model owns

Yours is smaller: a todo list the model rewrites with a tool. In the CLI it turns up in four places: in each `todo_write` result, so the model sees its plan whenever it changes it; in `.mini_agent/todos.json` inside the workspace, saved after every update; in the next session's system prompt, inside `<saved_todo_list>` tags, if it is unfinished; and after a compaction, where the CLI's `reinject` function adds it word for word to the summary (step 5). `/todos` shows it to you.

The tests check three design choices. The model sends the complete list every time and it replaces the old one: no item ids or patches to get out of sync. `update` validates everything before it changes anything, so a bad list raises `ValueError`, the old list survives, and your step 2 loop hands the error back to the model. And at most one item may be `in_progress`, which keeps the agent focused and tells a reader what is happening now.

### Plans a human can approve

You can also read a plan before any file changes. In step 4 you made `PermissionPolicy` deny every tool that is not read-only in `"plan"` mode, and `/plan` switches it on and off. The tool list stays the same: the system prompt and the tool definitions open every request, so changing them mid-session would break the prompt cache and, with current Claude models, invalidate earlier thinking blocks (step 5's "Why append-only?" box). Instead, the CLI puts a note at the start of your next message: `[Note from the harness: Plan mode is now ON. ...]`. `todo_write` is marked `read_only=True` although it writes a file: it only touches the harness's own notes, and planning is the point of plan mode. Remember that label in step 8.

### Scaffolding with an expiry date

"Every component in a harness encodes an assumption about what the model can't do on its own," Anthropic wrote in March 2026, so each piece deserves a re-test when a new model arrives ([Harness design for long-running application development](https://www.anthropic.com/research/harness-design-long-running-apps)). Context resets built for one model's "context anxiety" became dead weight on a later one ([Scaling Managed Agents](https://www.anthropic.com/research/managed-agents)). In-context todo tools are the same kind of scaffolding: production harnesses have dropped them for their newest models, and at the time of writing (late 2026) Claude Code no longer switches its todo tools on by default for current models.

Two kinds of state are tangled here. A plan the model rereads in its context is a crutch for attention, and stronger models need it less. State on disk (progress files, feature lists, git history) outlives the context and the session, whatever the model. Your todo list is both, so build it, then measure it. In step 10, `run_eval` takes a `make_agent(workdir)` function: write one that adds `make_todo_tool(TodoList(), workdir / ".mini_agent" / "todos.json")` and one that does not, then compare pass rates, turns and tokens per solved task. Write down your prediction now.

## Your task

Everything is in `mini_agent/planning.py`; there are no inserts in other files. Stubs elsewhere mention later steps (`# TODO(step 9)` and similar): ignore those for now. Implement:

- `TodoList.update(todos)`, `TodoList.render()` and `TodoList.all_done()`
- `TodoList.save(path)` and the classmethod `TodoList.load(path)`
- `todo_write(todos_input)`, the inner function of `make_todo_tool`, where `todos` is the `TodoList` and `todos_input` the model's list of dicts. The rest of the factory is written for you.

The tests check these rules:

- `test_update_replaces_the_whole_list`: the new list replaces the old one completely. An item without a status is `"pending"`.
- `test_update_strips_the_content`: `"  tidy up  "` is stored as `"tidy up"`.
- `test_update_rejects_a_bad_list_and_keeps_the_old_one`: missing or blank content, an unknown status such as `"done"`, or two items `in_progress` raise `ValueError`, and the old list stays exactly as it was.
- `test_render`: one line per item using `MARKS`, such as `"[x] a\n[>] b\n[ ] c"`. An empty list renders as `"(no todos)"`.
- `test_all_done`: true when every item is completed. An empty list counts as done.
- `test_save_and_load_round_trip`: `save` writes a JSON list of `{"content": ..., "status": ...}` dicts and creates missing folders; `load` reads it back; loading a file that does not exist gives an empty list.
- `test_the_agent_plans_with_the_todo_tool`: `todo_write` updates the list, saves it if a path was given, and returns `"Todo list updated:"`, a newline and the rendered list.
- `test_an_invalid_plan_is_reported_back_to_the_model`: let the `ValueError` escape from `todo_write`; your loop turns it into an `is_error` result. The test looks for `in_progress` in that error, so make your messages name the problem.

```bash
python course.py test 7
```

## Hints

Try for 15 minutes before you open a hint.

<details><summary>Hint 1: a nudge</summary>

Build the new items in a local list and assign `self.items` only at the very end, after every check has passed. Then a `ValueError` halfway leaves the old list alone. For the JSON file, `asdict(item)` (already imported) turns a `TodoItem` into a dict.
</details>

<details><summary>Hint 2: the approach</summary>

In `update`, read each dict with `todo.get(...)`: `str(todo.get("content") or "").strip()` gives clean content, and `todo.get("status") or "pending"` a status. Raise if the content is empty or the status is not in `STATUSES`. After the loop, count the items that are `in_progress` and raise if there is more than one. `render` joins `f"{MARKS[item.status]} {item.content}"` lines with `"\n"`. `save` calls `Path(path).parent.mkdir(parents=True, exist_ok=True)` before writing; `load` returns `cls()` if `Path(path).is_file()` is false. `todo_write` is three lines, with no `try`.
</details>

<details><summary>Hint 3: nearly the solution</summary>

```python
        items = []
        for todo in todos:
            content = str(todo.get("content") or "").strip()
            status = todo.get("status") or "pending"
            if not content:
                raise ValueError("every todo needs some content")
            if status not in STATUSES:
                raise ValueError(f"unknown status {status!r}; use one of {', '.join(STATUSES)}")
            items.append(TodoItem(content, status))
        if sum(item.status == "in_progress" for item in items) > 1:
            raise ValueError("only one todo can be in_progress at a time")
        self.items = items
```

`load` is the reverse of `save`: `json.loads` the text, then build a `TodoItem` from each dict.
</details>

Still stuck? `python course.py peek 7` shows the reference solution for this step only.

## See it work

```bash
python -m mini_agent --model demo:plan
```

Answer `y` to both edits and watch the list: one `[>]` at a time, items ticked as they finish. The demo runs in a fresh copy of the playground in a temporary folder, named on the second line of the output (`workspace: ...`). Quit, then start your agent on that folder, with your path (in quotes if it has spaces) in place of `PATH`:

```bash
python -m mini_agent --model human --workspace PATH
```

`/todos` shows all four items, ticked. `/system` does not include them, because the CLI only adds an unfinished list. To see one, run the demo again, press Ctrl+C at the first permission prompt, quit, start on the new folder and type `/system`. The prompt now ends like this:

```text
<saved_todo_list>
An earlier session left this todo list. Continue it if the user asks you to.
[x] Read temperature.py and its tests
[>] Add c_to_k and k_to_c
[ ] Add tests for both
[ ] Run the tests
</saved_todo_list>
```

Read the transcript:

1. The demo model's first words are "Three or more steps, so I'll plan first." Where does that rule come from?
2. The last update marks "Run the tests" completed, right after a test run that reported a failure. What did your harness check before accepting it?

<details><summary>Answers</summary>

1. From the tool description (`TODO_DESCRIPTION`): "Use it for any task with three or more steps". Models treat tool descriptions as instructions.
2. Only the format. "Completed" is the model's claim, not a fact. Checking outcomes is a job for hooks (step 9) and evals (step 10).
</details>

Now repeat the opening exercise in your own agent, and begin your turn as the model with a plan:

```text
/tool todo_write {"todos": [{"content": "Add c_to_k and k_to_c with tests", "status": "in_progress"}, {"content": "Fix the f_to_c bug", "status": "pending"}, {"content": "Add a Units section to README.md", "status": "pending"}]}
```

Quit, restart and ask it to continue: the system prompt that human mode shows you now ends with the plan. It stays until every item is completed (`python course.py playground --reset` clears it).

## How real harnesses do it

Plan mode in Claude Code is a permission mode too. You enter it with Shift+Tab, by starting one prompt with `/plan`, with `claude --permission-mode plan`, or by setting `permissions.defaultMode` to `plan`. Claude reads files and explores but does not edit your source until you approve the plan. When the plan is ready, it offers to go ahead in auto mode, go ahead with manual approval of edits, or keep planning ([plan mode docs](https://code.claude.com/docs/en/permission-modes.md#analyze-before-you-edit-with-plan-mode)). After compaction, Claude Code re-injects CLAUDE.md, auto memory, the plan and skill descriptions from disk, the same move as your `reinject` ([context window docs](https://code.claude.com/docs/en/context-window.md)).

For work bigger than one session, files carry the state. Anthropic's experiment with 16 parallel Claudes writing a C compiler recommends having agents keep READMEs and progress files, and coordinating them through simple lock files in git ([Building a C compiler with a team of parallel Claudes](https://www.anthropic.com/research/building-c-compiler)). Claude Code's experimental agent teams share a task list between teammates ([agent teams docs](https://code.claude.com/docs/en/agent-teams.md)).

See the real thing: [practice/missions/spec-and-plan.md](../../practice/missions/spec-and-plan.md). You write a spec first, use plan mode, and keep commits small.

## Check and reflect

1. Why does `update` check every item before assigning `self.items`?
2. Why is plan mode a permission mode rather than a smaller tool list?
3. `todo_write` is `read_only=True`, yet it writes a file. When could that label mislead another part of the harness?
4. What evidence would convince you that `todo_write` is worth keeping for the model you use?

<details><summary>Answers</summary>

1. A half-applied update would leave a list that is neither the old plan nor the new one. All or nothing means the model gets either its new plan or an error that says why, and it can resend.
2. The tool list is part of the prompt prefix: changing it mid-session breaks the prompt cache and invalidates earlier thinking blocks. Denying calls through the policy keeps the history append-only, and the model still knows which tools it will have once you approve.
3. Anywhere that treats "read-only" as "safe to hand out". A sub-agent given every read-only tool would get `todo_write` and could overwrite the parent's plan. Step 8 gives sub-agents an explicit list instead.
4. An ablation: the same multi-step tasks, several trials each, with and without the tool, comparing pass rate, turns and tokens per solved task, and how noisy those numbers are (step 10).
</details>

Journal prompt: think of a long task you did with an AI assistant (or would give one). Where did the plan live: in your head, in the chat, or in a file? What would a fresh session have needed to pick it up?

## Going further

<details><summary>Stretch exercises and reading</summary>

- Watch the plan survive compaction: run `python -m mini_agent --model demo:plan --compact-at 1500`, answer `y` twice, then type `/history`. The summary message ends with `The current todo list (kept word for word):` and the list (ignore the scripted summariser's canned sentence about a log file).
- After `/clear`, the CLI rebuilds the system prompt without the saved list. Change `mini_agent/__main__.py` so `/clear` keeps an unfinished list. Is that what someone who types `/clear` wants?
- Read [Effective harnesses for long-running agents](https://www.anthropic.com/research/effective-harnesses-for-long-running-agents) and [Harness design for long-running application development](https://www.anthropic.com/research/harness-design-long-running-apps).
</details>
