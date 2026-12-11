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
        f" on Day {match['match_day']} at {match['slot_start']}"
        f" on pitch {match['pitch']} ({match['status'].lower()})"
    )

    if match.get("team_a_score") is not None:
        line += f", score {match['team_a_score']}-{match['team_b_score']}"

    return line


def _format_conflicts(data: dict) -> str:
    lines = []

    for conflict in data.get("conflicts", []):
        if conflict["type"] == "TEAM_CONFLICT":
            lines.append(f"- {conflict['team']} already has a match then "
                         f"(match {conflict['conflicting_match_id']})")
        elif conflict["type"] == "PITCH_CONFLICT":
            lines.append(f"- {conflict['pitch']} is already booked "
                         f"(match {conflict['conflicting_match_id']})")
        else:
            lines.append(f"- {conflict['pitch']} is under maintenance "
                         f"on Day {conflict['day']}")

    if lines:
        lines.insert(0, "Here's what is in the way:")

    alternatives = data.get("alternatives", [])

    if alternatives:
        lines.append("\nAlternatives that should work instead:")
        lines += [
            f"- {a['pitch']}, Day {a['day']} at {a['slot_start']}"
            for a in alternatives
        ]

    return "\n".join(lines)


def _format_data(intent: str, data) -> str:
    if intent == "LIST_TEAM_MATCHES":
        if not data["matches"]:
            return ""

        return "Here is what I found:\n" + "\n".join(
            _match_line(m) for m in data["matches"]
        )

    if intent == "MATCH_DETAILS":
        lines = [
            f"- Teams: {data['team_a']} vs {data['team_b']}",
            f"- Day {data['match_day']} at {data['slot_start']}",
            f"- Pitch: {data['pitch']}",
            f"- Status: {data['status'].lower()}",
        ]

        if data["team_a_score"] is not None:
            lines.append(f"- Score: {data['team_a_score']}-"
                         f"{data['team_b_score']}")

        for d in data["disputes"]:
            lines.append(f"- Dispute {d['dispute_id']} "
                         f"({d['status'].lower().replace('_', ' ')}): "
                         f"{d['description']}")

        return "\n".join(lines)

    if intent == "LIST_DISPUTES":
        if not data["disputes"]:
            return ""

        lines = []

        for d in data["disputes"]:
            line = (f"- Dispute {d['dispute_id']} on match {d['match_id']} "
                    f"({d['status'].lower().replace('_', ' ')}): "
                    f"{d['description']}")
            if d["resolution"]:
                line += f" Resolution: {d['resolution']}"
            lines.append(line)

        return "\n".join(lines)

    if intent == "LIST_PITCHES":
        return "\n".join(f"- {pitch}" for pitch in data["pitches"])

    if intent == "LIST_TEAMS":
        return "\n".join(f"- {team}" for team in data["teams"])

    if intent == "CHECK_PITCH_AVAILABILITY":
        return "Free start times:\n" + "\n".join(
            f"- {pitch}: " + (", ".join(slots) if slots else "fully booked")
            for pitch, slots in data["pitches"].items()
        )

    if intent == "VIEW_STANDINGS":
        lines = ["Here are the current standings:\n",
                 "| # | Team | P | W | D | L | Pts |",
                 "|---|------|---|---|---|---|-----|"]

        for t in data:
            points = str(t["points"])
            if t["provisional_points"]:
                points += f" ({t['provisional_points']} provisional)"

            lines.append(
                f"| {t['position']} | {t['team_name']} | {t['played']} "
                f"| {t['won']} | {t['drawn']} | {t['lost']} "
                f"| {points} |"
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
