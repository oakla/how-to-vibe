"""The command-line interface: python -m fairshare COMMAND [ARGUMENTS]."""

from __future__ import annotations

import argparse
import math
import sys
from pathlib import Path

from fairshare import ledger, storage
from fairshare.models import Expense, Group
from fairshare.settle import suggest_transfers

EXAMPLES = """\
examples:
  python -m fairshare init Alice Bob Carol
  python -m fairshare add Alice 54 "weekly shop"
  python -m fairshare add Bob 12 wine --split "Alice,Bob"
  python -m fairshare balances
  python -m fairshare settle
"""


def parse_amount(text: str) -> float:
    """Turn an amount typed on the command line, such as '12.50', into a number."""
    try:
        amount = float(text)
    except ValueError:
        raise argparse.ArgumentTypeError(f"not a number: {text!r}") from None
    if not math.isfinite(amount) or amount <= 0:
        raise argparse.ArgumentTypeError(f"must be more than zero: {text!r}")
    return amount


def parse_names(text: str) -> list[str]:
    """Split a comma-separated list of names, such as 'Alice,Bob'."""
    return [name for name in text.split(",") if name]


def describe(expense: Expense) -> str:
    """Return a one-line summary of an expense."""
    names = ", ".join(expense.shared_by)
    return (
        f"{expense.payer} paid {expense.amount:.2f} for {expense.description}"
        f" (shared by {names})"
    )


def cmd_init(args: argparse.Namespace, path: Path) -> None:
    """Start a new group in a new data file."""
    if path.exists():
        raise storage.StorageError(f"{path} already exists")
    group = Group()
    for name in args.names:
        ledger.add_member(group, name)
    storage.save_group(group, path)
    print(f"Created {path} for {', '.join(group.members)}.")


def cmd_add_member(group: Group, args: argparse.Namespace) -> None:
    """Add one person to the group."""
    name = ledger.add_member(group, args.name)
    print(f"Added {name} to the group.")


def cmd_add(group: Group, args: argparse.Namespace) -> None:
    """Record a new expense."""
    expense = ledger.add_expense(
        group, args.payer, args.amount, args.description, args.split
    )
    print(f"Added: {describe(expense)}")


def cmd_list(group: Group, args: argparse.Namespace) -> None:
    """Print every expense, oldest first."""
    if not group.expenses:
        print("No expenses yet.")
    for number, expense in enumerate(group.expenses, start=1):
        print(f"{number}. {describe(expense)}")


def cmd_balances(group: Group, args: argparse.Namespace) -> None:
    """Print how much each member is owed (+) or owes (-)."""
    totals = ledger.balances(group)
    width = max((len(name) for name in totals), default=0)
    for name, amount in totals.items():
        print(f"{name:<{width}}  {amount:+.2f}")


def cmd_settle(group: Group, args: argparse.Namespace) -> None:
    """Print who should pay whom so that everyone ends up even."""
    transfers = suggest_transfers(ledger.balances(group))
    if not transfers:
        print("Everyone is settled up.")
    for transfer in transfers:
        print(f"{transfer.sender} pays {transfer.receiver} {transfer.amount:.2f}")


# Each command: (function to run, whether the group must be saved afterwards).
COMMANDS = {
    "add-member": (cmd_add_member, True),
    "add": (cmd_add, True),
    "list": (cmd_list, False),
    "balances": (cmd_balances, False),
    "settle": (cmd_settle, False),
}


def build_parser() -> argparse.ArgumentParser:
    """Describe the commands and options that fairshare understands."""
    parser = argparse.ArgumentParser(
        prog="python -m fairshare",
        description="Split shared costs between flatmates.",
        epilog=EXAMPLES,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument(
        "--file",
        default=storage.DEFAULT_FILE,
        help="the data file to use (default: %(default)s in the current folder)",
    )
    commands = parser.add_subparsers(dest="command", required=True, metavar="COMMAND")

    init = commands.add_parser("init", help="start a new group")
    init.add_argument("names", nargs="+", metavar="NAME", help="the members")

    add_member = commands.add_parser("add-member", help="add someone to the group")
    add_member.add_argument("name", metavar="NAME")

    add = commands.add_parser("add", help="record an expense")
    add.add_argument("payer", metavar="PAYER", help="who paid")
    add.add_argument("amount", metavar="AMOUNT", type=parse_amount, help="how much")
    add.add_argument("description", metavar="DESCRIPTION", help="what it was for")
    add.add_argument(
        "--split",
        type=parse_names,
        metavar="NAME,NAME",
        help="who shares the cost (default: everyone)",
    )

    commands.add_parser("list", help="show every expense")
    commands.add_parser("balances", help="show who is owed money and who owes it")
    commands.add_parser("settle", help="suggest payments that settle all debts")
    return parser


def main(argv: list[str] | None = None) -> int:
    """Run one command and return the exit status (0 means success)."""
    args = build_parser().parse_args(argv)
    path = Path(args.file)
    try:
        if args.command == "init":
            cmd_init(args, path)
            return 0
        group = storage.load_group(path)
        command, changes_group = COMMANDS[args.command]
        command(group, args)
        if changes_group:
            storage.save_group(group, path)
    except (ledger.LedgerError, storage.StorageError, OSError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 1
    return 0
