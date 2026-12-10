"""
NLU entry point used by the dialogue layer.

NLU_MODE=rules (default) uses the offline rule-based extractor.
NLU_MODE=llm asks Gemini (gemini-3.6-flash, thinking_level LOW) to pick
one tool and fill its arguments (function calling). The model only
extracts intent and entities; it never produces facts and never sees
tool results.

The rules are used whenever the LLM cannot give a usable answer:
no API key, timeout or API error, no function call, an unknown or
out-of-scope function, or arguments that fail validation. Gemini returns
no confidence score, so "low confidence" means one of those cases.
"""

import json
import logging
import os

try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:  # python-dotenv is optional; plain environment still works
    pass

from src.db.repo import PITCHES, TEAMS
from src.nlu import rules

logger = logging.getLogger(__name__)

DEFAULT_MODEL = "gemini-3.6-flash"
DEFAULT_TIMEOUT_MS = 8000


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
        "List the matches of one team.", ["team"]),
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

NO_ACTION = "no_action"

SYSTEM_INSTRUCTION = (
    "You extract the user's intent and entities for a tournament "
    "scheduling assistant by calling exactly one function. Never answer "
    "the user. Copy days and times as the user wrote them. Only fill "
    "arguments the user actually gave or clearly refers to; leave the "
    "rest out. A short reply such as 'Delhi' or 'Day 9' answers the "
    "current request, so call that request's function with the new "
    "value. 'that match' or 'it' refers to the previous request's "
    "match_id. If the message is not about scheduling, scores, disputes "
    "or standings, call no_action."
)


def build_tool_schema():
    """Gemini Tool with one function declaration per intent."""

    from google.genai import types

    def declaration(name, description, params):
        properties = {}

        for param in params:
            kind, text, allowed = PARAMETERS[param]
            properties[param] = types.Schema(
                type=kind, description=text, enum=allowed
            )

        return types.FunctionDeclaration(
            name=name,
            description=description,
            parameters=types.Schema(type="OBJECT", properties=properties)
        )

    declarations = [
        declaration(name, description, params)
        for name, (description, params) in INTENT_TOOLS.items()
    ]
    declarations.append(declaration(
        NO_ACTION, "The message is not about this tournament.", []
    ))

    return types.Tool(function_declarations=declarations)


# --------------------------------
# LLM call
# --------------------------------

def call_llm(
    user_message: str,
    current_intent: str | None = None,
    last_entities: dict | None = None
) -> tuple[str, dict]:
    """
    Ask Gemini to choose a function. Returns (function name, arguments).

    Raises LLMError when there is no key or no function call, and lets
    SDK errors (timeout, network, API) propagate to the caller.
    """

    api_key = os.getenv("GEMINI_API_KEY")

    if not api_key:
        raise LLMError("GEMINI_API_KEY is not set")

    from google import genai
    from google.genai import types

    timeout_ms = int(os.getenv("LLM_TIMEOUT_MS", DEFAULT_TIMEOUT_MS))

    context = {
        "current_request_intent": current_intent,
        "previous_request_entities": last_entities or {},
    }

    client = genai.Client(
        api_key=api_key,
        http_options=types.HttpOptions(timeout=timeout_ms)
    )

    response = client.models.generate_content(
        model=os.getenv("GEMINI_MODEL", DEFAULT_MODEL),
        contents=(f"Context: {json.dumps(context, default=str)}\n"
                  f"User message: {user_message}"),
        config=types.GenerateContentConfig(
            system_instruction=SYSTEM_INSTRUCTION,
            tools=[build_tool_schema()],
            tool_config=types.ToolConfig(
                function_calling_config=types.FunctionCallingConfig(
                    mode=types.FunctionCallingConfigMode.ANY
                )
            ),
            thinking_config=types.ThinkingConfig(
                thinking_level=types.ThinkingLevel.LOW
            ),
        ),
    )

    calls = response.function_calls

    if not calls:
        raise LLMError("the model returned no function call")

    return calls[0].name, dict(calls[0].args or {})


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
    print("mode" + mode)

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
    """Gemini extraction. Returns None to request the rule-based fallback."""

    try:
        name, args = call_llm(user_message, current_intent, last_entities)
        return validate_call(name, args)

    except Exception as error:  # timeout, API error, bad output: use rules
        logger.warning("LLM extraction failed, using rules: %s", error)
        return None
