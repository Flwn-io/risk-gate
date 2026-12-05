from __future__ import annotations

from decimal import Decimal


class Budget:
    """Remaining cost and action allowance for one run. None means unlimited. Not thread-safe: one run, one budget."""

    def __init__(self, cost: Decimal | float | str | None = None, actions: int | None = None):
        self.cost = None if cost is None else Decimal(str(cost))
        self.actions = actions

    def exhausted(self) -> str | None:
        if self.actions is not None and self.actions <= 0:
            return "action budget exhausted"
        if self.cost is not None and self.cost <= 0:
            return "cost budget exhausted"
        return None

    def spend(self, cost: Decimal | float | str = 0, actions: int = 0) -> None:
        if self.cost is not None:
            self.cost -= Decimal(str(cost))
        if self.actions is not None:
            self.actions -= actions
