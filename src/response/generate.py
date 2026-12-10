"""
LLM reply generation.

RESPONSE_MODE=llm asks Gemini to word the reply from a ToolResult. This
is a second call with no tools: the ToolResult is sent as prompt data,
not as a function response. The model never reads or writes data.

The reply is shown only if guard.check_reply() passes. The deterministic
template reply (formatter.py) is used when RESPONSE_MODE=template (the
default), there is no API key, the API fails or times out, or the guard
rejects the reply.
"""

import json
import logging
import os

try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:  # python-dotenv is optional; plain environment still works
    pass

from src.response.formatter import format_result
from src.response.guard import check_prompt, check_reply
from src.tools.types import ToolResult

logger = logging.getLogger(__name__)

DEFAULT_MODEL = "gemini-3.6-flash"
DEFAULT_TIMEOUT_MS = 8000

SYSTEM_INSTRUCTION = (
    "You write the reply of a tournament scheduling assistant from a tool "
    "result. Use only the facts in the tool result: copy every ID, day, "
    "time, team, pitch and score exactly and never convert days to dates. "
    "Match the status: SUCCESS means the action happened; FAILED means it "
    "did not happen, so explain why and never say it was done; "
    "PENDING_CONFIRMATION means ask the user to reply yes or no; "
    "SIMULATED means nothing was changed. When the result lists "
    "alternatives, offer every one of them. Be brief and friendly, in "
    "plain text or a short Markdown list or table."
)


class ReplyError(Exception):
    """The LLM gave no usable reply; the template is used instead."""


def call_llm_reply(
    user_message: str,
    intent: str,
    result: ToolResult
) -> str:
    """Ask Gemini to word the reply. Lets SDK errors propagate."""

    api_key = os.getenv("GEMINI_API_KEY")

    if not api_key:
        raise ReplyError("GEMINI_API_KEY is not set")

    tool_result = {
        "status": result.status.value,
        "message": result.message,
        "data": result.data,
    }

    text = _generate_text(
        SYSTEM_INSTRUCTION,
        f"User message: {user_message}\n"
        f"Intent: {intent}\n"
        f"Tool result: {json.dumps(tool_result, default=str)}"
    )

    if not text:
        raise ReplyError("the model returned no text")

    return text.strip()


def _generate_text(system_instruction: str, contents: str) -> str:
    """One Gemini call without tools. Lets SDK errors propagate."""

    api_key = os.getenv("GEMINI_API_KEY")

    if not api_key:
        raise ReplyError("GEMINI_API_KEY is not set")

    from google import genai
    from google.genai import types

    timeout_ms = int(os.getenv("LLM_TIMEOUT_MS", DEFAULT_TIMEOUT_MS))

    client = genai.Client(
        api_key=api_key,
        http_options=types.HttpOptions(timeout=timeout_ms)
    )

    response = client.models.generate_content(
        model=os.getenv("GEMINI_MODEL", DEFAULT_MODEL),
        contents=contents,
        config=types.GenerateContentConfig(
            system_instruction=system_instruction,
            thinking_config=types.ThinkingConfig(
                thinking_level=types.ThinkingLevel.LOW
            ),
        ),
    )

    return response.text or ""


def generate_reply(
    intent: str,
    result: ToolResult,
    user_message: str = "",
    template: str | None = None
) -> tuple[str, str]:
    """
    Return (reply, source) where source is "llm" or "template".

    The template reply is the fallback for every failure, so this never
    raises and never returns a reply that failed the guard.
    """

    template = template or format_result(intent, result)

    if os.getenv("RESPONSE_MODE", "template").lower() != "llm":
        return template, "template"

    try:
        reply = call_llm_reply(user_message, intent, result)

    except Exception as error:  # timeout, API error, no key: use the template
        logger.warning("LLM reply failed, using template: %s", error)
        return template, "template"

    problems = check_reply(reply, result)

    if problems:
        logger.warning("Reply guard rejected the LLM reply: %s",
                       "; ".join(problems))
        return template, "template"

    return reply, "llm"


# --------------------------------
# Prompts: clarification, confirmation, cancel, "didn't understand"
# --------------------------------

PROMPT_BASE = (
    "You are the friendly voice of a tournament scheduling assistant. "
    "Write one short, natural message in plain text. Use only the facts "
    "given: never add a number, team, pitch, day or time that is not in "
    "them, and never say that something was done. "
)

PROMPT_INSTRUCTIONS = {
    "clarify": PROMPT_BASE + (
        "Ask the user for the missing item named in asking_for, in a "
        "natural way, and ask only that one question. You may briefly "
        "acknowledge what is already_known."),
    "confirm": PROMPT_BASE + (
        "Summarise the action exactly, repeating every detail, and ask "
        "the user to reply yes to confirm or no to cancel."),
    "remind": PROMPT_BASE + (
        "The user answered something else while an action waits for "
        "confirmation. Gently repeat the action with every detail and ask "
        "them to reply yes to confirm or no to cancel."),
    "cancel": PROMPT_BASE + (
        "Tell the user the request was cancelled and that nothing was "
        "changed."),
    "unknown": PROMPT_BASE + (
        "The message was not understood as a tournament request. If it is "
        "a greeting or small talk, answer it warmly in a few words. Then "
        "say briefly what you can help with, using the capabilities given."),
}


def generate_prompt(
    kind: str,
    facts: dict,
    template: str,
    user_message: str = ""
) -> tuple[str, str]:
    """
    Return (message, source) for a non-tool reply: a clarifying question,
    a confirmation, a cancellation or a "didn't understand".

    Same rules as generate_reply(): a guarded LLM message, else the fixed
    template. Never raises.
    """

    if os.getenv("RESPONSE_MODE", "template").lower() != "llm":
        return template, "template"

    try:
        reply = call_llm_prompt(kind, facts, user_message)

    except Exception as error:
        logger.warning("LLM %s prompt failed, using template: %s", kind, error)
        return template, "template"

    problems = check_prompt(reply, kind, facts)

    if problems:
        logger.warning("Reply guard rejected the %s prompt: %s",
                       kind, "; ".join(problems))
        return template, "template"

    return reply, "llm"


def call_llm_prompt(kind: str, facts: dict, user_message: str) -> str:
    """Ask Gemini to word a prompt. Lets SDK errors propagate."""

    text = _generate_text(
        PROMPT_INSTRUCTIONS[kind],
        f"User message: {user_message}\n"
        f"Facts: {json.dumps(facts, default=str)}"
    )

    if not text:
        raise ReplyError("the model returned no text")

    return text.strip()
