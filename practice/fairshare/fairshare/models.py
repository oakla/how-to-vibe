"""The data fairshare keeps: a group of members and the expenses they share."""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class Expense:
    """Something one member paid for on behalf of some of the group."""

    payer: str
    amount: float
    description: str
    shared_by: list[str]

    def to_dict(self) -> dict:
        """Return the expense as a plain dictionary, ready to save as JSON."""
        return {
            "payer": self.payer,
            "amount": self.amount,
            "description": self.description,
            "shared_by": list(self.shared_by),
        }

    @classmethod
    def from_dict(cls, data: dict) -> Expense:
        """Rebuild an expense from a dictionary made by to_dict()."""
        return cls(
            payer=data["payer"],
            amount=float(data["amount"]),
            description=data["description"],
            shared_by=list(data["shared_by"]),
        )


@dataclass
class Group:
    """Everyone who shares costs, plus every expense recorded so far."""

    members: list[str] = field(default_factory=list)
    expenses: list[Expense] = field(default_factory=list)

    def has_member(self, name: str) -> bool:
        """Return True if NAME is in the group, ignoring case and extra spaces."""
        wanted = name.strip().lower()
        return any(member.lower() == wanted for member in self.members)

    def to_dict(self) -> dict:
        """Return the whole group as a plain dictionary, ready to save as JSON."""
        return {
            "members": list(self.members),
            "expenses": [expense.to_dict() for expense in self.expenses],
        }

    @classmethod
    def from_dict(cls, data: dict) -> Group:
        """Rebuild a group from a dictionary made by to_dict()."""
        return cls(
            members=list(data["members"]),
            expenses=[Expense.from_dict(item) for item in data["expenses"]],
        )
