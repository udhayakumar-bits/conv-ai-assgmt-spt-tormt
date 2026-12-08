from datetime import datetime, timedelta, date
from typing import Any

from src.scheduling.conflict_detector import find_conflicts
from src.scheduling.match_repository import MatchRepository
from src.scheduling.in_memory_match_repository import InMemoryMatchRepository


class ScheduleManager:

    def __init__(
        self,
        registered_teams: list[str],
        registered_grounds: list[str],
        existing_matches: list[dict[str, Any]] | None = None,
        match_duration_minutes: int = 60,
        buffer_minutes: int = 0,
        repository: MatchRepository | None = None
    ):
    
        if match_duration_minutes <= 0:
            raise ValueError("Match duration must be greater than zero.")
    
        if buffer_minutes < 0:
            raise ValueError("Buffer time cannot be negative.")
    
        if repository is not None and existing_matches is not None:
            raise ValueError(
                "Provide either repository or existing_matches, not both."
            )
    
        self.registered_teams = registered_teams
        self.registered_grounds = registered_grounds
    
        if repository is not None:
            self.repository = repository
        else:
            self.repository = InMemoryMatchRepository(existing_matches)
    
        self.match_duration = timedelta(minutes=match_duration_minutes)
        self.buffer = timedelta(minutes=buffer_minutes)
    
        existing = self.repository.get_all_matches()
    
        self.next_match_id = max(
            (m["match_id"] for m in existing),
            default=100
        ) + 1

    @property
    def existing_matches(self) -> list[dict[str, Any]]:
        """
        Backward-compatible access to stored matches.
        """
        return self.repository.get_all_matches()

    def schedule_match(
        self,
        team_a: str,
        team_b: str,
        ground: str,
        start_time: datetime
    ) -> dict[str, Any]:

        if team_a not in self.registered_teams:
            return {
                "status": "not_found",
                "message": f"{team_a} is not registered.",
                "data": {}
            }

        if team_b not in self.registered_teams:
            return {
                "status": "not_found",
                "message": f"{team_b} is not registered.",
                "data": {}
            }

        if team_a == team_b:
            return {
                "status": "error",
                "message": "A team cannot play against itself.",
                "data": {}
            }

        if ground not in self.registered_grounds:
            return {
                "status": "not_found",
                "message": f"{ground} is not registered.",
                "data": {}
            }

        if not isinstance(start_time, datetime):
            return {
                "status": "error",
                "message": "Invalid match start time.",
                "data": {}
            }

        if start_time.tzinfo is not None:
            return {
                "status": "error",
                "message": "Timezone-aware dates are not supported yet.",
                "data": {}
            }

        if start_time <= datetime.now():
            return {
                "status": "error",
                "message": "Match start time must be in the future.",
                "data": {}
            }

        end_time = start_time + self.match_duration

        proposed_match = {
            "team_a": team_a,
            "team_b": team_b,
            "ground": ground,
            "start_time": start_time,
            "end_time": end_time
        }

        existing_matches = self.repository.get_all_matches()

        conflicts = find_conflicts(
            proposed_match,
            existing_matches,
            self.buffer
        )

        if conflicts:
            return {
                "status": "conflict",
                "message": "The requested match has scheduling conflicts.",
                "data": {
                    "conflicts": conflicts
                }
            }

        new_match = {
            "match_id": self.next_match_id,
            **proposed_match
        }

        self.repository.add_match(new_match)
        self.next_match_id += 1

        return {
            "status": "success",
            "message": "Match scheduled successfully.",
            "data": {
                "match_id": new_match["match_id"],
                "match": new_match
            }
        }

    def get_schedule(
        self,
        team_name: str | None = None,
        match_date: date | None = None
    ) -> dict[str, Any]:

        matches = self.repository.get_all_matches()

        if team_name is not None:
            matches = [
                match for match in matches
                if team_name in (match["team_a"], match["team_b"])
            ]

        if match_date is not None:
            matches = [
                match for match in matches
                if match["start_time"].date() == match_date
            ]

        matches.sort(key=lambda match: match["start_time"])

        return {
            "status": "success",
            "message": f"Found {len(matches)} scheduled matches.",
            "data": {
                "matches": matches,
                "count": len(matches)
            }
        }