"""Models: the one part of an agent you do not write.

A model takes a conversation and returns the next assistant message. Everything in
mini_agent talks to models through one tiny interface, `complete`, so you can swap a
real LLM for a scripted fake (in tests), for a local model, or for yourself ("be the
model").

Messages and content blocks are plain dicts in the Anthropic Messages API format:

    {"role": "user", "content": "What's in app.py?"}
    {"role": "assistant", "content": [
        {"type": "text", "text": "Let me look."},
        {"type": "tool_use", "id": "toolu_01", "name": "read_file", "input": {"path": "app.py"}},
    ]}
    {"role": "user", "content": [
        {"type": "tool_result", "tool_use_id": "toolu_01", "content": "print('hi')"},
    ]}

`complete` returns a response dict:

    {"content": [...blocks...], "stop_reason": "end_turn" | "tool_use" | ..., "usage": {...}}

You do not need to change anything in this file. Do read it once: it is the whole
surface your harness depends on.
"""

from __future__ import annotations

import copy
import hashlib
import itertools
import json
import os
import re
import shlex
import threading
import urllib.request
from typing import Any, Callable, Protocol


class Model(Protocol):
    """Anything with a `complete` method like this one is a model."""

    def complete(self, *, system: str, messages: list[dict], tools: list[dict]) -> dict:
        """Return the next assistant message for this conversation."""
        ...


# --------------------------------------------------------------------------------------
# Building responses by hand (used by tests, scripted demos and HumanModel)
# --------------------------------------------------------------------------------------

_ids = itertools.count(1)
_ids_lock = threading.Lock()


def new_tool_id() -> str:
    """A fresh, unique id for a tool_use block."""
    with _ids_lock:
        return f"toolu_{next(_ids):04d}"


def reply(text: str, *, stop_reason: str = "end_turn") -> dict:
    """A response that contains only text: the model is answering, not using tools."""
    return {"content": [{"type": "text", "text": text}], "stop_reason": stop_reason}


def tool_call(name: str, input: dict | None = None, *, id: str | None = None,
              text: str | None = None) -> dict:
    """A response in which the model asks the harness to run one tool."""
    return tool_calls((name, input or {}), text=text, ids=[id])


def tool_calls(*calls: tuple[str, dict], text: str | None = None,
               ids: list[str | None] | None = None) -> dict:
    """A response in which the model asks for several tools at once (parallel tool use).

    Example: tool_calls(("read_file", {"path": "a.py"}), ("read_file", {"path": "b.py"}))
    """
    content: list[dict] = []
    if text:
        content.append({"type": "text", "text": text})
    for i, (name, tool_input) in enumerate(calls):
        tool_id = ids[i] if ids and i < len(ids) and ids[i] else new_tool_id()
        content.append({"type": "tool_use", "id": tool_id, "name": name,
                        "input": dict(tool_input or {})})
    return {"content": content, "stop_reason": "tool_use"}


def _finish(response: dict | str, system: str, messages: list[dict], tools: list[dict]) -> dict:
    """Fill in the fields a real API response would have."""
    if isinstance(response, str):
        response = reply(response)
    result = dict(response)
    content = list(result.get("content") or [])
    if not content:
        # Real APIs never hand back an assistant message with no content, and sending
        # one back later is an error, so adapters always return at least one block.
        content = [{"type": "text", "text": "(no content)"}]
    result["content"] = content
    if "stop_reason" not in result:
        uses_tools = any(block.get("type") == "tool_use" for block in content)
        result["stop_reason"] = "tool_use" if uses_tools else "end_turn"
    if "usage" not in result:
        # A rough stand-in for real token counts (about 4 characters per token).
        request_chars = len(system) + len(json.dumps(messages, default=str)) + len(json.dumps(tools))
        result["usage"] = {"input_tokens": request_chars // 4,
                           "output_tokens": len(json.dumps(content)) // 4}
    return result


# --------------------------------------------------------------------------------------
# The rules the real API enforces (fake models check them too)
# --------------------------------------------------------------------------------------

class InvalidRequest(ValueError):
    """The request breaks a rule that the real Messages API enforces with a 400 error."""


def check_request(messages: list[dict]) -> None:
    """Raise InvalidRequest if the real API would reject these messages.

    The fake models call this on every request, so a harness bug shows up offline with
    an error worded much like the real one, instead of only when you pay for a run.
    Checked: the first and last messages are user messages; roles are user or assistant;
    no content is empty; every tool_use is answered, in the very next (user) message, by
    a tool_result with the same id; every tool_result answers a tool_use from the message
    just before it; tool_result blocks come before any text in their message; tool_use
    ids are unique.
    """
    if not messages:
        raise InvalidRequest("messages: at least one message is required")
    if messages[0].get("role") != "user":
        raise InvalidRequest("messages.0.role: the first message must use the 'user' role")
    if messages[-1].get("role") != "user":
        raise InvalidRequest(f"messages.{len(messages) - 1}.role: the last message must use the 'user' "
                             "role (current models do not accept a final assistant message)")
    seen_ids: set[str] = set()
    for index, message in enumerate(messages):
        role, content = message.get("role"), message.get("content")
        if role not in ("user", "assistant"):
            raise InvalidRequest(f"messages.{index}.role: must be 'user' or 'assistant', not {role!r}")
        if content is None or content == "" or content == []:
            raise InvalidRequest(f"messages.{index}.content: must not be empty")
        blocks = content if isinstance(content, list) else []
        uses = [block.get("id") for block in blocks if block.get("type") == "tool_use"]
        results = [block.get("tool_use_id") for block in blocks if block.get("type") == "tool_result"]
        if results:
            if role != "user":
                raise InvalidRequest(f"messages.{index}: tool_result blocks belong in a user message")
            previous = messages[index - 1] if index > 0 else {"content": []}
            asked = {block.get("id") for block in (previous.get("content") or [])
                     if isinstance(block, dict) and block.get("type") == "tool_use"}
            for result_id in results:
                if result_id not in asked:
                    raise InvalidRequest(
                        f"messages.{index}.content: unexpected tool_use_id found in tool_result blocks: "
                        f"{result_id}. Each tool_result block must have a corresponding tool_use block "
                        "in the previous message.")
            kinds = [block.get("type") for block in blocks]
            if "text" in kinds and kinds.index("text") < max(i for i, k in enumerate(kinds) if k == "tool_result"):
                raise InvalidRequest(f"messages.{index}.content: tool_result blocks must come before any text")
        if uses:
            if role != "assistant":
                raise InvalidRequest(f"messages.{index}: tool_use blocks belong in an assistant message")
            for use_id in uses:
                if use_id in seen_ids:
                    raise InvalidRequest(f"messages.{index}.content: tool_use ids must be unique: {use_id}")
                seen_ids.add(use_id)
            following = messages[index + 1] if index + 1 < len(messages) else None
            answered = set()
            if following is not None and following.get("role") == "user" and isinstance(following.get("content"), list):
                answered = {block.get("tool_use_id") for block in following["content"]
                            if block.get("type") == "tool_result"}
            missing = [use_id for use_id in uses if use_id not in answered]
            if missing:
                raise InvalidRequest(
                    f"messages.{index + 1}: tool_use ids were found without tool_result blocks immediately "
                    f"after: {', '.join(missing)}. Each tool_use block must have a corresponding "
                    "tool_result block in the next message.")


def _prefix_signature(system: str, tools: list[dict], messages: list[dict]) -> str:
    data = json.dumps([system, tools, messages], sort_keys=True, default=str)
    return "fake:" + hashlib.sha256(data.encode("utf-8")).hexdigest()[:16]


def check_thinking(system: str, tools: list[dict], messages: list[dict]) -> None:
    """Imitate the API's check on replayed thinking blocks (see sign_thinking below).

    A real thinking block's signature is bound to everything before it: the system prompt,
    the tool list and all earlier messages. If any of that changed, some API accounts get
    a 400. The fakes sign their own blocks ("fake:..." signatures) and check them here.
    """
    for index, message in enumerate(messages):
        if message.get("role") != "assistant" or not isinstance(message.get("content"), list):
            continue
        for position, block in enumerate(message["content"]):
            signature = str(block.get("signature", ""))
            if block.get("type") == "thinking" and signature.startswith("fake:"):
                if signature != _prefix_signature(system, tools, messages[:index]):
                    raise InvalidRequest(
                        f"messages.{index}.content.{position}: Invalid `signature` in `thinking` block. "
                        "The block is bound to a different conversation: something before it (the "
                        "system prompt, the tools or an earlier message) changed. Keep the history "
                        "append-only, or remove the thinking blocks from turns you rewrite.")


def _sign(response: dict, system: str, tools: list[dict], messages: list[dict]) -> dict:
    """Put a signed (empty) thinking block first in a response, as real models do."""
    block = {"type": "thinking", "thinking": "", "signature": _prefix_signature(system, tools, messages)}
    return {**response, "content": [block] + list(response["content"])}


# --------------------------------------------------------------------------------------
# Fake models for tests and offline practice
# --------------------------------------------------------------------------------------

class ScriptExhausted(AssertionError):
    """A ScriptedModel was asked for more responses than it was given."""


class ScriptedModel:
    """A fake model that replays a fixed list of responses, in order.

    Each item is a response dict (see `reply`, `tool_call`, `tool_calls`), a plain string
    (shorthand for `reply(text)`), or a function called as
    `fn(system=..., messages=..., tools=...)` that returns one of those.

    Every call is recorded in `self.calls` as deep copies, so tests can check exactly
    what the harness sent to the model. Each request is first checked with
    check_request, like the real API would (pass check=False to switch that off). With
    sign_thinking=True every response starts with a signed thinking block, and a later
    request that changed the history before such a block is rejected, as on the real API.
    """

    def __init__(self, responses: list[Any] | None = None, *, check: bool = True,
                 sign_thinking: bool = False):
        self.responses = list(responses or [])
        self.calls: list[dict] = []
        self.check = check
        self.sign_thinking = sign_thinking
        self._lock = threading.Lock()

    def complete(self, *, system: str, messages: list[dict], tools: list[dict]) -> dict:
        if self.check:
            check_request(messages)
            check_thinking(system, tools, messages)
        with self._lock:
            self.calls.append({"system": system, "messages": copy.deepcopy(messages),
                               "tools": copy.deepcopy(tools)})
            if not self.responses:
                raise ScriptExhausted(
                    f"ScriptedModel has no response left for call number {len(self.calls)}. "
                    "The harness called the model more times than the test expected "
                    "(is your loop stopping when there are no tool calls?).")
            item = self.responses.pop(0)
        if callable(item):
            item = item(system=system, messages=messages, tools=tools)
        response = _finish(item, system, messages, tools)
        return _sign(response, system, tools, messages) if self.sign_thinking else response

    @property
    def last_messages(self) -> list[dict]:
        """The messages sent on the most recent call."""
        return self.calls[-1]["messages"]


class FunctionModel:
    """A fake model that calls `fn(system=..., messages=..., tools=...)` for every response.

    Handy when the right answer depends on the input, or when several agents share one
    model at the same time (sub-agents running in parallel). Calls are recorded like
    ScriptedModel's.
    """

    def __init__(self, fn: Callable[..., dict | str], *, check: bool = True,
                 sign_thinking: bool = False):
        self.fn = fn
        self.calls: list[dict] = []
        self.check = check
        self.sign_thinking = sign_thinking
        self._lock = threading.Lock()

    def complete(self, *, system: str, messages: list[dict], tools: list[dict]) -> dict:
        if self.check:
            check_request(messages)
            check_thinking(system, tools, messages)
        with self._lock:
            self.calls.append({"system": system, "messages": copy.deepcopy(messages),
                               "tools": copy.deepcopy(tools)})
        response = _finish(self.fn(system=system, messages=messages, tools=tools),
                           system, messages, tools)
        return _sign(response, system, tools, messages) if self.sign_thinking else response


# --------------------------------------------------------------------------------------
# Be the model
# --------------------------------------------------------------------------------------

HUMAN_HELP = """\
You are the model. Reply in one of these ways:
  any text                          a final answer (the agent's turn ends)
  /tool NAME                        call a tool; you are asked for each input field
  /tool NAME path=a.py start_line=5 call a tool, giving the inputs as key=value pairs
  /tool NAME {"path": "a.py"}       call a tool, giving the inputs as JSON
  Some thought. /tool NAME ...      say something first, then call the tool
When asked for a field, type a single line, or type three double quotes (\"\"\")
to start several lines and the same three quotes on their own line to finish.
Other commands: /tools /system /history /full (show everything every turn) /help
"""


def _banner(title: str) -> str:
    return f"\n===== {title} " + "=" * max(0, 60 - len(title))


def _clip(text: str, limit: int) -> str:
    return text if len(text) <= limit else text[:limit] + f" ... [{len(text) - limit} more characters]"


def format_tools(tools: list[dict]) -> str:
    """Show tool definitions the way a model receives them (names, descriptions, inputs)."""
    if not tools:
        return "(no tools: you can only answer in text)"
    lines = []
    for tool in tools:
        props = tool.get("input_schema", {}).get("properties", {})
        required = set(tool.get("input_schema", {}).get("required", []))
        params = ", ".join(f"{name}{'' if name in required else '?'}: {spec.get('type', 'any')}"
                           for name, spec in props.items())
        lines.append(f"- {tool['name']}({params})\n    {tool.get('description', '')}")
    return "\n".join(lines)


def format_message(message: dict, limit: int = 1500) -> str:
    """Render one message for a human reader."""
    role = message["role"].upper()
    content = message["content"]
    if isinstance(content, str):
        return f"[{role}] {_clip(content, limit)}"
    parts = []
    for block in content:
        kind = block.get("type")
        if kind == "text":
            parts.append(f"[{role}] {_clip(block['text'], limit)}")
        elif kind == "tool_use":
            parts.append(f"[{role} calls tool] {block['name']} {json.dumps(block.get('input', {}))}"
                         f"  (id {block['id']})")
        elif kind == "tool_result":
            label = "TOOL ERROR" if block.get("is_error") else "TOOL RESULT"
            body = block.get("content", "")
            if not isinstance(body, str):
                body = json.dumps(body)
            parts.append(f"[{label} for {block.get('tool_use_id')}]\n{_clip(body, limit)}")
        else:
            parts.append(f"[{role} {kind} block, hidden]")
    return "\n".join(parts)


def _convert(value: str, spec: dict) -> Any:
    """Turn typed text into the JSON type a tool's schema asks for."""
    kind = spec.get("type")
    if kind == "string":
        return value
    if kind == "integer":
        return int(value)
    if kind == "number":
        return float(value)
    if kind == "boolean":
        return value.strip().lower() in ("y", "yes", "true", "1")
    try:
        return json.loads(value)
    except json.JSONDecodeError:
        if kind in ("array", "object"):
            raise ValueError(f"expected JSON for a field of type {kind}") from None
        return value


def _ask_fields(schema: dict, ask: Callable[[str], str]) -> dict:
    """Ask for each input field in turn: required ones first, optional ones can be skipped."""
    props = schema.get("properties", {})
    required = [name for name in schema.get("required", []) if name in props]
    tool_input: dict[str, Any] = {}
    for name in required + [name for name in props if name not in required]:
        spec = props[name]
        hint = f"{spec.get('type', 'any')}, " + ("required" if name in required else "optional, Enter skips")
        description = f" ({spec['description']})" if spec.get("description") else ""
        while True:
            value = ask(f"  {name} [{hint}]{description}: ")
            if value.strip() == '"""':
                lines = []
                while (line := ask("  ... ")) != '"""':
                    lines.append(line)
                value = "\n".join(lines)
            if value == "" and name not in required:
                break
            if value == "":
                continue
            try:
                tool_input[name] = _convert(value, spec)
                break
            except ValueError as exc:
                ask(f"  Could not use that ({exc}). Press Enter to try again. ")
    return tool_input


def _key_values(text: str, schema: dict | None) -> dict:
    """Parse key=value pairs (shell-style quoting allowed) into a tool input."""
    props = (schema or {}).get("properties", {})
    tool_input: dict[str, Any] = {}
    for token in shlex.split(text, posix=True):
        key, sep, value = token.partition("=")
        if not sep or not key:
            raise ValueError(f"expected key=value, got {token!r}")
        tool_input[key] = _convert(value, props.get(key, {}))
    return tool_input


def parse_human_reply(raw: str, tools: list[dict] | None = None,
                      ask: Callable[[str], str] | None = None) -> dict:
    """Turn what the human typed into a response dict (see HUMAN_HELP)."""
    text = raw.strip()
    found = re.search(r"(^|\s)/tool(\s|$)", text)
    if not found:
        return reply(text)
    before, after = text[:found.start()].strip(), text[found.end():].strip()
    name, _, rest = after.partition(" ")
    if not name:
        raise ValueError("expected: /tool NAME, then the inputs")
    rest = rest.strip()
    schema = next((t.get("input_schema") or {} for t in tools or [] if t.get("name") == name), None)
    if rest.startswith("{"):
        try:
            tool_input = json.loads(rest)
        except json.JSONDecodeError as exc:
            raise ValueError(f"the tool input must be a JSON object ({exc})") from None
        if not isinstance(tool_input, dict):
            raise ValueError('the tool input must be a JSON object, like {"path": "app.py"}')
    elif rest:
        tool_input = _key_values(rest, schema)
    elif schema and schema.get("properties") and ask is not None:
        tool_input = _ask_fields(schema, ask)
    else:
        tool_input = {}
    return tool_call(name, tool_input, text=before or None)


class HumanModel:
    """You are the model. The harness shows you exactly what a model would see.

    Use it with `python -m mini_agent --model human`. The point is to feel how little
    the model knows: only the system prompt, the tool descriptions and the messages,
    all of which arrive again, in full, on every turn.
    """

    def __init__(self, input_fn: Callable[[str], str] = input,
                 output_fn: Callable[[str], None] = print, limit: int = 1500, full: bool = False):
        self.input_fn = input_fn
        self.output = output_fn
        self.limit = limit
        self.full = full
        self._shown_system: str | None = None
        self._seen = 0

    def complete(self, *, system: str, messages: list[dict], tools: list[dict]) -> dict:
        out = self.output
        if system != self._shown_system:
            out(_banner("SYSTEM PROMPT (instructions from the harness)"))
            out(system or "(empty)")
            out(_banner("TOOLS YOU CAN CALL"))
            out(format_tools(tools))
            out(HUMAN_HELP)
            self._shown_system = system
            self._seen = 0
        if len(messages) < self._seen or self.full:
            self._seen = 0  # cleared, compacted, or full view: show all of it
        out(_banner("THE CONVERSATION SO FAR" if self._seen == 0 else "NEW MESSAGES"))
        for message in messages[self._seen:]:
            out(format_message(message, self.limit))
        tokens = (len(system) + len(json.dumps(messages, default=str)) + len(json.dumps(tools))) // 4
        out(f"\n(This turn the model receives everything again: the system prompt, {len(tools)} tool "
            f"definitions and all {len(messages)} messages, about {tokens:,} tokens.)")
        self._seen = len(messages) + 1  # +1: our own reply is appended next
        while True:
            raw = self.input_fn("\nyou (the model) > ").strip()
            if not raw:
                continue
            if raw == "/tools":
                out(format_tools(tools))
            elif raw == "/system":
                out(system)
            elif raw == "/history":
                out(json.dumps(messages, indent=2, default=str))
            elif raw == "/full":
                self.full = not self.full
                out(f"Full view is now {'on' if self.full else 'off'} (it applies from the next turn).")
            elif raw in ("/help", "/?"):
                out(HUMAN_HELP)
            else:
                try:
                    return _finish(parse_human_reply(raw, tools, self.input_fn), system, messages, tools)
                except ValueError as exc:
                    out(f"Could not read that: {exc}")


# --------------------------------------------------------------------------------------
# Claude, via the official SDK
# --------------------------------------------------------------------------------------

DEFAULT_ANTHROPIC_MODEL = "claude-opus-5-5"


class AnthropicModel:
    """Claude, through the official `anthropic` Python SDK (pip install -r requirements-live.txt).

    Settings (environment variables, all optional):
        ANTHROPIC_API_KEY     your API key (the SDK also accepts an `ant auth login` profile)
        MINI_AGENT_MODEL      model id; default "claude-opus-5-5". Cheaper choices include
                              "claude-sonnet-5-5" and "claude-haiku-5-5".
        MINI_AGENT_EFFORT     low | medium | high | xhigh | max; default "medium".
                              Set it to "" to leave it out (older models reject it).
        MINI_AGENT_THINKING   "summarized" (default: show readable summaries of the model's
                              reasoning), "omitted", or "off" (do not send the setting).
        MINI_AGENT_FALLBACKS  "default" (default) lets the API retry a request on a fallback
                              model if this one declines it; "off" disables that.
        MINI_AGENT_STRICT_HISTORY  "1" makes the API reject any replayed thinking block whose
                              history was edited (newer accounts get this anyway), so that
                              everyone sees the same behaviour in the history experiments.

    An API key comes from the Claude Console and is billed per token. A Claude Pro or Max
    subscription covers Claude Code and claude.ai, but not API calls from your own programs.
    """

    def __init__(self, model: str | None = None, *, max_tokens: int = 16000,
                 effort: str | None = None, thinking: str | None = None,
                 fallbacks: str | None = None, client: Any = None):
        if client is None:
            try:
                import anthropic
            except ImportError:
                raise RuntimeError("The anthropic package is not installed. "
                                   "Run: python -m pip install -r requirements-live.txt") from None
            client = anthropic.Anthropic()
        self.client = client
        self.model = model or os.environ.get("MINI_AGENT_MODEL") or DEFAULT_ANTHROPIC_MODEL
        self.max_tokens = max_tokens
        self.effort = os.environ.get("MINI_AGENT_EFFORT", "medium") if effort is None else effort
        self.thinking = (os.environ.get("MINI_AGENT_THINKING", "summarized")
                         if thinking is None else thinking)
        self.fallbacks = (os.environ.get("MINI_AGENT_FALLBACKS", "default")
                          if fallbacks is None else fallbacks)
        self.strict_history = os.environ.get("MINI_AGENT_STRICT_HISTORY", "") == "1"

    def request_params(self, *, system: str, messages: list[dict], tools: list[dict]) -> dict:
        """The keyword arguments sent to client.beta.messages.create (shown in lesson 1)."""
        params: dict[str, Any] = {
            "model": self.model,
            "max_tokens": self.max_tokens,
            "messages": messages,
            # Agent loops resend the whole conversation on every turn. Automatic prompt
            # caching reuses the unchanged prefix, which cuts cost and latency a lot.
            "cache_control": {"type": "ephemeral"},
        }
        if system:
            params["system"] = system
        if tools:
            params["tools"] = tools
        if self.effort:
            params["output_config"] = {"effort": self.effort}
        betas = []
        if self.thinking and self.thinking != "off":
            params["thinking"] = {"type": "adaptive", "display": self.thinking}
            if self.strict_history:
                params["thinking"]["block_binding"] = {"prefix_mismatch_behavior": "error"}
                betas.append("thinking-binding-controls-2026-08-01")
        if self.fallbacks and self.fallbacks != "off":
            # If the model declines a request on safety grounds, the API can re-run it on a
            # suitable fallback model within the same call (a beta feature).
            betas.append("server-side-fallback-2026-07-01")
            params["fallbacks"] = self.fallbacks
        if betas:
            params["betas"] = betas
        return params

    def complete(self, *, system: str, messages: list[dict], tools: list[dict]) -> dict:
        params = self.request_params(system=system, messages=messages, tools=tools)
        response = self.client.beta.messages.create(**params)
        # to_dict() keeps every field the API sent (thinking signatures included), using
        # the API's own names, so the blocks can be sent back later exactly as received.
        content = [block.to_dict() for block in response.content]
        usage = response.usage.to_dict() if response.usage is not None else {}
        return _finish({"content": content, "stop_reason": response.stop_reason,
                        "usage": usage, "model": response.model}, system, messages, tools)


# --------------------------------------------------------------------------------------
# Any OpenAI-compatible server (local models through Ollama, LM Studio, llama.cpp...)
# --------------------------------------------------------------------------------------

def to_openai_messages(system: str, messages: list[dict]) -> list[dict]:
    """Translate Anthropic-style messages into OpenAI Chat Completions messages."""
    out: list[dict] = [{"role": "system", "content": system}] if system else []
    for message in messages:
        content = message["content"]
        if isinstance(content, str):
            out.append({"role": message["role"], "content": content})
            continue
        if message["role"] == "assistant":
            text = "\n".join(b["text"] for b in content if b.get("type") == "text")
            calls = [{"id": b["id"], "type": "function",
                      "function": {"name": b["name"], "arguments": json.dumps(b.get("input", {}))}}
                     for b in content if b.get("type") == "tool_use"]
            entry: dict[str, Any] = {"role": "assistant", "content": text or None}
            if calls:
                entry["tool_calls"] = calls
            out.append(entry)
        else:
            texts = []
            for block in content:
                if block.get("type") == "tool_result":
                    body = block.get("content", "")
                    if not isinstance(body, str):
                        body = json.dumps(body)
                    if block.get("is_error"):
                        body = f"ERROR: {body}"
                    out.append({"role": "tool", "tool_call_id": block["tool_use_id"], "content": body})
                elif block.get("type") == "text":
                    texts.append(block["text"])
            if texts:
                out.append({"role": "user", "content": "\n".join(texts)})
    return out


def from_openai_response(data: dict) -> dict:
    """Translate an OpenAI Chat Completions response into mini_agent's response format."""
    choice = data["choices"][0]
    message = choice.get("message") or {}
    content: list[dict] = []
    if message.get("content"):
        content.append({"type": "text", "text": message["content"]})
    for call in message.get("tool_calls") or []:
        function = call.get("function") or {}
        try:
            arguments = json.loads(function.get("arguments") or "{}")
        except json.JSONDecodeError:
            arguments = {"_unparseable_arguments": function.get("arguments")}
        if not isinstance(arguments, dict):
            arguments = {"value": arguments}
        content.append({"type": "tool_use", "id": call.get("id") or new_tool_id(),
                        "name": function.get("name", ""), "input": arguments})
    finish = choice.get("finish_reason")
    if any(block["type"] == "tool_use" for block in content):
        stop_reason = "tool_use"
    else:
        stop_reason = {"length": "max_tokens", "content_filter": "refusal"}.get(finish, "end_turn")
    usage = data.get("usage") or {}
    return {"content": content, "stop_reason": stop_reason,
            "usage": {"input_tokens": usage.get("prompt_tokens", 0),
                      "output_tokens": usage.get("completion_tokens", 0)}}


class OpenAICompatibleModel:
    """Any server that speaks the OpenAI Chat Completions API: Ollama, LM Studio,
    llama.cpp's server, vLLM, and many hosted providers. Uses only the standard library.

    Settings (environment variables):
        OPENAI_BASE_URL   default "http://localhost:11434/v1" (Ollama's default address)
        OPENAI_MODEL      the model name, for example "qwen2.5-coder:7b" (required)
        OPENAI_API_KEY    only if your server needs one

    Small local models are much weaker at tool use than frontier models. Expect them to
    ignore tools, call them with wrong arguments, or loop. That is educational too.
    """

    def __init__(self, model: str | None = None, *, base_url: str | None = None,
                 api_key: str | None = None, max_tokens: int = 4096, timeout: float = 600,
                 urlopen: Callable = urllib.request.urlopen):
        self.model = model or os.environ.get("OPENAI_MODEL", "")
        if not self.model:
            raise RuntimeError("Set OPENAI_MODEL to the name of your model, for example "
                               "OPENAI_MODEL=qwen2.5-coder:7b")
        self.base_url = (base_url or os.environ.get("OPENAI_BASE_URL")
                         or "http://localhost:11434/v1").rstrip("/")
        self.api_key = api_key if api_key is not None else os.environ.get("OPENAI_API_KEY", "")
        self.max_tokens = max_tokens
        self.timeout = timeout
        self.urlopen = urlopen

    def complete(self, *, system: str, messages: list[dict], tools: list[dict]) -> dict:
        payload: dict[str, Any] = {"model": self.model, "max_tokens": self.max_tokens,
                                   "messages": to_openai_messages(system, messages)}
        if tools:
            payload["tools"] = [{"type": "function", "function": {
                "name": t["name"], "description": t.get("description", ""),
                "parameters": t.get("input_schema") or {"type": "object", "properties": {}}}}
                for t in tools]
        headers = {"Content-Type": "application/json"}
        if self.api_key:
            headers["Authorization"] = f"Bearer {self.api_key}"
        request = urllib.request.Request(f"{self.base_url}/chat/completions",
                                         data=json.dumps(payload).encode("utf-8"),
                                         headers=headers, method="POST")
        with self.urlopen(request, timeout=self.timeout) as response:
            data = json.loads(response.read().decode("utf-8"))
        return _finish(from_openai_response(data), system, messages, tools)


# --------------------------------------------------------------------------------------

def has_anthropic_credentials() -> bool:
    """True if the anthropic package is installed and some API credentials are configured
    (an environment variable, or a profile saved by the `ant` command-line tool)."""
    try:
        import anthropic  # noqa: F401
    except ImportError:
        return False
    if os.environ.get("ANTHROPIC_API_KEY") or os.environ.get("ANTHROPIC_AUTH_TOKEN"):
        return True
    config_home = os.environ.get("XDG_CONFIG_HOME") or os.path.join(os.path.expanduser("~"), ".config")
    return os.path.isdir(os.path.join(config_home, "anthropic"))


NO_KEY_MESSAGE = """\
No Anthropic API credentials found, so you will play the model yourself (--model human).
That is a fine way to learn. Other options:
  --model demo:NAME   scripted demos of your own harness at work (list them with --model demo)
  --model openai      a local model through Ollama or LM Studio (see docs/00-start-here.md)
  --model anthropic   Claude, once you have an API key (a Claude subscription is not an API key)"""


def resolve_model_name(name: str) -> tuple[str, str | None]:
    """Turn "auto" into "anthropic" or "human". Returns (name, message to show or None)."""
    if name != "auto":
        return name, None
    if has_anthropic_credentials():
        return "anthropic", None
    try:
        import anthropic  # noqa: F401
    except ImportError:
        if os.environ.get("ANTHROPIC_API_KEY") or os.environ.get("ANTHROPIC_AUTH_TOKEN"):
            return "human", (NO_KEY_MESSAGE.replace("No Anthropic API credentials found",
                                                    "You have an API key but not the anthropic package")
                             + "\nTo use Claude: python -m pip install -r requirements-live.txt")
    return "human", NO_KEY_MESSAGE


def make_model(name: str = "anthropic") -> Model:
    """Build a model from a short name: "anthropic" (alias "claude"), "openai" (aliases
    "local", "ollama") or "human"."""
    key = resolve_model_name(name.lower())[0]
    if key in ("anthropic", "claude"):
        return AnthropicModel()
    if key in ("openai", "local", "ollama"):
        return OpenAICompatibleModel()
    if key == "human":
        return HumanModel()
    raise ValueError(f"Unknown model {name!r}. Choose anthropic, openai or human.")
