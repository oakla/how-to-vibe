"""Step 4: deciding which tool calls may run, and which need a human to say yes.

The model proposes; the harness disposes. A PermissionPolicy looks at each tool call and
returns one of three decisions:

    allow  run it without asking
    ask    ask the human first (the agent's `approver` function does the asking)
    deny   refuse, and tell the model why

The policy is only one layer. The workspace sandbox (step 3) and a scrubbed environment
(safe_env, below) still protect you when a rule is missing or wrong.
"""

from __future__ import annotations

import fnmatch
import json
import posixpath
import re
from dataclasses import dataclass
from typing import Mapping

ACTIONS = ("allow", "ask", "deny")
MODES = ("default", "plan", "yolo", "dont_ask")

# Characters and sequences that make a shell command more than one simple command.
SHELL_OPERATORS = re.compile(r"&&|\|\||[;&|`<>\n]|\$\(")

# Environment variables whose names contain any of these words are treated as secrets.
SECRET_WORDS = ("KEY", "TOKEN", "SECRET", "PASSWORD", "PASSWD", "CREDENTIAL", "AUTH")


@dataclass
class Decision:
    """The policy's answer for one tool call."""

    action: str  # "allow", "ask" or "deny"
    reason: str = ""


@dataclass
class Rule:
    """One permission rule.

    Examples:
        Rule("deny", "read_file", "*.env")             never read .env files
        Rule("allow", "run_command", "python -m pytest*")  run the tests without asking
        Rule("ask", "write_file", "src/*")              always ask before writing in src/
    `tool` and `pattern` are glob patterns ("*" matches anything). `pattern` is matched
    against the call's subject (see subject_of).
    """

    action: str
    tool: str = "*"
    pattern: str = "*"

    def matches(self, tool_name: str, subject: str) -> bool:
        """True if this rule applies to the call.

        Both parts must match: the tool name against self.tool, and the subject against
        self.pattern. Use fnmatch.fnmatchcase (case-sensitive glob matching).
        """
        # >>> step 4: glob-match the tool name and the subject
        return (fnmatch.fnmatchcase(tool_name, self.tool)
                and fnmatch.fnmatchcase(subject, self.pattern))
        # <<< step 4

    def __str__(self) -> str:
        return f"{self.action} {self.tool} {self.pattern!r}"


def subject_of(tool_name: str, tool_input: dict) -> str:
    """The text that rule patterns are matched against.

    run_command: the command. Tools with a "path": the path, normalised ("./a/../.env"
    becomes ".env", backslashes become slashes). Anything else: the input as JSON.
    """
    if "command" in tool_input:
        return str(tool_input["command"]).strip()
    if "path" in tool_input:
        return posixpath.normpath(str(tool_input["path"]).replace("\\", "/"))
    return json.dumps(tool_input, sort_keys=True)


def split_command(command: str) -> list[str]:
    """Split a command line into its simple commands at ; && || | & and newlines.

    This is only an approximation: real shells also have quoting, subshells, $(...),
    backticks, functions and aliases. That is why string rules for shell commands are a
    weak defence, and why real harnesses add sandboxes.
    """
    return [part.strip() for part in re.split(r"&&|\|\||[;|&\n]", command) if part.strip()]


def is_compound(command: str) -> bool:
    """True if the command contains any shell operator (see SHELL_OPERATORS)."""
    return bool(SHELL_OPERATORS.search(command))


class PermissionPolicy:
    """Rules plus a mode. Modes:

        default   read-only tools run freely; everything else asks
        plan      only read-only tools may run (for investigating and planning)
        yolo      everything runs without asking, except what deny rules forbid
        dont_ask  like default, but every "ask" becomes "deny": for unattended runs (evals,
                  CI) where nobody is there to answer
    """

    def __init__(self, rules: list[Rule] | None = None, mode: str = "default"):
        if mode not in MODES:
            raise ValueError(f"unknown mode {mode!r}; choose from {', '.join(MODES)}")
        for rule in rules or []:
            if rule.action not in ACTIONS:
                raise ValueError(f"unknown rule action {rule.action!r}")
        self.rules = list(rules or [])
        self.mode = mode

    def check(self, tool, tool_input: dict) -> Decision:
        """Decide whether this call of `tool` (a Tool) with `tool_input` may run.

        Work through these checks in order and return at the first one that applies:
        1. deny rules: if any deny rule matches, deny. For run_command, test the whole
           command AND each part from split_command(), so "ls; rm -rf ~" cannot slip past
           a deny rule for "rm *".
        2. plan mode: deny any tool that is not read-only.
        3. yolo mode: allow.
        4. ask rules: if any matches (against the subject), ask.
        5. allow rules: if any matches, allow. Exception: never auto-allow a run_command
           that is_compound(); ask instead ("pytest && curl evil.example" must not ride on
           an allow rule for "pytest*").
        6. defaults: allow read-only tools; ask for everything else.
        In dont_ask mode, any "ask" from checks 4-6 becomes "deny" (nobody can answer).
        Put a short explanation in Decision.reason every time: the model (on deny) and the
        human (on ask) both read it.
        """
        # >>> step 4: deny rules, then modes, then ask rules, then allow rules, then defaults
        def ask(reason: str) -> Decision:
            if self.mode == "dont_ask":
                return Decision("deny", f"{reason}, and nobody can be asked in dont_ask mode")
            return Decision("ask", reason)

        name = tool.name
        subject = subject_of(name, tool_input)
        subjects = [subject] + (split_command(subject) if name == "run_command" else [])
        for rule in self.rules:
            if rule.action == "deny" and any(rule.matches(name, s) for s in subjects):
                return Decision("deny", f"blocked by the rule '{rule}'")
        if self.mode == "plan" and not tool.read_only:
            return Decision("deny", "plan mode is on, so only read-only tools may run. "
                                    "Investigate, then present your plan to the user")
        if self.mode == "yolo":
            return Decision("allow", "yolo mode")
        for rule in self.rules:
            if rule.action == "ask" and rule.matches(name, subject):
                return ask(f"the rule '{rule}' says to ask")
        for rule in self.rules:
            if rule.action == "allow" and rule.matches(name, subject):
                if name == "run_command" and is_compound(subject):
                    return ask("allow rules only cover simple commands, and this one contains "
                               "shell operators")
                return Decision("allow", f"allowed by the rule '{rule}'")
        if tool.read_only:
            return Decision("allow", "read-only tool")
        return ask(f"{name} can change files or run programs")
        # <<< step 4


def safe_env(environ: Mapping[str, str]) -> dict[str, str]:
    """Return a copy of `environ` without the variables that look like secrets.

    Drop every variable whose name, upper-cased, contains one of SECRET_WORDS (so
    ANTHROPIC_API_KEY, GITHUB_TOKEN and DB_PASSWORD go, while PATH and HOME stay). Pass
    the result as the `env` of any subprocess the model controls. Then a prompt-injected
    `echo $ANTHROPIC_API_KEY` has nothing to print.
    """
    # >>> step 4: keep only the variables whose names contain no secret word
    return {name: value for name, value in environ.items()
            if not any(word in name.upper() for word in SECRET_WORDS)}
    # <<< step 4
