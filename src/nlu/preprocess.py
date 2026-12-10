"""
Text and date normalisation.

Turns user wording such as "tomorrow", "Day 5" or "10 am" into the
tournament day number and HH:MM slot used by the tools.
"""

from datetime import datetime, date, time, timedelta
import re


def normalize_text(text: str) -> str:
    """Lower-case and collapse whitespace."""
    return re.sub(r"\s+", " ", text or "").strip().lower()


def normalize_date(
    date_text: str,
    reference_date: date | None = None
) -> date | None:

    if not date_text:
        return None

    if reference_date is None:
        reference_date = date.today()

    text = date_text.strip().lower()

    # Relative dates
    if text == "today":
        return reference_date

    if text == "tomorrow":
        return reference_date + timedelta(days=1)

    if text == "yesterday":
        return reference_date - timedelta(days=1)

    # Weekday names
    weekday_names = {
        "monday": 0,
        "tuesday": 1,
        "wednesday": 2,
        "thursday": 3,
        "friday": 4,
        "saturday": 5,
        "sunday": 6
    }

    weekday_match = re.fullmatch(
        r"(?:next\s+)?(monday|tuesday|wednesday|thursday|friday|saturday|sunday)",
        text
    )

    if weekday_match:
        target_day = weekday_names[weekday_match.group(1)]
        days_ahead = (target_day - reference_date.weekday()) % 7

        if text.startswith("next ") or days_ahead == 0:
            days_ahead = days_ahead or 7

        return reference_date + timedelta(days=days_ahead)

    # Standard numeric dates
    date_formats = [
        "%Y-%m-%d",
        "%d/%m/%Y",
        "%d-%m-%Y"
    ]

    for fmt in date_formats:
        try:
            return datetime.strptime(text, fmt).date()
        except ValueError:
            continue

    # Month-name dates
    month_formats = [
        "%d %B",
        "%d %b",
        "%B %d",
        "%b %d",
        "%d %B %Y",
        "%d %b %Y",
        "%B %d %Y",
        "%b %d %Y",
        "%B %d, %Y",
        "%b %d, %Y"
    ]

    for fmt in month_formats:
        try:
            if "%Y" in fmt:
                return datetime.strptime(text, fmt).date()
    
            parsed_date = datetime.strptime(
                text + " 2000",
                fmt + " %Y"
            ).date()
    
            return parsed_date.replace(
                year=reference_date.year
            )
    
        except ValueError:
            continue

    return None


def normalize_time(time_text: str) -> time | None:

    if not time_text:
        return None

    text = time_text.strip().upper()

    for fmt in ("%I:%M %p", "%I %p", "%H:%M"):
        try:
            return datetime.strptime(text, fmt).time()
        except ValueError:
            continue

    return None


def to_day_number(
    day_text: str,
    start_date: date,
    reference_date: date | None = None
) -> int | None:
    """
    Convert "Day 12", "tomorrow", "2026-12-21" ... to a tournament day number.

    Day 1 is start_date. The range (1-60) is checked by the validator.
    """

    if not day_text:
        return None

    day_match = re.fullmatch(r"day\s*(\d+)", day_text.strip(), re.IGNORECASE)

    if day_match:
        return int(day_match.group(1))

    normalized_date = normalize_date(day_text, reference_date)

    if normalized_date is None:
        return None

    return (normalized_date - start_date).days + 1


def normalize_slot(
    day_text: str,
    time_text: str,
    start_date: date,
    reference_date: date | None = None
) -> tuple[int, str] | None:
    """Return (day number, "HH:MM") when both parts can be understood."""

    day = to_day_number(day_text, start_date, reference_date)
    normalized_time = normalize_time(time_text)

    if day is None or normalized_time is None:
        return None

    return day, normalized_time.strftime("%H:%M")
