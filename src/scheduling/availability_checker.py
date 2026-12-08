from datetime import datetime, timedelta
from typing import Any

from src.scheduling.conflict_detector import has_time_conflict


def check_team_availability(
    team_name: str,
    start_time: datetime,
    end_time: datetime,
    existing_matches: list[dict[str, Any]],
    buffer: timedelta = timedelta(0)
) -> bool:

    for match in existing_matches:

        if team_name not in (match["team_a"], match["team_b"]):
            continue

        if has_time_conflict(
            start_time,
            end_time,
            match["start_time"],
            match["end_time"],
            buffer
        ):
            return False

    return True


def check_ground_availability(
    ground_name: str,
    start_time: datetime,
    end_time: datetime,
    existing_matches: list[dict[str, Any]],
    buffer: timedelta = timedelta(0)
) -> bool:

    for match in existing_matches:

        if ground_name != match["ground"]:
            continue

        if has_time_conflict(
            start_time,
            end_time,
            match["start_time"],
            match["end_time"],
            buffer
        ):
            return False

    return True