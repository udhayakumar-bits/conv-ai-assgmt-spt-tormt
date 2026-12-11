"""UC1-UC4: list matches, pitch availability, schedule and reschedule."""

import sqlite3
from typing import Any

from src.db import repo
from src.tools import validator
from src.tools.types import ToolResult

MAX_ALTERNATIVES = 3


def _names(rows, key):
    return [row[key] for row in rows]


def _slot_label(day: int, slot_start: str) -> str:
    return f"Day {day} at {slot_start}"


def _existing(con, exclude_match_id: int | None = None) -> list[dict[str, Any]]:
    return [
        validator.with_slot(m)
        for m in repo.get_matches(con)
        if m["match_id"] != exclude_match_id
    ]


def _find_alternatives(
    team_a: str, team_b: str, pitch: str, day: int, slot_start: str,
    pitches: list[str], existing, blocks
) -> list[dict[str, Any]]:
    """Up to MAX_ALTERNATIVES free (pitch, day, slot) options near the request."""

    start_minutes = validator.to_minutes(slot_start)
    candidates = []

    # Same slot on another pitch, then later slots on the same day,
    # then the same slot on the following days.
    candidates += [(p, day, slot_start) for p in pitches if p != pitch]
    later = start_minutes + validator.SLOT_MINUTES
    while later + validator.SLOT_MINUTES <= 24 * 60:
        candidates.append((pitch, day, validator.to_clock(later)))
        later += validator.SLOT_MINUTES
    candidates += [
        (pitch, d, slot_start)
        for d in range(day + 1, validator.TOTAL_DAYS + 1)
    ]

    alternatives = []
    for cand_pitch, cand_day, cand_slot in candidates:
        if validator.is_under_maintenance(cand_pitch, cand_day, blocks):
            continue

        start, end = validator.slot_bounds(cand_day, cand_slot)
        proposed = {"team_a": team_a, "team_b": team_b, "pitch": cand_pitch,
                    "start": start, "end": end}

        if validator.find_conflicts(proposed, existing):
            continue

        alternatives.append(
            {"pitch": cand_pitch, "day": cand_day, "slot_start": cand_slot}
        )
        if len(alternatives) == MAX_ALTERNATIVES:
            break

    return alternatives


def _conflict_result(conflicts, alternatives, pitch, day, slot_start):
    return ToolResult.failed(
        f"{pitch} on {_slot_label(day, slot_start)} has scheduling conflicts.",
        {"conflicts": conflicts, "alternatives": alternatives}
    )


# --------------------------------
# UC1 / UC2
# --------------------------------

def list_teams(connection=None) -> ToolResult:
    """UC0: every team in the tournament."""

    teams = _names(repo.get_teams(connection), "team_name")

    return ToolResult.success(
        f"There are {len(teams)} teams.", {"teams": teams}
    )


def list_pitches(connection=None) -> ToolResult:
    """Every pitch in the tournament."""

    pitches = _names(repo.get_pitches(connection), "pitch_name")

    return ToolResult.success(
        f"There are {len(pitches)} pitches.", {"pitches": pitches}
    )


def get_match(match_id: int, connection=None) -> ToolResult:
    """Full details of one match, including its disputes."""

    with repo.database_connection(connection) as con:
        match = next(
            (m for m in repo.get_matches(con) if m["match_id"] == match_id),
            None
        )

        if match is None:
            return ToolResult.failed(f"Match {match_id} does not exist.")

        match["disputes"] = [dict(row) for row in con.execute(
            "SELECT dispute_id, status, description, resolution "
            "FROM disputes WHERE match_id = ? ORDER BY dispute_id",
            (match_id,)
        )]

    return ToolResult.success(f"Details for match {match_id}.", match)


def get_schedule(
    team_name: str | None = None,
    day: int | None = None,
    connection=None
) -> ToolResult:
    """UC1: list matches, optionally for one team and/or one day."""

    with repo.database_connection(connection) as con:
        matches = repo.get_matches(con)
        teams = _names(repo.get_teams(con), "team_name")

    if team_name is not None:
        if team_name not in teams:
            return ToolResult.failed(f"{team_name} is not registered.")

        matches = [
            m for m in matches if team_name in (m["team_a"], m["team_b"])
        ]

    if day is not None:
        matches = [m for m in matches if m["match_day"] == day]

    matches = [m for m in matches if m["status"] != "CANCELLED"]
    matches.sort(key=lambda m: (m["match_day"], m["slot_start"]))

    return ToolResult.success(
        f"Found {len(matches)} scheduled matches.",
        {"matches": matches, "count": len(matches)}
    )


def pitch_availability(day: int, connection=None) -> ToolResult:
    """UC2: free slots for every pitch on a given day."""

    error = validator.validate_day(day)
    if error:
        return error

    with repo.database_connection(connection) as con:
        pitches = _names(repo.get_pitches(con), "pitch_name")
        existing = _existing(con)
        blocks = repo.get_maintenance_blocks(con)

    availability = {}
    for pitch in pitches:
        free = []

        if not validator.is_under_maintenance(pitch, day, blocks):
            minutes = validator.DAY_START_MINUTES
            while minutes + validator.SLOT_MINUTES <= validator.DAY_END_MINUTES:
                slot = validator.to_clock(minutes)
                start, end = validator.slot_bounds(day, slot)

                if validator.check_pitch_availability(
                    pitch, start, end, existing
                ):
                    free.append(slot)

                minutes += validator.SLOT_MINUTES

        availability[pitch] = free

    return ToolResult.success(
        f"Pitch availability for Day {day}.",
        {"day": day, "date": validator.day_to_date(day).isoformat(),
         "pitches": availability}
    )


# --------------------------------
# UC3 / UC4
# --------------------------------

def schedule_match(
    team_a: str,
    team_b: str,
    pitch: str,
    day: int,
    slot_start: str,
    actor_role: str = "administrator",
    connection=None
) -> ToolResult:
    """UC3: schedule a match, or return conflicts with up to 3 alternatives."""

    denied = validator.check_role(actor_role, "schedule")
    if denied:
        return denied

    try:
        with repo.database_connection(connection) as con:
            with con:
                teams = _names(repo.get_teams(con), "team_name")
                pitches = _names(repo.get_pitches(con), "pitch_name")

                invalid = validator.validate_match_request(
                    team_a, team_b, pitch, day, slot_start, teams, pitches
                )
                if invalid:
                    return invalid

                existing = _existing(con)
                blocks = repo.get_maintenance_blocks(con)
                start, end = validator.slot_bounds(day, slot_start)

                proposed = {"team_a": team_a, "team_b": team_b,
                            "pitch": pitch, "start": start, "end": end}
                conflicts = validator.find_conflicts(proposed, existing)

                if validator.is_under_maintenance(pitch, day, blocks):
                    conflicts.append({"type": "MAINTENANCE", "pitch": pitch,
                                      "day": day})

                if conflicts:
                    return _conflict_result(
                        conflicts,
                        _find_alternatives(team_a, team_b, pitch, day,
                                           slot_start, pitches, existing,
                                           blocks),
                        pitch, day, slot_start
                    )

                cursor = con.execute(
                    """
                    INSERT INTO matches
                        (team_a_id, team_b_id, pitch_id, match_day, slot_start)
                    VALUES (
                        (SELECT team_id FROM teams WHERE team_name = ?),
                        (SELECT team_id FROM teams WHERE team_name = ?),
                        (SELECT pitch_id FROM pitches WHERE pitch_name = ?),
                        ?, ?)
                    """,
                    (team_a, team_b, pitch, day, slot_start)
                )
                match_id = cursor.lastrowid

                repo.write_audit(
                    con, actor_role, "SCHEDULE_MATCH", "match", match_id,
                    f"{team_a} vs {team_b} at {pitch}, "
                    f"{_slot_label(day, slot_start)}"
                )

                return ToolResult.success(
                    "Match scheduled successfully.",
                    {"match_id": match_id,
                     "match": {"match_id": match_id, "team_a": team_a,
                               "team_b": team_b, "pitch": pitch,
                               "match_day": day, "slot_start": slot_start}}
                )

    except sqlite3.Error as error:
        return ToolResult.failed(f"Database error: {error}")


def reschedule_match(
    match_id: int,
    day: int,
    slot_start: str,
    pitch: str | None = None,
    actor_role: str = "administrator",
    connection=None
) -> ToolResult:
    """UC4: move a scheduled match to a new day, slot and optionally pitch."""

    denied = validator.check_role(actor_role, "reschedule")
    if denied:
        return denied

    invalid = validator.validate_slot(day, slot_start)
    if invalid:
        return invalid

    try:
        with repo.database_connection(connection) as con:
            with con:
                matches = repo.get_matches(con)
                match = next(
                    (m for m in matches if m["match_id"] == match_id), None
                )

                if match is None:
                    return ToolResult.failed("Match not found.")

                if match["status"] != "SCHEDULED":
                    return ToolResult.failed(
                        f"Only scheduled matches can be moved "
                        f"(this one is {match['status']})."
                    )

                pitches = _names(repo.get_pitches(con), "pitch_name")
                target_pitch = pitch or match["pitch"]

                if target_pitch not in pitches:
                    return ToolResult.failed(
                        f"{target_pitch} is not a registered pitch."
                    )

                existing = _existing(con, exclude_match_id=match_id)
                blocks = repo.get_maintenance_blocks(con)
                start, end = validator.slot_bounds(day, slot_start)

                proposed = {"team_a": match["team_a"],
                            "team_b": match["team_b"],
                            "pitch": target_pitch, "start": start, "end": end}
                conflicts = validator.find_conflicts(proposed, existing)

                if validator.is_under_maintenance(target_pitch, day, blocks):
                    conflicts.append({"type": "MAINTENANCE",
                                      "pitch": target_pitch, "day": day})

                if conflicts:
                    return _conflict_result(
                        conflicts,
                        _find_alternatives(match["team_a"], match["team_b"],
                                           target_pitch, day, slot_start,
                                           pitches, existing, blocks),
                        target_pitch, day, slot_start
                    )

                con.execute(
                    """
                    UPDATE matches
                    SET match_day = ?, slot_start = ?,
                        pitch_id = (SELECT pitch_id FROM pitches
                                    WHERE pitch_name = ?)
                    WHERE match_id = ?
                    """,
                    (day, slot_start, target_pitch, match_id)
                )

                repo.write_audit(
                    con, actor_role, "RESCHEDULE_MATCH", "match", match_id,
                    f"{match['team_a']} vs {match['team_b']} moved from "
                    f"{_slot_label(match['match_day'], match['slot_start'])} "
                    f"to {target_pitch}, {_slot_label(day, slot_start)}"
                )

                return ToolResult.success(
                    "Match rescheduled successfully.",
                    {"match_id": match_id, "pitch": target_pitch,
                     "match_day": day, "slot_start": slot_start}
                )

    except sqlite3.Error as error:
        return ToolResult.failed(f"Database error: {error}")
