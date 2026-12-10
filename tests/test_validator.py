import pytest

from src.db import repo
from src.tools import scheduling, validator
from src.tools.types import Status


def slot(day, start="10:00"):
    return validator.slot_bounds(day, start)


def booked(match_id, team_a, team_b, pitch, day, start="10:00"):
    s, e = slot(day, start)
    return {"match_id": match_id, "team_a": team_a, "team_b": team_b,
            "pitch": pitch, "start": s, "end": e}


def book(team_a="Math Titans", team_b="Ops Royals", pitch="Delhi",
         day=5, start="10:00", role="administrator"):
    return scheduling.schedule_match(team_a, team_b, pitch, day, start,
                                     actor_role=role)


# --- overlap and conflict detection -------------------------------------

def test_overlapping_slots():
    s1, e1 = slot(5, "10:00")
    s2, e2 = slot(5, "11:00")
    assert validator.has_time_conflict(s1, e1, s2, e2)


def test_non_overlapping_slots():
    s1, e1 = slot(5, "10:00")
    s2, e2 = slot(5, "12:00")
    assert not validator.has_time_conflict(s1, e1, s2, e2)


def test_same_time_on_different_days_does_not_overlap():
    s1, e1 = slot(5)
    s2, e2 = slot(6)
    assert not validator.has_time_conflict(s1, e1, s2, e2)


def test_buffer_time_conflict():
    s1, e1 = slot(5, "10:00")
    s2, e2 = slot(5, "12:10")
    assert validator.has_time_conflict(s1, e1, s2, e2, buffer=15)


def test_exact_buffer_boundary_no_conflict():
    s1, e1 = slot(5, "10:00")
    s2, e2 = slot(5, "12:15")
    assert not validator.has_time_conflict(s1, e1, s2, e2, buffer=15)


def test_team_conflict():
    new = booked(0, "Math Titans", "Data Capitals", "Chennai", 5, "11:00")
    existing = [booked(101, "Math Titans", "Ops Royals", "Delhi", 5)]

    conflicts = validator.find_conflicts(new, existing)

    assert conflicts == [{"type": "TEAM_CONFLICT", "team": "Math Titans",
                          "conflicting_match_id": 101}]


def test_pitch_conflict():
    new = booked(0, "Data Capitals", "Audio Risers", "Delhi", 5, "11:00")
    existing = [booked(101, "Math Titans", "Ops Royals", "Delhi", 5)]

    assert validator.find_conflicts(new, existing)[0]["type"] == "PITCH_CONFLICT"


def test_no_conflict_for_different_teams_and_pitch():
    new = booked(0, "Data Capitals", "Audio Risers", "Chennai", 5, "11:00")
    existing = [booked(101, "Math Titans", "Ops Royals", "Delhi", 5)]

    assert validator.find_conflicts(new, existing) == []


def test_cancelled_match_is_ignored():
    new = booked(0, "Math Titans", "Data Capitals", "Delhi", 5)
    existing = [{**booked(101, "Math Titans", "Ops Royals", "Delhi", 5),
                 "status": "CANCELLED"}]

    assert validator.find_conflicts(new, existing) == []


def test_team_and_pitch_availability():
    s, e = slot(5)
    existing = [booked(101, "Math Titans", "Ops Royals", "Delhi", 5)]

    assert not validator.check_team_availability("Math Titans", s, e, existing)
    assert validator.check_team_availability("Data Capitals", s, e, existing)
    assert not validator.check_pitch_availability("Delhi", s, e, existing)
    assert validator.check_pitch_availability("Chennai", s, e, existing)


# --- validation rules ---------------------------------------------------

def test_day_must_be_within_1_to_60():
    assert validator.validate_day(1) is None
    assert validator.validate_day(60) is None
    assert validator.validate_day(0).status == Status.FAILED
    assert validator.validate_day(61).status == Status.FAILED


def test_invalid_time_format():
    assert validator.validate_slot(5, "tomorrow").status == Status.FAILED
    assert validator.validate_slot(5, "25:00").status == Status.FAILED


def test_slot_must_finish_before_midnight():
    assert validator.validate_slot(5, "23:00").status == Status.FAILED


def test_role_permissions():
    assert validator.check_role("administrator", "resolve_dispute") is None
    assert validator.check_role("captain", "resolve_dispute").status == Status.FAILED
    assert validator.check_role("spectator", "schedule").status == Status.FAILED
    assert validator.check_role("spectator", "read") is None


# --- schedule_match -----------------------------------------------------

def test_successful_match_scheduling():
    result = book()

    assert result.status == Status.SUCCESS
    assert result.data["match_id"] == 1
    assert len(repo.get_matches()) == 1


def test_scheduling_writes_audit_entry():
    book()

    with repo.get_connection() as con:
        rows = con.execute("SELECT action, actor_role FROM audit_log").fetchall()

    assert [tuple(r) for r in rows] == [("SCHEDULE_MATCH", "administrator")]


def test_unregistered_team():
    result = book(team_a="Team X")
    assert result.status == Status.FAILED
    assert "not registered" in result.message


def test_unregistered_pitch():
    assert book(pitch="Pune").status == Status.FAILED


def test_same_team_cannot_play_itself():
    assert book(team_b="Math Titans").status == Status.FAILED


def test_day_outside_tournament():
    assert book(day=61).status == Status.FAILED
    assert repo.get_matches() == []


def test_spectator_cannot_schedule():
    assert book(role="spectator").status == Status.FAILED
    assert repo.get_matches() == []


def test_team_scheduling_conflict():
    book()

    result = book(team_b="Data Capitals", pitch="Chennai", start="11:00")

    assert result.status == Status.FAILED
    assert result.data["conflicts"][0]["type"] == "TEAM_CONFLICT"


def test_pitch_scheduling_conflict_offers_up_to_three_alternatives():
    book()

    result = book(team_a="Data Capitals", team_b="Audio Risers", start="11:00")

    assert result.status == Status.FAILED
    assert result.data["conflicts"][0]["type"] == "PITCH_CONFLICT"
    assert 1 <= len(result.data["alternatives"]) <= 3


def test_back_to_back_slots_do_not_conflict():
    book()
    assert book(start="12:00").status == Status.SUCCESS


def test_maintenance_block_prevents_booking():
    with repo.get_connection() as con:
        con.execute("INSERT INTO maintenance_blocks(pitch_id, match_day, reason)"
                    " VALUES (3, 5, 'repair')")

    result = book()

    assert result.status == Status.FAILED
    assert result.data["conflicts"][0]["type"] == "MAINTENANCE"


# --- reschedule ---------------------------------------------------------

def test_reschedule_match():
    match_id = book().data["match_id"]

    result = scheduling.reschedule_match(match_id, 6, "10:00")

    assert result.status == Status.SUCCESS
    assert repo.get_matches()[0]["match_day"] == 6


def test_reschedule_conflict_leaves_match_unchanged():
    first = book().data["match_id"]
    book(team_a="Data Capitals", team_b="Audio Risers", day=6)

    result = scheduling.reschedule_match(first, 6, "10:00", pitch="Delhi")

    assert result.status == Status.FAILED
    assert repo.get_matches()[0]["match_day"] == 5


def test_reschedule_unknown_match():
    assert scheduling.reschedule_match(99, 6, "10:00").status == Status.FAILED


# --- UC1 / UC2 ----------------------------------------------------------

def test_get_team_schedule():
    book()
    book(team_a="Data Capitals", team_b="Audio Risers", pitch="Chennai")

    result = scheduling.get_schedule(team_name="Math Titans")

    assert result.data["count"] == 1


def test_get_schedule_by_day():
    book(day=5)
    book(team_a="Data Capitals", team_b="Audio Risers", day=6)

    assert scheduling.get_schedule(day=6).data["count"] == 1


def test_get_schedule_unknown_team():
    assert scheduling.get_schedule(team_name="Nobody").status == Status.FAILED


def test_pitch_availability_excludes_booked_slot():
    book()

    free = scheduling.pitch_availability(5).data["pitches"]

    assert "10:00" not in free["Delhi"]
    assert "10:00" in free["Chennai"]


def test_pitch_availability_maintenance_blocks_whole_day():
    with repo.get_connection() as con:
        con.execute("INSERT INTO maintenance_blocks(pitch_id, match_day)"
                    " VALUES (3, 5)")

    assert scheduling.pitch_availability(5).data["pitches"]["Delhi"] == []


def test_pitch_availability_rejects_bad_day():
    assert scheduling.pitch_availability(75).status == Status.FAILED
