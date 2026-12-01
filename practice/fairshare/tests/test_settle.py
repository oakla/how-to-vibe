from fairshare.settle import Transfer, suggest_transfers


def test_no_transfers_when_everyone_is_even():
    assert suggest_transfers({"Alice": 0, "Bob": 0}) == []


def test_one_person_pays_back_another():
    assert suggest_transfers({"Alice": 15, "Bob": -15}) == [Transfer("Bob", "Alice", 15)]


def test_the_biggest_debt_is_paid_to_the_biggest_creditor_first():
    transfers = suggest_transfers({"Alice": 50, "Bob": 10, "Carol": -40, "Dan": -20})
    assert transfers[0] == Transfer("Carol", "Alice", 40)


def test_following_the_transfers_settles_everyone():
    balances = {"Alice": 50, "Bob": 10, "Carol": -40, "Dan": -20}
    remaining = dict(balances)
    for transfer in suggest_transfers(balances):
        remaining[transfer.sender] += transfer.amount
        remaining[transfer.receiver] -= transfer.amount
    assert remaining == {"Alice": 0, "Bob": 0, "Carol": 0, "Dan": 0}
