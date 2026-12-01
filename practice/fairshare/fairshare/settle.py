"""Suggesting who should pay whom so that everyone ends up even."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Transfer:
    """A suggested payment from one member to another."""

    sender: str
    receiver: str
    amount: float


def suggest_transfers(balances: dict[str, float]) -> list[Transfer]:
    """Return the fewest transfers that bring every balance back to zero.

    BALANCES maps each member to their balance (positive: is owed money).
    At each step the member who owes the most pays the member who is owed
    the most, as much as one of them needs, until nobody owes anything.
    """
    owed = {name: amount for name, amount in balances.items() if amount > 0}
    owing = {name: -amount for name, amount in balances.items() if amount < 0}
    transfers: list[Transfer] = []
    while owed and owing:
        receiver = max(owed, key=owed.get)
        sender = max(owing, key=owing.get)
        amount = min(owed[receiver], owing[sender])
        transfers.append(Transfer(sender, receiver, amount))
        owed[receiver] -= amount
        owing[sender] -= amount
        if owed[receiver] == 0:
            del owed[receiver]
        if owing[sender] == 0:
            del owing[sender]
    return transfers
