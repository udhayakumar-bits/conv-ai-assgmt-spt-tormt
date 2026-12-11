"""
NLU entry point used by the dialogue layer.

NLU_MODE=rules (default) uses the offline rule-based extractor.
NLU_MODE=llm asks the local model (Qwen2.5-7B-Instruct, 4-bit GGUF) for
the intent and entities as JSON constrained to a schema, so the output
always parses. The model only extracts intent and entities; it never
produces facts and never sees tool results.

The rules are used whenever the model cannot give a usable answer: it
cannot be loaded, the intent is UNKNOWN, or the values fail validation
(an unknown team or pitch, a wrong type, an argument the intent does not
take). A small local model gives no confidence score, so "low
confidence" means one of those cases.
"""

import json
import logging
import os

from src.db.repo import PITCHES, TEAMS
from src.llm import client
from src.nlu import rules

logger = logging.getLogger(__name__)

MAX_TOKENS = 200


class LLMError(Exception):
    """The LLM gave no usable answer; the caller falls back to the rules."""


# --------------------------------
# Tool schema
# --------------------------------

# parameter -> (type, description, allowed values or None)
PARAMETERS = {
    "team": ("STRING", "Team name.", TEAMS),
    "team_a": ("STRING", "First team name.", TEAMS),
    "team_b": ("STRING", "Second team name.", TEAMS),
    "pitch": ("STRING", "Pitch name.", PITCHES),
    "day": ("STRING", 'Day exactly as the user said it, e.g. "Day 5", '
            '"tomorrow" or "2026-12-14".', None),
    "new_day": ("STRING", "Day the match should move to, as the user said it.",
                None),
    "start_time": ("STRING", 'Start time as the user said it, e.g. "10:00" '
                   'or "10 AM".', None),
    "match_id": ("INTEGER", "Match number.", None),
    "team_a_score": ("INTEGER", "Score of the first team.", None),
    "team_b_score": ("INTEGER", "Score of the second team.", None),
}

# intent -> (description, parameters)
INTENT_TOOLS = {
    "LIST_TEAM_MATCHES": (
        "List scheduled matches: one team's matches if a team is given, "
        "otherwise all matches. Not a list of teams.", ["team"]),
    "MATCH_DETAILS": (
        "Show the full details of one match by its number.", ["match_id"]),
    "LIST_DISPUTES": (
        "List all disputes with their status.", []),
    "LIST_PITCHES": (
        "List every pitch available for matches.", []),
    "LIST_TEAMS": (
        "List every team in the tournament.", []),
    "CHECK_PITCH_AVAILABILITY": (
        "Show which pitches are free on a given day.", ["day"]),
    "SCHEDULE_MATCH": (
        "Schedule a new match between two teams.",
        ["team_a", "team_b", "day", "start_time", "pitch"]),
    "RESCHEDULE_MATCH": (
        "Move an existing match to another day, time or pitch.",
        ["match_id", "team", "day", "new_day", "start_time", "pitch"]),
    "RECORD_SCORE": (
        "Record the final score of a match.",
        ["match_id", "team_a_score", "team_b_score"]),
    "RAISE_DISPUTE": (
        "Raise a dispute about a match.", ["match_id"]),
    "RESOLVE_DISPUTE": (
        "Resolve the open dispute of a match.", ["match_id"]),
    "VIEW_STANDINGS": (
        "Show the standings table.", []),
}

NO_ACTION = "UNKNOWN"

SYSTEM_INSTRUCTION = (
    "You extract the user's intent and entities for a cricket tournament "
    "scheduling assistant. Reply with one JSON object and nothing else. "
    "Set intent to one of the listed intents, or UNKNOWN if the message "
    "is not about scheduling, scores, disputes or standings. Only add "
    "entities the user actually gave or clearly refers to, and copy days "
    "and times as the user wrote them. A short reply such as 'Delhi' or "
    "'Day 9' answers the current request, so keep that request's intent "
    "and add the new value. 'that match' or 'it' refers to the previous "
    "request's match_id.\n\nIntents and their entities:\n"
    + "\n".join(f"- {name}: {description} Entities: "
                 + (", ".join(params) or "none")
                 for name, (description, params) in INTENT_TOOLS.items())
    + "\n\nExamples:\n"
    'Message: Show me all matches for Math Titans\n'
    '{"intent": "LIST_TEAM_MATCHES", "team": "Math Titans"}\n'
    'Message: Schedule Data Capitals vs Ops Royals on Day 5 at 10:00 in Delhi\n'
    '{"intent": "SCHEDULE_MATCH", "team_a": "Data Capitals", '
    '"team_b": "Ops Royals", "day": "Day 5", "start_time": "10:00", '
    '"pitch": "Delhi"}\n'
    'Message: Give the details for Match 4\n'
    '{"intent": "MATCH_DETAILS", "match_id": 4}\n'
    'Message: Give the list of disputes\n'
    '{"intent": "LIST_DISPUTES"}\n'
    'Message: Give the list of pitches\n'
    '{"intent": "LIST_PITCHES"}\n'
    'Message: Give me the list of matches\n'
    '{"intent": "LIST_TEAM_MATCHES"}\n'
    'Message: Give me the list of teams\n'
    '{"intent": "LIST_TEAMS"}\n'
    'Message: Record 3-1 for match 14\n'
    '{"intent": "RECORD_SCORE", "match_id": 14, "team_a_score": 3, '
    '"team_b_score": 1}\n'
    'Message: what is the weather like?\n'
    '{"intent": "UNKNOWN"}'
)


def build_schema() -> dict:
    """JSON schema the model's output is constrained to."""

    properties = {
        "intent": {"type": "string",
                   "enum": list(INTENT_TOOLS) + [NO_ACTION]}
    }

    for param, (kind, _, allowed) in PARAMETERS.items():
        if allowed is not None:
            properties[param] = {"type": "string", "enum": allowed}
        elif kind == "INTEGER":
            properties[param] = {"type": "integer"}
        else:
            properties[param] = {"type": "string"}

    return {"type": "object", "properties": properties,
            "required": ["intent"], "additionalProperties": False}


# --------------------------------
# LLM call
# --------------------------------

def call_llm(
    user_message: str,
    current_intent: str | None = None,
    last_entities: dict | None = None
) -> tuple[str, dict]:
    """
    Ask the local model for the intent and entities.

    Returns (intent name, arguments). Raises LLMUnavailable when the model
    cannot be used and LLMError when the answer has no intent.
    """

    context = {
        "current_request_intent": current_intent,
        "previous_request_entities": last_entities or {},
    }

    data = client.chat_json(
        SYSTEM_INSTRUCTION,
        f"Context: {json.dumps(context, default=str)}\n"
        f"Message: {user_message}",
        build_schema(),
        max_tokens=MAX_TOKENS,
    )

    name = data.pop("intent", None)

    if not isinstance(name, str):
        raise LLMError("the model returned no intent")

    return name, data


# --------------------------------
# Validation
# --------------------------------

def _canonical(value, allowed: list[str], param: str) -> str:
    for name in allowed:
        if isinstance(value, str) and value.strip().lower() == name.lower():
            return name

    raise LLMError(f"{param}={value!r} is not a known name")


def validate_call(name: str, args: dict) -> tuple[str, dict]:
    """
    Check a function call and turn it into (intent, entities), the same
    shape rules.py returns. Raises LLMError when anything is off.
    """

    if name == NO_ACTION:
        raise LLMError("the model judged the message out of scope")

    if name not in INTENT_TOOLS:
        raise LLMError(f"unknown function {name!r}")

    allowed_params = INTENT_TOOLS[name][1]
    entities = {}

    for param, value in args.items():

        if param not in allowed_params:
            raise LLMError(f"unexpected argument {param!r} for {name}")

        if value is None or value == "":
            continue

        kind, _, allowed = PARAMETERS[param]

        if kind == "INTEGER":
            if isinstance(value, bool) or not isinstance(value, (int, float)):
                raise LLMError(f"{param} must be a whole number")
            if int(value) != value:
                raise LLMError(f"{param} must be a whole number")
            entities[param] = int(value)

        elif allowed is not None:
            entities[param] = _canonical(value, allowed, param)

        else:
            if not isinstance(value, str):
                raise LLMError(f"{param} must be text")
            entities[param] = value.strip()

    score_a = entities.pop("team_a_score", None)
    score_b = entities.pop("team_b_score", None)

    if (score_a is None) != (score_b is None):
        raise LLMError("a score needs both teams' values")

    if score_a is not None:
        entities["score"] = {"team_a_score": score_a, "team_b_score": score_b}

    return name, entities


# --------------------------------
# Entry points
# --------------------------------

def extract_detailed(
    user_message: str,
    current_intent: str | None = None,
    last_entities: dict | None = None
) -> tuple[str, dict, str]:
    """
    Return (intent, entities, source) where source is "llm" or "rules".

    The intent is "UNKNOWN" when nothing matched.
    """

    mode = os.getenv("NLU_MODE", "rules").lower()

    if mode == "llm":
        result = _extract_with_llm(user_message, current_intent, last_entities)

        if result is not None:
            return (*result, "llm")

    intent = rules.identify_intent(user_message)
    context = intent if intent != "UNKNOWN" else current_intent

    return intent, rules.extract_entities(user_message, context), "rules"


def extract(
    user_message: str,
    current_intent: str | None = None,
    last_entities: dict | None = None
) -> tuple[str, dict]:
    """
    Return (intent, entities) for a user message.

    current_intent is the intent of the conversation so far, so a short
    slot-filling reply such as "Day 9" is read in context. last_entities
    are the entities of the previous finished request ("that match").
    """

    intent, entities, _ = extract_detailed(
        user_message, current_intent, last_entities
    )

    return intent, entities


def _extract_with_llm(
    user_message: str,
    current_intent: str | None,
    last_entities: dict | None
) -> tuple[str, dict] | None:
    """Local-model extraction. Returns None to request the rule-based fallback."""

    try:
        name, args = call_llm(user_message, current_intent, last_entities)
        result = validate_call(name, args)
        logger.info("NLU source=llm (%s)", result[0])
        return result

    except Exception as error:  # model missing, bad output: use rules
        logger.warning("LLM extraction failed, using rules: %s", error)
        logger.info("NLU source=rules: LLM failed")
        return None
