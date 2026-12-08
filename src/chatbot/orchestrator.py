"""
Chatbot orchestrator.

Connects intent recognition, entity extraction,
conversation state, date normalization and clarification handling.
"""

from src.chatbot.intent_handler import identify_intent
from src.chatbot.entity_extraction import extract_entities
from src.chatbot.conversation_state import ConversationState
from src.chatbot.date_normalizer import normalize_datetime

from src.chatbot.response_generator import (
    get_missing_entities,
    generate_clarification
)

from src.common.contracts import BackendRequest


def process_message(state: ConversationState, user_message: str) -> dict:
    """
    Process a user message and manage the conversation.
    """

    # 1. Store user message
    state.add_message("user", user_message)

    # 2. Identify intent
    detected_intent = identify_intent(user_message)

    if detected_intent != "UNKNOWN":
        state.update_intent(detected_intent)

    # 3. Extract entities
    extracted_entities = extract_entities(user_message)

    # 4. Update conversation state
    state.update_entities(extracted_entities)

    # 5. Normalize date and time when both are available
    date_text = state.entities.get("date")
    time_text = state.entities.get("start_time")

    state.entities.pop("normalized_start_time", None)

    if date_text and time_text:
        normalized_datetime = normalize_datetime(
            date_text,
            time_text
        )

        if normalized_datetime is not None:
            state.entities["normalized_start_time"] = normalized_datetime

    # 6. Check whether an intent is available
    if state.current_intent is None:

        response = (
            "I'm sorry, I couldn't understand your request. "
            "Could you rephrase it?"
        )

        state.add_message("assistant", response)

        return {
            "status": "unknown",
            "response": response,
            "state": state.get_state()
        }

    # 7. Identify missing information
    missing_entities = get_missing_entities(
        state.current_intent,
        state.entities
    )

    state.update_missing_entities(missing_entities)

    # 8. Ask for missing information
    if missing_entities:

        response = generate_clarification(missing_entities)

        state.add_message("assistant", response)

        return {
            "status": "needs_clarification",
            "response": response,
            "state": state.get_state()
        }

    # 9. Prepare structured request for backend
    backend_request: BackendRequest = {
        "intent": state.current_intent,
        "entities": state.entities.copy()
    }

    response = (
        "I have all the required information. "
        "Let me check the details before proceeding."
    )

    state.add_message("assistant", response)

    return {
        "status": "ready_for_backend",
        "response": response,
        "backend_request": backend_request,
        "state": state.get_state()
    }