"""
Rule-based intent recognition and entity extraction.

Works offline with no API key (NLU_MODE=rules) and is also the fallback
when the LLM is unavailable. Both functions return the same shape the
LLM extractor is expected to return.
"""

import re

from src.db.repo import PITCHES, TEAMS
from src.nlu.preprocess import normalize_text


INTENT_PATTERNS = {

    "RESCHEDULE_MATCH": [
        r"\b(reschedule|postpone|move|shift)\b"
    ],

    "RECORD_SCORE": [
        r"\b(record|update|enter|submit|log)\b.*\b(score|result)\b",
        r"\brecord\b.*\d+\s*[-:]\s*\d+"
    ],

    "RESOLVE_DISPUTE": [
        r"\b(resolve|close|settle)\b.*\b(dispute)\b"
    ],

    "RAISE_DISPUTE": [
        r"\b(raise|report|create|submit|file|open)\b.*\b(dispute|complaint)\b"
    ],

    "LIST_DISPUTES": [
        r"\b(list|show|give|view|see|display|get|what|which)\b.*"
        r"\bdisputes\b",
        r"\b(all|open|pending|active)\s+disputes\b",
        r"^\s*disputes\s*\??\s*$"
    ],

    "VIEW_STANDINGS": [
        r"\b(standings|leaderboard|rankings|table)\b"
    ],

    "CHECK_PITCH_AVAILABILITY": [
        r"\b(pitch|pitches|ground|grounds|venue|venues)\b.*"
        r"\b(available|availability|free)\b",
        r"\b(available|availability|free)\b.*"
        r"\b(pitch|pitches|ground|grounds|venue|venues)\b"
    ],

    "LIST_PITCHES": [
        r"\b(list|show|give|view|see|display|get|name|what|which)\b.*"
        r"\b(pitches|grounds|venues)\b",
        r"\b(all|available)\s+(pitches|grounds|venues)\b",
        r"^\s*(pitches|grounds|venues)\s*\??\s*$"
    ],

    "MATCH_DETAILS": [
        r"\b(details?|info|information|summary|status)\b.*"
        r"\b(match|game|fixture)\b",
        r"\b(match|game|fixture)\s*(?:id\s*)?#?\s*(?:\d+\s*)?"
        r"(details?|info|information|summary|status)\b",
        r"\b(show|view|see|display|get|give)\b.*"
        r"\b(match|game|fixture)\s*(?:id\s*)?#?\s*\d+\b"
    ],

    "LIST_TEAM_MATCHES": [
        r"\b(show|list|view|see|display|get|what|which)\b.*"
        r"\b(matches|fixtures|schedule|games)\b",
        r"\b(matches|fixtures|games)\s+(for|of)\b"
    ],

    "LIST_TEAMS": [
        r"\b(list|show|give|view|see|display|get|name|what|which|who)\b.*"
        r"\b(teams|squads)\b",
        r"\b(all|registered|participating)\s+(teams|squads)\b",
        r"^\s*teams\s*\??\s*$"
    ],

    "SCHEDULE_MATCH": [
        r"\b(schedule|book|arrange|create)\b",
        r"\bset up\b.*\b(match|game)\b"
    ]
}


def identify_intent(user_message: str) -> str:
    """
    Identify the intent behind a user's message.

    Returns:
        Identified intent or UNKNOWN.
    """

    if not user_message or not user_message.strip():
        return "UNKNOWN"

    message = normalize_text(user_message)

    for intent, patterns in INTENT_PATTERNS.items():

        for pattern in patterns:

            if re.search(pattern, message):
                return intent

    return "UNKNOWN"


_TIME_PATTERN = re.compile(
    r"\b(?:at\s+)?(\d{1,2}(?::\d{2})?\s*(?:AM|PM))\b"
    r"|\b(?:at\s+)?(\d{1,2}:\d{2})\b",
    re.IGNORECASE
)

_DAY_PATTERN = re.compile(r"\bday\s*(\d+)\b", re.IGNORECASE)

_DATE_PATTERNS = [
    r"\btomorrow\b",
    r"\btoday\b",
    r"\byesterday\b",
    r"\bnext\s+(?:Monday|Tuesday|Wednesday|Thursday|Friday|Saturday|Sunday)\b",
    r"\b(?:Monday|Tuesday|Wednesday|Thursday|Friday|Saturday|Sunday)\b",
    r"\b\d{4}-\d{2}-\d{2}\b",
    r"\b\d{1,2}/\d{1,2}/\d{4}\b"
]


MATCH_ID_INTENTS = {
    "MATCH_DETAILS", "RESCHEDULE_MATCH", "RECORD_SCORE",
    "RAISE_DISPUTE", "RESOLVE_DISPUTE"
}


def _find_names(message: str, names: list[str]) -> list[str]:
    """Known names found in the message, in order of appearance."""

    found = []

    for name in names:
        match = re.search(
            r"\b" + re.escape(name) + r"\b", message, re.IGNORECASE
        )
        if match:
            found.append((match.start(), name))

    return [name for _, name in sorted(found)]


def extract_entities(user_message: str, intent: str | None = None) -> dict:
    """
    Extract entities from a user's message.

    Day values are returned as the user's text ("Day 12", "tomorrow");
    the dialogue layer converts them to day numbers.

    Returns:
        Dictionary containing extracted entities.
    """

    entities = {}

    if not user_message or not user_message.strip():
        return entities

    message = user_message.strip()

    # --------------------------------
    # 1. Extract team names
    # --------------------------------

    teams = _find_names(message, TEAMS)

    if len(teams) >= 2:
        entities["team_a"] = teams[0]
        entities["team_b"] = teams[1]
    elif len(teams) == 1:
        entities["team"] = teams[0]

    # --------------------------------
    # 2. Extract pitch
    # --------------------------------

    pitches = _find_names(message, PITCHES)

    if pitches:
        entities["pitch"] = pitches[0]

    # --------------------------------
    # 3. Extract day (Day N, or a calendar date)
    # --------------------------------

    days = [f"Day {n}" for n in _DAY_PATTERN.findall(message)]

    if not days:
        for pattern in _DATE_PATTERNS:

            date_match = re.search(pattern, message, re.IGNORECASE)

            if date_match:
                days.append(date_match.group(0))
                break

    if intent == "RESCHEDULE_MATCH":
        # "Move the X match on Day 8 to Day 9" -> day 8, new_day 9
        # "Move match 14 to Day 9"             -> new_day 9
        if len(days) >= 2:
            entities["day"] = days[0]
            entities["new_day"] = days[1]
        elif days:
            entities["new_day"] = days[0]
    elif days:
        entities["day"] = days[0]

    # --------------------------------
    # 4. Extract start time
    # --------------------------------

    time_match = _TIME_PATTERN.search(message)

    if time_match:
        raw_time = time_match.group(1) or time_match.group(2)

        entities["start_time"] = raw_time.strip()

    # --------------------------------
    # 5. Extract match ID
    # --------------------------------

    match_id = re.search(
        r"\bmatch\s*(?:id\s*)?#?\s*(\d+)\b",
        message,
        re.IGNORECASE
    )

    if match_id:
        entities["match_id"] = int(match_id.group(1))
    elif intent in MATCH_ID_INTENTS and re.fullmatch(r"#?\d+", message):
        # a bare number answers "Could you provide the match ID?"
        entities["match_id"] = int(message.lstrip("#"))

    # --------------------------------
    # 6. Extract score (ignoring clock times such as 10:00)
    # --------------------------------

    score_text = _TIME_PATTERN.sub(" ", message)

    score_match = re.search(r"\b(\d+)\s*[-:]\s*(\d+)\b", score_text)

    if score_match:
        entities["score"] = {
            "team_a_score": int(score_match.group(1)),
            "team_b_score": int(score_match.group(2))
        }

    return entities
