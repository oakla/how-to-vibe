"""Three harmless toy tools for trying out the agent loop (step 2) before it can touch files."""

from __future__ import annotations

import ast
import datetime
import operator
import random

from .tools import Tool

_OPERATORS = {
    ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul,
    ast.Div: operator.truediv, ast.FloorDiv: operator.floordiv, ast.Mod: operator.mod,
    ast.Pow: operator.pow, ast.USub: operator.neg, ast.UAdd: operator.pos,
}


def safe_eval(expression: str) -> float | int:
    """Evaluate arithmetic (+ - * / // % ** and brackets) on numbers, and nothing else.

    Never pass text from a model to Python's eval(): model output is untrusted input, and
    eval would happily run `__import__('os').system('...')`.
    """
    def evaluate(node: ast.AST) -> float | int:
        if isinstance(node, ast.Expression):
            return evaluate(node.body)
        if isinstance(node, ast.Constant) and type(node.value) in (int, float):
            return node.value
        if isinstance(node, ast.BinOp) and type(node.op) in _OPERATORS:
            left, right = evaluate(node.left), evaluate(node.right)
            if isinstance(node.op, ast.Pow) and abs(right) > 100:
                raise ValueError("exponent too large")
            return _OPERATORS[type(node.op)](left, right)
        if isinstance(node, ast.UnaryOp) and type(node.op) in _OPERATORS:
            return _OPERATORS[type(node.op)](evaluate(node.operand))
        raise ValueError("only numbers, + - * / // % ** and brackets are allowed")

    return evaluate(ast.parse(expression, mode="eval"))


def make_toy_tools(rng: random.Random | None = None) -> list[Tool]:
    """A calculator, a clock and a dice roller."""
    rng = rng or random.Random()

    def calculator(expression: str) -> str:
        return str(safe_eval(expression))

    def current_time() -> str:
        return datetime.datetime.now().astimezone().isoformat(timespec="seconds")

    def roll_dice(sides: int = 6, count: int = 1) -> str:
        if not 1 <= count <= 100 or not 2 <= sides <= 1000:
            raise ValueError("use 1-100 dice with 2-1000 sides")
        rolls = [rng.randint(1, sides) for _ in range(count)]
        return f"rolls: {rolls}, total: {sum(rolls)}"

    return [
        Tool("calculator",
             "Evaluate an arithmetic expression exactly. Supports + - * / // % ** and "
             "brackets. Use this instead of doing arithmetic in your head.",
             {"type": "object",
              "properties": {"expression": {"type": "string",
                                            "description": "For example: (17 * 23) + 4"}},
              "required": ["expression"]},
             calculator, read_only=True),
        Tool("current_time",
             "Get the current local date and time (ISO 8601). You cannot know the time "
             "without calling this.",
             {"type": "object", "properties": {}},
             current_time, read_only=True),
        Tool("roll_dice",
             "Roll dice and report each roll and the total.",
             {"type": "object",
              "properties": {"sides": {"type": "integer", "description": "Sides per die (default 6)"},
                             "count": {"type": "integer", "description": "How many dice (default 1)"}}},
             roll_dice, read_only=True),
    ]
