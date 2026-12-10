"""LLM extraction with the Gemini call mocked. No network, no API key."""
import pytest

from src.dialogue.manager import process_message
from src.dialogue.state import ConversationState
from src.nlu import extract as extract_module
from src.llm import client
from src.nlu.extract import LLMError, build_schema, extract_detailed, validate_call

SCHEDULE_TEXT = "Schedule Data Capitals vs Ops Royals on Day 5 at 10:00 in Delhi"


@pytest.fixture
def llm_mode(monkeypatch):
    monkeypatch.setenv("NLU_MODE", "llm")


def fake_llm(monkeypatch, name=None, args=None, error=None):
    calls = []

    def call(message, current_intent=None, last_entities=None):
        calls.append((message, current_intent, last_entities))
        if error:
            raise error
        return name, args or {}

    monkeypatch.setattr(extract_module, "call_llm", call)
    return calls


# --- successful call ----------------------------------------------------

def test_valid_llm_call_is_used(llm_mode, monkeypatch):
    fake_llm(monkeypatch, "SCHEDULE_MATCH", {
        "team_a": "data capitals", "team_b": "Ops Royals", "day": "Day 5",
        "start_time": "10:00", "pitch": "delhi"})

    intent, entities, source = extract_detailed("anything")

    assert source == "llm"
    assert intent == "SCHEDULE_MATCH"
    assert entities == {"team_a": "Data Capitals", "team_b": "Ops Royals",
                        "day": "Day 5", "start_time": "10:00",
                        "pitch": "Delhi"}


def test_score_arguments_become_score_dict(llm_mode, monkeypatch):
    fake_llm(monkeypatch, "RECORD_SCORE",
             {"match_id": 14.0, "team_a_score": 3, "team_b_score": 1})

    intent, entities, _ = extract_detailed("x")

    assert entities == {"match_id": 14,
                        "score": {"team_a_score": 3, "team_b_score": 1}}


def test_context_is_sent_to_the_llm(llm_mode, monkeypatch):
    calls = fake_llm(monkeypatch, "RECORD_SCORE",
                     {"match_id": 1, "team_a_score": 2, "team_b_score": 0})

    extract_detailed("record 2-0", "RECORD_SCORE", {"match_id": 1})

    assert calls == [("record 2-0", "RECORD_SCORE", {"match_id": 1})]


# --- fallback to rules --------------------------------------------------

@pytest.mark.parametrize("name,args,error", [
    (None, None, client.LLMUnavailable("model not loaded")),
    (None, None, LLMError("no function call")),
    ("DELETE_EVERYTHING", {}, None),
    ("UNKNOWN", {}, None),
    ("RECORD_SCORE", {"match_id": "fourteen"}, None),
    ("RECORD_SCORE", {"match_id": 1, "team_a_score": 2}, None),
    ("LIST_TEAM_MATCHES", {"team": "Team X"}, None),
    ("LIST_TEAM_MATCHES", {"team": "Math Titans", "colour": "red"}, None),
    ("CHECK_PITCH_AVAILABILITY", {"day": 12}, None),
])
def test_bad_llm_output_falls_back_to_rules(
        llm_mode, monkeypatch, name, args, error):
    fake_llm(monkeypatch, name, args, error)

    intent, entities, source = extract_detailed(SCHEDULE_TEXT)

    assert source == "rules"
    assert intent == "SCHEDULE_MATCH"
    assert entities["pitch"] == "Delhi"


def test_unavailable_model_falls_back_to_rules(llm_mode):
    # No MODEL_FILE is set, so the real client raises LLMUnavailable.
    _, _, source = extract_detailed(SCHEDULE_TEXT)

    assert source == "rules"


def test_rules_mode_never_calls_the_llm(monkeypatch):
    calls = fake_llm(monkeypatch, "VIEW_STANDINGS")

    _, _, source = extract_detailed("Show the table")

    assert source == "rules" and calls == []


def test_validate_rejects_unknown_function():
    with pytest.raises(LLMError):
        validate_call("NOPE", {})


# --- last_entities / "that match" --------------------------------------

def test_that_match_uses_last_entities():
    state = ConversationState()
    state.role = "administrator"

    process_message(state, SCHEDULE_TEXT)
    process_message(state, "yes")

    assert state.last_entities["match_id"] == 1

    result = process_message(state, "Record 2-1 for that match")

    assert result["status"] == "PENDING_CONFIRMATION"
    assert result["backend_request"]["entities"]["match_id"] == 1


def test_that_match_without_history_asks_for_the_id():
    state = ConversationState()
    state.role = "administrator"

    result = process_message(state, "Record 2-1 for that match")

    assert result["status"] == "needs_clarification"


def test_dialogue_works_with_llm_mode_and_llm_output(llm_mode, monkeypatch):
    fake_llm(monkeypatch, "VIEW_STANDINGS")
    state = ConversationState()

    result = process_message(state, "who is on top right now?")

    assert result["status"] == "SUCCESS"
    assert "Math Titans" in result["response"]


# --- the real call_llm, with the local client mocked ---------------------

def test_call_llm_sends_schema_and_context_and_returns_args(monkeypatch):
    seen = {}

    def chat_json(system, user, schema, max_tokens=0):
        seen.update(system=system, user=user, schema=schema)
        return {"intent": "RECORD_SCORE", "match_id": 4,
                "team_a_score": 2, "team_b_score": 0}

    monkeypatch.setattr(client, "chat_json", chat_json)

    name, args = extract_module.call_llm(
        "record 2-0 for that match", "RECORD_SCORE", {"match_id": 4})

    assert name == "RECORD_SCORE"
    assert args == {"match_id": 4, "team_a_score": 2, "team_b_score": 0}
    assert '"match_id": 4' in seen["user"] and "record 2-0" in seen["user"]
    assert seen["schema"] == build_schema()


def test_call_llm_without_intent_is_an_error(monkeypatch):
    monkeypatch.setattr(client, "chat_json", lambda *a, **k: {"team": "x"})

    with pytest.raises(LLMError):
        extract_module.call_llm("hello")


def test_schema_limits_names_and_intents():
    schema = build_schema()

    assert "UNKNOWN" in schema["properties"]["intent"]["enum"]
    assert "SCHEDULE_MATCH" in schema["properties"]["intent"]["enum"]
    assert "Delhi" in schema["properties"]["pitch"]["enum"]
    assert "Math Titans" in schema["properties"]["team"]["enum"]
    assert schema["properties"]["match_id"]["type"] == "integer"
    assert schema["required"] == ["intent"]
