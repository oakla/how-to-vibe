import pytest

from fairshare.ledger import LedgerError, add_expense, add_member, balances
from fairshare.models import Group


def make_group(*names: str) -> Group:
    group = Group()
    for name in names:
        add_member(group, name)
    return group


def test_members_are_kept_in_the_order_they_were_added():
    group = make_group("Alice", "Bob", "Carol")
    assert group.members == ["Alice", "Bob", "Carol"]


def test_the_same_member_cannot_be_added_twice():
    group = make_group("Alice")
    with pytest.raises(LedgerError):
        add_member(group, "Alice")
    assert group.members == ["Alice"]


def test_a_member_needs_a_name():
    with pytest.raises(LedgerError):
        add_member(Group(), "   ")


def test_everyone_shares_an_expense_by_default():
    group = make_group("Alice", "Bob", "Carol")
    expense = add_expense(group, "Alice", 30, "groceries")
    assert expense.shared_by == ["Alice", "Bob", "Carol"]
    assert group.expenses == [expense]


def test_an_expense_can_be_shared_by_some_members():
    group = make_group("Alice", "Bob", "Carol")
    expense = add_expense(group, "Bob", 12, "wine", ["Alice", "Bob"])
    assert expense.shared_by == ["Alice", "Bob"]


def test_the_payer_must_be_in_the_group():
    group = make_group("Alice", "Bob")
    with pytest.raises(LedgerError):
        add_expense(group, "Zoe", 10, "cinema")
    assert group.expenses == []


def test_everyone_in_the_split_must_be_in_the_group():
    group = make_group("Alice", "Bob")
    with pytest.raises(LedgerError):
        add_expense(group, "Alice", 10, "cinema", ["Alice", "Zoe"])
    assert group.expenses == []


def test_the_amount_must_be_positive():
    group = make_group("Alice", "Bob")
    for amount in (0, -5):
        with pytest.raises(LedgerError):
            add_expense(group, "Alice", amount, "refund")
    assert group.expenses == []


def test_balances_after_an_even_split():
    group = make_group("Alice", "Bob", "Carol")
    add_expense(group, "Alice", 30, "groceries")
    assert balances(group) == {"Alice": 20, "Bob": -10, "Carol": -10}


def test_balances_when_only_some_members_share():
    group = make_group("Alice", "Bob", "Carol")
    add_expense(group, "Bob", 12, "wine", ["Alice", "Bob"])
    assert balances(group) == {"Alice": -6, "Bob": 6, "Carol": 0}


def test_balances_sum_to_zero():
    group = make_group("Alice", "Bob", "Carol")
    add_expense(group, "Alice", 30, "groceries")
    add_expense(group, "Bob", 12, "wine", ["Alice", "Bob"])
    add_expense(group, "Carol", 9, "milk")
    assert sum(balances(group).values()) == 0
