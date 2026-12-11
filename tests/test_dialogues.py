from datetime import date

from src.dialogue.manager import get_missing_entities, process_message
from src.dialogue.state import ConversationState
from src.nlu.preprocess import normalize_date, normalize_slot, to_day_number
from src.nlu.rules import extract_entities, identify_intent
from src.response.formatter import format_result
from src.tools.types import ToolResult
from src.tools.validator import START_DATE


def chat(messages, role="administrator"):
    state = ConversationState()
    state.role = role
    result = None
    for message in messages:
        result = process_message(state, message)
    return state, result


# --- NLU ---------------------------------------------------------------

def test_schedule_intent():
    assert identify_intent(
        "Schedule Data Capitals vs Ops Royals on Day 5 at 10:00 in Delhi"
    ) == "SCHEDULE_MATCH"


def test_reschedule_is_not_schedule():
    assert identify_intent("Move the Vision Indians match on Day 8 to Day 9") \
        == "RESCHEDULE_MATCH"


def test_each_use_case_intent():
    assert identify_intent("Show me all matches for Math Titans") == "LIST_TEAM_MATCHES"
    assert identify_intent("Which pitches are free on Day 12?") == "CHECK_PITCH_AVAILABILITY"
    assert identify_intent("Record 3-1 for match 14") == "RECORD_SCORE"
    assert identify_intent("Raise a dispute on match 14") == "RAISE_DISPUTE"
    assert identify_intent("Resolve the dispute on match 14") == "RESOLVE_DISPUTE"
    assert identify_intent("Show the table") == "VIEW_STANDINGS"
    assert identify_intent("tell me a joke") == "UNKNOWN"


def test_entity_extraction():
    result = extract_entities(
        "Schedule Data Capitals vs Ops Royals on Day 5 at 10:00 in Delhi"
    )

    assert result["team_a"] == "Data Capitals"
    assert result["team_b"] == "Ops Royals"
    assert result["pitch"] == "Delhi"
    assert result["day"] == "Day 5"
    assert result["start_time"] == "10:00"
    assert "score" not in result  # 10:00 is a time, not a score


def test_score_and_match_id():
    result = extract_entities("Record 3-1 for match 14")

    assert result["match_id"] == 14
    assert result["score"] == {"team_a_score": 3, "team_b_score": 1}


def test_reschedule_days():
    result = extract_entities(
        "Move the Vision Indians match on Day 8 to Day 9", "RESCHEDULE_MATCH"
    )

    assert (result["team"], result["day"], result["new_day"]) == \
        ("Vision Indians", "Day 8", "Day 9")


# --- date normalisation -------------------------------------------------

def test_day_number_conversion():
    assert to_day_number("Day 12", START_DATE) == 12
    assert to_day_number(START_DATE.isoformat(), START_DATE) == 1
    assert to_day_number("tomorrow", START_DATE, START_DATE) == 2
    assert to_day_number("invalid date", START_DATE) is None


def test_month_name_date_normalization():
    result = normalize_date("15 December", date(2026, 12, 8))

    assert (result.month, result.day) == (12, 15)


def test_slot_normalisation():
    assert normalize_slot("Day 5", "10 AM", START_DATE) == (5, "10:00")
    assert normalize_slot("invalid", "invalid", START_DATE) is None


# --- slot filling and dialogue -----------------------------------------

def test_missing_entities():
    missing = get_missing_entities(
        "SCHEDULE_MATCH", {"team_a": "Math Titans", "team_b": "Ops Royals"}
    )

    assert missing == ["day", "start_time", "pitch"]


def test_multi_turn_slot_filling_then_confirmation():
    state, result = chat([
        "Schedule a match",
        "Data Capitals",
        "Ops Royals",
        "Day 5",
        "10 AM",
        "Delhi",
    ])

    assert result["status"] == "PENDING_CONFIRMATION"
    assert result["backend_request"]["entities"]["slot_start"] == "10:00"

    result = process_message(state, "yes")

    assert result["status"] == "SUCCESS"
    assert "scheduled" in result["response"].lower()


def test_write_needs_explicit_yes_and_can_be_cancelled():
    state, result = chat([
        "Schedule Data Capitals vs Ops Royals on Day 5 at 10:00 in Delhi",
        "no",
    ])

    assert result["status"] == "cancelled"

    _, listing = chat(["Show me all matches for Data Capitals"])
    assert "Found 0" in listing["response"]


def test_conflict_reply_never_claims_success():
    chat(["Schedule Data Capitals vs Ops Royals on Day 5 at 10:00 in Delhi", "yes"])

    _, result = chat([
        "Schedule Math Titans vs Audio Risers on Day 5 at 10:00 in Delhi",
        "yes",
    ])

    assert result["status"] == "FAILED"
    assert "scheduled successfully" not in result["response"].lower()
    assert "Alternatives" in result["response"]


def test_spectator_cannot_write():
    _, result = chat([
        "Schedule Data Capitals vs Ops Royals on Day 5 at 10:00 in Delhi",
        "yes",
    ], role="spectator")

    assert result["status"] == "FAILED"


def test_standings_and_pitch_availability_run_immediately():
    _, table = chat(["Show the table"], role="spectator")
    _, free = chat(["Which pitches are free on Day 12?"], role="spectator")

    assert table["status"] == "SUCCESS" and "Math Titans" in table["response"]
    assert free["status"] == "SUCCESS" and "Delhi" in free["response"]


def test_record_score_flow():
    chat(["Schedule Data Capitals vs Ops Royals on Day 5 at 10:00 in Delhi", "yes"])

    state, result = chat(["Record 3-1 for match 1", "yes"])

    assert result["status"] == "SUCCESS"


def test_unknown_message():
    _, result = chat(["blah blah"])

    assert result["status"] == "unknown"


# --- formatter ----------------------------------------------------------

def test_formatter_matches_status():
    ok = format_result("X", ToolResult.success("Match scheduled successfully."))
    bad = format_result("X", ToolResult.failed("Delhi is already booked."))

    assert "✅" in ok and "Match scheduled successfully" in ok
    assert "❌" in bad and "Delhi is already booked" in bad


def test_list_teams_intent():
    assert identify_intent("Give me the list of teams") == "LIST_TEAMS"
    assert identify_intent("Show me matches for Math Titans") == "LIST_TEAM_MATCHES"
