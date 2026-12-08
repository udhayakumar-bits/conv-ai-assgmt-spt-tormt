"""
Entity extraction module.

Extracts useful information from tournament-related
natural language messages.
"""

import re


def extract_entities(user_message: str) -> dict:
    """
    Extract entities from a user's message.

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

    team_pattern = (
        r"\bbetween\s+(.+?)\s+(?:and|vs\.?|versus)\s+(.+?)"
        r"(?=\s+(?:on|at|for|tomorrow|today|next)\b|$)"
    )

    team_match = re.search(
        team_pattern,
        message,
        re.IGNORECASE
    )

    if team_match:
        entities["team_a"] = team_match.group(1).strip()
        entities["team_b"] = team_match.group(2).strip()

    # --------------------------------
    # 2. Extract ground
    # --------------------------------

    ground_match = re.search(
        r"\b(?:(?:on|at)\s+)?(Ground\s+\w+|Venue\s+\w+)\b",
        message,
        re.IGNORECASE
    )

    if ground_match:
        entities["ground"] = ground_match.group(1).strip()

    # --------------------------------
    # 3. Extract date
    # --------------------------------

    date_patterns = [
        r"\btomorrow\b",
        r"\btoday\b",
        r"\byesterday\b",
        r"\bnext\s+(?:Monday|Tuesday|Wednesday|Thursday|Friday|Saturday|Sunday)\b",
        r"\b(?:Monday|Tuesday|Wednesday|Thursday|Friday|Saturday|Sunday)\b",
        r"\b\d{4}-\d{2}-\d{2}\b",
        r"\b\d{1,2}/\d{1,2}/\d{4}\b"
    ]

    for pattern in date_patterns:

        date_match = re.search(
            pattern,
            message,
            re.IGNORECASE
        )

        if date_match:
            entities["date"] = date_match.group(0)
            break

    # --------------------------------
    # 4. Extract start time
    # --------------------------------

    time_match = re.search(
        r"\b(?:at\s+)?(\d{1,2}(?::\d{2})?\s*(?:AM|PM|am|pm))\b"
        r"|\b(?:at\s+)?(\d{1,2}:\d{2})\b",
        message,
        re.IGNORECASE
    )

    if time_match:
        raw_time = (
            time_match.group(1)
            or time_match.group(2)
        )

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

    # --------------------------------
    # 6. Extract score
    # --------------------------------

    score_match = re.search(
        r"\b(\d+)\s*[-:]\s*(\d+)\b",
        message
    )

    if score_match:
        entities["score"] = {
            "team_a_score": int(score_match.group(1)),
            "team_b_score": int(score_match.group(2))
        }

    return entities