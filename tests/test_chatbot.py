from datetime import date, timedelta
from src.chatbot.date_normalizer import normalize_datetime
from src.chatbot.intent_handler import identify_intent
from src.chatbot.entity_extraction import extract_entities
from src.chatbot.conversation_state import ConversationState
from src.chatbot.response_generator import (
    get_missing_entities,
    generate_backend_response
)
from src.chatbot.orchestrator import process_message


# Test 1: Intent recognition
def test_schedule_intent():
    assert identify_intent(
        "Schedule a match between Team A and Team B"
    ) == "SCHEDULE_MATCH"


# Test 2: Entity extraction
def test_entity_extraction():
    result = extract_entities(
        "Schedule a match between Team A and Team B "
        "tomorrow at 10 AM on Ground 1"
    )

    assert result["team_a"] == "Team A"
    assert result["team_b"] == "Team B"
    assert result["ground"] == "Ground 1"
    assert result["date"] == "tomorrow"
    assert result["start_time"] == "10 AM"


# Test 3: Missing information detection
def test_missing_entities():
    entities = {
        "team_a": "Team A",
        "team_b": "Team B"
    }

    missing = get_missing_entities(
        "SCHEDULE_MATCH",
        entities
    )

    assert missing == ["date", "start_time", "ground"]


# Test 4: Multi-turn conversation
def test_multi_turn_conversation():
    state = ConversationState()

    messages = [
        "Schedule a match between Team A and Team B",
        "Tomorrow",
        "10 AM",
        "Ground 1"
    ]

    result = None

    for message in messages:
        result = process_message(state, message)

    assert result["status"] == "ready_for_backend"
    assert result["backend_request"]["intent"] == "SCHEDULE_MATCH"
    assert result["backend_request"]["entities"]["ground"] == "Ground 1"


# Test 5: Backend success response
def test_backend_success_response():
    result = generate_backend_response({
        "status": "success",
        "message": "Match scheduled successfully."
    })

    assert "Match scheduled successfully" in result


# Test 6: Backend conflict response
def test_backend_conflict_response():
    result = generate_backend_response({
        "status": "conflict",
        "message": "Ground 1 is already booked."
    })

    assert "Ground 1 is already booked" in result

# Test 7: Date and time normalization in a single message
def test_date_time_normalization_single_message():
    state = ConversationState()

    result = process_message(
        state,
        "Schedule a match between Team A and Team B "
        "tomorrow at 10 AM on Ground 1"
    )

    entities = result["backend_request"]["entities"]

    expected_datetime = normalize_datetime(
        "tomorrow",
        "10 AM"
    )

    assert entities["normalized_start_time"] == expected_datetime


# Test 8: Date and time normalization across multiple messages
def test_date_time_normalization_multi_turn():
    state = ConversationState()

    messages = [
        "Schedule a match between Team A and Team B",
        "Tomorrow",
        "10 AM",
        "Ground 1"
    ]

    result = None

    for message in messages:
        result = process_message(state, message)

    entities = result["backend_request"]["entities"]

    expected_datetime = normalize_datetime(
        "tomorrow",
        "10 AM"
    )

    assert entities["normalized_start_time"] == expected_datetime


# Test 9: Month-name date normalization
def test_month_name_date_normalization():
    result = normalize_datetime(
        "15 December",
        "10 AM",
        date(2026, 12, 8)
    )

    assert result.year == 2026
    assert result.month == 12
    assert result.day == 15
    assert result.hour == 10


# Test 10: Invalid date and time handling
def test_invalid_date_time_normalization():
    result = normalize_datetime(
        "invalid date",
        "invalid time"
    )

    assert result is None