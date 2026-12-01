"""Recording members and expenses, and working out who owes what."""

from __future__ import annotations

from collections import defaultdict

from fairshare.models import Expense, Group


class LedgerError(ValueError):
    """Raised when a change would leave the group in a bad state."""


def add_member(group: Group, name: str) -> str:
    """Add NAME to the group and return the name as it was stored.

    Raises LedgerError if the name is empty, contains a comma (commas
    separate names on the command line) or belongs to someone already
    in the group.
    """
    name = name.strip()
    if not name:
        raise LedgerError("a member name cannot be empty")
    if "," in name:
        raise LedgerError(f"member names cannot contain commas: {name!r}")
    if group.has_member(name):
        raise LedgerError(f"{name} is already in the group")
    group.members.append(name)
    return name


def add_expense(
    group: Group,
    payer: str,
    amount: float,
    description: str,
    shared_by: list[str] | None = None,
) -> Expense:
    """Record that PAYER paid AMOUNT for something shared by SHARED_BY.

    When SHARED_BY is None or empty, every member shares the cost.
    Everyone who shares an expense pays an equal part of it.
    """
    if amount <= 0:
        raise LedgerError("the amount must be more than zero")
    if not group.has_member(payer):
        raise LedgerError(f"{payer} is not in the group")
    if not shared_by:
        shared_by = list(group.members)
    for name in shared_by:
        if not group.has_member(name):
            raise LedgerError(f"{name} is not in the group")
    # dict.fromkeys() drops repeated names but keeps the original order.
    expense = Expense(payer, amount, description, list(dict.fromkeys(shared_by)))
    group.expenses.append(expense)
    return expense


def balances(group: Group) -> dict[str, float]:
    """Return every member's balance.

    A positive balance means the others owe that member money. A negative
    balance means the member owes money to the others.
    """
    totals: dict[str, float] = defaultdict(float)
    for member in group.members:
        totals[member] = 0.0
    for expense in group.expenses:
        share = expense.amount / len(expense.shared_by)
        totals[expense.payer] += expense.amount
        for name in expense.shared_by:
            totals[name] -= share
    return dict(totals)
