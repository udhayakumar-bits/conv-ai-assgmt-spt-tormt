"""
Reply guard.

Checks a reply written by the LLM against the ToolResult it was written
from: the wording must match the status, and every number, date, time,
ID, team, pitch, score and alternative in the reply must come from the
result. An empty list of problems means the reply may be shown.
"""

import json
import re

from src.db.repo import PITCHES, TEAMS
from src.tools.types import Status, ToolResult

MAX_REPLY_CHARS = 2000

# Phrases that claim an action happened.
SUCCESS_CLAIM = re.compile(
    r"\b(successfully|has been (?:scheduled|rescheduled|recorded|raised|"
    r"resolved|moved|booked|confirmed|finalized)|is confirmed|all set)\b",
    re.IGNORECASE
)

# Phrases that claim an action did not happen.
FAILURE_CLAIM = re.compile(
    r"\b(failed|unable|could not|couldn't|cannot be|not possible|error)\b",
    re.IGNORECASE
)

DIGITS = re.compile(r"\d+")


def _facts_text(result: ToolResult) -> str:
    """Everything the reply is allowed to quote, as one string."""
    return result.message + " " + json.dumps(result.data, default=str)


def _alternatives(result: ToolResult) -> list[dict]:
    if isinstance(result.data, dict):
        return result.data.get("alternatives", []) or []
    return []


def _names_in(text: str, names: list[str]) -> set[str]:
    return {
        name for name in names
        if re.search(r"\b" + re.escape(name) + r"\b", text, re.IGNORECASE)
    }


def check_reply(reply: str, result: ToolResult) -> list[str]:
    """Return the problems found in the reply (empty list = passes)."""

    problems = []

    if not reply or not reply.strip():
        return ["the reply is empty"]

    if len(reply) > MAX_REPLY_CHARS:
        problems.append("the reply is too long")

    # --- status wording ------------------------------------------------

    claims_success = SUCCESS_CLAIM.search(reply) is not None

    if result.status == Status.SUCCESS:
        if FAILURE_CLAIM.search(reply):
            problems.append("a successful result is described as a failure")

    elif claims_success:
        problems.append(
            f"a {result.status.value} result is described as a success"
        )

    if result.status == Status.PENDING_CONFIRMATION:
        if not re.search(r"\bconfirm|\byes\b", reply, re.IGNORECASE):
            problems.append("the reply does not ask for confirmation")

    if result.status == Status.SIMULATED:
        if not re.search(r"simulat|preview|nothing was", reply, re.IGNORECASE):
            problems.append("the reply does not say nothing was changed")

    # --- facts ---------------------------------------------------------

    facts = _facts_text(result)

    # Counts such as "3 alternatives" or "5 matches" are allowed.
    allowed_numbers = set(DIGITS.findall(facts))
    allowed_numbers.add(str(len(_alternatives(result))))
    if isinstance(result.data, dict):
        allowed_numbers.update(
            str(len(v)) for v in result.data.values() if isinstance(v, list)
        )
    elif isinstance(result.data, list):
        allowed_numbers.add(str(len(result.data)))

    invented = set(DIGITS.findall(reply)) - allowed_numbers

    if invented:
        problems.append(
            "numbers not in the tool result: " + ", ".join(sorted(invented))
        )

    invented_names = (
        _names_in(reply, TEAMS + PITCHES) - _names_in(facts, TEAMS + PITCHES)
    )

    if invented_names:
        problems.append(
            "names not in the tool result: " + ", ".join(sorted(invented_names))
        )

    # --- alternatives: every one must be offered, exactly as given -----

    for alt in _alternatives(result):
        day_ok = re.search(rf"\bDay\s*{alt['day']}\b", reply, re.IGNORECASE)
        pitch_ok = re.search(
            r"\b" + re.escape(alt["pitch"]) + r"\b", reply, re.IGNORECASE
        )
        slot_ok = alt["slot_start"] in reply

        if not (day_ok and pitch_ok and slot_ok):
            problems.append(
                f"alternative {alt['pitch']}, Day {alt['day']} at "
                f"{alt['slot_start']} is missing or altered"
            )

    return problems


# --------------------------------
# Prompts (clarify, confirm, cancel, unknown)
# --------------------------------

MAX_PROMPT_CHARS = 700


def check_prompt(reply: str, kind: str, facts: dict) -> list[str]:
    """
    Check an LLM-worded prompt against the facts it was written from.

    kind: "clarify", "confirm", "remind", "cancel" or "unknown".
    No prompt may claim an action happened, and no number, team or pitch
    may appear that is not in the facts. A confirmation must also repeat
    every detail of the action so the user confirms the right thing.
    """

    if not reply or not reply.strip():
        return ["the reply is empty"]

    problems = []

    if len(reply) > MAX_PROMPT_CHARS:
        problems.append("the reply is too long")

    if SUCCESS_CLAIM.search(reply):
        problems.append("a prompt claims that an action happened")

    facts_text = json.dumps(facts, default=str)

    invented = set(DIGITS.findall(reply)) - set(DIGITS.findall(facts_text))
    if invented:
        problems.append(
            "numbers not in the facts: " + ", ".join(sorted(invented))
        )

    invented_names = (
        _names_in(reply, TEAMS + PITCHES) - _names_in(facts_text, TEAMS + PITCHES)
    )
    if invented_names:
        problems.append(
            "names not in the facts: " + ", ".join(sorted(invented_names))
        )

    if kind == "clarify" and "?" not in reply:
        problems.append("the reply does not ask a question")

    if kind == "cancel" and not re.search(
            r"cancel|nothing|not changed|no change", reply, re.IGNORECASE):
        problems.append("the reply does not say nothing was changed")

    if kind in ("confirm", "remind"):
        if not re.search(r"\byes\b", reply, re.IGNORECASE):
            problems.append("the reply does not ask the user to say yes")

        action = str(facts.get("action", ""))

        missing = set(DIGITS.findall(action)) - set(DIGITS.findall(reply))
        if missing:
            problems.append(
                "details missing from the confirmation: "
                + ", ".join(sorted(missing))
            )

        missing_names = (
            _names_in(action, TEAMS + PITCHES) - _names_in(reply, TEAMS + PITCHES)
        )
        if missing_names:
            problems.append(
                "names missing from the confirmation: "
                + ", ".join(sorted(missing_names))
            )

    return problems
