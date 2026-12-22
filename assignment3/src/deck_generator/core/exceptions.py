from __future__ import annotations

class DeckError(ValueError):
    """Base error; its message is safe to show to the agent."""


class SpecError(DeckError):
    pass


class PathError(DeckError):
    pass


class BuildError(DeckError):
    pass


class BudgetError(DeckError):
    pass


def ensure(condition: object, message: str, error: type[DeckError] = SpecError) -> None:
    if not condition:
        raise error(message)
