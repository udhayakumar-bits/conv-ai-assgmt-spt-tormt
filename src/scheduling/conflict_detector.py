from datetime import datetime, timedelta
from typing import Any


def has_time_conflict(
    start1: datetime,
    end1: datetime,
    start2: datetime,
    end2: datetime,
    buffer: timedelta = timedelta(0)
) -> bool:
    """
    Check whether two matches overlap or violate the required buffer.

    A conflict exists if the gap between matches is smaller
    than the required buffer.
    """

    return (
        start1 < end2 + buffer
        and start2 < end1 + buffer
    )


def find_conflicts(
    new_match: dict[str, Any],
    existing_matches: list[dict[str, Any]],
    buffer: timedelta = timedelta(0)
) -> list[dict[str, Any]]:

    conflicts = []

    for match in existing_matches:

        if not has_time_conflict(
            new_match["start_time"],
            new_match["end_time"],
            match["start_time"],
            match["end_time"],
            buffer
        ):
            continue

        # Check whether either team is already playing
        new_teams = {new_match["team_a"], new_match["team_b"]}
        existing_teams = {match["team_a"], match["team_b"]}

        common_teams = new_teams.intersection(existing_teams)

        for team in common_teams:
            conflicts.append({
                "type": "TEAM_CONFLICT",
                "team": team,
                "conflicting_match_id": match["match_id"]
            })

        # Check whether the same ground is being used
        if new_match["ground"] == match["ground"]:
            conflicts.append({
                "type": "GROUND_CONFLICT",
                "ground": new_match["ground"],
                "conflicting_match_id": match["match_id"]
            })

    return conflicts