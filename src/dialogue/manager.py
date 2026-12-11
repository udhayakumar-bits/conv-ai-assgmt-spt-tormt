"""
Dialogue manager.

Connects NLU, conversation state, slot filling, the confirmation of
write actions, the tools and the response formatter.
"""

import re

from src.dialogue.state import ConversationState
from src.nlu.extract import extract
from src.nlu.preprocess import normalize_time, to_day_number
from src.response.generate import generate_prompt, generate_reply
from src.tools import results, scheduling
from src.tools.types import BackendRequest, Status, ToolResult
from src.tools.validator import START_DATE


# --------------------------------
# Slot filling
# --------------------------------

REQUIRED_ENTITIES = {

    "LIST_TEAM_MATCHES": [],

    "CHECK_PITCH_AVAILABILITY": [
        "day"
    ],

    "SCHEDULE_MATCH": [
        "team_a",
        "team_b",
        "day",
        "start_time",
        "pitch"
    ],

    "RESCHEDULE_MATCH": [
        "match_id",
        "new_day"
    ],

    "RECORD_SCORE": [
        "match_id",
        "score"
    ],

    "RAISE_DISPUTE": [
        "match_id"
    ],

    "RESOLVE_DISPUTE": [
        "match_id"
    ],

    "LIST_TEAMS": [],

    "LIST_PITCHES": [],

    "LIST_DISPUTES": [],

    "MATCH_DETAILS": [
        "match_id"
    ],

    "VIEW_STANDINGS": []
}


CLARIFICATION_QUESTIONS = {

    "team": "Which team?",

    "team_a": "Which is the first team?",

    "team_b": "Which is the second team?",

    "day": "Which day (Day 1 to Day 60) should I use?",

    "new_day": "Which day should the match move to?",

    "start_time": "What time should the match start?",

    "pitch": "Which pitch should I book (Mumbai, Hyderabad, Delhi, "
             "Chennai or Bangalore)?",

    "match_id": "Could you provide the match ID?",

    "score": "What is the match score?"
}


# Intents that change data and therefore need an explicit "yes".
WRITE_INTENTS = {
    "SCHEDULE_MATCH",
    "RESCHEDULE_MATCH",
    "RECORD_SCORE",
    "RAISE_DISPUTE",
    "RESOLVE_DISPUTE"
}

CONFIRM_WORDS = {"yes", "y", "confirm", "ok", "okay", "sure"}
CANCEL_WORDS = {"no", "n", "cancel", "stop"}


def get_missing_entities(intent, entities):

    required = REQUIRED_ENTITIES.get(intent, [])

    missing = []

    for entity in required:

        if entity not in entities or entities[entity] is None:

            missing.append(entity)

    return missing


def generate_clarification(missing_entities):

    if not missing_entities:

        return "I have all the required information."

    next_entity = missing_entities[0]

    return CLARIFICATION_QUESTIONS.get(
        next_entity,
        f"Could you provide {next_entity}?"
    )


# --------------------------------
# Entity preparation
# --------------------------------

def _fill_team_slots(intent, entities):
    """Use a lone "team" mention to fill the next missing team slot."""

    if intent not in ("SCHEDULE_MATCH",) or "team" not in entities:
        return

    team = entities.pop("team")

    for slot in ("team_a", "team_b"):
        if slot not in entities:
            if team != entities.get("team_a"):
                entities[slot] = team
            break


def _normalize_days_and_time(entities):
    """Add day_number, new_day_number and slot_start from the user's text."""

    for text_key, number_key in (("day", "day_number"),
                                 ("new_day", "new_day_number")):
        entities.pop(number_key, None)

        if text_key in entities:
            number = to_day_number(entities[text_key], START_DATE)

            if number is None:
                entities.pop(text_key)
            else:
                entities[number_key] = number

    entities.pop("slot_start", None)

    if "start_time" in entities:
        parsed = normalize_time(entities["start_time"])

        if parsed is None:
            entities.pop("start_time")
        else:
            entities["slot_start"] = parsed.strftime("%H:%M")


def _resolve_match_id(entities):
    """Find the match for "the X match on Day N" when no id was given."""

    if entities.get("match_id") is not None:
        return

    team = entities.get("team") or entities.get("team_a")
    day = entities.get("day_number")

    if team is None or day is None:
        return

    found = scheduling.get_schedule(team_name=team, day=day)

    if found.ok and found.data["count"] == 1:
        entities["match_id"] = found.data["matches"][0]["match_id"]


REFERENCE_PATTERN = re.compile(
    r"\b(?:that|this|the same|the last)\s+(?:match|game|one)\b|\bit\b",
    re.IGNORECASE
)


def _resolve_reference(entities, user_message, last_entities):
    """Fill a missing match_id from "that match" / "it" in the last request."""

    if entities.get("match_id") is not None:
        return

    if last_entities.get("match_id") is None:
        return

    if REFERENCE_PATTERN.search(user_message):
        entities["match_id"] = last_entities["match_id"]


def _remember(state, request, result):
    """Keep what the finished request referred to, including a new match id."""

    state.remember(request["entities"])

    if result.ok and isinstance(result.data, dict):
        match_id = result.data.get("match_id")

        if match_id is not None:
            state.last_entities["match_id"] = match_id


# --------------------------------
# Tool dispatch
# --------------------------------

def _run_tool(request: BackendRequest, role: str) -> ToolResult:
    intent = request["intent"]
    entities = request["entities"]

    if intent == "LIST_TEAM_MATCHES":
        return scheduling.get_schedule(team_name=entities.get("team"))

    if intent == "MATCH_DETAILS":
        return scheduling.get_match(entities["match_id"])

    if intent == "LIST_DISPUTES":
        return results.list_disputes()

    if intent == "LIST_PITCHES":
        return scheduling.list_pitches()

    if intent == "LIST_TEAMS":
        return scheduling.list_teams()

    if intent == "CHECK_PITCH_AVAILABILITY":
        return scheduling.pitch_availability(entities["day_number"])

    if intent == "SCHEDULE_MATCH":
        return scheduling.schedule_match(
            entities["team_a"], entities["team_b"], entities["pitch"],
            entities["day_number"], entities["slot_start"],
            actor_role=role
        )

    if intent == "RESCHEDULE_MATCH":
        match = next(
            (m for m in scheduling.get_schedule().data["matches"]
             if m["match_id"] == entities["match_id"]), None
        )
        slot = entities.get("slot_start") or (
            match["slot_start"] if match else "00:00"
        )
        return scheduling.reschedule_match(
            entities["match_id"], entities["new_day_number"], slot,
            pitch=entities.get("pitch"), actor_role=role
        )

    if intent == "RECORD_SCORE":
        score = entities["score"]
        return results.record_score(
            entities["match_id"], score["team_a_score"],
            score["team_b_score"], actor_role=role
        )

    if intent == "RAISE_DISPUTE":
        return results.raise_dispute(
            entities["match_id"], role,
            entities.get("description") or "Dispute raised via chat.",
            actor_role=role
        )

    if intent == "RESOLVE_DISPUTE":
        dispute = results.find_open_dispute(entities["match_id"])

        if not dispute.ok:
            return dispute

        return results.resolve_dispute(
            dispute.data["dispute_id"],
            entities.get("resolution") or "Resolved by administrator.",
            actor_role=role
        )

    if intent == "VIEW_STANDINGS":
        return results.calculate_standings()

    return ToolResult.failed("I can't do that yet.")


def _describe(request: BackendRequest) -> str:
    """One-line summary of a write action, shown before confirmation."""

    intent = request["intent"]
    e = request["entities"]

    if intent == "SCHEDULE_MATCH":
        return (f"Schedule {e['team_a']} vs {e['team_b']} at {e['pitch']} "
                f"on Day {e['day_number']} at {e['slot_start']}")

    if intent == "RESCHEDULE_MATCH":
        return (f"Move match {e['match_id']} to Day {e['new_day_number']}"
                + (f" at {e['slot_start']}" if e.get("slot_start") else ""))

    if intent == "RECORD_SCORE":
        s = e["score"]
        return (f"Record {s['team_a_score']}-{s['team_b_score']} "
                f"for match {e['match_id']}")

    if intent == "RAISE_DISPUTE":
        return f"Raise a dispute on match {e['match_id']}"

    return f"Resolve the dispute on match {e['match_id']}"


# --------------------------------
# Main entry point
# --------------------------------

CAPABILITIES = [
    "list the teams, pitches or disputes",
    "list a team's matches or show a match's details",
    "show which pitches are free on a day",
    "schedule or reschedule a match",
    "record a score",
    "raise or resolve a dispute",
    "show the standings",
]

KNOWN_KEYS = ("team", "team_a", "team_b", "pitch", "day", "new_day",
              "start_time", "match_id", "score")


def _prompt(state, status, kind, facts, template, user_message, **extra):
    """Reply with a guarded, naturally worded prompt (or its fixed text)."""

    text, source = generate_prompt(kind, facts, template, user_message)

    return _reply(state, status, text, reply_source=source, **extra)


def _reply(state, status, response, **extra):
    state.add_message("assistant", response)

    return {
        "status": status,
        "response": response,
        "state": state.get_state(),
        **extra
    }


def process_message(state: ConversationState, user_message: str) -> dict:
    """
    Process a user message and manage the conversation.
    """

    # 1. Store user message
    state.add_message("user", user_message)

    # 2. Answer a pending confirmation first
    if state.pending_action is not None:

        answer = re.sub(r"[^a-z]", "", user_message.lower())
        request = state.pending_action

        if answer in CONFIRM_WORDS:
            state.clear_request()
            result = _run_tool(request, state.role)
            _remember(state, request, result)

            reply, source = generate_reply(
                request["intent"], result, _describe(request)
            )

            return _reply(state, result.status.value, reply,
                          result=result, reply_source=source)

        if answer in CANCEL_WORDS:
            state.clear_request()

            return _prompt(
                state, "cancelled", "cancel",
                {"outcome": "cancelled, nothing was changed",
                 "cancelled_action": _describe(request)},
                "Okay, I have cancelled that. Nothing was changed.",
                user_message
            )

        return _prompt(
            state, Status.PENDING_CONFIRMATION.value, "remind",
            {"action": _describe(request)},
            f"Please reply yes to confirm or no to cancel: "
            f"{_describe(request)}.",
            user_message
        )

    # 3. Identify intent and extract entities
    detected_intent, extracted_entities = extract(
        user_message, state.current_intent, state.last_entities
    )

    if detected_intent != "UNKNOWN":

        # A different request starts from a clean slate
        if detected_intent != state.current_intent:
            state.clear_request()

        state.update_intent(detected_intent)

    # 4. Update conversation state
    state.update_entities(extracted_entities)

    if state.current_intent == "RAISE_DISPUTE" and detected_intent != "UNKNOWN":
        state.entities["description"] = user_message.strip()

    if state.current_intent == "RESOLVE_DISPUTE" and detected_intent != "UNKNOWN":
        state.entities["resolution"] = user_message.strip()

    # 5. Check whether an intent is available
    if state.current_intent is None:

        return _prompt(
            state, "unknown", "unknown",
            {"capabilities": CAPABILITIES},
            "I'm sorry, I couldn't understand your request. "
            "Could you rephrase it?",
            user_message
        )

    # 6. Normalise days and time, fill team slots, find the match
    _fill_team_slots(state.current_intent, state.entities)
    _normalize_days_and_time(state.entities)
    _resolve_match_id(state.entities)
    _resolve_reference(state.entities, user_message, state.last_entities)

    # 7. Ask for missing information
    missing_entities = get_missing_entities(
        state.current_intent,
        state.entities
    )

    state.update_missing_entities(missing_entities)

    if missing_entities:

        return _prompt(
            state, "needs_clarification", "clarify",
            {"request": state.current_intent.replace("_", " ").lower(),
             "asking_for": missing_entities[0],
             "question_to_ask": generate_clarification(missing_entities),
             "already_known": {k: v for k, v in state.entities.items()
                               if k in KNOWN_KEYS}},
            generate_clarification(missing_entities),
            user_message
        )

    # 8. Prepare structured request for the tools
    backend_request: BackendRequest = {
        "intent": state.current_intent,
        "entities": state.entities.copy()
    }

    # 9. Write actions wait for an explicit "yes"
    if backend_request["intent"] in WRITE_INTENTS:

        state.pending_action = backend_request

        return _prompt(
            state, Status.PENDING_CONFIRMATION.value, "confirm",
            {"action": _describe(backend_request)},
            f"{_describe(backend_request)}. Reply yes to confirm or no "
            f"to cancel.",
            user_message,
            backend_request=backend_request
        )

    # 10. Read actions run straight away
    state.clear_request()
    result = _run_tool(backend_request, state.role)
    _remember(state, backend_request, result)

    reply, source = generate_reply(
        backend_request["intent"], result, user_message
    )

    return _reply(
        state, result.status.value, reply,
        backend_request=backend_request,
        result=result,
        reply_source=source
    )
