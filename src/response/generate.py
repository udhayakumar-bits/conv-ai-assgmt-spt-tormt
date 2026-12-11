"""
LLM reply generation.

RESPONSE_MODE=llm asks the local model (Qwen2.5-7B-Instruct, 4-bit GGUF)
to word the reply from a ToolResult. This is a second, short plain-text
generation: the ToolResult is placed in the prompt as data. The model
never reads or writes data.

The reply is shown only if guard.check_reply() passes. The deterministic
template reply (formatter.py) is used when RESPONSE_MODE=template (the
default), the model cannot be loaded, or the guard rejects the reply.
"""

import json
import logging
import os

from src.llm import client
from src.response.formatter import format_result
from src.response.guard import check_prompt, check_reply
from src.tools.types import ToolResult

logger = logging.getLogger(__name__)

MAX_REPLY_TOKENS = 300

SYSTEM_INSTRUCTION = (
    "You write the reply of a cricket tournament scheduling assistant from a tool "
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
    """Ask the local model to word the reply."""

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
    """One plain-text generation. Raises LLMUnavailable if no model."""

    return client.chat_text(
        system_instruction, contents, max_tokens=MAX_REPLY_TOKENS
    )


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
        logger.info("Reply source=template (%s): RESPONSE_MODE is not llm",
                    intent)
        return template, "template"

    try:
        reply = call_llm_reply(user_message, intent, result)

    except Exception as error:  # model not available: use the template
        logger.warning("LLM reply failed, using template: %s", error)
        logger.info("Reply source=template (%s): LLM failed", intent)
        return template, "template"

    problems = check_reply(reply, result)

    if problems:
        logger.warning("Reply guard rejected the LLM reply: %s",
                       "; ".join(problems))
        logger.info("Reply source=template (%s): guard rejected LLM reply",
                    intent)
        return template, "template"

    logger.info("Reply source=llm (%s)", intent)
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
        logger.info("Prompt source=template (%s): RESPONSE_MODE is not llm",
                    kind)
        return template, "template"

    try:
        reply = call_llm_prompt(kind, facts, user_message)

    except Exception as error:
        logger.warning("LLM %s prompt failed, using template: %s", kind, error)
        logger.info("Prompt source=template (%s): LLM failed", kind)
        return template, "template"

    problems = check_prompt(reply, kind, facts)

    if problems:
        logger.warning("Reply guard rejected the %s prompt: %s",
                       kind, "; ".join(problems))
        logger.info("Prompt source=template (%s): guard rejected LLM reply",
                    kind)
        return template, "template"

    logger.info("Prompt source=llm (%s)", kind)
    return reply, "llm"


def call_llm_prompt(kind: str, facts: dict, user_message: str) -> str:
    """Ask the local model to word a prompt."""

    text = _generate_text(
        PROMPT_INSTRUCTIONS[kind],
        f"User message: {user_message}\n"
        f"Facts: {json.dumps(facts, default=str)}"
    )

    if not text:
        raise ReplyError("the model returned no text")

    return text.strip()
