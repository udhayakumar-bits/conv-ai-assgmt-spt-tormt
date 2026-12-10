"""LLM reply generation and the reply guard. The Gemini call is mocked."""
import pytest

from src.dialogue.manager import process_message
from src.dialogue.state import ConversationState
from src.response import generate
from src.response.generate import generate_reply
from src.tools.types import Status, ToolResult

ALTERNATIVES = [
    {"pitch": "Mumbai", "day": 5, "slot_start": "10:00"},
    {"pitch": "Delhi", "day": 5, "slot_start": "12:00"},
]


def conflict():
    return ToolResult.failed(
        "Delhi on Day 5 at 10:00 has scheduling conflicts.",
        {"conflicts": [{"type": "PITCH_CONFLICT", "pitch": "Delhi",
                        "conflicting_match_id": 1}],
         "alternatives": ALTERNATIVES})


GOOD_CONFLICT_REPLY = (
    "Delhi is already booked on Day 5 at 10:00 by match 1. "
    "You could try Mumbai on Day 5 at 10:00, or Delhi on Day 5 at 12:00."
)


# --- generate_reply -----------------------------------------------------

def fake_reply(monkeypatch, text=None, error=None):
    calls = []

    def call(user_message, intent, result):
        calls.append((user_message, intent, result))
        if error:
            raise error
        return text

    monkeypatch.setattr(generate, "call_llm_reply", call)
    return calls


@pytest.fixture
def llm_replies(monkeypatch):
    monkeypatch.setenv("RESPONSE_MODE", "llm")


def test_template_mode_never_calls_the_llm(monkeypatch):
    calls = fake_reply(monkeypatch, GOOD_CONFLICT_REPLY)

    reply, source = generate_reply("SCHEDULE_MATCH", conflict(), "msg")

    assert source == "template" and calls == []
    assert "Alternatives" in reply


def test_guarded_llm_reply_is_used(llm_replies, monkeypatch):
    calls = fake_reply(monkeypatch, GOOD_CONFLICT_REPLY)

    reply, source = generate_reply("SCHEDULE_MATCH", conflict(), "msg")

    assert (reply, source) == (GOOD_CONFLICT_REPLY, "llm")
    assert calls[0][1] == "SCHEDULE_MATCH"


def test_guard_failure_uses_template(llm_replies, monkeypatch):
    fake_reply(monkeypatch, "All done, the match has been scheduled!")

    reply, source = generate_reply("SCHEDULE_MATCH", conflict(), "msg")

    assert source == "template"
    assert "scheduled successfully" not in reply.lower()


@pytest.mark.parametrize("error", [TimeoutError("timed out"),
                                   generate.ReplyError("no model")])
def test_api_failure_uses_template(llm_replies, monkeypatch, error):
    fake_reply(monkeypatch, error=error)

    _, source = generate_reply("SCHEDULE_MATCH", conflict(), "msg")

    assert source == "template"


def test_unavailable_model_uses_template(llm_replies):
    _, source = generate_reply("SCHEDULE_MATCH", conflict(), "msg")

    assert source == "template"


# --- through the dialogue ----------------------------------------------

def test_dialogue_reports_reply_source(llm_replies, monkeypatch):
    state = ConversationState()
    state.role = "spectator"
    fake_reply(monkeypatch, "Here is the table: Math Titans lead with 0 points.")

    result = process_message(state, "Show the table")

    assert result["reply_source"] == "llm"
    assert result["response"].startswith("Here is the table")


def test_dialogue_falls_back_when_guard_rejects(llm_replies, monkeypatch):
    state = ConversationState()
    state.role = "spectator"
    fake_reply(monkeypatch, "Python Challengers lead with 99 points.")

    result = process_message(state, "Show the table")

    assert result["reply_source"] == "template"
    assert "| 1 |" in result["response"]


# --- prompts: clarify, confirm, cancel, unknown --------------------------

from src.response.generate import generate_prompt

def fake_prompt(monkeypatch, text=None, error=None):
    calls = []

    def call(kind, facts, user_message):
        calls.append((kind, facts, user_message))
        if error:
            raise error
        return text

    monkeypatch.setattr(generate, "call_llm_prompt", call)
    return calls


def test_prompt_template_mode_never_calls_the_llm(monkeypatch):
    calls = fake_prompt(monkeypatch, "Hi!")

    assert generate_prompt("unknown", {}, "fixed", "hi") == ("fixed", "template")
    assert calls == []


def test_prompt_llm_text_used_and_falls_back(llm_replies, monkeypatch):
    fake_prompt(monkeypatch, "Hi! I can show the standings.")
    assert generate_prompt("unknown", {"capabilities": ["show the standings"]},
                           "fixed", "hi") == ("Hi! I can show the standings.", "llm")

    fake_prompt(monkeypatch, "Done, scheduled successfully!")
    assert generate_prompt("unknown", {}, "fixed", "hi") == ("fixed", "template")

    fake_prompt(monkeypatch, error=TimeoutError("timed out"))
    assert generate_prompt("unknown", {}, "fixed", "hi") == ("fixed", "template")


def test_dialogue_uses_natural_prompts_for_clarify_confirm_cancel(
        llm_replies, monkeypatch):
    seen = []

    def call(kind, facts, user_message):
        seen.append(kind)
        return {
            "clarify": "Which pitch would you like for that match?",
            "confirm": "Shall I book Data Capitals vs Ops Royals at Delhi on "
                       "Day 5 at 10:00? Reply yes to confirm.",
            "cancel": "No problem, I have cancelled it and nothing changed.",
            "unknown": "Hello! I can show the standings.",
        }[kind]

    monkeypatch.setattr(generate, "call_llm_prompt", call)
    state = ConversationState()
    state.role = "administrator"

    ask = process_message(state, "Schedule Data Capitals vs Ops Royals on Day 5 at 10:00")
    confirm = process_message(state, "Delhi")
    cancel = process_message(state, "no")
    hello = process_message(state, "hello")

    assert ask["response"].startswith("Which pitch would you like")
    assert confirm["status"] == "PENDING_CONFIRMATION"
    assert confirm["response"].startswith("Shall I book")
    assert cancel["reply_source"] == "llm" and "cancelled" in cancel["response"]
    assert hello["response"].startswith("Hello")
    assert seen == ["clarify", "confirm", "cancel", "unknown"]


def test_dialogue_keeps_fixed_text_when_prompt_is_unfaithful(
        llm_replies, monkeypatch):
    monkeypatch.setattr(generate, "call_llm_prompt",
                        lambda *a: "Shall I book it on Day 6 at 10:00? Reply yes.")
    state = ConversationState()
    state.role = "administrator"

    result = process_message(
        state, "Schedule Data Capitals vs Ops Royals on Day 5 at 10:00 in Delhi")

    assert result["reply_source"] == "template"
    assert "Day 5 at 10:00" in result["response"]
