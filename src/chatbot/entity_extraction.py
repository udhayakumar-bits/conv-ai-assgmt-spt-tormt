"""Simple baseline entity extraction. Extend and validate during implementation."""
import re
from datetime import date, timedelta

def extract_entities(text: str) -> dict:
    value = (text or "").lower()
    result = {}
    today = date.today()
    if "day after tomorrow" in value:
        result["date"] = (today + timedelta(days=2)).isoformat()
    elif "tomorrow" in value:
        result["date"] = (today + timedelta(days=1)).isoformat()
    elif "today" in value:
        result["date"] = today.isoformat()
    else:
        m = re.search(r"\b(\d{4}-\d{2}-\d{2})\b", value)
        if m: result["date"] = m.group(1)
    tm = re.search(r"\b(\d{1,2})(?::(\d{2}))?\s*(am|pm)\b", value)
    if tm:
        h, minute, suffix = int(tm.group(1)), int(tm.group(2) or 0), tm.group(3)
        if 1 <= h <= 12 and minute < 60:
            if suffix == "pm" and h != 12: h += 12
            if suffix == "am" and h == 12: h = 0
            result["start_time"] = f"{h:02d}:{minute:02d}"
    else:
        tm = re.search(r"\b([01]?\d|2[0-3]):([0-5]\d)\b", value)
        if tm: result["start_time"] = f"{int(tm.group(1)):02d}:{tm.group(2)}"
    for key, pattern in (("match_id", r"\bmatch\s*#?\s*(\d+)"), ("dispute_id", r"\bdispute\s*#?\s*(\d+)")):
        m = re.search(pattern, value)
        if m: result[key] = int(m.group(1))
    m = re.search(r"\b(ground\s+[a-z0-9]+)\b", value)
    if m: result["ground_name"] = m.group(1).title()
    m = re.search(r"\b(team\s+[a-z0-9]+)\s+(?:vs\.?|versus|against)\s+(team\s+[a-z0-9]+)\b", value)
    if m:
        result["team_a"], result["team_b"] = m.group(1).title(), m.group(2).title()
    else:
        m = re.search(r"\bteam\s+[a-z0-9]+\b", value)
        if m: result["team_name"] = m.group(0).title()
    m = re.search(r"\b(\d+)\s*[-:]\s*(\d+)\b", value)
    if m: result["team_a_score"], result["team_b_score"] = int(m.group(1)), int(m.group(2))
    return result
