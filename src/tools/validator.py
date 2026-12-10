"""
Validation rules: day range, known teams and pitches, slot length,
role permissions, and team / pitch conflict detection.

Times are expressed as absolute minutes from the start of Day 1, so the
old interval-overlap logic works unchanged across days.
"""

import os
from datetime import date, timedelta
from typing import Any

from src.tools.types import ToolResult

TOTAL_DAYS = 60
SLOT_HOURS = float(os.getenv("SLOT_HOURS", "2"))
SLOT_MINUTES = int(SLOT_HOURS * 60)
START_DATE = date.fromisoformat(os.getenv("START_DATE", "2026-12-10"))

# Slots offered when listing free pitches (IST).
DAY_START_MINUTES = 8 * 60
DAY_END_MINUTES = 20 * 60

ROLES = ("administrator", "captain", "spectator")

# Actions each role may perform. Reads are open to everyone.
ROLE_ACTIONS = {
    "administrator": {"read", "schedule", "reschedule", "record_score",
                      "raise_dispute", "resolve_dispute"},
    "captain": {"read", "schedule", "reschedule", "record_score",
                "raise_dispute"},
    "spectator": {"read"},
}


# --------------------------------
# Time helpers
# --------------------------------

def day_to_date(day: int) -> date:
    return START_DATE + timedelta(days=day - 1)


def to_minutes(slot_start: str) -> int | None:
    """Convert 'HH:MM' to minutes after midnight, or None if invalid."""
    try:
        hours, minutes = slot_start.strip().split(":")
        hours, minutes = int(hours), int(minutes)
    except (AttributeError, ValueError):
        return None

    if not (0 <= hours < 24 and 0 <= minutes < 60):
        return None

    return hours * 60 + minutes


def to_clock(minutes: int) -> str:
    return f"{minutes // 60:02d}:{minutes % 60:02d}"


def slot_bounds(day: int, slot_start: str) -> tuple[int, int]:
    """Absolute (start, end) minutes of a slot."""
    start = (day - 1) * 24 * 60 + to_minutes(slot_start)
    return start, start + SLOT_MINUTES


def with_slot(match: dict[str, Any]) -> dict[str, Any]:
    """Return a copy of a match dict with absolute start and end added."""
    start, end = slot_bounds(match["match_day"], match["slot_start"])
    return {**match, "start": start, "end": end}


# --------------------------------
# Conflict detection
# --------------------------------

def has_time_conflict(
    start1: int,
    end1: int,
    start2: int,
    end2: int,
    buffer: int = 0
) -> bool:
    """
    Check whether two slots overlap or violate the required buffer.

    A conflict exists if the gap between slots is smaller
    than the required buffer.
    """

    return (
        start1 < end2 + buffer
        and start2 < end1 + buffer
    )


def find_conflicts(
    new_match: dict[str, Any],
    existing_matches: list[dict[str, Any]],
    buffer: int = 0
) -> list[dict[str, Any]]:
    """
    new_match and existing_matches need team_a, team_b, pitch,
    start, end (see with_slot) and match_id for existing ones.
    """

    conflicts = []

    for match in existing_matches:

        if match.get("status") == "CANCELLED":
            continue

        if not has_time_conflict(
            new_match["start"],
            new_match["end"],
            match["start"],
            match["end"],
            buffer
        ):
            continue

        # Check whether either team is already playing
        new_teams = {new_match["team_a"], new_match["team_b"]}
        existing_teams = {match["team_a"], match["team_b"]}

        for team in sorted(new_teams.intersection(existing_teams)):
            conflicts.append({
                "type": "TEAM_CONFLICT",
                "team": team,
                "conflicting_match_id": match["match_id"]
            })

        # Check whether the same pitch is being used
        if new_match["pitch"] == match["pitch"]:
            conflicts.append({
                "type": "PITCH_CONFLICT",
                "pitch": new_match["pitch"],
                "conflicting_match_id": match["match_id"]
            })

    return conflicts


def is_under_maintenance(pitch: str, day: int, blocks: list[dict]) -> bool:
    return any(b["pitch"] == pitch and b["match_day"] == day for b in blocks)


def check_team_availability(
    team_name: str,
    start: int,
    end: int,
    existing_matches: list[dict[str, Any]],
    buffer: int = 0
) -> bool:

    for match in existing_matches:

        if match.get("status") == "CANCELLED":
            continue

        if team_name not in (match["team_a"], match["team_b"]):
            continue

        if has_time_conflict(start, end, match["start"], match["end"], buffer):
            return False

    return True


def check_pitch_availability(
    pitch_name: str,
    start: int,
    end: int,
    existing_matches: list[dict[str, Any]],
    buffer: int = 0
) -> bool:

    for match in existing_matches:

        if match.get("status") == "CANCELLED":
            continue

        if pitch_name != match["pitch"]:
            continue

        if has_time_conflict(start, end, match["start"], match["end"], buffer):
            return False

    return True


# --------------------------------
# Request validation
# --------------------------------

def check_role(role: str, action: str) -> ToolResult | None:
    """Return a FAILED result when the role may not perform the action."""
    if action not in ROLE_ACTIONS.get(role, set()):
        return ToolResult.failed(
            f"The {role} role is not allowed to perform this action."
        )
    return None


def validate_day(day) -> ToolResult | None:
    if isinstance(day, bool) or not isinstance(day, int):
        return ToolResult.failed("Day must be a whole number.")

    if not 1 <= day <= TOTAL_DAYS:
        return ToolResult.failed(
            f"Day {day} is outside the tournament (Day 1 to Day {TOTAL_DAYS})."
        )

    return None


def validate_slot(day, slot_start) -> ToolResult | None:
    error = validate_day(day)
    if error:
        return error

    start = to_minutes(slot_start) if isinstance(slot_start, str) else None
    if start is None:
        return ToolResult.failed("Invalid match start time. Use HH:MM.")

    if start + SLOT_MINUTES > 24 * 60:
        return ToolResult.failed("The match slot must finish before midnight.")

    return None


def validate_match_request(
    team_a: str,
    team_b: str,
    pitch: str,
    day,
    slot_start,
    registered_teams: list[str],
    registered_pitches: list[str]
) -> ToolResult | None:
    """Return a FAILED result for the first broken rule, else None."""

    if team_a not in registered_teams:
        return ToolResult.failed(f"{team_a} is not registered.")

    if team_b not in registered_teams:
        return ToolResult.failed(f"{team_b} is not registered.")

    if team_a == team_b:
        return ToolResult.failed("A team cannot play against itself.")

    if pitch not in registered_pitches:
        return ToolResult.failed(f"{pitch} is not a registered pitch.")

    return validate_slot(day, slot_start)
