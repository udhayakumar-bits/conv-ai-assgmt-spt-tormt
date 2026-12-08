from typing import Any, Protocol


class MatchRepository(Protocol):
    """
    Defines the operations required by ScheduleManager
    to retrieve and store matches.
    """

    def get_all_matches(self) -> list[dict[str, Any]]:
        ...

    def add_match(self, match: dict[str, Any]) -> None:
        ...