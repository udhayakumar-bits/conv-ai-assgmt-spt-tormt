"""
Response formatting.

Turns a ToolResult into the user-facing reply. The wording is always
chosen from the result status, so the reply never claims success for an
action that did not happen.
"""

from src.tools.types import Status, ToolResult


STATUS_ICONS = {
    Status.SUCCESS: "✅",
    Status.FAILED: "❌",
    Status.PENDING_CONFIRMATION: "⏳",
    Status.SIMULATED: "🧪",
}


def _match_line(match: dict) -> str:
    line = (
        f"- Match {match['match_id']}: {match['team_a']} vs {match['team_b']}"
        f", Day {match['match_day']} at {match['slot_start']}"
        f", {match['pitch']} ({match['status']})"
    )

    if match.get("team_a_score") is not None:
        line += f", score {match['team_a_score']}-{match['team_b_score']}"

    return line


def _format_conflicts(data: dict) -> str:
    lines = []

    for conflict in data.get("conflicts", []):
        if conflict["type"] == "TEAM_CONFLICT":
            lines.append(f"- {conflict['team']} already plays "
                         f"(match {conflict['conflicting_match_id']})")
        elif conflict["type"] == "PITCH_CONFLICT":
            lines.append(f"- {conflict['pitch']} is already booked "
                         f"(match {conflict['conflicting_match_id']})")
        else:
            lines.append(f"- {conflict['pitch']} is under maintenance "
                         f"on Day {conflict['day']}")

    alternatives = data.get("alternatives", [])

    if alternatives:
        lines.append("Alternatives:")
        lines += [
            f"- {a['pitch']}, Day {a['day']} at {a['slot_start']}"
            for a in alternatives
        ]

    return "\n".join(lines)


def _format_data(intent: str, data) -> str:
    if intent == "LIST_TEAM_MATCHES":
        return "\n".join(_match_line(m) for m in data["matches"])

    if intent == "CHECK_PITCH_AVAILABILITY":
        return "\n".join(
            f"- {pitch}: " + (", ".join(slots) if slots else "no free slot")
            for pitch, slots in data["pitches"].items()
        )

    if intent == "VIEW_STANDINGS":
        lines = ["| # | Team | P | W | D | L | Diff | Pts |",
                 "|---|------|---|---|---|---|------|-----|"]

        for t in data:
            points = str(t["points"])
            if t["provisional_points"]:
                points += f" ({t['provisional_points']} provisional)"

            lines.append(
                f"| {t['position']} | {t['team_name']} | {t['played']} "
                f"| {t['won']} | {t['drawn']} | {t['lost']} "
                f"| {t['goal_difference']} | {points} |"
            )

        return "\n".join(lines)

    return ""


def format_result(intent: str, result: ToolResult) -> str:
    """Build the reply text for a tool result."""

    icon = STATUS_ICONS[result.status]
    text = f"{icon} {result.message}"

    if result.status == Status.PENDING_CONFIRMATION:
        return f"{text} Reply yes to confirm or no to cancel."

    if result.status == Status.FAILED and isinstance(result.data, dict):
        detail = _format_conflicts(result.data)

    elif result.status == Status.SUCCESS and result.data is not None:
        detail = _format_data(intent, result.data)

    else:
        detail = ""

    return f"{text}\n\n{detail}" if detail else text
