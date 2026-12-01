"""The agent: a model in a loop with tools (step 2), plus everything later steps add.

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
"""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from typing import Callable

from .chat import text_of
from .tools import Tool, ToolRegistry, truncate

DEFAULT_SYSTEM = (
    "You are mini-agent, a coding assistant that works by calling tools. Look before you "
    "act: read the relevant files first. Make small, careful changes and check your work, "
    "for example by running the tests. When you are done, reply with a short summary of "
    "what you did and anything the user should check.")

# Responses that ended early: their tool calls may be cut off, so they must never run.
INCOMPLETE_STOPS = ("max_tokens", "model_context_window_exceeded", "refusal")

MAX_STOP_HOOK_ROUNDS = 3  # step 9: how many times stop hooks may send the agent back to work
MAX_PARALLEL_TOOLS = 8    # step 8: threads used for parallel read-only tool calls

# function(tool, tool_input, reason) -> True if the human approves the call (step 4)
Approver = Callable[[Tool, dict, str], bool]


class Agent:
    """An LLM agent: a model, some tools, and a loop.

    Optional parts, switched on by later steps:
        permissions  step 4: a PermissionPolicy that says allow / ask / deny per call
        approver     step 4: function(tool, tool_input, reason) -> bool; asks the human
        context      step 5: a ContextManager that compacts long conversations
        hooks        step 9: a Hooks object (pre/post tool use, stop)
    Events (see emit) let a UI or a transcript watch what happens without the loop
    knowing anything about them.
    """

    def __init__(self, model, tools: ToolRegistry | None = None, system: str = DEFAULT_SYSTEM,
                 *, permissions=None, approver: Approver | None = None, context=None,
                 hooks=None, max_turns: int = 30, max_output_chars: int = 20_000,
                 parallel_tools: bool = True, on_event: Callable[[dict], None] | None = None):
        self.model = model
        self.tools = tools if tools is not None else ToolRegistry()
        self.system = system
        self.permissions = permissions
        self.approver = approver
        self.context = context
        self.hooks = hooks
        self.max_turns = max_turns
        self.max_output_chars = max_output_chars
        self.parallel_tools = parallel_tools
        self.messages: list[dict] = []
        self.usage: dict[str, int] = {"input_tokens": 0, "output_tokens": 0, "model_calls": 0}
        self.listeners: list[Callable[[dict], None]] = [on_event] if on_event else []

    # ---------------------------------------------------------------- provided helpers

    def emit(self, type: str, **data) -> None:
        """Send an event, such as {"type": "tool_call", ...}, to every listener."""
        event = {"type": type, **data}
        for listener in list(self.listeners):
            listener(event)

    def _observe(self, response: dict) -> None:
        """Record token usage and emit events for one model response.

        Call this right after every model call. It emits "model_response", plus
        "assistant_text", "thinking" and "tool_call" events for the blocks inside.
        """
        usage = response.get("usage") or {}
        for key, value in usage.items():
            if isinstance(value, int) and not isinstance(value, bool):
                self.usage[key] = self.usage.get(key, 0) + value
        self.usage["model_calls"] += 1
        self.emit("model_response", stop_reason=response.get("stop_reason"), usage=usage)
        for block in response.get("content", []):
            kind = block.get("type")
            if kind == "text" and block.get("text", "").strip():
                self.emit("assistant_text", text=block["text"])
            elif kind == "thinking" and block.get("thinking", "").strip():
                self.emit("thinking", text=block["thinking"])
            elif kind == "tool_use":
                self.emit("tool_call", id=block["id"], name=block["name"],
                          input=block.get("input", {}))

    def _tool_result(self, call_id: str, content: object, is_error: bool = False) -> dict:
        """Build a tool_result block for the call with id `call_id`, and emit an event."""
        block = {"type": "tool_result", "tool_use_id": call_id, "content": str(content)}
        if is_error:
            block["is_error"] = True
        self.emit("tool_result", id=call_id, content=block["content"], is_error=is_error)
        return block

    def _final_text(self, response: dict) -> str:
        """The answer to return when the model stops calling tools."""
        text = text_of(response.get("content", []))
        stop_reason = response.get("stop_reason")
        if stop_reason == "refusal":
            text = (text + "\n" if text else "") + "[The model declined to continue with this request.]"
        elif stop_reason == "max_tokens":
            text += "\n[The reply was cut off because it reached the max_tokens limit.]"
        return text

    def _is_read_only(self, call: dict) -> bool:
        tool = self.tools.get(call.get("name", ""))
        return tool is not None and tool.read_only

    # ---------------------------------------------------------------- the loop

    def run(self, user_input: str) -> str:
        """Work on one user message until the model stops calling tools; return its answer.

        Step 2: the agent loop. Your loop must follow these rules:
        - The user's message is appended to self.messages (earlier history is kept, so a
          second run continues the same conversation).
        - Each model call sends the whole conversation:
          self.model.complete(system=self.system, messages=self.messages,
          tools=self.tools.schemas()). Pass every response to self._observe(response).
        - Each response's content goes into the history unchanged, as an assistant message.
        - stop_reason is control flow. If a response stopped early (its stop_reason is in
          INCOMPLETE_STOPS: cut off by max_tokens or the context window, or a refusal), its
          tool calls may be incomplete: never run them. Answer each one with an error result
          (self._tool_result(..., is_error=True)) in one user message, then return
          self._final_text(response) for a refusal, or go round again otherwise (the model
          can retry with smaller steps).
        - A response with no "tool_use" blocks ends the run: return
          self._final_text(response).
        - Otherwise every tool_use gets exactly one tool_result, and all the results of one
          response go back together in ONE user message, in the same order
          (self.execute_tool_calls does the running).
        - Never call the model more than self.max_turns times in one run. If you hit the
          limit, call self.emit("turn_limit", max_turns=self.max_turns) and return a short
          message saying the agent stopped before finishing.
        Later steps add to this method: step 5 compacts the history before each model call,
        and step 9 lets stop hooks send the agent back to work.
        """
        # >>> step 2: the agent loop
        self.messages.append({"role": "user", "content": user_input})
        # >>> step 9 (insert): count how often stop hooks have sent the agent back to work
        stop_hook_rounds = 0
        # <<< step 9
        for _ in range(self.max_turns):
            # >>> step 5 (insert): compact the history first if it has grown too long
            if self.context is not None:
                self.messages = self.context.maybe_compact(self.messages, self.model,
                                                           system=self.system, emit=self.emit)
            # <<< step 5
            response = self.model.complete(system=self.system, messages=self.messages,
                                           tools=self.tools.schemas())
            self._observe(response)
            self.messages.append({"role": "assistant", "content": response["content"]})
            calls = [block for block in response["content"] if block.get("type") == "tool_use"]
            stop_reason = response.get("stop_reason")
            if calls and stop_reason in INCOMPLETE_STOPS:
                # A cut-off write_file could write half a file: refuse to run anything.
                self.messages.append({"role": "user", "content": [
                    self._tool_result(call["id"], f"Error: not run, because the response stopped early "
                                                  f"(stop_reason: {stop_reason}) and this call may be "
                                                  "incomplete. Try again in smaller steps.", is_error=True)
                    for call in calls]})
                if stop_reason == "refusal":
                    return self._final_text(response)
                continue
            if not calls:
                final = self._final_text(response)
                # >>> step 9 (insert): stop hooks may send the agent back to work, a few times at most
                if self.hooks is not None and stop_hook_rounds < MAX_STOP_HOOK_ROUNDS:
                    reason = self.hooks.run_stop(final)
                    if reason:
                        stop_hook_rounds += 1
                        self.emit("hook_continue", reason=reason)
                        self.messages.append({"role": "user", "content": f"[stop hook] {reason}"})
                        continue
                # <<< step 9
                return final
            results = self.execute_tool_calls(calls)
            self.messages.append({"role": "user", "content": results})
        self.emit("turn_limit", max_turns=self.max_turns)
        return (f"[Stopped after {self.max_turns} turns without finishing. "
                "Ask me to continue if you want me to keep going.]")
        # <<< step 2

    def execute_tool_calls(self, calls: list[dict]) -> list[dict]:
        """Run all the tool calls from one model response; return their tool_result blocks
        in the same order as the calls.

        Step 2: run them one after another with self.execute_tool_call.
        Step 8: if self.parallel_tools is true, there is more than one call, and every call
        is to a read-only tool (self._is_read_only), run them in parallel threads with a
        ThreadPoolExecutor (at most MAX_PARALLEL_TOOLS workers). Keep the original order.
        """
        # >>> step 2: run the calls one by one, in order
        # >>> step 8 (insert): run read-only calls in parallel, keeping their order
        if (self.parallel_tools and len(calls) > 1
                and all(self._is_read_only(call) for call in calls)):
            with ThreadPoolExecutor(max_workers=min(MAX_PARALLEL_TOOLS, len(calls))) as pool:
                return list(pool.map(self.execute_tool_call, calls))
        # <<< step 8
        return [self.execute_tool_call(call) for call in calls]
        # <<< step 2

    def execute_tool_call(self, call: dict) -> dict:
        """Run one tool_use block and return the tool_result block for it. Never raise.

        Step 2:
        - Look up the tool with self.tools.get(call["name"]). If there is no such tool,
          return an error result whose message names the available tools.
        - Otherwise call tool.function(**call["input"]). If that raises any exception,
          return an error result containing the exception's type and message, so the
          model can see what went wrong and try again.
        - Build every result with self._tool_result(call["id"], text, is_error=...).
        Step 3: truncate the output to self.max_output_chars before returning it.
        Step 4: consult self.permissions (and self.approver) before running the tool.
        Step 9: run pre_tool_use hooks first (before permissions, so nobody is asked to
        approve a call that a hook would block), and post_tool_use hooks after the tool.
        """
        # >>> step 2: find the tool, run it, and always return a tool_result
        call_id = call["id"]
        name = call.get("name", "")
        tool_input = call.get("input") or {}
        tool = self.tools.get(name)
        if tool is None:
            available = ", ".join(self.tools.names()) or "(none)"
            return self._tool_result(call_id, f"Error: there is no tool named {name!r}. "
                                              f"Available tools: {available}", is_error=True)
        # >>> step 9 (insert): pre_tool_use hooks run first, so nobody approves a call a hook would block
        if self.hooks is not None:
            verdict = self.hooks.run_pre_tool_use(name, tool_input)
            if verdict.block:
                return self._tool_result(call_id, f"Error: blocked by a hook: {verdict.message}",
                                         is_error=True)
        # <<< step 9
        # >>> step 4 (insert): ask the permission policy (and maybe the human) before running anything
        if self.permissions is not None:
            decision = self.permissions.check(tool, tool_input)
            if decision.action == "deny":
                return self._tool_result(call_id, f"Error: permission denied: {decision.reason}. "
                                                  "Do not retry this exact call.", is_error=True)
            if decision.action == "ask":
                approved = self.approver is not None and self.approver(tool, tool_input, decision.reason)
                if not approved:
                    return self._tool_result(call_id, "Error: the user did not approve this call. "
                                                      "Try another approach or ask the user.",
                                             is_error=True)
        # <<< step 4
        try:
            output = str(tool.function(**tool_input))
            is_error = False
        except Exception as exc:  # the model reads the error and can correct its next call
            output = f"Error: {type(exc).__name__}: {exc}"
            is_error = True
        # >>> step 9 (insert): post_tool_use hooks can add feedback for the model
        if self.hooks is not None:
            feedback = self.hooks.run_post_tool_use(name, tool_input, output)
            if feedback:
                output = f"{output}\n\n[hook feedback]\n{feedback}"
        # <<< step 9
        # >>> step 3 (insert): never let one huge output flood the context window
        output = truncate(output, self.max_output_chars)
        # <<< step 3
        return self._tool_result(call_id, output, is_error=is_error)
        # <<< step 2


def repair_history(messages: list[dict]) -> list[dict]:
    """Make an interrupted conversation valid again (provided; used by the CLI).

    If the run was interrupted (Ctrl+C) after the model asked for tools but before the
    results were added, the history ends with unanswered tool_use blocks, and the API
    would reject the next request. Answer each one with an error result.
    """
    if messages and messages[-1]["role"] == "assistant" and isinstance(messages[-1]["content"], list):
        pending = [b for b in messages[-1]["content"] if b.get("type") == "tool_use"]
        if pending:
            messages.append({"role": "user", "content": [
                {"type": "tool_result", "tool_use_id": b["id"],
                 "content": "Error: the user interrupted the agent. This tool may or may not have run; "
                            "check before trying it again.", "is_error": True}
                for b in pending]})
    return messages
