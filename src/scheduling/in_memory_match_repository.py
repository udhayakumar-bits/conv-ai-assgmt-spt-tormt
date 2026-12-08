from typing import Any

from src.scheduling.match_repository import MatchRepository


class InMemoryMatchRepository:
    """
    Temporary match storage using a Python list.
    This can later be replaced by a database implementation.
    """

    def __init__(
        self,
        initial_matches: list[dict[str, Any]] | None = None
    ):
        self.matches = (
            initial_matches if initial_matches is not None else []
        )

    def get_all_matches(self) -> list[dict[str, Any]]:
        return self.matches.copy()

    def add_match(self, match: dict[str, Any]) -> None:
        self.matches.append(match)