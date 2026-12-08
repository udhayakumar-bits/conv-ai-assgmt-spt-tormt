from src.chatbot.intent_handler import detect_intent
from src.chatbot.entity_extraction import extract_entities
from src.chatbot.response_generator import ask_for_missing_information
from src.chatbot.conversation_state import ConversationState

def test_schedule_intent():
    assert detect_intent("Please schedule Team A vs Team B") == "SCHEDULE_MATCH"
def test_standings_intent():
    assert detect_intent("Show the points table") == "VIEW_STANDINGS"
def test_entity_extraction():
    e = extract_entities("Schedule Team A vs Team B tomorrow at 10 AM at Ground 1")
    assert e["team_a"] == "Team A" and e["team_b"] == "Team B"
    assert e["start_time"] == "10:00" and e["ground_name"] == "Ground 1"
    assert "date" in e
def test_missing_information():
    assert "team_b" in ask_for_missing_information("SCHEDULE_MATCH", {"team_a":"Team A"})
def test_conversation_context():
    s = ConversationState()
    s.update(intent="SCHEDULE_MATCH", entities={"team_a":"Team A"})
    s.update(entities={"team_b":"Team B"})
    assert s.entities == {"team_a":"Team A", "team_b":"Team B"}
