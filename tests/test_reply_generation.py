"""LLM reply generation and the reply guard. The Gemini call is mocked."""
import pytest

from src.dialogue.manager import process_message
from src.dialogue.state import ConversationState
from src.response import generate
from src.response.generate import generate_reply
from src.response.guard import check_reply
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


# --- guard: status wording ---------------------------------------------

def test_guard_accepts_faithful_failure_reply():
    assert check_reply(GOOD_CONFLICT_REPLY, conflict()) == []


def test_guard_rejects_failure_described_as_success():
    reply = "Done! The match has been scheduled successfully on Day 5 at 10:00."

    assert check_reply(reply, conflict())


def test_guard_rejects_success_described_as_failure():
    result = ToolResult.success("Score recorded successfully.", {"match_id": 3})

    assert check_reply("Sorry, recording the score failed for match 3.", result)
    assert check_reply("The score for match 3 is recorded.", result) == []


def test_guard_pending_must_ask_for_confirmation():
    result = ToolResult(Status.PENDING_CONFIRMATION, "Schedule match 3", None)

    assert check_reply("Match 3 has been scheduled.", result)
    assert check_reply("Please confirm: schedule match 3?", result) == []


def test_guard_simulated_must_say_nothing_changed():
    result = ToolResult(Status.SIMULATED, "Would schedule match 3", None)

    assert check_reply("Match 3 is booked.", result)
    assert check_reply("Preview only, nothing was changed for match 3.",
                       result) == []


def test_guard_rejects_empty_reply():
    assert check_reply("  ", conflict())


# --- guard: facts -------------------------------------------------------

def test_guard_rejects_invented_numbers():
    reply = GOOD_CONFLICT_REPLY.replace("Day 5 at 10:00 by", "Day 7 at 10:00 by")
    assert check_reply(reply, conflict())

    reply = GOOD_CONFLICT_REPLY.replace("match 1", "match 9")
    assert check_reply(reply, conflict())


def test_guard_rejects_invented_score():
    result = ToolResult.success("Score recorded successfully.",
                                {"match_id": 3, "team_a_score": 3,
                                 "team_b_score": 1})

    assert check_reply("Recorded 3-1 for match 3.", result) == []
    assert check_reply("Recorded 3-2 for match 3.", result)


def test_guard_rejects_invented_team_or_pitch():
    result = ToolResult.success("Found 1 scheduled matches.", {"matches": [
        {"match_id": 1, "team_a": "Math Titans", "team_b": "Ops Royals",
         "pitch": "Delhi", "match_day": 5, "slot_start": "10:00"}]})

    assert check_reply("Math Titans play Ops Royals in Delhi.", result) == []
    assert check_reply("Math Titans play Data Capitals in Delhi.", result)
    assert check_reply("Math Titans play Ops Royals in Mumbai.", result)


def test_guard_requires_every_alternative_unchanged():
    one_missing = ("Delhi is booked on Day 5 at 10:00 by match 1. "
                   "Try Mumbai on Day 5 at 10:00.")
    altered = GOOD_CONFLICT_REPLY.replace("12:00", "12:30")

    assert check_reply(one_missing, conflict())
    assert check_reply(altered, conflict())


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
                                   generate.ReplyError("no key")])
def test_api_failure_uses_template(llm_replies, monkeypatch, error):
    fake_reply(monkeypatch, error=error)

    _, source = generate_reply("SCHEDULE_MATCH", conflict(), "msg")

    assert source == "template"


def test_missing_key_uses_template(llm_replies, monkeypatch):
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
from src.response.guard import check_prompt

CONFIRM_FACTS = {"action": "Schedule Data Capitals vs Ops Royals at Delhi "
                           "on Day 5 at 10:00"}


def test_prompt_guard_confirmation_must_repeat_every_detail():
    good = ("Shall I book Data Capitals against Ops Royals in Delhi on "
            "Day 5 at 10:00? Reply yes to confirm.")

    assert check_prompt(good, "confirm", CONFIRM_FACTS) == []
    assert check_prompt(good.replace("10:00", "11:00"), "confirm", CONFIRM_FACTS)
    assert check_prompt(good.replace("Delhi", "Mumbai"), "confirm", CONFIRM_FACTS)
    assert check_prompt("Book it on Day 5 at 10:00? Reply yes.", "confirm",
                        CONFIRM_FACTS)  # teams and pitch left out


def test_prompt_guard_rejects_success_claims_and_invented_facts():
    assert check_prompt("Great, the match has been scheduled!", "clarify",
                        {"asking_for": "pitch"})
    assert check_prompt("Which pitch for Day 9?", "clarify",
                        {"asking_for": "pitch", "already_known": {"day": "Day 5"}})
    assert check_prompt("Which pitch would you like?", "clarify",
                        {"asking_for": "pitch"}) == []


def test_prompt_guard_clarification_must_ask_a_question():
    assert check_prompt("Tell me the pitch.", "clarify", {"asking_for": "pitch"})


def test_prompt_guard_cancel_and_unknown():
    assert check_prompt("Cancelled, nothing was changed.", "cancel", {}) == []
    assert check_prompt("Okay.", "cancel", {})
    assert check_prompt("Hello! I can show the standings.", "unknown",
                        {"capabilities": ["show the standings"]}) == []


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
