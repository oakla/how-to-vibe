"""Run mini_agent interactively:  python -m mini_agent [options]

Features switch on as you implement the course steps. Until a step is done, the CLI
falls back to something simpler and tells you so. (Provided: you do not need to edit
this file, but reading it shows how the pieces fit together.)
"""

from __future__ import annotations

import argparse
import io
import json
import os
import re
import shlex
import shutil
import sys
import tempfile
import threading
from pathlib import Path
from types import SimpleNamespace

from .agent import DEFAULT_SYSTEM, Agent, repair_history
from .coding_tools import Workspace, make_coding_tools
from .context import ContextManager, estimate_tokens
from .demos import RecordingModel, describe_demos, load_replay, make_demo_model
from .chat import text_of
from .evals import Transcript, pass_at_k
from .hooks import Hooks, load_hooks
from .mcp_client import MCPClient, mcp_tools
from .memory import build_system_prompt, discover_skills, load_memory, make_remember_tool, make_skill_tool
from .models import make_model, resolve_model_name
from .permissions import MODES, PermissionPolicy, Rule, subject_of
from .planning import TodoList, make_todo_tool
from .subagents import make_task_tool
from .tools import Tool, ToolRegistry
from .toy_tools import make_toy_tools
from .ui import PRICES_PER_MILLION, ConsoleUI, estimate_cost

REPO_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_WORKSPACE = REPO_ROOT / "playground"
PLAYGROUND_TEMPLATE = REPO_ROOT / "examples" / "playground"
USER_MEMORY = Path.home() / ".mini_agent" / "AGENTS.md"

DEFAULT_RULES = [
    Rule("deny", "read_file", "*.env"),
    Rule("deny", "read_file", "*.env.*"),
    Rule("deny", "run_command", "rm -rf *"),
    Rule("deny", "run_command", "sudo *"),
    Rule("deny", "run_command", "git push*"),
    Rule("deny", "run_command", "curl *"),
    Rule("deny", "run_command", "wget *"),
    Rule("allow", "run_command", "python -m pytest*"),
    Rule("allow", "run_command", "pytest*"),
    Rule("allow", "run_command", "git status*"),
    Rule("allow", "run_command", "git diff*"),
    Rule("allow", "run_command", "git log*"),
]

HELP = """\
Commands:
  /mode [default|plan|yolo|dont_ask]  show or change the permission mode (step 4)
  /plan                      toggle plan mode: read-only investigation, then a plan
  /todos                     show the agent's todo list (step 7)
  /context                   messages, estimated tokens and usage so far
  /tools                     list the tools the model can call
  /system                    print the system prompt
  /history                   print the raw message list as JSON
  /clear                     start a new conversation (same tools and settings)
  /help                      this text
  /quit                      leave (or Ctrl+D; on Windows Ctrl+Z then Enter)
Anything else is sent to the agent."""


def ready(probe) -> bool:
    """True if calling `probe` does not hit a step that is still a stub."""
    try:
        probe()
        return True
    except NotImplementedError:
        return False


def ask_first(tool: Tool, ui: ConsoleUI) -> Tool:
    """Safety net used until step 4 exists: ask before every call of a tool that can
    change things."""
    def guarded(**tool_input):
        answer = ui.approve(tool, tool_input, "permissions (step 4) are not implemented yet, "
                                              "so the CLI asks before every change")
        if answer:
            return tool.function(**tool_input)
        raise PermissionError("the user did not approve this call")
    return Tool(tool.name, tool.description, tool.input_schema, guarded, tool.read_only)


class BudgetExceeded(Exception):
    """The user chose to stop when the estimated spend went over the budget."""


class BudgetGuard:
    """Wraps a paid model and asks before the estimated spend goes over a budget."""

    def __init__(self, model, budget: float, ui: ConsoleUI):
        self.model, self.budget, self.ui = model, budget, ui
        self.usage: dict[str, int] = {}

    def complete(self, **request) -> dict:
        cost = estimate_cost(getattr(self.model, "model", ""), self.usage)
        if cost is not None and cost > self.budget:
            answer = self.ui.input_fn(f"\nEstimated spend this session: about ${cost:.2f}, over your budget "
                                      f"of ${self.budget:.2f}. Keep going (the budget doubles)? [y/N] ")
            if answer.strip().lower() not in ("y", "yes"):
                raise BudgetExceeded(f"stopped at an estimated ${cost:.2f}")
            self.budget *= 2
        response = self.model.complete(**request)
        for key, value in (response.get("usage") or {}).items():
            if isinstance(value, int) and not isinstance(value, bool):
                self.usage[key] = self.usage.get(key, 0) + value
        return response

    def __getattr__(self, name: str):
        return getattr(self.model, name)


def expand(text: str, **values: str) -> str:
    """Fill in {python}, {hooks_dir} and similar placeholders in example configs."""
    for key, value in values.items():
        text = text.replace("{" + key + "}", value)
    return text


def prepare_workspace(path: Path) -> Path:
    if path == DEFAULT_WORKSPACE and not path.exists() and PLAYGROUND_TEMPLATE.is_dir():
        shutil.copytree(PLAYGROUND_TEMPLATE, path)
    path.mkdir(parents=True, exist_ok=True)
    return path


class Session:
    """Everything the REPL needs: the agent plus the pieces we may want to poke at."""

    def __init__(self, args: argparse.Namespace, ui: ConsoleUI):
        self.args, self.ui = args, ui
        self.status: dict[int, bool] = {}
        self.pending_note = ""
        self.mcp_clients: list[MCPClient] = []
        self.scenario = None
        if args.model.startswith("demo:"):
            model = make_demo_model(args.model)
            self.scenario = model.scenario
            apply_demo_settings(args, self.scenario.settings)
            if Path(args.workspace).resolve() == DEFAULT_WORKSPACE.resolve():
                # Each demo gets a fresh copy of the playground, so its script matches the files.
                args.workspace = str(Path(tempfile.mkdtemp(prefix="mini-agent-demo-")) / "playground")
                shutil.copytree(PLAYGROUND_TEMPLATE, args.workspace)
        elif args.model.startswith("replay:"):
            model = load_replay(args.model.split(":", 1)[1])
        else:
            name, message = resolve_model_name(args.model)
            if message:
                ui.print(message + "\n")
            args.model = name
            model = make_model(name)
            if args.budget and getattr(model, "model", "") in PRICES_PER_MILLION:
                model = BudgetGuard(model, args.budget, ui)
        if args.record:
            model = RecordingModel(model, args.record)
        workspace = Workspace(prepare_workspace(Path(args.workspace).expanduser()))
        self.workspace = workspace
        self.model = model

        probe_tool = Tool("probe", "", {"type": "object", "properties": {}}, lambda: "", read_only=True)
        scratch = Path(tempfile.gettempdir())
        self.status[1] = ready(lambda: text_of("probe"))
        self.status[2] = ready(probe_tool.schema)
        self.status[3] = ready(lambda: Workspace(scratch).resolve("."))
        self.status[4] = ready(lambda: PermissionPolicy().check(probe_tool, {}))
        self.status[5] = ready(lambda: estimate_tokens([]))
        self.status[6] = ready(lambda: load_memory(scratch / "no-such-folder"))
        self.status[7] = ready(lambda: TodoList().render())
        self.status[9] = ready(lambda: Hooks().matching("stop"))
        self.status[10] = ready(lambda: pass_at_k(1, 1, 1))
        fake_server = MCPClient.__new__(MCPClient)
        fake_server.process = SimpleNamespace(stdin=io.StringIO(),
                                              stdout=io.StringIO('{"jsonrpc": "2.0", "id": 1, "result": {}}\n'))
        fake_server._next_id = 1
        self.status[11] = ready(lambda: fake_server.request("ping"))

        # Tools: coding tools once step 3 works, toy tools before that (or with --toy).
        tools = ToolRegistry()
        if args.toy or not self.status[3]:
            for tool in make_toy_tools():
                tools.add(tool)
        else:
            for tool in make_coding_tools(workspace, command_timeout=args.command_timeout):
                tools.add(tool if self.status[4] or tool.read_only else ask_first(tool, ui))

        # Step 4: permissions.
        self.policy = None
        if self.status[4]:
            self.policy = PermissionPolicy(list(DEFAULT_RULES), mode=args.mode)
        self._approve_lock = threading.Lock()

        # Step 6: memory, skills and the system prompt.
        skills = discover_skills(workspace.root / ".mini_agent" / "skills") if self.status[6] else []
        if self.status[6]:
            tools.add(make_remember_tool(workspace.root))
            if skills:
                tools.add(make_skill_tool(skills))
            system = build_system_prompt(workspace.root, user_memory=USER_MEMORY, skills=skills)
        else:
            system = DEFAULT_SYSTEM
        self.skills = skills

        # Step 7: a todo list that survives between sessions.
        self.todos = None
        if self.status[7]:
            todo_path = workspace.root / ".mini_agent" / "todos.json"
            self.todos = TodoList.load(todo_path)
            tools.add(make_todo_tool(self.todos, todo_path))
            if self.todos.items and not self.todos.all_done():
                system += ("\n\n<saved_todo_list>\nAn earlier session left this todo list. Continue "
                           f"it if the user asks you to.\n{self.todos.render()}\n</saved_todo_list>")

        # Step 11: tools from MCP servers.
        for command in args.mcp:
            if isinstance(command, list):  # from a demo: an argv list with placeholders
                argv = [sys.executable if part == "{python}" else
                        str(REPO_ROOT / part) if part.endswith(".py") else part for part in command]
            else:
                argv = shlex.split(command, posix=(os.name != "nt"))
            client = MCPClient(argv)
            try:
                client.initialize()
                server = re.sub(r"\W+", "_", client.server_info.get("name", "server")).strip("_") or "server"
                for tool in mcp_tools(client, prefix=f"mcp__{server}__", trusted=args.trust_mcp):
                    tools.add(tool if self.status[4] or tool.read_only else ask_first(tool, ui))
                self.mcp_clients.append(client)
            except NotImplementedError:
                client.close()

        # Step 9: hooks from a JSON file.
        hooks = None
        if args.hooks and self.status[9]:
            hooks_file = Path(args.hooks)
            if not hooks_file.is_absolute() and not hooks_file.exists():
                hooks_file = REPO_ROOT / hooks_file
            config = json.loads(expand(hooks_file.read_text(encoding="utf-8"),
                                       python=sys.executable.replace("\\", "/"),
                                       hooks_dir=str(hooks_file.resolve().parent).replace("\\", "/")))
            hooks = load_hooks(config, cwd=workspace.root)

        # Step 5: compaction.
        def current_plan() -> str:
            if self.todos is not None and self.todos.items and not self.todos.all_done():
                return "The current todo list (kept word for word):\n" + self.todos.render()
            return ""

        context = ContextManager(max_tokens=args.compact_at, reinject=current_plan) if self.status[5] else None
        self.context = context

        self.agent = Agent(self.model, tools, system, permissions=self.policy,
                           approver=self.approve, context=context, hooks=hooks,
                           max_turns=args.max_turns, on_event=ui)

        # Step 8: sub-agents that explore with an explicit list of read-only tools (not every
        # read-only tool: todo_write would let them rewrite the parent's plan). Added before
        # the first request, so the tool list stays fixed for the whole session.
        explorer_tools = [n for n in ("read_file", "list_files", "search", "use_skill") if n in tools]
        try:
            if explorer_tools:
                tools.add(make_task_tool(self.model, tools.subset(explorer_tools), permissions=self.policy,
                                         approver=self.approve, hooks=hooks, usage=self.agent.usage,
                                         on_event=ui))
            self.status[8] = True
        except NotImplementedError:
            self.status[8] = False

        # Step 10: a transcript of everything that happens.
        if args.transcript:
            try:
                self.agent.listeners.append(Transcript(args.transcript))
            except NotImplementedError:
                pass

        self.last_text = ""
        self.agent.listeners.append(self._remember_text)

    def _remember_text(self, event: dict) -> None:
        if event["type"] == "assistant_text" and not event.get("agent"):
            self.last_text = event["text"]

    def approve(self, tool: Tool, tool_input: dict, reason: str) -> bool:
        with self._approve_lock:  # parallel tool calls must not ask at the same time
            answer = self.ui.approve(tool, tool_input, reason)
        if answer == "always" and self.policy is not None:
            # Shell commands are approved one exact command at a time; other tools as a whole.
            pattern = subject_of(tool.name, tool_input) if tool.name == "run_command" else "*"
            self.policy.rules.append(Rule("allow", tool.name, pattern))
        return bool(answer)

    def set_mode(self, mode: str) -> None:
        if self.policy is None:
            self.ui.print("Permission modes need step 4 (PermissionPolicy.check).")
            return
        self.policy.mode = mode
        notes = {
            "plan": "Plan mode is now ON. Only read-only tools will run. Investigate, then "
                    "reply with a step-by-step plan and wait for the user's approval.",
            "default": "Plan mode is now OFF (default mode). You may make changes; the user "
                       "will be asked to approve anything that can change files.",
            "yolo": "YOLO mode: tool calls now run without asking (deny rules still apply).",
            "dont_ask": "Nobody is watching: anything that would need approval will be refused.",
        }
        # Append-only: announce the change in the next user message instead of editing
        # the system prompt or the tool list (either would break caching and thinking).
        self.pending_note = f"[Note from the harness: {notes[mode]}]"
        self.ui.print(f"Mode is now {mode}.")

    def handle_command(self, line: str) -> bool:
        """Run a /command. Returns False when it is time to quit."""
        command, _, rest = line.partition(" ")
        rest = rest.strip()
        agent = self.agent
        if command in ("/quit", "/exit"):
            return False
        if command == "/help":
            self.ui.print(HELP)
        elif command == "/mode":
            if not rest:
                self.ui.print(f"Mode: {self.policy.mode if self.policy else 'none (step 4 not done)'}")
            elif rest in MODES:
                self.set_mode(rest)
            else:
                self.ui.print(f"Unknown mode. Choose one of: {', '.join(MODES)}")
        elif command == "/plan":
            if self.policy is not None:
                self.set_mode("default" if self.policy.mode == "plan" else "plan")
            else:
                self.set_mode("plan")
        elif command == "/todos":
            self.ui.print(self.todos.render() if self.todos is not None else "Planning needs step 7.")
        elif command == "/context":
            tokens = estimate_tokens(agent.messages, agent.system) if self.status[5] else None
            self.ui.print(f"messages: {len(agent.messages)}")
            if tokens is not None:
                self.ui.print(f"estimated tokens in the next request: about {tokens:,}")
            self.ui.print(f"usage so far (sub-agents included): {json.dumps(agent.usage)}")
            if getattr(self, "context", None) is not None and self.context.usage:
                self.ui.print(f"usage for compaction summaries: {json.dumps(self.context.usage)}")
            cost = estimate_cost(getattr(self.model, "model", ""), agent.usage)
            if cost is not None:
                self.ui.print(f"rough cost so far: ${cost:.4f} (check current pricing)")
        elif command == "/tools":
            for tool in agent.tools:
                self.ui.print(f"- {tool.name}{' (read-only)' if tool.read_only else ''}")
        elif command == "/system":
            self.ui.print(agent.system)
        elif command == "/history":
            self.ui.print(json.dumps(agent.messages, indent=2, default=str))
        elif command == "/clear":
            agent.messages = []
            if self.status[6]:
                # A new conversation is the safe moment to rebuild the system prompt (new notes
                # and memory edits take effect now) without breaking caching mid-conversation.
                agent.system = build_system_prompt(self.workspace.root, user_memory=USER_MEMORY,
                                                   skills=self.skills)
            self.ui.print("(new conversation)")
        else:
            self.ui.print(f"Unknown command {command}. Type /help.")
        return True

    def send(self, line: str) -> None:
        text = f"{self.pending_note}\n\n{line}" if self.pending_note else line
        self.pending_note = ""
        self.last_text = ""
        try:
            answer = self.agent.run(text)
            if answer.strip() and answer.strip() != self.last_text.strip():
                self.ui.print(answer)
        except NotImplementedError as exc:
            self.ui.print(f"\nNot implemented yet: {exc}\nWork through the lesson for that step in docs/steps/.")
        except KeyboardInterrupt:
            self.ui.print("\n[interrupted]")
        except BudgetExceeded as exc:
            self.ui.print(f"\n[{exc}. Raise the limit with --budget, or choose a cheaper model.]")
        except Exception as exc:  # show API and network errors without crashing the REPL
            self.ui.print(f"\nError: {type(exc).__name__}: {exc}")
            if "auth" in f"{type(exc).__name__} {exc}".lower() or "api_key" in str(exc).lower():
                self.ui.print("No usable API credentials. Set ANTHROPIC_API_KEY, or try "
                              "--model human (you play the model) or --model openai (a local model).")
        finally:
            repair_history(self.agent.messages)

    def close(self) -> None:
        for client in self.mcp_clients:
            client.close()
        for listener in self.agent.listeners:
            if isinstance(listener, Transcript):
                listener.close()


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(prog="python -m mini_agent", description="Run your coding agent.")
    parser.add_argument("--model", default="auto",
                        help="auto (default: anthropic if you have an API key, otherwise human), "
                             "anthropic (needs an API key), openai (any OpenAI-compatible "
                             "server, e.g. Ollama), human (you play the model), demo:NAME (a scripted "
                             "demo; use --model demo to list them), or replay:FILE (a recorded session)")
    parser.add_argument("--workspace", default=str(DEFAULT_WORKSPACE),
                        help="the folder the agent may work in (default: playground/)")
    parser.add_argument("--mode", default="default", choices=MODES, help="permission mode (step 4)")
    parser.add_argument("--toy", action="store_true", help="use the toy tools (calculator, clock, dice)")
    parser.add_argument("--max-turns", type=int, default=30, help="model calls per message (default 30)")
    parser.add_argument("--compact-at", type=int, default=150_000,
                        help="estimated tokens that trigger compaction (step 5; default 150000)")
    parser.add_argument("--command-timeout", type=float, default=60, help="seconds per shell command")
    parser.add_argument("--hooks", help="a JSON file of hooks (step 9), e.g. examples/hooks/hooks.json")
    parser.add_argument("--mcp", action="append", default=[],
                        help='an MCP server command (step 11), e.g. "python examples/mcp_notes_server.py"')
    parser.add_argument("--trust-mcp", action="store_true",
                        help="believe MCP servers when they say a tool is read-only (off by default: "
                             "tool annotations are untrusted)")
    parser.add_argument("--transcript", help="write a JSON Lines transcript to this file (step 10)")
    parser.add_argument("--record", help="save every model response to this JSON file, to replay later "
                                         "with --model replay:FILE")
    parser.add_argument("--budget", type=float, default=2.0,
                        help="with a paid model, ask before the estimated spend passes this many US dollars "
                             "(default 2; 0 means no limit)")
    return parser.parse_args(argv)


DEMO_DEFAULTS = {"toy": False, "max_turns": 30, "compact_at": 150_000, "hooks": None, "mcp": []}


def apply_demo_settings(args: argparse.Namespace, settings: dict) -> None:
    """Use a demo's settings unless the user chose something else on the command line."""
    for key, value in settings.items():
        if getattr(args, key) == DEMO_DEFAULTS[key]:
            setattr(args, key, value)


def main(argv: list[str] | None = None) -> None:
    args = parse_args(argv)
    if args.model in ("demo", "demo:"):
        print(describe_demos())
        return
    ui = ConsoleUI()
    try:
        session = Session(args, ui)
    except RuntimeError as exc:  # for example: the anthropic package is not installed
        ui.print(f"Could not start: {exc}")
        return
    done = [str(step) for step, ok in sorted(session.status.items()) if ok]
    todo = [str(step) for step, ok in sorted(session.status.items()) if not ok]
    ui.print(ui.paint("mini_agent", "bold") + f"  model: {args.model}"
             + (f" ({session.model.model})" if hasattr(session.model, "model") else ""))
    ui.print(f"workspace: {session.workspace.root}")
    ui.print(f"steps working: {' '.join(done) or 'none yet'}"
             + (f"   not yet: {' '.join(todo)}" if todo else ""))
    ui.print(f"tools: {', '.join(session.agent.tools.names())}")
    prices = PRICES_PER_MILLION.get(getattr(session.model, "model", ""))
    if prices and args.budget:
        ui.print(f"cost: about ${prices[0]:g} per million input tokens and ${prices[1]:g} per million output "
                 f"tokens; the CLI asks before an estimated ${args.budget:g} (--budget to change)")
    ui.print("Type a request, or /help.")
    if session.scenario is not None:
        ui.print(ui.paint(f"\nDemo '{session.scenario.name}' (step {session.scenario.step}): "
                          f"{session.scenario.summary}", "yellow"))
        ui.print(ui.paint("The model is a script, not a real LLM. Everything else is your harness at work.",
                          "yellow"))
        ui.print(f"\nyou > {session.scenario.first_message}")
        session.send(session.scenario.first_message)
    try:
        while True:
            try:
                line = input("\nyou > ").strip()
            except (EOFError, KeyboardInterrupt):
                ui.print()
                break
            if not line:
                continue
            if line.startswith("/"):
                if not session.handle_command(line):
                    break
                continue
            session.send(line)
    finally:
        session.close()


if __name__ == "__main__":
    main()
