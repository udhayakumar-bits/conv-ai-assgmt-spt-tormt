from datetime import datetime, timedelta

from datetime import date

import pytest

from src.scheduling.in_memory_match_repository import InMemoryMatchRepository
from src.scheduling.schedule_manager import ScheduleManager


from src.scheduling.availability_checker import (
    check_team_availability,
    check_ground_availability
)

from datetime import datetime

from src.scheduling.conflict_detector import (
    has_time_conflict,
    find_conflicts
)


def test_overlapping_matches():

    assert has_time_conflict(
        datetime(2026, 12, 9, 10, 0),
        datetime(2026, 12, 9, 11, 0),
        datetime(2026, 12, 9, 10, 30),
        datetime(2026, 12, 9, 11, 30)
    )


def test_non_overlapping_matches():

    assert not has_time_conflict(
        datetime(2026, 12, 9, 10, 0),
        datetime(2026, 12, 9, 11, 0),
        datetime(2026, 12, 9, 11, 0),
        datetime(2026, 12, 9, 12, 0)
    )


def test_team_conflict():

    new_match = {
        "team_a": "Team A",
        "team_b": "Team C",
        "ground": "Ground 2",
        "start_time": datetime(2026, 12, 9, 10, 30),
        "end_time": datetime(2026, 12, 9, 11, 30)
    }

    existing_matches = [{
        "match_id": 101,
        "team_a": "Team A",
        "team_b": "Team B",
        "ground": "Ground 1",
        "start_time": datetime(2026, 12, 9, 10, 0),
        "end_time": datetime(2026, 12, 9, 11, 0)
    }]

    conflicts = find_conflicts(new_match, existing_matches)

    assert any(
        conflict["type"] == "TEAM_CONFLICT"
        for conflict in conflicts
    )


def test_ground_conflict():

    new_match = {
        "team_a": "Team E",
        "team_b": "Team F",
        "ground": "Ground 1",
        "start_time": datetime(2026, 12, 9, 10, 30),
        "end_time": datetime(2026, 12, 9, 11, 30)
    }

    existing_matches = [{
        "match_id": 101,
        "team_a": "Team A",
        "team_b": "Team B",
        "ground": "Ground 1",
        "start_time": datetime(2026, 12, 9, 10, 0),
        "end_time": datetime(2026, 12, 9, 11, 0)
    }]

    conflicts = find_conflicts(new_match, existing_matches)

    assert any(
        conflict["type"] == "GROUND_CONFLICT"
        for conflict in conflicts
    )

def test_team_unavailable():

    matches = [{
        "match_id": 101,
        "team_a": "Team A",
        "team_b": "Team B",
        "ground": "Ground 1",
        "start_time": datetime(2026, 12, 9, 10, 0),
        "end_time": datetime(2026, 12, 9, 11, 0)
    }]

    result = check_team_availability(
        "Team A",
        datetime(2026, 12, 9, 10, 30),
        datetime(2026, 12, 9, 11, 30),
        matches
    )

    assert result is False


def test_team_available():

    matches = [{
        "match_id": 101,
        "team_a": "Team A",
        "team_b": "Team B",
        "ground": "Ground 1",
        "start_time": datetime(2026, 12, 9, 10, 0),
        "end_time": datetime(2026, 12, 9, 11, 0)
    }]

    result = check_team_availability(
        "Team C",
        datetime(2026, 12, 9, 10, 30),
        datetime(2026, 12, 9, 11, 30),
        matches
    )

    assert result is True


def test_ground_unavailable():

    matches = [{
        "match_id": 101,
        "team_a": "Team A",
        "team_b": "Team B",
        "ground": "Ground 1",
        "start_time": datetime(2026, 12, 9, 10, 0),
        "end_time": datetime(2026, 12, 9, 11, 0)
    }]

    result = check_ground_availability(
        "Ground 1",
        datetime(2026, 12, 9, 10, 30),
        datetime(2026, 12, 9, 11, 30),
        matches
    )

    assert result is False


def test_ground_available():

    matches = [{
        "match_id": 101,
        "team_a": "Team A",
        "team_b": "Team B",
        "ground": "Ground 1",
        "start_time": datetime(2026, 12, 9, 10, 0),
        "end_time": datetime(2026, 12, 9, 11, 0)
    }]

    result = check_ground_availability(
        "Ground 2",
        datetime(2026, 12, 9, 10, 30),
        datetime(2026, 12, 9, 11, 30),
        matches
    )

    assert result is True

def create_schedule_manager(existing_matches=None):

    return ScheduleManager(
        registered_teams=[
            "Team A", "Team B", "Team C",
            "Team D", "Team E", "Team F"
        ],
        registered_grounds=[
            "Ground 1", "Ground 2"
        ],
        existing_matches=existing_matches or [],
        match_duration_minutes=60,
        buffer_minutes=0
    )


def test_successful_match_scheduling():

    manager = create_schedule_manager()

    result = manager.schedule_match(
        "Team A",
        "Team B",
        "Ground 1",
        datetime(2026, 12, 10, 10, 0)
    )

    assert result["status"] == "success"
    assert result["data"]["match_id"] == 101
    assert len(manager.existing_matches) == 1


def test_unregistered_team():

    manager = create_schedule_manager()

    result = manager.schedule_match(
        "Team X",
        "Team B",
        "Ground 1",
        datetime(2026, 12, 10, 10, 0)
    )

    assert result["status"] == "not_found"


def test_unregistered_ground():

    manager = create_schedule_manager()

    result = manager.schedule_match(
        "Team A",
        "Team B",
        "Ground 5",
        datetime(2026, 12, 10, 10, 0)
    )

    assert result["status"] == "not_found"


def test_same_team_cannot_play_itself():

    manager = create_schedule_manager()

    result = manager.schedule_match(
        "Team A",
        "Team A",
        "Ground 1",
        datetime(2026, 12, 10, 10, 0)
    )

    assert result["status"] == "error"


def test_team_scheduling_conflict():

    existing_matches = [{
        "match_id": 101,
        "team_a": "Team A",
        "team_b": "Team B",
        "ground": "Ground 1",
        "start_time": datetime(2026, 12, 10, 10, 0),
        "end_time": datetime(2026, 12, 10, 11, 0)
    }]

    manager = create_schedule_manager(existing_matches)

    result = manager.schedule_match(
        "Team A",
        "Team C",
        "Ground 2",
        datetime(2026, 12, 10, 10, 30)
    )

    assert result["status"] == "conflict"


def test_ground_scheduling_conflict():

    existing_matches = [{
        "match_id": 101,
        "team_a": "Team A",
        "team_b": "Team B",
        "ground": "Ground 1",
        "start_time": datetime(2026, 12, 10, 10, 0),
        "end_time": datetime(2026, 12, 10, 11, 0)
    }]

    manager = create_schedule_manager(existing_matches)

    result = manager.schedule_match(
        "Team C",
        "Team D",
        "Ground 1",
        datetime(2026, 12, 10, 10, 30)
    )

    assert result["status"] == "conflict"


def test_past_match_cannot_be_scheduled():

    manager = create_schedule_manager()

    result = manager.schedule_match(
        "Team A",
        "Team B",
        "Ground 1",
        datetime(2020, 1, 1, 10, 0)
    )

    assert result["status"] == "error"



def test_buffer_time_conflict():
    existing_start = datetime(2026, 12, 10, 10, 0)
    existing_end = datetime(2026, 12, 10, 11, 0)

    new_start = datetime(2026, 12, 10, 11, 10)
    new_end = datetime(2026, 12, 10, 12, 10)

    buffer = timedelta(minutes=15)

    assert has_time_conflict(
        existing_start,
        existing_end,
        new_start,
        new_end,
        buffer
    )


def test_exact_buffer_boundary_no_conflict():
    existing_start = datetime(2026, 12, 10, 10, 0)
    existing_end = datetime(2026, 12, 10, 11, 0)

    new_start = datetime(2026, 12, 10, 11, 15)
    new_end = datetime(2026, 12, 10, 12, 15)

    buffer = timedelta(minutes=15)

    assert not has_time_conflict(
        existing_start,
        existing_end,
        new_start,
        new_end,
        buffer
    )

def test_invalid_match_duration():
    with pytest.raises(ValueError):
        ScheduleManager(
            registered_teams=["Team A", "Team B"],
            registered_grounds=["Ground 1"],
            match_duration_minutes=0
        )


def test_negative_match_duration():
    with pytest.raises(ValueError):
        ScheduleManager(
            registered_teams=["Team A", "Team B"],
            registered_grounds=["Ground 1"],
            match_duration_minutes=-30
        )


def test_negative_buffer():
    with pytest.raises(ValueError):
        ScheduleManager(
            registered_teams=["Team A", "Team B"],
            registered_grounds=["Ground 1"],
            buffer_minutes=-10
        )

def test_invalid_start_time_type():
    manager = ScheduleManager(
        registered_teams=["Team A", "Team B"],
        registered_grounds=["Ground 1"]
    )

    result = manager.schedule_match(
        "Team A",
        "Team B",
        "Ground 1",
        "tomorrow"
    )

    assert result["status"] == "error"
    assert result["message"] == "Invalid match start time."


def test_timezone_aware_start_time():
    manager = ScheduleManager(
        registered_teams=["Team A", "Team B"],
        registered_grounds=["Ground 1"]
    )

    aware_time = datetime.now().astimezone() + timedelta(days=1)

    result = manager.schedule_match(
        "Team A",
        "Team B",
        "Ground 1",
        aware_time
    )

    assert result["status"] == "error"
    assert result["message"] == "Timezone-aware dates are not supported yet."

def test_get_complete_schedule():

    manager = ScheduleManager(
        registered_teams=["India", "Australia", "England"],
        registered_grounds=["Ground 1"],
        existing_matches=[
            {
                "match_id": 101,
                "team_a": "India",
                "team_b": "Australia",
                "ground": "Ground 1",
                "start_time": datetime(2026, 12, 10, 10, 0),
                "end_time": datetime(2026, 12, 10, 11, 0)
            },
            {
                "match_id": 102,
                "team_a": "England",
                "team_b": "India",
                "ground": "Ground 1",
                "start_time": datetime(2026, 12, 11, 10, 0),
                "end_time": datetime(2026, 12, 11, 11, 0)
            }
        ]
    )

    result = manager.get_schedule()

    assert result["data"]["count"] == 2


def test_get_team_schedule():

    manager = ScheduleManager(
        registered_teams=["India", "Australia", "England"],
        registered_grounds=["Ground 1"],
        existing_matches=[
            {
                "match_id": 101,
                "team_a": "India",
                "team_b": "Australia",
                "ground": "Ground 1",
                "start_time": datetime(2026, 12, 10, 10, 0),
                "end_time": datetime(2026, 12, 10, 11, 0)
            },
            {
                "match_id": 102,
                "team_a": "England",
                "team_b": "India",
                "ground": "Ground 1",
                "start_time": datetime(2026, 12, 11, 10, 0),
                "end_time": datetime(2026, 12, 11, 11, 0)
            }
        ]
    )

    result = manager.get_schedule(team_name="India")

    assert result["data"]["count"] == 2


def test_get_schedule_by_date():

    manager = ScheduleManager(
        registered_teams=["India", "Australia", "England"],
        registered_grounds=["Ground 1"],
        existing_matches=[
            {
                "match_id": 101,
                "team_a": "India",
                "team_b": "Australia",
                "ground": "Ground 1",
                "start_time": datetime(2026, 12, 10, 10, 0),
                "end_time": datetime(2026, 12, 10, 11, 0)
            },
            {
                "match_id": 102,
                "team_a": "England",
                "team_b": "India",
                "ground": "Ground 1",
                "start_time": datetime(2026, 12, 11, 10, 0),
                "end_time": datetime(2026, 12, 11, 11, 0)
            }
        ]
    )

    result = manager.get_schedule(
        match_date=date(2026, 12, 10)
    )

    assert result["data"]["count"] == 1
    assert result["data"]["matches"][0]["match_id"] == 101

def test_schedule_manager_with_injected_repository():

    repository = InMemoryMatchRepository()

    manager = ScheduleManager(
        registered_teams=["Team A", "Team B"],
        registered_grounds=["Ground 1"],
        repository=repository
    )

    result = manager.schedule_match(
        team_a="Team A",
        team_b="Team B",
        ground="Ground 1",
        start_time=datetime.now() + timedelta(days=2)
    )

    assert result["status"] == "success"

    stored_matches = repository.get_all_matches()

    assert len(stored_matches) == 1
    assert stored_matches[0]["team_a"] == "Team A"
    assert stored_matches[0]["team_b"] == "Team B"