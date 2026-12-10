"""
NLU entry point used by the dialogue layer.

NLU_MODE=rules (default) uses the offline rule-based extractor.
NLU_MODE=llm is reserved for the Gemini function-calling extractor
(gemini-3.6-flash, thinking_level LOW); until it is wired in, it falls
back to the rules so the app keeps working.
"""

import os

from src.nlu import rules


def extract(
    user_message: str,
    current_intent: str | None = None
) -> tuple[str, dict]:
    """
    Return (intent, entities) for a user message.

    The intent is "UNKNOWN" when nothing matched. current_intent is the
    intent of the conversation so far, so a short slot-filling reply such
    as "Day 9" is read in context.
    """

    mode = os.getenv("NLU_MODE", "rules").lower()

    if mode == "llm":
        result = _extract_with_llm(user_message)

        if result is not None:
            return result

    intent = rules.identify_intent(user_message)
    context = intent if intent != "UNKNOWN" else current_intent

    return intent, rules.extract_entities(user_message, context)


def _extract_with_llm(user_message: str) -> tuple[str, dict] | None:
    """Gemini extraction. Returns None to request the rule-based fallback."""

    return None
