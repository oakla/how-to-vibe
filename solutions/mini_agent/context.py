"""Step 5: keeping the conversation inside the context window.

Every turn resends the whole conversation, so a long agent run gets slower and more
expensive turn by turn, and eventually stops fitting. Models also get worse at using
information as the context fills up ("context rot"). Compaction replaces the older part
of the conversation with a summary written by the model, and keeps the recent part as
it was.
"""

from __future__ import annotations

import json
from typing import Callable

from .chat import text_of

SUMMARY_PROMPT = (
    "You are summarising the earlier part of a coding session so that the work can "
    "continue in a fresh context window. Write a concise summary that keeps: the user's "
    "goals and constraints; decisions made and why; files read, created or changed (with "
    "paths); commands run and their results, especially failures; the current plan and "
    "what is left to do. Do not invent anything that is not in the transcript.")

SUMMARY_HEADER = "[Summary of the earlier conversation, written when the context was compacted]"


def estimate_tokens(messages: list[dict], system: str = "") -> int:
    """Roughly how many tokens a request with this system prompt and these messages uses.

    Use the rule of thumb of about 4 characters per token: count the characters in
    `system` plus the characters in json.dumps(messages, ensure_ascii=False), and divide
    by 4 (integer division). Exact counts come from the API (response["usage"]), but an
    estimate is enough to decide when to compact.
    """
    # >>> step 5: characters divided by four
    return (len(system) + len(json.dumps(messages, ensure_ascii=False, default=str))) // 4
    # <<< step 5


def strip_thinking(messages: list[dict]) -> list[dict]:
    """Return copies of `messages` with all "thinking" and "redacted_thinking" blocks removed.

    Real models sign their thinking blocks with the conversation that produced them. Once
    you rewrite history (as compaction does), those signatures no longer match, and the
    API can reject the request. So the messages you keep after compacting must not carry
    old thinking blocks.
    - Do not modify the input list or the dicts in it: build new ones where needed.
    - Messages whose content is a plain string are kept as they are.
    - If removing blocks would leave a message with no content at all, give it one text
      block instead: {"type": "text", "text": "(thinking omitted)"}.
    """
    # >>> step 5: rebuild each message without its thinking blocks
    stripped = []
    for message in messages:
        content = message["content"]
        if isinstance(content, list):
            kept = [b for b in content if b.get("type") not in ("thinking", "redacted_thinking")]
            if len(kept) != len(content):
                message = {**message, "content": kept or [{"type": "text", "text": "(thinking omitted)"}]}
        stripped.append(message)
    return stripped
    # <<< step 5


def _clip(text: str, limit: int) -> str:
    return text if len(text) <= limit else text[:limit] + f" ... [{len(text) - limit} characters cut]"


def render_transcript(messages: list[dict], max_chars_per_block: int = 2000) -> str:
    """Turn messages into plain text for the summariser to read (provided)."""
    lines = []
    for message in messages:
        role = message["role"].upper()
        content = message["content"]
        if isinstance(content, str):
            lines.append(f"{role}: {_clip(content, max_chars_per_block)}")
            continue
        for block in content:
            kind = block.get("type")
            if kind == "text":
                lines.append(f"{role}: {_clip(block['text'], max_chars_per_block)}")
            elif kind == "tool_use":
                arguments = json.dumps(block.get("input", {}), ensure_ascii=False)
                lines.append(f"TOOL CALL {block['name']}({_clip(arguments, max_chars_per_block)})")
            elif kind == "tool_result":
                body = block.get("content", "")
                if not isinstance(body, str):
                    body = json.dumps(body, ensure_ascii=False)
                label = "TOOL ERROR" if block.get("is_error") else "TOOL RESULT"
                lines.append(f"{label}: {_clip(body, max_chars_per_block)}")
    return "\n".join(lines)


def has_tool_result(message: dict) -> bool:
    """True if this is a user message carrying tool_result blocks (provided)."""
    return (message["role"] == "user" and isinstance(message["content"], list)
            and any(block.get("type") == "tool_result" for block in message["content"]))


class ContextManager:
    """Compacts the conversation once it grows past a token budget."""

    def __init__(self, max_tokens: int = 150_000, keep_recent: int = 6,
                 summary_prompt: str = SUMMARY_PROMPT, reinject: Callable[[], str] | None = None):
        self.max_tokens = max_tokens
        self.keep_recent = keep_recent
        self.summary_prompt = summary_prompt
        # A function returning state that must survive compaction word for word (for
        # example the current todo list); its text is added to the summary message.
        self.reinject = reinject
        self.compactions = 0
        self.usage: dict[str, int] = {}  # tokens spent writing summaries: they cost money too

    def find_cut(self, messages: list[dict]) -> int | None:
        """Choose the index where the kept, recent part of the history begins.

        Return the largest index i with 1 <= i <= len(messages) - self.keep_recent such
        that messages[i] is NOT a user message containing tool_result blocks (use
        has_tool_result). Cutting just before a tool_result would separate it from the
        tool_use it answers, and the API rejects a tool_result whose tool_use is missing.
        Return None if there is no such index (too short to compact).
        """
        # >>> step 5: walk backwards from len - keep_recent to 1; skip tool_result messages
        for index in range(len(messages) - self.keep_recent, 0, -1):
            if not has_tool_result(messages[index]):
                return index
        return None
        # <<< step 5

    def compact(self, messages: list[dict], model, *, system: str = "") -> list[dict]:
        """Replace the messages before the cut with a summary written by the model.

        1. cut = self.find_cut(messages). If it is None, return `messages` unchanged.
        2. Ask for a summary of messages[:cut]: call model.complete with
           system=self.summary_prompt, tools=[], and a single user message containing
           render_transcript(messages[:cut]) followed by a request to write the summary.
        3. Add 1 to self.compactions, and add every integer in response["usage"] to
           self.usage (summaries are not free).
        4. Return a new list: one user message whose content is SUMMARY_HEADER, a newline
           and the summary text (followed by a blank line and the text of self.reinject(),
           if there is a reinject function and it returns something), and then
           strip_thinking(messages[cut:]).
        (Two user messages in a row are fine: the API merges them.)
        """
        # >>> step 5: summarise the old part, keep the recent part without thinking blocks
        cut = self.find_cut(messages)
        if cut is None:
            return messages
        request = render_transcript(messages[:cut]) + "\n\nWrite the summary now."
        response = model.complete(system=self.summary_prompt,
                                  messages=[{"role": "user", "content": request}], tools=[])
        summary = text_of(response["content"]).strip() or "(no summary was produced)"
        self.compactions += 1
        for key, value in (response.get("usage") or {}).items():
            if isinstance(value, int):
                self.usage[key] = self.usage.get(key, 0) + value
        extra = self.reinject() if self.reinject is not None else ""
        text = f"{SUMMARY_HEADER}\n{summary}" + (f"\n\n{extra}" if extra else "")
        return [{"role": "user", "content": text}] + strip_thinking(messages[cut:])
        # <<< step 5

    def maybe_compact(self, messages: list[dict], model, *, system: str = "",
                      emit: Callable[..., None] | None = None) -> list[dict]:
        """Compact only if estimate_tokens(messages, system) > self.max_tokens.

        Return the list to use from now on (the same list if nothing changed). After a
        compaction, if `emit` was given, call emit("compaction", before_tokens=...,
        after_tokens=...) with the estimates before and after.
        """
        # >>> step 5: check the budget; compact and report if it is exceeded
        before = estimate_tokens(messages, system)
        if before <= self.max_tokens:
            return messages
        compacted = self.compact(messages, model, system=system)
        if compacted is not messages and emit is not None:
            emit("compaction", before_tokens=before, after_tokens=estimate_tokens(compacted, system))
        return compacted
        # <<< step 5
