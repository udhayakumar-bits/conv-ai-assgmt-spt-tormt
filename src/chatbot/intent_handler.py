"""
Intent recognition module.

Identifies what the user wants to accomplish
in the tournament management application.
"""

import re


INTENT_PATTERNS = {

    "SCHEDULE_MATCH": [
        r"\b(schedule|book|arrange|create)\b.*\b(match|game)\b",
        r"\bset up\b.*\b(match|game)\b"
    ],

    "VIEW_SCHEDULE": [
        r"\b(show|view|display|see|get)\b.*\b(schedule|fixtures|matches)\b",
        r"\b(schedule|fixtures)\b",
        r"\bwhat matches\b"
    ],

    "CHECK_TEAM_AVAILABILITY": [
        r"\b(team)\b.*\b(available|availability|free)\b",
        r"\b(available|availability|free)\b.*\b(team)\b"
    ],

    "CHECK_GROUND_AVAILABILITY": [
        r"\b(ground|venue)\b.*\b(available|availability|free)\b",
        r"\b(available|availability|free)\b.*\b(ground|venue)\b"
    ],

    "VIEW_MATCH_RESULT": [
        r"\b(show|view|check|get)\b.*\b(score|result)\b",
        r"\b(score|result)\b.*\b(match)\b"
    ],

    "RECORD_SCORE": [
        r"\b(record|update|enter|submit)\b.*\b(score|result)\b"
    ],

    "RAISE_DISPUTE": [
        r"\b(raise|report|create|submit)\b.*\b(dispute|complaint)\b"
    ],

    "TRACK_DISPUTE": [
        r"\b(check|track|view|show|get)\b.*\b(dispute|status)\b"
    ],

    "RESOLVE_DISPUTE": [
        r"\b(resolve|close|settle)\b.*\b(dispute)\b"
    ],

    "VIEW_STANDINGS": [
        r"\b(show|view|display|get)\b.*\b(standings|leaderboard|rankings|table)\b",
        r"\b(standings|leaderboard|rankings)\b"
    ]
}


def identify_intent(user_message: str) -> str:
    """
    Identify the intent behind a user's message.

    Args:
        user_message: Natural language message from the user.

    Returns:
        Identified intent or UNKNOWN.
    """

    if not user_message or not user_message.strip():
        return "UNKNOWN"

    message = user_message.lower().strip()

    for intent, patterns in INTENT_PATTERNS.items():

        for pattern in patterns:

            if re.search(pattern, message):
                return intent

    return "UNKNOWN"