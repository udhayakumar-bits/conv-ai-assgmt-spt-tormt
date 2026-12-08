from datetime import datetime, date, time, timedelta
import re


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


def normalize_datetime(
    date_text: str,
    time_text: str,
    reference_date: date | None = None
) -> datetime | None:

    normalized_date = normalize_date(
        date_text,
        reference_date
    )

    normalized_time = normalize_time(time_text)

    if normalized_date is None or normalized_time is None:
        return None

    return datetime.combine(
        normalized_date,
        normalized_time
    )