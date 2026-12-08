"""
Response generation and clarification handling.
"""


REQUIRED_ENTITIES = {

    "SCHEDULE_MATCH": [
        "team_a",
        "team_b",
        "date",
        "start_time",
        "ground"
    ],

    "CHECK_TEAM_AVAILABILITY": [
        "team_a",
        "date"
    ],

    "CHECK_GROUND_AVAILABILITY": [
        "ground",
        "date"
    ],

    "RECORD_SCORE": [
        "match_id",
        "score"
    ],

    "RAISE_DISPUTE": [
        "match_id"
    ],

    "TRACK_DISPUTE": [
        "match_id"
    ],

    "RESOLVE_DISPUTE": [
        "match_id"
    ],

    "VIEW_MATCH_RESULT": [
        "match_id"
    ]
}


CLARIFICATION_QUESTIONS = {

    "team_a": "Which is the first team?",

    "team_b": "Which is the second team?",

    "date": "What date should I use?",

    "start_time": "What time should the match start?",

    "ground": "Which ground should I book?",

    "match_id": "Could you provide the match ID?",

    "score": "What is the match score?"
}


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

def generate_backend_response(backend_response):
    status = backend_response.get("status")
    message = backend_response.get("message", "")

    if status == "success":
        return f"✅ {message}"

    elif status == "conflict":
        return f"⚠️ {message}"

    elif status == "not_found":
        return f"❌ {message}"

    elif status == "needs_clarification":
        return f"ℹ️ {message}"

    else:
        return "Something went wrong. Please try again."