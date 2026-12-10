"""The reply guard: what it accepts and what it rejects."""
from src.response.guard import check_prompt, check_reply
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



# --- prompts: clarify, confirm, cancel, unknown -----------------------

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
